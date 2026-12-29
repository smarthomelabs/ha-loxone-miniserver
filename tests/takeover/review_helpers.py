"""Read the takeover review the way an administrator does: in its repair form."""

from __future__ import annotations

from typing import TYPE_CHECKING

from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.components.repairs import repairs_flow_manager
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant


async def review_details(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, str]:
    """Open the review's repair form, return the lists it shows, and close it without Submit."""
    assert await async_setup_component(hass, "repairs", {})
    manager = repairs_flow_manager(hass)
    assert manager is not None
    form = await manager.async_init(DOMAIN, context={"issue_id": f"takeover_review_{entry.entry_id}"})
    assert form["type"] is FlowResultType.FORM
    manager.async_abort(form["flow_id"])
    return dict(form["description_placeholders"] or {})
