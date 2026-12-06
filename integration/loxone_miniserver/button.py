"""The ``button`` platform: every press-only action (WP-B.15, ``docs/spec/entities/button.md``).

One entity class, :class:`LoxoneButtonEntity`, driven by descriptions that carry a
single ``press_cmd``: the library builder for the one command a press sends. The
rows (``button.md`` §1):

* ``Pushbutton`` — a top-level button, its main entity, press = ``pulse``; a
  **type-511** block is a scene and is excluded here (``scene.md`` §1, B.7), a
  **type-71** virtual input behaves exactly like a push button;
* an intercom **output** (a ``Pushbutton`` sub-control of an ``Intercom`` /
  ``IntercomV2``) — one button on the intercom's device, the output's own name,
  press = ``pulse`` on the **output's** uuid;
* the virtual rocker (``UpDownDigital``) — an ``Up`` and a ``Down`` button, press =
  ``PulseUp`` / ``PulseDown`` (``F#18``);
* the intercom ``Answer`` button — press = ``answer``, which stops the bell;
* new acknowledge/mute actions from documented commands: an ``Alarm``'s
  acknowledge (``quit``), a ``SmokeAlarm``'s ``mute`` and ``confirm`` (only when
  the block advertises it can raise an alarm), and a ``Ventilation``'s
  filter-change acknowledge (``ackFilterChange``, clearing the ``controlInfo``
  message ``fan.md`` §5 surfaces).

A button has **no state to read back** and invents none (``button.md`` §1): it
subscribes to nothing but the shared ``jLocked`` stream, so its availability is
the entry's connection alone. A press is sent through the one command path
(``commands.py``) and awaits the Miniserver's reply: ``Code 200`` proves nothing
(``foundation.md`` §4), a refusal raises a translated error, and a locked or
read-only control is refused before anything leaves the house (``foundation.md``
§5). ``PARALLEL_UPDATES`` follows ``foundation.md`` §3 (the platform sends
commands, so its presses are serialised).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, cast

from aioloxone import Command
from aioloxone.controls.climate import Ventilation
from aioloxone.controls.inputs import Pushbutton, PushbuttonKind, UpDownDigital, UpDownDirection
from aioloxone.controls.intercom import Intercom, IntercomV2
from aioloxone.controls.security import Alarm, SmokeAlarm, smoke_causes
from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.const import Platform

from . import platform_setup, unique_ids
from .commands import async_send, loxone_command
from .entity import LoxoneEntity, LoxoneEntityDescription
from .registry import ControlSchema

if TYPE_CHECKING:
    from collections.abc import Callable

    from aioloxone.structure import Control
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .runtime import LoxoneConfigEntry

#: commands are serialised per platform; the latency is the accepted cost (``foundation.md`` §3, owner decision O2).
PARALLEL_UPDATES = 1

#: The static detail naming the alarms a smoke-detector block can raise (``button.md`` §2).
_AVAILABLE_ALARMS: Final = "availableAlarms"


# -------------------------------------------------------------------- predicates


def _is_scene(control: Control, _parent: Control | None) -> bool:
    """Exclude a ``Pushbutton`` whose ``details.type`` is 511: a scene, not a button (``button.md`` §2)."""
    return cast("Pushbutton", control).kind is PushbuttonKind.SCENE


def _under_intercom(_control: Control, parent: Control | None) -> bool:
    """Match a ``Pushbutton`` sub-control whose parent is an intercom (``button.md`` §1) [D]."""
    return parent is not None and parent.type in {Intercom.loxone_type, IntercomV2.loxone_type}


def _alarm_needs_no_code(control: Control) -> bool:
    """Create the acknowledge only for an alarm a plain ``quit`` can reach (``button.md`` §2).

    A secured ``Alarm`` refuses every plain command for a visualisation password
    the library's ``is_secured`` flag names; a button has no code prompt, so its
    ``quit`` is only offered where the password is not required. Whether ``quit``
    can also clear a **secured** block (with or without a code first) is an open
    question the Structure File does not settle — reported, not guessed.
    """
    return not cast("Alarm", control).requires_code()


def smoke_alarm_advertises_handling(control: Control) -> bool:
    """Whether a detector block advertises it can raise an alarm, so mute/confirm are offered.

    ``details.availableAlarms`` carries the same bitmask as the live ``alarmCause``
    (``button.md`` §2); it is decoded through the library's ``smoke_causes``, the
    same reading the binary-sensor platform uses, never a second bit table. A
    detail that names no known capability claims nothing and builds no button.
    [I] whether the mask gates mute/confirm **per command** rather than as a
    whole — it is read here as "this block raises alarms at all" → ``LC-B.15-1``.
    """
    return bool(smoke_causes(control.details.get(_AVAILABLE_ALARMS)))


# ----------------------------------------------------------------------- writes
# Every press sends the library's documented word, never a hand-built string.


def pushbutton_press(control: Control) -> str:
    """``pulse`` — "impulse on the output" [D Structure File v17 p. 110] (a plain tap, never a held ``on``)."""
    return cast("Pushbutton", control).command_pulse()


def rocker_up_press(control: Control) -> str:
    """``PulseUp`` — the one-shot impulse on the up/right output [D Structure File v17 p. 134-135]."""
    return cast("UpDownDigital", control).command_pulse(UpDownDirection.UP)


def rocker_down_press(control: Control) -> str:
    """``PulseDown`` — the one-shot impulse on the down/left output [D Structure File v17 p. 134-135]."""
    return cast("UpDownDigital", control).command_pulse(UpDownDirection.DOWN)


def answer_press(control: Control) -> str:
    """``answer`` — stops the bell [D Structure File v17 p. 81/83]; the word is identical on both generations."""
    return cast("Intercom | IntercomV2", control).answer_command()


def alarm_ack_press(control: Control) -> str:
    """``quit`` — acknowledges an active alarm, never arms or disarms [D ``button.md`` §2; ``Alarm.acknowledge``]."""
    return cast("Alarm", control).acknowledge()


def smoke_mute_press(control: Control) -> str:
    """``mute`` — silences the siren [D Structure File v17 p. 120-122]; it never claims the alarm is over."""
    return cast("SmokeAlarm", control).mute_command()


def smoke_confirm_press(control: Control) -> str:
    """``confirm`` — acknowledges the alarm [D Structure File v17 p. 120-122; ``SmokeAlarm.confirm_command``]."""
    return cast("SmokeAlarm", control).confirm_command()


def filter_change_press(control: Control) -> str:
    """``ackFilterChange`` — clears the block's ``controlInfo`` message [D Structure File v17 p. 141]."""
    return cast("Ventilation", control).command_ack_filter_change()


