"""The ``cover`` platform (WP-B.8, ``docs/spec/entities/cover.md``).

Three controls, one cover each, every one the main entity of its own device
(``cover.md`` §1, ``foundation.md`` §1-§2):

* **Jalousie** - blinds, shutters, curtains: position and slats on the Loxone
  scale 0 = up / 1 = down, inverted once by the library
  (``jalousie_open_percent``, ``jalousie_position_command``,
  ``lamelle_command``); slats only for the blind animation (§2, §4); the sun
  automation as three entity methods that WP-B.28 exposes as services (§4);
* **Gate** - garage doors, gates, folding doors: the position is read-only until
  ``LC-R.5a-5`` confirms the write word and its orientation (§3, §4); ``stop`` is
  the library's ``gate_stop_command`` (``F#34``);
* **Window** - motorised windows: ``fullopen`` / ``fullclose`` /
  ``moveToPosition`` and an unconditional ``stop`` (``window_stop_command``,
  library ``LC-A.10-2``).

Nothing here decodes the protocol: every scale, flag and command word is the
library's (``aioloxone.controls.shading``, ``digital_value_is_on``). No state is
ever set from a command (``cover.md`` §2, ``foundation.md`` §3): position, tilt
and motion stay unknown until the Miniserver reports them, and a command is
sent even when the reported position already matches it (§8).
"""

from __future__ import annotations

from abc import abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final, cast

from aioloxone import Command
from aioloxone.controls.inputs import digital_value_is_on
from aioloxone.controls.shading import (
    CoverKind,
    Gate,
    Jalousie,
    JalousieAutoMode,
    MotionDirection,
    Window,
    gate_position_command,
    gate_stop_command,
    jalousie_auto_command,
    jalousie_auto_mode,
    jalousie_open_percent,
    jalousie_position_command,
    lamelle_command,
    raw_number,
    window_stop_command,
)
from homeassistant.components.cover import (
    ATTR_POSITION,
    ATTR_TILT_POSITION,
    CoverDeviceClass,
    CoverEntity,
    CoverEntityDescription,
    CoverEntityFeature,
)
from homeassistant.const import Platform
from homeassistant.exceptions import ServiceValidationError

from . import platform_setup
from .commands import async_send, loxone_command
from .const import DOMAIN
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

#: ``LC-R.5a-5`` (``cover.md`` §3/§4): whether a Gate accepts the library's
#: ``gate_position_command`` (``manualPosition/{p}``, 100 = open). **Open** - so a
#: gate's position is read-only: ``SET_POSITION`` is not advertised and a position
#: write is refused. When the check passes, this one flag opens the write.
GATE_POSITION_VERIFIED = False

# The frozen extra attributes of ``cover.md`` §6 (legacy spellings, ``LC-R.5a-11``).
ATTR_TARGET_POSITION: Final = "target_position"
ATTR_CURRENT_POSITION_LOXONE_STYLE: Final = "current_position_loxone_style"
ATTR_AUTOMATIC_TEXT: Final = "automatic_text"
ATTR_IS_SUN_AUTOMATION_ENABLED: Final = "is_sun_automation_enabled"
ATTR_SAFETY_ACTIVE: Final = "safety_active"
ATTR_MOVEMENT_LOCKED: Final = "movement_locked"
ATTR_PREVENT_OPEN: Final = "prevent_open"
ATTR_PREVENT_CLOSE: Final = "prevent_close"

#: The raw-scale attributes move with every travel step: on the state, not in the recorder.
_MOVING_ATTRIBUTES: Final = frozenset({ATTR_TARGET_POSITION, ATTR_CURRENT_POSITION_LOXONE_STYLE})

#: Stream names for the library-resolved automation states. They are not read by
#: state name - ``Jalousie.auto_state_uuid`` / ``auto_text_uuid`` resolve the
#: uuid - so the names carry a prefix no Loxone state name has.
_AUTO_STREAM: Final = "auto:"
_AUTO_TEXT_STREAM: Final = "auto-text:"

