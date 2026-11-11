"""The unit and class table of numeric sensors (WP-B.11, ``sensor.md`` §1, §1.1, §1.2; ``foundation.md`` §6).

Pure helpers over the library's format classification: no Home Assistant
instance is needed to read a format. The platform tests
(``tests/platforms/test_sensor.py``) prove the same table reaches real entities.
"""

from __future__ import annotations

import pytest
from aioloxone.structure import MsInfo, TemperatureUnit
from custom_components.loxone_miniserver import units
from homeassistant.components.sensor import SensorDeviceClass as D
from homeassistant.components.sensor import SensorStateClass as S
from homeassistant.components.sensor.const import DEVICE_CLASS_STATE_CLASSES, DEVICE_CLASS_UNITS

FAHRENHEIT = MsInfo(temp_unit=TemperatureUnit.FAHRENHEIT)


@pytest.mark.parametrize(
    ("lox_format", "wording", "expected"),
    [
        ("%.1f°C", "", units.SensorFormat("°C", D.TEMPERATURE, S.MEASUREMENT, 1)),
        ("%.1f°C Fußboden", "", units.SensorFormat("°C", D.TEMPERATURE, S.MEASUREMENT, 1)),
        ("%.1f℃", "", units.SensorFormat("°C", D.TEMPERATURE, S.MEASUREMENT, 1)),
        ("%.0f°", "", units.SensorFormat("°C", D.TEMPERATURE, S.MEASUREMENT, 0)),
        ("%.1fkm/h", "", units.SensorFormat("km/h", D.WIND_SPEED, S.MEASUREMENT, 1)),
        ("%.0f W", "", units.SensorFormat("W", D.POWER, S.MEASUREMENT, 0)),
        ("%.2f kW", "", units.SensorFormat("kW", D.POWER, S.MEASUREMENT, 2)),
        ("%.1f V", "", units.SensorFormat("V", D.VOLTAGE, S.MEASUREMENT, 1)),
        ("%.0f mA", "", units.SensorFormat("mA", D.CURRENT, S.MEASUREMENT, 0)),
        ("%.0f l/h", "", units.SensorFormat("L/h", D.VOLUME_FLOW_RATE, S.MEASUREMENT, 0)),
        ("%.1f m3/h", "", units.SensorFormat("m³/h", D.VOLUME_FLOW_RATE, S.MEASUREMENT, 1)),
        ("%.0f lx", "", units.SensorFormat("lx", D.ILLUMINANCE, S.MEASUREMENT, 0)),
        ("%.0f W/m²", "", units.SensorFormat("W/m²", D.IRRADIANCE, S.MEASUREMENT, 0)),
        ("%.0f dB", "", units.SensorFormat("dB", D.SOUND_PRESSURE, S.MEASUREMENT, 0)),
        ("%.0f s", "", units.SensorFormat("s", D.DURATION, S.MEASUREMENT, 0)),
        # §1.2: percent by wording
        ("%.0f%%", "Bathroom Humidity", units.SensorFormat("%", D.HUMIDITY, S.MEASUREMENT, 0)),
        ("%.0f%%", "Luftfeuchtigkeit Bad", units.SensorFormat("%", D.HUMIDITY, S.MEASUREMENT, 0)),
        ("%.0f%%", "Sensor Battery", units.SensorFormat("%", D.BATTERY, S.MEASUREMENT, 0)),
        ("%.0f%%", "Valve Opening", units.SensorFormat("%", None, S.MEASUREMENT, 0)),
        # ppm by wording
        ("%.0f ppm", "CO2 Office", units.SensorFormat("ppm", D.CO2, S.MEASUREMENT, 0)),
        ("%.0f ppm", "VOC", units.SensorFormat("ppm", None, S.MEASUREMENT, 0)),
        # energy and volume: a counter only with a metering word, else an honest plain number
        ("%.1f kWh", "Heat Meter", units.SensorFormat("kWh", D.ENERGY, S.TOTAL_INCREASING, 1)),
        ("%.1f kWh", "Zähler Keller", units.SensorFormat("kWh", D.ENERGY, S.TOTAL_INCREASING, 1)),
        ("%.1f kWh", "Daily Yield", units.SensorFormat("kWh", None, S.MEASUREMENT, 1)),
        ("%.0f l", "Water Counter", units.SensorFormat("L", D.WATER, S.TOTAL_INCREASING, 0)),
        ("%.0f l", "Tank Level", units.SensorFormat("L", None, S.MEASUREMENT, 0)),
        ("%.3f m3", "Cistern Total", units.SensorFormat("m³", D.WATER, S.TOTAL_INCREASING, 3)),
        # unmapped tokens and label-only suffixes: no unit, no class, still a number
        ("%.3f€/kWh", "", units.SensorFormat(None, None, S.MEASUREMENT, 3)),
        ("%.0f Fenster offen", "", units.SensorFormat(None, None, S.MEASUREMENT, 0)),
        ("%.0f", "", units.SensorFormat(None, None, S.MEASUREMENT, 0)),
        # text and no format
        ("%s", "", units.TEXT),
        ("", "", units.PLAIN),
        (None, "", units.PLAIN),
    ],
)
def test_classify_format(lox_format: str | None, wording: str, expected: units.SensorFormat) -> None:
    """Every §1.1 row, the §1.2 wording split, an unmapped token, text and no format."""
    assert units.classify_format(lox_format, None, units.words(wording)) == expected


def test_a_bare_degree_follows_the_installation() -> None:
    """A bare ``°`` defers to ``msInfo.tempUnit``; a whole ``°C`` token does not (``foundation.md`` §6)."""
    assert units.classify_format("%.1f°", FAHRENHEIT).native_unit == "°F"
    assert units.classify_format("%.1f°C", FAHRENHEIT).native_unit == "°C"
    assert units.temperature(FAHRENHEIT).native_unit == "°F"
    assert units.temperature(None, "%.2f°C") == units.SensorFormat("°C", D.TEMPERATURE, S.MEASUREMENT, 2)


def test_a_letter_inside_a_label_is_no_unit() -> None:
    """A token is matched whole: an ``F`` or a ``W`` inside a word changes nothing (``sensor.md`` §12)."""
    assert units.classify_unit("Fußboden Wohnzimmer") == units.PLAIN
    assert units.unit_row("W") == units.UNITS["w"]
    assert units.unit_row("Watt") is None


def test_every_row_is_legal_for_home_assistant() -> None:
    """Each fixed row's unit is one Home Assistant accepts for its class, and measurement is allowed (§1)."""
    for token, row in units.UNITS.items():
        if isinstance(row.device_class, units.Split):
            continue
        assert row.device_class is not None, token
        assert row.unit in DEVICE_CLASS_UNITS[row.device_class], token
        assert S.MEASUREMENT in DEVICE_CLASS_STATE_CLASSES[row.device_class], token
    assert units.UnitRow("kWh", units.Split.COUNTER).unit in DEVICE_CLASS_UNITS[D.ENERGY]
    assert S.MEASUREMENT not in DEVICE_CLASS_STATE_CLASSES[D.ENERGY]  # why a counter word is needed
