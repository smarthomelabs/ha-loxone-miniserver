"""Registry rows for the energy blocks, on the ``sensor`` platform (WP-B.12, ``sensor.md`` §2).

Five energy families, **five tables**: the register set belongs to ``Meter``
alone (§2.1). The library's register loop answers for no other block [O —
``LIB energy``, "Meter never yields registers for the other energy blocks"], so
running the Meter table over ``EnergyManager``, ``EnergyManager2``, ``PowerUnit``
and ``Wallbox`` made cards whose stream never exists (§2.6). Every row below
exists only for a state its block actually advertises.

===========================  =========================================================================
Block                        Rows (``sensor.md`` §2.1-§2.5)
===========================  =========================================================================
``Meter``                    ``actual``, ``total``, ``totalNeg``, ``storage``, the eight period totals
``EnergyManager``            none — its only value states are the ``loads`` text event (§2.3)
``EnergyManager2``           ``Gpwr``, ``Spwr``, ``Ppwr``, ``Ssoc``, ``MinSoc``, ``MaxSpwr``
``PowerUnit``                ``outputPower``, ``CP1``…``CP7``, ``batteryStateOfCharge``, ``supplyTimeRemaining``
``Wallbox`` / ``Wallbox2``   ``actual``, ``total``, ``limit``, ``pricePerHour``, ``pricePerkWh``
``EnergyFlowMonitor``        none in 1.0 — a node tree, gated by ``LC-I.F9-3`` (§2.7)
===========================  =========================================================================

Every sub-reading is named by a ``translation_key``, rides the control's own
device (``storage-layout.md`` §2) and is identified by its **state uuid**
(frozen, ``storage-layout.md`` §3). Bitmasks and JSON documents are attributes,
never numbers (§2.4, §2.5, §2.7): a number on a card invites an automation on a
bit layout the document does not freeze.

``EnergyManager`` (v1) and ``EnergyFlowMonitor`` get a row that builds nothing:
both are supported blocks the spec simply gives no sensor in 1.0, and a row that
applies but excludes is how the registry says "supported, nothing to build"
(:attr:`.registry.ControlSchema.exclude`) — B.26 must not list them as
unsupported.

Why ``SCHEMAS`` is built on first access: ``sensor.py`` imports this module at
module level (the WP-B.5 pre-wire, prompts README §2) while the description and
entity classes the rows need are B.11's, defined further down that same file — a
module-level ``from .sensor import …`` here would read a half-built module. The
PEP 562 ``__getattr__`` at the foot of this file defers the build to the first
read of ``SCHEMAS``, which is after ``sensor`` has finished: ``sensor.py`` reads
it at the foot of its own module and :func:`.registry.all_schemas` at call time.
"""

from __future__ import annotations

import dataclasses
from datetime import datetime
from typing import TYPE_CHECKING, Any, Final

from aioloxone.controls.energy import (
    NO_PRICE_SENTINEL,
    EnergyFlowMonitor,
    EnergyManager,
    EnergyManager2,
    EnergyRole,
    Meter,
    MeterType,
    PowerUnit,
    Wallbox,
    Wallbox2,
    meter_format,
    parse_wallbox_session,
    supply_time_remaining,
)
from aioloxone.controls.inputs import analog_value
from aioloxone.structure import parse_format
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import PERCENTAGE, EntityCategory, Platform, UnitOfEnergy, UnitOfPower

from . import unique_ids
from .registry import ControlSchema
from .units import SensorFormat, unit_row

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

    from aioloxone.structure import Control, JsonValue, Structure

    from .entity import LoxoneEntity, RawValue
    from .sensor import LoxoneSensorDescription

type ValueFn = Callable[[Control, Mapping[str, RawValue]], Any]
type FormatFn = Callable[[Control, Structure], SensorFormat]
type AttributesFn = Callable[[Control, Mapping[str, RawValue]], Mapping[str, Any]]
type Predicate = Callable[[Control], bool]

