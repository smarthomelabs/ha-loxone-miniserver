"""The ``binary_sensor`` platform: digital states, presence, smoke causes, window contacts (WP-B.13).

``docs/spec/entities/binary_sensor.md`` owns this platform: §1 is the inventory
below, §2 the on semantics, §3 the device classes, §4 the window-monitor
contacts, §5 the extra attributes. Nothing here decides on its own:

* **One decoder.** Every on/off decision goes through the library's
  :func:`~aioloxone.controls.inputs.digital_value_is_on` (``foundation.md`` §7);
  the window and lock bits go through the library's contact decoders. No local
  mask, no truthiness, no invented polarity.
* **Unknown, then kept.** An entity is unknown until the Miniserver reports it,
  and a value that carries no information keeps the state it had
  (``binary_sensor.md`` §2) — Home Assistant's ``state`` property is not
  overridden, only :attr:`~LoxoneBinarySensor.is_on`.
* **No ``-locked`` entity.** A control's lock state is the shared
  ``locked``/``locked_by``/``lock_reason`` attributes (``foundation.md`` §5);
  the id is unregistered in ``storage-layout.md`` §3 and this platform does not
  build it (``binary_sensor.md`` §3). The only lock *entity* is the window
  contact's ``-lock``, where the contact itself carries the lock bits.
* **Contacts are B.11's contacts.** ``window_contacts.monitored_contacts`` is
  the single contact set and ``devices.contact_device_info`` the single device
  model, so the position sensor and these contact sensors cannot disagree.

Aggregates ``health`` (B.29) under the one name ``SCHEMAS``.
"""

from __future__ import annotations

import dataclasses
import functools
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final, cast

from aioloxone.controls.climate import Ventilation
from aioloxone.controls.inputs import DigitalKind, InfoOnlyDigital, digital_value_is_on
from aioloxone.controls.security import PresenceDetector, SmokeAlarm, SmokeCause, smoke_causes
from aioloxone.controls.shading import (
    WindowPosition,
    has_lock_info,
    parse_window_states,
    window_position,
    window_unlocked,
)
from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory, Platform
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo

from . import health, platform_setup, unique_ids
from .const import ATTR_DEVICE_TYPE_SUB, DOMAIN
from .devices import contact_device_info
from .entity import SHARED_ATTRIBUTES, LoxoneEntity, LoxoneEntityDescription
from .registry import ControlSchema
from .window_contacts import MonitoredContact, async_create_contact_devices, monitored_contacts

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from aioloxone.structure import Control
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity import Entity
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .entity import RawValue
    from .runtime import LoxoneConfigEntry

_LOGGER = logging.getLogger(__name__)

#: read-only platform: no per-entity work to serialise (``foundation.md`` §3, owner decision O2).
PARALLEL_UPDATES = 0

#: The state each entity of the inventory reads (``binary_sensor.md`` §2).
_ACTIVE: Final = "active"
_LEVEL: Final = "level"
_ALARM_CAUSE: Final = "alarmCause"
_PRESENCE: Final = "presence"
_WINDOW_STATES: Final = "windowStates"

#: The detector's own alarm states. They are attributes of the main sensor and
#: never entities of their own (``binary_sensor.md`` §2), so they keep the names
#: the spec gives them.
_ACOUSTIC_ALARM: Final = "acousticAlarm"
_TEST_ALARM: Final = "testAlarm"
_TIME_SERVICE_MODE: Final = "timeServiceMode"
_ARE_ALARM_SIGNALS_OFF: Final = "areAlarmSignalsOff"

#: The alarm states of §2 in the order they are published: 1 = pre-alarm and 2 =
#: main alarm on ``level``, so the two are distinguishable through an attribute.
_ALARM_STATES: Final = (_LEVEL, _ACOUSTIC_ALARM, _TEST_ALARM, _TIME_SERVICE_MODE, _ARE_ALARM_SIGNALS_OFF)

