"""The ``select`` platform (WP-B.17, ``docs/spec/entities/select.md``).

One entity class, :class:`LoxoneSelectEntity`, driven by descriptions that carry
three functions: ``options_fn`` (the list), ``current_fn`` (the read) and
``select_cmd`` (the library builder for a write; ``None`` is a row that shows a
list and refuses a choice). The rows (``select.md`` §1):

* ``Radio`` - the block's own output names, ordered by output id, with the block's
  own ``allOff`` text first when it carries one; a named output sends its bare id,
  "all off" sends ``reset`` (``select.md`` §2);
* a Jalousie's sun automation - ``off`` / ``auto`` / ``shade``, where ``shade`` is
  a one-shot action and never the option that is shown (``select.md`` §3);
* ``LightsceneRGB`` with a scene list - the scene names, **read-only** until
  ``LC-R.5a-6`` / ``F#22`` confirms the write path (``select.md`` §4).

Nothing here reads the protocol: the option list, the decoders and every command
word are the library's (``aioloxone.controls``). A write is addressed to the
**control** and goes through the one command path (``commands.py``), and the
option shown is what the Miniserver reported, never what was just asked for
(``select.md`` §2/§3, ``foundation.md`` §3). ``PARALLEL_UPDATES`` follows
``foundation.md`` §3.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, cast

from aioloxone import Command
from aioloxone.controls.inputs import Radio
from aioloxone.controls.lighting import LightsceneRGB, lightscene_active_scene_option
from aioloxone.controls.shading import (
    AUTO_ACTIVE_STATE,
    AUTO_STATE_FALLBACK,
    Jalousie,
    JalousieAutoMode,
    jalousie_auto_command,
    jalousie_auto_mode,
)
from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.const import EntityCategory, Platform
from homeassistant.exceptions import ServiceValidationError

from . import platform_setup, unique_ids
from .commands import async_send, loxone_command
from .const import DOMAIN
from .entity import LoxoneEntity, LoxoneEntityDescription
from .registry import ControlSchema

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

    from aioloxone.structure import Control
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .entity import RawValue
    from .runtime import LoxoneConfigEntry

_LOGGER = logging.getLogger(__name__)

#: commands are serialised per platform; the latency is the accepted cost (``foundation.md`` §3, owner decision O2).
PARALLEL_UPDATES = 1

#: The sun-automation options (``select.md`` §3): lowercase internal keys, the shown text is the translation.
OPTION_OFF: Final = "off"
OPTION_AUTO: Final = "auto"
OPTION_SHADE: Final = "shade"

#: The registry translation key of the sun-automation select (the B.17
#: description key). It names the one select whose stored option values were
#: renamed, so the takeover scanner (``takeover/scanner.py``) judges only
#: entities carrying it: a taken-over radio's ``Off`` is the owner's own word.
SUN_AUTOMATION_TRANSLATION_KEY: Final = "sun_automation"

#: The one-shot ``shade`` is an action rendered as an option because a select has no action vocabulary.
_SUN_AUTOMATION_OPTIONS: Final = (OPTION_OFF, OPTION_AUTO, OPTION_SHADE)

#: The reported auto modes as option keys. ``Shade`` is absent on purpose: the
#: one-shot has no reported state and is therefore never the current option (§3).
_SUN_AUTOMATION_MODES: Final[Mapping[JalousieAutoMode, str]] = {
    JalousieAutoMode.OFF: OPTION_OFF,
    JalousieAutoMode.AUTO: OPTION_AUTO,
}

_ACTIVE_OUTPUT: Final = "activeOutput"
_ACTIVE_SCENE: Final = "activeScene"

#: How Home Assistant is told a repeated name apart (``select.md`` §2); Loxone has no such rule.
_DUPLICATE_SUFFIX: Final = " ({})"


def dedupe_labels(labels: Iterable[str]) -> tuple[str, ...]:
    """Return ``labels`` with unique entries, the first occurrence kept as it is (``select.md`` §2).

    Home Assistant requires option labels to be unique, Loxone does not: a name
    the block carries twice would stop the entity from being created at all. The
    first occurrence keeps the block's own text and every later one carries the
    next free `` (2)``, `` (3)``; the counter keeps climbing while the label is
    already used or is another entry's own text, so even a block whose own
    output is literally named ``Stand (2)`` keeps that text and ends up with one
    distinct label per output - labels must be
    unique for real, because ``select_option`` is addressed by label and maps
    back to the output by it (whether scene lists repeat a name is
    ``LC-R.5a-11``).
    """
    names = tuple(labels)
    #: every text the block itself carries: a suffix never takes a name a later
    #: entry already owns, so that entry still shows its own text.
    taken = set(names)
    used: set[str] = set()
    unique: list[str] = []
    for label in names:
        candidate = label
        number = 1
        while candidate in used or (candidate != label and candidate in taken):
            number += 1
            candidate = f"{label}{_DUPLICATE_SUFFIX.format(number)}"
        used.add(candidate)
        unique.append(candidate)
    return tuple(unique)


@dataclass(frozen=True, slots=True)
class RadioChoice:
    """One selectable Radio entry: the id to send and the label to show.

    Attributes:
        number: The output id; ``0`` is the block's own "all off" choice.
        label: The display text - the block's own name for the output, suffixed only where a name repeats.
    """

    number: int
    label: str


# ----------------------------------------------------------------- the radio


def radio_choices(control: Control) -> tuple[RadioChoice, ...]:
    """Return the block's list in the library's order, with display labels made unique.

    ``Radio.options`` already spells out the rules: the "all off" entry (id ``0``)
    appears **only** when ``allOff`` carries a non-empty name - an empty one means
    the choice does not exist and no fallback label is invented - and the output
    ids follow ascending, gaps included [D Structure File v17 p. 112-113].
    """
    options = cast("Radio", control).options
    return tuple(
        RadioChoice(option.number, label)
        for option, label in zip(options, dedupe_labels(option.label for option in options), strict=True)
    )


def radio_labels(control: Control) -> tuple[str, ...]:
    """Return the Radio's option list as Home Assistant sees it (``select.md`` §2)."""
    return tuple(choice.label for choice in radio_choices(control))