#: The library's cover kinds as Home Assistant device classes (``cover.md`` §5).
#: ``CoverKind.AWNING`` has no producer (``cover_kind`` never answers it) and so
#: no row: a kind without a row is no class, never a guess.
DEVICE_CLASSES: Final[Mapping[CoverKind, CoverDeviceClass]] = {
    CoverKind.BLIND: CoverDeviceClass.BLIND,
    CoverKind.SHUTTER: CoverDeviceClass.SHUTTER,
    CoverKind.CURTAIN: CoverDeviceClass.CURTAIN,
    CoverKind.GARAGE: CoverDeviceClass.GARAGE,
    CoverKind.GATE: CoverDeviceClass.GATE,
    CoverKind.DOOR: CoverDeviceClass.DOOR,
}

_BASE_FEATURES: Final = CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE | CoverEntityFeature.STOP
_TILT_FEATURES: Final = (
    CoverEntityFeature.OPEN_TILT | CoverEntityFeature.CLOSE_TILT | CoverEntityFeature.SET_TILT_POSITION
)
_FULLY_OPEN: Final = 100
_FULLY_CLOSED: Final = 0


# ----------------------------------------------------------------- helpers


def device_class_of(kind: CoverKind | None) -> CoverDeviceClass | None:
    """Map the library's ``cover_kind`` onto a device class; no kind, or an unmapped one, is no class (§5)."""
    return None if kind is None else DEVICE_CLASSES.get(kind)


def whole_percent(percent: float | None) -> int | None:
    """Round the library's open percent to Home Assistant's whole 0-100; ``None`` stays unknown."""
    return None if percent is None else round(percent)


def motion_flags(direction: MotionDirection | None) -> tuple[bool | None, bool | None]:
    """``(is_opening, is_closing)`` from a decoded motion; unknown while nothing was reported (§2)."""
    if direction is None:
        return None, None
    return direction is MotionDirection.OPENING, direction is MotionDirection.CLOSING


def has_tilt(control: Jalousie) -> bool:
    """Slats exist only on the blind animation with a ``shadePosition`` state (``cover.md`` §2, §4) [D p. 87-88]."""
    return control.cover_kind is CoverKind.BLIND and control.shade_position_state_uuid is not None


def has_sun_automation(control: Jalousie) -> bool:
    """Report a Jalousie *with Automatic* that has the automation state (``cover.md`` §4, ``select.md`` §3)."""
    return control.is_automatic and control.auto_state_uuid is not None


def _flag(value: RawValue | None) -> bool | None:
    """Decode a flag with the shared on/off decoder (``foundation.md`` §7); never arrived is ``None``."""
    return None if value is None else digital_value_is_on(value)


def _put(attributes: dict[str, Any], key: str, value: object) -> None:
    """Expose an attribute only once it carries information."""
    if value is not None:
        attributes[key] = value


def jalousie_attributes(control: Control, values: Mapping[str, RawValue]) -> Mapping[str, Any]:
    """Return the Jalousie's extras (``cover.md`` §6): raw-scale target and position, flags, automation.

    ``target_position`` and ``current_position_loxone_style`` are the raw 0-1
    Loxone numbers (0 = fully up), not open percents. On an automatic block
    ``is_sun_automation_enabled`` is ``autoActive`` decoded by the library's
    ``jalousie_auto_mode``; the control's ``mode`` state is never read.
    """
    attributes: dict[str, Any] = {}
    _put(attributes, ATTR_TARGET_POSITION, raw_number(values.get("targetPosition")))
    _put(attributes, ATTR_CURRENT_POSITION_LOXONE_STYLE, raw_number(values.get("position")))
    _put(attributes, ATTR_SAFETY_ACTIVE, _flag(values.get("safetyActive")))
    _put(attributes, ATTR_MOVEMENT_LOCKED, _flag(values.get("locked")))
    if isinstance(control, Jalousie) and has_sun_automation(control):
        if (auto := values.get(_AUTO_STREAM)) is not None:
            attributes[ATTR_IS_SUN_AUTOMATION_ENABLED] = jalousie_auto_mode(auto) is JalousieAutoMode.AUTO
        if isinstance(text := values.get(_AUTO_TEXT_STREAM), str):
            attributes[ATTR_AUTOMATIC_TEXT] = text
    return attributes