#: The digital half of them, read through the shared decoder (``foundation.md`` §7).
_DIGITAL_ALARM_STATES: Final = frozenset({_ACOUSTIC_ALARM, _TEST_ALARM, _ARE_ALARM_SIGNALS_OFF})

#: The static capability detail naming the causes a detector block can report
#: (``binary_sensor.md`` §3; the same bitmask as the live ``alarmCause``).
_AVAILABLE_ALARMS: Final = "availableAlarms"

#: The ``alarm_cause`` attribute of ``binary_sensor.md`` §5 (the cause list, in the
#: library's own words: a list cannot be translated per value, see ``_alarm_causes``).
ATTR_ALARM_CAUSE: Final = "alarm_cause"
ATTR_MONITOR: Final = "monitor"
ATTR_INSTALL_PLACE: Final = "install_place"
ATTR_RAW_STATE: Final = "raw_state"

#: Exactly one reported cause names what a detector senses; several only say that
#: something is wrong (the last row of ``binary_sensor.md`` §3's table).
_SINGLE_CAUSE: Final = 1

#: ``DigitalKind`` (the library's inference result) as Home Assistant's own words
#: (``binary_sensor.md`` §3). A kind with no row here gets no device class.
_DEVICE_CLASS_BY_KIND: Final = {
    DigitalKind.OPENING: BinarySensorDeviceClass.OPENING,
    DigitalKind.DOOR: BinarySensorDeviceClass.DOOR,
    DigitalKind.WINDOW: BinarySensorDeviceClass.WINDOW,
    DigitalKind.MOTION: BinarySensorDeviceClass.MOTION,
    DigitalKind.MOVING: BinarySensorDeviceClass.MOVING,
    DigitalKind.SMOKE: BinarySensorDeviceClass.SMOKE,
    DigitalKind.GAS: BinarySensorDeviceClass.GAS,
    DigitalKind.MOISTURE: BinarySensorDeviceClass.MOISTURE,
    DigitalKind.VIBRATION: BinarySensorDeviceClass.VIBRATION,
    DigitalKind.POWER: BinarySensorDeviceClass.POWER,
}

#: A cause sensor's device class per reported cause (``binary_sensor.md`` §3's table).
#: Arc fault is ``problem``, never ``power`` (E-88: the class would claim a quantity).
_DEVICE_CLASS_BY_CAUSE: Final = {
    SmokeCause.SMOKE: BinarySensorDeviceClass.SMOKE,
    SmokeCause.WATER: BinarySensorDeviceClass.MOISTURE,
    SmokeCause.TEMPERATURE: BinarySensorDeviceClass.HEAT,
    SmokeCause.ARC_FAULT: BinarySensorDeviceClass.PROBLEM,
}

#: The main sensor's class when the block reports several causes or none can be
#: read: the family's own ``smoke``, not ``safety`` (``binary_sensor.md`` §3, integrator
#: ruling 2026-11-15; ``storage-layout.md`` §3a carries ``smoke`` for this entity, so
#: a taken-over house keeps the class it already has).
_AMBIGUOUS_CAUSE_CLASS: Final = BinarySensorDeviceClass.SMOKE

#: An entity's on/off decision over the reported values; ``None`` is no information.
type OnFn = Callable[[Control, Mapping[str, RawValue]], bool | None]
#: The same decision for one contact, whose value sits at ``index`` in ``windowStates`` (§4).
type ContactOnFn = Callable[[int, Control, Mapping[str, RawValue]], bool | None]
#: The platform's own extra attributes of ``binary_sensor.md`` §5.
type AttrsFn = Callable[[Control, Mapping[str, RawValue]], Mapping[str, Any]]
#: The device class a control's own data gives an entity (``binary_sensor.md`` §3).
type ClassFn = Callable[[Control], BinarySensorDeviceClass | None]


