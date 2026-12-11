"""The ``switch`` platform (WP-B.14, ``docs/spec/entities/switch.md``).

One entity class, :class:`LoxoneSwitchEntity`, driven by descriptions that carry
three functions: ``is_on_fn`` (the read), ``turn_on_cmd`` and ``turn_off_cmd``
(the library builder for each write). The rows (``switch.md`` §1):

* ``Switch`` - ``active``; ``on`` / ``off``;
* ``TimedSwitch`` - the countdown alone decides; turn-on per ``isStairwayLs``
  (:func:`timed_switch_turn_on`), turn-off ``off``; remaining and total are
  attributes (the countdown pair rides the diagnostics row, M4, WP P.23b);
* mute, comfort override, presence detection and presence simulation - the
  four rows whose platform ships in a later pull request (M2 #4, WP P.23b);
  their ``SCHEMAS`` lines and their helpers ride that row
  (``docs/core/export-map.yaml``), so the plain rows above are what PR 1
  exports and ``SCHEMAS +=`` stays a base tuple until they are appended.

Every write is addressed to the **control** with the documented sub-command
(``switch.md`` §2) and goes through the one command path (``commands.py``); the
state is what the Miniserver reports, never what was sent (``switch.md`` §5,
``foundation.md`` §3). ``PARALLEL_UPDATES`` follows ``foundation.md`` §3.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final, cast

from aioloxone import Command
from aioloxone.controls.climate import ActiveMode, IRoomControllerV2, parse_override_entries
from aioloxone.controls.inputs import Switch, TimedSwitch, digital_value_is_on, timed_switch_is_on
from aioloxone.controls.intercom import IntercomV2
from aioloxone.controls.lighting import LightControllerV2
from aioloxone.controls.media import AudioZoneV2, presence_command
from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory, Platform
from homeassistant.exceptions import ServiceValidationError

from . import platform_setup, unique_ids
from .commands import async_send, loxone_command
from .const import DOMAIN
from .entity import SHARED_ATTRIBUTES, LoxoneEntity, LoxoneEntityDescription, _no_attributes
from .registry import ControlSchema

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from aioloxone.structure import Control
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .entity import RawValue
    from .runtime import LoxoneConfigEntry

#: commands are serialised per platform; the latency is the accepted cost (``foundation.md`` §3, owner decision O2).
PARALLEL_UPDATES = 1

#: ``switch.md`` §3: the countdown of a ``TimedSwitch`` - remaining seconds while it runs, and the configured total.
ATTR_DEACTIVATION_DELAY: Final = "deactivation_delay"
ATTR_DEACTIVATION_DELAY_TOTAL: Final = "deactivation_delay_total"

#: The countdown attributes kept out of the recorder; the pair arrives with
#: the diagnostics row (M4, WP P.23b), so the base set stays empty.
_COUNTDOWN: frozenset[str] = frozenset()
_COUNTDOWN = frozenset({ATTR_DEACTIVATION_DELAY, ATTR_DEACTIVATION_DELAY_TOTAL})  # feature: timed_switch_attributes

#: The comfort-override reason code of ``overrideEntries`` [D Structure File v17 p. 74-76; library ``override_reason``].
COMFORT_OVERRIDE_REASON: Final = 3

#: The detail a ``TimedSwitch`` turn-on needs (``switch.md`` §2); named in the refusal.
STAIRWAY_DETAIL: Final = "isStairwayLs"

_DELAY: Final = "deactivationDelay"
_DELAY_TOTAL: Final = "deactivationDelayTotal"
_PRESENCE: Final = "presence"


# ----------------------------------------------------------------- reads


def switch_is_on(control: Control, values: Mapping[str, RawValue]) -> bool | None:
    """``Switch``: ``active`` above 0 through the shared decoder (``switch.md`` §2, ``foundation.md`` §7)."""
    return cast("Switch", control).decode("active", values.get("active"))


def timed_switch_on(control: Control, values: Mapping[str, RawValue]) -> bool | None:
    """``TimedSwitch``: the countdown alone - ``0`` off, ``-1`` permanently on, anything else running [D p. 133].

    ``-1`` is this state's own documented "permanently on", not "no value"
    (``switch.md`` §2); the library's ``timed_switch_is_on`` is the decoder.
    """
    return timed_switch_is_on(cast("TimedSwitch", control).decode(_DELAY, values.get(_DELAY)))


def mute_is_on(control: Control, values: Mapping[str, RawValue]) -> bool | None:
    """``IntercomV2`` mute: the ``muted`` state (the block's Qb output) [D p. 83]; unknown until reported."""
    if (raw := values.get("muted")) is None:
        return None
    return cast("IntercomV2", control).muted(raw)


def comfort_override_is_on(_control: Control, values: Mapping[str, RawValue]) -> bool | None:
    """On only while an ``overrideEntries`` entry carries the comfort reason (3) (``switch.md`` §2).

    A non-empty list is **not** enough: reasons 1 (presence), 2 (window) and 17
    (load shedding) are overrides the owner did not ask for with this switch.
    [I] the reason filter next to other active reasons waits for the library's
    ``LC-A.11-1`` / ``LC-A.11-5`` and ``F#26``. Unknown until the state arrived.
    """
    if (raw := values.get("overrideEntries")) is None:
        return None
    return any(entry.reason_code == COMFORT_OVERRIDE_REASON for entry in parse_override_entries(raw))


def lcv2_presence_is_on(control: Control, values: Mapping[str, RawValue]) -> bool | None:
    """``LightControllerV2`` presence: allowed only when bits 0 **and** 1 are set [D p. 97].

    The library's decoder applies the both-bits rule (``controls/lighting.md``
    presence row); unknown until the mask was reported.
    """
    if (raw := values.get(_PRESENCE)) is None:
        return None
    return cast("bool", cast("LightControllerV2", control).decode(_PRESENCE, raw))


def zone_presence_is_on(_control: Control, values: Mapping[str, RawValue]) -> bool | None:
    """Read an audio zone's presence simulation: its ``presence`` state through the shared decoder.

    [I] ``switch.md`` §2 names the zone's ``presence`` state as the read, but the
    library documents no decoder for it (``controls/audio.md`` lists the
    permission detail and the ``presenceFrom``/``presenceTo`` window only), so
    the shared on/off decoder (``foundation.md`` §7) reads it until
    ``LC-B.14-1`` records what the state carries.
    """
    return digital_value_is_on(values.get(_PRESENCE))


def timed_switch_attributes(control: Control, values: Mapping[str, RawValue]) -> Mapping[str, Any]:
    """Return the countdown attributes (``switch.md`` §2/§3).

    The configured total whenever it was reported; the remaining seconds only
    while the block counts down (a value above 0) - absent when off, and absent
    while permanently on, where ``-1`` is a mode and not a remaining time.
    """
    timed = cast("TimedSwitch", control)
    attributes: dict[str, Any] = {}
    remaining = timed.decode(_DELAY, values.get(_DELAY))
    if remaining is not None and remaining > 0:
        attributes[ATTR_DEACTIVATION_DELAY] = remaining
    total = timed.decode(_DELAY_TOTAL, values.get(_DELAY_TOTAL))
    if total is not None:
        attributes[ATTR_DEACTIVATION_DELAY_TOTAL] = total
    return attributes


#: The timed row's attributes: the countdown pair arrives with the diagnostics
#: row (M4, WP P.23b); until then the timed row ships the entity's no-op.
_TIMED_ATTRS: Callable[[Control, Mapping[str, RawValue]], Mapping[str, Any]] = _no_attributes
_TIMED_ATTRS = timed_switch_attributes  # feature: timed_switch_attributes


# ---------------------------------------------------------------- writes


def switch_on(control: Control) -> str:
    """``on`` [D p. 131]."""
    return cast("Switch", control).command_on()


def switch_off(control: Control) -> str:
    """``off`` [D p. 131]."""
    return cast("Switch", control).command_off()


def timed_switch_turn_on(control: Control) -> str:
    """Return the turn-on verb per ``isStairwayLs`` (``switch.md`` §2) [D p. 133 + I refusal ``LC-I.F8-3``].

    * stairwell light (true): ``pulse`` - starts or restarts the countdown;
    * comfort/multifunction (false): ``on`` - permanently on; ``pulse`` would
      turn such a block **off**, so it is never sent here;
    * detail missing: refused with a translated error naming the detail - an
      impulse is never presented as "start the countdown" on a block whose
      type was never published.
    """
    timed = cast("TimedSwitch", control)
    stairway = timed.is_stairway_light
    if stairway is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="timed_switch_kind_unknown",
            translation_placeholders={"detail": STAIRWAY_DETAIL},
        )
    # One plain comment, owner decision (M5): a stairwell block counts down
    # from `pulse`; on a comfort/multifunction block `pulse` would switch it
    # OFF, so that kind gets `on` and never the impulse.
    return timed.command_pulse() if stairway else timed.command_on()