def gate_attributes(_control: Control, values: Mapping[str, RawValue]) -> Mapping[str, Any]:
    """Return the Gate's extras (``cover.md`` §6): ``prevent_open`` / ``prevent_close`` as booleans."""
    attributes: dict[str, Any] = {}
    _put(attributes, ATTR_PREVENT_OPEN, _flag(values.get("preventOpen")))
    _put(attributes, ATTR_PREVENT_CLOSE, _flag(values.get("preventClose")))
    return attributes


def window_attributes(_control: Control, values: Mapping[str, RawValue]) -> Mapping[str, Any]:
    """Return the Window's extra (``cover.md`` §6): ``target_position`` on the raw scale, like the Jalousie's."""
    attributes: dict[str, Any] = {}
    _put(attributes, ATTR_TARGET_POSITION, raw_number(values.get("targetPosition")))
    return attributes


# ----------------------------------------------------------------- entities


@dataclass(frozen=True, kw_only=True)
class LoxoneCoverDescription(LoxoneEntityDescription, CoverEntityDescription):
    """A Loxone cover."""


class LoxoneCover(LoxoneEntity, CoverEntity):
    """What every cover shares: motion and closed from reports only, the one send helper."""

    entity_description: LoxoneCoverDescription
    _unrecorded_attributes = frozenset(
        {
            *_MOVING_ATTRIBUTES,
            *SHARED_ATTRIBUTES,  # feature: diagnostics
        }
    )

    async def async_added_to_hass(self) -> None:
        """Register on the entry's runtime on top of the entity subscriptions (audit M6).

        The Jalousie actions validate the whole named target set through
        ``runtime.covers`` in ``services.py`` instead of the entity
        component's private instances; the handle goes through
        ``async_on_remove`` like every other subscription.
        """
        await super().async_added_to_hass()
        entity_id = self.entity_id
        self._runtime.covers[entity_id] = self

        def _unregister() -> None:
            self._runtime.covers.pop(entity_id, None)

        self.async_on_remove(_unregister)

    @property
    @abstractmethod
    def _motion(self) -> MotionDirection | None:
        """The decoded travel direction, ``None`` until reported (each control class decodes its own)."""

    @property
    def is_opening(self) -> bool | None:
        """Opening while the Miniserver reports it (``cover.md`` §2)."""
        return motion_flags(self._motion)[0]

    @property
    def is_closing(self) -> bool | None:
        """Closing while the Miniserver reports it (``cover.md`` §2)."""
        return motion_flags(self._motion)[1]

    @property
    def is_closed(self) -> bool | None:
        """Closed at open percent 0; unknown before the first position report (``cover.md`` §2, §8)."""
        position = self.current_cover_position
        return None if position is None else position == _FULLY_CLOSED

    async def _send(self, action: str) -> None:
        """Send one action segment through the one command path (``foundation.md`` §4)."""
        await async_send(self, Command(uuid=self.control.uuid_action, action=action))


