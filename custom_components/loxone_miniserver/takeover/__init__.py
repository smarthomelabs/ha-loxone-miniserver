"""Takeover from the legacy ``loxone`` domain (WP-C.*); WP-B.3 ships the setup hook only."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from custom_components.loxone_miniserver.runtime import LoxoneConfigEntry
    from homeassistant.core import HomeAssistant


async def async_adopt_if_needed(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:  # noqa: ARG001
    """Adopt a legacy entry's devices and entities before the platforms set up.

    Filled by WP-C.3. Called once per setup, after ``session.connect()`` and
    before the hub device is registered (``foundation.md`` §3 setup order), so an
    adoption can rewrite the legacy identifiers before anything claims them.
    """
    return
