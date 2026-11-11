"""Dynamic and stale devices on a structure change (WP-B.25); WP-B.3 ships the hooks only."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from aioloxone.contract import StructureChanged
    from homeassistant.core import HomeAssistant

    from .runtime import LoxoneConfigEntry


async def async_watch_structure(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:  # noqa: ARG001
    """Prepare the structure watch once the platforms are forwarded.

    Filled by WP-B.25. Runs after ``async_forward_entry_setups`` and before
    ``session.start_updates()``, so every platform's add-entities callback is in
    ``runtime.add_entities`` when the first state can arrive.
    """
    return


async def async_handle_structure_changed(
    hass: HomeAssistant,  # noqa: ARG001
    entry: LoxoneConfigEntry,  # noqa: ARG001
    event: StructureChanged,  # noqa: ARG001
) -> None:
    """React to a structure the session has applied (``StructureChanged``).

    Filled by WP-B.25 (the diff of library ``structure.md`` §8 and the stale
    sweep of ``foundation.md`` §1.3). ``entry.runtime_data.structure`` is
    already the new structure when this runs.
    """
    return