class LoxoneJalousieCover(LoxoneCover):
    """A ``Jalousie`` (``cover.md`` §2-§6)."""

    control: Jalousie

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        control: Control,
        description: LoxoneEntityDescription,
        *,
        device_control: Control,
    ) -> None:
        """Bind the cover; features and device class come from the control's own states and details (§4, §5)."""
        super().__init__(entry, control, description, device_control=device_control)
        features = _BASE_FEATURES
        if self.control.position_state_uuid is not None:
            features |= CoverEntityFeature.SET_POSITION
        if has_tilt(self.control):
            features |= _TILT_FEATURES
        self._attr_supported_features = features
        self._attr_device_class = device_class_of(self.control.cover_kind)

    def _streams(self) -> dict[str, str]:
        """Read the described states plus the library-resolved automation state and text."""
        streams = super()._streams()
        if (auto := self.control.auto_state_uuid) is not None:
            streams[_AUTO_STREAM] = auto
        if (text := self.control.auto_text_uuid) is not None:
            streams[_AUTO_TEXT_STREAM] = text
        return streams

    @property
    def _motion(self) -> MotionDirection | None:
        """``up`` → opening, ``down`` → closing [D p. 87]; unknown while neither flag was reported."""
        up, down = self.values.get("up"), self.values.get("down")
        if up is None and down is None:
            return None
        return Jalousie.motion(up, down)

    @property
    def current_cover_position(self) -> int | None:
        """Home Assistant 100 = open from Loxone 0 = up (``jalousie_open_percent``; [O] 2026-09-10 sweep)."""
        return whole_percent(jalousie_open_percent(self.values.get("position")))

    @property
    def current_cover_tilt_position(self) -> int | None:
        """The slats on the same inversion (``Jalousie.slat_percent``); no tilt off the blind animation (§2)."""
        if not has_tilt(self.control):
            return None
        return whole_percent(Jalousie.slat_percent(self.values.get("shadePosition")))

    async def async_open_cover(self, **_kwargs: Any) -> None:
        """``FullUp`` [D p. 88]."""
        await self._send(self.control.open_command())

    async def async_close_cover(self, **_kwargs: Any) -> None:
        """``FullDown`` [D p. 88]."""
        await self._send(self.control.close_command())

    async def async_stop_cover(self, **_kwargs: Any) -> None:
        """``stop``: a stop, never a reversal (§3, §8) [D p. 89]."""
        await self._send(self.control.stop_command())

    @loxone_command
    async def async_set_cover_position(self, **kwargs: Any) -> None:
        """``manualPosition/{100 - p}`` through the library's one inversion (``jalousie_position_command``)."""
        await self._send(jalousie_position_command(kwargs[ATTR_POSITION]))

    @loxone_command
    async def async_set_cover_tilt_position(self, **kwargs: Any) -> None:
        """Send a **bare** ``manualLamelle/{100 - tilt}``: the module-level builder, ``jitter=0`` (§3, owner Q1)."""
        await self._send(lamelle_command(kwargs[ATTR_TILT_POSITION], jitter=0))

    async def async_open_cover_tilt(self, **_kwargs: Any) -> None:
        """Slats horizontal: tilt 100, sent bare (``manualLamelle/0``)."""
        await self._send(lamelle_command(_FULLY_OPEN, jitter=0))

    async def async_close_cover_tilt(self, **_kwargs: Any) -> None:
        """Slats vertical: tilt 0, sent bare (``manualLamelle/100``)."""
        await self._send(lamelle_command(_FULLY_CLOSED, jitter=0))

    # --------------------------------------- entity methods (services: WP-B.28)

    async def async_enable_sun_automation(self) -> None:
        """Switch the sun automation on: ``auto`` (``jalousie_auto_command``, ``select.md`` §3)."""
        await self._send_auto(JalousieAutoMode.AUTO)

    async def async_disable_sun_automation(self) -> None:
        """Switch the sun automation off: ``NoAuto`` (``jalousie_auto_command``)."""
        await self._send_auto(JalousieAutoMode.OFF)

    async def async_quick_shade(self) -> None:
        """Move once to the shade position: ``shade``; a blind with slats only (``cover.md`` §4)."""
        if not has_tilt(self.control):
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="quick_shade_unsupported")
        await self._send_auto(JalousieAutoMode.SHADE)

    async def _send_auto(self, mode: JalousieAutoMode) -> None:
        """Refuse a Jalousie without the automatic, then send the library's automation word (§4)."""
        if not has_sun_automation(self.control):
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="sun_automation_unsupported")
        # The builder answers ``None`` only for an empty mode; every ``JalousieAutoMode`` has its word.
        await self._send(cast("str", jalousie_auto_command(mode)))


class LoxoneGateCover(LoxoneCover):
    """A ``Gate`` (``cover.md`` §2-§6): read-only position until ``LC-R.5a-5``."""

    control: Gate

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        control: Control,
        description: LoxoneEntityDescription,
        *,
        device_control: Control,
    ) -> None:
        """Bind the cover; ``SET_POSITION`` only behind :data:`GATE_POSITION_VERIFIED` (§4)."""
        super().__init__(entry, control, description, device_control=device_control)
        features = _BASE_FEATURES
        if GATE_POSITION_VERIFIED and self.control.position_state_uuid is not None:
            features |= CoverEntityFeature.SET_POSITION
        self._attr_supported_features = features
        self._attr_device_class = device_class_of(self.control.cover_kind)

    @property
    def _motion(self) -> MotionDirection | None:
        """``active`` -1 closing, 0 idle, 1 opening [D p. 68]; unknown until reported."""
        active = self.values.get("active")
        return None if active is None else Gate.motion(active)

    @property
    def current_cover_position(self) -> int | None:
        """1 = open already: not inverted (``Gate.open_percent``) [D p. 68]."""
        return whole_percent(Gate.open_percent(self.values.get("position")))

    async def async_open_cover(self, **_kwargs: Any) -> None:
        """``open`` [D p. 68]."""
        await self._send(self.control.open_command())

    async def async_close_cover(self, **_kwargs: Any) -> None:
        """``close`` [D p. 68]."""
        await self._send(self.control.close_command())

    async def async_stop_cover(self, **_kwargs: Any) -> None:
        """Send the library's ``gate_stop_command``: halt, never reverse (``F#34``)."""
        await self._send(gate_stop_command())

    @loxone_command
    async def async_set_cover_position(self, **kwargs: Any) -> None:
        """Refused until ``LC-R.5a-5`` passes; then the library's ``gate_position_command`` (§3)."""
        if not GATE_POSITION_VERIFIED:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="gate_position_unverified")
        await self._send(gate_position_command(kwargs[ATTR_POSITION]))


