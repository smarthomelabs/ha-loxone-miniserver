"""The ``binary_sensor`` platform: stub from WP-B.5, filled by WP-B.13.

Aggregates ``health`` (B.29) under the one name ``SCHEMAS``.

Entities come from the registry (``registry.py``) through the generic platform
setup; this module owns only its ``SCHEMAS`` rows and its entity class
(``docs/development.md`` "Adding a control type").
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.const import Platform

from . import health, platform_setup

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .registry import ControlSchema
    from .runtime import LoxoneConfigEntry

#: read-only platform: no per-entity work to serialise (``foundation.md`` §3, owner decision O2).
PARALLEL_UPDATES = 0

#: This platform's own rows (B.13); ``health`` (B.29) is pre-wired below.
_OWN: tuple[ControlSchema, ...] = ()

SCHEMAS: tuple[ControlSchema, ...] = (*_OWN, *health.SCHEMAS)


async def async_setup_entry(
    hass: HomeAssistant, entry: LoxoneConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Build this platform's entities from the registry."""
    await platform_setup.async_setup_platform(hass, entry, async_add_entities, Platform.BINARY_SENSOR)
