r"""Imported statistics survive the takeover under the same ids (WP-C.7, R8 §6 test 2).

The card's proof: `async_import_statistics` before the takeover, the real
recorder (`recorder_mock`, in-memory SQLite) and the real statistics API after
it. History and long-term statistics key on the **entity id**, so the claim
under test is the whole point of the migration: a taken-over `entity_id` keeps
every graph, every statistic row and every metadata row it had — no relearn,
no orphaned history (`storage-layout.md` §3, decision D16). The import window
is closed before the takeover runs and the period query ends there, so the
rows read back after the move are exactly the rows imported before it —
hourly means **and** one energy register's kWh sum (review L8) — and the
plain `states` table keeps answering for the served entities under the same
ids. The recorder's own statistics validator (`validate_statistics`, called
directly, not via the issue registry — review L7) is what refuses a unit or
state class that no longer matches the history.
"""

from __future__ import annotations

from datetime import timedelta
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.models import StatisticData, StatisticMeanType, StatisticMetaData
from homeassistant.components.recorder.statistics import (
    async_import_statistics,
    list_statistic_ids,
    statistics_during_period,
    validate_statistics,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.components.recorder.common import async_wait_recording_done
from tests.takeover.test_adopt import _confirm_takeover, _load

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aioloxone.testing import MiniserverHarness

pytestmark = pytest.mark.parametrize("load_registries", [False])

#: The frozen names oracle (AGENTS.md): the units its rows promise.
ORACLE = Path(__file__).resolve().parents[1] / "snapshots" / "entity_names.json"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(recorder_mock: Recorder, enable_custom_integrations: None) -> None:
    """The suite's autouse switch, with the recorder set up before ``hass`` (``test_recorder``'s override)."""


#: Two taken-over sensors of the frozen fixture: both measure degrees Celsius.
TEMPERATURE = "sensor.living_room_temperature"
OUTDOOR = "sensor.living_room_outdoor_temperature"
STATISTIC_IDS = {TEMPERATURE, OUTDOOR}

#: The imported hourly means, one row per entity, inside a closed window.
IMPORTED = {TEMPERATURE: 21.5, OUTDOOR: 3.25}

#: An energy register of the same shape as a real house's Meter total (review L8): the
#: fixture's small house serves no Meter, so the suite seeds this one registry record
#: onto the legacy entry itself. It is energy-sum statistics on the recorder — the
#: sum metadata and the kWh round trip under the same id — not a served unit check:
#: unit regressions like D1's kWh->Wh are caught by the mapping's contract loop.
ENERGY = "sensor.hallway_energy_meter_total"
ENERGY_UID = "00000000-0000-0000-000000000000c101"
#: Hourly cumulative readings; the window they cover closes before the takeover runs.
ENERGY_SUMS = (0.0, 40.0, 85.5)


def _energy_metadata() -> StatisticMetaData:
    """kWh sum metadata, per the contract's Meter row (`entity_contract.json`: kWh, total_increasing)."""
    from homeassistant.const import UnitOfEnergy

    return StatisticMetaData(
        has_mean=False,
        mean_type=StatisticMeanType.NONE,
        has_sum=True,
        name=None,
        source="recorder",
        statistic_id=ENERGY,
        unit_class="energy",
        unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
    )


async def _sum_period(hass: HomeAssistant, start: Any, end: Any) -> Any:
    """The sum rows of the energy id over one window (executor thread, same rule as `_period`)."""
    return await hass.async_add_executor_job(
        partial(statistics_during_period, hass, start, end, {ENERGY}, "hour", None, {"sum"})
    )


async def _entity_ids_with_state_rows(hass: HomeAssistant, entity_ids: set[str]) -> set[str]:
    """Which of *entity_ids* the `states` table (plain history, not statistics) holds rows for.

    The states table is what the graphs on an entity's card read; a takeover that
    orphaned history would answer here with the wrong or missing id (review L8).
    """
    from homeassistant.components.recorder import get_instance
    from homeassistant.components.recorder.db_schema import States, StatesMeta

    def _query() -> set[str]:
        session = get_instance(hass).get_session()
        try:
            # States.entity_id is the unused legacy column: the name lives on StatesMeta
            rows = (
                session.query(StatesMeta.entity_id)
                .join(States, States.metadata_id == StatesMeta.metadata_id)
                .filter(StatesMeta.entity_id.in_(entity_ids))
                .distinct()
                .all()
            )
        finally:
            session.close()
        return {str(row[0]) for row in rows}

    return await hass.async_add_executor_job(_query)


def _seed_energy_record(storage: dict[str, Any]) -> None:
    """One legacy energy-register record of the same shape as the rest of the fixture."""
    template = storage["core.entity_registry"]["data"]["entities"][0]
    record = dict(template)
    record.update(
        {
            "id": "e0900",
            "config_entry_id": "legacy-v5",
            "entity_id": ENERGY,
            "unique_id": ENERGY_UID,
            "original_name": "Energy meter total",
            "disabled_by": None,
        }
    )
    storage["core.entity_registry"]["data"]["entities"].append(record)


async def _all_ids(hass: HomeAssistant) -> set[str]:
    """Every statistic id the recorder knows (same executor rule as the period query)."""
    rows = await hass.async_add_executor_job(list_statistic_ids, hass)
    return {str(item["statistic_id"]) for item in rows}


async def _period(hass: HomeAssistant, start: Any, end: Any) -> Any:
    """One hour-bucket query for both ids (the API refuses the event loop: executor thread)."""
    return await hass.async_add_executor_job(
        partial(statistics_during_period, hass, start, end, STATISTIC_IDS, "hour", None, {"mean"})
    )


def _metadata(entity_id: str) -> StatisticMetaData:
    """The metadata of the oracle unit (``tests/snapshots/entity_names.json``: both °C).

    Deliberately **not** read from the registry: if the takeover's unit table
    regressed, the imported history would sit under the entity's *old* unit and
    the recorder's own validator - not this test's comparison - must be what
    refuses it. Deriving this from the registry would make the test pass on the
    defect.
    """
    return StatisticMetaData(
        has_mean=True,
        mean_type=StatisticMeanType.ARITHMETIC,
        has_sum=False,
        name=None,
        source="recorder",
        statistic_id=entity_id,
        unit_class="temperature",
        unit_of_measurement=UnitOfTemperature.CELSIUS,
    )


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_statistics_imported_before_the_takeover_answer_under_the_same_ids(
    recorder_mock: Recorder,  # first: the plugin prepares its database before ``hass`` is set up
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """R8 §6 test 2: import, take over, and read the same rows back through the same ids."""
    _seed_energy_record(legacy_storage)  # an energy register too: sum statistics ride along (review L8)
    await boot(legacy_storage)

    # imports must sit on the top of the hour (recorder contract); the window
    # closing one second later is still minutes before the takeover below runs
    start = dt_util.utcnow().replace(minute=0, second=0, microsecond=0)
    for entity_id, mean in IMPORTED.items():
        async_import_statistics(
            hass,
            _metadata(entity_id),
            [StatisticData(start=start, mean=mean)],
        )
    energy_start = start - timedelta(hours=3)  # cumulative hourly readings, all before the takeover
    async_import_statistics(  # cumulative readings; the recorder derives the increments itself
        hass,
        _energy_metadata(),
        [
            StatisticData(start=energy_start + timedelta(hours=hour), sum=value)
            for hour, value in enumerate(ENERGY_SUMS, start=1)
        ],
    )
    await async_wait_recording_done(hass)
    end = start + timedelta(seconds=1)  # the window closes before the takeover below starts

    ids_before = await _all_ids(hass)
    assert ids_before >= STATISTIC_IDS | {ENERGY}
    before = await _period(hass, start, end)
    assert set(before) == STATISTIC_IDS
    sum_before = await _sum_period(hass, energy_start, start)
    assert ENERGY in sum_before

    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    await _load(hass, entry)
    await async_wait_recording_done(hass)

    # the ids are the entities' ids, and the takeover renamed nothing (R8 §3)
    ids_after = await _all_ids(hass)
    assert ids_after >= STATISTIC_IDS | {ENERGY}

    # the energy sum answers too: the same rows, the same id, still kWh-sum
    sum_after = await _sum_period(hass, energy_start, start)
    assert [row["sum"] for row in sum_after[ENERGY]] == [row["sum"] for row in sum_before[ENERGY]]
    assert any(row["sum"] is not None for row in sum_after[ENERGY]), sum_after

    # the window closed before the takeover still answers, value for value
    after = await _period(hass, start, end)
    assert set(after) == set(before)
    for entity_id in STATISTIC_IDS:
        means = [row["mean"] for row in after[entity_id]]
        assert means == [row["mean"] for row in before[entity_id]]
        assert means == [IMPORTED[entity_id]]

    # the recorder's validator stays quiet: the registry still carries the unit
    # the history was imported under (both °C per ``entity_contract.json``). A
    # regressed unit table hands the sensor another unit class and this is the
    # check that says "a °C sensor now says something else and the recorder
    # refuses its history" - the validator names the entity and both sides.
    for entity_id in STATISTIC_IDS:
        moved = er.async_get(hass).async_get(entity_id)
        assert moved is not None, entity_id

    # the recorder's validator stays quiet: same unit, same state class after the move
    # (the very check core runs on boot; the takeover moved both entities after it ran).
    # The validator call itself is the check (review L7): nothing on this path can raise
    # a `sensor`-domain issue, so asserting the issue registry here would prove nothing -
    # test_adopt.test_the_dropped_auth_failed_issue_goes_away owns issue assertions.
    validation = await hass.async_add_executor_job(validate_statistics, hass)
    assert {key: rows for key, rows in validation.items() if key in STATISTIC_IDS | {ENERGY}} == {}

    # plain history (the states table, not only statistics) continues under the same
    # ids: every served entity recorded real states this session, and they are in it
    served = {
        moved.entity_id
        for moved in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
        if hass.states.get(moved.entity_id) is not None
    }
    assert served, "the taken-over entry served nothing - this check would be vacuous"
    rows = await _entity_ids_with_state_rows(hass, served)
    assert served <= rows, served - rows
