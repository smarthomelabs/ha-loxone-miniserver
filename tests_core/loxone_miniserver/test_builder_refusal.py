"""Test translation of command builder refusals."""

from collections.abc import Awaitable, Callable
from dataclasses import replace
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest
from aioloxone import LoxoneArgumentError
from homeassistant.components.loxone_miniserver import switch
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er

from .test_switch import HALL, SWITCH_HOUSE, _call, _entity_id, _writes

if TYPE_CHECKING:
    from aioloxone.structure import Control

    from .conftest import Loaded


async def test_a_builder_refusal_is_a_validation_error(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    fake_miniserver: Callable[..., Awaitable[Loaded]],
) -> None:
    """Translate a builder refusal before sending a switch command."""

    def reject(_control: Control) -> str:
        message = "builder rejected the command"
        raise LoxoneArgumentError(message, reason="arg")

    row, *other_rows = switch.SCHEMAS
    description = row.description
    assert isinstance(description, switch.LoxoneSwitchDescription)
    test_row = replace(row, description=replace(description, turn_on_cmd=reject))
    with patch.object(switch, "SCHEMAS", (test_row, *other_rows)):
        loaded = await fake_miniserver(structure=SWITCH_HOUSE, states={})

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "turn_on", _entity_id(entity_registry, HALL))

    assert raised.value.translation_key == "command_argument_invalid"
    assert _writes(loaded.client) == []
