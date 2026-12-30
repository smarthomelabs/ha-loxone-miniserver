"""The ``sensor`` platform, core part (WP-B.11, ``docs/spec/entities/sensor.md``).

Aggregates ``energy`` (B.12), ``health`` (B.29), ``unsupported`` (B.26),
``value_links`` (B.27) and ``media_diagnostics`` (B.21) under the one name
``SCHEMAS``; those packages edit only their own module.

Two kinds of entity:

* **control sensors** — one registry row per (control type, reading), built by
  the generic platform setup on :class:`LoxoneSensor` (``docs/development.md``
  "Adding a control type"): virtual analog values (§1), the ventilation readings
  (§2.8), text and status (§3), the tracker (§4), the room-controller and
  climate-controller sub-sensors (§5), the NFC reader (§6), the window-monitor
  counters (§9) and the presence sub-readings (§10). A reading whose state is not
  in the control's ``states`` map creates **no** entity: the failure mode is a
  missing card, never an orphan;
* **entities that are not one control's** — the window-contact position sensors
  (one per contact, on the contact's device, §4), the global notification text,
  the message centre's status (§7) and the four hub diagnostics (§8) — built by
  :func:`extra_entities` after the registry rows.

Every value comes from the library's decoders (``analog_value``,
``nfc_timestamp``, ``tracker_entries``, ``parse_window_states``,
``override_reason``, ``ventilation_mode_name``, ``parse_message_entries``, …);
the integration adds no -1 rule of its own (``foundation.md`` §6) and assumes no
state from a command. The NFC reader's credential states never reach an entity:
:meth:`LoxoneSensor._streams` drops every uuid the library's credential index
names (``StructureIndex.credential_state_uuids``, CG-F12-8), so not even a
description that named one by mistake could read it.
"""

import dataclasses
import functools
import json
import logging
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Final, NamedTuple, cast

from aioloxone import LoxoneError
from aioloxone.controls.climate import (
    Ventilation,
    VentilationDetails,
    VentilationReason,
    override_reason,
    ventilation_mode_name,
)
from aioloxone.controls.inputs import analog_value, text_state_icon_and_color
from aioloxone.controls.security import nfc_timestamp, tracker_entries, unix_timestamp
from aioloxone.controls.shading import WindowPosition, parse_window_states, window_position
from aioloxone.controls.system import (
    MessageCenter,
    MessageEntry,
    Severity,
    message_center_summary,
    parse_message_entries,
    parse_notification,
)
from aioloxone.structure import software_version_string
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import MAX_LENGTH_STATE_STATE, EntityCategory, Platform
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import async_get_current_platform, async_get_platforms
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from . import energy, health, media_diagnostics, platform_setup, unique_ids, units, unsupported, value_links
from .const import DOMAIN
from .devices import contact_device_info
from .dynamic import signal_plan_changed  # feature: dynamic
from .entity import SHARED_ATTRIBUTES, LoxoneEntity, LoxoneEntityDescription
from .registry import ControlSchema
from .runtime import show_nfc_user_names, signal_connection
from .window_contacts import MonitoredContact, async_create_contact_devices, monitored_contacts

if TYPE_CHECKING:
    import asyncio

    from aioloxone import StateValue
    from aioloxone.structure import Control, Structure
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity import Entity
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback, EntityPlatform

    from .entity import RawValue
    from .platform_setup import PlannedEntity
    from .runtime import LoxoneConfigEntry, LoxoneRuntime

_LOGGER = logging.getLogger(__name__)

#: read-only platform: no per-entity work to serialise (``foundation.md`` §3, owner decision O2).
PARALLEL_UPDATES = 0

#: The bound a text state is cut to (``sensor.md`` §3): Home Assistant's own state length.
MAX_TEXT_LENGTH: Final = MAX_LENGTH_STATE_STATE
#: The fixed sampling interval of the traffic and keep-alive diagnostics (``sensor.md`` §8).
SAMPLE_INTERVAL: Final = timedelta(minutes=1)

type ValueFn = Callable[[Control, Mapping[str, RawValue]], Any]
type FormatFn = Callable[[Control, Structure], units.SensorFormat]


# ------------------------------------------------------------------ description and entities


@dataclass(frozen=True, kw_only=True)
class LoxoneSensorDescription(LoxoneEntityDescription, SensorEntityDescription):
    """A Loxone sensor; ``format_fn`` fills unit, classes and precision from the structure.

    Attributes:
        format_fn: Unit, device class, state class and display precision for
            one control (``sensor.md`` §1.1), read once when the entity is built;
            ``None`` keeps the description's own static values.
    """

    format_fn: FormatFn | None = None


class LoxoneSensor(LoxoneEntity, SensorEntity):
    """A read-only sensor: the description's ``value_fn`` over what the Miniserver reported."""

    entity_description: LoxoneSensorDescription

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        control: Control,
        description: LoxoneEntityDescription,
        *,
        device_control: Control,
    ) -> None:
        """Bind the entity, then apply the format the structure gives (``sensor.md`` §1.1)."""
        super().__init__(entry, control, description, device_control=device_control)
        format_fn = self.entity_description.format_fn
        if format_fn is not None:
            found = format_fn(control, entry.runtime_data.structure)
            self._attr_native_unit_of_measurement = found.native_unit
            self._attr_device_class = found.device_class or self.entity_description.device_class
            self._attr_state_class = found.state_class
            self._attr_suggested_display_precision = found.precision

    @property
    def native_value(self) -> Any:
        """The decoded value; ``None`` (unknown) until the Miniserver reported what it needs."""
        return self.described_value

    def _streams(self) -> dict[str, str]:
        """Every stream the description names, **minus** any credential state (``sensor.md`` §6)."""
        credentials = self.runtime.structure.index.credential_state_uuids
        streams = super()._streams()
        if not show_nfc_user_names(self._entry):
            streams.pop("lastuser", None)
        return {name: uuid for name, uuid in streams.items() if uuid.lower() not in credentials}


class LoxoneTrackerSensor(LoxoneSensor):
    """The tracker: an unreadable payload keeps the previous list (``sensor.md`` §4)."""

    _unrecorded_attributes = frozenset(
        {
            "entries",
            *SHARED_ATTRIBUTES,  # feature: diagnostics
        }
    )

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        control: Control,
        description: LoxoneEntityDescription,
        *,
        device_control: Control,
    ) -> None:
        """Start with no list: unknown until the first readable payload."""
        super().__init__(entry, control, description, device_control=device_control)
        self._entries: tuple[str, ...] | None = None

    def _apply(self, name: str, value: RawValue) -> bool:
        """Keep the last readable list; an unreadable payload is no information [D]."""
        changed = super()._apply(name, value)
        if name == "entries" and changed:
            parsed = tracker_entries(value)
            if parsed is None or parsed == self._entries:
                return False
            self._entries = parsed
        return changed

    @property
    def native_value(self) -> str | None:
        """The entries joined with ``, ``, cut to :data:`MAX_TEXT_LENGTH` (owner Q4)."""
        if self._entries is None:
            return None
        return _truncate(", ".join(entry.replace("\n", " ") for entry in self._entries))

    @property
    def extra_state_attributes(self) -> Mapping[str, Any]:
        """The shared eight plus ``entries`` and ``count`` once a list arrived."""
        attributes = dict(super().extra_state_attributes)
        if self._entries is not None:
            attributes["entries"] = list(self._entries)
            attributes["count"] = len(self._entries)
        return attributes


