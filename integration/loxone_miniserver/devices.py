"""Describe and register Miniserver hub and control devices."""

import logging
from typing import TYPE_CHECKING, Any, Final, Protocol

from aioloxone.controls.energy import Meter, MeterType
from aioloxone.structure import MiniserverType, software_version_string
from homeassistant.const import CONF_HOST, CONF_PORT, CONF_SSL
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.storage import Store
from homeassistant.util.hass_dict import HassKey
from yarl import URL

from .const import CONF_CREATE_AREAS, DEFAULT_CREATE_AREAS, DEFAULT_SSL, DOMAIN, MANUFACTURER
from .hardware_ids import mask_hardware_ids, opaque_id

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from aioloxone import ApiKeyInfo
    from aioloxone.structure import Control, Structure
    from homeassistant.const import Platform
    from homeassistant.core import HomeAssistant

    from .runtime import LoxoneConfigEntry, LoxoneRuntime

_LOGGER = logging.getLogger(__name__)


#: The area record's store (``foundation.md`` §1.4): ``{"applied": {device id: area id}}``.
AREA_STORE_VERSION: Final = 1

#: Fallback model when the Miniserver generation is unknown.
PLAIN_MODEL = "Miniserver"


#: The word every meter's model ends with (``sensor.md`` §2.1).
METER_MODEL_SUFFIX: Final = "Meter"


def meter_model(control: Control) -> str:
    """Return the device model of one block (``sensor.md`` §2.1).

    For every block but a ``Meter`` that is the control type, unchanged. For a
    meter it is the control type too, unless the block carries the document's
    ``legacy`` label for old meter objects or a free-form ``details.type`` text
    (``MeterType.from_details`` classes both as legacy): then the model is that
    text with only its first letter in upper case — the rest of the text kept as
    the block spells it — followed by a space and the word ``Meter``. The
    composition is literal on purpose: the string sits on the device card, where
    the owner reads their own text back, and a meter without the detail stays
    ``Meter``. [I] the exact spelling is user-visible data → ``LC-R.5a-11``.
    """
    if not isinstance(control, Meter) or control.meter_type is not MeterType.LEGACY:
        return control.type
    text = control.details.get("type")
    if not isinstance(text, str) or not (text := text.strip()):
        return control.type
    return f"{text[:1].upper()}{text[1:]} {METER_MODEL_SUFFIX}"


def _model_of(control: Control) -> str:
    """Return the model name for the control device."""
    return meter_model(control)  # feature: meter_model
    return control.type  # feature: !meter_model


def miniserver_url(data: Mapping[str, Any]) -> URL:
    """Build the Miniserver base URL from the connection settings."""
    scheme = "https" if data.get(CONF_SSL, DEFAULT_SSL) else "http"
    return URL.build(scheme=scheme, host=str(data[CONF_HOST]), port=int(data[CONF_PORT]))


def hub_model(generation: MiniserverType) -> str:
    """Return the hub model name for the identified hardware generation."""
    if generation is MiniserverType.UNKNOWN:
        return PLAIN_MODEL
    return generation.value


def hub_device_info(probe: ApiKeyInfo, structure: Structure, entry: LoxoneConfigEntry) -> DeviceInfo:
    """Describe the hub using the identity and firmware reported by the probe."""
    info = structure.ms_info
    return DeviceInfo(
        identifiers={(DOMAIN, probe.serial)},
        # DHCP uses this connection to track address changes.  # feature: dhcp_mac_comment
        # The Miniserver's serial is its MAC address.
        connections={(CONNECTION_NETWORK_MAC, probe.serial)},
        manufacturer=MANUFACTURER,
        model=hub_model(info.generation),
        name=info.ms_name if info.ms_name is not None else entry.title,
        serial_number=probe.serial,
        sw_version=software_version_string(probe.version),
        configuration_url=str(miniserver_url(entry.data)),
    )


