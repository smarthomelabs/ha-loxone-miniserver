"""Loxone Miniserver integration for Home Assistant.

WP-B.1 skeleton: the integration loads and every config entry waits with
``ConfigEntryNotReady``. WP-B.3 replaces ``async_setup_entry`` with the real
entry setup (connection, typed runtime_data, hub device) and WP-B.5 adds the
platforms.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN
from .exceptions import NotImplementedYet

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.typing import ConfigType

type ConfigEntryType = ConfigEntry[None]

_LOGGER = logging.getLogger(__name__)

#: Nothing is configured in YAML; every Miniserver is a config entry. hassfest's
#: ``config_schema`` plugin reports an integration that implements ``async_setup``
#: without any schema, so this line is what keeps that check quiet.
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:  # noqa: ARG001
    """Set the domain up; everything happens per config entry."""
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntryType) -> None:  # noqa: ARG001
    """Set an entry up; not wired until WP-B.3, so retry until then.

    Raises ``ConfigEntryNotReady`` (never logs first, test-before-setup): the
    entry goes to "retry" instead of "error" and recovers on its own once the
    real setup from WP-B.3 lands.
    """
    raise NotImplementedYet


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntryType) -> bool:  # noqa: ARG001
    """Unload an entry; nothing was set up, so there is nothing to tear down."""
    return True