@dataclass(frozen=True, slots=True)
class DemandSummary:
    """The climate controller's room list counted by demand (``sensor.md`` §5)."""

    heating: int
    cooling: int
    rooms: int


class LoxoneDemandSensor(LoxoneSensor):
    """The climate controller's demand summary; an unparsable list keeps the previous one (§5)."""

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        control: Control,
        description: LoxoneEntityDescription,
        *,
        device_control: Control,
    ) -> None:
        """Start with no summary: unknown until the first readable list."""
        super().__init__(entry, control, description, device_control=device_control)
        self._demand: DemandSummary | None = None

    def _apply(self, name: str, value: RawValue) -> bool:
        """Decode the room list; an unparsable payload is logged at debug and changes nothing."""
        changed = super()._apply(name, value)
        if name == "controls" and changed:
            summary = demand_summary(value)
            if summary is None:
                _LOGGER.debug("climate controller %s: unreadable room list ignored", self.control.uuid_action)
                return False
            if summary == self._demand:
                return False
            self._demand = summary
        return changed

    @property
    def native_value(self) -> int | None:
        """How many rooms ask for heating or cooling right now."""
        return None if self._demand is None else self._demand.heating + self._demand.cooling

    @property
    def extra_state_attributes(self) -> Mapping[str, Any]:
        """The shared eight plus the per-direction room counts."""
        attributes = dict(super().extra_state_attributes)
        if self._demand is not None:
            attributes.update(
                rooms_heating=self._demand.heating, rooms_cooling=self._demand.cooling, rooms=self._demand.rooms
            )
        return attributes


class LoxoneContactSensor(LoxoneSensor):
    """One window contact's position, keyed on and riding the **contact's** device (``sensor.md`` §4)."""

    def __init__(self, entry: LoxoneConfigEntry, item: MonitoredContact, description: LoxoneSensorDescription) -> None:
        """Bind the reporting monitor, then re-key the entity and its device on the contact."""
        contact = item.contact
        bound = dataclasses.replace(
            description,
            unique_id_fn=functools.partial(_contact_id, contact.uuid),
            value_fn=functools.partial(_contact_position, contact.index),
            available_fn=functools.partial(_contact_reported, contact.index),
            attrs_fn=functools.partial(_contact_attributes, contact.index, contact.install_place),
        )
        super().__init__(entry, item.monitor, bound, device_control=item.monitor)
        info = contact_device_info(contact, entry.runtime_data, monitor=item.monitor)
        self._attr_device_info = DeviceInfo(identifiers=info.identifiers)


# ------------------------------------------------------------------ value helpers


def _truncate(text: str) -> str:
    """Cut a text to :data:`MAX_TEXT_LENGTH` (``sensor.md`` §3: a constant bound)."""
    return text[:MAX_TEXT_LENGTH]


def _text(name: str) -> ValueFn:
    """Read a text state as the sensor value, bounded; a number is no text."""

    def value(_control: Control, values: Mapping[str, RawValue]) -> str | None:
        raw = values.get(name)
        return _truncate(raw) if isinstance(raw, str) else None

    return value


def _number(name: str) -> ValueFn:
    """Read an analog state through the library's ``analog_value`` (-1 is a reading, ``foundation.md`` §6)."""

    def value(_control: Control, values: Mapping[str, RawValue]) -> float | None:
        return analog_value(values.get(name))

    return value


def _count(name: str) -> ValueFn:
    """Read a counter state as a whole number (``sensor.md`` §9: integer values)."""

    def value(_control: Control, values: Mapping[str, RawValue]) -> int | None:
        number = analog_value(values.get(name))
        return None if number is None else round(number)

    return value


def nfc_date(raw: RawValue | None) -> datetime | None:
    """``codeDate`` / ``historyDate`` as a moment: **Unix milliseconds**, 0 = nothing yet (``sensor.md`` §6).

    The one named conversion the spec asks for. Both raw wire spellings are
    accepted — a number, or a date text — because which one arrives is open
    (``F#21`` date half, library ``LC-A.10-4``); the library's ``nfc_timestamp``
    owns both readings and the millisecond base [D p. 90]. Never the 2009
    epoch: that put a 2026 event in 2065.
    """
    return None if raw is None else nfc_timestamp(raw)


def _nfc_date(name: str) -> ValueFn:
    def value(_control: Control, values: Mapping[str, RawValue]) -> datetime | None:
        return nfc_date(values.get(name))

    return value


#: ``deviceState`` bits 1 and 2 [D p. 90]; bit 0 is the online/offline state itself.
NFC_DEVICE_FLAGS: Final[tuple[tuple[int, str], ...]] = ((0x02, "dummy"), (0x04, "nfc_unavailable"))
NFC_OFFLINE_BIT: Final = 0x01


def nfc_device_state(raw: RawValue | None) -> tuple[str, tuple[str, ...]] | None:
    """Decode the reader's ``deviceState`` **bitmap** (``sensor.md`` §6).

    Bit 0 is offline, bit 1 dummy, bit 2 NFC unavailable [D p. 90]. Returns the
    state word (``offline`` / ``online``, from bit 0 alone) and the names of the
    other set bits; ``None`` for no information. Which bits a real reader sets,
    and how often the state is pushed, is [I] → ``LC-I.F9-2``.
    """
    number = analog_value(raw)
    if number is None or number < 0 or number != int(number):
        return None
    bits = int(number)
    flags = tuple(name for bit, name in NFC_DEVICE_FLAGS if bits & bit)
    return ("offline" if bits & NFC_OFFLINE_BIT else "online"), flags


def _nfc_device_state_value(_control: Control, values: Mapping[str, RawValue]) -> str | None:
    decoded = nfc_device_state(values.get("deviceState"))
    return None if decoded is None else decoded[0]


def _nfc_device_state_attributes(_control: Control, values: Mapping[str, RawValue]) -> Mapping[str, Any]:
    decoded = nfc_device_state(values.get("deviceState"))
    return {} if decoded is None else {"flags": list(decoded[1])}


#: ``overrideReason`` codes 0-20 [D p. 74]: the library's slugs (``LC-A.11-3``) as Home Assistant state keys.
OVERRIDE_REASONS: Final = (
    "none",
    "presence_comfort",
    "window_eco",
    "comfort_override",
    "eco_override",
    "eco_plus_override",
    "prepare_heat",
    "prepare_cool",
    "overridden_by_source",
    "cooling_forbidden",
    "heating_forbidden",
    "manual",
    "no_cooling",
    "no_heating",
    "low_request",
    "pause_timer",
    "different_mode",
    "load_shedding",
    "locked",
    "device_offline",
    "different_from_central",
)


def _override_reason(_control: Control, values: Mapping[str, RawValue]) -> str | None:
    """Map a documented code to its state key; any other code is unknown, no option is named so (§4, ``F#26``)."""
    raw = values.get("overrideReason")
    if raw is None:
        return None
    slug = override_reason(raw).replace("-", "_")
    return slug if slug in OVERRIDE_REASONS else None


