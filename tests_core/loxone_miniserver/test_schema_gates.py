"""Test the predicates used by the control schema."""

from homeassistant.components.loxone_miniserver import switch
from homeassistant.components.loxone_miniserver.registry import ControlSchema

from .test_init import _default_control


def test_a_schema_gate_decides_by_its_own_callable() -> None:
    """Exercise the schema gates with and without their optional predicates."""
    control = _default_control()
    row = switch.SCHEMAS[0]
    silent = ControlSchema(
        control_types=row.control_types,
        platform=row.platform,
        description=row.description,
        entity_cls=row.entity_cls,
        predicate=lambda control_: False,
    )
    assert not silent.matches(control)
    assert row.wanted_by(control, None, {})
    assert not row.excludes(control, None)
    assert not row.refused_by(control)
    gated = ControlSchema(
        control_types=row.control_types,
        platform=row.platform,
        description=row.description,
        entity_cls=row.entity_cls,
        wanted=lambda *_: False,
        exclude=lambda *_: True,
        refused=lambda *_: True,
    )
    assert not gated.wanted_by(control, None, {})
    assert gated.excludes(control, None)
    assert gated.refused_by(control)
