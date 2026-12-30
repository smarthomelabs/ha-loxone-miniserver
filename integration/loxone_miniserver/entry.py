"""Build and supervise Miniserver sessions for config entries."""

import asyncio
import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

from aioloxone import (
    ApiKeyInfo,
    AuthRequired,
    ConnectionChanged,
    ConnectionState,
    LoxoneAuthError,
    LoxoneConnectionError,
    LoxoneError,
    LoxoneUserBlockedError,
    LoxoneUserDisabledError,
    MiniserverClient,
    StructureChanged,
    TokenChanged,
    TokenData,
    WeatherEvent,  # feature: weather_table
)
from aioloxone.controls.weather import WeatherServer  # feature: weather_table
from aioloxone.protocol.timebase import loxone_time_to_2009_epoch
from aioloxone.transport import DialTarget, HttpApi, parse_url
from homeassistant.const import CONF_PASSWORD, CONF_SSL, CONF_USERNAME, CONF_VERIFY_SSL
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_send
from yarl import URL

from . import features  # feature: features
from .const import CONF_TOKEN, DEFAULT_SSL, DEFAULT_VERIFY_SSL, DOMAIN, TOKEN_DATA_KEYS
from .devices import miniserver_url
from .runtime import LoxoneConfigEntry, LoxoneRuntime, auth_failure_ledger, signal_connection
from .serial import same_serial

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from typing import Any, Protocol

    from aiohttp import ClientSession
    from aioloxone import SessionEvent, StructureStore
    from homeassistant.core import HomeAssistant

    from .exceptions import AuthFailureKey

    class _TokenOnlySessionFactory(Protocol):
        """Construct a session with no password fallback or shared failure ledger."""

        def __call__(
            self, http: ClientSession, url: str, /, *, user: str, ssl: bool | None, token: TokenData
        ) -> MiniserverClient: ...


_LOGGER = logging.getLogger(__name__)

#: Bound the wait for token revocation when the Miniserver is unreachable.
KILL_TOKEN_TIMEOUT: Final = 30.0


def same_origin(base: URL, candidate: URL) -> bool:
    """Compare HTTP origins including effective ports, excluding embedded credentials."""
    if candidate.user is not None or candidate.password is not None:
        return False
    return (base.scheme, base.raw_host, base.port) == (candidate.scheme, candidate.raw_host, candidate.port)


async def probe(http: ClientSession, url: str, *, ssl: bool | None, discovery: bool = False) -> ApiKeyInfo:
    """Check the final origin returned by the library before allowing a login or address update."""
    origin = parse_url(url)
    target = DialTarget(scheme=origin.scheme, host=origin.host, port=origin.port)
    info, final = await HttpApi(
        http, target, ssl=ssl is not False, sleep=asyncio.sleep, **({"tries": 1} if discovery else {})
    ).probe_api_key()
    if not same_origin(URL(url), URL(final)):
        message = "The Miniserver probe changed origin"
        raise LoxoneConnectionError(message)
    return info


async def async_probe_entry(hass: HomeAssistant, data: Mapping[str, Any]) -> ApiKeyInfo:
    """Identify a configured endpoint without presenting credentials."""
    http = async_get_clientsession(hass, verify_ssl=bool(data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL)))
    return await probe(http, str(miniserver_url(data)), ssl=None if data.get(CONF_SSL, DEFAULT_SSL) else False)


class _IdentityStore:  # feature: structure_store
    """Keep the entry's cache private to matching passes, including supervised reconnects."""

    def __init__(self, store: StructureStore, matches: Callable[[], bool]) -> None:
        self._store = store
        self._matches = matches

    async def load(self) -> tuple[bytes, str] | None:
        return await self._store.load() if self._matches() else None

    async def save(self, body: bytes, last_modified: str) -> None:
        if self._matches():
            await self._store.save(body, last_modified)


