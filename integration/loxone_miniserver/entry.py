"""Build and supervise Miniserver sessions for config entries."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Final

from aioloxone import (
    AuthRequired,
    ConnectionChanged,
    ConnectionState,
    LoxoneAuthError,
    LoxoneError,
    LoxoneUserBlockedError,
    LoxoneUserDisabledError,
    MiniserverClient,
    StructureChanged,
    TokenChanged,
    TokenData,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_send

from . import features  # feature: features
from .const import (
    CONF_PASSWORD,
    CONF_SSL,
    CONF_TOKEN,
    CONF_USERNAME,
    CONF_VERIFY_SSL,
    DEFAULT_SSL,
    DEFAULT_VERIFY_SSL,
    DOMAIN,
    TOKEN_DATA_KEYS,
)
from .const import PLATFORMS as ALL_PLATFORMS
from .devices import miniserver_url
from .runtime import LoxoneConfigEntry, LoxoneRuntime, auth_failure_ledger, signal_connection

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any

    from aioloxone import SessionEvent, StructureStore
    from homeassistant.const import Platform
    from homeassistant.core import HomeAssistant

    from .exceptions import AuthFailureKey

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = list(ALL_PLATFORMS)

#: The probe refusal reason for firmware below the library's minimum.
FIRMWARE_BELOW_FLOOR: Final = "firmware-below-floor"

#: Bound the wait for token revocation when the Miniserver is unreachable.
KILL_TOKEN_TIMEOUT: Final = 30.0


def build_session(
    hass: HomeAssistant, entry: LoxoneConfigEntry, *, structure_store: StructureStore | None = None
) -> MiniserverClient:
    """Build a Miniserver session with Home Assistant's HTTP client."""
    data = entry.data
    use_tls = bool(data.get(CONF_SSL, DEFAULT_SSL))
    # Home Assistant's HTTP connector controls certificate verification.
    http = async_get_clientsession(hass, verify_ssl=bool(data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL)))
    return MiniserverClient(
        http,
        str(miniserver_url(data)),
        user=str(data[CONF_USERNAME]),
        password=str(data[CONF_PASSWORD]),
        ssl=None if use_tls else False,
        token=_stored_token(data),
        auth_failures=auth_failure_ledger(hass, entry.entry_id),
        structure_store=structure_store,  # feature: structure_store
    )


def _stored_token(data: Mapping[str, Any]) -> TokenData | None:
    """Load the stored token if the library can read it."""
    if CONF_TOKEN not in data:
        return None
    try:
        return TokenData.from_mapping(data)
    except TypeError, ValueError:
        _LOGGER.debug("The stored Miniserver token is unreadable; logging in with the password instead")
        return None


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

    def __init__(self, hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
        """Bind the event handler to the config entry."""
        self._hass = hass
        self._entry = entry
        self.runtime: LoxoneRuntime | None = None
        self._loss_logged = False
        self._reauth_started = False

    @callback
    def handle(self, event: SessionEvent) -> None:
        """Dispatch a session event on the event loop."""
        if isinstance(event, TokenChanged):
            self._token_changed(event)
        elif isinstance(event, ConnectionChanged):
            self._connection_changed(event)
        elif isinstance(event, AuthRequired):
            self._start_reauth()
        elif isinstance(event, StructureChanged):
            self._structure_changed(event)

    def _token_changed(self, event: TokenChanged) -> None:
        """Persist the refreshed token without reloading the entry."""
        entry = self._entry
        kept = {key: value for key, value in entry.data.items() if key not in TOKEN_DATA_KEYS}
        self._hass.config_entries.async_update_entry(entry, data={**kept, **event.token.to_mapping()})

    def _connection_changed(self, event: ConnectionChanged) -> None:
        """Update entity availability and log each connection change once."""
        runtime = self.runtime
        if runtime is None:  # pragma: no cover - the library emits nothing before start_updates()
            return
        if event.state is ConnectionState.AUTH_REQUIRED:
            self._start_reauth()
        connected = event.state is ConnectionState.CONNECTED
        if connected == runtime.connected:
            return
        runtime.connected = connected
        if connected and self._loss_logged:
            self._loss_logged = False
            _LOGGER.info("The connection to the Miniserver (entry %s) is back", self._entry.entry_id)
        elif not connected and event.state is not ConnectionState.CLOSED and not self._loss_logged:
            self._loss_logged = True
            _LOGGER.info(
                "Lost the connection to the Miniserver (entry %s); its entities are unavailable until it returns",
                self._entry.entry_id,
            )
        async_dispatcher_send(self._hass, signal_connection(self._entry.entry_id), connected)

    def _start_reauth(self) -> None:
        """Start reauthentication if it is not already in progress."""
        if self._reauth_started:
            return
        self._reauth_started = True
        self._entry.async_start_reauth(self._hass)

    def _structure_changed(self, event: StructureChanged) -> None:
        """Apply the new structure and notify its observers."""
        runtime = self.runtime
        if runtime is None:  # pragma: no cover - the library emits nothing before start_updates()
            return
        runtime.structure = runtime.session.structure
        for step in features.structure_changed_steps():  # feature: features
            self._entry.async_create_task(
                self._hass,
                step(self._hass, self._entry, event),
                name=f"{DOMAIN} structure changed {self._entry.entry_id}",
            )
