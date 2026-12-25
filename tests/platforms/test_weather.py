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

Because the section alone builds nothing (§1, ``LC-B.23-1``), an entity only
exists once a table has arrived: the tests that want the entity object itself
push one table first, and a helper asked for the entity or its rows answers
"nothing yet" instead of failing while a wait is still running.
"""

from __future__ import annotations

import asyncio
import json
import logging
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
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import (
    EVENT_STATE_REPORTED,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    Platform,
    UnitOfLength,
    UnitOfPrecipitationDepth,
    UnitOfPressure,
    UnitOfSpeed,
    UnitOfTemperature,
)
from homeassistant.core import Event, State, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.entity_platform import async_get_platforms
from pytest_homeassistant.common import snapshot_platform
from tests.conftest import FAKE_SERIAL
from tests.helpers import wait_for_connection, wait_until
from tests.snapshot_compat import HA_STORES_2026_12_CAPABILITIES

if TYPE_CHECKING:
    from collections.abc import Mapping

    from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant.common import MockConfigEntry
    from syrupy.assertion import SnapshotAssertion
    from tests.conftest import EntryFactory, FakeConfigFactory, HarnessFactory, Loxapp3With, SetupIntegration

P: Final = "00000000-0000-0000-000000000000"
ACTUAL_UUID: Final = P + "b230"  # the section's states.actual (B.23.json)
FORECAST_UUID: Final = P + "b231"  # the section's states.forecast
UNRELATED_UUID: Final = P + "b239"  # a weather table on this uuid is not ours (§2)

#: The hub entity's unique id (``weather.md`` §1, ``storage-layout.md`` §3).
WEATHER_UID: Final = f"{FAKE_SERIAL}-loxone_weather"

#: The fixture house's own ``InfoOnlyAnalog`` ("Outdoor Temperature"): its landing is the delivery
#: sentinel of the test that waits for a weather table that never comes (§1).
SENTINEL_UID: Final = P + "3001"
SENTINEL_STATE: Final = P + "3002"

#: What a weather entity that does not exist yet reports (§1): a state value the platform can
#: never produce, so a wait keeps polling and an assertion against it fails rather than passes.
NO_WEATHER_ENTITY: Final = "loxone-no-weather-entity"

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


async def _set_up(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    *,
    platforms: list[Platform] | None = None,
) -> None:
    await setup_integration(hass, entry, platforms=platforms or [Platform.WEATHER])


def _errors(caplog: pytest.LogCaptureFixture) -> list[str]:
    """The error lines of a test, without the camera image library's one-time import notice.

    Home Assistant's camera helper logs a missing libturbojpeg once per process, at the first
    camera import; a test run on its own sees that line, a whole-suite run does not.
    """
    return [
        record.getMessage() for record in caplog.records if record.name != "homeassistant.components.camera.img_util"
    ]


def _registered_id(hass: HomeAssistant) -> str | None:
    """The registry's entity id for the weather entity (``None``: it was never created)."""
    return er.async_get(hass).async_get_entity_id(WEATHER_DOMAIN, DOMAIN, WEATHER_UID)


def _entity_id(hass: HomeAssistant) -> str:
    entity_id = _registered_id(hass)
    assert entity_id is not None
    return entity_id


def _state(hass: HomeAssistant) -> State:
    """The weather entity's state.

    While §1 has not created the entity there is no state to read, so this returns
    :data:`NO_WEATHER_ENTITY`: a value the weather platform cannot produce, which keeps a
    ``wait_until`` polling and makes an assertion on it fail instead of pass quietly.
    """
    entity_id = _registered_id(hass)
    state = None if entity_id is None else hass.states.get(entity_id)
    return State("weather.none", NO_WEATHER_ENTITY) if state is None else state


def _condition(hass: HomeAssistant) -> str | None:
    """The weather entity's state, or ``None`` while no weather entity exists (§1)."""
    entity_id = _registered_id(hass)
    state = None if entity_id is None else hass.states.get(entity_id)
    return None if state is None else state.state


def _sentinel(hass: HomeAssistant) -> str | None:
    """The house sensor's state: proof that everything pushed before it reached the session."""
    entity_id = er.async_get(hass).async_get_entity_id(str(Platform.SENSOR), DOMAIN, SENTINEL_UID)
    state = None if entity_id is None else hass.states.get(entity_id)
    return None if state is None else state.state