#: The frozen legacy ``device_type`` label of the meter family (``foundation.md`` §9).
#: It is set on the rows whose **ids are frozen** (a taken-over entity keeps the
#: attribute its automations read); a new-id energy reading reports its control
#: type instead.
ANALOG_DEVICE_TYPE: Final = "analog"

#: Attributes for the documents and bitmasks the spec keeps out of states (§2.7).
ATTR_SESSION: Final = "session"
ATTR_FUSE_OUTPUTS: Final = "fuse_outputs"
ATTR_DEVICE_INFO_FLAGS: Final = "device_info_flags"

#: The PowerUnit streams whose payload is a bitmask: attributes, never sensors (§2.4).
_FUSE: Final = "fuse"
_DEVICE_INFO: Final = "deviceInfo"
#: The Wallbox charging-session document (§2.5): an attribute, never a sensor.
_SESSION: Final = "session"

#: Home Assistant's power and energy units a register role may claim. A device
#: class is set only when the format's own token belongs to that family:
#: ``energy`` beside a ``kW`` unit, or beside no unit at all, is a wrong claim
#: about the number and a warning in Home Assistant's own
#: ``DEVICE_CLASS_UNITS`` check. [I] which format details real blocks carry →
#: ``LC-B.12-1``; the roles and their classes are [D] ``sensor.md`` §2.1.
_POWER_UNITS: Final = frozenset({UnitOfPower.WATT, UnitOfPower.KILO_WATT})
_ENERGY_UNITS: Final = frozenset({UnitOfEnergy.WATT_HOUR, UnitOfEnergy.KILO_WATT_HOUR, UnitOfEnergy.MEGA_WATT_HOUR})

#: [I] The currency tokens a price format may carry as a **bare** token and
#: nothing else (``%.2f€``, ``%.2f EUR``), spelled exactly as listed: the
#: symbols and the upper-case ISO 4217 codes. A rate (``%.3f€/kWh``), a text
#: that only *starts* with a currency (``%.2f € / kWh``, ``%.2f EUR pro h``) and
#: a lower-case spelling are no currency — §2.5 gives ``monetary`` + ``total``
#: only to a plain currency. Which spellings real projects carry, and whether
#: ``details.format`` is there at all, is ``LC-I.F9-6``. The currency is never
#: taken from ``msInfo.currency``.
_CURRENCY_TOKENS: Final = frozenset(
    {
        "€",
        "$",
        "£",
        "¥",
        "₽",
        "CHF",
        "EUR",
        "USD",
        "GBP",
        "PLN",
        "CZK",
        "HUF",
        "DKK",
        "SEK",
        "NOK",
        "AUD",
        "CAD",
    }
)

#: The period totals, in the document's state order (§2.1).
_PERIODS: Final = ("Day", "Week", "Month", "Year")


# ------------------------------------------------------------------ decoders, named and tagged


def _number(name: str) -> ValueFn:
    """Read an analog state through the library: -1 is a reading, never "no reading" (§6)."""

    def value(_control: Control, values: Mapping[str, RawValue]) -> float | None:
        return analog_value(values.get(name))

    return value


def _unit_token(lox_format: str) -> str:
    """Return the format's **first** whole unit token, or the empty text when it carries none."""
    tokens = parse_format(lox_format).unit.split()
    return tokens[0] if tokens else ""


