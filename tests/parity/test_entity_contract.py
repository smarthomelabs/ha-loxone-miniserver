"""The attribute contract of the delivered entities (WP-B.30).

``tests/parity/entity_contract.json`` claims, per delivered identity record,
the unit, device class, state class, display precision, entity category and
enabled-by-default state the specification promises
(``storage-layout.md`` §3a, the per-platform specs, and the rows
WP-B.12 froze). Like the frozen identity list it is written from the
specification and never from a run of this code; this test compares it against
what the integration builds on the parity house.

Tags decide severity: a ``D`` (documented) or ``O`` (owner's baseline sweep)
claim that differs is a release-blocking problem. An ``I`` (inferred) claim
only warns - until the live check that owns it records a result, the inference
may simply be wrong (prompts README §4.6: ``[I]`` rows warn, never reject).
"""

from __future__ import annotations

import json
import logging
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import Platform
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockEntityPlatform
from tests.parity import checks
from tests.parity.house import PARITY_OPTIONS

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import SetupIntegration

CONTRACT: Path = checks.ROOT / "entity_contract.json"

_LOGGER = logging.getLogger(__name__)


def _rows() -> list[dict[str, Any]]:
    """The contract file: claims written from the specification by the generator."""
    document: dict[str, Any] = json.loads(CONTRACT.read_text(encoding="utf-8"))
    rows: list[dict[str, Any]] = document["rows"]
    return rows


async def _set_up(hass: HomeAssistant, entry: MockConfigEntry, setup_integration: SetupIntegration) -> None:
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, options=PARITY_OPTIONS)
    await setup_integration(hass, entry)


def _entity(hass: HomeAssistant, entry: er.RegistryEntry) -> Any:
    """The live sensor entity behind a registry record, or ``None`` when it was not added."""
    component = hass.data.get(str(Platform.SENSOR))
    entity: Any = component.get_entity(entry.entity_id) if component is not None else None
    return entity


def _read(hass: HomeAssistant, entry: er.RegistryEntry, field: str) -> Any:
    """One claimed field as the registry and, for the live-entity columns, the entity itself report it.

    Units are compared as the registry stored them: the test instance runs the
    metric system, so no claimed unit is display-converted here.
    """
    if field == "unit_of_measurement":
        return entry.unit_of_measurement
    if field == "device_class":
        return entry.device_class or entry.original_device_class
    if field == "state_class":
        return (entry.capabilities or {}).get("state_class")
    if field == "enabled_by_default":
        # the registry's own verdict: an entry disabled by the integration started disabled by default
        return entry.disabled_by is not er.RegistryEntryDisabler.INTEGRATION
    if field in {"suggested_display_precision", "entity_category"}:
        entity = _entity(hass, entry)
        if entity is None:
            return _UNREADABLE
        value: Any = (
            entity.suggested_display_precision if field == "suggested_display_precision" else entity.entity_category
        )
        return value
    problem = f"the contract claims an unknown field: {field}"
    raise AssertionError(problem)


class _Unreadable:
    """Set when a claimed precision cannot be read back: the entity is not added, so it proves nothing."""

    def __repr__(self) -> str:
        return "<not added>"


_UNREADABLE = _Unreadable()


async def _read_deferred_categories(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    registry: er.EntityRegistry,
    deferred: list[tuple[dict[str, Any], str]],
) -> list[str]:
    """Read the claimed categories of ships-disabled entities through their live entities.

    Enabling a registry entry does not add the entity to a loaded entry; the reload
    adds it — the enable-and-reload pattern of ``tests/platforms/test_sensor.py::_enable``.
    """
    for _row, entity_id in deferred:
        registry.async_update_entity(entity_id, disabled_by=None)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    problems: list[str] = []
    for row, entity_id in deferred:
        record = registry.async_get(entity_id)
        assert record is not None
        actual = _read(hass, record, "entity_category")
        claimed: Any = row["claims"]["entity_category"]
        if actual != claimed:
            problems.append(
                f"{row['domain']} {row['unique_id']}: entity_category is {actual!r}, the contract claims "
                f"{claimed!r} ({row['source']}) — read after enabling the ships-disabled entity"
            )
    return problems