async def _forecast_rows(hass: HomeAssistant) -> list[dict[str, Any]]:
    """The offered hourly forecast, through the documented service (keyed per entity).

    No rows while §1 has not created the entity: there is nothing to ask, and a wait for
    rows keeps polling until the table that creates the entity arrives.
    """
    entity_id = _registered_id(hass)
    if entity_id is None:
        return []
    response: Any = await hass.services.async_call(
        WEATHER_DOMAIN,
        "get_forecasts",
        {"entity_id": entity_id, "type": "hourly"},
        blocking=True,
        return_response=True,
    )
    per_entity: Any = response[entity_id]  # the service answers per entity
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


async def test_a_section_without_a_weather_table_builds_no_entity(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The owner's case, and the reason the section alone is not enough (§1, ``LC-B.23-1``): the
    Miniserver carries a ``weatherServer`` section with **no** weather subscription, so no table
    ever arrives and an entity built from the section would sit *unknown* forever. A weather table
    on a stream the section does not name is not evidence either."""
    await _set_up(hass, mock_config_entry, setup_integration, platforms=[Platform.WEATHER, Platform.SENSOR])

    loxone_harness.push_weather(_table(UNRELATED_UUID, _entry(STAMP, temperature=1.0)))
    loxone_harness.push(SENTINEL_STATE, 3.5)  # sentinel on the same socket: tables flowed past it
    await wait_until(lambda: _sentinel(hass) == "3.5")

    assert _registered_id(hass) is None, "no table on the section's streams, so no weather entity (§1)"
    assert hass.states.async_entity_ids(WEATHER_DOMAIN) == []


async def test_the_first_actual_table_adds_the_entity_on_the_hub(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The first table is the evidence that a weather service delivers: it adds the hub-level
    entity, enabled, with the frozen unique id, and it already carries that table's values (§1/§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    assert _registered_id(hass) is None, "the section alone adds nothing (§1)"

    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP, weather_type=2, temperature=21.3)))
    await wait_until(lambda: _condition(hass) == ATTR_CONDITION_SUNNY)

    entity_id = _entity_id(hass)
    registry_entry = er.async_get(hass).async_get(entity_id)
    assert registry_entry is not None
    assert registry_entry.unique_id == WEATHER_UID
    assert registry_entry.disabled_by is None

    hub = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, FAKE_SERIAL), mock_config_entry.entry_id)
    assert hub is not None
    assert registry_entry.device_id == hub.id

    assert _state(hass).attributes["temperature"] == 21.3, "the table that created the entity is not lost"


async def test_the_first_forecast_table_adds_the_entity_with_the_forecast(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """A forecast table is a first weather table too (§1): it adds the entity, whose current
    conditions stay *unknown* because no ``actual`` table has arrived (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    loxone_harness.push_weather(
        _table(FORECAST_UUID, _entry(STAMP, temperature=3.0), _entry(STAMP + HOUR, temperature=2.0))
    )
    await wait_until(lambda: _condition(hass) == STATE_UNKNOWN)

    rows = await _rows_until(hass, lambda rows: len(rows) == 2)
    assert [row["temperature"] for row in rows] == [3.0, 2.0]


async def test_the_entity_returns_with_the_first_table_after_a_reload(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A reload waits for the new session's first table (§1, WP-P.25): there is no entity until a
    table arrives, while the record stays and keeps the entity id (review P.25 blocker), and that
    table brings the entity back under the same entity id, with the name the user gave it, and
    with its values. Never a duplicate: one entity on the platform, and no unique-id error logged."""
    caplog.set_level(logging.ERROR)
    await _set_up(hass, mock_config_entry, setup_integration)
    actual = _table(ACTUAL_UUID, _entry(STAMP, weather_type=2, temperature=21.3))
    loxone_harness.push_weather(actual)
    await wait_until(lambda: _condition(hass) == ATTR_CONDITION_SUNNY)
    entity_id = _entity_id(hass)
    er.async_get(hass).async_update_entity(entity_id, name="Garden weather")

    await hass.config_entries.async_reload(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert _registered_id(hass) == entity_id, "the record stays while the session has said nothing"
    placeholder = hass.states.get(entity_id)
    assert placeholder is not None
    assert (placeholder.state, placeholder.attributes.get("restored")) == (STATE_UNAVAILABLE, True), (
        "no entity before this session's first table (§1): only Home Assistant's not-provided placeholder"
    )

    loxone_harness.push_weather(actual)
    await wait_until(lambda: _condition(hass) == ATTR_CONDITION_SUNNY)
    assert _entity_id(hass) == entity_id, "the kept record's entity id"
    restored = er.async_get(hass).async_get(entity_id)
    assert restored is not None
    assert restored.name == "Garden weather", "and the user's settings with it"

    weather_platforms = [p for p in async_get_platforms(hass, DOMAIN) if p.domain == WEATHER_DOMAIN]
    assert len(weather_platforms) == 1
    assert len(weather_platforms[0].entities) == 1, "one creation path"
    assert _errors(caplog) == [], "no duplicate-add error logged"


async def test_a_record_of_an_earlier_setup_keeps_its_entity_id_until_the_first_table(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Review P.25 blocker: setup must not release the record of an earlier setup before the
    session proves the entity is dead, and a section without tables proves nothing. Another entity
    that asks for the same object id meanwhile gets another one, and the first table brings the
    weather entity back under the record's entity id and registry id, so the recorder history
    under that entity id stays the entity's."""
    mock_config_entry.add_to_hass(hass)
    entities = er.async_get(hass)
    record = entities.async_get_or_create(
        WEATHER_DOMAIN, DOMAIN, WEATHER_UID, config_entry=mock_config_entry, suggested_object_id="hub_weer"
    )
    assert record.entity_id == "weather.hub_weer"

    await _set_up(hass, mock_config_entry, setup_integration, platforms=[Platform.WEATHER, Platform.SENSOR])
    loxone_harness.push(SENTINEL_STATE, 3.5)
    await wait_until(lambda: _sentinel(hass) == "3.5")
    assert _registered_id(hass) == "weather.hub_weer", "no table yet: the record is kept"
    assert hass.states.get("weather.hub_weer") is None, "and no entity before the first table (§1)"

    rival = entities.async_get_or_create(WEATHER_DOMAIN, "template", "rival", suggested_object_id="hub_weer")
    assert rival.entity_id != "weather.hub_weer", "the kept record reserves the entity id"

    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP, weather_type=2, temperature=21.3)))
    await wait_until(lambda: _condition(hass) == ATTR_CONDITION_SUNNY)
    restored = entities.async_get("weather.hub_weer")
    assert restored is not None
    assert (restored.unique_id, restored.id) == (WEATHER_UID, record.id), "same record, same entity id"