def register_format(role: EnergyRole, lox_format: str) -> SensorFormat:
    """``sensor.md`` §2.1: unit and precision from the register's format detail, classes from its role.

    Unit and precision are read off the format ([D] *Structure File* v17
    p. 101); the device class and state class come from what the register
    *means*, never from the meter's name — a block called "Heat Pump Meter"
    still reports power on ``actual``. A class is claimed only when the format's
    own token belongs to that family, so a meter with no format detail is a
    plain number rather than an ``energy`` sensor with no unit (§2.1: "a sensor
    with no unit rather than a wrong one"). [I] → ``LC-B.12-1``.

    Args:
        role: What the register means, from the library.
        lox_format: The register's display format, after the documented
            ``totalFormatNeg`` → ``totalFormat`` → ``%.1f`` chain.

    Returns:
        The unit, classes and display precision Home Assistant should show.
    """
    info = parse_format(lox_format)
    row = unit_row(_unit_token(lox_format))
    unit = None if row is None else row.unit
    if role is EnergyRole.POWER:
        device_class = SensorDeviceClass.POWER if unit in _POWER_UNITS else None
        state_class = SensorStateClass.MEASUREMENT
    else:
        device_class = SensorDeviceClass.ENERGY if unit in _ENERGY_UNITS else None
        state_class = SensorStateClass.TOTAL_INCREASING
    return SensorFormat(unit, device_class, state_class, info.precision)


def storage_format(details: Mapping[str, JsonValue], *, as_percent: bool) -> SensorFormat:
    """``sensor.md`` §2.2: a storage register is a **level**, never an amount of energy.

    With a usable ``details.storageMax`` **on a storage meter** the reading is a
    percentage of it, and
    ``battery`` is the only Home Assistant percentage class whose state class is
    ``measurement``, so the pair is legal. Without one it is the raw value in
    its own format unit with **no device class**: a number, not a fake percent.
    Neither variant is ever ``energy`` or ``total_increasing`` — a level that
    goes down is not a counter. The division itself is the library's
    :func:`~aioloxone.controls.energy.storage_percent`; whether the Loxone app
    renders the same number stays ``LC-A.12-1`` [D formula, I app side].
    """
    lox_format = meter_format(details, "storage")
    precision = parse_format(lox_format).precision
    if as_percent:
        return SensorFormat(PERCENTAGE, SensorDeviceClass.BATTERY, SensorStateClass.MEASUREMENT, precision)
    row = unit_row(_unit_token(lox_format))
    return SensorFormat(None if row is None else row.unit, None, SensorStateClass.MEASUREMENT, precision)


def storage_level_value(control: Control, values: Mapping[str, RawValue]) -> float | None:
    """Read ``storage`` as a share of ``storageMax``, unclamped, through the library (§2.2) [D]."""
    if not isinstance(control, Meter):
        return None
    return control.storage_level_percent(analog_value(values.get("storage")))


def storage_is_a_level(control: Control) -> bool:
    """Whether the storage register is a state of charge: a **storage** meter with a positive ``storageMax`` (§2.2).

    Both halves are needed. ``storageMax`` is the library's divisor and a
    missing, zero or negative one leaves the raw value (§2.2). And the register
    is a state of charge only on a block that says it *is* storage:
    ``details.type`` unidirectional, bidirectional, the document's ``legacy``
    label for old meter objects or a free-form string is a meter that merely
    carries a storage register, and §2.2 exposes that one "the same plain way"
    — a battery card on it would claim a state of charge the block never
    reported. [I] which ``details.type`` spellings real storage meters carry →
    ``LC-G.14-2`` (the library's meter-type census).
    """
    return (
        isinstance(control, Meter)
        and control.meter_type is MeterType.STORAGE
        and (maximum := control.storage_max) is not None
        and maximum > 0
    )


def _bare_currency(lox_format: str) -> str | None:
    """Return the format's unit text when the **whole** text is one bare currency token (§2.5).

    Reading only the first token would call ``%.2f € / kWh`` (unit ``€``) and
    ``%.2f EUR pro h`` (unit ``EUR``) a currency: what follows the token is part
    of what the number means, and a rate or a per-hour text is not a plain
    currency that ``monetary`` and ``total`` may claim.
    """
    unit = parse_format(lox_format).unit.strip()
    return unit if unit in _CURRENCY_TOKENS else None