def radio_is_selectable(control: Control) -> bool:
    """Match a block with something to select; an empty list is no entity (``select.md`` §2).

    Home Assistant refuses a select with zero options, so such a block is skipped
    with one debug line naming it - never an empty dropdown.
    """
    if radio_labels(control):
        return True
    _LOGGER.debug("%s (%s): the radio block offers no output, so it gets no select", control.name, control.uuid_action)
    return False


def radio_current(control: Control, values: Mapping[str, RawValue]) -> str | None:
    """``activeOutput`` as the option it names; ``0`` is "all off", or unknown when that choice is missing.

    ``0`` is never read as "the first option", and an id the block does not list
    is no option either - both stay unknown (``select.md`` §2).
    """
    number = cast("Radio", control).decode(_ACTIVE_OUTPUT, values.get(_ACTIVE_OUTPUT))
    if number is None:
        return None
    return next((choice.label for choice in radio_choices(control) if choice.number == number), None)


def radio_select_command(control: Control, option: str) -> str:
    """Return the command for a chosen option: the bare output id, or ``reset`` for "all off" (``select.md`` §2).

    The display label maps back to the block's own id by position, so a name the
    installer used twice still selects the output it stands for. A label the block
    does not offer is refused before anything is sent; an id the block lacks is
    the library's ``LoxoneArgumentError``, translated to
    ``command_argument_invalid`` on the way out [D Structure File v17 p. 112-113:
    ``0`` cannot be selected directly, only via ``reset``].
    """
    labels = radio_labels(control)
    if option not in labels:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="option_not_available",
            translation_placeholders={"option": option},
        )
    return cast("Radio", control).command_select(radio_choices(control)[labels.index(option)].number)


# ----------------------------------------------------------- sun automation


#: The two state names a Jalousie can carry the automation marker under; **which**
#: of them the control uses is decided by ``Jalousie.auto_state_uuid``, never here.
_SUN_AUTOMATION_STATES: Final = (AUTO_ACTIVE_STATE, AUTO_STATE_FALLBACK)


