"""Minimal config flow for the Loxone Miniserver integration.

WP-B.1 stub: enough for hassfest (``config_flow: true`` needs this module and
a user step). WP-B.4 replaces it with the real user, DHCP, reauth,
reconfigure and options flows.
"""

from __future__ import annotations

from typing import override

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DOMAIN


class LoxoneMiniserverConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow; every step reports the integration as unfinished."""

    VERSION = 1
    MINOR_VERSION = 1

    @override
    async def async_step_user(self, user_input: dict[str, object] | None = None) -> ConfigFlowResult:
        """Abort: the connection setup arrives with WP-B.3/B.4."""
        return self.async_abort(reason="not_implemented")
