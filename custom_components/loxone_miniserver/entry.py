"""Config entry lifecycle: setup, unload, migration and removal (WP-B.3).

Setup order (``foundation.md`` §3, library ``transport.md`` §3.7, CG-F12-1):

1. build the session on Home Assistant's aiohttp session (R7
   ``inject-websession``) and subscribe to its events — ``TokenChanged`` is the
   one event ``connect()`` delivers, so the token handler must be in place first;
2. ``await session.connect()`` — probe, key exchange, authentication, the
   structure; nothing is pushed yet (there is no separate HTTP-only step);
3. ``takeover.async_adopt_if_needed`` (WP-C.3), then the hub device;
4. ``entry.runtime_data``, then the control devices and their areas (WP-B.5,
   ``foundation.md`` §1.2/§1.4), then ``async_forward_entry_setups``, then
   ``takeover.async_finish_after_platforms`` (WP-C.3: once the platforms have
   registered what they build, the moved records they do not build are the
   "not continued" list);
5. ``dynamic.async_watch_structure`` (WP-B.25);
6. ``await session.start_updates()`` — ``enablebinstatusupdate`` and the first
   ``CONNECTED``; nothing reaches a subscriber before this (``transport.md``
   §3.7), so every platform has subscribed before the first value arrives;
7. ``value_links.async_setup_value_links`` (WP-B.27): the link listeners start
   after the push stream does, so a link's first send is not racing the tables;
8. the session's supervision (``run()``) becomes an entry-owned background task.

Library errors map to translated ``ConfigEntryNotReady`` /
``ConfigEntryAuthFailed`` / ``ConfigEntryError`` (aioloxone ``docs/contract.md``
§Errors) and are never logged first (R7 ``test-before-setup``). At runtime an
``AuthRequired`` event starts the reauth flow from the callback — a setup
exception raised there would do nothing (``services-and-events.md`` §4).

The token: every ``TokenChanged`` is written into ``entry.data`` at once and
without a reload — no update listener serves it (R7 §8.1), and an entry update
listener may not exist at all while the options flow reloads the entry itself
(``OptionsFlowWithReload``). WP-B.27's link watcher therefore rides the
dispatcher signal instead and reloads on a value-link change only, so a token
write never reloads anything. Unload closes
the session and never kills the token; only :func:`async_remove_entry` revokes
it (aioloxone ``auth.md`` §4.8, owner decision D7).
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Final, cast

from aioloxone import (
    AuthRequired,
    ConnectionChanged,
    ConnectionState,
    LoxoneAuthError,
    LoxoneError,
    LoxoneUnsupportedError,
    LoxoneUserBlockedError,
    LoxoneUserDisabledError,
    StructureChanged,
    TokenChanged,
    TokenData,
)
from aioloxone.transport import MiniserverClient
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.storage import Store

from . import dynamic, health, issues, takeover, unsupported, value_links
from .const import (
    CONF_PASSWORD,
    CONF_SSL,
    CONF_TOKEN,
    CONF_USERNAME,
    CONF_VERIFY_SSL,
    CONFIG_ENTRY_MINOR_VERSION,
    CONFIG_ENTRY_VERSION,
    DEFAULT_SSL,
    DEFAULT_VERIFY_SSL,
    DOMAIN,
    TOKEN_DATA_KEYS,
)
from .const import PLATFORMS as ALL_PLATFORMS
from .devices import AREA_STORE_VERSION, area_store_key, async_setup_control_devices, hub_device_info, miniserver_url
from .exceptions import (
    AuthFailureKey,
    CannotConnectError,
    FirmwareUnsupportedError,
    UnknownEntryVersionError,
)
from .platform_setup import async_remove_unplanned, plan_entry
from .runtime import (
    LoxoneConfigEntry,
    LoxoneRuntime,
    auth_failure_ledger,
    drop_auth_failure_ledger,
    signal_connection,
)
from .structure_cache import StructureFileStore, async_remove_structure_store
from .takeover import issues as takeover_issues
from .takeover import scanner as takeover_scanner
from .takeover.shims import async_reassess_legacy_aliases, async_setup_legacy_event_bridge

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any

    from aioloxone import SessionEvent
    from aioloxone.structure import Structure
    from aioloxone.transport import ApiKeyInfo
    from homeassistant.const import Platform

_LOGGER = logging.getLogger(__name__)

#: The platforms an entry forwards: every platform module (``const.PLATFORMS``,
#: WP-B.5). Tests patch it to a single platform (R2 §3, the bosch_alarm pattern).
PLATFORMS: list[Platform] = list(ALL_PLATFORMS)

#: The library's refusal word for a firmware below its floor, raised by
#: ``connect()`` from the probe before the socket opens (library
#: ``transport.md`` §3.6 row 11; the floor is ``auth.md`` §4.9's 10.2, the
#: library constant ``MINIMUM_SUPPORTED_FIRMWARE``). CG-F12-6 has landed, so the
#: integration keeps no floor of its own (``services-and-events.md`` §4).
FIRMWARE_BELOW_FLOOR: Final = "firmware-below-floor"

#: Upper bound for the best-effort token revocation on entry removal, so an
#: unreachable Miniserver cannot hold up the removal (the library's own HTTP
#: retry budget is three tries with back-off, ``transport.md`` §3.3).
KILL_TOKEN_TIMEOUT: Final = 30.0


async def async_setup_entry(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Connect to the Miniserver, register the hub, forward the platforms, start the push stream."""
    session = _build_session(hass, entry)
    events = _SessionEvents(hass, entry)
    unsubscribe = session.subscribe_events(events.handle)
    # Also on any failure path: Home Assistant runs these when the setup raises,
    # and both are idempotent, so the unload below may run them first.
    entry.async_on_unload(session.close)
    entry.async_on_unload(unsubscribe)
    forwarded = False
    try:
        await session.connect()
        await takeover.async_adopt_if_needed(hass, entry)
        # connect() returned, so the pass's probe and structure are set.
        probe = cast("ApiKeyInfo", session.probe)
        structure = cast("Structure", session.structure)
        hub = dr.async_get(hass).async_get_or_create_from_info(
            config_entry_id=entry.entry_id, device_info=hub_device_info(probe, structure, entry)
        )
        runtime = LoxoneRuntime(
            session=session,
            structure=structure,
            hub_device_id=hub.id,
            serial=probe.serial,
            unsubs=[unsubscribe],
            plan=plan_entry(hass, entry, structure),
        )
        events.runtime = runtime
        entry.runtime_data = runtime
        async_remove_unplanned(hass, entry, runtime.plan)
        await async_setup_control_devices(hass, entry, runtime.plan.device_controls())
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
        forwarded = True
        await takeover.async_finish_after_platforms(hass, entry, runtime.plan)
        await dynamic.async_watch_structure(hass, entry)
        await session.start_updates()
        await value_links.async_setup_value_links(hass, entry)
        await unsupported.async_setup_unsupported(hass, entry)
        await health.async_setup_health(hass, entry)
        # WP-C.5: the takeover scan (no-op on a plain entry); its first pass
        # waits for Home Assistant to be started, so no config is read yet.
        await takeover_scanner.async_setup_scanner(hass, entry)
        # WP-C.4: the finish/rollback cards, re-checked on every setup inside
        # their own issue refresh - the refresh wraps the check, never the
        # platform forward above (services-and-events.md §4). No-op on a
        # plain entry.
        await takeover_issues.async_refresh_takeover_issues(hass, entry)
        # WP-C.6 compat shims last (nothing after them may fail the setup): the
        # alias re-check covers a foreign `loxone` entry that unloaded since the
        # last check, and the bridge starts the legacy events / inbound
        # listeners for a taken-over entry whose option is on.
        async_reassess_legacy_aliases(hass)
        await async_setup_legacy_event_bridge(hass, entry)
    except LoxoneError as err:
        if forwarded:
            # A retry forwards again; platforms left loaded would refuse that.
            await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
        if isinstance(err, LoxoneAuthError):
            key = _auth_failure_key(err)
            if key == "user_blocked":
                raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="user_blocked") from err
            if key == "user_disabled":
                raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="user_disabled") from err
            raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="invalid_auth") from err
        if isinstance(err, LoxoneUnsupportedError) and err.reason == FIRMWARE_BELOW_FLOOR:
            # The one repair for a setup failure: the owner fixes it in Loxone
            # Config, and the entry exists in the registry while it is shown
            # (``services-and-events.md`` §4 — never an issue for an entry
            # that does not exist; this one does).
            issues.async_raise_firmware_unsupported(hass, entry)
            raise FirmwareUnsupportedError from err
        raise CannotConnectError from err
    entry.async_create_background_task(hass, _async_run_session(session), name=f"{DOMAIN} session {entry.entry_id}")


