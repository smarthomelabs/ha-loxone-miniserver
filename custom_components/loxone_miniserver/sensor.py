"""The ``sensor`` platform: stub from WP-B.5, filled by WP-B.11.

Aggregates ``energy`` (B.12), ``health`` (B.29), ``unsupported`` (B.26),
``value_links`` (B.27) and ``media_diagnostics`` (B.21) under the one name ``SCHEMAS``.

Entities come from the registry (``registry.py``) through the generic platform
setup; this module owns only its ``SCHEMAS`` rows and its entity class
(``docs/development.md`` "Adding a control type").
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.const import Platform

from . import energy, health, media_diagnostics, platform_setup, unsupported, value_links

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .registry import ControlSchema
    from .runtime import LoxoneConfigEntry

#: read-only platform: no per-entity work to serialise (``foundation.md`` §3, owner decision O2).
PARALLEL_UPDATES = 0

#: This platform's own rows (B.11); the shared modules' rows are pre-wired below so
#: their packages never edit this file (prompts README §2).
_OWN: tuple[ControlSchema, ...] = ()

SCHEMAS: tuple[ControlSchema, ...] = (
    *_OWN,
    *energy.SCHEMAS,
    *health.SCHEMAS,
    *unsupported.SCHEMAS,
    *value_links.SCHEMAS,
    *media_diagnostics.SCHEMAS,
)


async def async_setup_entry(
    hass: HomeAssistant, entry: LoxoneConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Build this platform's entities from the registry."""
    await platform_setup.async_setup_platform(hass, entry, async_add_entities, Platform.SENSOR)