@dataclass(frozen=True, kw_only=True)
class LoxoneBinarySensorDescription(LoxoneEntityDescription, BinarySensorEntityDescription):
    """A binary sensor: what it reads, and the control's own data that names its class.

    Attributes:
        device_class_fn: The device class this control's data gives (the digital
            inference, or the detector's cause bitmask); ``None`` keeps the
            description's own ``device_class``.
    """

    device_class_fn: ClassFn | None = None


class LoxoneBinarySensor(LoxoneEntity, BinarySensorEntity):
    """One read-only digital sensor: unknown until reported, then kept (``binary_sensor.md`` §2)."""

    entity_description: LoxoneBinarySensorDescription
    #: ``timeServiceMode`` is a countdown: recording it would write a row per tick.
    _unrecorded_attributes = frozenset(
        {
            ATTR_DEVICE_TYPE_SUB,
            _TIME_SERVICE_MODE,
            *SHARED_ATTRIBUTES,  # feature: diagnostics
        }
    )
    _is_on: bool | None = None

    @property
    def is_on(self) -> bool | None:
        """The last decision the reported values supported; ``None`` before the first one."""
        return self._is_on

    @property
    def device_class(self) -> BinarySensorDeviceClass | None:
        """The row's class, or the class this control's own text, category or bitmask gives."""
        description = self.entity_description
        return (
            description.device_class
            if description.device_class_fn is None
            else description.device_class_fn(self.control)
        )

    def _apply(self, name: str, value: RawValue) -> bool:
        """Re-decide on the whole reported set; an unreadable value is no information (§2)."""
        changed = super()._apply(name, value)
        decision = self.entity_description.value_fn(self.control, self.values)
        if decision is None or decision == self._is_on:
            return changed
        self._is_on = decision
        return True


# --------------------------------------------------------------- the shared decoder


def _digital(name: str) -> OnFn:
    """Read one state through the shared on/off decoder; a state that never arrived is no information."""

    def value(_control: Control, values: Mapping[str, RawValue]) -> bool | None:
        return digital_value_is_on(values.get(name))

    return value


# ------------------------------------------------------------- device-class inference


def inferred_device_class(control: Control) -> BinarySensorDeviceClass | None:
    """Infer what an ``InfoOnlyDigital`` appears to sense, from its own texts and its category (§3).

    The library owns the wording table (:meth:`InfoOnlyDigital.infer_kind`, the
    single flip point for **LC-A.9-6** / ``F#16``); this only puts its answer
    into Home Assistant's words. No phrase matches → no device class, which is
    honest; a wrong class is worse (``binary_sensor.md`` §3).
    """
    kind = cast("InfoOnlyDigital", control).infer_kind()
    return None if kind is None else _DEVICE_CLASS_BY_KIND.get(kind)


def reported_causes(control: Control) -> frozenset[SmokeCause]:
    """Return the causes a detector block can report, decoded from its static detail by the library (§3).

    ``details.availableAlarms`` carries the same bitmask as the live
    ``alarmCause`` [D Structure File v17 p. 120-121]; an unreadable detail
    reports no cause, exactly as the live mask does.
    """
    return smoke_causes(control.details.get(_AVAILABLE_ALARMS))


def smoke_device_class(control: Control) -> BinarySensorDeviceClass:
    """Give the main sensor the one cause the block reports, else the family's ``smoke`` (§3).

    Exactly one reported cause says what the block senses; several, or a detail
    that cannot be read, only say that something is wrong — and the last row of
    the §3 table names the family default for that, not a class no Loxone smoke
    detector ever had.
    """
    causes = reported_causes(control)
    if len(causes) != _SINGLE_CAUSE:
        return _AMBIGUOUS_CAUSE_CLASS
    return _DEVICE_CLASS_BY_CAUSE[next(iter(causes))]


def _reports_cause(cause: SmokeCause) -> Callable[[Control], bool]:
    """Match a cause row only on a block whose capability detail names that cause."""

    def matches(control: Control) -> bool:
        return cause in reported_causes(control)

    return matches


