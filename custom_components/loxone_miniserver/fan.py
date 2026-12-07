"""The ``fan`` platform (WP-B.10, ``docs/spec/entities/fan.md``).

One fan per ``Ventilation`` control, the main entity of its device (``fan.md``
§1, ``foundation.md`` §1-§2). The model is the one the hardware showed, not the
legacy one (``F#2``, ``F#3``; ``docs/decisions/B.10-ventilation-model.md``):

* **percentage** is the ``speed`` state, read through the library's
  ``ventilation_speed``; unknown until reported, never 0 for "unknown" (§2);
* a **percentage write** is the timed override
  ``setTimer/{interval}/{speed}/{modeId}/-1`` (``Ventilation.command_timer``):
  the interval is the entry option ``fan_override_duration``, the mode id is the
  block's **own current** ``mode`` state, and an unknown or unlisted mode id
  refuses the write instead of inventing one (§2) [D p. 141; O ``F#3``];
* **presets** are the block's ``details.timerProfiles`` under the installer's
  own names (``Ventilation.command_preset``), plus the permanent ``automatic``
  preset (``command_automatic`` → ``setTimer/0``); the current preset follows
  ``activeTimerProfile`` through ``VentilationTimerState`` (§3) [D p. 136-141];
* **on/off** is the reported speed (above 0 on, exactly 0 off); ``TURN_ON`` and
  ``TURN_OFF`` are **not advertised** until ``LC-R.5a-3`` shows a durable stop
  (§4), so ``turn_on`` / ``turn_off`` are not implemented here at all.

The airflow modes (``details.modes``) are configuration, never presets and never
commanded: ``setMode`` does nothing on hardware (``F#2``). Every other ventilation
reading is a sensor (``sensor.md`` §2.8, WP-B.11) or the presence binary sensor
(WP-B.13); the fan keeps no shadow attributes (§5). Nothing here decodes the
protocol: every scale, sentinel and command word is the library's
(``aioloxone.controls.climate``).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, cast

from aioloxone import Command
from aioloxone.controls.climate import (
    VENTILATION_MANUAL_PROFILE,
    Ventilation,
    VentilationPreset,
    VentilationTimerState,
    ventilation_mode_name,
    ventilation_speed,
)
from homeassistant.components.fan import FanEntity, FanEntityDescription, FanEntityFeature
from homeassistant.const import Platform
from homeassistant.exceptions import ServiceValidationError

from . import platform_setup
from .commands import async_send, loxone_command
from .const import (
    CONF_FAN_OVERRIDE_DURATION,
    DEFAULT_FAN_OVERRIDE_DURATION,
    DOMAIN,
    FAN_OVERRIDE_MAX,
    FAN_OVERRIDE_MIN,
)
from .entity import LoxoneEntity, LoxoneEntityDescription
from .registry import ControlSchema

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from aioloxone.structure import Control
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .entity import RawValue
    from .runtime import LoxoneConfigEntry

#: commands are serialised per platform; the latency is the accepted cost (``foundation.md`` §3, owner decision O2).
PARALLEL_UPDATES = 1

#: The permanent preset that returns the block to automatic (``setTimer/0``, ``fan.md`` §3); translated.
PRESET_AUTOMATIC: Final = "automatic"

_SPEED: Final = "speed"
_MODE: Final = "mode"
_TIMER_PROFILE: Final = "activeTimerProfile"


# ----------------------------------------------------------------- reads


def fan_percentage(values: Mapping[str, RawValue]) -> int | None:
    """Return the ``speed`` state as 0-100, or ``None`` until a readable value arrived (``fan.md`` §2).

    The library's ``ventilation_speed`` clamps and rounds; a non-numeric or
    non-finite value is unknown, never 0 [D p. 139-140].
    """
    if _SPEED not in values:
        return None
    return ventilation_speed(values[_SPEED])


def fan_is_on(values: Mapping[str, RawValue]) -> bool | None:
    """On above 0 %, off at exactly 0 % (``0`` and ``"0"`` alike), unknown before the first report (``fan.md`` §4)."""
    speed = fan_percentage(values)
    if speed is None:
        return None
    return speed > 0


def preset_labels(presets: Sequence[VentilationPreset]) -> dict[str, VentilationPreset]:
    """Label each timer profile with the installer's own name, once (``fan.md`` §3, ADR B.10 §3).

    Home Assistant addresses a preset by its text, so every label must be unique
    and must not be the permanent ``automatic`` preset. The first profile with a
    given name keeps it verbatim. A profile whose name is empty, repeats an
    earlier one or *is* ``automatic`` is labelled ``"<name> #<index>"``
    (``"#<index>"`` when unnamed); a fallback never takes a label already given
    **or any installer name of a later profile** — it grows another
    ``" #<index>"`` until it is free. Every profile stays selectable, none is
    dropped or merged. List order is the profile index.
    """
    reserved = {preset.name for preset in presets if preset.name and preset.name != PRESET_AUTOMATIC}
    labels: dict[str, VentilationPreset] = {}
    for preset in presets:
        label = preset.name
        if not label or label == PRESET_AUTOMATIC or label in labels:
            label = f"{preset.name} #{preset.index}".strip()
            while label in labels or label in reserved or label == PRESET_AUTOMATIC:
                label = f"{label} #{preset.index}"
        labels[label] = preset
    return labels


def current_preset(control: Control, values: Mapping[str, RawValue]) -> str | None:
    """Decode ``activeTimerProfile`` into a preset label (``fan.md`` §3) [D p. 139-140].

    * ``-2`` no timer → ``automatic``;
    * ``-1`` a manual timer (the app's, or this entity's speed write) → no preset:
      the percentage tells the level;
    * ``-3`` another operator is changing settings → no preset;
    * any profile index — **0 included**, never a truthiness test — → that
      profile's label; an index the block does not list → no preset.

    Unknown before the first report.
    """
    if _TIMER_PROFILE not in values:
        return None
    ventilation = cast("Ventilation", control)
    decoded = ventilation.decode(_TIMER_PROFILE, values[_TIMER_PROFILE])
    if decoded == VentilationTimerState.NO_TIMER.name:
        return PRESET_AUTOMATIC
    if not isinstance(decoded, int) or isinstance(decoded, bool):
        return None  # MANUAL, SOMEONE_CHANGING_SETTINGS, or unreadable
    for label, preset in preset_labels(ventilation.presets).items():
        if preset.index == decoded:
            return label
    return None


def current_mode_id(control: Control, values: Mapping[str, RawValue]) -> int:
    """Return the block's own current airflow-mode id, or refuse (``fan.md`` §2).

    The override's ``{modeId}`` is never a literal: a wrong id turns a speed
    change into an airflow-mode change. Refused with a translated
    ``ServiceValidationError`` when the ``mode`` state has not been reported (or
    is unreadable), and when the reported id is not one of the block's
    ``details.modes`` (the library would refuse it too; this names the reason).
    """
    ventilation = cast("Ventilation", control)
    mode_id = ventilation.decode(_MODE, values[_MODE]) if _MODE in values else None
    if not isinstance(mode_id, int) or isinstance(mode_id, bool):
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="ventilation_mode_unknown")
    if ventilation_mode_name(ventilation.details, mode_id) is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="ventilation_mode_not_listed",
            translation_placeholders={"mode": str(mode_id)},
        )
    return mode_id


def override_seconds(entry: LoxoneConfigEntry) -> int:
    """Return the override interval: the option ``fan_override_duration`` (``storage-layout.md`` §1, ``fan.md`` §2).

    Clamped into the option's own bounds (60 … 86 400 s): the options form
    enforces them, but a stored value that bypassed it must never become an
    interval of 0 — ``setTimer/0/…`` has no documented meaning [D p. 141 names
    only the bare ``setTimer/0``].
    """
    value = int(entry.options.get(CONF_FAN_OVERRIDE_DURATION, DEFAULT_FAN_OVERRIDE_DURATION))
    return min(max(value, FAN_OVERRIDE_MIN), FAN_OVERRIDE_MAX)


def sendable_preset(preset: VentilationPreset, label: str) -> VentilationPreset:
    """Return ``preset`` when ``setTimer`` can be built from it; refuse with a translated reason otherwise.

    A profile is still **offered** (it is the installer's, and the app may run
    it, so the fan must be able to show it as the active preset), but one
    whose ``interval`` is not a positive number — absent is ``None``, never
    ``0`` — or that has no ``defaultMode`` or ``speed.value`` cannot be sent:
    an interval of 0 would send the undocumented ``setTimer/0/…`` (only the
    bare ``setTimer/0`` is documented [D p. 141]), and the library refuses a
    missing mode or speed with a generic argument error. The refusal names the
    profile and the missing detail; nothing is sent (ADR B.10 §3).
    """
    missing = None
    if preset.interval_seconds is None or preset.interval_seconds <= 0:
        missing = "interval"
    elif preset.default_mode is None:
        missing = "defaultMode"
    elif preset.speed_percent is None:
        missing = "speed.value"
    if missing is not None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="ventilation_profile_incomplete",
            translation_placeholders={"profile": label, "detail": missing},
        )
    return preset


# --------------------------------------------------------------- entities


@dataclass(frozen=True, kw_only=True)
class LoxoneFanDescription(LoxoneEntityDescription, FanEntityDescription):
    """A Loxone ventilation fan: it reads speed, airflow mode and timer profile, and writes."""

    writes: bool = True


class LoxoneVentilationFan(LoxoneEntity, FanEntity):
    """A ``Ventilation`` block as a fan (``fan.md`` §1-§4); state is read back, never set from a command."""

    entity_description: LoxoneFanDescription
    #: No ``TURN_ON`` / ``TURN_OFF`` until ``LC-R.5a-3`` (``fan.md`` §4); speed and presets only.
    _attr_supported_features = FanEntityFeature.SET_SPEED | FanEntityFeature.PRESET_MODE

    @property
    def ventilation(self) -> Ventilation:
        """The typed control."""
        return cast("Ventilation", self.control)

    @property
    def percentage(self) -> int | None:
        """The reported ``speed``; ``None`` (unknown) before the first report."""
        return fan_percentage(self.values)

    @property
    def is_on(self) -> bool | None:
        """Speed alone decides — never the preset (``fan.md`` §4)."""
        return fan_is_on(self.values)

    @property
    def preset_modes(self) -> list[str]:
        """``automatic`` first, then the block's timer profiles in index order (``fan.md`` §3)."""
        return [PRESET_AUTOMATIC, *preset_labels(self.ventilation.presets)]

    @property
    def preset_mode(self) -> str | None:
        """The preset ``activeTimerProfile`` names, or ``None`` (``fan.md`` §3)."""
        return current_preset(self.control, self.values)

    @loxone_command
    async def async_set_percentage(self, percentage: int) -> None:
        """Send the timed override at ``percentage`` — 0 % included, which also reverts (``fan.md`` §2, §4)."""
        mode_id = current_mode_id(self.control, self.values)
        action = self.ventilation.command_timer(
            override_seconds(self.entry), percentage, mode_id, VENTILATION_MANUAL_PROFILE
        )
        await self._send(action)

    @loxone_command
    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """``automatic`` → ``setTimer/0``; a profile → its own interval, speed and default mode (``fan.md`` §3).

        Home Assistant has already refused a name that is not in
        :attr:`preset_modes`.
        """
        if preset_mode == PRESET_AUTOMATIC:
            await self._send(self.ventilation.command_automatic())
            return
        preset = sendable_preset(preset_labels(self.ventilation.presets)[preset_mode], preset_mode)
        await self._send(self.ventilation.command_preset(preset))

    async def _send(self, action: str) -> None:
        """One command at the control address through the one command path (``foundation.md`` §4)."""
        await async_send(self, Command(uuid=self.control.uuid_action, action=action))


SCHEMAS: tuple[ControlSchema, ...] = (
    ControlSchema(
        control_types=frozenset({Ventilation.loxone_type}),
        platform=Platform.FAN,
        description=LoxoneFanDescription(
            key="ventilation",
            translation_key="ventilation",
            state_keys=(_SPEED, _MODE, _TIMER_PROFILE),
            primary=True,
        ),
        entity_cls=LoxoneVentilationFan,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: LoxoneConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Build this platform's entities from the registry."""
    await platform_setup.async_setup_platform(hass, entry, async_add_entities, Platform.FAN)