#: ``ventReason`` codes with a documented meaning [D ``LIB ventilation`` §States]; 2-3 are reserved.
VENT_REASONS: Final[Mapping[int, str]] = {
    VentilationReason.BASIC: "basic",
    VentilationReason.INCREASED: "increased",
    VentilationReason.STOP: "stop",
    VentilationReason.WINDOW_OPEN: "window_open",
    VentilationReason.TURBO: "turbo",
    VentilationReason.MANUAL: "manual",
    VentilationReason.EXHAUST: "exhaust",
    VentilationReason.FALL_ASLEEP: "fall_asleep",
    VentilationReason.FROST_PROTECTION: "frost_protection",
}


def _whole(raw: object) -> int | None:
    number = analog_value(raw)
    return None if number is None or number != int(number) else int(number)


def _vent_reason(_control: Control, values: Mapping[str, RawValue]) -> str | None:
    """Only documented codes map; an unknown or reserved one leaves the state unknown (§2.8)."""
    code = _whole(values.get("ventReason"))
    return None if code is None else VENT_REASONS.get(code)


def _override_end(_control: Control, values: Mapping[str, RawValue]) -> datetime | None:
    """``overwriteUntil``: Unix **seconds**; 0 = no timer → unknown, never 1970 (§2.8)."""
    return unix_timestamp(values.get("overwriteUntil"))


def _airflow_mode(control: Control, values: Mapping[str, RawValue]) -> str | None:
    """Name the reported mode id as the installer did (``details.modes``), verbatim; no entry → unknown."""
    raw = values.get("mode")
    if raw is None:
        return None
    name = ventilation_mode_name(control.details, _whole(raw) if _whole(raw) is not None else raw)
    return None if name is None else _truncate(name)


#: ``controlInfo.level`` [D ``LIB ventilation`` §States].
SERVICE_LEVELS: Final[Mapping[int, str]] = {0: "ok", 1: "error", 2: "warning", 3: "info"}


def _control_info(values: Mapping[str, RawValue]) -> Mapping[str, Any] | None:
    raw = values.get("controlInfo")
    if not isinstance(raw, str):
        return None
    try:
        parsed = json.loads(raw)
    except ValueError:
        return None
    return parsed if isinstance(parsed, Mapping) else None


def _service_level(_control: Control, values: Mapping[str, RawValue]) -> str | None:
    """Decode the ``level`` word of ``controlInfo``; never the raw JSON (§2.8)."""
    info = _control_info(values)
    level = None if info is None else _whole(info.get("level"))
    return None if level is None else SERVICE_LEVELS.get(level)


def _service_attributes(_control: Control, values: Mapping[str, RawValue]) -> Mapping[str, Any]:
    """``title``, ``desc`` and ``link`` as attributes; the action's ``cmd`` never (§2.8)."""
    info = _control_info(values) or {}
    return {key: value for key in ("title", "desc", "link") if isinstance(value := info.get(key), str)}


def _status_attributes(_control: Control, values: Mapping[str, RawValue]) -> Mapping[str, Any]:
    """``loxone_icon`` / ``color`` from ``iconAndColor`` — attributes, never the entity icon (§3, ``F#25``)."""
    decoded = text_state_icon_and_color(values.get("iconAndColor"))
    attributes: dict[str, Any] = {}
    if "icon" in decoded:
        attributes["loxone_icon"] = decoded["icon"]
    if "color" in decoded:
        attributes["color"] = decoded["color"]
    return attributes


def demand_summary(raw: RawValue | None) -> DemandSummary | None:
    """Count the ``controls`` list: ``[{uuid, demand}]``, demand 1 heating, -1 cooling, 0 none [D p. 46].

    The library models no decoder for this state (reported by WP-B.11); this
    reads only the documented ``demand`` field and answers ``None`` for a
    payload that is not that list.
    """
    if not isinstance(raw, str):
        return None
    try:
        rooms = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(rooms, list):
        return None
    demands = [analog_value(room.get("demand")) for room in rooms if isinstance(room, Mapping)]
    return DemandSummary(
        heating=sum(1 for demand in demands if demand is not None and demand > 0),
        cooling=sum(1 for demand in demands if demand is not None and demand < 0),
        rooms=len(demands),
    )


def _contact_id(contact_uuid: str, _control: Control) -> str:
    """``<contact uuid>-state``: keyed on the contact, never the reporting monitor (frozen)."""
    return unique_ids.suffixed(contact_uuid, "-state")


def _contact_codes(values: Mapping[str, RawValue]) -> tuple[int | None, ...] | None:
    return parse_window_states(values["windowStates"]) if "windowStates" in values else None


def _contact_position(index: int, _control: Control, values: Mapping[str, RawValue]) -> str | None:
    """Decode the contact's position with the library's decoders; offline (no bit) is not a position."""
    codes = _contact_codes(values)
    if codes is None or index >= len(codes):
        return None
    position = window_position(codes[index])
    return None if position is None or position is WindowPosition.UNKNOWN else str(position)


def _contact_reported(index: int, entity: LoxoneEntity) -> bool:
    """Unavailable while the monitor reports the contact offline (0) or too short a list (``binary_sensor.md`` §4)."""
    codes = _contact_codes(entity.values)
    if codes is None:
        return True  # nothing reported yet: unknown, not unavailable
    return index < len(codes) and codes[index] != 0


def _contact_attributes(
    index: int, install_place: str, control: Control, values: Mapping[str, RawValue]
) -> Mapping[str, Any]:
    """``raw_state``, ``monitor`` and ``install_place`` (``sensor.md`` §11)."""
    attributes: dict[str, Any] = {"monitor": control.name}
    if install_place:
        attributes["install_place"] = install_place
    codes = _contact_codes(values)
    if codes is not None and index < len(codes) and codes[index] is not None:
        attributes["raw_state"] = codes[index]
    return attributes


# ------------------------------------------------------------------ formats


def _wording(control: Control) -> frozenset[str]:
    return units.words(control.name, control.category.name if control.category is not None else None)


def _format_detail(control: Control) -> str | None:
    lox_format = control.details.get("format")
    return lox_format if isinstance(lox_format, str) else None


#: What a ``Ventilation`` block without an indoor sensor streams on ``temperatureIndoor``
#: (live observation, see :func:`_indoor_temperature`).
_NO_INDOOR_SENSOR: Final = -99.0


def _indoor_temperature(_control: Control, values: Mapping[str, RawValue]) -> float | None:
    """Read the indoor temperature, publishing the live check's no-sensor sentinel as nothing.

    Live observation (``LC-I.F9-5``, owner's house, 2026-11-20, owner decision 2026-11-21): a
    ``Ventilation`` block **without** an indoor sensor streams ``-99`` on ``temperatureIndoor``
    — the owner's block, whose details carry no indoor-humidity feature either, streamed exactly
    that value while running. It is shown as no reading, not as a -99 °C card. The sentinel is
    exactly this value on exactly this sensor: no document names it for any other ventilation
    state, so ``-99`` anywhere else stays the number the block streams.
    """
    number = analog_value(values.get("temperatureIndoor"))
    return None if number is not None and number == _NO_INDOOR_SENSOR else number


