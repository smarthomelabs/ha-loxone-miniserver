"""Unit, device class and state class of a numeric sensor from its Loxone format (WP-B.11).

``sensor.md`` §1.1 and §1.2, ``foundation.md`` §6: **one table, in one helper**,
applied to every numeric sensor of every control family (B.12's energy rows read
the same helper). The format string is classified by the library
(``aioloxone.structure.units``: ``parse_format`` for precision and value kind,
``clean_unit`` for the unit text, ``temperature_unit`` for the §5.3 decision on a
bare ``°``); this module only maps the resulting **Loxone unit token** onto Home
Assistant's own unit spelling and device class:

* a token is matched **whole** (the unit text is split on whitespace), never as a
  substring of a label — ``°C Fußboden`` is Celsius, and a label that merely
  contains an ``F`` changes nothing (``sensor.md`` §12);
* a token is matched case-insensitively going **in**, and the emitted unit is Home
  Assistant's spelling (``L``, ``L/h``, ``m³``) going **out**;
* a token that is not in :data:`UNITS` gets **no unit and no device class**, and
  the number is still shown (an unmapped token is not a claim);
* a format whose value kind is text never carries a numeric state class.

The wording rules of §1.2 — counter versus level, humidity and battery percent,
CO₂ ppm — are [I] and live behind :func:`keyword_class` (``LC-R.5a-10``).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from aioloxone.structure import clean_unit, parse_format, temperature_unit
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import (
    LIGHT_LUX,
    PERCENTAGE,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfIrradiance,
    UnitOfPower,
    UnitOfRatio,
    UnitOfSoundPressure,
    UnitOfSpeed,
    UnitOfTime,
    UnitOfVolume,
    UnitOfVolumeFlowRate,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

    from aioloxone.structure import MsInfo

#: The value kinds of ``parse_format`` that carry text, never a number (SR-5.5).
_TEXT_KIND: Final = "text"


class Split(StrEnum):
    """A unit whose device class depends on the control's wording (``sensor.md`` §1.2)."""

    COUNTER = "counter"
    """Energy or volume: a counter (``total_increasing``) with a metering word, else a plain level."""
    PERCENT = "percent"
    """``%``: humidity or battery by wording, else no class."""
    PPM = "ppm"
    """``ppm``: carbon dioxide with a CO₂ word, else no class."""


@dataclass(frozen=True, slots=True)
class UnitRow:
    """One row of ``sensor.md`` §1.1: Home Assistant's unit and the device class (or the split rule)."""

    unit: str
    device_class: SensorDeviceClass | Split | None


