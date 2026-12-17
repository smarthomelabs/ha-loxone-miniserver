"""Test the pure entity plan used by selective import."""

from aioloxone.structure import parse_structure
from aioloxone.testing import default_structure
from homeassistant.components.loxone_miniserver import switch
from homeassistant.components.loxone_miniserver.platform_setup import PlannedEntity, plan_entities
from homeassistant.const import Platform

from .test_init import _default_control


def test_a_planned_entity_carries_its_frozen_identity() -> None:
    """Use the row's unique ID builder and platform for the registry key."""
    control = _default_control()
    row = switch.SCHEMAS[0]
    planned = PlannedEntity(control=control, schema=row, device_control=control)
    assert planned.unique_id == control.uuid_action
    assert planned.registry_key == (str(Platform.SWITCH), control.uuid_action)


def test_plan_entities_answers_the_pure_plan_both_ways() -> None:
    """Plan entities in structure order with and without a platform filter."""
    structure = parse_structure(default_structure())
    row = switch.SCHEMAS[0]
    assert [item.control.uuid_action for item in plan_entities(structure, schemas=(row,))]
    filtered = plan_entities(structure, platform=Platform.SWITCH, schemas=(row,))
    assert [item.control.uuid_action for item in filtered]
