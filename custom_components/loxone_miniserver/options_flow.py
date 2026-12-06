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
from homeassistant.config_entries import ConfigEntryState, ConfigFlowResult, OptionsFlowWithReload
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .compat.takeover import TAKEOVER_DATA_KEY
from .const import (
    ALARM_CODE_FORMATS,
    CLIMATE_AUTO_MODES,
    CONF_ALARM_CODE_FORMAT,
    CONF_CLIMATE_AUTO_MODE,
    CONF_CREATE_AREAS,
    CONF_EXCLUDED,
    CONF_FAN_OVERRIDE_DURATION,
    CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS,
    CONF_GENERATE_SCENES,
    CONF_LEGACY_COMPAT,
    DEFAULT_ALARM_CODE_FORMAT,
    DEFAULT_CLIMATE_AUTO_MODE,
    DEFAULT_CREATE_AREAS,
    DEFAULT_FAN_OVERRIDE_DURATION,
    DEFAULT_GENERATE_LIGHTCONTROLLER_SUBCONTROLS,
    DEFAULT_GENERATE_SCENES,
    FAN_OVERRIDE_MAX,
    FAN_OVERRIDE_MIN,
)
from .selective import control_options, excluded_count, preview, select_options, stored_parts

if TYPE_CHECKING:
    from collections.abc import Mapping

    from aioloxone.structure import Structure

#: The options steps, in menu order (extension point for WP-B.26 and WP-C.6; the
#: ``import`` step is WP-B.26's, registered per its card — B.4 declared the step and
#: the ``excluded`` key and hands both over here; the ``compat`` step is WP-C.6's,
#: shown only to entries that carry takeover data).
OPTION_STEPS: list[str] = ["entities", "areas", "import", "compat"]

#: The WP-C.6 step: the legacy-event switch, unavailable for fresh entries
#: (``services-and-events.md`` §2 — "Fresh entries never see the option or the
#: event"), so it is hidden from their menu and aborts if reached anyway.
OPTION_STEP_COMPAT: Final = "compat"

_DURATION = NumberSelector(
    NumberSelectorConfig(
        min=FAN_OVERRIDE_MIN, max=FAN_OVERRIDE_MAX, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="s"
    )
)

#: The import step's two form fields and the single-controls field (WP-B.26): form
#: keys, not option keys — the one option they save is ``excluded``.
CONF_ROOMS: Final = "rooms"
CONF_TYPES: Final = "types"
CONF_CONTROLS: Final = "controls"


