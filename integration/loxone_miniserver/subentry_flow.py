"""Config subentry flows of a Miniserver entry (extension point WP-B.4; value link WP-B.27).

A Miniserver is one config entry; subentries are for things that hang off it.
:class:`ValueLinkSubentryFlow` adds the ``value_link`` type (D17 default:
**one config subentry per link**, not one options entry holding a list: a subentry
has its own identity, its own reconfigure button on the integration page, and Home
Assistant removes the entities tagged with it when it is removed — see
``docs/decisions/B.27-value-links.md``). Nothing else edits ``config_flow.py`` for
it: the flow handler only delegates to
:func:`async_get_supported_subentry_types`.

A link is picked in three steps — the source entity, the target virtual input, the
transform — and both the create path and the reconfigure path walk them, so a
reconfigure shows the same form with the stored link filled in.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

import probatio
from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    ConfigEntry,
    ConfigEntryState,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from . import value_links
from .features import Feature
from .value_links import (
    CONF_MIN_INTERVAL,
    CONF_OFFSET,
    CONF_SCALE,
    CONF_SOURCE_ATTRIBUTE,
    CONF_SOURCE_ENTITY,
    CONF_TARGET_UUID,
    DEFAULT_MIN_INTERVAL,
    DEFAULT_OFFSET,
    DEFAULT_SCALE,
    KIND_BY_TYPE,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from aioloxone.structure import Control

#: Bounds of the minimum interval between two sends of one link, in seconds.
MIN_INTERVAL_MIN: Final = 0
MIN_INTERVAL_MAX: Final = 3600

_SOURCE_SELECTOR = EntitySelector(EntitySelectorConfig(multiple=False))
_ATTRIBUTE_SELECTOR = TextSelector()
_INTERVAL_SELECTOR = NumberSelector(
    NumberSelectorConfig(
        min=MIN_INTERVAL_MIN, max=MIN_INTERVAL_MAX, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="s"
    )
)
#: ``step="any"``: a scale of 0.5 or a shift of -1.8 is a legitimate transform, and a
#: selector step would refuse one the Loxone block accepts.
_FACTOR_SELECTOR = NumberSelector(NumberSelectorConfig(step="any", mode=NumberSelectorMode.BOX))


def async_get_supported_subentry_types(config_entry: ConfigEntry) -> dict[str, type[ConfigSubentryFlow]]:
    """Return the subentry types an entry supports: a value link, once the entry is loaded.

    A link is chosen out of the structure the Miniserver reported, so an entry that
    is not loaded has nothing to offer — and its entities cannot be created either.
    """
    if config_entry.state is not ConfigEntryState.LOADED:
        return {}
    return {value_links.SUBENTRY_TYPE: ValueLinkSubentryFlow}


class ValueLinkSubentryFlow(ConfigSubentryFlow):
    """Add or reconfigure one value link: a source entity, a virtual input, a transform."""

    def __init__(self) -> None:
        """Start with nothing chosen; the steps fill these in order."""
        self._source = ""
        self._attribute: str | None = None
        self._target_uuid = ""
        self._scale = DEFAULT_SCALE
        self._offset = DEFAULT_OFFSET
        self._min_interval = DEFAULT_MIN_INTERVAL

    # ---------------------------------------------------------------------- steps

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Which Home Assistant entity the value comes from, and which attribute of it."""
        if user_input is not None:
            self._source = str(user_input[CONF_SOURCE_ENTITY])
            attribute = user_input.get(CONF_SOURCE_ATTRIBUTE)
            self._attribute = attribute if isinstance(attribute, str) and attribute.strip() else None
            return await self.async_step_target()
        return self._show_source()

    async def async_step_target(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Which virtual input of this Miniserver the value goes to."""
        if user_input is not None:
            uuid = str(user_input[CONF_TARGET_UUID])
            if self._target_control(uuid) is None:
                # The picker was rendered a moment ago and the Miniserver has
                # spoken since: a control that went read-only, locked or out of
                # the structure is refused here, not stored as a dead link.
                return self.async_abort(reason="value_link_target_unavailable")
            self._target_uuid = uuid
            return await self.async_step_transform()
        if not self._candidates():
            return self.async_abort(reason="value_link_no_targets")
        return self._show_target()

    async def async_step_transform(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """How the value is reshaped on the way, and how often the link may send."""
        if user_input is not None:
            self._min_interval = float(user_input[CONF_MIN_INTERVAL])
            if self._kind == "numeric":
                self._scale = float(user_input[CONF_SCALE])
                self._offset = float(user_input[CONF_OFFSET])
            return self._finish()
        return self._show_transform()

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Edit an existing link: the same three steps, filled in with what is stored."""
        if user_input is not None:  # pragma: no cover - the step only hands over to ``user``
            return await self.async_step_user(user_input)
        self._load_stored()
        return self._show_source()

    # ---------------------------------------------------------------------- helpers

    @property
    def _kind(self) -> str:
        """The transform kind the chosen target implies (``KIND_BY_TYPE``, never a guess)."""
        control = self._target_control(self._target_uuid)
        return KIND_BY_TYPE[control.type] if control is not None else "text"

    def _candidates(self) -> list[Control]:
        """Return the controls this link could target right now, in the order the picker shows them."""
        entry = self._get_entry()
        if entry.state is not ConfigEntryState.LOADED:  # pragma: no cover - the type is not offered then
            return []
        return value_links.eligible_targets(entry.runtime_data.structure, entry.runtime_data.session.snapshot())

    def _target_control(self, uuid: str) -> Control | None:
        """Return the control ``uuid``, when it is *still* a link target of this Miniserver.

        The same eligibility the picker was built from, asked again at submit:
        ``SelectSelector`` only ever lets the owner answer with a uuid from the
        rendered list, so a control that left that list in the meantime (locked
        by logic, marked read-only, removed from the structure) can only be
        caught here.
        """
        return next((control for control in self._candidates() if control.uuid_action == uuid), None)

    def _load_stored(self) -> None:
        """Fill the choices from the subentry being reconfigured."""
        data = self._get_reconfigure_subentry().data
        self._source = str(data.get(CONF_SOURCE_ENTITY, ""))
        attribute = data.get(CONF_SOURCE_ATTRIBUTE)
        self._attribute = attribute if isinstance(attribute, str) and attribute else None
        self._target_uuid = str(data.get(CONF_TARGET_UUID, ""))
        self._scale = _stored(data, CONF_SCALE, DEFAULT_SCALE)
        self._offset = _stored(data, CONF_OFFSET, DEFAULT_OFFSET)
        self._min_interval = _stored(data, CONF_MIN_INTERVAL, DEFAULT_MIN_INTERVAL, MIN_INTERVAL_MIN)

    # ---------------------------------------------------------------------- forms

    def _show_source(self) -> SubentryFlowResult:
        """Show the source form: one entity of this Home Assistant, and optionally one of its attributes."""
        return self.async_show_form(
            step_id="user",
            data_schema=probatio.Schema(
                {
                    # Both defaults are text: a selector validates whatever the
                    # step ends up with, and ``None`` is not text — Home Assistant
                    # would refuse the whole submit rather than show an empty field.
                    probatio.Required(CONF_SOURCE_ENTITY, default=self._source): _SOURCE_SELECTOR,
                    probatio.Optional(CONF_SOURCE_ATTRIBUTE, default=self._attribute or ""): _ATTRIBUTE_SELECTOR,
                }
            ),
        )

    def _show_target(self) -> SubentryFlowResult:
        """Show the target form: one virtual input, named with its room so a room shows as a block.

        Home Assistant 2026.11 gives ``SelectSelector`` no option groups
        (``SelectOptionDict`` is ``value`` and ``label`` only), so the room rides in
        the label and the list is ordered room by room instead of grouped by one.
        """
        return self.async_show_form(
            step_id="target",
            data_schema=probatio.Schema(
                {
                    probatio.Required(CONF_TARGET_UUID, default=self._target_uuid): SelectSelector(
                        SelectSelectorConfig(
                            options=[_target_option(control) for control in self._picker_order()],
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            ),
        )

    def _show_transform(self) -> SubentryFlowResult:
        """Show the transform form: the fields that apply to the chosen target, and the send interval.

        A numeric target is the only one with a scale and an offset; a boolean or
        text target gets the interval alone. The kind is not a form field, so this
        builds the smaller form rather than showing fields a ``visible`` condition
        would hide — a ``visible`` condition compares values inside one form
        (``homeassistant/data_entry_flow``), and there is no field to compare here.
        """
        fields = (
            {
                probatio.Required(CONF_SCALE, default=self._scale): _FACTOR_SELECTOR,
                probatio.Required(CONF_OFFSET, default=self._offset): _FACTOR_SELECTOR,
            }
            if self._kind == "numeric"
            else {}
        )
        return self.async_show_form(
            step_id="transform",
            data_schema=probatio.Schema(
                {**fields, probatio.Required(CONF_MIN_INTERVAL, default=self._min_interval): _INTERVAL_SELECTOR}
            ),
        )

    def _picker_order(self) -> list[Control]:
        """Return the eligible controls ordered room by room, a control without a room last."""
        return sorted(self._candidates(), key=lambda control: (control.room is None, _room_name(control), control.name))

    def _finish(self) -> SubentryFlowResult:
        """Store the link: a new subentry, or the reconfigured one."""
        control = self._target_control(self._target_uuid)
        if control is None:  # locked or gone since the target step checked — the form sat open
            return self.async_abort(reason="value_link_target_unavailable")
        data: dict[str, Any] = {
            CONF_SOURCE_ENTITY: self._source,
            CONF_TARGET_UUID: control.uuid_action,
            CONF_MIN_INTERVAL: self._min_interval,
        }
        if self._attribute is not None:
            data[CONF_SOURCE_ATTRIBUTE] = self._attribute
        if self._kind == "numeric":
            data[CONF_SCALE] = self._scale
            data[CONF_OFFSET] = self._offset
        title = f"{self._source} → {control.name}"
        if self.source == SOURCE_RECONFIGURE:
            return self.async_update_and_abort(
                self._get_entry(), self._get_reconfigure_subentry(), title=title, data=data
            )
        return self.async_create_entry(title=title, data=data)


def _target_option(control: Control) -> SelectOptionDict:
    """Return the picker entry of one control: its name, with its room beside it when it has one."""
    room = _room_name(control)
    return SelectOptionDict(value=control.uuid_action, label=f"{control.name} ({room})" if room else control.name)


def _room_name(control: Control) -> str:
    """Return the control's room name; empty when it has no room."""
    return control.room.name if control.room is not None else ""


def _stored(data: Mapping[str, Any], key: str, default: float, minimum: float | None = None) -> float:
    """Return a stored number, or the default when it is missing or unusable.

    "Unusable" is what the owner could not have chosen in the first place: text,
    a flag, or — for the interval — a number below the form's own minimum, which
    its selector would refuse to submit back.
    """
    value = data.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int | float):
        return default
    number = float(value)
    return default if minimum is not None and number < minimum else number


#: The value-link subentry type joins the config flow (``features.py``).
FEATURE: Final = Feature(subentry_types=async_get_supported_subentry_types)