def _cause_id(control: Control, cause: SmokeCause) -> str:
    """``<uuidAction>-cause_<name>`` with the library's cause name verbatim (§3; ``storage-layout.md`` §3)."""
    return unique_ids.new_id(control.uuid_action, "-cause_{name}", SmokeAlarm.loxone_type, name=cause.value)


def _alarm_causes(_control: Control, values: Mapping[str, RawValue]) -> Mapping[str, Any]:
    """Return the ``alarm_cause`` list: the library's cause names, verbatim (§3, §5).

    Home Assistant translates the value of **one** attribute — the lookup is
    ``…state_attributes.<attribute>.state.<value>``, and a value that is neither a
    string nor an Enum is handed back unchanged — so a list of cause names is
    shown as written, in any language. These are the library's words
    (``arc_fault`` included), not English labels, and the strings file carries no
    per-value translations for them: an entry that can never be reached is how a
    wrong claim survives a review. Whether this attribute should be one translated
    value instead of a list is the shape question **LC-B.13-3**. Absent while the
    mask has never arrived, empty when it claims no cause.
    """
    if _ALARM_CAUSE not in values:
        return {}
    causes = smoke_causes(values[_ALARM_CAUSE])
    return {ATTR_ALARM_CAUSE: [cause.value for cause in SmokeCause if cause in causes]}


def _alarm_attributes(_control: Control, values: Mapping[str, RawValue]) -> Mapping[str, Any]:
    """Return the detector's own alarm states as attributes of the main sensor (§2).

    The digital three go through the library's shared decoder. ``level`` and
    ``timeServiceMode`` carry the number as the Miniserver reported it — 1 is the
    pre-alarm and 2 the main alarm, and 99999 in ``timeServiceMode`` means
    "infinite", which is why neither is turned into words or a duration here: the
    library owns those decoders and has none yet. A state that never arrived is
    absent, and so is a digital state that carries no information; ``level`` and
    ``timeServiceMode`` are passed through as reported.
    """
    attributes: dict[str, Any] = {}
    for name in _ALARM_STATES:
        if name not in values:
            continue
        if name in _DIGITAL_ALARM_STATES:
            decision = digital_value_is_on(values[name])
            if decision is None:
                continue
            attributes[name] = decision
        else:
            attributes[name] = values[name]
    return attributes


def _digital_sub_label(sub: str, *merged: AttrsFn) -> AttrsFn:
    """Carry the frozen ``device_type_sub`` refinement of the digital family (§9).

    The legacy label stays in ``device_type``; the real kind lives here, so a
    taken-over automation that filtered on the refinement still matches
    (``foundation.md`` §9, ``storage-layout.md`` §2). Extra attributes of the row
    are kept, merged in order.
    """

    def value(control: Control, values: Mapping[str, RawValue]) -> Mapping[str, Any]:
        attributes: dict[str, Any] = {ATTR_DEVICE_TYPE_SUB: sub}
        for attrs in merged:
            attributes.update(attrs(control, values))
        return attributes

    return value


def _cause_is_on(cause: SmokeCause) -> OnFn:
    """On when that bit is set in the live mask; no mask yet claims no cause (§3).

    A cause sensor is asked to decide after *every* value of its control, and it
    follows ``jLocked`` like every other entity (``foundation.md`` §5), so the
    mask can still be absent when the decision runs. Absent or unreadable is no
    information — the sensor stays unknown, it never raises.
    """

    def value(_control: Control, values: Mapping[str, RawValue]) -> bool | None:
        if _ALARM_CAUSE not in values:
            return None
        return cause in smoke_causes(values[_ALARM_CAUSE])

    return value


def _has_state(name: str) -> Callable[[Control], bool]:
    """Match only a control that advertises the state this entity's id and value come from."""
    return lambda control: bool(control.states.get(name))


