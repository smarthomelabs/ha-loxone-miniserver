"""Loxone Miniserver integration for Home Assistant.

Thin on purpose: the config entry lifecycle lives in ``entry.py`` (WP-B.3) and
is re-exported here for Home Assistant's loader. ``async_setup`` stays the
domain-level hook; WP-B.28 registers the services there.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.helpers import config_validation as cv

from .const import DOMAIN
from .entry import async_migrate_entry, async_remove_entry, async_setup_entry, async_unload_entry
from .services import async_setup_services

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.typing import ConfigType

__all__ = [
    "CONFIG_SCHEMA",
    "async_migrate_entry",
    "async_remove_entry",
    "async_setup",
    "async_setup_entry",
    "async_setup_services",
    "async_unload_entry",
]

#: Nothing is configured in YAML; every Miniserver is a config entry. hassfest's
#: ``config_schema`` plugin reports an integration that implements ``async_setup``
#: without any schema, so this line is what keeps that check quiet.
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:  # noqa: ARG001
    """Set the domain up: the actions live here, every Miniserver is a config entry."""
    await async_setup_services(hass)
    return True