#: ``sensor.md`` §1.1, keyed by the lower-cased Loxone token. The temperature
#: tokens are resolved first (:func:`classify_format`); the rest map verbatim.
#: ``V``/``mV``/``A``/``mA`` are §1's table rows (§1.1 omits them; the two tables
#: disagree and §1 is the more specific one — reported by WP-B.11).
UNITS: Final[dict[str, UnitRow]] = {
    "°c": UnitRow("°C", SensorDeviceClass.TEMPERATURE),
    "°f": UnitRow("°F", SensorDeviceClass.TEMPERATURE),
    "℃": UnitRow("°C", SensorDeviceClass.TEMPERATURE),
    "wh": UnitRow(UnitOfEnergy.WATT_HOUR, Split.COUNTER),
    "kwh": UnitRow(UnitOfEnergy.KILO_WATT_HOUR, Split.COUNTER),
    "mwh": UnitRow(UnitOfEnergy.MEGA_WATT_HOUR, Split.COUNTER),
    "w": UnitRow(UnitOfPower.WATT, SensorDeviceClass.POWER),
    "kw": UnitRow(UnitOfPower.KILO_WATT, SensorDeviceClass.POWER),
    "v": UnitRow(UnitOfElectricPotential.VOLT, SensorDeviceClass.VOLTAGE),
    "mv": UnitRow(UnitOfElectricPotential.MILLIVOLT, SensorDeviceClass.VOLTAGE),
    "a": UnitRow(UnitOfElectricCurrent.AMPERE, SensorDeviceClass.CURRENT),
    "ma": UnitRow(UnitOfElectricCurrent.MILLIAMPERE, SensorDeviceClass.CURRENT),
    "l": UnitRow(UnitOfVolume.LITERS, Split.COUNTER),
    "m3": UnitRow(UnitOfVolume.CUBIC_METERS, Split.COUNTER),
    "m³": UnitRow(UnitOfVolume.CUBIC_METERS, Split.COUNTER),
    "l/h": UnitRow(UnitOfVolumeFlowRate.LITERS_PER_HOUR, SensorDeviceClass.VOLUME_FLOW_RATE),
    "l/min": UnitRow(UnitOfVolumeFlowRate.LITERS_PER_MINUTE, SensorDeviceClass.VOLUME_FLOW_RATE),
    "l/s": UnitRow(UnitOfVolumeFlowRate.LITERS_PER_SECOND, SensorDeviceClass.VOLUME_FLOW_RATE),
    "m3/h": UnitRow(UnitOfVolumeFlowRate.CUBIC_METERS_PER_HOUR, SensorDeviceClass.VOLUME_FLOW_RATE),
    "m³/h": UnitRow(UnitOfVolumeFlowRate.CUBIC_METERS_PER_HOUR, SensorDeviceClass.VOLUME_FLOW_RATE),
    "%": UnitRow(PERCENTAGE, Split.PERCENT),
    "lx": UnitRow(LIGHT_LUX, SensorDeviceClass.ILLUMINANCE),
    "w/m²": UnitRow(UnitOfIrradiance.WATTS_PER_SQUARE_METER, SensorDeviceClass.IRRADIANCE),
    "w/m2": UnitRow(UnitOfIrradiance.WATTS_PER_SQUARE_METER, SensorDeviceClass.IRRADIANCE),
    "ppm": UnitRow(UnitOfRatio.PARTS_PER_MILLION, Split.PPM),
    "db": UnitRow(UnitOfSoundPressure.DECIBEL, SensorDeviceClass.SOUND_PRESSURE),
    "km/h": UnitRow(UnitOfSpeed.KILOMETERS_PER_HOUR, SensorDeviceClass.WIND_SPEED),
    "s": UnitRow(UnitOfTime.SECONDS, SensorDeviceClass.DURATION),
    "min": UnitRow(UnitOfTime.MINUTES, SensorDeviceClass.DURATION),
    "h": UnitRow(UnitOfTime.HOURS, SensorDeviceClass.DURATION),
    "d": UnitRow(UnitOfTime.DAYS, SensorDeviceClass.DURATION),
}

#: ``sensor.md`` §1.2: a whole word of the name or category that makes an energy or
#: volume reading a **counter** [I, ``LC-R.5a-10``].
COUNTER_WORDS: Final = frozenset({"total", "meter", "zähler", "compteur", "counter", "count", "summe"})
#: Words that make a percent a humidity [I, ``LC-R.5a-10``]; German compounds are whole words.
HUMIDITY_WORDS: Final = frozenset(
    {"humidity", "feuchte", "feuchtigkeit", "luftfeuchte", "luftfeuchtigkeit", "humidité", "vochtigheid"}
)
#: Words that make a percent a battery level [I, ``LC-R.5a-10``].
BATTERY_WORDS: Final = frozenset({"battery", "batterie", "akku", "batterij", "accu"})
#: Words that make a ppm reading carbon dioxide [I, ``LC-R.5a-10``].
CO2_WORDS: Final = frozenset({"co2", "co₂", "kohlendioxid"})

_WORD_RE: Final = re.compile(r"[\w₂]+")


@dataclass(frozen=True, slots=True)
class SensorFormat:
    """What a sensor shows for one format: unit, classes and precision.

    ``numeric`` is ``False`` for a text-valued format: such a sensor carries no
    unit, no device class and no state class (``sensor.md`` §1.2).
    """

    native_unit: str | None = None
    device_class: SensorDeviceClass | None = None
    state_class: SensorStateClass | None = None
    precision: int | None = None
    numeric: bool = True


#: A text value: no unit, no class, no numeric state class.
TEXT: Final = SensorFormat(numeric=False)
#: A plain number with nothing to go on (§1: "anything else, or no token").
PLAIN: Final = SensorFormat(state_class=SensorStateClass.MEASUREMENT)


def words(*texts: str | None) -> frozenset[str]:
    """Return the whole, lower-cased words of the given texts (name, category)."""
    return frozenset(word for text in texts if text for word in _WORD_RE.findall(text.lower()))


