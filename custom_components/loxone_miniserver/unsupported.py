"""Unsupported controls: one diagnostic sensor each, plus the debug line and diagnostics section.

WP-B.26. A *visualised* control whose **type** has no registry row at all
(``.registry.type_unsupported_controls`` — the type-level reading of "no schema",
the same split ``scripts/gen_supported.py`` makes) is not dropped in silence: on the
control's own device it gets **one** diagnostic sensor, disabled by default (WP-B.26
card goal 1; ``docs/spec/entities/sensor.md`` §8.1), whose state is the Loxone type
string and whose attributes list the control's **state names** — not values. A control
of a *known* type whose own instance builds nothing (an empty ``Radio``, a
``WindowMonitor`` whose entity is its contacts) is supported, not unsupported, and
grows no sensor — the sensor list is by type, not by instance. Unique id
``<uuidAction>-unsupported`` (``storage-layout.md`` §3 "New ids", pre-registered by
B.5 as ``("-unsupported", ANY_CONTROL)``); the frozen bare ``<uuidAction>`` shape is
never used here. A control with an empty type is "do not visualise" [D Structure File
v17 p. 15, R4 §2.9] and is skipped silently — :func:`.registry.type_unsupported_controls`
never lists one either.

**No repair issue** (WP-B.26 card goal 2, ``services-and-events.md`` §4: repairs are
for user-fixable problems, and an unknown block is the vendor's, not the owner's).
The only user-facing trace **today** is **one debug log line per type**:
:func:`async_update_unsupported_debug` logs that line and returns the **diagnostics
section** — per type the control count, its state names and a copyable **redacted
structure snippet** (:func:`structure_snippet`). WP-B.29 owns the diagnostics export
and will call this function and embed the section; until it ships the section is
consumed by the tests only. The snippet's redaction is the **shape reduction
itself, done here (local redaction)**: every value becomes its JSON type name, and
only schema-shaped details keys survive — uuid-, space-, symbol- and digit-shaped
keys collapse to a fixed ``<key>`` stand-in (card: "details keys and value types, no
names, rooms, uuids or values beyond enums"). The finished payload then also passes
through the library's one redaction rule set (``aioloxone.redaction``,
CG-G10-9/CG-F12-9) as a **backstop** for marked personal fields; that hook refuses a
raw whole ``details`` block (CG-G10-6 rule 3), which is exactly why the reduced shape
travels under ``detail_shape`` — a shape map, not the refused raw block, and no raw
details is ever handed to the hook.

Like ``value_links.py`` (its ``SCHEMAS`` note), **no registry row is added**: a row is
chosen by control type, and "unsupported" is exactly *no* row for the type — a row
here would make every control matched and empty the very list this module reads. The
sensors arrive through ``runtime.add_entities`` the way WP-B.27 adds its link sensors.

The exclusion set of the selective import (:mod:`.selective`, WP-B.26 goal 3) is
honoured: an excluded control gets no unsupported sensor either, and the stale sweep
in :func:`async_setup_unsupported` removes what an earlier load built.
"""

import json
import logging
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

from aioloxone.redaction import (
    redacted_payload as redacted_payload,  # noqa: PLC0414 - as-import: re-exports the hook so tests can spy on this module's use of it
)
from homeassistant.components.sensor import SensorEntity, SensorEntityDescription
from homeassistant.const import EntityCategory, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from . import selective, unique_ids
from .const import DOMAIN
from .devices import async_setup_control_devices, device_control
from .entity import LoxoneEntity, LoxoneEntityDescription
from .features import Feature

if TYPE_CHECKING:
    from aioloxone.structure import Control, Structure

    from .registry import ControlSchema
    from .runtime import LoxoneConfigEntry

_LOGGER = logging.getLogger(__name__)

#: ``unsupported`` adds **no** registry row, so ``sensor.py``'s B.5 import line
#: stays empty by design (the module docstring says why): a row would make every
#: control matched and empty the unmatched list this module reads.
SCHEMAS: tuple[ControlSchema, ...] = ()