def _measures_indoor(raw: RawValue | None) -> bool:
    """Whether one ``temperatureIndoor`` value is a reading: a number other than the no-sensor ``-99``."""
    number = analog_value(raw)
    return number is not None and number != _NO_INDOOR_SENSOR


class LoxoneIndoorTemperatureSensor(LoxoneSensor):
    """A ventilation's indoor temperature, added once the block reports a real reading (WP-P.25).

    A block without an indoor sensor streams only ``-99`` (:func:`_indoor_temperature`), so the
    card it would get stays *unknown* for good (owner, 2026-12-25). Platforms are set up before
    the session starts its updates, so no value is known when the row is built; the sensor
    platform therefore holds this entity back (:func:`_hold_back_indoor`) until the first value
    that is not the sentinel. After that it is registered and behaves like every other reading:
    a later ``-99``, in this session or after a reload, publishes *unknown* and the entity keeps
    its id.
    """


def _platform_live(hass: HomeAssistant, entry: LoxoneConfigEntry, platform: EntityPlatform) -> bool:
    """Whether the sensor platform that armed a watch can still receive entities.

    See ``weather._weather_platform_live``: the platform object of the setup that armed the
    watch, not any sensor platform of the entry, so a watch an earlier setup armed never adds
    through a platform that a later setup replaced (review P.25 major 2).
    """
    if entry.state not in (ConfigEntryState.LOADED, ConfigEntryState.SETUP_IN_PROGRESS):
        return False
    return platform in async_get_platforms(hass, DOMAIN)


def _planned_indoor(entry: LoxoneConfigEntry, unique_id: str) -> PlannedEntity | None:
    """Return the current plan's indoor row under ``unique_id``; ``None`` once the row left the plan."""
    for item in entry.runtime_data.plan.entities:
        if item.unique_id == unique_id and item.schema.entity_cls is LoxoneIndoorTemperatureSensor:
            return item
    return None


class _IndoorWatch:
    """Add the indoor sensor ``unique_id`` on the first real reading of its block, never before.

    Only a row without a registry record is watched (:func:`_hold_back_indoor`): a ``-99`` is
    no reading, so it never adds the entity, and the watch never removes anything.

    The watch follows the entry's plan (review P.25 major 2): whenever a structure pass replaces
    the plan, and before it adds anything, it looks the row up again. A row that left the plan
    ends the whole watch, its plan listener included, so a block that comes back is watched only
    by the watch its new row arms (review P.25 recheck major); a row whose state moved is
    followed to the new state; the entity it adds is built from the current row. It belongs to
    the platform that armed it (``platform``): once that platform is gone the watch ends, and a
    later setup of the sensor platform arms its own.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        entry: LoxoneConfigEntry,
        async_add_entities: AddConfigEntryEntitiesCallback,
        platform: EntityPlatform,
        unique_id: str,
    ) -> None:
        """Bind the watch to its entry, its platform and the row's unique id; :meth:`follow_plan` arms it."""
        self._hass = hass
        self._entry = entry
        self._add = async_add_entities
        self._platform = platform
        self._unique_id = unique_id
        self._added = False
        self._state_uuid: str | None = None
        self._unsubscribe: Callable[[], None] | None = None
        self.unplan: Callable[[], None] | None = None

    def _row(self) -> PlannedEntity | None:
        """Return the current row while this watch may still add it: not added, platform live, row planned."""
        if self._added or not _platform_live(self._hass, self._entry, self._platform):
            return None
        return _planned_indoor(self._entry, self._unique_id)

    @callback
    def stop(self) -> None:
        """End the watch: the state subscription and the plan listener (review P.25 recheck major)."""
        self._drop_state()
        if self.unplan is not None:
            self.unplan()
            self.unplan = None

    def _drop_state(self) -> None:
        """End the state subscription, if any; the plan listener stays."""
        if self._unsubscribe is not None:
            self._unsubscribe()
            self._unsubscribe = None

    @callback
    def follow_plan(self) -> None:
        """Subscribe to the current row's state; stop when the row or its platform is gone."""
        item = self._row()
        current = None if item is None else item.control.states.get("temperatureIndoor")
        if current is None:
            self.stop()
            return
        if current == self._state_uuid and self._unsubscribe is not None:
            return
        self._drop_state()
        self._state_uuid = current
        session = self._entry.runtime_data.session
        self._unsubscribe = session.subscribe(current, lambda value: self._offer(value.value))
        snapshot = session.snapshot()
        if snapshot is not None and (seeded := snapshot.states.get(current)) is not None:
            self._offer(seeded.value)

    @callback
    def _offer(self, raw: RawValue | None) -> None:
        """Judge one value of the watched state against the row as it is now."""
        item = self._row()
        if item is None or item.control.states.get("temperatureIndoor") != self._state_uuid:
            self.follow_plan()  # re-validate: follow a moved state, or end the watch
            return
        if (number := analog_value(raw)) is None:
            return
        if number == _NO_INDOOR_SENSOR:
            return
        self._added = True
        self.stop()
        self._add(
            [
                item.schema.entity_cls(
                    self._entry, item.control, item.schema.description, device_control=item.device_control
                )
            ]
        )


def _watch_indoor(
    hass: HomeAssistant,
    entry: LoxoneConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
    platform: EntityPlatform,
    unique_id: str,
) -> None:
    """Arm an :class:`_IndoorWatch` for the entry's lifetime."""
    watch = _IndoorWatch(hass, entry, async_add_entities, platform, unique_id)
    entry.async_on_unload(watch.stop)
    plan_changed = signal_plan_changed(entry.entry_id)  # feature: dynamic
    watch.unplan = async_dispatcher_connect(hass, plan_changed, watch.follow_plan)  # feature: dynamic
    watch.follow_plan()


