"""Device-registry shapes and the area rule: the hub (WP-B.3), the control devices (WP-B.5).

Every device info here is Home Assistant 2026.11's ``DeviceInfo`` **dataclass**,
built with keyword fields and read with attributes, never a dict literal
(``foundation.md`` §1.2). A field this module does not set reads ``UNDEFINED``
(which is truthy: test it with ``is UNDEFINED``) and never reaches the registry.

**Device model (owner decision D13, I-D1 ruled 2026-11-05;
``docs/decisions/B.5-device-model.md``).** One main device per control,
``(loxone_miniserver, <uuidAction>)``, ``via_device_id`` the hub. A sub-control
with no device of its own in the legacy record — a ``LightControllerV2`` circuit
above all — **rides its parent control's device** and gets none: no child device
is created and no ``ChildDeviceInfo`` is built here, because ``storage-layout.md``
§2 lists no part that already has a device. Window-monitor contacts are one main
device per contact (``binary_sensor.md`` §4). Lookups use
``async_get_device_by_identifier`` only, and a device's entry is read as
``DeviceEntry.config_entry_id``, never ``config_entries``.

**Areas (``foundation.md`` §1.4).** ``suggested_area`` is never set — Home
Assistant applies it unconditionally at creation, which would bypass the entry's
``create_areas`` option. :func:`async_setup_control_devices` applies the room's area
itself and remembers what it applied, per device, in an entry-scoped store
written in the same pass.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final, Protocol

from aioloxone.controls.energy import Meter, MeterType
from aioloxone.structure import MiniserverType, software_version_string
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.storage import Store
from yarl import URL

from .const import (
    CONF_CREATE_AREAS,
    CONF_HOST,
    CONF_PORT,
    CONF_SSL,
    DEFAULT_CREATE_AREAS,
    DEFAULT_SSL,
    DOMAIN,
    MANUFACTURER,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from aioloxone.structure import Control, Structure
    from aioloxone.transport import ApiKeyInfo
    from homeassistant.const import Platform
    from homeassistant.core import HomeAssistant

    from .runtime import LoxoneConfigEntry, LoxoneRuntime

#: The area record's store (``foundation.md`` §1.4): ``{"applied": {device id: area id}}``.
AREA_STORE_VERSION: Final = 1

#: The hub model when the type code names no known generation — never blank, so
#: a taken-over user keeps a model on the device page (``foundation.md`` §1.2;
#: legacy devices stored this literal, ``storage-layout.md`` §2).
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


def miniserver_url(data: Mapping[str, Any]) -> URL:
    """Return the Miniserver's own base address from an entry's ``data``.

    The scheme follows the entry's TLS choice (``CONF_SSL``), never the port:
    port 443 may be plain HTTP [O R4 §2.1, WP-B.4 evidence table]. The same URL
    is the session's dial address and the hub's ``configuration_url``.
    """
    scheme = "https" if data.get(CONF_SSL, DEFAULT_SSL) else "http"
    return URL.build(scheme=scheme, host=str(data[CONF_HOST]), port=int(data[CONF_PORT]))


def hub_model(generation: MiniserverType) -> str:
    """Return the hub's ``model`` from the generation the structure layer classified.

    ``aioloxone`` maps ``msInfo.miniserverType`` (codes ``0``-``4``) to the five
    documented names (library ``structure.md`` SR-3.2); its ``UNKNOWN`` member,
    for any other code, becomes the plain :data:`PLAIN_MODEL` label instead of
    the library's "Unknown type" text (``foundation.md`` §1.2). The table itself
    is the library's; whether the app shows the same labels is ``LC-R.5a-11``.
    """
    if generation is MiniserverType.UNKNOWN:
        return PLAIN_MODEL
    return generation.value


def hub_device_info(probe: ApiKeyInfo, structure: Structure, entry: LoxoneConfigEntry) -> DeviceInfo:
    """Return the hub device's ``DeviceInfo`` (``foundation.md`` §1.2, closed by WP-G.10).

    * identifier ``(loxone_miniserver, <serial>)`` with the probe's ``snr``
      **verbatim** — never ``msInfo.serialNr``, which is no identity source;
    * **no** ``connections``: no MAC, no IP (owner decision O1);
    * ``sw_version`` from the probe's ``version`` through the library's
      ``software_version_string`` — the probe is the only firmware source;
    * ``name`` from ``msInfo.msName`` (the entry title when the file has none);
    * ``configuration_url`` from the entry's host, port and TLS choice;
    * no ``suggested_area``: areas are set through ``foundation.md`` §1.4 only.
    """
    info = structure.ms_info
    return DeviceInfo(
        identifiers={(DOMAIN, probe.serial)},
        manufacturer=MANUFACTURER,
        model=hub_model(info.generation),
        name=info.ms_name if info.ms_name is not None else entry.title,
        serial_number=probe.serial,
        sw_version=software_version_string(probe.version),
        configuration_url=str(miniserver_url(entry.data)),
    )


# ------------------------------------------------------------------ control devices


class NamedPart(Protocol):
    """A window-monitor contact as the binary-sensor platform (B.13) hands it over."""

    @property
    def uuid(self) -> str:
        """The contact's own uuid — its device identifier value."""

    @property
    def name(self) -> str:
        """The contact's name — its device name."""


