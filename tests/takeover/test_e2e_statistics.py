r"""Imported statistics survive the takeover under the same ids (WP-C.7, R8 §6 test 2).

The card's proof: `async_import_statistics` before the takeover, the real
recorder (`recorder_mock`, in-memory SQLite) and the real statistics API after
it. History and long-term statistics key on the **entity id**, so the claim
under test is the whole point of the migration: a taken-over `entity_id` keeps
every graph, every statistic row and every metadata row it had — no relearn,
no orphaned history (`storage-layout.md` §3, decision D16). The import window
is closed before the takeover runs and the period query ends there, so the
rows read back after the move are exactly the rows imported before it; the
recorder's own statistics validator must also stay quiet (no `sensor`-domain
repair: units and state classes still agree after the move).
"""

from __future__ import annotations

from datetime import timedelta
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from custom_components.loxone_miniserver.takeover.legacy import LEGACY_DOMAIN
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
from homeassistant.helpers import issue_registry as ir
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
    await async_wait_recording_done(hass)
    end = start + timedelta(seconds=1)  # the window closes before the takeover below starts

    ids_before = await _all_ids(hass)
    assert ids_before >= STATISTIC_IDS
    before = await _period(hass, start, end)
    assert set(before) == STATISTIC_IDS

    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    await _load(hass, entry)
    await async_wait_recording_done(hass)

    # the ids are the entities' ids, and the takeover renamed nothing (R8 §3)
    ids_after = await _all_ids(hass)
    assert ids_after >= STATISTIC_IDS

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
    # (the very check core runs on boot; the takeover moved both entities after it ran)
    issues = ir.async_get(hass).issues
    assert [key for key in issues if key[0] == "sensor"] == []
    assert [key for key in issues if key[0] == LEGACY_DOMAIN] == []
    validation = await hass.async_add_executor_job(validate_statistics, hass)
    assert {key: rows for key, rows in validation.items() if key in STATISTIC_IDS} == {}
