"""The statistics contract of the energy entities (WP-B.12).

The energy dashboard and long-term statistics key on the **entity id**, so the
unit of measurement, device class and state class of a taken-over entity id may
not change (R8 §2.1, `storage-layout.md` §3a). `tests/parity/energy_contract.json`
holds the expected triple for every energy id this integration reproduces,
written from the specification — `storage-layout.md` §3a, `sensor.md` §2.1-§2.5,
`foundation.md` §6 for the format tokens — and never from a run of this code,
which would make the test vacuous (WP-B.12 prompt, Tests).

The parity house (`tests/parity/conftest.py`) is built on the fake Miniserver and
each entity is compared with its row. One row is **takeover-visible** by design:
the `Meter` storage register (`sensor.md` §2.2). That row is not skipped — the
test asserts the legacy triple it replaces, so the difference stays on the table
with its `declared_exceptions` entry and its registry question `LC-I.F7-2`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.const import Platform
from homeassistant.helpers import entity_registry as er
from tests.parity import checks

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import SetupIntegration

CONTRACT: Path = Path(__file__).parent / "energy_contract.json"


def _rows() -> list[dict[str, Any]]:
    """The contract file: expectations written by hand from the spec."""
    document: dict[str, Any] = json.loads(CONTRACT.read_text(encoding="utf-8"))
    rows: list[dict[str, Any]] = document["rows"]
    return rows


async def _set_up(hass: HomeAssistant, entry: MockConfigEntry, setup_integration: SetupIntegration) -> None:
    entry.add_to_hass(hass)
    await setup_integration(hass, entry, platforms=[Platform.SENSOR])


def _sensor(hass: HomeAssistant, entity_id: str) -> Any:
    entity = hass.data[str(Platform.SENSOR)].get_entity(entity_id)
    assert entity is not None, f"{entity_id} is not built"
    return entity


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
@pytest.mark.parametrize("row", _rows(), ids=lambda row: row["entity_id"].removeprefix("sensor."))
async def test_an_energy_entity_keeps_the_statistics_identity_of_its_id(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    row: dict[str, Any],
) -> None:
    """Same entity id, same unit, same classes — the energy dashboard reads all three (R8 §2.1)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    registry = er.async_get(hass)
    assert registry.async_get_entity_id("sensor", DOMAIN, row["unique_id"]) == row["entity_id"], row["evidence"]
    entity = _sensor(hass, row["entity_id"])

    assert (
        entity.native_unit_of_measurement,
        entity.device_class,
        entity.state_class,
    ) == (row["unit_of_measurement"], row["device_class"], row["state_class"]), row["evidence"]


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_the_storage_level_change_is_the_documented_one(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """The one takeover-visible row: `energy` + `measurement` is refused, so `battery` replaces it (§2.2)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    row = next(row for row in _rows() if "takeover_visible_change" in row)
    legacy = row["takeover_visible_change"]
    entity = _sensor(hass, row["entity_id"])

    assert (row["unit_of_measurement"], row["device_class"], row["state_class"]) == (
        "%",
        "battery",
        "measurement",
    )
    assert (legacy["unit_of_measurement"], legacy["device_class"], legacy["state_class"]) == (
        "%",
        "energy",
        "measurement",
    )
    assert legacy["declared_exceptions_entry"] == "sensor.storage_level_model"
    assert (entity.native_unit_of_measurement, entity.device_class, entity.state_class) == (
        "%",
        "battery",
        "measurement",
    )


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_the_contract_covers_every_energy_entity_that_is_built(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """A row built without a contract expectation is an unguarded statistics change."""
    await _set_up(hass, mock_config_entry, setup_integration)

    built = {
        record["entity_id"]
        for record in checks.records()
        if checks.list_file(record) == "sensor_energy" and record["unique_id"] not in _declared_ids()
    }

    assert built == {row["entity_id"] for row in _rows()}


def _declared_ids() -> set[str]:
    """The energy ids this integration does not produce (`sensor.md` §2.6)."""
    return set(checks.declared().get("sensor_energy", {}))
