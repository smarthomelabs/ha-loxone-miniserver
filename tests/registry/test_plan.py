"""One entity plan per entry: parent- and option-aware rows, and the sweep of unplanned rows (F1, F4).

The dummy rows of :mod:`tests.registry.dummy` stand in for the platform
packages; a test narrows one of them with ``parent_predicate`` or ``wanted``.
Real ``hass``, the library's fake, the real entry setup and reload.
"""

from __future__ import annotations

import json
from dataclasses import replace
from typing import TYPE_CHECKING, Any, Final, cast

import pytest
from aioloxone.structure import Structure, parse_structure
from custom_components.loxone_miniserver import light, platform_setup, registry
from custom_components.loxone_miniserver.const import DOMAIN
from custom_components.loxone_miniserver.platform_setup import EntryPlan, plan_entities
from custom_components.loxone_miniserver.runtime import LoxoneRuntime
from homeassistant.const import Platform
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from tests.registry import dummy
from tests.registry.conftest import DIMMER, DOWNLIGHT, HALL, KITCHEN, KITCHEN_CIRCUIT, SPOT

if TYPE_CHECKING:
    from aioloxone.structure import Control
    from aioloxone.transport import MiniserverClient
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import Loxapp3With, SetupIntegration

#: The test's own option key (no production key is borrowed).
OPTION: Final = "dummy_lights"
LIGHTS: Final = frozenset({DIMMER, DOWNLIGHT, KITCHEN_CIRCUIT, SPOT})


def _option_on(_control: Control, _parent: Control | None, options: Any) -> bool:
    return bool(options.get(OPTION, False))


def _under_a_controller(_control: Control, parent: Control | None) -> bool:
    return parent is not None and parent.type == "LightControllerV2"


#: The dummy light, built only while the test option is on.
GATED_LIGHT: Final = replace(dummy.LIGHT_ROW, wanted=_option_on)


@pytest.fixture
def structure(loxapp3_with: Loxapp3With) -> Structure:
    """The fixture house plus the WP-B.5 overlay, parsed by the library."""
    return parse_structure(json.dumps(loxapp3_with("B.5")).encode())


@pytest.fixture
def gated_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    """The dummy rows, with the light row behind the test option."""
    dummy.install(monkeypatch)
    monkeypatch.setattr(light, "SCHEMAS", (GATED_LIGHT,))


# ------------------------------------------------------------------ pure planning


def test_a_parent_predicate_decides_whether_a_row_applies(structure: Structure) -> None:
    """A row refused by its ``parent_predicate`` does not apply: the control is unmatched, nothing is planned."""
    row = replace(dummy.LIGHT_ROW, predicate=None, parent_predicate=_under_a_controller)

    planned = {item.control.uuid for item in plan_entities(structure, schemas=[row])}
    unmatched = {control.uuid for control in registry.unmatched_controls(structure, [row])}

    assert planned == {DOWNLIGHT, KITCHEN_CIRCUIT, SPOT}
    assert DIMMER in unmatched  # a top-level dimmer has no parent: the row does not apply
    assert not unmatched & {DOWNLIGHT, KITCHEN_CIRCUIT, SPOT}
    assert registry.schemas_for(structure.all_controls[DOWNLIGHT], [row]) == []  # no parent given
    assert registry.schemas_for(structure.all_controls[DOWNLIGHT], [row], parent=structure.all_controls[KITCHEN]) == [
        row
    ]


@pytest.mark.parametrize("on", [True, False], ids=["on", "off"])
def test_a_wanted_gate_reads_the_options_and_never_unmatches(structure: Structure, on: bool) -> None:  # noqa: FBT001 - the parameter column
    """``wanted`` builds or skips by the entry's options; its control stays matched (supported) either way."""
    planned = {item.control.uuid for item in plan_entities(structure, schemas=[GATED_LIGHT], options={OPTION: on})}
    unmatched = {control.uuid for control in registry.unmatched_controls(structure, [GATED_LIGHT])}

    assert planned == (LIGHTS if on else set())
    assert not unmatched & LIGHTS


def test_without_options_every_gate_answers_its_default(structure: Structure) -> None:
    """``plan_entities`` with no options reads an empty mapping: the gate's own default (here off)."""
    assert plan_entities(structure, schemas=[GATED_LIGHT]) == []


def test_the_gate_sees_the_control_and_its_parent(structure: Structure) -> None:
    """``wanted`` receives the control, its parent control (``None`` at top level) and the options."""
    seen: list[tuple[str, str | None]] = []

    def record(control: Control, parent: Control | None, _options: Any) -> bool:
        seen.append((control.uuid, None if parent is None else parent.uuid))
        return True

    plan_entities(structure, schemas=[replace(dummy.LIGHT_ROW, wanted=record)])

    assert sorted(seen) == sorted([(DIMMER, None), (DOWNLIGHT, KITCHEN), (KITCHEN_CIRCUIT, KITCHEN), (SPOT, KITCHEN)])


# ------------------------------------------------------------- the entry's plan


