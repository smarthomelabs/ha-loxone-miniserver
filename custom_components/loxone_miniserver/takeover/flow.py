"""The takeover steps of the config flow (extension point; WP-C.2 fills it).

``LoxoneConfigFlow`` inherits :class:`TakeoverFlowMixin`. While
:meth:`TakeoverFlowMixin._takeover_available` answers ``False`` the user step
is the plain connection form; once it answers ``True`` (WP-C.2: a legacy
``loxone`` entry exists, R8 §2.3) the user step becomes a menu with ``setup``
and ``takeover_select``, and the takeover steps live here, never in
``config_flow.py``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigFlowResult


class TakeoverFlowMixin:
    """The takeover half of the config flow; empty until WP-C.2."""

    def _takeover_available(self) -> bool:
        """Return whether the user step offers the takeover: never, until WP-C.2."""
        return False

    async def async_step_takeover_select(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Pick the legacy entry to take over (WP-C.2)."""
        raise NotImplementedError