async def test_a_record_is_removed_when_the_structure_has_no_weather_section(  # noqa: PLR0913 - a second fake and its entry
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """Review P.25 minor: a structure without ``weatherServer`` is the proof that no weather
    service is configured (§1), so the weather record of an earlier setup is removed at setup
    instead of staying behind; the uuid sweep never judges this serial-bearing id."""
    harness = await loxone_harness_factory(loxone_fake_config_factory(loxapp3_with()))  # no weatherServer
    entry = loxone_entry_factory(harness)
    entry.add_to_hass(hass)
    er.async_get(hass).async_get_or_create(
        WEATHER_DOMAIN, DOMAIN, WEATHER_UID, config_entry=entry, suggested_object_id="hub_weer"
    )

    await setup_integration(hass, entry, platforms=[Platform.WEATHER])

    assert _registered_id(hass) is None, "no section: the earlier record goes"
    assert hass.states.async_entity_ids(WEATHER_DOMAIN) == []


async def test_a_held_cleanup_keeps_the_earlier_record(  # noqa: PLR0913 - a second fake and its entry
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """While a takeover review holds every cleanup of the entry (``stale.cleanup_held``), the
    weather record of an earlier setup stays where it is even without a ``weatherServer``
    section: the owner may be comparing it."""
    harness = await loxone_harness_factory(loxone_fake_config_factory(loxapp3_with()))  # no weatherServer
    entry = loxone_entry_factory(harness)
    entry.add_to_hass(hass)
    er.async_get(hass).async_get_or_create(
        WEATHER_DOMAIN, DOMAIN, WEATHER_UID, config_entry=entry, suggested_object_id="hub_weer"
    )
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"takeover_review_{entry.entry_id}",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="takeover_review",
        config_entry_id=entry.entry_id,
    )

    await setup_integration(hass, entry, platforms=[Platform.WEATHER])

    assert _registered_id(hass) == "weather.hub_weer", "a held cleanup removes nothing"


async def test_a_table_before_the_weather_platform_is_set_up_is_not_lost(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Review P.25 major 3: a table that a running session delivers before the weather platform
    is forwarded is kept by the entry, and the platform set up later takes it as its first table:
    the entity appears with that reading instead of waiting for the next table."""
    await _set_up(hass, mock_config_entry, setup_integration, platforms=[Platform.SENSOR])
    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP, weather_type=2, temperature=21.3)))
    loxone_harness.push(SENTINEL_STATE, 3.5)  # same socket: the table has landed before it
    await wait_until(lambda: _sentinel(hass) == "3.5")
    assert _registered_id(hass) is None, "no weather platform yet"

    await hass.config_entries.async_forward_entry_setups(mock_config_entry, [Platform.WEATHER])
    await hass.async_block_till_done()

    assert _condition(hass) == ATTR_CONDITION_SUNNY, "the retained table created the entity"
    assert _state(hass).attributes["temperature"] == 21.3


async def test_an_unrelated_table_does_not_replace_the_retained_one(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Review P.25 recheck major: the entry keeps only a table on one of the section's two
    streams. A table on another uuid that lands after a valid one does not replace it, so the
    weather platform set up later still appears with the valid reading."""
    await _set_up(hass, mock_config_entry, setup_integration, platforms=[Platform.SENSOR])
    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP, weather_type=2, temperature=21.3)))
    loxone_harness.push_weather(_table(UNRELATED_UUID, _entry(STAMP, temperature=99.9)))
    loxone_harness.push(SENTINEL_STATE, 3.5)  # same socket: both tables have landed before it
    await wait_until(lambda: _sentinel(hass) == "3.5")

    await hass.config_entries.async_forward_entry_setups(mock_config_entry, [Platform.WEATHER])
    await hass.async_block_till_done()

    assert _condition(hass) == ATTR_CONDITION_SUNNY, "the valid table created the entity"
    assert _state(hass).attributes["temperature"] == 21.3