def _devices(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, dr.DeviceEntry]:
    hub = entry.runtime_data.hub_device_id
    return {
        value: device
        for device in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
        if device.id != hub
        for _domain, value in device.identifiers
    }


def _lights(hass: HomeAssistant, entry: MockConfigEntry) -> set[str]:
    return {
        registered.unique_id
        for registered in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
        if registered.domain == "light"
    }


async def _reload_with(hass: HomeAssistant, entry: MockConfigEntry, options: dict[str, Any]) -> None:
    hass.config_entries.async_update_entry(entry, options=options)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()


@pytest.mark.usefixtures("gated_registry")
async def test_a_gated_off_control_gets_no_device(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """Option off: the dimmer and the controller (only lights ride it) get no device; the switches do."""
    await setup_integration(hass, mock_config_entry, platforms=dummy.DUMMY_PLATFORMS)
    devices = _devices(hass, mock_config_entry)

    assert DIMMER not in devices
    assert KITCHEN not in devices
    assert HALL in devices
    assert _lights(hass, mock_config_entry) == set()
    assert all(er.async_entries_for_device(er.async_get(hass), device.id) for device in devices.values())


@pytest.mark.usefixtures("gated_registry")
async def test_turning_an_option_off_removes_entities_and_emptied_devices(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """On, then off with a reload: the gated entities and their emptied devices leave the registries (F4)."""
    mock_config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(mock_config_entry, options={OPTION: True})
    await setup_integration(hass, mock_config_entry, platforms=dummy.DUMMY_PLATFORMS)
    assert _lights(hass, mock_config_entry) == LIGHTS
    hall = _devices(hass, mock_config_entry)[HALL]
    assert {DIMMER, KITCHEN} <= set(_devices(hass, mock_config_entry))

    await _reload_with(hass, mock_config_entry, {OPTION: False})

    devices = _devices(hass, mock_config_entry)
    assert _lights(hass, mock_config_entry) == set()
    assert DIMMER not in devices
    assert KITCHEN not in devices
    assert devices[HALL].id == hall.id  # untouched: its switch is still planned

    await _reload_with(hass, mock_config_entry, {OPTION: True})

    assert _lights(hass, mock_config_entry) == LIGHTS
    assert {DIMMER, KITCHEN} <= set(_devices(hass, mock_config_entry))


@pytest.mark.usefixtures("gated_registry")
async def test_the_sweep_keeps_a_device_that_still_carries_an_entity(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """An emptied device is removed only when no entity at all rides it; another integration's one keeps it."""
    mock_config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(mock_config_entry, options={OPTION: True})
    await setup_integration(hass, mock_config_entry, platforms=dummy.DUMMY_PLATFORMS)
    dimmer = _devices(hass, mock_config_entry)[DIMMER]
    er.async_get(hass).async_get_or_create("sensor", "template", "rides-the-dimmer", device_id=dimmer.id)

    await _reload_with(hass, mock_config_entry, {OPTION: False})

    assert _devices(hass, mock_config_entry)[DIMMER].id == dimmer.id
    assert KITCHEN not in _devices(hass, mock_config_entry)


@pytest.mark.usefixtures("gated_registry")
async def test_the_sweep_leaves_entities_the_registry_does_not_plan(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """An entry entity no row applies to (another path made it) survives the sweep."""
    mock_config_entry.add_to_hass(hass)
    other = er.async_get(hass).async_get_or_create(
        "sensor", DOMAIN, f"{HALL}-elsewhere", config_entry=mock_config_entry
    )

    await setup_integration(hass, mock_config_entry, platforms=dummy.DUMMY_PLATFORMS)

    assert er.async_get(hass).async_get(other.entity_id) is not None


@pytest.mark.usefixtures("gated_registry")
async def test_a_refused_unique_id_gets_no_entity_and_no_device(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The duplicate-uuid hook (C.4) is asked while planning, so a refused id creates no device either."""
    mock_config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(mock_config_entry, options={OPTION: True})
    monkeypatch.setattr(platform_setup, "claim_unique_id", lambda _hass, _platform, uid, _entry: uid != DIMMER)

    await setup_integration(hass, mock_config_entry, platforms=dummy.DUMMY_PLATFORMS)

    assert _lights(hass, mock_config_entry) == LIGHTS - {DIMMER}
    assert DIMMER not in _devices(hass, mock_config_entry)
    unplanned = mock_config_entry.runtime_data.plan.unplanned
    assert [item.control.uuid for item in unplanned if item.schema is GATED_LIGHT] == [DIMMER]


def test_a_runtime_starts_with_an_empty_plan(structure: Structure) -> None:
    """Until the setup plans the entry, ``runtime.plan`` builds nothing (a runtime made elsewhere stays valid)."""
    runtime = LoxoneRuntime(
        session=cast("MiniserverClient", None), structure=structure, hub_device_id="hub", serial="serial"
    )

    assert runtime.plan == EntryPlan()
    assert runtime.plan.for_platform(Platform.LIGHT) == []
    assert runtime.plan.device_controls() == []