def price_format(lox_format: str | None) -> SensorFormat:
    """``sensor.md`` §2.5: a price carries no class and no unit unless its token is a bare currency.

    ``monetary`` accepts only ``state_class=total`` and a plain currency, and an
    instantaneous price is neither; a Loxone price format is usually a **rate**
    (``%.3f€/kWh`` [D `LIB energy`]), so the honest row is no device class, no
    unit and ``measurement``, with a name that says what the number is. Only a
    format whose **whole** unit text is one bare currency token (§2.5, and
    :func:`_bare_currency`) earns ``monetary`` + ``total``. [I] which spellings
    appear → ``LC-I.F9-6``; the currency never comes from ``msInfo.currency``,
    only from this control's own format or nowhere.
    """
    if not lox_format:
        return SensorFormat(state_class=SensorStateClass.MEASUREMENT)
    info = parse_format(lox_format)
    currency = _bare_currency(lox_format)
    if currency is not None:
        return SensorFormat(currency, SensorDeviceClass.MONETARY, SensorStateClass.TOTAL, info.precision)
    return SensorFormat(None, None, SensorStateClass.MEASUREMENT, info.precision)


def _price(name: str) -> ValueFn:
    """Read a price state; the documented -1337 sentinel means *no price*, not a negative one [D]."""

    def value(_control: Control, values: Mapping[str, RawValue]) -> float | None:
        number = analog_value(values.get(name))
        return None if number is None or number == NO_PRICE_SENTINEL else number

    return value


def supply_time_value(_control: Control, values: Mapping[str, RawValue]) -> datetime | None:
    """``supplyTimeRemaining``: the **end** of the backup supply; 0 is unknown, never 1970 (§2.4) [D]."""
    seconds = analog_value(values.get("supplyTimeRemaining"))
    return supply_time_remaining(None if seconds is None else round(seconds))


def _session_document(session: object) -> Mapping[str, Any]:
    """Return the parsed session as plain fields, moments as ISO 8601 text (§2.7)."""
    document: dict[str, Any] = {}
    for field in dataclasses.fields(session):  # type: ignore[arg-type]
        value = getattr(session, field.name)
        document[field.name] = value.isoformat() if isinstance(value, datetime) else value
    return document


def wallbox_session_attributes(_control: Control, values: Mapping[str, RawValue]) -> Mapping[str, Any]:
    """Return the charging-session document as one attribute, decoded by the library (§2.5, §2.7)."""
    raw = values.get(_SESSION)
    if not isinstance(raw, str):
        return {}
    session = parse_wallbox_session(raw)
    return {} if session is None else {ATTR_SESSION: _session_document(session)}


def power_unit_attributes(control: Control, values: Mapping[str, RawValue]) -> Mapping[str, Any]:
    """Return the two decoded PowerUnit bitmasks: output numbers and ``deviceInfo`` flags (§2.4) [D]."""
    if not isinstance(control, PowerUnit):
        return {}
    attributes: dict[str, Any] = {}
    if (fuse := analog_value(values.get(_FUSE))) is not None:
        attributes[ATTR_FUSE_OUTPUTS] = sorted(control.fuses(round(fuse)))
    if (device_info := analog_value(values.get(_DEVICE_INFO))) is not None:
        attributes[ATTR_DEVICE_INFO_FLAGS] = sorted(flag.name for flag in control.flags(round(device_info)))
    return attributes


# ---------------------------------------------------------------------- the registry rows


@dataclasses.dataclass(frozen=True, slots=True)
class _Kit:
    """B.11's description and entity classes, resolved when :data:`SCHEMAS` is first read."""

    description: type[LoxoneSensorDescription]
    entity: type[LoxoneEntity]


def _advertises(*names: str) -> Predicate:
    """Build a predicate: the block advertises every named state (no state, no card)."""

    def predicate(control: Control) -> bool:
        return all(name in control.states for name in names)

    return predicate


def _and(first: Predicate, second: Predicate) -> Predicate:
    """Build a predicate that needs both tests, so a row can add a condition to "advertised"."""

    def predicate(control: Control) -> bool:
        return first(control) and second(control)

    return predicate