def build_session(
    hass: HomeAssistant, entry: LoxoneConfigEntry, *, structure_store: StructureStore | None = None
) -> MiniserverClient:
    """Build a Miniserver session with Home Assistant's HTTP client."""
    data = entry.data
    use_tls = bool(data.get(CONF_SSL, DEFAULT_SSL))
    # Home Assistant's HTTP connector controls certificate verification.
    http = async_get_clientsession(hass, verify_ssl=bool(data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL)))

    def matches() -> bool:  # feature: structure_store
        return session.probe is not None and same_serial(session.probe.serial, entry.unique_id)

    guarded = _IdentityStore(structure_store, matches) if structure_store else None  # feature: structure_store
    session = MiniserverClient(
        http,
        str(miniserver_url(data)),
        user=str(data[CONF_USERNAME]),
        password=str(data[CONF_PASSWORD]),
        ssl=None if use_tls else False,
        token=_stored_token(data),
        auth_failures=auth_failure_ledger(hass, entry.entry_id),
        structure_store=guarded,  # feature: structure_store
    )
    return session


def _stored_token(data: Mapping[str, Any]) -> TokenData | None:
    """Load the stored token if the library can read it."""
    if CONF_TOKEN not in data:
        return None
    try:
        return TokenData.from_mapping(data)
    except TypeError, ValueError:
        _LOGGER.debug("The stored Miniserver token is unreadable; logging in with the password instead")
        return None


async def async_discard_token(session: MiniserverClient) -> None:
    """Best-effort cleanup of a validation login that no entry will retain."""
    try:
        async with asyncio.timeout(KILL_TOKEN_TIMEOUT):
            await session.kill_token()
    except LoxoneError, TimeoutError:
        _LOGGER.debug("Could not revoke the unused Miniserver token")


# aioloxone 0.3.0 requires a password and retries it on token refusal.
# Leave this unset until the library offers a token-only session factory.
TOKEN_ONLY_SESSION: _TokenOnlySessionFactory | None = None


@callback
def schedule_token_cleanup(hass: HomeAssistant, entry: LoxoneConfigEntry, previous: Mapping[str, Any]) -> None:
    """Use the verified, updated endpoint without holding up the form or sharing the entry's ledger."""
    if previous.get(CONF_PASSWORD) != entry.data.get(CONF_PASSWORD) or TOKEN_ONLY_SESSION is None:
        return
    # The reload immediately unloads entry tasks. This bounded task must survive it.
    hass.async_create_background_task(
        async_revoke_stored(hass, entry, previous=previous, budget=5.0),
        name="Revoke superseded Miniserver token",
    )


async def async_revoke_stored(
    hass: HomeAssistant,
    entry: LoxoneConfigEntry,
    *,
    previous: Mapping[str, Any] | None = None,
    budget: float = KILL_TOKEN_TIMEOUT,
) -> None:
    """Revoke a live token on its own Miniserver without a password login."""
    try:
        async with asyncio.timeout(budget) as timeout:
            data = entry.data
            serial = entry.unique_id
            old = _stored_token(previous if previous is not None else data)
            replacement = data.get(CONF_TOKEN) if previous is not None else None
            if TOKEN_ONLY_SESSION is None or old is None or old.token == replacement:
                return
            if old.valid_until <= loxone_time_to_2009_epoch(datetime.now(UTC)):
                return
            identity = await async_probe_entry(hass, data)
            if not same_serial(identity.serial, serial):
                return
            session = TOKEN_ONLY_SESSION(
                async_get_clientsession(hass, verify_ssl=bool(data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL))),
                str(miniserver_url(data)),
                user=data[CONF_USERNAME],
                ssl=None if data.get(CONF_SSL, DEFAULT_SSL) else False,
                token=old,
            )
            try:
                await session.connect()
                if (
                    session.probe is not None
                    and same_serial(session.probe.serial, serial)
                    and session.token is not None
                    and session.token.token != replacement
                ):
                    await session.kill_token()
            finally:
                # A timeout during connect or kill has already fired its cancellation.
                # Reuse the same deadline so close cannot extend the removal budget.
                async with asyncio.timeout_at(timeout.when()):
                    await session.close()
    except Exception as err:  # noqa: BLE001 - cleanup is best effort, including construction and close
        _LOGGER.debug("Could not revoke the stored Miniserver token (%s)", type(err).__name__)


def auth_failure_key(err: LoxoneAuthError) -> AuthFailureKey:
    """Return the translation key for an authentication refusal."""
    if isinstance(err, LoxoneUserBlockedError):
        return "user_blocked"
    if isinstance(err, LoxoneUserDisabledError):
        return "user_disabled"
    return "invalid_auth"


async def async_run_session(session: MiniserverClient) -> None:
    """Supervise the Miniserver session until it ends."""
    try:
        await session.run()
    except LoxoneError as err:
        _LOGGER.debug("The Miniserver session ended: %s", type(err).__name__)