def keyword_class(split: Split, wording: Iterable[str]) -> tuple[SensorDeviceClass | None, SensorStateClass]:
    """``sensor.md`` §1.2's wording rule for a percent or a ppm unit [I, ``LC-R.5a-10``].

    Returns the device class and state class the wording gives: humidity or
    battery for a percent, carbon dioxide for a ppm reading, else no class. The
    counter split of energy and volume tokens is :func:`classify_unit`'s.
    """
    found = set(wording)
    if split is Split.PERCENT:
        if found & HUMIDITY_WORDS:
            return SensorDeviceClass.HUMIDITY, SensorStateClass.MEASUREMENT
        if found & BATTERY_WORDS:
            return SensorDeviceClass.BATTERY, SensorStateClass.MEASUREMENT
        return None, SensorStateClass.MEASUREMENT
    return (SensorDeviceClass.CO2 if found & CO2_WORDS else None), SensorStateClass.MEASUREMENT


def _counter_class(unit: str) -> SensorDeviceClass:
    """Return the counter class of an energy or volume unit (§1.2: energy, or water for a volume)."""
    return SensorDeviceClass.ENERGY if unit in set(UnitOfEnergy) else SensorDeviceClass.WATER


def unit_row(token: str) -> UnitRow | None:
    """Return the §1.1 row of one whole Loxone unit token, or ``None`` when it is not in the table."""
    return UNITS.get(token.strip().lower())


def classify_unit(unit_text: str, wording: Iterable[str] = ()) -> SensorFormat:
    """Classify a resolved unit text (no format specifier) by its **first** whole token.

    The unit sits right after the number; anything after it is a label
    (``%.0f Zone A`` is a zone, not an ampere — ``sensor.md`` §1, §12), so only
    the first token is looked up, and a first token outside the table is no unit.

    Args:
        unit_text: The unit text, a bare ``°`` already resolved (``clean_unit``).
        wording: The whole words of the control's name and category (:func:`words`).
    """
    tokens = unit_text.split()
    row = unit_row(tokens[0]) if tokens else None
    if row is None:
        return PLAIN
    if row.device_class is Split.COUNTER:
        if set(wording) & COUNTER_WORDS:
            return SensorFormat(row.unit, _counter_class(row.unit), SensorStateClass.TOTAL_INCREASING)
        return SensorFormat(row.unit, None, SensorStateClass.MEASUREMENT)
    if isinstance(row.device_class, Split):
        device_class, state_class = keyword_class(row.device_class, wording)
        return SensorFormat(row.unit, device_class, state_class)
    return SensorFormat(row.unit, row.device_class, SensorStateClass.MEASUREMENT)


def classify_format(lox_format: str | None, ms_info: MsInfo | None, wording: Iterable[str] = ()) -> SensorFormat:
    """``sensor.md`` §1/§1.1/§1.2 for one Loxone format string.

    The library classifies the format (precision, value kind, unit text, the
    temperature unit of a bare ``°`` from ``msInfo.tempUnit``); this maps the
    unit onto Home Assistant's unit and classes. No format at all is a plain
    number (``measurement``, no unit, no precision).
    """
    if not lox_format:
        return PLAIN
    info = parse_format(lox_format)
    if info.kind == _TEXT_KIND:
        return TEXT
    decided = temperature_unit(ms_info, lox_format)
    unit_text = clean_unit(lox_format, decided)
    if unit_text.split()[:1] in (["F"], ["C"]):
        # foundation.md §6: a bare ``F`` / ``C`` token is a temperature; the library's
        # ``temperature_unit`` already decided which (the same answer as :func:`temperature`).
        return SensorFormat(str(decided), SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT, info.precision)
    found = classify_unit(unit_text, wording)
    return SensorFormat(found.native_unit, found.device_class, found.state_class, info.precision)


def temperature(ms_info: MsInfo | None, lox_format: str | None = None) -> SensorFormat:
    """Classify a temperature: the unit from the format's whole token, else ``msInfo.tempUnit`` (§6)."""
    precision = parse_format(lox_format).precision if lox_format else None
    return SensorFormat(
        str(temperature_unit(ms_info, lox_format)),
        SensorDeviceClass.TEMPERATURE,
        SensorStateClass.MEASUREMENT,
        precision,
    )