# --------------------------------------------------------------------- unique ids


def _suffixed(suffix: str) -> Callable[[Control], str]:
    """Build a frozen ``<uuidAction><suffix>`` id (``storage-layout.md`` §3)."""

    def build(control: Control) -> str:
        return unique_ids.suffixed(control.uuid_action, suffix)

    return build


def _new_id(suffix: str, control_type: str) -> Callable[[Control], str]:
    """Build a registered new id ``<uuidAction><suffix>`` for ``control_type`` (``storage-layout.md`` §3 New ids)."""

    def build(control: Control) -> str:
        return unique_ids.new_id(control.uuid_action, suffix, control_type)

    return build


# ---------------------------------------------------------------------- entities


def _no_command(_control: Control) -> str:
    """Default ``press_cmd``: a row without a command is a defect, never a silent no-op."""
    msg = "a button row without a command"
    raise NotImplementedError(msg)


@dataclass(frozen=True, kw_only=True)
class LoxoneButtonDescription(LoxoneEntityDescription, ButtonEntityDescription):
    """A Loxone button: the one library builder its press runs.

    Attributes:
        press_cmd: The action segment a press sends, built by the library from the
            control (may refuse by raising, e.g. an argument a control cannot take).
    """

    press_cmd: Callable[[Control], str] = _no_command
    writes: bool = True


class LoxoneButtonEntity(LoxoneEntity, ButtonEntity):
    """One momentary action; it reports no state and assumes none (``button.md`` §1, §6)."""

    entity_description: LoxoneButtonDescription

    @loxone_command
    async def async_press(self) -> None:
        """Send the row's command to the control's action uuid and await its reply."""
        await async_send(
            self,
            Command(uuid=self.control.uuid_action, action=self.entity_description.press_cmd(self.control)),
        )


# -------------------------------------------------------------------------- rows