async def test_the_contract_matches_the_delivered_entities(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """D/O claims must hold; I claims warn. And every built entity is a row, every row is built."""
    await _set_up(hass, mock_config_entry, setup_integration)
    registry = er.async_get(hass)

    problems: list[str] = []
    warnings: list[str] = []
    deferred: list[tuple[dict[str, Any], str]] = []
    for row in _rows():
        uid, domain = row["unique_id"], row["domain"]
        entity_id = registry.async_get_entity_id(domain, DOMAIN, uid)
        if entity_id is None:
            problems.append(f"{domain} {uid} has a contract row but is not built")
            continue
        entry = registry.async_get(entity_id)
        assert entry is not None
        for field, claimed in row["claims"].items():
            if field == "entity_category" and _entity(hass, entry) is None:
                # a ships-disabled entity is never added: its category is read in the
                # second phase below, after the entry is enabled and reloaded; every
                # other field of the row, enabled_by_default included, is settled here
                deferred.append((row, entity_id))
                continue
            actual = _read(hass, entry, field)
            if actual == claimed:
                continue
            message = f"{domain} {uid}: {field} is {actual!r}, the contract claims {claimed!r} ({row['source']})"
            if row["tags"][field] in {"D", "O"}:
                problems.append(message)
            else:
                warnings.append(message)

    problems += await _read_deferred_categories(hass, mock_config_entry, registry, deferred)

    built = {
        (record.domain, record.unique_id)
        for record in er.async_entries_for_config_entry(registry, mock_config_entry.entry_id)
    }
    # the frozen-key health sensors the /jdev/sys/info pass reports are not
    # structure controls: the contract (``entity_contract.json``) rows come from
    # the house, the health keys do not (audit M6 made the pass deterministic,
    # so they are now always built here; their own tests live in tests/health/)
    built = {(domain, uid) for domain, uid in built if "-health_" not in (uid or "")}
    rows = {(row["domain"], row["unique_id"]) for row in _rows()}
    for domain, uid in sorted(built - rows):
        problems.append(f"{domain} {uid} is built but has no contract row")

    for warning in warnings:  # [I] rows warn, they never reject, until their live check lands
        _LOGGER.warning("entity contract (inferred claim): %s", warning)
    assert problems == []


def test_the_contract_file_is_current() -> None:
    """``entity_contract.json`` is exactly what ``scripts/gen_entity_contract.py`` renders from the spec rows."""
    result = subprocess.run(
        [sys.executable, "scripts/gen_entity_contract.py", "--check"], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stdout + result.stderr


def test_every_row_with_a_named_exception_has_an_entry() -> None:
    """The contract's exceptions are the scaffold's: a row may only name what the directory declares."""
    named = {stem: set(entries) for stem, entries in checks.declared().items()}
    for row in _rows():
        if exception := row.get("declared_exception"):
            assert exception in named.get(row["domain"], set()), f"{row['unique_id']} names {exception}"


def test_every_energy_record_is_in_the_contract() -> None:
    """The statistics identities WP-B.12 froze are rows: an energy id may not be ungoverned."""
    excused = set(checks.declared().get("sensor_energy", {})) | set(checks.not_continued())
    energy_ids = {
        record["unique_id"] for record in checks.records() if checks.list_file(record) == "sensor_energy"
    } - excused

    assert energy_ids <= {row["unique_id"] for row in _rows()}


class _LegacyLevelSensor(SensorEntity):
    """One sensor carrying the triple the legacy integration shipped, handed in as data.

    Only Home Assistant's own `EntityPlatform` (through the plugin's constructor
    defaults) adds it, so nothing about the validation under test is mocked:
    this is the platform's real check of a real entity.
    """

    _attr_name = "Level"
    _attr_native_value = 25.0

    def __init__(self, unit: str | None, device_class: str, state_class: str) -> None:
        """Take the triple from the contract file, so the file is what is tested."""
        super().__init__()
        self._attr_native_unit_of_measurement = unit
        self._attr_device_class = SensorDeviceClass(device_class)
        self._attr_state_class = SensorStateClass(state_class)


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_the_storage_level_change_is_the_documented_one(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The one takeover-visible row: `energy` + `measurement` is refused, so `battery` replaces it (§2.2)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    row = next(row for row in _rows() if "takeover_visible_change" in row)
    legacy = row["takeover_visible_change"]
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("sensor", DOMAIN, row["unique_id"])
    entity = hass.data[str(Platform.SENSOR)].get_entity(entity_id)
    assert entity is not None

    claims = row["claims"]
    assert (
        (claims["unit_of_measurement"], claims["device_class"], claims["state_class"])
        == (entity.native_unit_of_measurement, entity.device_class, entity.state_class)
        == ("%", SensorDeviceClass.BATTERY, SensorStateClass.MEASUREMENT)
    )
    assert row["declared_exception"] == "sensor.storage_level_model"
    assert legacy["declared_exceptions_entry"] == "sensor.storage_level_model"

    # The legacy half is not a comparison of this file with itself: the triple the
    # contract records as shipped by the legacy integration is one Home Assistant
    # itself refuses, on a real entity added through a real platform (§3a's table).
    platform = MockEntityPlatform(hass, domain=str(Platform.SENSOR), platform_name=DOMAIN)
    with caplog.at_level(logging.WARNING, logger="homeassistant.components.sensor"):
        await platform.async_add_entities(
            [_LegacyLevelSensor(legacy["unit_of_measurement"], legacy["device_class"], legacy["state_class"])],
        )

    refused = [
        record.getMessage()
        for record in caplog.records
        if record.levelno >= logging.WARNING and "impossible considering device class" in record.getMessage()
    ]
    assert refused, f"Home Assistant accepted the legacy triple {legacy}"
    assert "'measurement'" in refused[0]
    assert "'energy'" in refused[0]