def _refuses_presence(control: Control) -> bool:
    """Refuse the presence card only when the block *names* ``hasPresence`` and answers ``false``.

    ``LIB ventilation`` §States lists ``hasPresence`` among the block's capability details, and
    the library's parse answers it (:attr:`~aioloxone.controls.climate.Ventilation.typed_details`
    → :attr:`~aioloxone.controls.climate.VentilationDetails.has_presence`). The owner's rule
    (``LC-I.F9-5``, owner decision 2026-11-21): the card is dropped only when the block's
    ``details`` *name* ``hasPresence`` and answer ``false`` — the always-off card the live check
    reported from the owner's house on 2026-11-20. A block that does not name the detail keeps
    the card: silence is not a refusal, and that is what legacy and main ship. A refusing row
    still applies (:class:`~.registry.ControlSchema.refused`), so an existing install's record
    for the card is removed at setup under the row's own reason.
    """
    ventilation = cast("Ventilation", control)
    return "hasPresence" in ventilation.details and not ventilation.typed_details.has_presence


def _presence_state_id(control: Control) -> str:
    """Return the ventilation block's ``presence`` **state uuid** (``storage-layout.md`` §3, frozen)."""
    return unique_ids.state(control.states[_PRESENCE])


# ------------------------------------------------------------- the window-monitor contacts


def _contact_id(contact_uuid: str, suffix: str, _control: Control) -> str:
    """``<contact uuid><suffix>``: keyed on the contact, never the reporting monitor (frozen)."""
    return unique_ids.suffixed(contact_uuid, suffix)


def _contact_codes(values: Mapping[str, RawValue]) -> tuple[int | None, ...] | None:
    return parse_window_states(values[_WINDOW_STATES]) if _WINDOW_STATES in values else None


def _code(index: int, values: Mapping[str, RawValue]) -> int | None:
    """Return this contact's value, or nothing when the monitor has not reported it (§4)."""
    codes = _contact_codes(values)
    return None if codes is None or index >= len(codes) else codes[index]


def _contact_is_open(index: int, _control: Control, values: Mapping[str, RawValue]) -> bool | None:
    """On when the contact is tilted or open; offline (0) is no information (§4)."""
    code = _code(index, values)
    position = None if code is None else window_position(code)
    return (
        None
        if position is None or position is WindowPosition.UNKNOWN
        else position
        in {
            WindowPosition.TILTED,
            WindowPosition.OPEN,
        }
    )


def _contact_is_unlocked(index: int, _control: Control, values: Mapping[str, RawValue]) -> bool | None:
    """On while unlocked — and always on once the contact is open or tilted (§4).

    The lock half of the bits comes from the library. §4 then adds the position
    rule: a contact that is not closed cannot be locked, so a position-only
    report (`4`, `2`) reads unlocked instead of answering "no information" and
    leaving an earlier locked report on screen.
    """
    code = _code(index, values)
    if code is None:
        return None
    if window_position(code) in {WindowPosition.OPEN, WindowPosition.TILTED}:
        return True
    return window_unlocked(code)


def _contact_reported(index: int, entity: LoxoneEntity) -> bool:
    """Unavailable while the monitor reports the contact offline (0) or too short a list (§4)."""
    codes = _contact_codes(entity.values)
    if codes is None:
        return True  # nothing reported yet: unknown, not unavailable
    return index < len(codes) and codes[index] != 0


def _contact_attributes(
    index: int, install_place: str, control: Control, values: Mapping[str, RawValue]
) -> Mapping[str, Any]:
    """``monitor``, ``install_place`` and ``raw_state`` (``binary_sensor.md`` §5)."""
    attributes: dict[str, Any] = {ATTR_MONITOR: control.name}
    if install_place:
        attributes[ATTR_INSTALL_PLACE] = install_place
    code = _code(index, values)
    if code is not None:
        attributes[ATTR_RAW_STATE] = code
    return attributes


