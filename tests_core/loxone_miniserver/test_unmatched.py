"""Test the determination of unmatched controls."""

from homeassistant.components.loxone_miniserver import switch
from homeassistant.components.loxone_miniserver.registry import is_unmatched

from .test_init import _default_control


def test_is_unmatched_follows_the_applying_rows() -> None:
    """Mark a visible control as unmatched when no row applies to it."""
    control = _default_control()
    assert is_unmatched(control, [])
    assert not is_unmatched(control, [switch.SCHEMAS[0]])