async def test_a_table_of_a_lost_connection_is_not_retained(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Review P.25 recheck major: the retained table belongs to the connection that delivered
    it. After a reconnect a weather platform set up before any new table creates nothing, rather
    than publishing the old connection's reading as current (``foundation.md`` §3)."""
    await _set_up(hass, mock_config_entry, setup_integration, platforms=[Platform.SENSOR])
    runtime = mock_config_entry.runtime_data
    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP, weather_type=2, temperature=21.3)))
    loxone_harness.push(SENTINEL_STATE, 3.5)
    await wait_until(lambda: _sentinel(hass) == "3.5")

    loxone_harness.inject(Fault.DROP_TCP)
    await wait_for_connection(runtime.session, ConnectionState.RECONNECTING)
    await wait_for_connection(runtime.session, ConnectionState.CONNECTED)
    await hass.config_entries.async_forward_entry_setups(mock_config_entry, [Platform.WEATHER])
    await hass.async_block_till_done()

    assert _registered_id(hass) is None, "no table on this connection yet: no entity"

    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP, weather_type=2, temperature=18.0)))
    await wait_until(lambda: _state(hass).attributes.get("temperature") == 18.0)


async def test_a_table_that_arrives_after_the_platform_is_gone_adds_no_entity(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The watch belongs to the platform, not to the session (§1). ``entry.py`` unloads the
    platforms before it closes the session and Home Assistant runs the entry's ``async_on_unload``
    callbacks only after that returns, so a first table in that window used to add an entity to a
    platform that no longer exists: it stayed in the state machine forever and the next setup then
    found its unique id taken. Nothing is added once the platform is gone."""
    await _set_up(hass, mock_config_entry, setup_integration, platforms=[Platform.WEATHER, Platform.SENSOR])
    assert _registered_id(hass) is None, "the section alone adds nothing (§1)"

    assert await hass.config_entries.async_unload_platforms(mock_config_entry, [Platform.WEATHER])
    await hass.async_block_till_done()

    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP, weather_type=2, temperature=21.3)))
    loxone_harness.push(SENTINEL_STATE, 3.5)  # same socket: this table is behind it
    await wait_until(lambda: _sentinel(hass) == "3.5")
    for _ in range(3):  # let any add-entities task started by the table run
        await hass.async_block_till_done()

    assert _registered_id(hass) is None, "a table for a platform that is gone adds no entity"
    assert hass.states.async_entity_ids(WEATHER_DOMAIN) == []


async def test_a_second_table_after_creation_adds_the_entity_only_once(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The watch stays subscribed after it has added the entity, so its ``added`` latch is what
    keeps every later table off ``async_add_entities``: a second add of the same unique id makes
    Home Assistant log *does not generate unique IDs* and ignore the entity — with a weather
    entity that never recovers its registry entry, one table per reload was one step closer.
    After a second table the platform still holds exactly one entity and no error was logged."""
    caplog.set_level(logging.ERROR)
    await _set_up(hass, mock_config_entry, setup_integration, platforms=[Platform.WEATHER, Platform.SENSOR])
    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP, weather_type=2, temperature=21.3)))
    await wait_until(lambda: _condition(hass) == ATTR_CONDITION_SUNNY)
    entity_id = _entity_id(hass)

    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP + 3600, weather_type=1, temperature=18.0)))
    loxone_harness.push(SENTINEL_STATE, 3.5)  # same socket: the second table is behind it
    await wait_until(lambda: _sentinel(hass) == "3.5")
    for _ in range(3):  # let any add-entities task the table started run to its end
        await hass.async_block_till_done()

    weather_platforms = [p for p in async_get_platforms(hass, DOMAIN) if p.domain == WEATHER_DOMAIN]
    assert len(weather_platforms) == 1
    assert len(weather_platforms[0].entities) == 1, "the watch added the entity once, not per table"
    assert hass.states.async_entity_ids(WEATHER_DOMAIN) == [entity_id]
    assert _errors(caplog) == [], "no duplicate-add error logged"


