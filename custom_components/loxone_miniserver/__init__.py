"""Loxone Miniserver integration for Home Assistant.

The config-entry hooks live in this module because Home Assistant's own
quality-scale checks read ``__init__.py``: ``async_setup_entry`` must assign
``entry.runtime_data`` and raise a translated setup error (``runtime-data``,
``test-before-setup``), and ``async_unload_entry`` must be defined here
(``config-entry-unloading``). The helpers they call — session building, the
session-event handler, the platform list — live in ``entry.py`` (WP-B.3) and
are reached through the module, so a test that patches
``entry.PLATFORMS`` or ``entry.KILL_TOKEN_TIMEOUT`` still steers this code.
``async_setup`` stays the domain-level hook; WP-B.28 registers the services
there. Setup order and error mapping: ``entry.py``'s module docstring.
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, cast

from aioloxone import LoxoneAuthError, LoxoneError, LoxoneUnsupportedError
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.storage import Store

from . import coordinator, dynamic, issues, unsupported, value_links
from . import entry as entry_helpers
from .compat import takeover
from .compat.takeover import issues as takeover_issues
from .compat.takeover import scanner as takeover_scanner
from .compat.takeover.shims import (
    async_note_legacy_entry,
    async_setup_legacy_event_bridge,
    async_setup_legacy_shims,
)
from .const import CONF_TOKEN, CONFIG_ENTRY_MINOR_VERSION, CONFIG_ENTRY_VERSION, DOMAIN
from .devices import AREA_STORE_VERSION, area_store_key, async_setup_control_devices, hub_device_info
from .entry import _async_run_session, _auth_failure_key, _build_session, _SessionEvents
from .exceptions import (
    CannotConnectError,
    FirmwareUnsupportedError,
    MiniserverReplacedError,
    UnknownEntryVersionError,
)
from .platform_setup import async_remove_unplanned, plan_entry
from .runtime import LoxoneRuntime, drop_auth_failure_ledger
from .serial import same_serial
from .services import async_setup_services
from .stale import async_remove_config_entry_device as _remove_config_entry_device
from .structure_cache import async_remove_structure_store

if TYPE_CHECKING:
    from aioloxone.structure import Structure
    from aioloxone.transport import ApiKeyInfo
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.device_registry import AnyDeviceEntry
    from homeassistant.helpers.typing import ConfigType

    from .runtime import LoxoneConfigEntry

__all__ = [
    "CONFIG_SCHEMA",
    "async_migrate_entry",
    "async_remove_config_entry_device",
    "async_remove_entry",
    "async_setup",
    "async_setup_entry",
    "async_setup_services",
    "async_unload_entry",
]

_LOGGER = logging.getLogger(__name__)

#: Nothing is configured in YAML; every Miniserver is a config entry. hassfest's
#: ``config_schema`` plugin reports an integration that implements ``async_setup``
#: without any schema, so this line is what keeps that check quiet.
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:  # noqa: ARG001
    """Set the domain up: the actions live here, every Miniserver is a config entry."""
    async_setup_services(hass)  # a @callback: action-setup wants it called, not awaited
    # WP-C.6 / audit M2 (P.18): the whole `loxone.*` alias home — the initial
    # reassessment, the started re-check and the config-entry-change listener —
    # is set up once here; the only thing the entry lifecycle still forwards is
    # the load-state moment core emits no signal for (async_note_legacy_entry).
    async_setup_legacy_shims(hass)
    return True


def _check_identity(
    hass: HomeAssistant, entry: LoxoneConfigEntry, probe: ApiKeyInfo, *, cause: LoxoneError | None = None
) -> None:
    """Fail the setup with the replaced card when *probe* names another serial than the entry's (D-3).

    The entry's own serial answering (again) retires a card an earlier pass
    raised — the address was fixed, a DHCP update found the old box — so a
    fixable card asking for a password never stands on a healthy entry
    (audit P.2 M-1). On a failed pass (*cause*) only the mismatch acts: the
    retirement waits for a setup that gets past the login.
    """
    if not same_serial(probe.serial, entry.unique_id):
        issues.async_raise_miniserver_replaced(hass, entry, new_serial=probe.serial)
        raise MiniserverReplacedError from cause
    if cause is None:
        issues.async_delete_miniserver_replaced(hass, entry)


async def async_setup_entry(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Connect to the Miniserver, register the hub, forward the platforms, start the push stream.

    Setup order, error mapping and the token rules are documented in
    :mod:`.entry` (WP-B.3, ``foundation.md`` §3); the hook itself is here
    because Home Assistant's checks read ``__init__.py`` (module docstring).
    """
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
        # connect() returned, so the pass's probe is set. The identity check
        # runs before anything else touches the device: a *different* Miniserver
        # answering at the stored address is another device's data, and the
        # entry's own registries are not this one's to fill (D-3, audit M1).
        probe = cast("ApiKeyInfo", session.probe)
        _check_identity(hass, entry, probe)
        await takeover.async_adopt_if_needed(hass, entry)
        # connect() returned, so the pass's structure is set too.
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
        await hass.config_entries.async_forward_entry_setups(entry, entry_helpers.PLATFORMS)
        forwarded = True
        await takeover.async_finish_after_platforms(hass, entry, runtime.plan)
        await dynamic.async_watch_structure(hass, entry)
        await session.start_updates()
        await value_links.async_setup_value_links(hass, entry)
        await unsupported.async_setup_unsupported(hass, entry)
        coordinator.async_setup_health(hass, entry)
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
        async_note_legacy_entry(hass, entry.entry_id)
        await async_setup_legacy_event_bridge(hass, entry)
    except LoxoneError as err:
        # The library sets the probe before any login, so a swapped box that
        # also refuses the stored credentials is still recognised by its serial
        # (audit P.2 M-2): the replaced card is the user's way out, not reauth,
        # whose serial check would only abort.
        if (refused_by := session.probe) is not None:
            _check_identity(hass, entry, refused_by, cause=err)
        if forwarded:
            # A retry forwards again; platforms left loaded would refuse that.
            await hass.config_entries.async_unload_platforms(entry, entry_helpers.PLATFORMS)
        if isinstance(err, LoxoneAuthError):
            key = _auth_failure_key(err)
            if key == "user_blocked":
                raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="user_blocked") from err
            if key == "user_disabled":
                raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="user_disabled") from err
            raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="invalid_auth") from err
        if isinstance(err, LoxoneUnsupportedError) and err.reason == entry_helpers.FIRMWARE_BELOW_FLOOR:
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
    await hass.config_entries.async_unload_platforms_or_raise(entry, entry_helpers.PLATFORMS)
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
    async_note_legacy_entry(hass, entry.entry_id, unloading=True)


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
        async with asyncio.timeout(entry_helpers.KILL_TOKEN_TIMEOUT):
            await session.connect()
            await session.kill_token()
    except (LoxoneError, TimeoutError) as err:
        _LOGGER.debug("The Miniserver token could not be revoked (%s); the entry is removed anyway", type(err).__name__)
    finally:
        await session.close()
        drop_auth_failure_ledger(hass, entry.entry_id)


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: LoxoneConfigEntry, device: AnyDeviceEntry
) -> bool:
    """Let the user delete a device that is no longer in the structure (WP-B.25, ``foundation.md`` §1.3).

    One-line delegation: the judgement (present control refused, hub always
    refused) lives in :mod:`.stale`.
    """
    return _remove_config_entry_device(hass, entry, device)