def timed_switch_off(control: Control) -> str:
    """``off`` in every branch [D p. 133]."""
    return cast("TimedSwitch", control).command_off()


def mute_on(control: Control) -> str:
    """``mute/1`` at the control address [D p. 83]."""
    return cast("IntercomV2", control).mute_command(muted=True)


def mute_off(control: Control) -> str:
    """``mute/0`` at the control address [D p. 83]."""
    return cast("IntercomV2", control).mute_command(muted=False)


def comfort_mode_id(control: Control) -> int | str:
    """Return the block's own comfort timer-mode id (``switch.md`` §2).

    The entry of ``details.timerModes`` whose id is the documented comfort
    mode, as the block spells it; a block that lists none (no list, or a list
    without it - manual mode 3 is not listed either [D library
    ``controls/climate.md`` timers row]) gets the documented comfort id ``1``.
    """
    for mode in cast("IRoomControllerV2", control).typed_details.timer_modes:
        if ActiveMode.from_code(mode.id) is ActiveMode.COMFORT:
            return mode.id
    return int(ActiveMode.COMFORT)


def comfort_override_on(control: Control) -> str:
    """``override/{comfortId}`` - no ``{until}``, no temperature [D p. 77; library ``override_command``]."""
    return cast("IRoomControllerV2", control).override_command(comfort_mode_id(control))