def _state_id(state: str) -> Callable[[Control], str]:
    """Return the frozen ``<state uuid>`` id of one reading (``storage-layout.md`` §3)."""

    def unique_id(control: Control) -> str:
        return unique_ids.state(control.states[state])

    return unique_id


def _reading(  # noqa: PLR0913 - one spec table row per call
    kit: _Kit,
    types: Iterable[str],
    state: str,
    key: str,
    *,
    value_fn: ValueFn | None = None,
    attrs_fn: AttributesFn | None = None,
    format_fn: FormatFn | None = None,
    device_class: SensorDeviceClass | None = None,
    state_class: SensorStateClass | None = None,
    unit: str | None = None,
    extra_states: tuple[str, ...] = (),
    device_type: str | None = None,
    diagnostic: bool = False,
    enabled: bool = True,
    predicate: Predicate | None = None,
) -> ControlSchema:
    """One sub-reading on its own state uuid, on the control's device, only when advertised.

    The row exists for the row's own ``state``; ``extra_states`` are attribute
    sources only. A block that reports its value but not the document beside it —
    a wallbox with no ``session`` state, a power unit with no ``fuse`` bitmask —
    keeps its card and simply carries no such attribute (§2.5, §2.7).
    """
    states = (state, *extra_states)
    row_predicate = _advertises(state)
    if predicate is not None:
        row_predicate = _and(row_predicate, predicate)
    fields: dict[str, Any] = {
        "key": key,
        "translation_key": key,
        "state_keys": states,
        "unique_id_fn": _state_id(state),
        "value_fn": _number(state) if value_fn is None else value_fn,
        "device_class": device_class,
        "state_class": state_class,
        "entity_category": EntityCategory.DIAGNOSTIC if diagnostic else None,
        "entity_registry_enabled_default": enabled,
        "device_type": device_type,
    }
    if attrs_fn is not None:
        fields["attrs_fn"] = attrs_fn
    if format_fn is not None:
        fields["format_fn"] = format_fn
    if unit is not None:
        fields["native_unit_of_measurement"] = unit
    return ControlSchema(
        control_types=frozenset(types),
        platform=Platform.SENSOR,
        description=kit.description(**fields),
        entity_cls=kit.entity,
        predicate=row_predicate,
    )


def _nothing_built(kit: _Kit, control_type: str, key: str) -> ControlSchema:
    """Declare a supported block that the spec gives no sensor in 1.0: the row applies and excludes (§2.3, §2.7)."""
    return ControlSchema(
        control_types=frozenset({control_type}),
        platform=Platform.SENSOR,
        description=kit.description(key=key),
        entity_cls=kit.entity,
        exclude=lambda _control, _parent: True,
    )


def _register_format(role: EnergyRole, state: str) -> FormatFn:
    """One Meter-style register: the documented format chain for that state, classified by its role."""

    def found(control: Control, _structure: Structure) -> SensorFormat:
        return register_format(role, meter_format(control.details, state))

    return found


def _price_format(control: Control, _structure: Structure) -> SensorFormat:
    """Read the block's own ``details.format`` for a price state; absent means a bare number (§2.5)."""
    lox_format = control.details.get("format")
    return price_format(lox_format if isinstance(lox_format, str) else None)