class LoxoneWindowCover(LoxoneCover):
    """A motorised ``Window`` (``cover.md`` §2-§6)."""

    control: Window
    _attr_device_class = CoverDeviceClass.WINDOW

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        control: Control,
        description: LoxoneEntityDescription,
        *,
        device_control: Control,
    ) -> None:
        """Bind the cover; ``SET_POSITION`` when the window reports a position (§4)."""
        super().__init__(entry, control, description, device_control=device_control)
        features = _BASE_FEATURES
        if self.control.position_state_uuid is not None:
            features |= CoverEntityFeature.SET_POSITION
        self._attr_supported_features = features

    @property
    def _motion(self) -> MotionDirection | None:
        """``direction`` -1 closing, 0 idle, 1 opening [D p. 141]; unknown until reported."""
        direction = self.values.get("direction")
        return None if direction is None else Window.motion(direction)

    @property
    def current_cover_position(self) -> int | None:
        """0 = closed, 1 = open: not inverted (``Window.open_percent``) [D p. 141]."""
        return whole_percent(Window.open_percent(self.values.get("position")))

    async def async_open_cover(self, **_kwargs: Any) -> None:
        """``fullopen`` [D p. 142]."""
        await self._send(self.control.open_command())

    async def async_close_cover(self, **_kwargs: Any) -> None:
        """``fullclose`` [D p. 142]."""
        await self._send(self.control.close_command())

    async def async_stop_cover(self, **_kwargs: Any) -> None:
        """Send the library's ``window_stop_command``, unconditionally (library ``LC-A.10-2``)."""
        await self._send(window_stop_command())

    @loxone_command
    async def async_set_cover_position(self, **kwargs: Any) -> None:
        """``moveToPosition/{p}``, 0 = closed [D p. 142]."""
        await self._send(self.control.position_command(kwargs[ATTR_POSITION]))


# ------------------------------------------------------------------------ rows


SCHEMAS: tuple[ControlSchema, ...] = (
    ControlSchema(
        control_types=frozenset({Jalousie.loxone_type}),
        platform=Platform.COVER,
        description=LoxoneCoverDescription(
            key="jalousie",
            state_keys=("position", "shadePosition", "up", "down", "targetPosition", "safetyActive", "locked"),
            attrs_fn=jalousie_attributes,
            writes=True,
            primary=True,
        ),
        entity_cls=LoxoneJalousieCover,
    ),
    ControlSchema(
        control_types=frozenset({Gate.loxone_type}),
        platform=Platform.COVER,
        description=LoxoneCoverDescription(
            key="gate",
            state_keys=("position", "active", "preventOpen", "preventClose"),
            attrs_fn=gate_attributes,
            writes=True,
            primary=True,
        ),
        entity_cls=LoxoneGateCover,
    ),
    ControlSchema(
        control_types=frozenset({Window.loxone_type}),
        platform=Platform.COVER,
        description=LoxoneCoverDescription(
            key="window",
            state_keys=("position", "direction", "targetPosition"),
            attrs_fn=window_attributes,
            writes=True,
            primary=True,
        ),
        entity_cls=LoxoneWindowCover,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: LoxoneConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Build this platform's entities from the registry."""
    await platform_setup.async_setup_platform(hass, entry, async_add_entities, Platform.COVER)
