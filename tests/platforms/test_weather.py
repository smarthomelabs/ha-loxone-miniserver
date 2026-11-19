"""The weather platform on the fake Miniserver (WP-B.23, ``docs/spec/entities/weather.md``).

Real ``hass``, the library's fake: the fixture house with the synthetic
``weatherServer`` section of ``tests/fixtures/weather/B.23.json`` injected into
the document — the section is no control (``weather.md`` §1), so it sits beside
``controls``, never as a controls overlay. Weather values never ride the state
tables (§2): every number below arrives through ``harness.push_weather`` as an
identifier-7 table, the way a Miniserver with a configured weather service
pushes it (library ``push_weather`` lands the same bytes the device sends).

Three guards run through the file. The fixture's ``weatherTypeTexts`` is
German: a platform that mapped conditions by localised text (§3 [D p. 13])
mislabels id 2 as partly cloudy and fails here. Every forecast ``datetime`` is
expected through the library's own ``weather_entry_time`` — the platform passes
the library's one conversion through untouched, and a second conversion of the
same raw stamp lands on a different wall clock (the open epoch is library
``LC-A.12-5``, never re-derived here). And the current reading is the *first
entry of the ``actual`` table*: a forecast delivery that arrives after it must
not move it (§2).
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import pytest
from aioloxone import ConnectionState
from aioloxone.contract import WeatherEntry
from aioloxone.protocol.tables import WeatherTableEntry, weather_entry_time
from aioloxone.testing import Fault
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.components.weather import (
    ATTR_CONDITION_CLOUDY,
    ATTR_CONDITION_SNOWY,
    ATTR_CONDITION_SUNNY,
)
from homeassistant.components.weather import (
    DOMAIN as WEATHER_DOMAIN,
)
from homeassistant.components.weather.const import DATA_COMPONENT as WEATHER_COMPONENT
from homeassistant.const import STATE_UNKNOWN, Platform
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import snapshot_platform
from tests.conftest import FAKE_SERIAL
from tests.helpers import wait_for_connection, wait_until

if TYPE_CHECKING:
    from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
    from homeassistant.core import HomeAssistant, State
    from pytest_homeassistant.common import MockConfigEntry
    from syrupy.assertion import SnapshotAssertion
    from tests.conftest import EntryFactory, FakeConfigFactory, HarnessFactory, Loxapp3With, SetupIntegration

P: Final = "00000000-0000-0000-000000000000"
ACTUAL_UUID: Final = P + "b230"  # the section's states.actual (B.23.json)
FORECAST_UUID: Final = P + "b231"  # the section's states.forecast
UNRELATED_UUID: Final = P + "b239"  # a weather table on this uuid is not ours (§2)

#: The hub entity's unique id (``weather.md`` §1, ``storage-layout.md`` §3).
WEATHER_UID: Final = f"{FAKE_SERIAL}-loxone_weather"

#: Raw int32 stamps (epoch unverified, library ``LC-A.12-5``): the tests read no
#: wall clock out of them, they compare entries to each other and against the
#: library's own conversion of the same raw number.
STAMP: Final = 560_000_000
HOUR: Final = 3600

SECTION_PATH = Path(__file__).resolve().parent.parent / "fixtures" / "weather" / "B.23.json"


def _section() -> dict[str, Any]:
    """The synthetic ``weatherServer`` section, as a fresh dict."""
    loaded: dict[str, Any] = json.loads(SECTION_PATH.read_text(encoding="utf-8"))
    return loaded


def _document(loxapp3_with: Loxapp3With) -> dict[str, Any]:
    """The fixture house with the ``weatherServer`` section beside the controls."""
    document = loxapp3_with()
    document["weatherServer"] = _section()
    return document


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The fixture house plus the synthetic weather service section."""
    return loxone_fake_config_factory(_document(loxapp3_with))


def _entry(raw: int, **fields: float) -> WeatherEntry:
    """One wire entry: the raw stamp plus the named values under test, rest neutral."""
    values: dict[str, object] = {
        "weather_type": 1,
        "wind_direction": 0,
        "solar_radiation": 0,
        "relative_humidity": 0,
        "temperature": 0.0,
        "perceived_temperature": 0.0,
        "dew_point": 0.0,
        "precipitation": 0.0,
        "wind_speed": 0.0,
        "barometric_pressure": 0.0,
        **fields,
    }
    return WeatherEntry(timestamp_raw=raw, **values)  # type: ignore[arg-type]