def sun_automation_marker(control: Control) -> str | None:
    """Name the state this control's marker arrives through, as the library resolved it; ``None`` when it has none.

    ``Jalousie.auto_state_uuid`` owns the precedence: ``autoActive`` is the only
    marker with a document line [D Structure File v17 p. 87-90], ``autoState`` a
    field-delivery spelling (``LC-A.10-1``). The name is found by matching that
    resolved uuid, so the platform never re-derives the choice and a control
    advertising no marker names no state. The control's ``mode`` state is never
    named here: the library does not decode it and reading it as off/auto is
    the fiction ``select.md`` §3 rules out.
    """
    jalousie = cast("Jalousie", control)
    marker_uuid = jalousie.auto_state_uuid
    if marker_uuid is None:
        return None
    return next(name for name in _SUN_AUTOMATION_STATES if jalousie.states.get(name) == marker_uuid)


def sun_automation_has_marker(control: Control) -> bool:
    """Match a Jalousie that advertises an automation marker; without one there is nothing to show (§3)."""
    return cast("Jalousie", control).auto_state_uuid is not None


def sun_automation_options(_control: Control) -> tuple[str, ...]:
    """Exactly ``off``, ``auto``, ``shade``, in that order (``select.md`` §3)."""
    return _SUN_AUTOMATION_OPTIONS


def sun_automation_current(control: Control, values: Mapping[str, RawValue]) -> str | None:
    """Return the reported marker through ``jalousie_auto_mode``; unknown until the control reported it.

    The option follows **only** what the control reports: the one-shot ``shade``
    has no reported state, so it is never returned here and a dropdown keeps
    showing the real ``off``/``auto`` value after a shade command (§3).
    """
    marker = sun_automation_marker(control)
    raw = None if marker is None else values.get(marker)
    if raw is None:
        return None
    return _SUN_AUTOMATION_MODES.get(jalousie_auto_mode(raw))


def sun_automation_command(_control: Control, option: str) -> str:
    """``NoAuto`` / ``auto`` / ``shade``, from the one builder the cover's actions use (§3)."""
    command = jalousie_auto_command(option)
    if command is None:  # only an empty mode answers None, and the option list carries none
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="option_not_available",
            translation_placeholders={"option": option},
        )
    return command


# --------------------------------------------------------------- scene list


def scene_has_list(control: Control) -> bool:
    """Match a scene light whose details carry a scene list (``select.md`` §1/§4)."""
    return bool(cast("LightsceneRGB", control).scene_options()[1])


def scene_labels(control: Control) -> tuple[str, ...]:
    """Return the block's scene names in the order the block lists them, duplicates suffixed (§4)."""
    return dedupe_labels(cast("LightsceneRGB", control).scene_options()[1])


def scene_current(control: Control, values: Mapping[str, RawValue]) -> str | None:
    """Return the reported active scene as the option that shows it; unknown when the list names none.

    The library resolves the reported number to its entry (:func:`lightscene_active_scene_option`
    picks the label **by position**), and it is handed the unique display labels, so a list
    that repeats a name shows the repeated entry as ``Evening (2)`` and not as the first
    entry carrying the name. An active scene the list does not name invents nothing (§4).
    Which entry the reported number points at is itself inferred: whether the numbers are
    0- or 1-based is open (`LC-R.5a-6`), so the shown entry is tagged [I], not [D].
    """
    lightscene = cast("LightsceneRGB", control)
    numbers, names = lightscene.scene_options()
    return lightscene_active_scene_option(
        lightscene.decode(_ACTIVE_SCENE, values.get(_ACTIVE_SCENE)), numbers, dedupe_labels(names)
    )


# ------------------------------------------------------------------ entities


def _no_options(_control: Control) -> tuple[str, ...]:
    """Default ``options_fn``: no list, so a row without one builds nothing."""
    return ()


def _unknown(_control: Control, _values: Mapping[str, RawValue]) -> str | None:
    """Default ``current_fn``: no information."""
    return None


@dataclass(frozen=True, kw_only=True)
class LoxoneSelectDescription(LoxoneEntityDescription, SelectEntityDescription):
    """A Loxone dropdown: its list, its read and its write builder.

    Attributes:
        options_fn: The option labels to show, in order, unique.
        current_fn: The current option, or ``None`` (unknown) while the Miniserver
            has not reported what it is.
        select_cmd: The action segment for a chosen option (may refuse by
            raising); ``None`` is a **read-only** row - a choice is refused with a
            translated error and nothing is ever sent (``select.md`` §4).
    """

    options_fn: Callable[[Control], tuple[str, ...]] = _no_options
    current_fn: Callable[[Control, Mapping[str, RawValue]], str | None] = _unknown
    select_cmd: Callable[[Control, str], str] | None = None