def _bind_contact(
    description: LoxoneBinarySensorDescription, item: MonitoredContact, suffix: str, is_on: ContactOnFn
) -> LoxoneBinarySensorDescription:
    """Bind one contact description to one contact: its id, its value, its report, its attributes (§4)."""
    contact = item.contact
    return dataclasses.replace(
        description,
        unique_id_fn=functools.partial(_contact_id, contact.uuid, suffix),
        value_fn=functools.partial(is_on, contact.index),
        available_fn=functools.partial(_contact_reported, contact.index),
        attrs_fn=functools.partial(_contact_attributes, contact.index, contact.install_place),
    )


class _ShortReports:
    """Which monitors have already had a short contact report logged (§4).

    One object per setup, handed to every contact sensor of that setup: §4 wants a
    value list shorter than the monitor's own contact list said **once per
    monitor**, not once per contact per update — a house with ten windows on one
    monitor would otherwise write ten lines every time it moves.
    """

    def __init__(self) -> None:
        """Hold the monitors whose mismatch has been reported."""
        self._logged: set[str] = set()

    def note(self, item: MonitoredContact, arrived: int) -> None:
        """Log the reporting monitor the first time its report carries fewer values than contacts (§4)."""
        expected = len(item.monitor.contacts)
        monitor_uuid = item.monitor.uuid
        if arrived >= expected or monitor_uuid in self._logged:
            return
        self._logged.add(monitor_uuid)
        _LOGGER.warning(
            "monitor %s lists %d window contacts but reported %d values: every contact without a value "
            "is unavailable until the monitor reports it",
            monitor_uuid,
            expected,
            arrived,
        )


class _ContactLocks:
    """Which contacts already have a lock sensor, so the one the hardware proves is built once (§4)."""

    def __init__(self, entry: LoxoneConfigEntry, registry: er.EntityRegistry) -> None:
        """Hold the entry whose add-entities callback creates one, and the contacts seen so far."""
        self._entry = entry
        self._registry = registry
        self._seen: set[str] = set()

    def already_exists(self, contact_uuid: str) -> bool:
        """Whether the contact already has a lock sensor in the registry: a takeover left it (§4)."""
        uid = unique_ids.suffixed(contact_uuid, "-lock")
        return self._registry.async_get_entity_id(Platform.BINARY_SENSOR.value, DOMAIN, uid) is not None

    def note(self, contact_uuid: str) -> None:
        """Remember that this contact's lock sensor is being built."""
        self._seen.add(contact_uuid)

    def offer(self, item: MonitoredContact) -> None:
        """Build the contact's lock sensor on the first lock bit it reports — and only then (§4).

        One sensor per contact per setup: the contact that already has one, because
        the registry held its frozen id, must not get a second one when its bits
        arrive.
        """
        contact = item.contact
        if contact.uuid in self._seen:
            return
        self.note(contact.uuid)
        _LOGGER.debug("contact %s reported a lock bit: building its lock sensor", contact.uuid)
        self._entry.runtime_data.add_entities[Platform.BINARY_SENSOR]([LoxoneContactLockSensor(self._entry, item)])


class _LoxoneContactSensor(LoxoneBinarySensor):
    """One entity of one window-monitor contact, keyed on and riding the **contact's** device (§4)."""

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        item: MonitoredContact,
        description: LoxoneBinarySensorDescription,
        suffix: str,
        is_on: ContactOnFn,
    ) -> None:
        """Bind the reporting monitor, then re-key the entity and its device on the contact."""
        super().__init__(
            entry, item.monitor, _bind_contact(description, item, suffix, is_on), device_control=item.monitor
        )
        self.item = item
        info = contact_device_info(item.contact, entry.runtime_data, monitor=item.monitor)
        self._attr_device_info = DeviceInfo(identifiers=info.identifiers)