def _meter_rows(kit: _Kit) -> tuple[ControlSchema, ...]:
    """``sensor.md`` §2.1: the Meter registers, in the document's state order.

    A register is built only when the block advertises it, so a unidirectional
    meter has no ``Total Neg`` [D the negative detail is missing for it] and a
    pre-13.01 meter has no period totals — absent, not zero [D p. 101]. The
    period totals are four more cards per meter that restate the running total,
    so they start disabled (§2.1, [I] → ``LC-R.5a-11``).
    """

    def register(state: str, key: str, role: EnergyRole, *, enabled: bool = True) -> ControlSchema:
        return _reading(
            kit,
            {Meter.loxone_type},
            state,
            key,
            format_fn=_register_format(role, state),
            device_type=ANALOG_DEVICE_TYPE,
            enabled=enabled,
        )

    return (
        register("actual", "actual", EnergyRole.POWER),
        register("total", "total", EnergyRole.ENERGY_TOTAL),
        register("totalNeg", "total_neg", EnergyRole.ENERGY_EXPORT),
        *_storage_rows(kit),
        *(
            register(f"total{period}", f"total_{period.lower()}", EnergyRole.ENERGY_TOTAL, enabled=False)
            for period in _PERIODS
        ),
        *(
            register(
                f"totalNeg{period}",
                f"total_neg_{period.lower()}",
                EnergyRole.ENERGY_EXPORT,
                enabled=False,
            )
            for period in _PERIODS
        ),
    )


def _storage_rows(kit: _Kit) -> tuple[ControlSchema, ...]:
    """§2.2: the same stream is a battery percentage or a plain number, never energy, never a counter."""
    return (
        _reading(
            kit,
            {Meter.loxone_type},
            "storage",
            "level",
            value_fn=storage_level_value,
            format_fn=lambda control, _structure: storage_format(control.details, as_percent=True),
            device_type=ANALOG_DEVICE_TYPE,
            predicate=storage_is_a_level,
        ),
        _reading(
            kit,
            {Meter.loxone_type},
            "storage",
            "level",
            format_fn=lambda control, _structure: storage_format(control.details, as_percent=False),
            device_type=ANALOG_DEVICE_TYPE,
            predicate=lambda control: not storage_is_a_level(control),
        ),
    )


def _energy_manager_rows(kit: _Kit) -> tuple[ControlSchema, ...]:
    """``sensor.md`` §2.3: the EnergyManager2 readings; the v1 block builds nothing.

    Units are the document's, fixed per row [D p. 61] — no format detail is
    documented for these states, so none is consulted. A negative power is a
    real value (export), never ``unknown`` (§2.3). ``MinSoc`` and ``MaxSpwr`` are
    configuration values, so they are diagnostic and start disabled;
    ``MaxSpwr`` is not offered at all when the block marks it locked (§2.3).
    """
    manager = {EnergyManager2.loxone_type}
    return (
        *_power_readings(
            kit, manager, (("Gpwr", "grid_power"), ("Spwr", "provided_power"), ("Ppwr", "consumed_power"))
        ),
        _reading(
            kit,
            manager,
            "Ssoc",
            "state_of_charge",
            device_class=SensorDeviceClass.BATTERY,
            state_class=SensorStateClass.MEASUREMENT,
            unit=PERCENTAGE,
        ),
        _reading(
            kit,
            manager,
            "MinSoc",
            "minimum_state_of_charge",
            device_class=SensorDeviceClass.BATTERY,
            state_class=SensorStateClass.MEASUREMENT,
            unit=PERCENTAGE,
            diagnostic=True,
            enabled=False,
        ),
        _reading(
            kit,
            manager,
            "MaxSpwr",
            "maximum_power",
            device_class=SensorDeviceClass.POWER,
            state_class=SensorStateClass.MEASUREMENT,
            unit=UnitOfPower.KILO_WATT,
            diagnostic=True,
            enabled=False,
            predicate=lambda control: not (isinstance(control, EnergyManager2) and control.max_spwr_locked),
            # §2.3: not offered when the block says it is not writable.
        ),
    )


def _power_readings(kit: _Kit, types: set[str], readings: tuple[tuple[str, str], ...]) -> tuple[ControlSchema, ...]:
    """Rows whose unit and classes the document fixes as kilowatt / power / measurement (§2.3, §2.4)."""
    return tuple(
        _reading(
            kit,
            types,
            state,
            key,
            device_class=SensorDeviceClass.POWER,
            state_class=SensorStateClass.MEASUREMENT,
            unit=UnitOfPower.KILO_WATT,
        )
        for state, key in readings
    )