class NamedPart(Protocol):
    """Describe a window monitor contact."""

    @property
    def uuid(self) -> str:
        """Return the contact UUID used to identify its device."""

    @property
    def name(self) -> str:
        """Return the name of the contact device."""


def device_control(control: Control, structure: Structure) -> Control:
    """Use the parent device for a sub-control when its parent is present."""
    return structure.all_controls.get(control.parent, control) if control.parent is not None else control


def control_device_info(control: Control, runtime: LoxoneRuntime) -> DeviceInfo:
    """Describe the main device for a control, including its initial area suggestion."""
    info = DeviceInfo(
        identifiers={(DOMAIN, control.uuid_action)},
        name=control.name,
        manufacturer=MANUFACTURER,
        model=_model_of(control),
    )
    info.via_device_id = runtime.hub_device_id
    if (room := control.room) is not None and room.name:  # feature: !async_apply_room_areas
        info.suggested_area = room.name
    return info


def contact_device_info(contact: NamedPart, runtime: LoxoneRuntime, *, monitor: Control) -> DeviceInfo:
    """Return the device of one window-monitor contact (``binary_sensor.md`` §4).

    One main device per contact, keyed by the **contact's** uuid and named after
    it — several monitors report the same contact, so a monitor-keyed device would
    fragment. A contact that shares its uuid with a real control uses that
    control's device instead. ``model`` is the reporting monitor's type (the
    legacy devices stored ``WindowMonitor`` for "a window monitor and its parts",
    ``storage-layout.md`` §2).
    """
    for control in runtime.structure.all_controls.values():
        if contact.uuid in (control.uuid, control.uuid_action):
            return control_device_info(device_control(control, runtime.structure), runtime)
    return DeviceInfo(
        identifiers={(DOMAIN, contact.uuid)},
        name=contact.name,
        manufacturer=MANUFACTURER,
        model=monitor.type,
        via_device_id=runtime.hub_device_id,
    )


#: Which ``(entry id, unique id)`` pairs of this install have already had the
#: duplicate-uuid warning logged: once per pair, not once per plan pass.
_DUPLICATE_LOGGED: HassKey[set[tuple[str, str]]] = HassKey(f"{DOMAIN}_duplicate_uuid_logged")


def duplicate_issue_prefix(entry_id: str) -> str:
    """Return what every duplicate-uuid issue id of one entry starts with (``services-and-events.md`` §4)."""
    return f"duplicate_uuid_across_miniservers_{entry_id}_"


def duplicate_issue_id(entry_id: str, uid: str) -> str:
    """Return the issue id of one duplicate uuid on one entry.

    Home Assistant puts every issue id of the domain into every diagnostics
    download, so the id carries a digest: the uuid itself can end in a
    Miniserver's hardware address.
    """
    return f"{duplicate_issue_prefix(entry_id)}{opaque_id(uid)}"


