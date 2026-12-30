"""Integrate Loxone Miniserver with Home Assistant."""

from typing import TYPE_CHECKING, cast

from aioloxone import ErrorReason, LoxoneAuthError, LoxoneError, LoxoneUnsupportedError
from aioloxone.structure import MINIMUM_SUPPORTED_FIRMWARE
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.storage import Store

from . import extension, features
from .const import (
    CONF_SHOW_NFC_USER_NAMES,
    CONF_TOKEN,
    CONFIG_ENTRY_MINOR_VERSION,
    CONFIG_ENTRY_VERSION,
    DOMAIN,
    PLATFORMS,
)
from .devices import AREA_STORE_VERSION, area_store_key, async_setup_control_devices, hub_device_info
from .entry import (
    KILL_TOKEN_TIMEOUT,
    SessionEvents,
    async_probe_entry,
    async_revoke_stored,
    async_run_session,
    auth_failure_key,
    build_session,
)
from .exceptions import (
    CannotConnectError,
    FirmwareUnsupportedError,
    MiniserverReplacedError,
    UnknownEntryVersionError,
)
from .platform_setup import async_remove_unplanned, device_controls, plan_entry
from .registry import async_get_schemas
from .runtime import LoxoneRuntime, drop_auth_failure_ledger
from .serial import same_serial

if TYPE_CHECKING:
    from aioloxone import ApiKeyInfo
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.device_registry import AnyDeviceEntry
    from homeassistant.helpers.typing import ConfigType

    from .runtime import LoxoneConfigEntry

#: Every Miniserver is configured through a config entry.
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

#: The minor version that made NFC user names opt-in (SECFIX-I3); later bumps never set it.
_MINOR_NFC_NAMES_OPT_IN = 2


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:  # noqa: ARG001
    """Set the domain up: the actions live here, every Miniserver is a config entry."""
    await features.async_prepare_domain(hass)  # feature: features
    features.setup_domain(hass)  # feature: features
    return True


def _check_identity(
    entry: LoxoneConfigEntry,
    probe: ApiKeyInfo,
    *,
    repair_hass: HomeAssistant,
    cause: LoxoneError | None = None,
) -> None:
    """Reject a Miniserver whose serial differs from the configured serial."""
    if not same_serial(probe.serial, entry.unique_id):
        features.identity_mismatch(repair_hass, entry, probe.serial)  # feature: repair_hass
        raise MiniserverReplacedError from cause


async def async_setup_entry(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Connect to the Miniserver and set up its hub and platforms."""
    session = build_session(
        hass,
        entry,
        structure_store=features.structure_store(hass, entry.entry_id),  # feature: features
    )
    events = SessionEvents(hass, entry, session)
    # Home Assistant also runs these callbacks if setup fails.
    entry.async_on_unload(session.close)
    entry.async_on_unload(session.subscribe_events(events.handle))
    forwarded = False
    try:
        _check_identity(
            entry,
            await async_probe_entry(hass, entry.data),
            repair_hass=hass,  # feature: repair_hass
        )
        await session.connect()
        # Check the serial before registering devices or forwarding platforms.
        probe = cast("ApiKeyInfo", session.probe)
        _check_identity(
            entry,
            probe,
            repair_hass=hass,  # feature: repair_hass
        )
        features.identity_confirmed(hass, entry)  # feature: features
        structure = session.structure
        schemas = await async_get_schemas(hass)
        hub = dr.async_get(hass).async_get_or_create_from_info(
            config_entry_id=entry.entry_id, device_info=hub_device_info(probe, structure, entry)
        )
        runtime = LoxoneRuntime(
            session=session,
            structure=structure,  # feature: runtime_structure
            hub_device_id=hub.id,
            serial=probe.serial,  # feature: runtime_serial
            plan=plan_entry(
                structure,
                schemas,
                claim_hass=hass,  # feature: claim_unique_id
                config_entry=entry,  # feature: plan_options
            ),
        )
        events.runtime = runtime
        entry.runtime_data = runtime
        async_remove_unplanned(hass, entry, runtime.plan)  # feature: async_remove_unplanned
        await async_setup_control_devices(hass, entry, device_controls(runtime.plan.entities))
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
        forwarded = True
        # Starting updates can deliver the first mood list before the call returns.
        await extension.current().after_platforms(hass, entry)  # feature: extension
        await features.async_before_updates(hass, entry)  # feature: features
        await session.start_updates()
        await features.async_after_updates(hass, entry)  # feature: features
        await extension.current().after_start(hass, entry)  # feature: extension
    except LoxoneError as err:
        # The probe reports the serial before login, even if authentication fails.
        if (refused_by := session.probe) is not None:
            _check_identity(
                entry,
                refused_by,
                cause=err,
                repair_hass=hass,  # feature: repair_hass
            )
        if forwarded:
            # Release the forwarded platforms so the next setup attempt can forward them again.
            await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
        if isinstance(err, LoxoneAuthError):
            key = auth_failure_key(err)
            if key == "user_blocked":
                raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="user_blocked") from err
            if key == "user_disabled":
                raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="user_disabled") from err
            raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="invalid_auth") from err
        if isinstance(err, LoxoneUnsupportedError) and err.reason == ErrorReason.FIRMWARE_BELOW_FLOOR:
            features.firmware_refused(hass, entry)  # feature: features
            floor = ".".join(str(part) for part in MINIMUM_SUPPORTED_FIRMWARE)
            raise FirmwareUnsupportedError(floor) from err
        raise CannotConnectError from err
    entry.async_create_background_task(hass, async_run_session(session), name=f"{DOMAIN} session {entry.entry_id}")


async def async_unload_entry(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Unload the entry's platforms."""
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)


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
    if entry.minor_version < _MINOR_NFC_NAMES_OPT_IN:
        # Entries from before 1.2 keep their NFC names; an explicit choice wins.
        options = {CONF_SHOW_NFC_USER_NAMES: True, **entry.options}
        hass.config_entries.async_update_entry(entry, options=options)
    if entry.minor_version < CONFIG_ENTRY_MINOR_VERSION:
        hass.config_entries.async_update_entry(entry, minor_version=CONFIG_ENTRY_MINOR_VERSION)


async def _async_remove_area_store(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Delete the entry's §1.4 area record (``foundation.md`` §1.4)."""
    await Store[dict[str, object]](hass, AREA_STORE_VERSION, area_store_key(entry.entry_id)).async_remove()


async def async_remove_entry(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Revoke the stored token when the entry is removed."""
    await _async_remove_area_store(hass, entry)  # feature: _async_remove_area_store
    await features.async_remove_entry(hass, entry.entry_id)  # feature: features
    if CONF_TOKEN not in entry.data:
        drop_auth_failure_ledger(hass, entry.entry_id)
        return
    try:
        await async_revoke_stored(hass, entry, budget=KILL_TOKEN_TIMEOUT)
    finally:
        drop_auth_failure_ledger(hass, entry.entry_id)


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: LoxoneConfigEntry, device: AnyDeviceEntry
) -> bool:
    """Let the user delete a device that is no longer in the structure (WP-B.25, ``foundation.md`` §1.3).

    One-line delegation: the judgement (present control refused, hub always
    refused) lives in :mod:`.stale`, which joins through :mod:`.features`;
    without it no device is deletable.
    """
    return features.remove_device(hass, entry, device)


# Load feature modules in Home Assistant's import executor.
features.load()  # feature: features