def comfort_override_off(control: Control) -> str:
    """``stopOverride`` [D p. 77]."""
    return cast("IRoomControllerV2", control).command_stop_override()


def lcv2_presence_on(control: Control) -> str:
    """``presence/on`` at the controller's address [D p. 97-98]."""
    return cast("LightControllerV2", control).command_presence(enabled=True)


def lcv2_presence_off(control: Control) -> str:
    """``presence/off`` at the controller's address [D p. 97-98]."""
    return cast("LightControllerV2", control).command_presence(enabled=False)


def zone_presence_on(_control: Control) -> str:
    """``presence/on`` at the zone's address (library ``presence_command``)."""
    return presence_command(enabled=True)


def zone_presence_off(_control: Control) -> str:
    """``presence/off`` at the zone's address (library ``presence_command``)."""
    return presence_command(enabled=False)


# --------------------------------------------------------------- entities


def _unknown(_control: Control, _values: Mapping[str, RawValue]) -> bool | None:
    """Default read: no information."""
    return None


def _no_command(_control: Control) -> str:
    """Default write: a row without a command is a defect, never a silent no-op."""
    msg = "a switch row without a command"
    raise NotImplementedError(msg)


@dataclass(frozen=True, kw_only=True)
class LoxoneSwitchDescription(LoxoneEntityDescription, SwitchEntityDescription):
    """A Loxone switch: its read and its two library builders.

    Attributes:
        is_on_fn: On, off or ``None`` (unknown) from the reported values.
        turn_on_cmd: The action segment that turns it on (may refuse by raising).
        turn_off_cmd: The action segment that turns it off.
    """

    is_on_fn: Callable[[Control, Mapping[str, RawValue]], bool | None] = _unknown
    turn_on_cmd: Callable[[Control], str] = _no_command
    turn_off_cmd: Callable[[Control], str] = _no_command
    writes: bool = True


class LoxoneSwitchEntity(LoxoneEntity, SwitchEntity):
    """One switch; the state is read back, never set from a command (``switch.md`` §2, §5)."""

    entity_description: LoxoneSwitchDescription
    _unrecorded_attributes = SHARED_ATTRIBUTES | _COUNTDOWN

    @property
    def is_on(self) -> bool | None:
        """What the Miniserver last reported; ``None`` (unknown) before that."""
        return self.entity_description.is_on_fn(self.control, self.values)

    @loxone_command
    async def async_turn_on(self, **_kwargs: Any) -> None:
        """Send the row's turn-on builder at the control address."""
        await self._send(self.entity_description.turn_on_cmd(self.control))

    @loxone_command
    async def async_turn_off(self, **_kwargs: Any) -> None:
        """Send the row's turn-off builder at the control address."""
        await self._send(self.entity_description.turn_off_cmd(self.control))

    async def _send(self, action: str) -> None:
        """One command through the one command path (``foundation.md`` §4)."""
        await async_send(self, Command(uuid=self.control.uuid_action, action=action))


# -------------------------------------------------------------------- rows


def _mute_id(control: Control) -> str:
    """``<uuidAction>/mute`` (``storage-layout.md`` §3, frozen)."""
    return unique_ids.suffixed(control.uuid_action, "/mute")


def _override_id(control: Control) -> str:
    """``<uuidAction>_override`` - underscore, not slash (``storage-layout.md`` §3, frozen)."""
    return unique_ids.suffixed(control.uuid_action, "_override")


def _presence_id(control: Control) -> str:
    """Return the ``presence`` **state uuid** (``storage-layout.md`` §3 ``<state uuid>``, frozen)."""
    return unique_ids.state(control.states[_PRESENCE])


def _has_presence_state(control: Control) -> bool:
    """Match only a control that has the stream a presence switch's id is built from."""
    return bool(control.states.get(_PRESENCE))


def _zone_presence_allowed(control: Control) -> bool:
    """Match a zone only when its permission allows presence - both bits [D] (``switch.md`` §2)."""
    return _has_presence_state(control) and cast("AudioZoneV2", control).presence_allowed