def _hold_back_indoor(
    hass: HomeAssistant, entry: LoxoneConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> AddConfigEntryEntitiesCallback:
    """Wrap the platform's add callback so a new indoor temperature waits for its first reading.

    Only a sensor the registry has never recorded waits: once recorded (it has had a real
    reading, or an earlier build or the takeover registered it) it is added at once like every
    other reading, a ``-99`` publishes *unknown*, and its entity id and history stay its own
    (review P.25 recheck blocker).

    Called from the platform's own setup, so the current platform is the one being set up.
    """
    platform = async_get_current_platform()

    def add(
        new_entities: Iterable[Entity],
        update_before_add: bool = False,  # noqa: FBT001, FBT002 - Home Assistant's add-entities callback shape
        *,
        config_subentry_id: str | None = None,
    ) -> None:
        ready: list[Entity] = []
        entities = er.async_get(hass)
        for entity in new_entities:
            if (
                isinstance(entity, LoxoneIndoorTemperatureSensor)
                and entities.async_get_entity_id(Platform.SENSOR, DOMAIN, entity.unique_id or "") is None
            ):
                _watch_indoor(hass, entry, async_add_entities, platform, entity.unique_id or "")
            else:
                ready.append(entity)
        async_add_entities(ready, update_before_add, config_subentry_id=config_subentry_id)

    return add


def _detail_format(control: Control, structure: Structure) -> units.SensorFormat:
    """§1: the control's ``details.format``, classified with its name and category."""
    return units.classify_format(_format_detail(control), structure.ms_info, _wording(control))


def _temperature(control: Control, structure: Structure) -> units.SensorFormat:
    """Classify a block's temperature: its own ``details.format`` token, else ``msInfo.tempUnit``."""
    return units.temperature(structure.ms_info, _format_detail(control))


def _fixed(unit: str) -> FormatFn:
    """Classify a reading whose unit the document fixes (``%``, ``ppm``, ``lx``, ``dB``) by §1.1.

    **No wording**: the class of these readings is fixed by their table row
    (``sensor.md`` §2.8, §10), never by the parent control's name — a
    ventilation unit named "… Humidity" must not turn its presence limits into
    humidity sensors. A row that wants a class names it in its description.
    """

    def found(_control: Control, _structure: Structure) -> units.SensorFormat:
        return units.classify_unit(unit)

    return found


# ------------------------------------------------------------------ registry rows


def _has(*names: str) -> Callable[[Control], bool]:
    """Build a row predicate: the control advertises every named state (no state, no entity)."""

    def predicate(control: Control) -> bool:
        return all(name in control.states for name in names)

    return predicate


def _refuses(names: tuple[str, ...], capability: Callable[[VentilationDetails], bool]) -> Callable[[Control], bool]:
    """Build a row refusal: the ventilation block *names* that detail and answers ``false``.

    The owner's rule (``LC-I.F9-5``, owner decision 2026-11-21): a feature is hidden only when
    the block's ``details`` *name* the documented detail and answer ``false``. A detail the
    block does not name keeps the entity — the behaviour legacy and main ship, because silence
    is not a refusal (older firmware and blocks without the flag would otherwise lose working
    cards). The key presence is read from ``control.details`` under every spelling the library
    accepts (``LIB ventilation`` §States: "``hasIndorHumidity`` — accept the documented
    misspelling **and** a corrected spelling if one appears"); the *value* stays the library's
    parse (:attr:`aioloxone.controls.climate.VentilationDetails`). A card for a feature the
    block answers ``false`` for reads as a 0, not as absence — that is what the live check
    showed on the owner's house on 2026-11-20.

    A refusing row still *applies* (:class:`~.registry.ControlSchema.refused`), so an existing
    install's registry record for the feature is removed at setup under the row's own reason.
    """

    def predicate(control: Control) -> bool:
        ventilation = cast("Ventilation", control)
        return any(name in ventilation.details for name in names) and not capability(ventilation.typed_details)

    return predicate


def _state_id(name: str) -> Callable[[Control], str]:
    """Build the unique id of a reading on its own stream: the **state uuid** (frozen ``<state uuid>`` row)."""

    def unique_id(control: Control) -> str:
        return unique_ids.state(control.states[name])

    return unique_id


def _suffixed(suffix: str) -> Callable[[Control], str]:
    def unique_id(control: Control) -> str:
        return unique_ids.suffixed(control.uuid_action, suffix)

    return unique_id


def _row(  # noqa: PLR0913 - the row's full surface, keyword-only beyond the description
    types: set[str],
    description: LoxoneSensorDescription,
    *,
    predicate: Callable[[Control], bool] | None = None,
    refused: Callable[[Control], bool] | None = None,
    entity_cls: type[LoxoneEntity] = LoxoneSensor,
    sub_controls: bool = False,
) -> ControlSchema:
    return ControlSchema(
        control_types=frozenset(types),
        platform=Platform.SENSOR,
        description=description,
        entity_cls=entity_cls,
        predicate=predicate,
        refused=refused,
        sub_controls=sub_controls,
    )


class _Capability(NamedTuple):
    """One ventilation feature's capability gate.

    The ``details`` keys that name it (all accepted spellings) and the library's parsed
    answer (:class:`~aioloxone.controls.climate.VentilationDetails`).
    """

    names: tuple[str, ...]
    advertised: Callable[[VentilationDetails], bool]


def _reading(  # noqa: PLR0913 - one spec table row per call
    types: set[str],
    state: str,
    key: str,
    *,
    value_fn: ValueFn | None = None,
    diagnostic: bool = False,
    enabled: bool = True,
    capability: _Capability | None = None,
    entity_cls: type[LoxoneEntity] = LoxoneSensor,
    **fields: Any,
) -> ControlSchema:
    """One sub-reading on its own state uuid, on the parent control's device, unless refused.

    ``capability`` is the block's own detail for that reading, when its spec row has one: the
    row builds when the state is there and the block does not answer that detail ``false``
    (:func:`_refuses`, ``LC-I.F9-5``).
    """
    refused = None if capability is None else _refuses(capability.names, capability.advertised)

    return _row(
        types,
        LoxoneSensorDescription(
            key=key,
            translation_key=key,
            state_keys=(state,),
            unique_id_fn=_state_id(state),
            value_fn=value_fn if value_fn is not None else _number(state),
            entity_category=EntityCategory.DIAGNOSTIC if diagnostic else None,
            entity_registry_enabled_default=enabled,
            **fields,
        ),
        predicate=_has(state),
        refused=refused,
        entity_cls=entity_cls,
    )


_VENTILATION = {"Ventilation"}
_IRC = {"IRoomControllerV2"}
_NFC = {"NfcCodeTouch"}
_MONITOR = {"WindowMonitor"}
_PRESENCE = {"PresenceDetector"}
_MEASUREMENT = SensorStateClass.MEASUREMENT

#: ``sensor.md`` §1, §3: virtual analog and text values, the status block.
_VALUES: tuple[ControlSchema, ...] = (
    _row(
        {"InfoOnlyAnalog"},
        LoxoneSensorDescription(
            key="analog", primary=True, state_keys=("value",), value_fn=_number("value"), format_fn=_detail_format
        ),
    ),
    _row(
        {"InfoOnlyText"},
        LoxoneSensorDescription(key="text", primary=True, state_keys=("text",), value_fn=_text("text")),
    ),
    # ``foundation.md`` §1.1 "TextState text": the sensor is keyed on the text state's uuid.
    _row(
        {"TextState"},
        LoxoneSensorDescription(
            key="status",
            primary=True,
            state_keys=("textAndIcon", "iconAndColor"),
            unique_id_fn=_state_id("textAndIcon"),
            value_fn=_text("textAndIcon"),
            attrs_fn=_status_attributes,
        ),
        predicate=_has("textAndIcon"),
    ),
)

#: ``sensor.md`` §4: the tracker, also nested under another control (the sub-control's own id).
_TRACKER: tuple[ControlSchema, ...] = (
    _row(
        {"Tracker"},
        LoxoneSensorDescription(key="tracker", primary=True, state_keys=("entries",)),
        entity_cls=LoxoneTrackerSensor,
        sub_controls=True,
    ),
)

#: ``sensor.md`` §5: room-controller and climate-controller sub-sensors.
_CLIMATE: tuple[ControlSchema, ...] = (
    _reading(_IRC, "comfortTemperature", "comfort_temperature", format_fn=_temperature, diagnostic=True),
    _reading(_IRC, "comfortTemperatureCool", "comfort_temperature_cool", format_fn=_temperature, diagnostic=True),
    _reading(
        _IRC,
        "overrideReason",
        "override_reason",
        value_fn=_override_reason,
        diagnostic=True,
        device_class=SensorDeviceClass.ENUM,
        options=list(OVERRIDE_REASONS),
    ),
    _row(
        {"ClimateController", "ClimateControllerUS"},
        LoxoneSensorDescription(key="demand", primary=True, state_keys=("controls",), state_class=_MEASUREMENT),
        entity_cls=LoxoneDemandSensor,
    ),
)

#: ``sensor.md`` §6: the NFC reader. Never a credential state (``CREDENTIAL_STATES``).
_NFC_ROWS: tuple[ControlSchema, ...] = (
    _row(
        _NFC,
        LoxoneSensorDescription(key="last_user", primary=True, state_keys=("lastuser",), value_fn=_text("lastuser")),
    ),
    _row(
        _NFC,
        LoxoneSensorDescription(
            key="code_date",
            translation_key="code_date",
            state_keys=("codeDate",),
            unique_id_fn=_suffixed("-code_date"),
            value_fn=_nfc_date("codeDate"),
            device_class=SensorDeviceClass.TIMESTAMP,
            entity_category=EntityCategory.DIAGNOSTIC,
        ),
        predicate=_has("codeDate"),
    ),
    _row(
        _NFC,
        LoxoneSensorDescription(
            key="history_date",
            translation_key="history_date",
            state_keys=("historyDate",),
            unique_id_fn=_suffixed("-history_date"),
            value_fn=_nfc_date("historyDate"),
            device_class=SensorDeviceClass.TIMESTAMP,
            entity_category=EntityCategory.DIAGNOSTIC,
        ),
        predicate=_has("historyDate"),
    ),
    _row(
        _NFC,
        LoxoneSensorDescription(
            key="device_state",
            translation_key="device_state",
            state_keys=("deviceState",),
            unique_id_fn=_suffixed("-device_state"),
            value_fn=_nfc_device_state_value,
            attrs_fn=_nfc_device_state_attributes,
            entity_category=EntityCategory.DIAGNOSTIC,
            entity_registry_enabled_default=False,
        ),
        predicate=_has("deviceState"),
    ),
)

#: ``sensor.md`` §9: the window monitor's counters, on the monitor's device; the split is ``LC-R.5a-11``.
_COUNTERS: tuple[ControlSchema, ...] = tuple(
    _reading(_MONITOR, state, key, value_fn=_count(state), state_class=_MEASUREMENT, enabled=enabled, diagnostic=diag)
    for state, key, enabled, diag in (
        ("numOpen", "open_count", True, False),
        ("numTilted", "tilted_count", True, False),
        ("numClosed", "closed_count", False, False),
        ("numLocked", "locked_count", False, False),
        ("numUnlocked", "unlocked_count", False, False),
        ("numOffline", "offline_count", False, True),
    )
)

#: ``sensor.md`` §2.8: the ventilation readings — the single inventory (``fan.md`` keeps none).
#: A reading whose row has a documented capability detail (``LIB ventilation`` §States) is hidden
#: only when the block names that detail and answers ``false``; a block that does not name it
#: keeps the reading (:func:`_refuses`, owner decision on ``LC-I.F9-5``). ``hasAirQuality`` joined
#: that detail list as an observed flag (library WP-L.4, [O owner's Gen 1, fw 17.3, 2026-11-26]),
#: so it gates the two air-quality rows here (WP-I.3) — on the owner's block their cards read
#: 0 ppm forever; ``hasHeatExchanger`` is carried for consumers but the spec names no reading
#: for it, so nothing is gated on it. ``frostTemp``, ``overwriteUntil``, ``ventReason``, ``mode``
#: and ``controlInfo`` name no detail at all, so they stay gated on the state alone.
_VENTILATION_ROWS: tuple[ControlSchema, ...] = (
    _reading(
        _VENTILATION,
        "temperatureIndoor",
        "indoor_temperature",
        format_fn=_temperature,
        value_fn=_indoor_temperature,
        entity_cls=LoxoneIndoorTemperatureSensor,
    ),
    _reading(_VENTILATION, "temperatureOutdoor", "outdoor_temperature", format_fn=_temperature),
    _reading(
        _VENTILATION, "temperatureTarget", "target_temperature", format_fn=_temperature, diagnostic=True, enabled=False
    ),
    _reading(
        _VENTILATION,
        "humidityIndoor",
        "humidity",
        format_fn=_fixed("%"),
        device_class=SensorDeviceClass.HUMIDITY,
        capability=_Capability(("hasIndorHumidity", "hasIndoorHumidity"), lambda details: details.has_indoor_humidity),
    ),
    _reading(
        _VENTILATION,
        "humidityMax",
        "humidity_limit",
        format_fn=_fixed("%"),
        device_class=SensorDeviceClass.HUMIDITY,
        diagnostic=True,
        enabled=False,
        capability=_Capability(("hasHumidityMax",), lambda details: details.has_humidity_max),
    ),
    _reading(
        _VENTILATION,
        "airQualityIndoor",
        "air_quality",
        format_fn=_fixed("ppm"),
        device_class=SensorDeviceClass.CO2,
        capability=_Capability(("hasAirQuality",), lambda details: details.has_air_quality),
    ),
    _reading(
        _VENTILATION,
        "airQualityMax",
        "air_quality_limit",
        format_fn=_fixed("ppm"),
        device_class=SensorDeviceClass.CO2,
        diagnostic=True,
        enabled=False,
        capability=_Capability(("hasAirQuality",), lambda details: details.has_air_quality),
    ),
    _reading(
        _VENTILATION,
        "presenceMin",
        "presence_minimum",
        format_fn=_fixed("%"),
        diagnostic=True,
        enabled=False,
        capability=_Capability(("hasPresenceMin",), lambda details: details.has_presence_min),
    ),
    _reading(
        _VENTILATION,
        "presenceMax",
        "presence_maximum",
        format_fn=_fixed("%"),
        diagnostic=True,
        enabled=False,
        capability=_Capability(("hasPresenceMax",), lambda details: details.has_presence_max),
    ),
    _reading(
        _VENTILATION,
        "absenceMin",
        "absence_minimum",
        format_fn=_fixed("%"),
        diagnostic=True,
        enabled=False,
        capability=_Capability(("hasAbsenceMin",), lambda details: details.has_absence_min),
    ),
    _reading(
        _VENTILATION,
        "absenceMax",
        "absence_maximum",
        format_fn=_fixed("%"),
        diagnostic=True,
        enabled=False,
        capability=_Capability(("hasAbsenceMax",), lambda details: details.has_absence_max),
    ),
    _reading(_VENTILATION, "frostTemp", "frost_protection", format_fn=_temperature, diagnostic=True, enabled=False),
    _reading(
        _VENTILATION,
        "overwriteUntil",
        "override_end",
        value_fn=_override_end,
        device_class=SensorDeviceClass.TIMESTAMP,
        diagnostic=True,
        enabled=False,
    ),
    _reading(
        _VENTILATION,
        "ventReason",
        "ventilation_reason",
        value_fn=_vent_reason,
        device_class=SensorDeviceClass.ENUM,
        options=list(VENT_REASONS.values()),
        diagnostic=True,
        enabled=False,
    ),
    _reading(_VENTILATION, "mode", "airflow_mode", value_fn=_airflow_mode, diagnostic=True, enabled=False),
    _reading(
        _VENTILATION,
        "controlInfo",
        "service_message",
        value_fn=_service_level,
        attrs_fn=_service_attributes,
        device_class=SensorDeviceClass.ENUM,
        options=list(SERVICE_LEVELS.values()),
        diagnostic=True,
        enabled=False,
    ),
)

#: ``sensor.md`` §10: **guarded** — only a detector that advertises the state gets the
#: sensor (``F#23`` open: no block is known to publish either).
_PRESENCE_ROWS: tuple[ControlSchema, ...] = (
    _reading(_PRESENCE, "illuminance", "illuminance", format_fn=_fixed("lx")),
    _reading(_PRESENCE, "noise", "noise", format_fn=_fixed("dB")),
)

#: This platform's own rows (B.11); the shared modules' rows are pre-wired below so
#: their packages never edit this file (prompts README §2).
_OWN: tuple[ControlSchema, ...] = (
    *_VALUES,
    *_TRACKER,
    *_CLIMATE,
    *_NFC_ROWS,
    *_COUNTERS,
    *_VENTILATION_ROWS,
    *_PRESENCE_ROWS,
)

SCHEMAS: tuple[ControlSchema, ...] = (
    *_OWN,
    *energy.SCHEMAS,
    *health.SCHEMAS,
    *unsupported.SCHEMAS,
    *value_links.SCHEMAS,
    *media_diagnostics.SCHEMAS,
)

#: The window-contact position (``sensor.md`` §4, ``binary_sensor.md`` §4); bound per contact.
CONTACT_POSITION: Final = LoxoneSensorDescription(
    key="window_position",
    translation_key="window_position",
    state_keys=("windowStates",),
    device_class=SensorDeviceClass.ENUM,
    options=[str(WindowPosition.CLOSED), str(WindowPosition.TILTED), str(WindowPosition.OPEN)],
)


# ------------------------------------------------------------------ entities that are not one control's


class LoxoneHubSensor(SensorEntity):
    """A diagnostic sensor on the hub device: available while the entry is connected (``sensor.md`` §7, §8)."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry: LoxoneConfigEntry, description: SensorEntityDescription, unique_id: str) -> None:
        """Bind the entity to the entry's hub device (identifier ``(loxone_miniserver, <serial>)``)."""
        self.entity_description = description
        self._entry = entry
        self._runtime: LoxoneRuntime = entry.runtime_data
        self._attr_unique_id = unique_id
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, self._runtime.serial)})

    @property
    def available(self) -> bool:
        """The entry's one connection signal (``foundation.md`` §3)."""
        return super().available and self._runtime.connected

    async def async_added_to_hass(self) -> None:
        """Follow the connection signal; every handle is released by ``async_on_remove``."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(self.hass, signal_connection(self._entry.entry_id), self._on_connection)
        )

    @callback
    def _on_connection(self, _connected: bool) -> None:  # noqa: FBT001 - the dispatcher's positional payload
        self.async_write_ha_state()


class LoxoneStateHubSensor(LoxoneHubSensor):
    """A hub sensor that reads one state stream (seeded from the snapshot, then pushed)."""

    def __init__(
        self, entry: LoxoneConfigEntry, description: SensorEntityDescription, unique_id: str, state_uuid: str
    ) -> None:
        """Bind the stream; unknown until the Miniserver reports it."""
        super().__init__(entry, description, unique_id)
        self._state_uuid = state_uuid
        self._raw: RawValue | None = None

    async def async_added_to_hass(self) -> None:
        """Seed from the snapshot, then subscribe to the one stream."""
        await super().async_added_to_hass()
        session = self._runtime.session
        snapshot = session.snapshot()
        if snapshot is not None and (seeded := snapshot.states.get(self._state_uuid)) is not None:
            self._receive(seeded.value)
        self.async_on_remove(session.subscribe(self._state_uuid, self._on_value))

    @callback
    def _on_value(self, value: StateValue) -> None:
        if self._receive(value.value):
            self.async_write_ha_state()

    def _receive(self, raw: RawValue) -> bool:
        """Store a reported value; return whether it changed."""
        if raw == self._raw:
            return False
        self._raw = raw
        return True


class LoxoneNotificationSensor(LoxoneStateHubSensor):
    """The Miniserver's global notification text (``globalStates.notifications``, ``sensor.md`` §7).

    The state is the notification's text: the message of a documented
    notification object (its title when it has no message), or the text itself
    when the state carries plain text — ``parse_notification`` answers *no
    notification* for that, and the sensor still shows the text [O].
    """

    @property
    def native_value(self) -> str | None:
        """The text, bounded (``sensor.md`` §3)."""
        if not isinstance(self._raw, str):
            return None
        notification = parse_notification(self._raw)
        if notification is None:
            return _truncate(self._raw)
        return _truncate(notification.message or notification.title)


class LoxoneMessageCenterSensor(LoxoneStateHubSensor):
    """The message centre's status: the highest open severity, counts as attributes (``sensor.md`` §7).

    ``changed`` says only "re-fetch" [D p. 14-15]: whenever it moves, one entries
    request goes out through the session's ``command()`` and the reply is read
    from ``CommandResult.value``. At most one request is in flight; a
    ``changed`` that moves while one is in flight makes that reply **stale** —
    it is dropped and exactly one request for the newest value follows, however
    many moves arrived meanwhile. Nothing polls: no ``changed``, no request.
    The ``changed`` value's base is open (``LC-A.12-9``) and nothing here does
    arithmetic on it — only change detection.
    """

    def __init__(self, entry: LoxoneConfigEntry, description: SensorEntityDescription, block: MessageCenter) -> None:
        """Bind the block; its ``changed`` stream drives the resync."""
        super().__init__(entry, description, _message_center_id(block), cast("str", block.changed_state_uuid))
        self._block = block
        self._wanted: RawValue | None = None
        self._task: asyncio.Task[None] | None = None
        self._entries: tuple[MessageEntry, ...] | None = None

    @property
    def entries(self) -> tuple[MessageEntry, ...] | None:
        """The last fetched entries (B.29 mirrors the severe ones as repair issues)."""
        return self._entries

    async def async_added_to_hass(self) -> None:
        """Register on the entry's runtime for the health pass mirror (audit M6).

        The B.29 pass reads ``runtime.message_center_sensors`` instead of the
        entity component's private instances; the handle goes through
        ``async_on_remove`` like every other subscription.
        """
        await super().async_added_to_hass()
        uuid_action = str(self._block.uuid_action)
        self._runtime.message_center_sensors[uuid_action] = self

        def _unregister() -> None:
            self._runtime.message_center_sensors.pop(uuid_action, None)

        self.async_on_remove(_unregister)

    @property
    def native_value(self) -> str | None:
        """The highest severity bucket among open entries; unknown until the first reply."""
        if self._entries is None:
            return None
        return message_center_summary(self._entries).max_severity.name.lower()

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        """The per-severity counts of open entries (``sensor.md`` §11)."""
        if self._entries is None:
            return None
        counts = message_center_summary(self._entries).counts
        return {severity.name.lower(): counts.get(severity, 0) for severity in Severity}

    def _receive(self, raw: RawValue) -> bool:
        """Ask for one fetch when ``changed`` moved; the value itself is never shown."""
        if not super()._receive(raw):
            return False
        self._wanted = raw
        if self._task is None or self._task.done():
            self._task = self._entry.async_create_background_task(
                self.hass, self._async_resync(), name=f"{DOMAIN} message centre {self._block.uuid_action}"
            )
        return False

    async def _async_resync(self) -> None:
        """Fetch until the reply answers the newest ``changed``; a stale reply is dropped."""
        while True:
            wanted = self._wanted
            try:
                result = await self._runtime.session.command(self._block.get_entries_command())
            except LoxoneError as err:
                _LOGGER.debug("message centre entries request failed: %s", type(err).__name__)
                if self._wanted != wanted:
                    continue  # a newer ``changed`` arrived meanwhile: one request for it still goes out (§7)
                return
            if self._wanted != wanted:
                continue
            if result.value is None:
                return
            self._entries = parse_message_entries(result.value)
            self.async_write_ha_state()
            return

    async def async_will_remove_from_hass(self) -> None:
        """Stop a fetch still in flight."""
        if self._task is not None:
            self._task.cancel()
        await super().async_will_remove_from_hass()


class LoxoneFirmwareSensor(LoxoneHubSensor):
    """The firmware version from the connection probe, never ``msInfo`` (``sensor.md`` §8)."""

    @property
    def native_value(self) -> str | None:
        """Parts joined, a whole string passed through (``software_version_string``); unusable → unknown."""
        probe = self._runtime.session.probe
        version = software_version_string(probe.version) if probe is not None else ""
        return version or None


class LoxoneSampledSensor(LoxoneHubSensor):
    """A hub diagnostic sampled from the session counters on :data:`SAMPLE_INTERVAL` (``sensor.md`` §8)."""

    async def async_added_to_hass(self) -> None:
        """Take a first sample now, then one per interval."""
        await super().async_added_to_hass()
        self._sample()
        self.async_on_remove(async_track_time_interval(self.hass, self._on_interval, SAMPLE_INTERVAL))

    @callback
    def _on_interval(self, _now: datetime) -> None:
        self._sample()
        self.async_write_ha_state()

    def _sample(self) -> None:
        """Read the session counters (no network: the library keeps them)."""
        raise NotImplementedError


class LoxoneTrafficSensor(LoxoneSampledSensor):
    """Messages per minute in one direction; the cumulative counter is the ``total`` attribute."""

    def __init__(
        self, entry: LoxoneConfigEntry, description: SensorEntityDescription, unique_id: str, *, inbound: bool
    ) -> None:
        """Bind the direction; the rate is unknown until a whole interval was sampled."""
        super().__init__(entry, description, unique_id)
        self._inbound = inbound
        self._total: int | None = None
        self._rate: float | None = None

    def _sample(self) -> None:
        stats = self._runtime.session.stats
        total = stats.messages_in if self._inbound else stats.messages_out
        if self._total is not None:
            minutes = SAMPLE_INTERVAL.total_seconds() / 60
            self._rate = round(max(total - self._total, 0) / minutes, 1)
        self._total = total

    @property
    def native_value(self) -> float | None:
        """Messages per minute over the last interval; 0 when nothing arrived."""
        return self._rate

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        """``total``: the cumulative message counter (``sensor.md`` §11)."""
        return None if self._total is None else {"total": self._total}


class LoxoneKeepAliveSensor(LoxoneSampledSensor):
    """When the last keep-alive reply arrived; unknown until one was seen (``sensor.md`` §8)."""

    _value: datetime | None = None

    def _sample(self) -> None:
        since = self._runtime.session.stats.seconds_since_keepalive
        self._value = None if since is None else (dt_util.utcnow() - timedelta(seconds=since)).replace(microsecond=0)

    @property
    def native_value(self) -> datetime | None:
        """The moment, to the second."""
        return self._value


def _message_center_id(block: MessageCenter) -> str:
    """``<uuidAction>`` of the message-centre block (``sensor.md`` §7; ``storage-layout.md`` §3 row 1's shape).

    The builder reads only ``uuid_action``, which the library's ``MessageCenter``
    carries like a control does.
    """
    return unique_ids.primary(cast("Control", block))


HUB_NOTIFICATION: Final = SensorEntityDescription(key="notification", translation_key="notification")
HUB_KEEP_ALIVE: Final = SensorEntityDescription(
    key="last_state_message",
    translation_key="last_state_message",
    device_class=SensorDeviceClass.TIMESTAMP,
    entity_registry_enabled_default=False,
)
HUB_FIRMWARE: Final = SensorEntityDescription(key="firmware_version", translation_key="firmware_version")
HUB_TRAFFIC_IN: Final = SensorEntityDescription(
    key="messages_in",
    translation_key="messages_in",
    native_unit_of_measurement="msg/min",
    state_class=SensorStateClass.MEASUREMENT,
    suggested_display_precision=1,
)
HUB_TRAFFIC_OUT: Final = dataclasses.replace(HUB_TRAFFIC_IN, key="messages_out", translation_key="messages_out")
MESSAGE_CENTER: Final = SensorEntityDescription(
    key="system_status",
    translation_key="system_status",
    device_class=SensorDeviceClass.ENUM,
    options=[severity.name.lower() for severity in Severity],
)


def extra_entities(entry: LoxoneConfigEntry) -> list[Entity]:
    """Build the sensors that are not one control's: contacts, notifications, message centre, hub (§4, §7, §8)."""
    runtime = entry.runtime_data
    structure = runtime.structure
    found: list[Entity] = [
        LoxoneContactSensor(entry, item, CONTACT_POSITION)
        for item in monitored_contacts(structure)
        if "windowStates" in item.monitor.states
    ]
    if (notifications := structure.global_states.states.get("notifications")) is not None:
        found.append(LoxoneNotificationSensor(entry, HUB_NOTIFICATION, unique_ids.state(notifications), notifications))
    found += [
        LoxoneMessageCenterSensor(entry, MESSAGE_CENTER, block)
        for block in MessageCenter.all_from_structure(structure)
        if block.changed_state_uuid is not None and block.uuid_action
    ]
    serial = runtime.serial
    if serial:  # every serial-bearing id needs the serial (§8)
        diag = functools.partial(unique_ids.miniserver_diag, serial)
        found += [
            LoxoneKeepAliveSensor(entry, HUB_KEEP_ALIVE, diag(unique_ids.HubDiagnostic.KEEP_ALIVE)),
            LoxoneFirmwareSensor(entry, HUB_FIRMWARE, diag(unique_ids.HubDiagnostic.SOFTWARE_VERSION)),
            LoxoneTrafficSensor(entry, HUB_TRAFFIC_IN, diag(unique_ids.HubDiagnostic.TRAFFIC_INBOUND), inbound=True),
            LoxoneTrafficSensor(entry, HUB_TRAFFIC_OUT, diag(unique_ids.HubDiagnostic.TRAFFIC_OUTBOUND), inbound=False),
        ]
    return found


async def async_setup_entry(
    hass: HomeAssistant, entry: LoxoneConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Build the registry's sensors, then the contact, notification, message-centre and hub sensors."""
    await platform_setup.async_setup_platform(
        hass, entry, _hold_back_indoor(hass, entry, async_add_entities), Platform.SENSOR
    )
    async_create_contact_devices(hass, entry, monitored_contacts(entry.runtime_data.structure))
    async_add_entities(extra_entities(entry))