def _table(uuid: str, *entries: WeatherEntry, stamp: int = STAMP) -> WeatherTableEntry:
    """A weather record: uuid, a ``last_update`` the fake round-trips, and its rows."""
    return WeatherTableEntry(uuid=uuid, last_update=weather_entry_time(stamp), forecasts=tuple(entries))


async def _set_up(hass: HomeAssistant, entry: MockConfigEntry, setup_integration: SetupIntegration) -> None:
    await setup_integration(hass, entry, platforms=[Platform.WEATHER])


def _entity_id(hass: HomeAssistant) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(WEATHER_DOMAIN, DOMAIN, WEATHER_UID)
    assert entity_id is not None
    return entity_id


def _state(hass: HomeAssistant) -> State:
    state = hass.states.get(_entity_id(hass))
    assert state is not None
    return state


async def _forecast_rows(hass: HomeAssistant) -> list[dict[str, Any]]:
    """The offered hourly forecast, through the documented service (keyed per entity)."""
    response: Any = await hass.services.async_call(
        WEATHER_DOMAIN,
        "get_forecasts",
        {"entity_id": _entity_id(hass), "type": "hourly"},
        blocking=True,
        return_response=True,
    )
    per_entity: Any = response[_entity_id(hass)]  # the service answers per entity
    raw_rows: Any = per_entity.get("forecast")  # absent/None until the first forecast table
    rows: list[dict[str, Any]] = raw_rows if isinstance(raw_rows, list) else []
    return rows


async def _rows_until(hass: HomeAssistant, predicate: Any, within: float = 5.0) -> list[dict[str, Any]]:
    """Poll the forecast service until *predicate* holds (the table arrives over the socket)."""
    async with asyncio.timeout(within):
        while True:
            rows = await _forecast_rows(hass)
            if predicate(rows):
                return rows
            await asyncio.sleep(0.01)  # the value arrives over a socket


# --------------------------------------------------------------------- §1 existence


