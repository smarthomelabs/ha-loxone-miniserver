"""The switch snapshot, kept out of PR 1 (M4, WP P.23b).

``test_switch.py`` (PR 1) proves behaviour that holds with or without the
extra state attributes; this registry-and-state snapshot pins the ``locked``
flag and would fail the PR 1 export, which ships neither the lock attributes
nor the TimedSwitch countdown pair. It rides the diagnostics row (21), the
row that brings both back.
"""

from typing import TYPE_CHECKING
from unittest.mock import patch

from homeassistant.components.loxone_miniserver import async_remove_entry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import snapshot_platform

from .test_switch import HALL, HALL_ACTIVE, SWITCH_HOUSE, _entity_id, _state

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from syrupy.assertion import SnapshotAssertion

    from .conftest import Loaded


async def test_every_switch_entity(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    fake_miniserver: Callable[..., Awaitable[Loaded]],
    snapshot: SnapshotAssertion,
) -> None:
    """Registry entry and state of every switch the plain rows build, one of them reported."""
    # The custom build re-exports this hook from the module that forwards its platforms.
    with patch(f"{async_remove_entry.__module__}.PLATFORMS", (Platform.SWITCH,)):
        loaded: Loaded = await fake_miniserver(structure=SWITCH_HOUSE, states={})
        loaded.client.push(HALL_ACTIVE, 1.0)
        await hass.async_block_till_done()
        assert _state(hass, _entity_id(entity_registry, HALL)).state == "on"

        await snapshot_platform(hass, entity_registry, snapshot, loaded.entry.entry_id)
        assert await hass.config_entries.async_unload(loaded.entry.entry_id)