class LoxoneSelectEntity(LoxoneEntity, SelectEntity):
    """One dropdown; what it shows is what the Miniserver reported (``select.md`` §2-§4)."""

    entity_description: LoxoneSelectDescription

    @property
    def options(self) -> list[str]:
        """The block's own list, read from the control this entity belongs to."""
        return list(self.entity_description.options_fn(self.control))

    @property
    def current_option(self) -> str | None:
        """What the Miniserver last reported; ``None`` (unknown) before that, and after a command."""
        return self.entity_description.current_fn(self.control, self.values)

    @loxone_command
    async def async_select_option(self, option: str) -> None:
        """Send the row's builder at the control address; a read-only row refuses and sends nothing.

        The refusal is the whole story of the scene list until ``LC-R.5a-6`` /
        ``F#22`` confirms the write path (``select.md`` §4): the options are
        shown, choosing one says so plainly instead of a silent no-op.
        """
        if self.entity_description.select_cmd is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="scene_selection_read_only",
                translation_placeholders={"control": self.control.name},
            )
        await self._send(self.entity_description.select_cmd(self.control, option))

    async def _send(self, action: str) -> None:
        """One command through the one command path (``foundation.md`` §4)."""
        await async_send(self, Command(uuid=self.control.uuid_action, action=action))


# --------------------------------------------------------------------- rows


def _sun_automation_id(control: Control) -> str:
    """``<uuidAction>/sun-auto`` (``storage-layout.md`` §3, frozen)."""
    return unique_ids.suffixed(control.uuid_action, "/sun-auto")


def _scene_id(control: Control) -> str:
    """``<uuidAction>/scene`` (``storage-layout.md`` §3, frozen)."""
    return unique_ids.suffixed(control.uuid_action, "/scene")


SCHEMAS: tuple[ControlSchema, ...] = (
    ControlSchema(
        control_types=frozenset({Radio.loxone_type}),
        platform=Platform.SELECT,
        description=LoxoneSelectDescription(
            key="radio",
            state_keys=(_ACTIVE_OUTPUT,),
            unique_id_fn=unique_ids.primary,
            primary=True,
            options_fn=radio_labels,
            current_fn=radio_current,
            select_cmd=radio_select_command,
            writes=True,
        ),
        entity_cls=LoxoneSelectEntity,
        predicate=radio_is_selectable,
    ),
    ControlSchema(
        control_types=frozenset({Jalousie.loxone_type}),
        platform=Platform.SELECT,
        description=LoxoneSelectDescription(
            key="sun_automation",
            translation_key=SUN_AUTOMATION_TRANSLATION_KEY,
            entity_category=EntityCategory.CONFIG,
            # The entity base subscribes to whichever of the two names the control advertises.
            state_keys=_SUN_AUTOMATION_STATES,
            unique_id_fn=_sun_automation_id,
            options_fn=sun_automation_options,
            current_fn=sun_automation_current,
            select_cmd=sun_automation_command,
            writes=True,
        ),
        entity_cls=LoxoneSelectEntity,
        predicate=sun_automation_has_marker,
    ),
    ControlSchema(
        control_types=frozenset({LightsceneRGB.loxone_type}),
        platform=Platform.SELECT,
        description=LoxoneSelectDescription(
            key="scene",
            translation_key="scene",
            entity_category=EntityCategory.CONFIG,
            state_keys=(_ACTIVE_SCENE,),
            unique_id_fn=_scene_id,
            options_fn=scene_labels,
            current_fn=scene_current,
            select_cmd=None,  # read-only until LC-R.5a-6 / F#22 confirms the write path (``select.md`` §4)
            writes=False,
        ),
        entity_cls=LoxoneSelectEntity,
        predicate=scene_has_list,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: LoxoneConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Build this platform's entities from the registry."""
    await platform_setup.async_setup_platform(hass, entry, async_add_entities, Platform.SELECT)