async def test_no_weather_section_means_no_entity(  # noqa: PLR0913 - a second fake and its entry
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """A Miniserver without the weather service configured builds nothing (§1): a
    missing section is a normal configuration, not an error and not an empty entity."""
    harness = await loxone_harness_factory(loxone_fake_config_factory(loxapp3_with()))  # no weatherServer
    await setup_integration(hass, loxone_entry_factory(harness), platforms=[Platform.WEATHER])
    assert hass.states.async_entity_ids(WEATHER_DOMAIN) == []
    assert er.async_get(hass).async_get_entity_id(WEATHER_DOMAIN, DOMAIN, WEATHER_UID) is None


async def test_entity_appears_from_the_section_on_the_hub(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """One hub-level entity from the section, predicted unique id, enabled; unknown
    because the snapshot carries no weather data — only pushes do (§1/§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    registry = er.async_get(hass)
    entity_id = _entity_id(hass)
    entry = registry.async_get(entity_id)
    assert entry is not None
    assert entry.unique_id == WEATHER_UID
    assert entry.disabled_by is None

    hub = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, FAKE_SERIAL), mock_config_entry.entry_id)
    assert hub is not None
    assert entry.device_id == hub.id

    assert _state(hass).state == STATE_UNKNOWN, "unknown until the first pushed table (§2)"


# ------------------------------------------------------------- §2 first table, streams


async def test_first_actual_table_fills_current_conditions(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The current reading is the first ``actual`` entry, decoded with the section's
    own formats: id 2 is sunny through the library's table — the fixture's German
    text calls it partly cloudy — and the entry's precipitation intensity never
    becomes a current amount (§2/§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push_weather(
        _table(
            ACTUAL_UUID,
            _entry(
                STAMP,
                weather_type=2,  # library CLEAR; the fixture's German text says "Teilweise bewölkt"
                wind_direction=245,
                solar_radiation=400,
                relative_humidity=55,
                temperature=21.3,
                perceived_temperature=9.5,
                dew_point=12.1,
                precipitation=7.7,  # an intensity in l/m²·h: forecast-only (§3)
                wind_speed=12.0,
                barometric_pressure=1013.0,
            ),
        )
    )
    await wait_until(lambda: _state(hass).state == ATTR_CONDITION_SUNNY)

    state = _state(hass)
    assert state.attributes["temperature"] == 21.3
    assert state.attributes["temperature_unit"] == "°C"
    assert state.attributes["apparent_temperature"] == 9.5
    assert state.attributes["dew_point"] == 12.1
    assert state.attributes["humidity"] == 55
    assert state.attributes["wind_speed"] == 12.0
    assert state.attributes["wind_speed_unit"] == "km/h"
    assert state.attributes["pressure"] == 1013.0
    assert state.attributes["pressure_unit"] == "hPa"
    assert state.attributes["wind_bearing"] == 245.0
    assert state.attributes["last_update"] == weather_entry_time(STAMP)
    assert state.attributes["weather_type"] == 2
    assert state.attributes["solar_radiation"] == 400
    assert "precipitation" not in state.attributes, (
        "the entry value is an intensity; precipitation here is an hourly amount, never a relabelled rate (§3)"
    )


async def test_forecast_delivery_does_not_overwrite_the_current_reading(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The reading for right now belongs to the ``actual`` table alone (§2): a
    forecast pushed after it — and a second forecast after that — must leave the
    current state exactly as the actual table set it."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push_weather(_table(FORECAST_UUID, _entry(STAMP + HOUR, temperature=5.0)))
    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP, temperature=21.3)))
    await wait_until(lambda: _state(hass).state == ATTR_CONDITION_SUNNY)

    rows = await _rows_until(hass, lambda rows: [row["temperature"] for row in rows] == [5.0])
    assert rows
    assert _state(hass).attributes["temperature"] == 21.3, "the actual table is the current state"

    loxone_harness.push_weather(_table(FORECAST_UUID, _entry(STAMP + 2 * HOUR, temperature=4.2)))
    await _rows_until(hass, lambda rows: [row["temperature"] for row in rows] == [4.2])
    assert _state(hass).attributes["temperature"] == 21.3, "still the actual entry after a second forecast"


async def test_forecast_may_arrive_before_the_actual_table(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Delivery order on a fresh connection is not defined (§2): the forecast alone
    gives a forecast and no current conditions; the actual table then fills the
    state without disturbing the forecast."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push_weather(_table(FORECAST_UUID, _entry(STAMP, temperature=4.2)))
    rows = await _rows_until(hass, bool)
    assert [row["temperature"] for row in rows] == [4.2]
    assert _state(hass).state == STATE_UNKNOWN, "a forecast is not a current reading"

    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP, temperature=17.5)))
    await wait_until(lambda: _state(hass).state == ATTR_CONDITION_SUNNY)
    assert _state(hass).attributes["temperature"] == 17.5
    rows = await _forecast_rows(hass)
    assert [row["temperature"] for row in rows] == [4.2], "the forecast survived the actual table"


async def test_table_on_an_unrelated_uuid_changes_nothing(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The event stream is global; only the two uuids the section names move the
    entity (§2). A forecast pushed AFTER the unrelated table is the ordering
    barrier: the socket is ordered, so once its rows are visible the unrelated
    table has been processed too — and must still have changed nothing.
    """
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push_weather(_table(UNRELATED_UUID, _entry(STAMP, temperature=99.9)))
    loxone_harness.push_weather(_table(FORECAST_UUID, _entry(STAMP, temperature=4.2)))
    await _rows_until(hass, bool)
    assert _state(hass).state == STATE_UNKNOWN, "a table on another uuid changes nothing, not even the state"

    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP, temperature=21.3)))
    await wait_until(lambda: _state(hass).attributes.get("temperature") == 21.3)
    loxone_harness.push_weather(_table(UNRELATED_UUID, _entry(STAMP, temperature=88.8, weather_type=21)))
    loxone_harness.push_weather(_table(FORECAST_UUID, _entry(STAMP, temperature=6.6)))
    await _rows_until(hass, lambda rows: [row["temperature"] for row in rows] == [6.6])
    assert _state(hass).attributes["temperature"] == 21.3
    assert _state(hass).state == ATTR_CONDITION_SUNNY


# --------------------------------------------------------------------- §3 condition


