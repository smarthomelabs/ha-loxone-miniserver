"""Entry-setup helpers for the config-entry hooks in ``__init__.py`` (WP-B.3).

The four hooks (``async_setup_entry``, ``async_unload_entry``,
``async_migrate_entry``, ``async_remove_entry``) live in ``__init__.py``
because Home Assistant's quality-scale checks read that module (B2, WP-P.2);
this module keeps what they call: the session builder, the stored-token
reader, the authentication-error table, the session supervisor and the
session-event handler. Tests patch the module attributes below
(:data:`PLATFORMS`, :data:`KILL_TOKEN_TIMEOUT`) and ``__init__.py`` reads
them through the module, so the patches steer the hooks.

Setup order (``foundation.md`` §3, library ``transport.md`` §3.7, CG-F12-1),
as :func:`custom_components.loxone_miniserver.async_setup_entry` runs it:

1. build the session on Home Assistant's aiohttp session (R7
   ``inject-websession``) and subscribe to its events — ``TokenChanged`` is the
   one event ``connect()`` delivers, so the token handler must be in place first;
2. ``await session.connect()`` — probe, key exchange, authentication, the
   structure; nothing is pushed yet (there is no separate HTTP-only step);
3. ``takeover.async_adopt_if_needed`` (WP-C.3), then the hub device;
4. ``entry.runtime_data``, then the control devices and their areas (WP-B.5,
   ``foundation.md`` §1.2/§1.4), then ``async_forward_entry_setups``, then the
   wrapping build's ``after_platforms`` step (:mod:`.extension`; the custom
   build runs ``takeover.async_finish_after_platforms`` there — WP-C.3: once
   the platforms have registered what they build, the moved records they do
   not build are the "not continued" list);
5. the features' ``before_updates`` steps (:mod:`.features`): ``dynamic.async_watch_structure`` (WP-B.25);
6. ``await session.start_updates()`` — ``enablebinstatusupdate`` and the first
   ``CONNECTED``; nothing reaches a subscriber before this (``transport.md``
   §3.7), so every platform has subscribed before the first value arrives;
7. the features' ``after_updates`` steps, in ``const.FEATURES`` order:
   ``value_links.async_setup_value_links`` (WP-B.27; the link listeners start
   after the push stream does, so a link's first send is not racing the tables),
   the unsupported-control sensors and the health pass; then the wrapping
   build's ``after_start`` step (:mod:`.extension`), last inside the error
   mapping (WP P.23a2, review M1);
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
write never reloads anything. Unload closes the session and never kills the
token; only :func:`custom_components.loxone_miniserver.async_remove_entry`
revokes it (aioloxone ``auth.md`` §4.8, owner decision D7).
"""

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

#: The platforms an entry forwards: every platform module (``const.PLATFORMS``,
#: WP-B.5). Tests patch it to a single platform (R2 §3, the bosch_alarm pattern);
#: the entry hooks in ``__init__.py`` read it through this module.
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


def build_session(
    hass: HomeAssistant, entry: LoxoneConfigEntry, *, structure_store: StructureStore | None = None
) -> MiniserverClient:
    """Build the library session for an entry on Home Assistant's own aiohttp session.

    Every session of the entry shares the entry's 401 ledger
    (:func:`~.runtime.auth_failure_ledger`), so a Miniserver that refuses a
    stored token while it boots stays ``ConfigEntryNotReady`` across retries and
    reaches reauth only past the library's §7.5 line.

    The TLS choice is the entry's: plain entries pass ``ssl=False``; a TLS entry
    passes ``ssl=None`` and lets the shared session's connector decide
    verification, which ``async_get_clientsession(verify_ssl=…)`` already set up
    — so no SSL context is built here, in or out of the loop.
                                                                  # feature: structure_store
    ``structure_store`` is the caller's: a session built with one reads and   # feature: structure_store
    writes it (library contract §StructureStore, CG-F12-7), so a reconnect whose  # feature: structure_store
    ``LoxAPPversion3`` is unchanged skips the download; ``None`` (the library's  # feature: structure_store
    default) caches nothing. Which store an entry uses, and whether removal    # feature: structure_store
    builds a session without one, is the caller's decision, not this builder's. # feature: structure_store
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
        structure_store=structure_store,  # feature: structure_store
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


def auth_failure_key(err: LoxoneAuthError) -> AuthFailureKey:
    """Return the translation key for an authentication refusal (contract §Errors)."""
    if isinstance(err, LoxoneUserBlockedError):
        return "user_blocked"
    if isinstance(err, LoxoneUserDisabledError):
        return "user_disabled"
    return "invalid_auth"


async def async_run_session(session: MiniserverClient) -> None:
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


class SessionEvents:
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
        """Adopt the structure the session applied, then hand the change to the features (``dynamic``, WP-B.25)."""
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