#: The frozen new-id suffix of ``storage-layout.md`` §3 (registered by B.5 as
#: ``("-unsupported", ANY_CONTROL)``, built by :func:`.unique_ids.new_id`).
UNSUPPORTED_SUFFIX: Final = "-unsupported"


def _state_names(control: Control) -> list[str]:
    """Return the control's state names, sorted: the sensor's one extra attribute."""
    return sorted(control.states)


def _type_of(control: Control, _values: Mapping[str, Any]) -> str:
    """``value_fn``: the sensor's state is the Loxone type string (card goal 1)."""
    return control.type


def _listing(control: Control, _values: Mapping[str, Any]) -> Mapping[str, Any]:
    """``attrs_fn``: the state *names* — what the block publishes, values excluded."""
    return {"states": _state_names(control)}


def _unsupported_id(control: Control) -> str:
    """``unique_id_fn``: ``<uuidAction>-unsupported`` (``storage-layout.md`` §3, §8.1)."""
    return unique_ids.new_id(control.uuid_action, UNSUPPORTED_SUFFIX, control.type)


@dataclass(frozen=True, kw_only=True)
class UnsupportedSensorDescription(LoxoneEntityDescription, SensorEntityDescription):
    """The diagnostic sensor's description (both bases, the platform pattern)."""


#: The one description every unsupported-control sensor shares: static value, static
#: attributes, no state subscription, diagnostic and **disabled by default** (card
#: goal 1). Not a :class:`.registry.ControlSchema` row — see the module docstring.
UNSUPPORTED_SCHEMA: Final = UnsupportedSensorDescription(
    key="unsupported",
    translation_key="unsupported_control",
    entity_category=EntityCategory.DIAGNOSTIC,
    entity_registry_enabled_default=False,
    state_keys=(),
    unique_id_fn=_unsupported_id,
    value_fn=_type_of,
    attrs_fn=_listing,
)


class UnsupportedControlSensor(LoxoneEntity, SensorEntity):
    """One unsupported control as a diagnostic sensor: state = the Loxone type.

    The entity name comes from the ``unsupported_control`` translation key with the
    type as its placeholder (card goal 1); the shared attributes of
    ``foundation.md`` §8 carry the rest (``uuid``, ``device_type``, room, category).
    The value is the structure's own type string, not a device report — the shared
    connection signal still gates availability, like every other entity of the entry.
    """

    entity_description: UnsupportedSensorDescription

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        control: Control,
        description: UnsupportedSensorDescription,
        *,
        device_control: Control,
    ) -> None:
        """Bind like the base entity, then add the name placeholder: the control's type."""
        super().__init__(entry, control, description, device_control=device_control)
        self._attr_translation_placeholders = {"type": control.type}

    @property
    def native_value(self) -> str:
        """The control's Loxone type string, known from the structure alone."""
        value: str = self.described_value
        return value


_SCHEMA_KEY: Final = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,39}")
#: A run of eight or more hex characters holding a digit: a dash-less uuid or
#: serial, machine text even when it is identifier-shaped.
_HEX_RUN: Final = re.compile(r"(?=[0-9A-Fa-f]*[0-9])[0-9A-Fa-f]{8,}")
#: The fixed stand-in for one details key that is not schema-shaped.
OTHER_KEY: Final = "<key>"


def _detail_shape(value: object) -> Any:
    """Return the JSON *type* of ``value``, recursively — never the value itself.

    Installers' texts and numbers cannot be told apart from enum tokens at this
    layer, so no value survives the snippet at all; every leaf is a type name.
    Keys are redacted by the same care: only schema-shaped ones survive — ASCII
    identifier, camelCase or snake_case (``_SCHEMA_KEY``); uuid-shaped, spaced,
    non-ASCII or over-long keys, and keys holding a dash-less hex id
    (``_HEX_RUN``), are project or machine text, never a documented field name,
    and collapse to the fixed ``<key>`` stand-in. A single
    identifier-like word (``Kitchen``, ``LivingRoom``) cannot be told from a field
    name and passes **by design**: the filter narrows what can leak, it does not
    rule out a one-word project text used as a details key (card: the snippet
    carries "state names, details keys and value types, no names, rooms, uuids
    or values beyond enums"; its security row: "must not leak names, rooms,
    uuids, serial, users"). Purely numeric keys stand in too: they are output
    indices or option ids whose numbering is itself project data, not a field.
    """
    if isinstance(value, Mapping):
        return {
            (
                key_text
                if (key_text := str(key)) and _SCHEMA_KEY.fullmatch(key_text) and not _HEX_RUN.search(key_text)
                else OTHER_KEY
            ): _detail_shape(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_detail_shape(item) for item in value[:1]]
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, (int, float)):
        return "number"
    return "str"


