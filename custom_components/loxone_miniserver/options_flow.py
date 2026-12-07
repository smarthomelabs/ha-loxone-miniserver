"""The custom build's options flow: the core steps plus ``compat`` (WP-P.20, core plan §1.3).

The core-bound flow (``_core/options_flow.py`` in the custom build) offers the
``entities``, ``areas`` and ``import`` steps. A taken-over entry gets one more,
``compat`` (WP-C.6, owner decision D11): whether it keeps the legacy
``loxone_event`` events, the ``loxone.*`` aliases and the five static state
attributes. Fresh entries never see it (``services-and-events.md`` §2: "Fresh
entries never see the option or the event"); a fresh entry that reaches the
step anyway aborts.

The core config flow builds this class: ``features.py`` loads the package's
``options_flow`` module, which in the custom build is this one, and its
:data:`FEATURE` names this class (WP-P.21r). Names other modules take from ``.options_flow`` are re-exported.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final, override

import probatio
from homeassistant.helpers.selector import BooleanSelector

from ._core.options_flow import OPTION_DEFAULTS
from ._core.options_flow import LoxoneOptionsFlow as CoreLoxoneOptionsFlow
from .compat.takeover import CONF_LEGACY_COMPAT, TAKEOVER_DATA_KEY
from .features import Feature

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigFlowResult

__all__ = ["EXTRA_OPTION_STEPS", "FEATURE", "OPTION_DEFAULTS", "OPTION_STEP_COMPAT", "LoxoneOptionsFlow"]

#: The WP-C.6 step: the legacy-compatibility switch, unavailable for fresh
#: entries, so it is hidden from their menu and aborts if reached anyway.
OPTION_STEP_COMPAT: Final = "compat"

#: The steps the custom build adds after the core ones (the core list is
#: ``_core.options_flow.OPTION_STEPS``); :data:`OPTION_STEP_COMPAT` names the one
#: a fresh entry never sees.
EXTRA_OPTION_STEPS: list[str] = ["compat"]


class LoxoneOptionsFlow(CoreLoxoneOptionsFlow):
    """Edit a Miniserver entry's options; a taken-over entry also gets the ``compat`` step."""

    async def async_step_compat(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Whether a taken-over entry keeps firing the legacy events (WP-C.6, D11).

        Default **on** (owner decision D11): the switch exists to buy one Home
        Assistant minor release of automation compatibility and then go away —
        the step's help text says exactly that (``services-and-events.md`` §2).
        A fresh entry cannot reach this step (the menu hides it); if a flow
        opened the step anyway, it aborts rather than offering a switch that
        does nothing there.
        """
        if not self._is_taken_over():
            return self.async_abort(reason="not_taken_over")
        if user_input is not None:
            return self._save({CONF_LEGACY_COMPAT: bool(user_input[CONF_LEGACY_COMPAT])})
        default = bool(self.config_entry.options.get(CONF_LEGACY_COMPAT, True))
        schema = probatio.Schema({probatio.Required(CONF_LEGACY_COMPAT, default=default): BooleanSelector()})
        return self.async_show_form(step_id=OPTION_STEP_COMPAT, data_schema=schema)

    def _is_taken_over(self) -> bool:
        """Whether this entry carries the takeover record (the only entries compat exists for)."""
        return isinstance(self.config_entry.data.get(TAKEOVER_DATA_KEY), dict)

    @override
    def _visible_steps(self) -> list[str]:
        """Return the menu steps for this entry: the core steps, then ``compat`` unless the entry is fresh."""
        steps = [*super()._visible_steps(), *EXTRA_OPTION_STEPS]
        if self._is_taken_over():
            return steps
        return [step for step in steps if step != OPTION_STEP_COMPAT]


#: The custom build's options flow joins the config flow in place of the core one (``features.py``).
FEATURE: Final = Feature(options_flow=LoxoneOptionsFlow)
