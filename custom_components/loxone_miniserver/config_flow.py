"""The custom build's config flow: the core flow plus the takeover steps (WP-P.20, core plan §1.3).

The core-bound flow (``_core/config_flow.py`` in the custom build, written by
``scripts/build_custom.py``) knows nothing of the legacy ``loxone``
integration. This file is the one place the two meet: it subclasses the core
flow with :class:`~.compat.takeover.flow.TakeoverFlowMixin` (WP-C.2) under the
same domain, so Home Assistant registers this class for ``loxone_miniserver``.

What the takeover adds to the user step: while a legacy entry is stored
(:meth:`~.compat.takeover.flow.TakeoverFlowMixin._takeover_available`) the
user step is a menu of ``setup`` (the core connection form, under its own
step id) and ``takeover_select``; otherwise it is the core user step
unchanged. Every other step — DHCP, reauth, reconfigure, options, subentries —
is the core flow's.

A core-bound module that imports from ``.config_flow`` (``replaced.py`` takes
the flow's error mapping and placeholders) gets this module in the custom
build, so the names it takes are re-exported here explicitly; a new one fails
at import, never silently. Code inside the core flow reads its own globals in
``_core/config_flow.py``: a test that patches one patches it there.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, override

from homeassistant.data_entry_flow import FlowResultType

from ._core.config_flow import (
    _FIRMWARE_PLACEHOLDER,
    NO_SERIAL,
    ValidatedMiniserver,
    _flow_error,
    _probe_has_no_serial,
    _without_token,
)
from ._core.config_flow import LoxoneConfigFlow as CoreLoxoneConfigFlow
from .compat.takeover.flow import TakeoverFlowMixin
from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigFlowResult

__all__ = [
    "NO_SERIAL",
    "_FIRMWARE_PLACEHOLDER",
    "LoxoneConfigFlow",
    "ValidatedMiniserver",
    "_flow_error",
    "_probe_has_no_serial",
    "_without_token",
]


class LoxoneConfigFlow(TakeoverFlowMixin, CoreLoxoneConfigFlow, domain=DOMAIN):
    """Set up a Miniserver, or take over a legacy ``loxone`` entry."""

    @override
    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Offer the takeover first while a legacy entry is stored; otherwise the core user step."""
        if user_input is None and self._takeover_available():
            return self.async_show_menu(step_id="user", menu_options=["setup", "takeover_select"])
        return await super().async_step_user(user_input)

    async def async_step_setup(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the core connection form, reached from the user menu while a takeover is offered."""
        result = await super().async_step_user(user_input)
        if result["type"] is FlowResultType.FORM:
            result["step_id"] = "setup"
        return result
