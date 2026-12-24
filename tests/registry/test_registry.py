"""The control registry: rows, matching, collection and the unmatched list (WP-B.5).

Rows match the library's typed controls parsed from the fixture house plus the
WP-B.5 overlay (``aioloxone.structure.parse_structure``); nothing here builds a
raw structure dict by hand for the code under test.
"""

from __future__ import annotations

import json
import logging
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from aioloxone.structure import Structure, parse_structure
from custom_components.loxone_miniserver import registry
from custom_components.loxone_miniserver.platform_setup import device_controls, plan_entities
from homeassistant import block_async_io
from homeassistant.const import Platform
from tests.registry import dummy
from tests.registry.conftest import ATTIC, DIMMER, DOWNLIGHT, GARAGE, HALL, KITCHEN, KITCHEN_CIRCUIT, SPOT, VAULT

#: The fixture house's ``InfoOnlyAnalog`` and ``TextState`` (WP-B.11's rows match them).
OUTDOOR_TEMPERATURE = "00000000-0000-0000-0000000000003001"
HOUSE_STATUS = "00000000-0000-0000-0000000000006001"
#: The fixture house's ``InfoOnlyDigital`` (WP-B.13's row matches it).
FRONT_DOOR_CONTACT = "00000000-0000-0000-0000000000004001"
#: The fixture house's top-level ``Pushbutton`` (WP-B.15's row matches it).
PUSH_BUTTON = "00000000-0000-0000-0000000000005001"

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from tests.conftest import Loxapp3With


@pytest.fixture
def structure(loxapp3_with: Loxapp3With) -> Structure:
    """The fixture house plus the WP-B.5 overlay, parsed by the library."""
    return parse_structure(json.dumps(loxapp3_with("B.5")).encode())


def test_a_row_matches_by_type(structure: Structure) -> None:
    """A row matches every top-level control of its types and nothing else."""
    matched = [control.uuid for control in structure.all_controls.values() if dummy.SWITCH_ROW.matches(control)]

    assert matched == [HALL, GARAGE, VAULT, ATTIC]


def test_a_predicate_narrows_a_row(structure: Structure) -> None:
    """A predicate on the typed control decides among controls of one type."""
    row = replace(dummy.SWITCH_ROW, predicate=lambda control: control.restrictions.read_only)

    assert registry.schemas_for(structure.all_controls[GARAGE], [row]) == [row]
    assert registry.schemas_for(structure.all_controls[HALL], [row]) == []


def test_sub_controls_match_only_when_the_row_asks(structure: Structure) -> None:
    """A circuit (``…/AI<n>``) matches a row with ``sub_controls=True`` only."""
    top_level_only = replace(dummy.LIGHT_ROW, sub_controls=False)
    circuit = structure.all_controls[DOWNLIGHT]

    assert circuit.parent == KITCHEN
    assert registry.schemas_for(circuit, [dummy.LIGHT_ROW]) == [dummy.LIGHT_ROW]
    assert registry.schemas_for(circuit, [top_level_only]) == []
    assert registry.schemas_for(structure.all_controls[DIMMER], [top_level_only]) == [top_level_only]


def test_unmatched_controls_lists_types_without_a_row(structure: Structure) -> None:
    """``unmatched_controls`` (B.26's input) lists every visualised control no row matches."""
    unmatched = {control.uuid for control in registry.unmatched_controls(structure, [dummy.SWITCH_ROW])}

    switches = {HALL, GARAGE, VAULT, ATTIC}
    assert {DIMMER, KITCHEN, DOWNLIGHT, KITCHEN_CIRCUIT, SPOT} <= unmatched
    assert unmatched == {control.uuid for control in structure.all_controls.values()} - switches


