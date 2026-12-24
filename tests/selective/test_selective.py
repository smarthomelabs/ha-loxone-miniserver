"""Selective import: the ``excluded`` option, its plan gate, sweep and preview (WP-B.26).

Real ``hass``, the library's fake Miniserver: the fixture house plus
``tests/fixtures/controls/B.26.json`` (two unsupported types and the type-less
control). Rules under test (WP-B.26 card goal 3, D18, ``storage-layout.md`` §1):
nothing is excluded by default; excluding a room, a type or a single control
builds nothing for it, removes its entities and emptied devices on reload, and
brings them back identically when it is included again; the preview counts are
what the entity registry then holds.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final

import pytest
from aioloxone.structure import Structure, parse_structure
from custom_components.loxone_miniserver import selective
from custom_components.loxone_miniserver.const import CONF_EXCLUDED, CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS, DOMAIN
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from tests.conftest import FakeConfigFactory, Loxapp3With, SetupIntegration

if TYPE_CHECKING:
    from aioloxone.testing import FakeMiniserverConfig
    from pytest_homeassistant.common import MockConfigEntry

P: Final = "00000000-0000-0000-"
SAUNA: Final = P + "000000000000d801"
MACHINE: Final = P + "000000000000d811"
HALL_LIGHT: Final = P + "0000000000001001"
CONTROLLER: Final = P + "000000000000c101"
LIVING_ROOM: Final = P + "0000000000000101"
HALLWAY: Final = P + "0000000000000102"

PLATFORMS: Final = [Platform.SWITCH, Platform.SENSOR, Platform.BINARY_SENSOR]


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The fixture house plus the WP-B.26 overlay."""
    return loxone_fake_config_factory(loxapp3_with("B.26"))


@pytest.fixture
def structure(loxapp3_with: Loxapp3With) -> Structure:
    return parse_structure(json.dumps(loxapp3_with("B.26")).encode())


async def _set_up(hass: HomeAssistant, entry: MockConfigEntry, setup_integration: SetupIntegration) -> None:
    await setup_integration(hass, entry, platforms=PLATFORMS)


async def _exclude(hass: HomeAssistant, entry: MockConfigEntry, excluded: object) -> None:
    """Store the option and reload, the way the options flow leaves it."""
    options = {**entry.options}
    if excluded is None:
        options.pop(CONF_EXCLUDED, None)
    else:
        options[CONF_EXCLUDED] = excluded
    hass.config_entries.async_update_entry(entry, options=options)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()


def _has_entity(hass: HomeAssistant, domain: str, uid: str) -> bool:
    return er.async_get(hass).async_get_entity_id(domain, DOMAIN, uid) is not None


def _has_device(hass: HomeAssistant, entry: MockConfigEntry, uuid_action: str) -> bool:
    return any(
        (DOMAIN, uuid_action) in device.identifiers
        for device in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    )


