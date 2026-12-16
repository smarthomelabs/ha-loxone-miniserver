"""The ``light`` platform (WP-B.6, ``docs/spec/entities/light.md``).

Five behaviour families, each one entity class on the generic
:class:`~.entity.LoxoneEntity` (``docs/development.md`` "Adding a control type"):

* **controller** - a ``LightControllerV2``: on/off from its moods, then its
  circuits, then its master (``light.md`` §2, the library's ``lcv2_is_on``);
  moods are the ``effect`` list (§6); ``ONOFF`` until ``LC-I.F8-1`` passes (§1.1);
* **dimmer** - a standalone ``Dimmer`` / ``EIBDimmer`` or a dimmer circuit:
  brightness on the control's own ``min``/``max`` span (§3);
* **picker** - a ``ColorPickerV2`` circuit: Home Assistant colour modes per
  ``pickerType`` (§4), one ``hsv()``/``temp()`` command per turn-on;
* **switch circuit** - a ``Switch`` circuit: on/off;
* **lightscene** - a ``LightsceneRGB``: on/off only until ``F#22`` settles (§5).

A circuit has **no device of its own**: it rides the controller's device (owner
decision I-D1, ``foundation.md`` §1.2), which the shared platform setup already
arranges. A circuit row applies only to a sub-control of a ``LightControllerV2``
(the row's ``parent_predicate``), and builds only while the entry option
``generate_lightcontroller_subcontrols`` is on — the row's ``wanted`` gate
(``light.md`` §1, ``storage-layout.md`` §1) — and never for one of the
controller's masters (``details.masterValue`` / ``masterColor``, §1.1) — the
row's ``exclude``. All three are planning rules, so the devices, the unmatched
list and the platform agree (F1).

Nothing here decodes the protocol: mood tokens, colour strings, the percent <->
position rescale and every command segment are the library's
(``aioloxone.controls.lighting``). No state is ever set from a command
(``light.md`` §9): every property reads what the Miniserver reported.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final, cast

from aioloxone import Command
from aioloxone.controls.inputs import Switch, digital_value_is_on
from aioloxone.controls.lighting import (
    CIRCUIT_LEVEL_STATES,
    ColorPickerV2,
    Dimmer,
    HsvColor,
    LightControllerV2,
    LightsceneRGB,
    Mood,
    PickerType,
    TempColor,
    lcv2_circuit_level,
    lcv2_is_on,
    lcv2_mood_is_off,
    parse_color,
    parse_mood_list,
    percent_to_position,
    plan_temp_turn_on,
    plan_turn_on,
    position_to_percent,
)
from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_COLOR_TEMP_KELVIN,
    ATTR_EFFECT,
    ATTR_HS_COLOR,
    ColorMode,
    LightEntity,
    LightEntityDescription,
    LightEntityFeature,
)
from homeassistant.const import Platform
from homeassistant.exceptions import ServiceValidationError

from . import platform_setup, unique_ids
from .commands import async_send
from .const import CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS, DEFAULT_GENERATE_LIGHTCONTROLLER_SUBCONTROLS, DOMAIN
from .entity import SHARED_ATTRIBUTES, LoxoneEntity, LoxoneEntityDescription
from .registry import ControlSchema

if TYPE_CHECKING:
    from collections.abc import Mapping

    from aioloxone.structure import Control
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .entity import RawValue
    from .runtime import LoxoneConfigEntry

#: commands are serialised per platform; the latency is the accepted cost (``foundation.md`` §3, owner decision O2).
PARALLEL_UPDATES = 1

#: The circuit attribute of ``light.md`` §7: the controller's name.
ATTR_LIGHT_CONTROLLER: Final = "light_controller"

#: The controller type whose sub-controls are circuits (``light.md`` §1).
CONTROLLER_TYPE: Final = LightControllerV2.loxone_type
#: The EIB-wired dimmer: the library's ``EIBDimmer`` is a ``Dimmer`` under another name.
EIB_DIMMER_TYPE: Final = "EIBDimmer"
#: The circuit switch's wire type (library ``LightControllerSwitch``: the registry resolves it to ``Switch``).
SWITCH_TYPE: Final = "Switch"

#: ``LC-I.F8-1`` (``light.md`` §1.1): whether a ``{pos}`` write at ``details.masterValue``
#: dims the whole controller. **Passed 2026-11-20** at the owner's house: every lit
#: circuit followed the master and dark circuits stayed 0, so this one flag opens
#: ``BRIGHTNESS`` on controllers whose ``masterValue`` names a dimmer: read from the
#: master's ``position``, written to the master's own address
#: (:meth:`LoxoneControllerLight._master_command`). Flipping it back is an owner
#: decision, not a fix - the check's result is recorded in ``LIVE-CHECKS.md``.
CONTROLLER_BRIGHTNESS_VERIFIED = True

#: Home Assistant's brightness scale and the Loxone percent scale.
_FULL_BRIGHTNESS: Final = 255
_FULL_PERCENT: Final = 100.0

#: Stream names the controller reads from its sub-controls; they are not its own
#: states, so they carry a prefix no Loxone state name has.
_CIRCUIT_STREAM: Final = "circuit:"
_MASTER_STREAM: Final = "master:"


# ------------------------------------------------------------------ scale helpers


def brightness_from_percent(percent: float | None) -> int | None:
    """Map a reported 0-100 level onto Home Assistant's 0-255 (``light.md`` §3/§4).

    Any level above zero is **at least 1**, so a level just above the minimum
    never reads as off; ``None`` (no information) stays ``None``.
    """
    if percent is None:
        return None
    if percent <= 0:
        return 0
    return max(1, min(_FULL_BRIGHTNESS, round(percent * _FULL_BRIGHTNESS / _FULL_PERCENT)))


def percent_from_brightness(brightness: float) -> float:
    """Map a requested Home Assistant brightness onto a whole 0-100 percent, floored at 1.

    An explicit 0 stays 0 (owner decision N7: 0 % is a value, never a fallthrough);
    1-255 never becomes 0, so brightness 1 is never sent as off.
    """
    if brightness <= 0:
        return 0.0
    return float(max(1, min(100, round(brightness * _FULL_PERCENT / _FULL_BRIGHTNESS))))


def dimmer_span(control: Control, values: Mapping[str, RawValue], prefix: str = "") -> tuple[float, float]:
    """Return the dimmer's reported ``(min, max)``; ``(0, 0)`` - no rescale - until both arrived.

    A degenerate pair is the library's "unusable span": ``percent_to_position``
    and ``position_to_percent`` then pass the value through (``light.md`` §3:
    with ``min``/``max`` not yet known, map the percentage straight).
    """
    dimmer = cast("Dimmer", control)
    low = dimmer.decode("min", values.get(f"{prefix}min"))
    high = dimmer.decode("max", values.get(f"{prefix}max"))
    if low is None or high is None:
        return 0.0, 0.0
    return low, high


def dimmer_brightness(position: float | None, span: tuple[float, float]) -> int | None:
    """Read a dimmer ``position`` as Home Assistant brightness over its own span (``light.md`` §3).

    The light is on while the reported level is above zero (§2), so a level at
    or just above ``min`` is on and reads as brightness **1**, never 0, although
    the library's ``position_to_percent`` calls it 0 % [O 2026-09-10 baseline
    sweep; the at-or-below-min read is library ``LC-G.14-1``].
    """
    if position is None:
        return None
    if position <= 0:
        return 0
    return max(1, brightness_from_percent(position_to_percent(position, *span)) or 0)


def dimmer_position(brightness: float, span: tuple[float, float]) -> float:
    """Map a requested Home Assistant brightness onto the dimmer's own span (``light.md`` §3).

    1-255 maps onto ``min``...``max`` through the library's ``percent_to_position``
    and is rounded to a whole position **floored at 1**, so brightness 1 never
    becomes Loxone 0 = off; 0 stays 0, which the library's builder sends as
    ``off`` (N7). [O] 2026-09-10 baseline sweep: 128 on a 50-100 circuit -> 75.
    """
    if brightness <= 0:
        return 0.0
    position = percent_to_position(brightness * _FULL_PERCENT / _FULL_BRIGHTNESS, *span)
    return float(max(1, round(position)))


def picker_color_modes(picker: PickerType | None) -> set[ColorMode]:
    """Home Assistant colour modes per ``pickerType`` (``light.md`` §1, §4) [D p. 54-56].

    ``Rgb`` and ``Lumitech`` -> colour temperature **and** HS; ``TunableWhite`` ->
    colour temperature only. A type the library cannot name (an integer, an
    unknown string) gets brightness only: the integer mapping is documented
    nowhere and waits for ``F#13``, and ``setBrightness`` is the one write every
    picker documents.
    """
    if picker in {PickerType.RGB, PickerType.LUMITECH}:
        return {ColorMode.COLOR_TEMP, ColorMode.HS}
    if picker is PickerType.TUNABLE_WHITE:
        return {ColorMode.COLOR_TEMP}
    return {ColorMode.BRIGHTNESS}


def lightscene_is_on(color: object, active_scene: object) -> bool | None:
    """On/off of a ``LightsceneRGB`` (``light.md`` §5).

    The documented ``color`` state decides when it was reported (its brightness
    above zero -> on) [D p. 99]; otherwise ``activeScene``: scene ``0`` is the
    documented "all off" (``off`` = scene 0) [D p. 99], any other number on.
    Whether scene 0 really doubles as off in the active-scene report is
    ``LC-R.5a-6``; the colour authority is ``F#22``. Nothing reported -> unknown.
    """
    if isinstance(color, HsvColor):
        return color.value > 0
    if isinstance(color, TempColor):
        return color.brightness > 0
    if isinstance(active_scene, int):
        return active_scene != 0
    return None


# --------------------------------------------------------------------- entities


@dataclass(frozen=True, kw_only=True)
class LoxoneLightDescription(LoxoneEntityDescription, LightEntityDescription):
    """A Loxone light."""


class LoxoneLight(LoxoneEntity, LightEntity):
    """What every light shares: the circuit attribute and the one send helper."""

    entity_description: LoxoneLightDescription
    _unrecorded_attributes = frozenset(
        {
            ATTR_LIGHT_CONTROLLER,
            *SHARED_ATTRIBUTES,  # feature: diagnostics
        }
    )

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        control: Control,
        description: LoxoneEntityDescription,
        *,
        device_control: Control,
    ) -> None:
        """Bind the light; remember the control whose device it rides (the controller, for a circuit)."""
        super().__init__(entry, control, description, device_control=device_control)
        self.device_control = device_control

    @property
    def is_circuit(self) -> bool:
        """Whether this light is a sub-control of a lighting controller (``light.md`` §1)."""
        return self.device_control is not self.control and self.device_control.type == CONTROLLER_TYPE

    @property
    def extra_state_attributes(self) -> Mapping[str, Any]:
        """The shared set (``foundation.md`` §8) plus ``light_controller`` on a circuit (``light.md`` §7)."""
        attributes = dict(super().extra_state_attributes)
        if self.is_circuit:
            attributes[ATTR_LIGHT_CONTROLLER] = self.device_control.name
        return attributes

    async def _send(self, action: str, uuid: str | None = None) -> None:
        """Send one action segment through the one command path (``foundation.md`` §4)."""
        await async_send(self, Command(uuid=uuid or self.control.uuid_action, action=action))


class LoxoneControllerLight(LoxoneLight):
    """A ``LightControllerV2`` (``light.md`` §1, §1.1, §2, §6)."""

    control: LightControllerV2
    _attr_supported_features = LightEntityFeature.EFFECT

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        control: Control,
        description: LoxoneEntityDescription,
        *,
        device_control: Control,
    ) -> None:
        """Declare the colour mode: ``ONOFF``; ``BRIGHTNESS`` only behind ``LC-I.F8-1`` (§1.1)."""
        super().__init__(entry, control, description, device_control=device_control)
        mode = ColorMode.BRIGHTNESS if self._master_dims else ColorMode.ONOFF
        self._attr_supported_color_modes = {mode}
        self._attr_color_mode = mode

    @property
    def _master_dims(self) -> bool:
        """Whether the controller offers brightness: ``LC-I.F8-1`` passed and ``masterValue`` names a dimmer."""
        return CONTROLLER_BRIGHTNESS_VERIFIED and isinstance(self.control.master_control, Dimmer)

    def _streams(self) -> dict[str, str]:
        """Its own states plus every circuit's level state and the master's ``position``/``min``/``max``."""
        streams = super()._streams()
        for circuit in self.control.circuit_controls:
            state = CIRCUIT_LEVEL_STATES.get(circuit.type)
            if state is not None and (uuid := circuit.states.get(state)) is not None:
                streams[f"{_CIRCUIT_STREAM}{circuit.uuid}"] = uuid
        if (master := self.control.master_control) is not None:
            for name in ("position", "min", "max"):
                if (uuid := master.states.get(name)) is not None:
                    streams[f"{_MASTER_STREAM}{name}"] = uuid
        return streams

    # ------------------------------------------------------------- reading

    @property
    def moods(self) -> tuple[Mood, ...]:
        """The reported mood list, parsed by the library (``light.md`` §6)."""
        return parse_mood_list(self.values.get("moodList"))

    @property
    def active_moods(self) -> tuple[str, ...] | None:
        """The active mood tokens; ``None`` when unreported or unreadable."""
        return cast("tuple[str, ...] | None", self.control.decode("activeMoods", self.values.get("activeMoods")))

    def _master_position(self) -> float | None:
        """Return the master dimmer's ``position``; ``None`` for a masterless controller or before it arrived."""
        master = self.control.master_control
        if not isinstance(master, Dimmer):
            return None
        return master.decode("position", self.values.get(f"{_MASTER_STREAM}position"))

    def _circuit_levels(self) -> list[float | None]:
        """Every circuit's reported level in percent (``None`` until it arrived)."""
        return [
            lcv2_circuit_level(circuit.type, self.values.get(f"{_CIRCUIT_STREAM}{circuit.uuid}"))
            for circuit in self.control.circuit_controls
        ]

    @property
    def is_on(self) -> bool | None:
        """Moods, then circuits, then master, then unknown - the library's decision order (``light.md`` §2)."""
        return lcv2_is_on(self.active_moods, self._master_position(), self._circuit_levels())

    @property
    def brightness(self) -> int | None:
        """The master's position over its own span - only while ``BRIGHTNESS`` is offered (§1.1)."""
        if not self._master_dims:
            return None
        master = cast("Dimmer", self.control.master_control)
        return dimmer_brightness(self._master_position(), dimmer_span(master, self.values, _MASTER_STREAM))

    @property
    def effect_list(self) -> list[str]:
        """The non-off moods' names, verbatim and in list order, each name once (``light.md`` §6)."""
        names: list[str] = []
        for mood in self.moods:
            if not lcv2_mood_is_off(mood.id) and mood.name not in names:
                names.append(mood.name)
        return names

    @property
    def effect(self) -> str | None:
        """The first active token that names a listed, non-off mood (``light.md`` §6, ``LC-I.F8-2``)."""
        names = {mood.id: mood.name for mood in reversed(self.moods)}
        for token in self.active_moods or ():
            if not lcv2_mood_is_off(token) and token in names:
                return names[token]
        return None

    # ------------------------------------------------------------- writing

    def _mood_for(self, name: str) -> Mood:
        """Return the first non-off mood with this name; any other name is the caller's mistake."""
        for mood in self.moods:
            if mood.name == name and not lcv2_mood_is_off(mood.id):
                return mood
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="effect_unknown", translation_placeholders={"effect": name}
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Play the effect's mood; send a brightness to the master (behind §1.1); else the plain turn-on (§6)."""
        if (effect := kwargs.get(ATTR_EFFECT)) is not None:
            await self._send(self.control.command_change_mood(self._mood_for(effect).id))
            return
        if (brightness := kwargs.get(ATTR_BRIGHTNESS)) is not None and self._master_dims:
            await self._master_command(brightness)
            return
        await self._send(self.control.command_turn_on(self.moods))

    async def _master_command(self, brightness: float) -> None:
        """Send the §1.1 write: the Dimmer ``{pos}`` at the master's own address, on its own span."""
        master = cast("Dimmer", self.control.master_control)
        position = dimmer_position(brightness, dimmer_span(master, self.values, _MASTER_STREAM))
        await self._send(master.command_set_position(position), master.uuid_action)

    async def async_turn_off(self, **_kwargs: Any) -> None:
        """Play the off mood: ``changeTo/0`` [D p. 97]."""
        await self._send(self.control.command_turn_off())