# The ``not serial`` arm of :func:`async_watch_first_table` is deliberately untested: an
# empty-probe-serial fake never reaches platform setup at all (the entry stops at
# ConfigEntryNotReady — "Could not connect to the Miniserver"), so the arm has no
# externally observable behaviour to pin. It stays as the last guard before an id
# detached from any Miniserver; the report says so instead of testing internals.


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


async def test_the_same_actual_table_twice_writes_the_state_once(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The same ``actual`` table arriving again is no change (§2: a *new* table
    replaces the previous one — an identical one writes nothing, not even a
    ``state_reported``). The different table pushed after the duplicate is the
    barrier: the socket is ordered, so once its temperature is visible the
    duplicate has been processed too."""
    await _set_up(hass, mock_config_entry, setup_integration)
    table = _table(ACTUAL_UUID, _entry(STAMP, temperature=21.3))
    loxone_harness.push_weather(table)
    await wait_until(lambda: _state(hass).attributes.get("temperature") == 21.3)
    reported: list[Event[Any]] = []

    @callback
    def mine(data: Mapping[str, Any]) -> bool:
        return bool(data["entity_id"] == _entity_id(hass))

    @callback
    def record(event: Event[Any]) -> None:
        reported.append(event)

    # only state_reported is watched: a *changed* write is the barrier's own job
    hass.bus.async_listen(EVENT_STATE_REPORTED, record, event_filter=mine)

    loxone_harness.push_weather(table)  # byte-identical record: nothing to write (§2)
    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP + HOUR, temperature=9.9)))
    await wait_until(lambda: _state(hass).attributes.get("temperature") == 9.9)
    await hass.async_block_till_done()

    assert reported == [], "the duplicate table wrote no state at all"


async def test_an_empty_actual_table_returns_the_reading_to_unknown(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """A table with zero entries still replaces the previous one wholesale (§2): the
    values of the dropped table are not kept, the entity is unknown again and the
    §4 attributes disappear with the entry they belong to."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP, temperature=21.3)))
    await wait_until(lambda: _state(hass).state == ATTR_CONDITION_SUNNY)

    loxone_harness.push_weather(_table(ACTUAL_UUID))  # an identifier-7 record with entry count 0
    await wait_until(lambda: _state(hass).state == STATE_UNKNOWN)
    state = _state(hass)
    assert "temperature" not in state.attributes, "no entry, no current values (§2)"
    assert "weather_type" not in state.attributes
    assert "last_update" not in state.attributes
    assert "solar_radiation" not in state.attributes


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
    publishes no value for that quantity — in the current state and in every
    forecast row (§3): Home Assistant would read a bare number in the
    dashboard's own unit — a unit nobody read off the section."""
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
    harness.push_weather(
        _table(FORECAST_UUID, _entry(STAMP, temperature=1.5, wind_speed=12.0, barometric_pressure=1013.0))
    )
    await wait_until(lambda: _state(hass).state == ATTR_CONDITION_SUNNY)
    state = _state(hass)
    assert state.attributes["temperature"] == 1.5, "the recognised fields still land"
    assert state.attributes["humidity"] == 40
    assert "wind_speed" not in state.attributes
    assert "pressure" not in state.attributes

    rows = await _rows_until(hass, bool)
    assert rows[0]["temperature"] == 1.5, "the forecast carries the recognised fields too"
    assert "wind_speed" not in rows[0], "a forecast row publishes wind only with the section's unit (§3)"
    assert "pressure" not in rows[0], "a forecast row publishes pressure only with the section's unit (§3)"


async def test_absent_pressure_format_publishes_no_pressure(  # noqa: PLR0913 - a second fake and its entry
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """The section may simply not carry a ``barometricPressure`` format at all: no
    format, no unit, no value (§3) — the wind keeps its own unit and keeps working,
    so the absent format is handled on its own and not by the wind guard."""
    document = _document(loxapp3_with)
    del document["weatherServer"]["format"]["barometricPressure"]
    harness = await loxone_harness_factory(loxone_fake_config_factory(document))
    await setup_integration(hass, loxone_entry_factory(harness), platforms=[Platform.WEATHER])

    harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP, wind_speed=12.0, barometric_pressure=1013.0)))
    harness.push_weather(_table(FORECAST_UUID, _entry(STAMP, wind_speed=12.0, barometric_pressure=1013.0)))
    await wait_until(lambda: _state(hass).state == ATTR_CONDITION_SUNNY)
    state = _state(hass)
    assert "pressure" not in state.attributes, "an absent format names no unit (§3)"
    assert state.attributes["wind_speed"] == 12.0, "the other quantity is unaffected"

    rows = await _rows_until(hass, bool)
    assert "pressure" not in rows[0]
    assert rows[0]["wind_speed"] == 12.0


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