async def test_d18_nothing_is_excluded_by_default(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """The default state: every control the rows build is here, both diagnostic sensors too."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert _has_entity(hass, "switch", HALL_LIGHT)
    assert _has_entity(hass, "sensor", f"{SAUNA}-unsupported")
    assert _has_entity(hass, "sensor", f"{MACHINE}-unsupported")


async def test_excluding_a_room_removes_its_entities_and_devices_and_adds_them_back(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """Room Hallway out: its entities and emptied devices leave; room in: identical return."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _exclude(hass, mock_config_entry, {"rooms": [HALLWAY], "types": [], "controls": []})
    assert not _has_entity(hass, "switch", HALL_LIGHT)
    assert not _has_entity(hass, "binary_sensor", P + "0000000000004001")
    assert not _has_entity(hass, "sensor", f"{MACHINE}-unsupported")
    assert not _has_device(hass, mock_config_entry, HALL_LIGHT)
    assert not _has_device(hass, mock_config_entry, MACHINE)
    # the other room is untouched
    assert _has_entity(hass, "sensor", f"{SAUNA}-unsupported")

    await _exclude(hass, mock_config_entry, None)
    assert _has_entity(hass, "switch", HALL_LIGHT)
    assert _has_entity(hass, "sensor", f"{MACHINE}-unsupported")
    assert _has_device(hass, mock_config_entry, HALL_LIGHT)


async def test_excluding_a_type_removes_exactly_that_type(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """A type the owner never wants — even one only an unsupported sensor would show."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _exclude(hass, mock_config_entry, {"rooms": [], "types": ["Sauna"], "controls": []})
    assert not _has_entity(hass, "sensor", f"{SAUNA}-unsupported")
    assert not _has_device(hass, mock_config_entry, SAUNA)
    assert _has_entity(hass, "switch", HALL_LIGHT)
    assert _has_entity(hass, "sensor", f"{MACHINE}-unsupported")


async def test_excluding_a_single_control_leaves_its_neighbours(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """The type stays supported; only this control's uuid is out."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _exclude(hass, mock_config_entry, {"rooms": [], "types": [], "controls": [MACHINE]})
    assert not _has_entity(hass, "sensor", f"{MACHINE}-unsupported")
    assert _has_entity(hass, "sensor", f"{SAUNA}-unsupported")


async def test_a_junk_option_is_ignored_and_never_crashes_the_plan(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """A hand-edited junk exclusion excludes nothing; a partly valid one keeps the valid parts."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _exclude(hass, mock_config_entry, "rooms: hallway")  # not even a mapping
    assert _has_entity(hass, "switch", HALL_LIGHT)

    await _exclude(hass, mock_config_entry, {"rooms": HALLWAY, "types": 7, "controls": [MACHINE, None]})
    assert _has_entity(hass, "switch", HALL_LIGHT)  # rooms was not a list: ignored
    assert not _has_entity(hass, "sensor", f"{MACHINE}-unsupported")  # the valid member of controls still counts


def test_a_sub_control_is_excluded_with_its_parents_room(loxapp3_with: Loxapp3With) -> None:
    """Review 6: a **real** sub-control — no room of its own — rides its parent's room.

    The WP-B.6 overlay hangs "Hall Spots" under the "Hall Lights" controller in
    the Hallway; sub-controls carry neither room nor category (library
    ``structure.md``), so the parent-room fallback in :func:`.selective.control_excluded`
    is the only thing that excludes the circuits hung in a room. (The first
    version of this test passed two top-level controls and never reached the
    fallback — review round 2.)
    """
    parsed = parse_structure(json.dumps(loxapp3_with("B.6")).encode())
    controller = parsed.all_controls[CONTROLLER]
    circuit = next(c for c in parsed.all_controls.values() if c.parent == CONTROLLER and c.name == "Hall Spots")
    assert circuit.room is None, "the fixture must model a sub-control without a room of its own"
    assert controller.room is not None
    assert controller.room.uuid == HALLWAY

    excluded = {"excluded": {"rooms": [HALLWAY], "types": [], "controls": []}}
    assert selective.control_excluded(excluded, circuit, controller) is True  # the parent's room
    assert selective.control_excluded(excluded, circuit, None) is False  # no parent in hand: own room only
    assert selective.control_excluded({}, circuit, controller) is False


@pytest.mark.usefixtures("loaded_platform_schemas")
def test_the_preview_counts_what_this_entrys_options_build(loxapp3_with: Loxapp3With) -> None:
    """Review 7: preview respects the entry's **other** options, not just the exclusion.

    The WP-B.6 controller circuits build only while
    ``generate_lightcontroller_subcontrols`` is on (B.4, default off). With the
    option off the circuit rows count no entity and the Hallway row counts fewer;
    switched on, each circuit is worth one. A preview that counted from the
    option defaults instead of the entry's options would print the same numbers
    in both worlds — and promise the owner entities this entry never builds.
    """
    parsed = parse_structure(json.dumps(loxapp3_with("B.6")).encode())
    circuit = CONTROLLER + "/AI1"  # "Hall Spots", a circuit of the Hallway's controller

    def entities(options: dict[str, object]) -> dict[tuple[str, str], int]:
        return {(row.kind, row.key): row.entities for row in selective.preview(parsed, options=options)}

    off = entities({CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS: False})
    on = entities({CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS: True})
    assert off[("control", circuit)] == 0
    assert on[("control", circuit)] == 1
    assert on[("room", HALLWAY)] == off[("room", HALLWAY)] + 2  # the controller's two circuits


async def test_is_excluded_is_the_public_gate_for_the_loaded_entry(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """The one call WP-B.25 will make (card, Inputs): entry + control, parent resolved inside."""
    await _set_up(hass, mock_config_entry, setup_integration)
    entry = mock_config_entry
    control = entry.runtime_data.structure.all_controls[MACHINE]

    assert selective.is_excluded(entry, control) is False
    await _exclude(hass, entry, {"rooms": [HALLWAY], "types": [], "controls": []})
    assert selective.is_excluded(entry, control) is True


async def test_the_preview_counts_are_what_the_entity_registry_holds(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    structure: Structure,
) -> None:
    """Card test: preview entity counts == the entities the registry actually holds, per room."""
    await setup_integration(hass, mock_config_entry)  # every platform: the preview counts them all

    rows = selective.preview(structure, options=mock_config_entry.options)
    rooms = {row.key: row for row in rows if row.kind == "room"}
    registry = er.async_get(hass)
    devices = dr.async_get(hass)

    for row in rooms.values():
        room_name = row.label
        counted = 0
        for item in er.async_entries_for_config_entry(registry, mock_config_entry.entry_id):
            device = devices.async_get(item.device_id) if item.device_id else None
            area = ar.async_get(hass).async_get_area_by_name(room_name)
            if area is not None and device is not None and device.area_id == area.id:
                counted += 1
        assert counted == row.entities, room_name

    # every visualised control appears as a row, and the type rows match too
    assert {row.key for row in rows if row.kind == "control"} == {
        control.uuid for control in structure.all_controls.values() if control.visualised
    }
    sauna_type = next(row for row in rows if row.kind == "type" and row.key == "Sauna")
    assert sauna_type.controls == 1
    assert sauna_type.entities == 1  # the always-built diagnostic sensor: excluding the type removes it too