def claim_unique_id(hass: HomeAssistant, platform: Platform, uid: str, entry_id: str) -> bool:
    """Answer the duplicate-uuid guard: may this entry build ``uid`` on ``platform``.

    Guard 1 of R8 §3 (copied Loxone projects: the last block of a Loxone uuid
    carries the MAC of the Miniserver the project was created on, so a copied
    project repeats every uuid on the second Miniserver): when
    ``(domain, loxone_miniserver, uid)`` is registered to **another** config
    entry, this entry skips the entity — and creates no device for it either,
    because the hook is asked during planning (:func:`.platform_setup.plan_entry`)
    — and raises the ``duplicate_uuid_across_miniservers`` repair naming the
    control and the other entry, once at warning in the log.

    Skipping is the only safe direction (decision A, D16: ids stay verbatim,
    so nothing here may rename the id to escape the clash); registering it
    anyway would not duplicate the entity but **steal** it — core's
    ``async_get_or_create`` reuses an existing ``(domain, platform, unique id)``
    record and updates it to the requesting config entry [D core,
    ``entity_registry.py:1640-1656`` (2026.11.0)], which would hand the other
    Miniserver's history to this one on every boot.

    Idempotent (asked again on every re-plan, ``foundation.md`` §1.3 pass
    included): the issue is entry-scoped and replaced unchanged while the
    clash stands; when the id stops being held elsewhere, the stale card is
    deleted. An id this entry already owns, or nobody owns, claims cleanly —
    a removed entry's records are cleared by core as it goes, so the fresh
    plan of a replacement finds them free and core reuses them, entity id and
    history included.
    """
    registry = er.async_get(hass)
    holder_id = registry.async_get_entity_id(str(platform), DOMAIN, uid)
    holder = registry.async_get(holder_id) if holder_id is not None else None
    owner_id = holder.config_entry_id if holder is not None else None
    if holder is not None and owner_id is not None and owner_id != entry_id:
        other = hass.config_entries.async_get_entry(owner_id)
        issue_key = duplicate_issue_id(entry_id, uid)
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_key,
            config_entry_id=entry_id,
            is_fixable=False,
            is_persistent=False,
            issue_domain=DOMAIN,
            severity=ir.IssueSeverity.WARNING,
            translation_key="duplicate_uuid_across_miniservers",
            translation_placeholders={
                # The control's name as the first Miniserver reports it: a
                # copied project names the same control, so the taken record's
                # own name is the name of the control this entry skips.
                "control": holder.name or holder.original_name or holder.entity_id,
                "unique_id": mask_hardware_ids(uid),
                "other_entry": other.title if other is not None else owner_id,
            },
        )
        logged: set[tuple[str, str]] = hass.data.setdefault(_DUPLICATE_LOGGED, set())
        if (entry_id, uid) not in logged:
            logged.add((entry_id, uid))
            _LOGGER.warning(
                "Skipping %s %s of entry %s: the unique id %s is already served by %s of entry %r;"
                " two Miniservers on a copied project cannot share one id (fix the repair for details)",
                platform,
                uid,
                entry_id,
                uid,
                holder.entity_id,
                owner_id,
            )
        return False
    issue_key = duplicate_issue_id(entry_id, uid)
    if (DOMAIN, issue_key) in ir.async_get(hass).issues:
        ir.async_delete_issue(hass, DOMAIN, issue_key)  # the clash is gone: retire this package's card
    return True


async def async_setup_control_devices(
    hass: HomeAssistant,
    entry: LoxoneConfigEntry,
    controls: Iterable[Control],
    *,
    create_areas: bool | None = None,
) -> None:
    """Register devices for controls that have planned entities."""
    runtime = entry.runtime_data
    registry = dr.async_get(hass)
    for control in controls:
        registry.async_get_or_create_from_info(
            config_entry_id=entry.entry_id, device_info=control_device_info(control, runtime)
        )
    await async_apply_room_areas(hass, entry, controls, create_areas=create_areas)  # feature: async_apply_room_areas


async def async_apply_room_areas(
    hass: HomeAssistant,
    entry: LoxoneConfigEntry,
    controls: Iterable[Control],
    *,
    create_areas: bool | None = None,
) -> dict[str, int]:
    """Run the area rule of ``foundation.md`` §1.4 again for controls that already have devices.

    WP-B.25's structure-change pass calls this for the device-owning controls
    whose entry moved: a room change moves a machine-placed device to the new
    room's area, and anything the owner placed stays put. A control whose
    device does not (or no longer) exists is skipped. ``create_areas`` lets the
    C.6 ``loxone.sync_areas`` alias override the entry's option for one run;
    the return reports what the pass applied.
    """
    registry = dr.async_get(hass)
    pairs = []
    for control in controls:
        device = registry.async_get_device_by_identifier((DOMAIN, control.uuid_action), entry.entry_id)
        if device is not None:
            pairs.append((device, control))
    return await _async_apply_area_pass(hass, entry, registry, pairs, create_areas=create_areas)


