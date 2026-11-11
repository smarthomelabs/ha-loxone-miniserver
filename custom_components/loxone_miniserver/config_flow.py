"""Minimal config flow for the Loxone Miniserver integration.

WP-B.1 stub: enough for hassfest (``config_flow: true`` needs this module and
a user step). WP-B.4 replaces it with the real user, DHCP, reauth,
reconfigure and options flows.

WP-B.3 adds a placeholder ``reauth`` step: the entry setup raises
``ConfigEntryAuthFailed`` and the runtime path calls ``entry.async_start_reauth``,
and Home Assistant can only start that flow when the handler defines the step.
The placeholder shows a form that explains the state and aborts on submit;
WP-B.4 replaces it with the password form.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, override

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import CONFIG_ENTRY_MINOR_VERSION, CONFIG_ENTRY_VERSION, DOMAIN

if TYPE_CHECKING:
    from collections.abc import Mapping


class LoxoneMiniserverConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow; every step reports the integration as unfinished."""

    VERSION = CONFIG_ENTRY_VERSION
    MINOR_VERSION = CONFIG_ENTRY_MINOR_VERSION

    @override
    async def async_step_user(self, user_input: dict[str, object] | None = None) -> ConfigFlowResult:
        """Abort: the connection setup arrives with WP-B.4."""
        return self.async_abort(reason="not_implemented")

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:  # noqa: ARG002
        """Start reauthentication for an entry whose credentials were refused (placeholder)."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, object] | None = None) -> ConfigFlowResult:
        """Show the placeholder; submitting it aborts until WP-B.4 adds the password form."""
        if user_input is None:
            return self.async_show_form(step_id="reauth_confirm")
        return self.async_abort(reason="not_implemented")