def structure_snippet(control: Control) -> str:
    """Return a copyable, redacted **shape-only** description of one control.

    JSON with the type string, the sorted state names and the details tree reduced to
    value types. The reduction is this module's **local redaction** (module docstring):
    no value ever survives and only schema-shaped details keys do (:func:`_detail_shape`),
    so no value, uuid or serial and no spaced or non-ASCII name can ride out; a one-word
    identifier-like key passes by design (card goal 2: this is what a user will paste
    into a "new control type" issue). The
    finished payload then passes the library's one redaction rule set
    (``aioloxone.redaction``, the CG-F12-9 gate) as a **backstop**: it replaces marked
    personal fields and refuses a raw whole ``details`` block (CG-G10-6 rule 3) — which
    is why the shape sits under ``detail_shape``: a shape map is this content, not the
    refused raw block, and no raw details is ever handed over.
    """
    shape: dict[str, Any] = {
        "type": control.type,
        "state_names": _state_names(control),
        "detail_shape": _detail_shape(dict(control.details)),
    }
    return json.dumps(redacted_payload(shape), sort_keys=True, separators=(",", ":"))


def _group_by_type(controls: list[Control]) -> dict[str, list[Control]]:
    """Group controls by their Loxone type string, first-seen order within a type."""
    grouped: dict[str, list[Control]] = {}
    for control in controls:
        grouped.setdefault(control.type, []).append(control)
    return grouped


def async_update_unsupported_debug(structure: Structure) -> dict[str, Any]:
    """Log one debug line per unsupported type and return the section the diagnostics export will embed.

    "Unsupported types go to diagnostics plus one debug log line per type" (card goal
    2); the debug-only level keeps an old firmware with exotic blocks out of the
    warning channel (R4 §3.8: tolerate unknown types, never crash). ``entry.py`` calls
    this once per setup for the log lines. WP-B.29's diagnostics export embeds the
    returned section; until it ships, the tests (``tests/unsupported``) are what
    consume the return value. The grouping is recomputed from ``structure`` so the
    export works without the entry's plan.
    """
    from .registry import type_unsupported_controls  # noqa: PLC0415 - the registry <-> sensor ring

    grouped = _group_by_type(type_unsupported_controls(structure))
    types: dict[str, Any] = {}
    for control_type, controls in grouped.items():
        types[control_type] = {
            "count": len(controls),
            "states": _state_names(controls[0]),
            "snippet": structure_snippet(controls[0]),
        }
        _LOGGER.debug(
            "Unsupported control type %r: %d visualised control(s) build no entities",
            control_type,
            len(controls),
        )
    return {"total": sum(len(controls) for controls in grouped.values()), "types": types}


def _targets(entry: LoxoneConfigEntry) -> list[Control]:
    """Return the entry's type-unsupported controls that the exclusion set leaves in.

    Type-level (``.registry.type_unsupported_controls``), not the plan's
    per-instance ``unmatched``: a control of a known type whose instance built
    nothing is supported and grows no sensor (module docstring).
    """
    from .registry import type_unsupported_controls  # noqa: PLC0415 - the registry <-> sensor ring

    return [
        control
        for control in type_unsupported_controls(entry.runtime_data.structure)
        if not selective.is_excluded(entry, control)
    ]