def _power_unit_rows(kit: _Kit) -> tuple[ControlSchema, ...]:
    """``sensor.md`` §2.4: the PowerUnit readings; the two bitmasks ride the output power (§2.7)."""
    block = {PowerUnit.loxone_type}
    return (
        _reading(
            kit,
            block,
            "outputPower",
            "output_power",
            device_class=SensorDeviceClass.POWER,
            state_class=SensorStateClass.MEASUREMENT,
            unit=UnitOfPower.KILO_WATT,
            extra_states=(_FUSE, _DEVICE_INFO),
            attrs_fn=power_unit_attributes,
        ),
        *_power_readings(kit, block, tuple((f"CP{index}", f"charge_power_{index}") for index in range(1, 8))),
        _reading(
            kit,
            block,
            "batteryStateOfCharge",
            "battery",
            device_class=SensorDeviceClass.BATTERY,
            state_class=SensorStateClass.MEASUREMENT,
            unit=PERCENTAGE,
        ),
        _reading(
            kit,
            block,
            "supplyTimeRemaining",
            "supply_time_remaining",
            value_fn=supply_time_value,
            device_class=SensorDeviceClass.TIMESTAMP,
        ),
    )


def _wallbox_rows(kit: _Kit) -> tuple[ControlSchema, ...]:
    """``sensor.md`` §2.5: the Wallbox Gen. 2 block, under either spelling of its type name.

    Only ``actual`` + ``total`` of the Meter registers exist here [D p. 41] —
    no ``totalNeg``, no ``storage``, no period totals. The ids of those two are
    frozen, so they keep the legacy ``analog`` ``device_type``.
    """
    block = {Wallbox.loxone_type, Wallbox2.loxone_type}
    return (
        _reading(
            kit,
            block,
            "actual",
            "actual",
            format_fn=_register_format(EnergyRole.POWER, "actual"),
            device_type=ANALOG_DEVICE_TYPE,
            extra_states=(_SESSION,),
            attrs_fn=wallbox_session_attributes,
        ),
        _reading(
            kit,
            block,
            "total",
            "total",
            format_fn=_register_format(EnergyRole.ENERGY_TOTAL, "total"),
            device_type=ANALOG_DEVICE_TYPE,
        ),
        _reading(
            kit,
            block,
            "limit",
            "charge_power_limit",
            device_class=SensorDeviceClass.POWER,
            state_class=SensorStateClass.MEASUREMENT,
            unit=UnitOfPower.KILO_WATT,
        ),
        _reading(
            kit, block, "pricePerHour", "price_per_hour", value_fn=_price("pricePerHour"), format_fn=_price_format
        ),
        _reading(kit, block, "pricePerkWh", "price_per_kwh", value_fn=_price("pricePerkWh"), format_fn=_price_format),
    )


def _rows(kit: _Kit) -> tuple[ControlSchema, ...]:
    """Every energy row: the five families, in ``sensor.md`` §2's order."""
    return (
        *_meter_rows(kit),
        _nothing_built(kit, EnergyManager.loxone_type, "energy_manager_loads"),
        *_energy_manager_rows(kit),
        *_power_unit_rows(kit),
        *_wallbox_rows(kit),
        _nothing_built(kit, EnergyFlowMonitor.loxone_type, "energy_flow_nodes"),
    )


def __getattr__(name: str) -> tuple[ControlSchema, ...]:
    """Build :data:`SCHEMAS` on first read; see the module docstring for why it is deferred."""
    if name != "SCHEMAS":
        unknown = f"module {__name__!r} has no attribute {name!r}"
        raise AttributeError(unknown)
    from .sensor import LoxoneSensor, LoxoneSensorDescription  # noqa: PLC0415 - the cycle, documented above

    schemas = _rows(_Kit(LoxoneSensorDescription, LoxoneSensor))
    globals()["SCHEMAS"] = schemas
    return schemas


#: The energy blocks' rows, built once on first read (:func:`__getattr__`).
SCHEMAS: tuple[ControlSchema, ...]