#: The four rows whose platform ships in a later pull request are built by
#: functions of their own: a ``SCHEMAS +=`` line per row carries the
#: ``# feature:`` marker, so the export map schedules each row to its
#: platform's pull request (M2 #4, WP P.23b). Row order is unchanged.
def _mute_schemas() -> tuple[ControlSchema, ...]:
    """Return the ``IntercomV2`` mute row (camera row, M2 #4)."""
    return (
        ControlSchema(
            control_types=frozenset({IntercomV2.loxone_type}),
            platform=Platform.SWITCH,
            description=LoxoneSwitchDescription(
                key="mute",
                translation_key="mute",
                state_keys=("muted",),
                unique_id_fn=_mute_id,
                is_on_fn=mute_is_on,
                turn_on_cmd=mute_on,
                turn_off_cmd=mute_off,
            ),
            entity_cls=LoxoneSwitchEntity,
        ),
    )


def _comfort_override_schemas() -> tuple[ControlSchema, ...]:
    """Return the ``IRoomControllerV2`` comfort-override row (climate row, M2 #4)."""
    return (
        ControlSchema(
            control_types=frozenset({IRoomControllerV2.loxone_type}),
            platform=Platform.SWITCH,
            description=LoxoneSwitchDescription(
                key="comfort_override",
                translation_key="comfort_override",
                entity_category=EntityCategory.CONFIG,
                state_keys=("overrideEntries",),
                unique_id_fn=_override_id,
                is_on_fn=comfort_override_is_on,
                turn_on_cmd=comfort_override_on,
                turn_off_cmd=comfort_override_off,
            ),
            entity_cls=LoxoneSwitchEntity,
        ),
    )


def _lcv2_presence_schemas() -> tuple[ControlSchema, ...]:
    """Return the ``LightControllerV2`` presence-detection row (light row, M2 #4)."""
    return (
        ControlSchema(
            control_types=frozenset({LightControllerV2.loxone_type}),
            platform=Platform.SWITCH,
            description=LoxoneSwitchDescription(
                key="presence_detection",
                translation_key="presence_detection",
                entity_category=EntityCategory.CONFIG,
                state_keys=(_PRESENCE,),
                unique_id_fn=_presence_id,
                is_on_fn=lcv2_presence_is_on,
                turn_on_cmd=lcv2_presence_on,
                turn_off_cmd=lcv2_presence_off,
            ),
            entity_cls=LoxoneSwitchEntity,
            predicate=_has_presence_state,
        ),
    )


def _zone_presence_schemas() -> tuple[ControlSchema, ...]:
    """Return the ``AudioZoneV2`` presence-simulation row (media_player row, M2 #4)."""
    return (
        ControlSchema(
            control_types=frozenset({AudioZoneV2.loxone_type}),
            platform=Platform.SWITCH,
            description=LoxoneSwitchDescription(
                key="presence_simulation",
                translation_key="presence_simulation",
                entity_category=EntityCategory.CONFIG,
                state_keys=(_PRESENCE,),
                unique_id_fn=_presence_id,
                is_on_fn=zone_presence_is_on,
                turn_on_cmd=zone_presence_on,
                turn_off_cmd=zone_presence_off,
            ),
            entity_cls=LoxoneSwitchEntity,
            predicate=_zone_presence_allowed,
        ),
    )


SCHEMAS: tuple[ControlSchema, ...] = (
    ControlSchema(
        control_types=frozenset({Switch.loxone_type}),
        platform=Platform.SWITCH,
        description=LoxoneSwitchDescription(
            key="switch",
            state_keys=("active",),
            primary=True,
            is_on_fn=switch_is_on,
            turn_on_cmd=switch_on,
            turn_off_cmd=switch_off,
        ),
        entity_cls=LoxoneSwitchEntity,
    ),
    ControlSchema(
        control_types=frozenset({TimedSwitch.loxone_type}),
        platform=Platform.SWITCH,
        description=LoxoneSwitchDescription(
            key="timed_switch",
            state_keys=(_DELAY, _DELAY_TOTAL),
            primary=True,
            is_on_fn=timed_switch_on,
            attrs_fn=_TIMED_ATTRS,
            turn_on_cmd=timed_switch_turn_on,
            turn_off_cmd=timed_switch_off,
        ),
        entity_cls=LoxoneSwitchEntity,
    ),
)

SCHEMAS += _mute_schemas()  # feature: _mute_schemas
SCHEMAS += _comfort_override_schemas()  # feature: _comfort_override_schemas
SCHEMAS += _lcv2_presence_schemas()  # feature: _lcv2_presence_schemas
SCHEMAS += _zone_presence_schemas()  # feature: _zone_presence_schemas


async def async_setup_entry(
    hass: HomeAssistant, entry: LoxoneConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Build this platform's entities from the registry."""
    await platform_setup.async_setup_platform(hass, entry, async_add_entities, Platform.SWITCH)