def device_control(control: Control, structure: Structure) -> Control:
    """Return the control whose device an entity of ``control`` rides (I-D1, ``foundation.md`` §1.2).

    A top-level control owns its device. A sub-control rides its parent's
    device — a lighting-controller circuit is the controller's — so the parent
    is returned; a sub-control whose parent is missing from the structure falls
    back to itself rather than to no device.
    """
    if control.parent is None:
        return control
    parent = structure.all_controls.get(control.parent)
    return control if parent is None else parent


def control_device_info(control: Control, runtime: LoxoneRuntime) -> DeviceInfo:
    """Return the main device of one control (``foundation.md`` §1.2).

    Identifier ``(loxone_miniserver, <uuidAction>)`` (the value is frozen, the
    namespace is this integration's), ``name`` the control's **own** name,
    ``model`` the Loxone control type string, ``manufacturer`` Loxone,
    ``via_device_id`` the hub. No ``suggested_area``, no serial, no connections.
    Pass the control **whose device it is** (:func:`device_control`), never a
    part riding on it.
    """
    return DeviceInfo(
        identifiers={(DOMAIN, control.uuid_action)},
        name=control.name,
        manufacturer=MANUFACTURER,
        model=meter_model(control),
        via_device_id=runtime.hub_device_id,
    )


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


def claim_unique_id(hass: HomeAssistant, platform: Platform, uid: str, entry_id: str) -> bool:  # noqa: ARG001
    """Answer the duplicate-uuid guard: may this entry build ``uid`` on ``platform``.

    True today. WP-C.4 implements the guard of R8 §3 (guard 1: an id already
    registered to *another* entry of this domain is skipped and raises the
    ``duplicate_uuid_across_miniservers`` issue — a copied project).

    Asked while the entry is planned (:func:`.platform_setup.plan_entry`):
    before any device exists, and again on every re-plan (each setup, and
    WP-B.25's structure changes) — so the implementation, its repair issue
    included, must be idempotent.
    """
    return True


async def async_setup_control_devices(
    hass: HomeAssistant,
    entry: LoxoneConfigEntry,
    controls: Iterable[Control],
    *,
    create_areas: bool | None = None,
) -> dict[str, int]:
    """Create the device of every control that gets an entity, then run the area pass.

    Runs once per setup, after the hub device and before the platforms are
    forwarded (``foundation.md`` §1.2/§3 order), so every entity names a device
    that already exists and a riding entity can never create, rename or re-model
    one. ``controls`` are device-owning controls (:func:`device_control`).

    ``create_areas`` overrides the entry's ``areas`` option for **this run
    only** (the C.6 ``loxone.sync_areas`` alias, ``services-and-events.md``
    §1); ``None`` keeps the option as the rule. The return reports what the
    area pass applied, which is what that alias answers with.
    """
    runtime = entry.runtime_data
    registry = dr.async_get(hass)
    pairs = []
    for control in controls:
        device = registry.async_get_or_create_from_info(
            config_entry_id=entry.entry_id, device_info=control_device_info(control, runtime)
        )
        pairs.append((device, control))
    return await _async_apply_area_pass(hass, entry, registry, pairs, create_areas=create_areas)


async def async_apply_room_areas(hass: HomeAssistant, entry: LoxoneConfigEntry, controls: Iterable[Control]) -> None:
    """Run the area rule of ``foundation.md`` §1.4 again for controls that already have devices.

    WP-B.25's structure-change pass calls this for the device-owning controls
    whose entry moved: a room change moves a machine-placed device to the new
    room's area, and anything the owner placed stays put. A control whose
    device does not (or no longer) exists is skipped.
    """
    registry = dr.async_get(hass)
    pairs = []
    for control in controls:
        device = registry.async_get_device_by_identifier((DOMAIN, control.uuid_action), entry.entry_id)
        if device is not None:
            pairs.append((device, control))
    await _async_apply_area_pass(hass, entry, registry, pairs)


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