class LoxoneDimmerLight(LoxoneLight):
    """A ``Dimmer`` / ``EIBDimmer``, standalone or a circuit (``light.md`` §3)."""

    control: Dimmer
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}  # noqa: RUF012 - Home Assistant's own attribute shape
    _attr_color_mode = ColorMode.BRIGHTNESS

    @property
    def _position(self) -> float | None:
        return self.control.decode("position", self.values.get("position"))

    @property
    def is_on(self) -> bool | None:
        """On while the reported level is above zero; unknown until it arrived (``light.md`` §2)."""
        position = self._position
        return None if position is None else position > 0

    @property
    def brightness(self) -> int | None:
        """The position over the control's own ``min``/``max`` span (``light.md`` §3)."""
        return dimmer_brightness(self._position, dimmer_span(self.control, self.values))

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Send a brightness as the position on the span; a plain turn-on as ``on`` [D p. 60]."""
        if (brightness := kwargs.get(ATTR_BRIGHTNESS)) is None:
            await self._send(self.control.command_on())
            return
        position = dimmer_position(brightness, dimmer_span(self.control, self.values))
        await self._send(self.control.command_set_position(position))

    async def async_turn_off(self, **_kwargs: Any) -> None:
        """``off`` [D p. 60]."""
        await self._send(self.control.command_off())


class LoxonePickerLight(LoxoneLight):
    """A ``ColorPickerV2`` circuit (``light.md`` §4)."""

    control: ColorPickerV2

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        control: Control,
        description: LoxoneEntityDescription,
        *,
        device_control: Control,
    ) -> None:
        """Explicit colour modes and the Kelvin range from ``TWMin``/``TWMax`` (the library's ``color_temp_range``)."""
        super().__init__(entry, control, description, device_control=device_control)
        self._picker = self.control.typed_details.picker_type
        self._attr_supported_color_modes = picker_color_modes(self._picker)
        self._attr_min_color_temp_kelvin, self._attr_max_color_temp_kelvin = self.control.color_temp_range
        #: The last brightness percent above 0 the Miniserver reported (``light.md`` §3, F#30).
        self._last_lit: float | None = None

    def _apply(self, name: str, value: RawValue) -> bool:
        """Store a reported value, and remember its brightness when it is lit.

        A turn-on of a dark picker brings it back at this level (F#30: "at its
        previous level - not full brightness, not dark"). It is a reported value,
        never the request, so it is not optimistic state.
        """
        changed = super()._apply(name, value)
        if name == "color" and (level := self._level) is not None and level > 0:
            self._last_lit = level
        return changed

    @property
    def _color(self) -> HsvColor | TempColor | None:
        return parse_color(self.values.get("color"))

    @property
    def _level(self) -> float | None:
        """The reported brightness percent: ``v`` of ``hsv()``, the first argument of ``temp()``."""
        color = self._color
        if isinstance(color, HsvColor):
            return color.value
        if isinstance(color, TempColor):
            return color.brightness
        return None

    @property
    def is_on(self) -> bool | None:
        """On while the reported brightness is above zero; ``hsv(0,0,0)`` is a real off (``light.md`` §4)."""
        level = self._level
        return None if level is None else level > 0

    @property
    def brightness(self) -> int | None:
        """The reported brightness percent on 0-255."""
        return brightness_from_percent(self._level)

    @property
    def color_mode(self) -> ColorMode:
        """The mode of the reported colour, inside the supported set."""
        modes = self._attr_supported_color_modes or set()
        if ColorMode.HS in modes and isinstance(self._color, HsvColor):
            return ColorMode.HS
        if ColorMode.COLOR_TEMP in modes:
            return ColorMode.COLOR_TEMP
        return ColorMode.BRIGHTNESS

    @property
    def hs_color(self) -> tuple[float, float] | None:
        """Hue and saturation of a reported ``hsv()``."""
        color = self._color
        return (color.hue, color.saturation) if isinstance(color, HsvColor) else None

    @property
    def color_temp_kelvin(self) -> int | None:
        """The Kelvin of a reported ``temp()``."""
        color = self._color
        return color.kelvin if isinstance(color, TempColor) else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Exactly one command: the library's turn-on plan (``light.md`` §4)."""
        await self._send(self.turn_on_command(kwargs))

    def turn_on_command(self, request: Mapping[str, Any]) -> str:
        """Plan the turn-on; every Kelvin is clamped into the picker's own range by the library.

        The "last known" brightness is the last level above 0 the Miniserver
        reported (:meth:`_apply`): a plain turn-on of a dark picker returns to its
        previous level instead of sending brightness 0 again (F#30), and falls
        through to the library's full-scale default only when the picker was never
        reported lit. An explicit request is sent as asked (N7).
        """
        brightness = request.get(ATTR_BRIGHTNESS)
        requested = None if brightness is None else percent_from_brightness(brightness)
        last = self._last_lit
        current = self._color
        if (hs_color := request.get(ATTR_HS_COLOR)) is not None:
            return plan_turn_on(
                request_hsv=HsvColor(hue=hs_color[0], saturation=hs_color[1], value=_FULL_PERCENT),
                brightness_pct=last,
                request_brightness_pct=requested,
            )
        kelvin = request.get(ATTR_COLOR_TEMP_KELVIN)
        if kelvin is not None or isinstance(current, TempColor) or self._picker is PickerType.TUNABLE_WHITE:
            return plan_temp_turn_on(
                current=current if isinstance(current, TempColor) else None,
                brightness_pct=last,
                request_kelvin=None if kelvin is None else int(kelvin),
                request_brightness_pct=requested,
                kelvin_range=self.control.color_temp_range,
            )
        return plan_turn_on(current=current, brightness_pct=last, request_brightness_pct=requested)

    async def async_turn_off(self, **_kwargs: Any) -> None:
        """``setBrightness/0`` - the field's off route (library ``LC-A.9-2``)."""
        await self._send(self.control.command_turn_off())


class LoxoneSwitchCircuitLight(LoxoneLight):
    """A ``Switch`` circuit of a lighting controller: on/off."""

    control: Switch
    _attr_supported_color_modes = {ColorMode.ONOFF}  # noqa: RUF012 - Home Assistant's own attribute shape
    _attr_color_mode = ColorMode.ONOFF

    @property
    def is_on(self) -> bool | None:
        """The ``active`` state through the shared decoder (``foundation.md`` §7)."""
        return digital_value_is_on(self.values.get("active"))

    async def async_turn_on(self, **_kwargs: Any) -> None:
        """``on``."""
        await self._send(self.control.command_on())

    async def async_turn_off(self, **_kwargs: Any) -> None:
        """``off``."""
        await self._send(self.control.command_off())


class LoxoneLightsceneLight(LoxoneLight):
    """A ``LightsceneRGB``: on/off only - colour writes wait for ``F#22`` (``light.md`` §5)."""

    control: LightsceneRGB
    _attr_supported_color_modes = {ColorMode.ONOFF}  # noqa: RUF012 - Home Assistant's own attribute shape
    _attr_color_mode = ColorMode.ONOFF

    @property
    def is_on(self) -> bool | None:
        """``color`` first, then ``activeScene`` (:func:`lightscene_is_on`)."""
        return lightscene_is_on(
            self.control.decode("color", self.values.get("color")),
            self.control.decode("activeScene", self.values.get("activeScene")),
        )

    async def async_turn_on(self, **_kwargs: Any) -> None:
        """``on`` - all on [D p. 99]; no colour is ever written (``F#22``)."""
        await self._send(self.control.command_on())

    async def async_turn_off(self, **_kwargs: Any) -> None:
        """``off`` - scene 0, all off [D p. 99]."""
        await self._send(self.control.command_off())


# ------------------------------------------------------------------------ rows


def is_controller_part(_control: Control, parent: Control | None) -> bool:
    """Answer the circuit rows' ``parent_predicate``: a sub-control of a ``LightControllerV2`` (``light.md`` §1).

    A sub-control of any other parent (an intercom's ``Switch``) is not a light,
    so no circuit row applies to it and it stays unmatched; a top-level control
    has its own row.
    """
    return parent is not None and parent.type == CONTROLLER_TYPE


def wants_circuit(_control: Control, _parent: Control | None, options: Mapping[str, Any]) -> bool:
    """Answer the circuit rows' ``wanted`` gate: the entry option; a missing key is off (``storage-layout.md`` §1)."""
    return bool(options.get(CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS, DEFAULT_GENERATE_LIGHTCONTROLLER_SUBCONTROLS))


def is_master(control: Control, parent: Control | None) -> bool:
    """Answer the circuit rows' ``exclude``: a controller's master is never a light (``light.md`` §1.1).

    The master references (``details.masterValue`` / ``masterColor``) are the
    controller's own brightness and colour; they are supported, so they are
    not unmatched either.
    """
    if parent is None or parent.type != CONTROLLER_TYPE:
        return False
    details = cast("LightControllerV2", parent).typed_details
    return bool({control.uuid, control.uuid_action} & {details.master_value, details.master_color})


def _circuit_id(control: Control) -> str:
    """``<sub-control uuidAction>`` (``storage-layout.md`` §3, ``light.md`` §1)."""
    return unique_ids.sub_control(control.uuid_action)


def _circuit(key: str, *state_keys: str) -> LoxoneLightDescription:
    """Describe a circuit: its own uuidAction, the controller's ``device_type`` (``light.md`` §7)."""
    return LoxoneLightDescription(
        key=key,
        state_keys=state_keys,
        unique_id_fn=_circuit_id,
        device_type=CONTROLLER_TYPE,
        writes=True,
        primary=True,
    )


SCHEMAS: tuple[ControlSchema, ...] = (
    ControlSchema(
        control_types=frozenset({CONTROLLER_TYPE}),
        platform=Platform.LIGHT,
        description=LoxoneLightDescription(
            key="controller", state_keys=("activeMoods", "moodList"), writes=True, primary=True
        ),
        entity_cls=LoxoneControllerLight,
    ),
    ControlSchema(
        control_types=frozenset({Dimmer.loxone_type, EIB_DIMMER_TYPE}),
        platform=Platform.LIGHT,
        description=LoxoneLightDescription(
            key="dimmer", state_keys=("position", "min", "max"), writes=True, primary=True
        ),
        entity_cls=LoxoneDimmerLight,
    ),
    ControlSchema(
        control_types=frozenset({Dimmer.loxone_type, EIB_DIMMER_TYPE}),
        platform=Platform.LIGHT,
        description=_circuit("dimmer_circuit", "position", "min", "max"),
        entity_cls=LoxoneDimmerLight,
        sub_controls=True,
        parent_predicate=is_controller_part,
        wanted=wants_circuit,
        exclude=is_master,
    ),
    ControlSchema(
        control_types=frozenset({ColorPickerV2.loxone_type}),
        platform=Platform.LIGHT,
        description=_circuit("picker_circuit", "color"),
        entity_cls=LoxonePickerLight,
        sub_controls=True,
        parent_predicate=is_controller_part,
        wanted=wants_circuit,
        exclude=is_master,
    ),
    ControlSchema(
        control_types=frozenset({SWITCH_TYPE}),
        platform=Platform.LIGHT,
        description=_circuit("switch_circuit", "active"),
        entity_cls=LoxoneSwitchCircuitLight,
        sub_controls=True,
        parent_predicate=is_controller_part,
        wanted=wants_circuit,
        exclude=is_master,
    ),
    ControlSchema(
        control_types=frozenset({LightsceneRGB.loxone_type}),
        platform=Platform.LIGHT,
        description=LoxoneLightDescription(
            key="lightscene", state_keys=("activeScene", "color"), writes=True, primary=True
        ),
        entity_cls=LoxoneLightsceneLight,
    ),
)


# ------------------------------------------------------------------------ setup


async def async_setup_entry(
    hass: HomeAssistant, entry: LoxoneConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Build this platform's entities from the entry's plan."""
    await platform_setup.async_setup_platform(hass, entry, async_add_entities, Platform.LIGHT)
