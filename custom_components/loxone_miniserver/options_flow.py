"""The options flow of a Miniserver entry (WP-B.4, ``storage-layout.md`` §1).

B.4 creates **every** option key and every options step (``storage-layout.md``
§1 ownership, K-43/K-53); a later package reads its key and adds translations,
never a step or a key here. The step names are frozen from this package on.

* :data:`OPTION_STEPS` lists the steps. With more than one, ``init`` is a menu
  of them; with exactly one, ``init`` opens it directly. WP-B.26 (selective
  import, key ``excluded``) and WP-C.6 (legacy events, key ``legacy_compat``)
  register their step here — both keys are declared in ``const.py`` already
  and are not rendered by this package.
* A step saves **only the keys it shows** and keeps every other stored option
  as it is, so saving one step never flips a value another step (or a
  takeover) wrote.
* :class:`~homeassistant.config_entries.OptionsFlowWithReload` reloads the
  entry when the options changed; there is no update listener (R7 §8.1, it
  breaks together with the reloading flow helpers in 2026.12).

Dropped keys (``storage-layout.md`` §1 "Dropped keys"): ``generate_groups`` and
``generate_scenes_delay`` are not offered; ``climate_override_duration`` is no
form key (``climate.md`` §1.4, owner decision O6).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

import probatio
from homeassistant.config_entries import ConfigFlowResult, OptionsFlowWithReload
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .const import (
    ALARM_CODE_FORMATS,
    CLIMATE_AUTO_MODES,
    CONF_ALARM_CODE_FORMAT,
    CONF_CLIMATE_AUTO_MODE,
    CONF_CREATE_AREAS,
    CONF_FAN_OVERRIDE_DURATION,
    CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS,
    CONF_GENERATE_SCENES,
    DEFAULT_ALARM_CODE_FORMAT,
    DEFAULT_CLIMATE_AUTO_MODE,
    DEFAULT_CREATE_AREAS,
    DEFAULT_FAN_OVERRIDE_DURATION,
    DEFAULT_GENERATE_LIGHTCONTROLLER_SUBCONTROLS,
    DEFAULT_GENERATE_SCENES,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

#: The options steps, in menu order (extension point for WP-B.26 and WP-C.6).
OPTION_STEPS: list[str] = ["entities", "areas"]

#: The ventilation override's bounds in seconds: one minute to one day. A policy
#: choice, not a Loxone limit (``fan.md`` §2: ``setTimer`` takes any duration).
FAN_OVERRIDE_MIN: Final = 60
FAN_OVERRIDE_MAX: Final = 86_400

_DURATION = NumberSelector(
    NumberSelectorConfig(
        min=FAN_OVERRIDE_MIN, max=FAN_OVERRIDE_MAX, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="s"
    )
)

#: Every option this flow renders and its default for an entry that has none.
OPTION_DEFAULTS: Final[Mapping[str, Any]] = {
    CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS: DEFAULT_GENERATE_LIGHTCONTROLLER_SUBCONTROLS,
    CONF_GENERATE_SCENES: DEFAULT_GENERATE_SCENES,
    CONF_ALARM_CODE_FORMAT: DEFAULT_ALARM_CODE_FORMAT,
    CONF_CLIMATE_AUTO_MODE: DEFAULT_CLIMATE_AUTO_MODE,
    CONF_FAN_OVERRIDE_DURATION: DEFAULT_FAN_OVERRIDE_DURATION,
    CONF_CREATE_AREAS: DEFAULT_CREATE_AREAS,
}


class LoxoneOptionsFlow(OptionsFlowWithReload):
    """Edit a Miniserver entry's options; the entry reloads when they changed."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:  # noqa: ARG002 - the menu takes no input
        """Open the menu of :data:`OPTION_STEPS`, or the only step when there is one."""
        if len(OPTION_STEPS) == 1:
            step: ConfigFlowResult = await getattr(self, f"async_step_{OPTION_STEPS[0]}")()
            return step
        return self.async_show_menu(step_id="init", menu_options=list(OPTION_STEPS))

    async def async_step_entities(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Which entities the entry creates and how a few of them behave."""
        if user_input is not None:
            return self._save(
                {
                    CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS: bool(
                        user_input[CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS]
                    ),
                    CONF_GENERATE_SCENES: bool(user_input[CONF_GENERATE_SCENES]),
                    CONF_ALARM_CODE_FORMAT: str(user_input[CONF_ALARM_CODE_FORMAT]),
                    CONF_CLIMATE_AUTO_MODE: int(user_input[CONF_CLIMATE_AUTO_MODE]),
                    CONF_FAN_OVERRIDE_DURATION: int(user_input[CONF_FAN_OVERRIDE_DURATION]),
                }
            )
        shown = self._current()
        schema = probatio.Schema(
            {
                probatio.Required(
                    CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS, default=shown[CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS]
                ): BooleanSelector(),
                probatio.Required(CONF_GENERATE_SCENES, default=shown[CONF_GENERATE_SCENES]): BooleanSelector(),
                probatio.Required(CONF_ALARM_CODE_FORMAT, default=shown[CONF_ALARM_CODE_FORMAT]): SelectSelector(
                    SelectSelectorConfig(
                        options=list(ALARM_CODE_FORMATS),
                        mode=SelectSelectorMode.LIST,
                        translation_key=CONF_ALARM_CODE_FORMAT,
                    )
                ),
                probatio.Required(CONF_CLIMATE_AUTO_MODE, default=str(shown[CONF_CLIMATE_AUTO_MODE])): SelectSelector(
                    SelectSelectorConfig(
                        options=[str(mode) for mode in CLIMATE_AUTO_MODES],
                        mode=SelectSelectorMode.DROPDOWN,
                        translation_key=CONF_CLIMATE_AUTO_MODE,
                    )
                ),
                probatio.Required(CONF_FAN_OVERRIDE_DURATION, default=shown[CONF_FAN_OVERRIDE_DURATION]): _DURATION,
            }
        )
        return self.async_show_form(step_id="entities", data_schema=schema)

    async def async_step_areas(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Whether the entry creates an area for a Loxone room that has none (``foundation.md`` §1.4)."""
        if user_input is not None:
            return self._save({CONF_CREATE_AREAS: bool(user_input[CONF_CREATE_AREAS])})
        default = self._current()[CONF_CREATE_AREAS]
        schema = probatio.Schema({probatio.Required(CONF_CREATE_AREAS, default=default): BooleanSelector()})
        return self.async_show_form(step_id="areas", data_schema=schema)

    def _current(self) -> dict[str, Any]:
        """Return every rendered option as the form shows it: the stored value, else its default."""
        options = self.config_entry.options
        return {key: options.get(key, default) for key, default in OPTION_DEFAULTS.items()}

    def _save(self, shown: Mapping[str, Any]) -> ConfigFlowResult:
        """Store the keys one step showed; every other stored option stays as it is."""
        return self.async_create_entry(data={**self.config_entry.options, **shown})