async def test_unknown_weather_type_publishes_no_condition_and_keeps_the_id(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Id 9 is documented not-in-use (§3): no condition is invented for it, but the
    raw id stays an attribute so the table can be completed from a real capture."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP, weather_type=9, temperature=20.0)))
    await wait_until(lambda: _state(hass).attributes.get("weather_type") == 9)

    state = _state(hass)
    assert state.state == STATE_UNKNOWN, "no condition for an id outside the table (§3)"
    assert state.attributes["weather_type"] == 9
    assert state.attributes["temperature"] == 20.0, "the numbers still land — only the condition is unknown"


async def test_condition_ids_map_through_the_library_table(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """More ids from the library's table: 20 (light snow) and 5 (cloudy). The
    fixture's German texts for both ids are deliberately meaningless words, so only
    the numeric id can produce these conditions (§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP, weather_type=20)))
    await wait_until(lambda: _state(hass).state == ATTR_CONDITION_SNOWY)
    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP + HOUR, weather_type=5)))
    await wait_until(lambda: _state(hass).state == ATTR_CONDITION_CLOUDY)


# ----------------------------------------------------------------------- §3 units


async def test_unmapped_units_publish_no_value(  # noqa: PLR0913 - a second fake and its entry
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """A wind-speed or pressure format whose token the shared rules do not name
    publishes no value for that quantity (§3): Home Assistant would read a bare
    number in the dashboard's own unit — a unit nobody read off the section."""
    document = _document(loxapp3_with)
    document["weatherServer"]["format"]["windSpeed"] = "%.0f"
    document["weatherServer"]["format"]["barometricPressure"] = "%.0f"
    harness = await loxone_harness_factory(loxone_fake_config_factory(document))
    await setup_integration(hass, loxone_entry_factory(harness), platforms=[Platform.WEATHER])

    harness.push_weather(
        _table(
            ACTUAL_UUID,
            _entry(STAMP, temperature=1.5, relative_humidity=40, wind_speed=12.0, barometric_pressure=1013.0),
        )
    )
    await wait_until(lambda: _state(hass).state == ATTR_CONDITION_SUNNY)
    state = _state(hass)
    assert state.attributes["temperature"] == 1.5, "the recognised fields still land"
    assert state.attributes["humidity"] == 40
    assert "wind_speed" not in state.attributes
    assert "pressure" not in state.attributes


@pytest.mark.parametrize(
    ("temperature_format", "spells_a_unit"),
    [("%.1f", False), ("%.0fK", False), ("%.1f°F", True)],
    ids=["no-token", "kelvin", "fahrenheit"],
)
async def test_temperature_publishes_only_when_its_format_names_the_unit(  # noqa: PLR0913 - a second fake and its entry, plus the parametrised format
    hass: HomeAssistant,
    temperature_format: str,
    spells_a_unit: bool,  # noqa: FBT001 - parametrize passes its values positionally
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """``weather.md`` §3: "Units come from the Miniserver's own format strings and the
    field-type list … never assumed to be metric because the installation is European"
    — so temperature follows the same rule as wind and pressure: a format carrying no
    whole temperature token of ``foundation.md`` §6 publishes no temperature (a ``K``
    or unknown token never becomes °C), a recognised token publishes exactly that unit,
    and only a bare ``°`` defers to the Miniserver's own setting (§6).
    """
    document = _document(loxapp3_with)
    document["weatherServer"]["format"]["temperature"] = temperature_format
    harness = await loxone_harness_factory(loxone_fake_config_factory(document))
    await setup_integration(hass, loxone_entry_factory(harness), platforms=[Platform.WEATHER])

    harness.push_weather(
        _table(
            ACTUAL_UUID,
            _entry(
                STAMP,
                temperature=32.0,  # exact conversions: 32 °F = 0 °C, 212 °F = 100 °C, 68 °F = 20 °C
                perceived_temperature=212.0,
                dew_point=68.0,
                relative_humidity=40,
            ),
        )
    )
    harness.push_weather(
        _table(FORECAST_UUID, _entry(STAMP, temperature=50.0, perceived_temperature=41.0, dew_point=23.0))
    )
    await wait_until(lambda: _state(hass).attributes.get("weather_type") == 1)
    rows = await _rows_until(hass, bool)

    state = _state(hass)
    assert state.attributes["humidity"] == 40, "the unitless fields are unaffected (§3)"
    if spells_a_unit:
        # the exact °F→°C conversions prove the native unit is the format's own °F
        # (read as °C the same entries would show 32.0, 212.0, 68.0; the state's
        # temperature_unit attribute is the dashboard's unit, not the native one)
        assert state.attributes["temperature"] == 0.0
        assert state.attributes["apparent_temperature"] == 100.0
        assert state.attributes["dew_point"] == 20.0
        assert rows[0]["temperature"] == 10.0
        assert rows[0]["apparent_temperature"] == 5.0
        assert rows[0]["dew_point"] == -5.0
    else:
        assert "temperature" not in state.attributes, "no recognised token: no value, no fallback °C (§3)"
        assert "apparent_temperature" not in state.attributes
        assert "dew_point" not in state.attributes
        assert rows[0]["temperature"] is None, "the forecast row carries no invented temperature either"
        assert "apparent_temperature" not in rows[0]
        assert "dew_point" not in rows[0]


# ---------------------------------------------------------------------- §2/§3 forecast


async def test_forecast_is_the_whole_table_with_one_conversion(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """96 hourly rows are offered whole and in table order, each ``datetime`` the
    library's conversion of that entry's own raw stamp — the platform converts
    nothing a second time and re-sorts nothing (§2/§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push_weather(
        _table(FORECAST_UUID, *(_entry(STAMP + HOUR * i, temperature=float(i), precipitation=2.0) for i in range(96)))
    )
    rows = await _rows_until(hass, lambda rows: len(rows) == 96)

    assert [row["temperature"] for row in rows] == [float(i) for i in range(96)], "all 96 rows, table order"
    assert [datetime.fromisoformat(row["datetime"]) for row in rows] == [
        weather_entry_time(STAMP + HOUR * i) for i in range(96)
    ]
    assert rows[0]["precipitation"] == 2.0
    assert _state(hass).attributes["precipitation_unit"] == "mm", "l/m²·h read as mm for the entry's hour (§3, E-85)"


async def test_new_forecast_replaces_the_old_one_and_pushes_listeners(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Nothing polls this platform (§2/§3): a replaced table must reach the forecast
    listeners through ``async_update_listeners``, or a forecast card keeps stale
    rows forever. The subscription uses the entity's public forecast API."""
    await _set_up(hass, mock_config_entry, setup_integration)
    entity = hass.data[WEATHER_COMPONENT].get_entity(_entity_id(hass))
    assert entity is not None

    received: list[Any] = []
    unsubscribe = entity.async_subscribe_forecast("hourly", received.append)
    try:
        loxone_harness.push_weather(_table(FORECAST_UUID, _entry(STAMP, temperature=10.0)))
        await wait_until(lambda: any(rows for rows in received))
        assert [row["temperature"] for row in received[-1]] == [10.0]

        loxone_harness.push_weather(
            _table(FORECAST_UUID, _entry(STAMP, temperature=99.9), _entry(STAMP + HOUR, temperature=99.8))
        )
        await wait_until(lambda: bool(received) and len(received[-1]) == 2)
        assert [row["temperature"] for row in received[-1]] == [99.9, 99.8], (
            "the new table replaces the old wholesale — no merged or stale rows (§2)"
        )
    finally:
        unsubscribe()


# ------------------------------------------------------------------ §2 availability


async def test_unavailable_while_down_and_reading_again_after_the_reconnect(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Availability is the entry's one connection signal (§2, ``foundation.md`` §3):
    the reading goes away with the connection rather than being shown as if it were
    current, and a table pushed on the new connection updates the entity again."""
    await _set_up(hass, mock_config_entry, setup_integration)
    runtime = mock_config_entry.runtime_data
    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP, temperature=21.3)))
    await wait_until(lambda: _state(hass).state == ATTR_CONDITION_SUNNY)

    loxone_harness.inject(Fault.DROP_TCP)
    await wait_for_connection(runtime.session, ConnectionState.RECONNECTING)
    await wait_until(lambda: _state(hass).state == "unavailable")

    await wait_for_connection(runtime.session, ConnectionState.CONNECTED)
    await wait_until(lambda: _state(hass).state == ATTR_CONDITION_SUNNY, within=15)
    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP + HOUR, temperature=22.0)))
    await wait_until(lambda: _state(hass).attributes.get("temperature") == 22.0)


# ------------------------------------------------------------------------ snapshot


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_snapshot(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    snapshot: SnapshotAssertion,
    loxone_harness: MiniserverHarness,
) -> None:
    """Registry entry, state and attributes of the weather entity with a real
    current reading on it — every value synthetic."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push_weather(
        _table(
            ACTUAL_UUID,
            _entry(
                STAMP,
                temperature=21.3,
                perceived_temperature=9.5,
                dew_point=12.1,
                relative_humidity=55,
                wind_speed=12.0,
                wind_direction=245,
                barometric_pressure=1013.0,
                solar_radiation=400,
            ),
        )
    )
    await wait_until(lambda: _state(hass).state == ATTR_CONDITION_SUNNY)
    await snapshot_platform(hass, er.async_get(hass), snapshot, mock_config_entry.entry_id)