async def async_unload_entry(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Unload the platforms, close the session (the token survives), drop the subscriptions."""
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)
    runtime = entry.runtime_data
    await runtime.session.close()
    for unsub in runtime.unsubs:
        unsub()
    # WP-C.6, review L5: unloading can end the compatibility window — the
    # removed entry is unloaded before removal completes, and an options-
    # reload's unload may drop the last compat-wanting entry — so the alias
    # reassessment runs here too (idempotent: it keeps what another loaded
    # entry still wants). The bridge itself goes with the entry's own unload
    # callbacks (shims.py).
    async_reassess_legacy_aliases(hass, unloading_entry_id=entry.entry_id)


async def async_migrate_entry(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Migrate an entry to the current minor version; VERSION 1 has only minor steps.

    A higher major version is an entry from a newer release of this integration
    and is refused with a translated error. (Home Assistant 2026.11 already
    refuses an entry whose major version is above the flow's ``VERSION`` before
    it calls this function, ``ConfigEntry.async_migrate``; the check here keeps
    the rule true for every caller.)
    """
    if entry.version > CONFIG_ENTRY_VERSION:
        raise UnknownEntryVersionError(
            translation_domain=DOMAIN,
            translation_key="unknown_entry_version",
            translation_placeholders={"version": str(entry.version)},
        )
    if entry.minor_version < CONFIG_ENTRY_MINOR_VERSION:
        hass.config_entries.async_update_entry(entry, minor_version=CONFIG_ENTRY_MINOR_VERSION)


async def async_remove_entry(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Revoke the entry's token on the Miniserver: the one place ``killtoken`` is sent.

    The user removed the integration (aioloxone ``auth.md`` §4.8: never on
    reload, never on an error). ``kill_token()`` needs an authenticated pass and
    the entry's own session is already closed by the unload, so a short-lived
    session connects with the stored token, revokes it and closes. Best-effort:
    a failure is recorded at debug level and the removal proceeds. Repair issues
    need no cleanup here: every issue is created with ``config_entry_id`` and
    Home Assistant deletes it with the entry (``services-and-events.md`` §4).
    The entry's area record (``foundation.md`` §1.4) and its structure cache
    (WP-B.25, :mod:`.structure_cache`) are deleted first; the kill-token session
    runs with the cache off so it cannot write the file back after the delete.
    """
    await Store[dict[str, object]](hass, AREA_STORE_VERSION, area_store_key(entry.entry_id)).async_remove()
    await async_remove_structure_store(hass, entry.entry_id)
    if CONF_TOKEN not in entry.data:
        drop_auth_failure_ledger(hass, entry.entry_id)
        return
    session = _build_session(hass, entry, structure_cache=False)
    try:
        async with asyncio.timeout(KILL_TOKEN_TIMEOUT):
            await session.connect()
            await session.kill_token()
    except (LoxoneError, TimeoutError) as err:
        _LOGGER.debug("The Miniserver token could not be revoked (%s); the entry is removed anyway", type(err).__name__)
    finally:
        await session.close()
        drop_auth_failure_ledger(hass, entry.entry_id)


def _build_session(hass: HomeAssistant, entry: LoxoneConfigEntry, *, structure_cache: bool = True) -> MiniserverClient:
    """Build the library session for an entry on Home Assistant's own aiohttp session.

    Every session of the entry shares the entry's 401 ledger
    (:func:`~.runtime.auth_failure_ledger`), so a Miniserver that refuses a
    stored token while it boots stays ``ConfigEntryNotReady`` across retries and
    reaches reauth only past the library's §7.5 line.

    The TLS choice is the entry's: plain entries pass ``ssl=False``; a TLS entry
    passes ``ssl=None`` and lets the shared session's connector decide
    verification, which ``async_get_clientsession(verify_ssl=…)`` already set up
    — so no SSL context is built here, in or out of the loop.

    ``structure_cache`` attaches the entry-scoped structure cache
    (:mod:`.structure_cache`, library contract §StructureStore, CG-F12-7): the
    entry's sessions read and write it, so a restart whose ``LoxAPPversion3``
    is unchanged skips the download. :func:`async_remove_entry` passes False —
    its kill-token pass must not write back the cache file it just deleted.
    """
    data = entry.data
    use_tls = bool(data.get(CONF_SSL, DEFAULT_SSL))
    http = async_get_clientsession(hass, verify_ssl=bool(data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL)))
    return MiniserverClient(
        http,
        str(miniserver_url(data)),
        user=str(data[CONF_USERNAME]),
        password=str(data[CONF_PASSWORD]),
        ssl=None if use_tls else False,
        token=_stored_token(data),
        auth_failures=auth_failure_ledger(hass, entry.entry_id),
        structure_store=StructureFileStore(hass, entry.entry_id) if structure_cache else None,
    )


def _stored_token(data: Mapping[str, Any]) -> TokenData | None:
    """Return the persisted token, or ``None`` when there is none or it is unreadable.

    An unreadable store is not an error: the library then logs in with the
    password and the next ``TokenChanged`` overwrites the keys.
    """
    if CONF_TOKEN not in data:
        return None
    try:
        return TokenData.from_mapping(data)
    except TypeError, ValueError:
        _LOGGER.debug("The stored Miniserver token is unreadable; logging in with the password instead")
        return None


def _auth_failure_key(err: LoxoneAuthError) -> AuthFailureKey:
    """Return the translation key for an authentication refusal (contract §Errors)."""
    if isinstance(err, LoxoneUserBlockedError):
        return "user_blocked"
    if isinstance(err, LoxoneUserDisabledError):
        return "user_disabled"
    return "invalid_auth"


async def _async_run_session(session: MiniserverClient) -> None:
    """Supervise the session for as long as the entry is loaded.

    ``run()`` after ``connect()`` and ``start_updates()`` only waits while the
    library's supervisor reconnects pass after pass (``transport.md`` §7.1);
    the entry owns this task, so an unload cancels it and ``run()`` closes the
    session on the way out. A ``LoxoneError`` out of ``run()`` is a final row of
    the policy table (close 4003/4006, LL 423, an escalated 401): its
    ``AuthRequired`` event has already started the reauth flow, so there is
    nothing left to do but stop.
    """
    try:
        await session.run()
    except LoxoneError as err:
        _LOGGER.debug("The Miniserver session ended: %s", type(err).__name__)


class _SessionEvents:
    """Turn one entry's session events into Home Assistant actions (one subscriber)."""

    def __init__(self, hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
        """Bind to the entry; :attr:`runtime` is set once the setup built it."""
        self._hass = hass
        self._entry = entry
        self.runtime: LoxoneRuntime | None = None
        self._loss_logged = False
        self._reauth_started = False

    @callback
    def handle(self, event: SessionEvent) -> None:
        """Dispatch one session event (run in the event loop, never blocking)."""
        if isinstance(event, TokenChanged):
            self._token_changed(event)
        elif isinstance(event, ConnectionChanged):
            self._connection_changed(event)
        elif isinstance(event, AuthRequired):
            self._start_reauth()
        elif isinstance(event, StructureChanged):
            self._structure_changed(event)

    def _token_changed(self, event: TokenChanged) -> None:
        """Persist the new token into ``entry.data`` now, without a reload (no listener exists).

        The keys are the library's ``TokenData.to_mapping()`` keys
        (``storage-layout.md`` §1's integration-owned set); the token is never logged.
        The token keys are replaced as a set: an optional key the new mapping
        omits (``token_rights``, ``client_uuid``: unknown for this token) is
        dropped, never left over from the previous token.
        """
        entry = self._entry
        kept = {key: value for key, value in entry.data.items() if key not in TOKEN_DATA_KEYS}
        self._hass.config_entries.async_update_entry(entry, data={**kept, **event.token.to_mapping()})

    def _connection_changed(self, event: ConnectionChanged) -> None:
        """Flip availability once per change and log the loss and the recovery once each, at info.

        ``CLOSED`` is the integration's own act (unload) and is not logged.
        """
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
        """Start the reauth flow once: the runtime path of ``services-and-events.md`` §4."""
        if self._reauth_started:
            return
        self._reauth_started = True
        self._entry.async_start_reauth(self._hass)

    def _structure_changed(self, event: StructureChanged) -> None:
        """Adopt the structure the session applied, then hand the change to ``dynamic`` (WP-B.25)."""
        runtime = self.runtime
        if runtime is None:  # pragma: no cover - the library emits nothing before start_updates()
            return
        runtime.structure = cast("Structure", runtime.session.structure)
        self._entry.async_create_task(
            self._hass,
            dynamic.async_handle_structure_changed(self._hass, self._entry, event),
            name=f"{DOMAIN} structure changed {self._entry.entry_id}",
        )