async def test_an_empty_temperature_format_publishes_no_temperature(  # noqa: PLR0913 - a second fake and its entry
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """The rule of §3 holds all the way down: a `format` entry present but empty
    names no unit, so no temperature is published — an empty string is not silently
    °C (``weather.md`` §3; the same no-assumption rule as the parametrised test)."""
    document = _document(loxapp3_with)
    document["weatherServer"]["format"]["temperature"] = ""
    harness = await loxone_harness_factory(loxone_fake_config_factory(document))
    await setup_integration(hass, loxone_entry_factory(harness), platforms=[Platform.WEATHER])

    harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP, temperature=32.0, dew_point=68.0, relative_humidity=40)))
    await wait_until(lambda: _state(hass).attributes.get("weather_type") == 1)

    state = _state(hass)
    assert state.attributes["humidity"] == 40, "the unitless fields are unaffected"
    assert "temperature" not in state.attributes, "an empty format names no unit: no value, no fallback"
    assert "dew_point" not in state.attributes


async def test_a_bare_degree_defers_to_the_miniserver_temperature_unit(  # noqa: PLR0913 - a second fake and its entry
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """The one documented deferral: a bare ``°`` (no letter) means the Miniserver's
    own unit (``foundation.md`` §6, ``msInfo.tempUnit``) — here 1 = Fahrenheit, so
    the entry is native °F, not the house default °C."""
    document = _document(loxapp3_with)
    document["msInfo"]["tempUnit"] = 1  # 0 Celsius, 1 Fahrenheit (foundation.md §6)
    document["weatherServer"]["format"]["temperature"] = "°"
    harness = await loxone_harness_factory(loxone_fake_config_factory(document))
    await setup_integration(hass, loxone_entry_factory(harness), platforms=[Platform.WEATHER])

    harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP, temperature=50.0, dew_point=77.0)))
    await wait_until(lambda: _state(hass).attributes.get("weather_type") == 1)

    state = _state(hass)
    assert state.attributes["temperature"] == 10.0, "50 read as °F is 10 °C; a default °C would show 50.0"
    assert state.attributes["dew_point"] == 25.0, "the deferral covers every temperature field"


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
    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP, temperature=3.0)))
    await wait_until(lambda: _state(hass).state == ATTR_CONDITION_SUNNY)  # the first table creates it (§1)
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