class LoxoneContactSensor(_LoxoneContactSensor):
    """The contact sensor of one window monitor contact; it also watches for the contact's lock input (§4)."""

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        item: MonitoredContact,
        description: LoxoneBinarySensorDescription,
        on_lock_bit: Callable[[MonitoredContact], None],
        short_reports: _ShortReports,
    ) -> None:
        """Bind the contact, and remember who to tell the first time a lock bit arrives."""
        super().__init__(entry, item, description, "-window", _contact_is_open)
        self._on_lock_bit = on_lock_bit
        self._short_reports = short_reports
        self._lock_seen = False

    def _apply(self, name: str, value: RawValue) -> bool:
        """Ask for the lock sensor the first time this contact's bits carry lock information (§4).

        The same report is where a too-short value list is noticed, once per monitor.
        """
        changed = super()._apply(name, value)
        if name == _WINDOW_STATES:
            codes = _contact_codes(self.values)
            if codes is not None:
                self._short_reports.note(self.item, len(codes))
            if not self._lock_seen:
                code = _code(self.item.contact.index, self.values)
                if code is not None and has_lock_info(code):
                    self._lock_seen = True
                    self._on_lock_bit(self.item)
        return changed


class LoxoneContactLockSensor(_LoxoneContactSensor):
    """The lock sensor of one contact: on while unlocked, class ``lock`` (§4)."""

    def __init__(self, entry: LoxoneConfigEntry, item: MonitoredContact) -> None:
        """Bind the contact's lock sensor to the reporting monitor and the contact's device."""
        super().__init__(entry, item, LOCK, "-lock", _contact_is_unlocked)


# -------------------------------------------------------------------- rows

#: ``binary_sensor.md`` §1: a virtual state, classed by its own on/off texts or its category (§3).
DIGITAL_STATUS: Final = LoxoneBinarySensorDescription(
    key="digital_status",
    state_keys=(_ACTIVE,),
    primary=True,
    value_fn=_digital(_ACTIVE),
    device_class_fn=inferred_device_class,
    attrs_fn=_digital_sub_label(InfoOnlyDigital.loxone_type),
)

#: ``binary_sensor.md`` §1: the presence detector; class ``presence``, no occupancy move (§2).
PRESENCE_DETECTOR: Final = LoxoneBinarySensorDescription(
    key="presence_detector",
    state_keys=(_ACTIVE,),
    primary=True,
    device_class=BinarySensorDeviceClass.PRESENCE,
    value_fn=_digital(_ACTIVE),
    attrs_fn=_digital_sub_label("presence"),
)

#: ``binary_sensor.md`` §1: the detector's main sensor — level 1 (pre-alarm) and 2 are both on (§2).
SMOKE_ALARM: Final = LoxoneBinarySensorDescription(
    key="smoke_alarm",
    translation_key="smoke_alarm",
    state_keys=(_LEVEL, _ALARM_CAUSE, _ACOUSTIC_ALARM, _TEST_ALARM, _TIME_SERVICE_MODE, _ARE_ALARM_SIGNALS_OFF),
    primary=True,
    value_fn=_digital(_LEVEL),
    device_class_fn=smoke_device_class,
    attrs_fn=_digital_sub_label("smoke", _alarm_causes, _alarm_attributes),
)

#: ``binary_sensor.md`` §1: the ventilation block's presence **input**, next to the fan entity,
#: only for a block whose ``hasPresence`` detail says it has that input (§2, ``LC-I.F9-5``).
VENTILATION_PRESENCE: Final = LoxoneBinarySensorDescription(
    key="ventilation_presence",
    translation_key="presence",
    state_keys=(_PRESENCE,),
    unique_id_fn=_presence_state_id,
    device_class=BinarySensorDeviceClass.PRESENCE,
    value_fn=_digital(_PRESENCE),
)

#: The contact sensor: the contact device's main entity, on when tilted or open (§4).
CONTACT: Final = LoxoneBinarySensorDescription(
    key="window_contact",
    state_keys=(_WINDOW_STATES,),
    primary=True,
    device_class=BinarySensorDeviceClass.WINDOW,
)