def device_controls(entry: LoxoneConfigEntry) -> list[Control]:
    """Return the device-owning controls of the unsupported sensors, each once, in plan order.

    :func:`async_setup_unsupported` names these devices (via
    :func:`.devices.async_setup_control_devices`) just before it adds the sensors and
    only when the sensor platform is loaded, so an unsupported control's device exists,
    named and modelled like any other, before its sensor is added — entities only
    *name* devices (``foundation.md`` §1.2). When no sensor platform loads, no device
    is named: an entry that forwards no ``sensor`` platform would otherwise grow a
    device carrying nothing (the device-hygiene contract ``registry/test_plan`` holds).
    """
    owners: dict[str, Control] = {}
    structure = entry.runtime_data.structure
    for control in _targets(entry):
        owner = device_control(control, structure)
        owners.setdefault(owner.uuid_action, owner)
    return list(owners.values())


@callback
def _async_sweep_stale(hass: HomeAssistant, entry: LoxoneConfigEntry, keep: set[str], kept_devices: set[str]) -> None:
    """Remove this entry's ``-unsupported`` entities and emptied devices that are no longer built.

    An exclusion changed on reload, or a structure the entry no longer matches: the
    sensor is not a registry row, so :func:`.platform_setup.async_remove_unplanned`
    never sees it. Only ids ending in the frozen ``-unsupported`` suffix are judged —
    no other entity of the entry can carry it (``storage-layout.md`` §3 registers the
    suffix for this sensor alone) — and a device goes only when it belongs to this
    entry alone, carries no entity at all (disabled ones included), and was named by an
    unsupported control that is not kept.
    """
    entities = er.async_get(hass)
    removed = False
    for registered in er.async_entries_for_config_entry(entities, entry.entry_id):
        if (
            registered.platform == DOMAIN
            and registered.domain == Platform.SENSOR
            and registered.unique_id is not None
            and registered.unique_id.endswith(UNSUPPORTED_SUFFIX)
            and registered.unique_id not in keep
        ):
            entities.async_remove(registered.entity_id)
            removed = True
    if not removed:
        return
    from .registry import type_unsupported_controls  # noqa: PLC0415 - the registry <-> sensor ring

    dropped = {
        device_control(control, entry.runtime_data.structure).uuid_action
        for control in type_unsupported_controls(entry.runtime_data.structure)
    } - kept_devices
    if not dropped:
        return
    devices = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
        if not any(domain == DOMAIN and value in dropped for domain, value in device.identifiers):
            continue
        if er.async_entries_for_device(entities, device.id, include_disabled_entities=True):
            continue
        # Listed through this entry, and on 2026.11 a device has exactly one config entry: removing
        # the device is what dropping that entry did (``remove_config_entry_id``, deprecated for 2027.8).
        devices.async_remove_device(device.id)


async def async_setup_unsupported(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Add the unsupported-control sensors of one loaded entry (``entry.py`` step 7.5).

    Runs after the platforms are forwarded and the push stream started: the stale
    sweep first (an exclusion changed on the reload this call is part of), then the
    debug lines and the diagnostics section (:func:`async_update_unsupported_debug`),
    then — only when the ``sensor`` platform is loaded — the devices are named
    (:func:`.devices.async_setup_control_devices`) and the sensors added through
    ``runtime.add_entities``, the way WP-B.27 adds its link sensors. With no sensor
    platform loaded the debug lines still run but **no device is named**: an entry
    that forwards no ``sensor`` platform grows no device carrying nothing.
    """
    runtime = entry.runtime_data
    targets = _targets(entry)
    keep = {UNSUPPORTED_SCHEMA.unique_id_fn(control) for control in targets}
    structure = runtime.structure
    kept_devices = {device_control(control, structure).uuid_action for control in targets}
    _async_sweep_stale(hass, entry, keep, kept_devices)
    async_update_unsupported_debug(structure)
    add_entities = runtime.add_entities.get(Platform.SENSOR)
    if add_entities is None:
        _LOGGER.debug("This entry has no sensor platform loaded; unsupported controls get no device or sensor")
        return
    await async_setup_control_devices(hass, entry, device_controls(entry))
    add_entities(
        [
            UnsupportedControlSensor(
                entry, control, UNSUPPORTED_SCHEMA, device_control=device_control(control, structure)
            )
            for control in targets
        ]
    )


#: The unsupported-control sensors start after the value links (``features.py``).
FEATURE: Final = Feature(after_updates=async_setup_unsupported)