def test_production_registers_the_delivered_platforms_only(structure: Structure) -> None:
    """WP-B.5 shipped the machinery only; the rows are the delivered platforms'
    (WP-B.20 ``alarm_control_panel``, WP-B.6 ``light``, WP-B.7 ``scene``,
    WP-B.8 ``cover``,
    WP-B.9 ``climate``, WP-B.10 ``fan``, WP-B.11 ``sensor``,
    WP-B.13 ``binary_sensor``, WP-B.14 ``switch``, WP-B.15 ``button``, WP-B.16 ``event``,
    WP-B.17 ``select``, WP-B.18 ``number``, WP-B.19 ``text``, WP-B.21 ``media_player``,
    WP-B.22 ``camera``).

    Each platform package adds its module here as it fills ``SCHEMAS``; a control
    no row matches is still reported as unmatched (B.26's input).
    """
    from custom_components.loxone_miniserver import (
        alarm_control_panel,
        binary_sensor,
        button,
        camera,
        climate,
        cover,
        event,
        fan,
        light,
        media_player,
        number,
        scene,
        select,
        sensor,
        switch,
        text,
        weather,
    )

    assert registry.all_schemas() == (
        alarm_control_panel.SCHEMAS
        + binary_sensor.SCHEMAS
        + button.SCHEMAS
        + camera.SCHEMAS
        + climate.SCHEMAS
        + cover.SCHEMAS
        + event.SCHEMAS
        + fan.SCHEMAS
        + light.SCHEMAS
        + media_player.SCHEMAS
        + number.SCHEMAS
        + scene.SCHEMAS
        + select.SCHEMAS
        + sensor.SCHEMAS
        + switch.SCHEMAS
        + text.SCHEMAS
        + weather.SCHEMAS
    )
    # the house's light-typed controls: the standalone dimmer, the controller and its three dimmer circuits
    lights = {DIMMER, KITCHEN, DOWNLIGHT, KITCHEN_CIRCUIT, SPOT}
    # the house's top-level ``Switch`` controls (the read-only one matches; planning skips its write row)
    switches = {HALL, GARAGE, VAULT, ATTIC}
    # the house's sensor-typed controls: the virtual analog value and the status block (WP-B.11)
    sensors = {OUTDOOR_TEMPERATURE, HOUSE_STATUS}
    # the house's virtual digital state (WP-B.13)
    digital = {FRONT_DOOR_CONTACT}
    # the house's top-level push button (WP-B.15): the ``InfoOnlyAnalog``/``TextState`` sensors and the
    # ``InfoOnlyDigital`` binary sensor already cover the other virtual states; the push button is its own
    button_pushbutton = {PUSH_BUTTON}
    matched = {
        control.uuid
        for control in structure.all_controls.values()
        if registry.schemas_for(control, parent=registry.parent_of(control, structure))
    }
    assert matched == lights | switches | sensors | digital | button_pushbutton
    assert not (lights | switches | sensors | digital | button_pushbutton) & {
        control.uuid for control in registry.unmatched_controls(structure)
    }


@pytest.mark.usefixtures("dummy_registry")
def test_all_schemas_collects_every_platform_module_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """A row reachable from two platform modules (``health`` in sensor and binary_sensor) is collected once."""
    from custom_components.loxone_miniserver import sensor

    monkeypatch.setattr(sensor, "SCHEMAS", (dummy.READING_ROW,))

    assert registry.all_schemas() == (dummy.READING_ROW, dummy.LIGHT_ROW, dummy.SWITCH_ROW)


@pytest.mark.usefixtures("disable_block_async_io")
async def test_runtime_registry_reads_schemas_without_blocking_imports(
    hass: HomeAssistant,
    structure: Structure,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Classify unsupported controls on the loop after setup has loaded the platform schemas."""
    schemas = await registry.async_get_schemas(hass)
    expected = registry.type_unsupported_controls(structure, schemas)
    logger = "homeassistant.util.loop"
    monkeypatch.setattr("homeassistant.block_async_io._IN_TESTS", False)
    block_async_io.enable()

    with caplog.at_level(logging.DEBUG, logger=logger):
        assert registry.type_unsupported_controls(structure) == expected

    assert not [record for record in caplog.records if record.name == logger and "import_module" in record.getMessage()]


@pytest.mark.usefixtures("dummy_registry")
def test_a_write_row_is_never_planned_for_a_read_only_control(structure: Structure) -> None:
    """``restrictions`` bit 1 (read-only, R4 §2.9): the write row skips it, the read row keeps it."""
    switches = [item.control.uuid for item in plan_entities(structure, platform=Platform.SWITCH)]
    readings = [item.control.uuid for item in plan_entities(structure, platform=Platform.BINARY_SENSOR)]

    assert structure.all_controls[GARAGE].restrictions.read_only
    assert switches == [HALL, VAULT, ATTIC]
    assert readings == [HALL, GARAGE, VAULT, ATTIC]


@pytest.mark.usefixtures("dummy_registry")
def test_circuits_ride_the_controller_in_the_plan(structure: Structure) -> None:
    """A circuit's device control is its controller; the device list names the controller once (I-D1)."""
    planned = {item.control.uuid: item.device_control.uuid for item in plan_entities(structure)}

    assert planned[DOWNLIGHT] == KITCHEN
    assert planned[KITCHEN_CIRCUIT] == KITCHEN
    assert planned[DIMMER] == DIMMER
    owners = [control.uuid for control in device_controls(plan_entities(structure))]
    assert owners.count(KITCHEN) == 1
    assert DOWNLIGHT not in owners