async def test_the_same_forecast_table_twice_pushes_the_listeners_once(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """An identical forecast table arriving again is no new table (§2): the listeners
    are not pushed for it — a card would redraw the same rows for nothing. The
    different table pushed after the duplicate is the barrier: once its rows are
    the last ones received, the duplicate has been processed too."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP, temperature=3.0)))
    await wait_until(lambda: _state(hass).state == ATTR_CONDITION_SUNNY)  # the first table creates it (§1)
    entity = hass.data[WEATHER_COMPONENT].get_entity(_entity_id(hass))
    assert entity is not None

    received: list[Any] = []
    unsubscribe = entity.async_subscribe_forecast("hourly", received.append)
    try:
        table = _table(FORECAST_UUID, _entry(STAMP, temperature=10.0))
        loxone_harness.push_weather(table)
        await wait_until(lambda: any(rows for rows in received))

        loxone_harness.push_weather(table)  # byte-identical record: nothing to push (§2)
        loxone_harness.push_weather(_table(FORECAST_UUID, _entry(STAMP, temperature=99.9)))
        await wait_until(lambda: bool(received) and [row["temperature"] for row in received[-1]] == [99.9])

        pushes = [[row["temperature"] for row in rows] for rows in received if rows]
        assert pushes == [[10.0], [99.9]], "the identical table pushed no rows a second time"
    finally:
        unsubscribe()


async def test_every_published_forecast_field_comes_from_its_own_column(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """One hourly row is the whole decoded table entry, field by field (§2/§3): each
    row's own ``weatherType`` id decides its condition — row 1 is id 2, which the
    library decodes *sunny* while the fixture's German text calls it "Teilweise
    bewölkt", row 2 is id 20 (*light snow*) whose German text "Vierzehnter Text" is
    a meaningless word — and a hard-coded or text-mapped forecast condition, or
    swapped columns, fail here. Every value of the two rows is distinct."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push_weather(
        _table(
            FORECAST_UUID,
            _entry(
                STAMP,
                weather_type=2,  # library CLEAR → sunny; German text says "partly cloudy"
                wind_direction=310,
                relative_humidity=88,
                temperature=-3.5,
                perceived_temperature=-8.0,
                dew_point=-6.5,
                precipitation=1.5,
                wind_speed=18.0,
                barometric_pressure=1004.5,
            ),
            _entry(
                STAMP + HOUR,
                weather_type=20,  # library LIGHT_SNOW → snowy; the German text is a filler word
                wind_direction=120,
                relative_humidity=64,
                temperature=7.5,
                perceived_temperature=4.0,
                dew_point=2.5,
                precipitation=12.5,
                wind_speed=41.5,
                barometric_pressure=998.0,
            ),
        )
    )
    rows = await _rows_until(hass, lambda rows: len(rows) == 2)

    assert [row["condition"] for row in rows] == [ATTR_CONDITION_SUNNY, ATTR_CONDITION_SNOWY], (
        "each row's condition from its own numeric id, never from the German texts (§3)"
    )
    assert [row["temperature"] for row in rows] == [-3.5, 7.5]
    assert [row["apparent_temperature"] for row in rows] == [-8.0, 4.0], "not the dew point's column (§2)"
    assert [row["dew_point"] for row in rows] == [-6.5, 2.5], "not the apparent temperature's column (§2)"
    assert [row["humidity"] for row in rows] == [88, 64], "percent, per §3"
    assert [row["pressure"] for row in rows] == [1004.5, 998.0]
    assert [row["wind_speed"] for row in rows] == [18.0, 41.5]
    assert [row["wind_bearing"] for row in rows] == [310.0, 120.0], "the compass degrees of each row (§3)"
    assert [row["precipitation"] for row in rows] == [1.5, 12.5], "l/m²·h read as mm for each row's hour (§3)"
    assert [datetime.fromisoformat(row["datetime"]) for row in rows] == [
        weather_entry_time(STAMP),
        weather_entry_time(STAMP + HOUR),
    ]