def _multi(options: list[SelectOptionDict]) -> SelectSelector:
    """Build a multi-select of ``{value, label}`` choices (the import step's lists)."""
    return SelectSelector(
        SelectSelectorConfig(options=options, multiple=True, mode=SelectSelectorMode.DROPDOWN),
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

    #: Page one's answer while page two of the import step runs (WP-B.26).
    _import_pending: Mapping[str, list[str]] | None = None

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:  # noqa: ARG002 - the menu takes no input
        """Open the menu of :data:`OPTION_STEPS`, or the only step when there is one."""
        steps = self._visible_steps()
        if len(steps) == 1:
            step: ConfigFlowResult = await getattr(self, f"async_step_{steps[0]}")()
            return step
        return self.async_show_menu(step_id="init", menu_options=steps)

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

    # ------------------------------------------------------------------ WP-B.26: selective import

    async def async_step_import(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show page 1 of selective import (WP-B.26, D18): rooms and control types to exclude.

        The rows come from the live structure and carry their preview counts in the
        label. Defaults tick only stored values the selector also **offers** — a
        multi-select rejects a default it does not offer, and while the entry is not
        loaded (or after a structure change) the stored value may name a room or type
        nothing is offered for. Such stored decisions are not shown and not touched:
        this submit re-merges them verbatim into page two's answer, so saving this
        page cannot lose a decision made earlier (review round 2; proven by the
        ``test_stored_rooms_are_kept_when_the_entry_is_not_loaded`` and
        ``test_stored_choices_that_left_the_structure_survive_submitting_as_shown``
        cases). The exclusion is stored only on the second page's submit — one step,
        one save, as B.4 froze it.
        """
        structure = self._structure()
        rows = preview(structure, options=self.config_entry.options) if structure is not None else []
        offered_rooms = {row.key for row in rows if row.kind == "room"}
        offered_types = {row.key for row in rows if row.kind == "type"}
        if user_input is not None:
            stored = self._current_import()
            self._import_pending = {
                "rooms": sorted(set(user_input[CONF_ROOMS]) | (set(stored["rooms"]) - offered_rooms)),
                "types": sorted(set(user_input[CONF_TYPES]) | (set(stored["types"]) - offered_types)),
            }
            return await self.async_step_import_controls()
        shown = self._current_import()
        total = (
            sum(1 for control in structure.all_controls.values() if control.visualised) if structure is not None else 0
        )
        schema = probatio.Schema(
            {
                probatio.Required(CONF_ROOMS, default=sorted(set(shown["rooms"]) & offered_rooms)): _multi(
                    select_options(rows, "room")
                ),
                probatio.Required(CONF_TYPES, default=sorted(set(shown["types"]) & offered_types)): _multi(
                    select_options(rows, "type")
                ),
            }
        )
        return self.async_show_form(
            step_id="import",
            data_schema=schema,
            description_placeholders={
                "total": str(total),
                "imported": str(total - excluded_count(structure, self.config_entry.options))
                if structure is not None
                else "0",
            },
        )

    async def async_step_import_controls(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show page 2 of selective import (WP-B.26): the single controls inside what page 1 kept.

        The default ticks only stored controls this page offers: a control page 1
        newly excluded with its room, or one that left the structure, is not offered
        and would fail validation as a default — it is instead merged back verbatim
        on save, so excluding a room keeps the single-control exclusions inside it
        (re-including the room finds them still ticking) and submitting the page as
        shown never loses a stored decision (review round 2; proven by
        ``test_a_stored_control_survives_its_room_being_excluded_above_it``).

        Saving stores exactly the ``excluded`` key (B.4: a step saves only the keys
        it shows); when the owner excludes nothing the key disappears again, which
        is ``storage-layout.md`` §1's default "nothing excluded". The entry reloads
        through :class:`OptionsFlowWithReload`; the planning gate removes the
        excluded controls' entities and their emptied devices.
        """
        structure = self._structure()
        rows = preview(structure, options=self.config_entry.options) if structure is not None else []
        pending = self._pending_import()
        options = control_options(rows, pending)
        offered = {item["value"] for item in options}
        stored_controls = set(self._current_import()["controls"])
        if user_input is not None:
            excluded = {
                "rooms": sorted(pending["rooms"]),
                "types": sorted(pending["types"]),
                "controls": sorted(set(user_input[CONF_CONTROLS]) | (stored_controls - offered)),
            }
            merged = dict(self.config_entry.options)
            if any(excluded[part] for part in ("rooms", "types", "controls")):
                merged[CONF_EXCLUDED] = excluded
            else:
                merged.pop(CONF_EXCLUDED, None)
            return self.async_create_entry(data=merged)
        schema = probatio.Schema(
            {probatio.Required(CONF_CONTROLS, default=sorted(stored_controls & offered)): _multi(options)}
        )
        left = len(offered - stored_controls)
        return self.async_show_form(
            step_id="import_controls",
            data_schema=schema,
            description_placeholders={"offered": str(len(options)), "left": str(left)},
        )

    # ------------------------------------------------------------- WP-C.6: legacy compatibility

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

    def _visible_steps(self) -> list[str]:
        """Return the menu steps for this entry: every one but ``compat`` on a fresh entry."""
        if self._is_taken_over():
            return list(OPTION_STEPS)
        return [step for step in OPTION_STEPS if step != OPTION_STEP_COMPAT]

    def _structure(self) -> Structure | None:
        """Return the entry's live structure, or ``None`` while the entry is not loaded."""
        if self.config_entry.state is not ConfigEntryState.LOADED:
            return None
        runtime = getattr(self.config_entry, "runtime_data", None)
        structure: Structure | None = None if runtime is None else runtime.structure
        return structure

    def _current_import(self) -> Mapping[str, list[str]]:
        """Return the stored exclusion as the forms show it."""
        return stored_parts(self.config_entry.options)

    def _pending_import(self) -> Mapping[str, list[str]]:
        """Page one's answer while page two runs; the stored value if page one was skipped."""
        return self._current_import() if self._import_pending is None else self._import_pending

    def _current(self) -> dict[str, Any]:
        """Return every rendered option as the form shows it: the stored value, else its default."""
        options = self.config_entry.options
        return {key: options.get(key, default) for key, default in OPTION_DEFAULTS.items()}

    def _save(self, shown: Mapping[str, Any]) -> ConfigFlowResult:
        """Store the keys one step showed; every other stored option stays as it is."""
        return self.async_create_entry(data={**self.config_entry.options, **shown})