class SessionEvents:
    """Convert Miniserver session events into config entry updates."""

    def __init__(self, hass: HomeAssistant, entry: LoxoneConfigEntry, session: MiniserverClient) -> None:
        """Bind the event handler to the config entry."""
        self._hass = hass
        self._entry = entry
        self._session = session
        self._rejected = False
        self.runtime: LoxoneRuntime | None = None
        self._loss_logged = False
        self._reauth_started = False

    @callback
    def handle(self, event: SessionEvent) -> None:
        """Dispatch a session event on the event loop."""
        if self._rejected:
            return
        info = self._session.probe
        if info is not None and not same_serial(info.serial, self._entry.unique_id):
            # connect() delivers token changes before returning. During setup the
            # caller raises the repair. A supervised retry has no such caller.
            self._rejected = True
            if (runtime := self.runtime) is not None:
                self._connection_changed(runtime, ConnectionChanged(state=ConnectionState.CLOSED))
                features.identity_mismatch(self._hass, self._entry, info.serial)  # feature: features
                self._entry.async_create_task(self._hass, self._session.close(), name="Close mismatched Miniserver")
            return
        if isinstance(event, TokenChanged) and info is not None:
            self._token_changed(event)
        elif isinstance(event, AuthRequired):
            self._start_reauth()
        elif isinstance(event, ConnectionChanged) and (runtime := self.runtime) is not None:
            self._connection_changed(runtime, event)
        elif (  # feature: _structure_changed
            isinstance(event, StructureChanged) and (runtime := self.runtime) is not None
        ):
            self._structure_changed(runtime, event)
        if isinstance(event, WeatherEvent) and (runtime := self.runtime) is not None:  # feature: weather_table
            self._retain_weather_table(runtime, event)  # feature: weather_table

    def _token_changed(self, event: TokenChanged) -> None:
        """Persist the refreshed token without reloading the entry."""
        entry = self._entry
        kept = {key: value for key, value in entry.data.items() if key not in TOKEN_DATA_KEYS}
        self._hass.config_entries.async_update_entry(entry, data={**kept, **event.token.to_mapping()})

    def _connection_changed(self, runtime: LoxoneRuntime, event: ConnectionChanged) -> None:
        """Update entity availability and log each connection change once."""
        if event.state is ConnectionState.AUTH_REQUIRED:
            self._start_reauth()
        connected = event.state is ConnectionState.CONNECTED
        if connected == runtime.connected:
            return
        runtime.connected = connected
        if not connected:  # feature: weather_table
            runtime.weather_table = None  # a retained table is this connection's, never the next one's
        if connected and self._loss_logged:
            self._loss_logged = False
            _LOGGER.info("The connection to the Miniserver (entry %s) is back", self._entry.entry_id)
        elif not connected and event.state is not ConnectionState.CLOSED:
            self._loss_logged = True
            _LOGGER.info(
                "Lost the connection to the Miniserver (entry %s); its entities are unavailable until it returns",
                self._entry.entry_id,
            )
        async_dispatcher_send(self._hass, signal_connection(self._entry.entry_id), connected)

    def _retain_weather_table(self, runtime: LoxoneRuntime, event: WeatherEvent) -> None:  # feature: weather_table
        """Keep a table on one of the structure's two weather streams for a late weather platform.

        A table on any other uuid is not the weather service's, so it never replaces one that is
        (review P.25 recheck major); the kept table is dropped when the connection goes.
        """
        weather = WeatherServer.from_info(runtime.structure.weather_server)
        if weather is not None and weather.stream_of(event.uuid) is not None:
            runtime.weather_table = event

    def _start_reauth(self) -> None:
        """Start reauthentication if it is not already in progress."""
        if self._reauth_started:
            return
        self._reauth_started = True
        self._entry.async_start_reauth(self._hass)

    def _structure_changed(self, runtime: LoxoneRuntime, event: StructureChanged) -> None:
        """Apply the structure reported by the Miniserver."""
        runtime.structure = runtime.session.structure
        for step in features.structure_changed_steps():  # feature: features
            self._entry.async_create_task(
                self._hass,
                step(self._hass, self._entry, event),
                name=f"{DOMAIN} structure changed {self._entry.entry_id}",
            )