SCHEMAS: tuple[ControlSchema, ...] = (
    ControlSchema(
        control_types=frozenset({Pushbutton.loxone_type}),
        platform=Platform.BUTTON,
        entity_cls=LoxoneButtonEntity,
        description=LoxoneButtonDescription(
            key="pushbutton",
            primary=True,
            press_cmd=pushbutton_press,
        ),
        # a type-511 pushbutton is supported — as a scene (B.7) — so it is excluded, not unmatched.
        exclude=_is_scene,
    ),
    ControlSchema(
        control_types=frozenset({Pushbutton.loxone_type}),
        platform=Platform.BUTTON,
        entity_cls=LoxoneButtonEntity,
        description=LoxoneButtonDescription(
            key="intercom_output",
            primary=True,
            press_cmd=pushbutton_press,
        ),
        sub_controls=True,
        parent_predicate=_under_intercom,
    ),
    ControlSchema(
        control_types=frozenset({UpDownDigital.loxone_type}),
        platform=Platform.BUTTON,
        entity_cls=LoxoneButtonEntity,
        description=LoxoneButtonDescription(
            key="rocker_up",
            translation_key="up",
            unique_id_fn=_suffixed("/up"),
            press_cmd=rocker_up_press,
        ),
    ),
    ControlSchema(
        control_types=frozenset({UpDownDigital.loxone_type}),
        platform=Platform.BUTTON,
        entity_cls=LoxoneButtonEntity,
        description=LoxoneButtonDescription(
            key="rocker_down",
            translation_key="down",
            unique_id_fn=_suffixed("/down"),
            press_cmd=rocker_down_press,
        ),
    ),
    ControlSchema(
        control_types=frozenset({Intercom.loxone_type, IntercomV2.loxone_type}),
        platform=Platform.BUTTON,
        entity_cls=LoxoneButtonEntity,
        description=LoxoneButtonDescription(
            key="answer",
            translation_key="answer",
            unique_id_fn=_suffixed("/answer"),
            press_cmd=answer_press,
        ),
    ),
    ControlSchema(
        control_types=frozenset({Alarm.loxone_type}),
        platform=Platform.BUTTON,
        entity_cls=LoxoneButtonEntity,
        description=LoxoneButtonDescription(
            key="acknowledge_alarm",
            translation_key="acknowledge_alarm",
            unique_id_fn=_new_id("/quit", Alarm.loxone_type),
            press_cmd=alarm_ack_press,
        ),
        predicate=_alarm_needs_no_code,
    ),
    ControlSchema(
        control_types=frozenset({SmokeAlarm.loxone_type}),
        platform=Platform.BUTTON,
        entity_cls=LoxoneButtonEntity,
        description=LoxoneButtonDescription(
            key="mute_smoke_alarm",
            translation_key="mute_smoke_alarm",
            unique_id_fn=_new_id("/mute", SmokeAlarm.loxone_type),
            press_cmd=smoke_mute_press,
        ),
        predicate=smoke_alarm_advertises_handling,
    ),
    ControlSchema(
        control_types=frozenset({SmokeAlarm.loxone_type}),
        platform=Platform.BUTTON,
        entity_cls=LoxoneButtonEntity,
        description=LoxoneButtonDescription(
            key="confirm_smoke_alarm",
            translation_key="confirm_smoke_alarm",
            unique_id_fn=_new_id("/confirm", SmokeAlarm.loxone_type),
            press_cmd=smoke_confirm_press,
        ),
        predicate=smoke_alarm_advertises_handling,
    ),
    ControlSchema(
        control_types=frozenset({Ventilation.loxone_type}),
        platform=Platform.BUTTON,
        entity_cls=LoxoneButtonEntity,
        description=LoxoneButtonDescription(
            key="acknowledge_filter",
            translation_key="acknowledge_filter",
            unique_id_fn=_new_id("/ack-filter-change", Ventilation.loxone_type),
            press_cmd=filter_change_press,
        ),
    ),
)
# A writable button row must name its builder (minor m9), checked at table build.
assert all(  # noqa: S101 - a table-build invariant, cheap and loud
    not d.writes or d.press_cmd is not _no_command
    for row in SCHEMAS
    if isinstance(d := row.description, LoxoneButtonDescription)
), "a writable button row without a command builder"


async def async_setup_entry(
    hass: HomeAssistant, entry: LoxoneConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Build this platform's entities from the registry."""
    await platform_setup.async_setup_platform(hass, entry, async_add_entities, Platform.BUTTON)