#: The contact's lock sensor: appears only once a lock bit was reported, on = unlocked (§4).
LOCK: Final = LoxoneBinarySensorDescription(
    key="window_lock",
    translation_key="lock",
    state_keys=(_WINDOW_STATES,),
    device_class=BinarySensorDeviceClass.LOCK,
)


def _cause_row(cause: SmokeCause) -> ControlSchema:
    """One cause sensor: diagnostic, off by default, named by the library's cause (§1, §3)."""
    return ControlSchema(
        control_types=frozenset({SmokeAlarm.loxone_type}),
        platform=Platform.BINARY_SENSOR,
        description=LoxoneBinarySensorDescription(
            key=f"cause_{cause.value}",
            translation_key=f"cause_{cause.value}",
            entity_category=EntityCategory.DIAGNOSTIC,
            entity_registry_enabled_default=False,
            state_keys=(_ALARM_CAUSE,),
            unique_id_fn=functools.partial(_cause_id, cause=cause),
            device_class=_DEVICE_CLASS_BY_CAUSE[cause],
            value_fn=_cause_is_on(cause),
            attrs_fn=_digital_sub_label("smoke"),
        ),
        entity_cls=LoxoneBinarySensor,
        predicate=_reports_cause(cause),
    )


#: This platform's own rows (B.13); the shared modules' rows are pre-wired below so
#: their packages never edit this file (prompts README §2).
_OWN: tuple[ControlSchema, ...] = (
    ControlSchema(
        control_types=frozenset({InfoOnlyDigital.loxone_type}),
        platform=Platform.BINARY_SENSOR,
        description=DIGITAL_STATUS,
        entity_cls=LoxoneBinarySensor,
    ),
    ControlSchema(
        control_types=frozenset({PresenceDetector.loxone_type}),
        platform=Platform.BINARY_SENSOR,
        description=PRESENCE_DETECTOR,
        entity_cls=LoxoneBinarySensor,
    ),
    ControlSchema(
        control_types=frozenset({SmokeAlarm.loxone_type}),
        platform=Platform.BINARY_SENSOR,
        description=SMOKE_ALARM,
        entity_cls=LoxoneBinarySensor,
    ),
    # One row per cause the library can name (§3); the predicate keeps a block's own
    # set, so a water-only detector never grows a smoke-cause card.
    *(_cause_row(cause) for cause in SmokeCause),
    ControlSchema(
        control_types=frozenset({Ventilation.loxone_type}),
        platform=Platform.BINARY_SENSOR,
        description=VENTILATION_PRESENCE,
        entity_cls=LoxoneBinarySensor,
        predicate=_has_state(_PRESENCE),
        refused=_refuses_presence,
    ),
)

SCHEMAS: tuple[ControlSchema, ...] = (*_OWN, *health.SCHEMAS)


def extra_entities(hass: HomeAssistant, entry: LoxoneConfigEntry) -> list[Entity]:
    """Build the binary sensors that are not one control's: the window-monitor contacts and their locks (§4)."""
    locks = _ContactLocks(entry, er.async_get(hass))
    short_reports = _ShortReports()
    entities: list[Entity] = []
    for item in monitored_contacts(entry.runtime_data.structure):
        if _WINDOW_STATES not in item.monitor.states:
            continue
        if locks.already_exists(item.contact.uuid):
            entities.append(LoxoneContactLockSensor(entry, item))
            locks.note(item.contact.uuid)
        entities.append(LoxoneContactSensor(entry, item, CONTACT, locks.offer, short_reports))
    return entities


async def async_setup_entry(
    hass: HomeAssistant, entry: LoxoneConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Build the registry's binary sensors, then the window-contact sensors of the same contact set."""
    await platform_setup.async_setup_platform(hass, entry, async_add_entities, Platform.BINARY_SENSOR)
    async_create_contact_devices(hass, entry, monitored_contacts(entry.runtime_data.structure))
    async_add_entities(extra_entities(hass, entry))