async def async_seed_room_areas(hass: HomeAssistant, entry: LoxoneConfigEntry, seeds: Mapping[str, str]) -> None:
    """Remember taken-over devices as machine-placed for the area rule (``foundation.md`` §1.4).

    The seeding API for WP-C.3: for each taken-over device whose area equals
    the legacy integration's room-derived name, :meth:`adopt` calls this with
    ``{device id: area id}`` so the record holds exactly what the registry
    shows — the next area pass then treats the room as the truth again
    (``storage-layout.md`` §4 "seed the area bookkeeping"). Any other area is
    owner-placed: C.3 leaves it out and the rule never touches it again. The
    order is adopt → seed → review → cleanup (K-17). Whether a taken-over
    house really carries the room-derived area names is ``LC-I.F7-2`` — C.3
    seeds only where the equality holds.
    """
    store: Store[dict[str, dict[str, str]]] = Store(hass, AREA_STORE_VERSION, area_store_key(entry.entry_id))
    record = ((await store.async_load()) or {}).get("applied", {})
    record.update(seeds)
    await store.async_save({"applied": record})


async def _async_apply_area_pass(
    hass: HomeAssistant,
    entry: LoxoneConfigEntry,
    registry: dr.DeviceRegistry,
    pairs: list[tuple[dr.DeviceEntry, Control]],
    *,
    create_areas: bool | None = None,
) -> dict[str, int]:
    """One ``foundation.md`` §1.4 pass over (device, control) pairs, persisting the record when it moved.

    ``create_areas`` (when not ``None``) overrides the entry's option for this
    run only — the C.6 alias (§1) honours the call's own ``create_areas``
    field; the automatic pass never passes it. The returned dict reports what
    the pass applied: how many devices moved and how many areas it created.
    """
    store: Store[dict[str, dict[str, str]]] = Store(hass, AREA_STORE_VERSION, area_store_key(entry.entry_id))
    record = ((await store.async_load()) or {}).get("applied", {})
    create = entry.options.get(CONF_CREATE_AREAS, DEFAULT_CREATE_AREAS) if create_areas is None else create_areas
    areas_before = len(list(ar.async_get(hass).async_list_areas()))
    # One count per device the pass moved (review L1, probe P5: round 1 reported
    # int(changed) — a 1 no matter whether one device or twenty-five moved).
    moved = sum(
        _apply_room_area(hass, entry, registry, device, control, record, create_areas=create)
        for device, control in pairs
    )
    if moved:
        await store.async_save({"applied": record})
    areas_after = len(list(ar.async_get(hass).async_list_areas()))
    return {"devices_moved": moved, "areas_created": max(areas_after - areas_before, 0)}


def area_store_key(entry_id: str) -> str:
    """Return the storage key of one entry's area record (``.storage/loxone_miniserver.areas.<entry id>``)."""
    return f"{DOMAIN}.areas.{entry_id}"


def _apply_room_area(  # noqa: PLR0913 - the registries and the record travel together
    hass: HomeAssistant,
    entry: LoxoneConfigEntry,  # noqa: ARG001 - kept for the pass's uniform call shape (C.6 review)
    registry: dr.DeviceRegistry,
    device: dr.DeviceEntry,
    control: Control,
    record: dict[str, str],
    *,
    create_areas: bool,
) -> bool:
    """``foundation.md`` §1.4 for one device; return whether the record changed.

    * no area → the room's area (created only when ``create_areas`` allows —
    the entry's option for the automatic pass, the call's field for the C.6
    alias run);
    * exactly what was last applied → the room is the truth again;
    * anything else → an owner placed the device: never touched again.
    """
    if control.room is None or not control.room.name:
        return False
    if device.area_id is not None and record.get(device.id) != device.area_id:
        return False
    areas = ar.async_get(hass)
    area = areas.async_get_area_by_name(control.room.name)
    if area is None:
        if not create_areas:
            return False
        area = areas.async_create(control.room.name)
    if device.area_id == area.id and record.get(device.id) == area.id:
        return False
    registry.async_update_device(device.id, area_id=area.id)
    record[device.id] = area.id
    return True