# ------------------------------------------------------------------ §2 availability


async def test_unavailable_while_down_and_reading_again_after_the_reconnect(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Availability is the entry's one connection signal (§2, ``foundation.md`` §3):
    the reading goes away with the connection rather than being shown as if it were
    current. And ``foundation.md`` §3 says entities "become available again as their
    values are re-pushed": after the reconnect the entity is available and *unknown*
    — the pre-drop table is forgotten, nothing poses as current on the new connection
    — until the Miniserver pushes a table again."""
    await _set_up(hass, mock_config_entry, setup_integration)
    runtime = mock_config_entry.runtime_data
    actual = _table(ACTUAL_UUID, _entry(STAMP, temperature=21.3))
    loxone_harness.push_weather(actual)  # the first table is what creates the entity (§1)
    await wait_until(lambda: _state(hass).state == ATTR_CONDITION_SUNNY)
    entity = hass.data[WEATHER_COMPONENT].get_entity(_entity_id(hass))
    assert entity is not None
    received: list[Any] = []
    unsubscribe = entity.async_subscribe_forecast("hourly", received.append)
    try:
        loxone_harness.push_weather(_table(FORECAST_UUID, _entry(STAMP, temperature=10.0)))
        await wait_until(lambda: bool(received) and bool(received[-1]))

        loxone_harness.inject(Fault.DROP_TCP)
        await wait_for_connection(runtime.session, ConnectionState.RECONNECTING)
        await wait_until(lambda: _state(hass).state == "unavailable")
        await wait_until(lambda: not received[-1], within=5)  # the card drops the pre-drop rows

        await wait_for_connection(runtime.session, ConnectionState.CONNECTED)
        await wait_until(lambda: _state(hass).state == STATE_UNKNOWN, within=15)
        attributes = _state(hass).attributes
        for name in ("temperature", "last_update", "weather_type", "solar_radiation"):
            assert name not in attributes, f"the pre-drop table is forgotten (foundation.md §3): {name}"
        assert await _forecast_rows(hass) == []

        loxone_harness.push_weather(actual)  # byte-identical to the pre-drop table: still applied
        await wait_until(lambda: _state(hass).attributes.get("temperature") == 21.3)
        assert _state(hass).state == ATTR_CONDITION_SUNNY
    finally:
        unsubscribe()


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


@pytest.mark.skipif(
    not HA_STORES_2026_12_CAPABILITIES,
    reason="core#191533 moved the weather units into the capability attributes for Home Assistant 2026.12",
)
@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_home_assistant_2026_12_stores_the_units_in_the_registry_capabilities(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Pin what HA 2026.12 really stores (core#191533, [D] installed source 2026.12.0b3).

    The five units are the instance's unit system, not anything the
    Miniserver reports — which is why ``tests/snapshot_compat.py``
    normalizes them; this test is why that list cannot rot.
    """
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP, temperature=21.3)))
    await wait_until(lambda: _state(hass).state == ATTR_CONDITION_SUNNY)
    registry_entry = er.async_get(hass).async_get(_entity_id(hass))
    assert registry_entry is not None
    assert registry_entry.capabilities == {
        "temperature_unit": UnitOfTemperature.CELSIUS,
        "pressure_unit": UnitOfPressure.HPA,
        "wind_speed_unit": UnitOfSpeed.KILOMETERS_PER_HOUR,
        "visibility_unit": UnitOfLength.KILOMETERS,
        "precipitation_unit": UnitOfPrecipitationDepth.MILLIMETERS,
    }


@pytest.mark.skipif(
    HA_STORES_2026_12_CAPABILITIES,
    reason="before core#191533 (Home Assistant 2026.12) a weather entity had no capability attributes at all",
)
@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_home_assistant_2026_11_keeps_the_units_out_of_the_registry_capabilities(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Pin the floor behaviour the 2026.12 pin above contrasts with (core#191533, [D] installed source 2026.11.0)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push_weather(_table(ACTUAL_UUID, _entry(STAMP, temperature=21.3)))
    await wait_until(lambda: _state(hass).state == ATTR_CONDITION_SUNNY)
    registry_entry = er.async_get(hass).async_get(_entity_id(hass))
    assert registry_entry is not None
    assert registry_entry.capabilities is None
