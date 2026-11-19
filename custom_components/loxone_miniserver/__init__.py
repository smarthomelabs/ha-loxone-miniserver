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
from .stale import async_remove_config_entry_device as _remove_config_entry_device

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.device_registry import AnyDeviceEntry
    from homeassistant.helpers.typing import ConfigType

    from .runtime import LoxoneConfigEntry

__all__ = [
    "CONFIG_SCHEMA",
    "async_migrate_entry",
    "async_remove_config_entry_device",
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


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: LoxoneConfigEntry, device: AnyDeviceEntry
) -> bool:
    """Let the user delete a device that is no longer in the structure (WP-B.25, ``foundation.md`` §1.3).

    One-line delegation: the judgement (present control refused, hub always
    refused) lives in :mod:`.stale`.
    """
    return _remove_config_entry_device(hass, entry, device)
