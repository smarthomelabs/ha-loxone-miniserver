"""The ``climate`` platform (WP-B.9, ``docs/spec/entities/climate.md``).

Three controls, one climate entity each, every one the main entity of its own
device (``climate.md`` §1-§3, ``foundation.md`` §1-§2):

* **IRoomControllerV2** - the intelligent room controller: HVAC modes from
  ``details.possibleCapabilities`` (``capability_modes``, the safe superset when
  the mask is missing), one write table per HVAC mode (§1.1), presets from the
  controller's own timer modes plus "Schedule" and a read-only "Custom" (§1.4),
  targets per active mode with every write planned by the library
  (``set_temperature_plan``, §1.3) and ``hvac_action`` from the window, prepare
  and current-mode states (§1.5);
* **IRoomController** - the legacy controller: service mode 1 is off, the 0-6
  mode table otherwise (§2). Its command forms are open (``F#4``, library
  ``LC-A.11-4``), so it ships **read-only** behind
  :data:`LEGACY_ROOM_CONTROLLER_VERIFIED`, as the spec asks (§2);
* **AcControl** - the air-conditioning unit: power from ``status``, the modes,
  fan speeds and airflows the control publishes (§3).

Nothing here decodes the protocol: codes, packed temperatures, capability bits,
override commands and the set-temperature plan are the library's
(``aioloxone.controls.climate``); the temperature unit is the library's
whole-token rule (``aioloxone.structure.units.temperature_unit``,
``foundation.md`` §6). The HVAC mode tables below are the spec's presentation
onto Home Assistant's vocabulary, written once per family so a write always
reads back as the mode the owner picked (§6 read/write symmetry). Every
temperature is reported through the Home Assistant 2026.11 ``native_*``
properties in the Miniserver's own unit (§1.5) [D - HA
contributors.home-assistant.io/blog/2026/10/08/climate-native-temperature/].
No state is ever set from a command (§6): mode, preset and targets stay what the
Miniserver last reported.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

from aioloxone import Command
from aioloxone.controls.climate import (
    AcControl,
    AcControlMode,
    ActiveMode,
    ActiveState,
    ClimateMode,
    ClimateTargetState,
    IRoomController,
    IRoomControllerV2,
    NamedMode,
    OperatingMode,
    ac_action,
    ac_climate_mode,
    capability_modes,
    named_mode_id,
    named_mode_name,
    parse_named_modes,
    parse_override_entries,
)
from aioloxone.controls.daytimer import Daytimer, IRCDaytimer, IRCV2Daytimer, PoolDaytimer
from aioloxone.controls.inputs import digital_value_is_on
from aioloxone.structure.units import TemperatureUnit, temperature_unit
from homeassistant.components.climate import (
    ATTR_HVAC_MODE,
    ATTR_TARGET_TEMP_HIGH,
    ATTR_TARGET_TEMP_LOW,
    ClimateEntity,
    ClimateEntityDescription,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, Platform, UnitOfTemperature
from homeassistant.exceptions import ServiceValidationError

from . import platform_setup
from .commands import async_send, loxone_command
from .const import CLIMATE_AUTO_MODES, CONF_CLIMATE_AUTO_MODE, DEFAULT_CLIMATE_AUTO_MODE, DOMAIN
from .entity import LoxoneEntity, LoxoneEntityDescription
from .registry import ControlSchema, nothing_built

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from aioloxone.structure import Control
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .entity import RawValue
    from .runtime import LoxoneConfigEntry

_LOGGER = logging.getLogger(__name__)

#: commands are serialised per platform; the latency is the accepted cost (``foundation.md`` §3, owner decision O2).
PARALLEL_UPDATES = 1

#: ``F#4`` / library ``LC-A.11-4`` (``climate.md`` §2): whether the legacy room
#: controller's ``service/{n}``, ``mode/{n}`` and ``settemp/{id}/{t}`` forms are
#: confirmed on hardware. **Open** - so the legacy controller ships read-only, as
#: the spec asks: no ``TURN_ON``/``TURN_OFF`` and every write refused. When the
#: check passes, this one flag opens the write table below.
LEGACY_ROOM_CONTROLLER_VERIFIED = False

#: ``LC-I.G11-2`` (blocking, ``climate.md`` §1.1): whether ``heat`` / ``cool`` on a
#: room controller V2 should send the manual codes 4 / 5 of
#: :data:`IRC_HVAC_TO_MODE`. **Open** - so the two writes are refused with
#: ``heat_cool_write_unverified``; ``heat`` and ``cool`` stay offered and read
#: (a controller set to manual heating in the app still shows ``heat``). When the
#: check passes, this one flag opens the two rows; if it fails, the table changes.
IRC_HEAT_COOL_WRITES_VERIFIED = False

#: The two preset keys this platform adds to a room controller's timer modes
#: (``climate.md`` §1.4); translated through ``state_attributes.preset_mode``.
PRESET_SCHEDULE: Final = "schedule"
PRESET_CUSTOM: Final = "custom"

# The extra attributes of ``climate.md`` §4: raw codes, never a decoded label.
ATTR_OPERATING_MODE: Final = "operating_mode"
ATTR_ACTIVE_MODE: Final = "active_mode"
ATTR_SERVICE_MODE: Final = "service_mode"
ATTR_OPERATING_MODE_NAME: Final = "operating_mode_name"

#: The advertised step in the control's unit (``climate.md`` §1.3: Home Assistant's
#: own UI validation value, not a documented resolution of the offsets).
TARGET_STEP: Final = 0.5

#: The fallback span when the structure file gives no limits, **in the control's
#: unit** (``climate.md`` §1.3) [I] -> ``LC-R.5a-15``: 5-40 °C, or its Fahrenheit
#: equivalent, so a Fahrenheit controller is not locked out.
FALLBACK_SPAN: Final[Mapping[TemperatureUnit, tuple[float, float]]] = {
    TemperatureUnit.CELSIUS: (5.0, 40.0),
    TemperatureUnit.FAHRENHEIT: (41.0, 104.0),
}

#: The library's temperature unit as Home Assistant's (the same symbols).
HA_UNITS: Final[Mapping[TemperatureUnit, UnitOfTemperature]] = {
    TemperatureUnit.CELSIUS: UnitOfTemperature.CELSIUS,
    TemperatureUnit.FAHRENHEIT: UnitOfTemperature.FAHRENHEIT,
}

# ----------------------------------------------------------------- the tables

# Reading a mode is the library's ``climate_mode`` (owner ruling 2026-11-11,
# owner patch 45): every automatic code reads ``auto`` - heating right now is the
# action, not the mode - and the manual codes read ``heat_cool`` / ``heat`` /
# ``cool``; the legacy controller's service mode 1 reads ``off``.

#: Room controller V2, write (``climate.md`` §1.1), every row but ``auto`` (the
#: registered option). ``off`` is the documented off value [D p. 74];
#: ``heat_cool`` is manual heating and cooling [D]; ``heat`` / ``cool`` send the
#: **manual** codes 4 / 5 rather than the automatic heat-only / cool-only 1 / 2:
#: the choice is [I] -> ``LC-I.G11-2``, and this table is its one flip point.
IRC_HVAC_TO_MODE: Final[Mapping[HVACMode, OperatingMode]] = {
    HVACMode.OFF: OperatingMode.OFF,
    HVACMode.HEAT_COOL: OperatingMode.MANUAL_HEAT_COOL,
    HVACMode.HEAT: OperatingMode.MANUAL_HEAT,
    HVACMode.COOL: OperatingMode.MANUAL_COOL,
}

#: The safe superset when ``possibleCapabilities`` is missing or unreadable (§1.1).
SAFE_SUPERSET: Final = (HVACMode.OFF, HVACMode.AUTO, HVACMode.HEAT, HVACMode.COOL, HVACMode.HEAT_COOL)


_AC_BASE_FEATURES: Final = (
    ClimateEntityFeature.TARGET_TEMPERATURE | ClimateEntityFeature.TURN_ON | ClimateEntityFeature.TURN_OFF
)

#: The library's AC "on" reading for its two AC tables (``status`` 1 = on [D p. 151]).
_AC_ON: Final = 1

# ----------------------------------------------------------------- helpers


def number(value: RawValue | None) -> float | None:
    """Return a reported number, or ``None``; 0 is a value (``climate.md`` §6), text that is no number is nothing."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(value)
    except ValueError:
        return None


def code(value: RawValue | None) -> int | None:
    """Return a reported whole code (a mode, an index), or ``None``; a fractional value is no code."""
    reading = number(value)
    if reading is None or not reading.is_integer():
        return None
    return int(reading)


def fallback_span(unit: TemperatureUnit) -> tuple[float, float]:
    """Return the permissive span in ``unit`` (``climate.md`` §1.3) [I] -> ``LC-R.5a-15``."""
    return FALLBACK_SPAN[unit]


def irc_write_mode(mode: HVACMode, auto_mode: object) -> OperatingMode | None:
    """Return the ``setOperatingMode`` code for an HVAC mode (``climate.md`` §1.1), ``None`` when it has none.

    ``auto`` is the owner's registered option ``climate_auto_mode`` (0, 1 or 2;
    any other stored value falls back to the default 0); the other rows are
    :data:`IRC_HVAC_TO_MODE`. ``dry`` and ``fan_only`` have no row: nothing is
    sent rather than a different mode.
    """
    if mode is HVACMode.AUTO:
        chosen = auto_mode if auto_mode in CLIMATE_AUTO_MODES else DEFAULT_CLIMATE_AUTO_MODE
        return OperatingMode.from_code(chosen)
    return IRC_HVAC_TO_MODE.get(mode)


def irc_hvac_modes(control: IRoomControllerV2) -> list[HVACMode]:
    """Return the offered HVAC modes from ``details.possibleCapabilities`` (``climate.md`` §1.1) [D p. 73].

    The library's ``capability_modes`` reads the mask; a single-comfort
    controller cannot hold a range, so it gets no ``heat_cool``. A mask the
    library cannot read (missing, or not a number) is the safe superset.
    """
    single = control.typed_details.single_comfort_temperature
    modes = capability_modes(control.details.get("possibleCapabilities"), range_allowed=not single)
    if not modes:
        # The library's own source order (``IRoomControllerV2.range_possible``): the
        # configured mask, else a runtime ``capabilities`` mask delivered inline. A
        # role that names a uuid is no mask, and ``capability_modes`` reads it as none.
        modes = capability_modes(control.states.get("capabilities"), range_allowed=not single)
    if not modes:
        return [mode for mode in SAFE_SUPERSET if not (single and mode is HVACMode.HEAT_COOL)]
    return [HVACMode(mode.value) for mode in modes]


def economy_targets(
    comfort: float | None, comfort_cool: float | None, min_offset: float | None, max_offset: float | None
) -> tuple[float | None, float | None]:
    """Return the economy window's low and high targets (``climate.md`` §1.3).

    The offsets are non-negative deviations: economy heats ``comfort -
    absentMinOffset`` and cools ``comfortCool + absentMaxOffset`` [D p. 75 names,
    p. 78 "offsets"]; that the *streamed* states carry that sign is [I] ->
    ``LC-I.G11-1``, and this helper is its one flip point. A single-comfort
    controller has no cooling comfort value, so the comfort value is the
    reference on both sides (the library plans the writes the same way).
    """
    cool_reference = comfort_cool if comfort_cool is not None else comfort
    low = None if comfort is None or min_offset is None else comfort - min_offset
    high = None if cool_reference is None or max_offset is None else cool_reference + max_offset
    return low, high


def irc_targets(active: ActiveState | None, values: Mapping[str, RawValue]) -> tuple[float | None, float | None]:
    """Return the low and high target of the active mode (``climate.md`` §1.3); unknown while nothing decides.

    Comfort: the two comfort values; economy: :func:`economy_targets`; building
    protection: the frost and heat protection temperatures (shown, never
    written - library ``LC-A.11-7``); manual: ``tempTarget`` on both sides; a
    packed custom temperature: its unpacked value on both sides [D p. 75-76].
    """
    if active is None or (active.custom is None and active.mode is None):
        return None, None
    if active.custom is not None:
        return active.custom.temperature, active.custom.temperature
    comfort = number(values.get("comfortTemperature"))
    comfort_cool = number(values.get("comfortTemperatureCool"))
    manual = number(values.get("tempTarget"))
    windows: dict[ActiveMode, tuple[float | None, float | None]] = {
        ActiveMode.COMFORT: (comfort, comfort_cool if comfort_cool is not None else comfort),
        ActiveMode.ECONOMY: economy_targets(
            comfort, comfort_cool, number(values.get("absentMinOffset")), number(values.get("absentMaxOffset"))
        ),
        ActiveMode.BUILDING_PROTECT: (
            number(values.get("frostProtectTemperature")),
            number(values.get("heatProtectTemperature")),
        ),
        ActiveMode.MANUAL: (manual, manual),
    }
    return (None, None) if active.mode is None else windows.get(active.mode, (None, None))


def irc_action(values: Mapping[str, RawValue]) -> HVACAction | None:
    """Return what the room controller is doing (``climate.md`` §1.5) [D p. 75-76 state names; precedence S].

    An open window reads idle; a prepare state of heating up reads preheating,
    cooling down reads cooling (Home Assistant has no pre-cooling action);
    otherwise off in the off mode and idle in any other. Unknown until the
    window, the prepare state or the current mode was reported.
    """
    window = values.get("openWindow")
    if window is not None and digital_value_is_on(window):
        return HVACAction.IDLE
    prepare = code(values.get("prepareState"))
    if prepare == 1:
        return HVACAction.PREHEATING
    if prepare == -1:
        return HVACAction.COOLING
    current = OperatingMode.from_code(values.get("currentMode"))
    if current is OperatingMode.OFF:
        return HVACAction.OFF
    if current is not None or prepare is not None:
        return HVACAction.IDLE
    return None


def is_overridden(values: Mapping[str, RawValue]) -> bool:
    """Whether an override runs, for the "Schedule" preset (``climate.md`` §1.4) [I] -> ``F#32``.

    An entry in ``overrideEntries`` or a non-zero ``overrideReason`` [D p. 74];
    what ``stopOverride`` does for the non-timer reasons is ``F#32`` (library
    ``LC-A.11-5``). Nothing reported reads as not overridden, so the preset
    still does something (``setOperatingMode/0``).
    """
    entries = values.get("overrideEntries")
    if entries is not None and parse_override_entries(entries):
        return True
    reason = code(values.get("overrideReason"))
    return reason is not None and reason != 0


def ac_known_mode(mode: int | None) -> bool:
    """Whether a reported AC ``mode`` is one of the documented 1-5 [D p. 151]."""
    return mode is not None and any(int(member) == mode for member in AcControlMode)


#: The optional AC modes a unit offers only when its published list names them.
AC_OPTIONAL_MODES: Final = frozenset({HVACMode.DRY, HVACMode.FAN_ONLY})


def ac_hvac_modes(operating_modes: Iterable[NamedMode], *, unreadable: bool = False) -> list[HVACMode]:
    """``off`` plus the modes the unit publishes in ``operatingmodes`` (``climate.md`` §3) [D p. 151].

    A published id maps through the library's AC table (the 1-5 meanings are
    [I] -> ``LC-R.5a-18`` / library ``LC-A.11-2``); an id outside the table is
    skipped, never guessed. No published list offers the documented 1-5 range. A
    list that *was* published but does not parse (``unreadable``: plain names,
    say) offers that range **without** ``dry`` and ``fan_only``: those are the
    optional features a unit may lack, and offering one it lacks would send a mode
    it cannot run; automatic, heating and cooling stay, so the unit stays usable.
    """
    ids: list[object] = [entry.id for entry in operating_modes] or [int(member) for member in AcControlMode]
    modes = [HVACMode.OFF]
    for identifier in ids:
        mode = ac_climate_mode(_AC_ON, identifier)
        if mode is not ClimateMode.OFF and HVACMode(mode.value) not in modes:
            modes.append(HVACMode(mode.value))
    if unreadable:
        return [mode for mode in modes if mode not in AC_OPTIONAL_MODES]
    return modes


def ac_mode_code(mode: HVACMode) -> int | None:
    """Return the ``setMode`` number for an HVAC mode: the library's read table, inverted (§3, §6 symmetry)."""
    for member in AcControlMode:
        if ac_climate_mode(_AC_ON, int(member)).value == mode.value:
            return int(member)
    return None


def _put(attributes: dict[str, Any], key: str, value: object) -> None:
    """Expose an attribute only once it carries information."""
    if value is not None:
        attributes[key] = value


def irc_attributes(_control: Control, values: Mapping[str, RawValue]) -> Mapping[str, Any]:
    """Return the room controller's raw operating and active mode codes (``climate.md`` §4)."""
    attributes: dict[str, Any] = {}
    _put(attributes, ATTR_OPERATING_MODE, code(values.get("operatingMode")))
    _put(attributes, ATTR_ACTIVE_MODE, code(values.get("activeMode")))
    return attributes


def legacy_attributes(_control: Control, values: Mapping[str, RawValue]) -> Mapping[str, Any]:
    """Return the legacy controller's raw mode and service mode codes (``climate.md`` §4)."""
    attributes: dict[str, Any] = {}
    _put(attributes, ATTR_OPERATING_MODE, code(values.get("mode")))
    _put(attributes, ATTR_SERVICE_MODE, code(values.get("serviceMode")))
    return attributes


def ac_attributes(_control: Control, values: Mapping[str, RawValue]) -> Mapping[str, Any]:
    """Return the AC unit's raw mode code (``climate.md`` §4); its published name is added by the entity."""
    attributes: dict[str, Any] = {}
    _put(attributes, ATTR_OPERATING_MODE, code(values.get("mode")))
    return attributes


def _word(action: str) -> str:
    """Return the command word of an action segment (``setAbsentMinTemperature/1`` -> ``setAbsentMinTemperature``)."""
    return action.split("/", 1)[0]


# ----------------------------------------------------------------- entities


@dataclass(frozen=True, kw_only=True)
class LoxoneClimateDescription(LoxoneEntityDescription, ClimateEntityDescription):
    """A Loxone climate entity."""


class LoxoneClimate(LoxoneEntity, ClimateEntity):
    """What every climate entity shares: the unit, the step, the range check and the one send helper."""

    entity_description: LoxoneClimateDescription
    _attr_target_temperature_step = TARGET_STEP
    #: The state the room temperature is read from (``climate.md`` §1.5, §3).
    _current_state = "tempActual"

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        control: Control,
        description: LoxoneEntityDescription,
        *,
        device_control: Control,
    ) -> None:
        """Bind the entity; the unit is the control's format, else the Miniserver's (``foundation.md`` §6)."""
        super().__init__(entry, control, description, device_control=device_control)
        format_text = control.details.get("format")
        self._unit = temperature_unit(self._structure().ms_info, format_text if isinstance(format_text, str) else None)
        self._attr_native_temperature_unit = HA_UNITS[self._unit]
        self._warned: set[tuple[str, RawValue]] = set()

    def _warn_once(self, name: str, value: RawValue) -> None:
        """Warn once per distinct unknown value of one state (``climate.md`` §1.1, §6), not per update."""
        if (name, value) in self._warned:
            return
        self._warned.add((name, value))
        _LOGGER.warning(
            "%s reported %s = %r, which no table names; keeping the previous value", self.entity_id, name, value
        )

    def _check_range(self, *temperatures: float | None) -> None:
        """Refuse a target outside the entity's own limits (a caller that bypassed the service's check)."""
        low, high = self.min_temp, self.max_temp
        for value in temperatures:
            if value is not None and not low <= value <= high:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="temperature_out_of_range",
                    translation_placeholders={"temperature": str(value), "min_temp": str(low), "max_temp": str(high)},
                )

    async def _send(self, action: str) -> None:
        """Send one action segment through the one command path (``foundation.md`` §4)."""
        await async_send(self, Command(uuid=self.control.uuid_action, action=action))

    async def _send_all(self, actions: Iterable[str]) -> None:
        """Send action segments in order, each awaited."""
        for action in actions:
            await self._send(action)

    @property
    def native_current_temperature(self) -> float | None:
        """The reported room temperature; unknown, never 0, until it arrives (``climate.md`` §1.5)."""
        return number(self.values.get(self._current_state))


class LoxoneRoomControllerV2(LoxoneClimate):
    """An ``IRoomControllerV2`` (``climate.md`` §1)."""

    control: IRoomControllerV2

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        control: Control,
        description: LoxoneEntityDescription,
        *,
        device_control: Control,
    ) -> None:
        """Bind the controller; modes, range and timer presets come from its details (§1.1, §1.4)."""
        self._operating_mode: OperatingMode | None = None
        self._active: ActiveState | None = None
        super().__init__(entry, control, description, device_control=device_control)
        self._attr_hvac_modes = irc_hvac_modes(self.control)
        self._range = HVACMode.HEAT_COOL in self._attr_hvac_modes
        # ``capability_modes`` always offers ``off`` (the documented off value), so turning off always exists.
        features = (
            ClimateEntityFeature.TARGET_TEMPERATURE | ClimateEntityFeature.PRESET_MODE | ClimateEntityFeature.TURN_OFF
        )
        if HVACMode.AUTO in self._attr_hvac_modes:
            features |= ClimateEntityFeature.TURN_ON
        if self._range:
            features |= ClimateEntityFeature.TARGET_TEMPERATURE_RANGE
        self._attr_supported_features = features
        self._attr_min_temp, self._attr_max_temp = fallback_span(self._unit)
        # A timer mode the installer named like one of the two keys of this platform
        # would be ambiguous in the dropdown; the platform's own key wins (§1.4).
        reserved = {PRESET_SCHEDULE, PRESET_CUSTOM}
        self._timer_modes = tuple(mode for mode in self.control.typed_details.timer_modes if mode.name not in reserved)

    # ------------------------------------------------------------ decoding

    def _apply(self, name: str, value: RawValue) -> bool:
        """Store the value; decode the two mode states once per change, keeping the last known on an unknown code."""
        changed = super()._apply(name, value)
        if changed and name == "operatingMode":
            mode = OperatingMode.from_code(value)
            if mode is None:
                self._warn_once(name, value)
            else:
                self._operating_mode = mode
        elif changed and name == "activeMode":
            active = self.control.decode(name, value)
            if isinstance(active, ActiveState) and active.is_known:
                self._active = active
            else:
                self._warn_once(name, value)
        return changed

    # ------------------------------------------------------------- reading

    @property
    def hvac_mode(self) -> HVACMode | None:
        """``operatingMode`` through the library's ``climate_mode``; unknown until reported (§1.1)."""
        return None if self._operating_mode is None else HVACMode(self._operating_mode.climate_mode.value)

    @property
    def hvac_action(self) -> HVACAction | None:
        """:func:`irc_action` (§1.5)."""
        return irc_action(self.values)

    @property
    def native_target_temperature(self) -> float | None:
        """``tempTarget``, the controller's current target [D p. 75]; changes only on read-back (§6)."""
        return number(self.values.get("tempTarget"))

    @property
    def native_target_temperature_low(self) -> float | None:
        """The heating target of the active mode (:func:`irc_targets`); only on a range-capable controller."""
        return irc_targets(self._active, self.values)[0] if self._range else None

    @property
    def native_target_temperature_high(self) -> float | None:
        """The cooling target of the active mode (:func:`irc_targets`); only on a range-capable controller."""
        return irc_targets(self._active, self.values)[1] if self._range else None

    @property
    def preset_modes(self) -> list[str]:
        """The timer modes by their own names, "Schedule", and "Custom" while a custom temperature is active (§1.4)."""
        presets = [mode.name for mode in self._timer_modes]
        presets.append(PRESET_SCHEDULE)
        if self._active is not None and self._active.custom is not None:
            presets.append(PRESET_CUSTOM)
        return presets

    @property
    def preset_mode(self) -> str | None:
        """The active timer mode by name, or "Custom" for a packed temperature; unknown otherwise (§1.2, §1.4)."""
        if self._active is None:
            return None
        if self._active.custom is not None:
            return PRESET_CUSTOM
        # A stored active state is known (``_apply``), so without a custom value it has a mode.
        return named_mode_name(self._timer_modes, self._active.mode)

    # ------------------------------------------------------------- writing

    def _operating_mode_for(self, hvac_mode: HVACMode) -> OperatingMode:
        """Return the code the write table sends for ``hvac_mode``, or refuse before anything is sent (§1.1).

        A mode without a row is ``mode_not_supported``; ``heat`` / ``cool`` are
        refused while :data:`IRC_HEAT_COOL_WRITES_VERIFIED` is off (``LC-I.G11-2``).
        """
        target = irc_write_mode(hvac_mode, self.entry.options.get(CONF_CLIMATE_AUTO_MODE, DEFAULT_CLIMATE_AUTO_MODE))
        if target is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="mode_not_supported",
                translation_placeholders={"mode": str(hvac_mode)},
            )
        if hvac_mode in (HVACMode.HEAT, HVACMode.COOL) and not IRC_HEAT_COOL_WRITES_VERIFIED:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="heat_cool_write_unverified",
                translation_placeholders={"mode": str(hvac_mode)},
            )
        return target

    @loxone_command
    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """``setOperatingMode/{n}`` from the one write table (§1.1); a refused mode sends nothing."""
        await self._send(self.control.command_set_operating_mode(self._operating_mode_for(hvac_mode)))

    async def async_turn_on(self) -> None:
        """Send the ``auto`` row of the write table (§1.5): an alias, never a second state source."""
        await self.async_set_hvac_mode(HVACMode.AUTO)

    async def async_turn_off(self) -> None:
        """Send the ``off`` row of the write table: ``setOperatingMode/-1`` (§1.5)."""
        await self.async_set_hvac_mode(HVACMode.OFF)

    @loxone_command
    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Send ``override/{id}`` for a timer mode, the library's return for "Schedule" (§1.4)."""
        if preset_mode == PRESET_CUSTOM:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="custom_preset_read_only")
        if preset_mode == PRESET_SCHEDULE:
            await self._send_all(
                self.control.command_schedule_preset(
                    is_overridden=is_overridden(self.values), operating_mode=self._operating_mode
                )
            )
            return
        mode_id = named_mode_id(self._timer_modes, preset_mode)
        if mode_id is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="mode_not_supported",
                translation_placeholders={"mode": preset_mode},
            )
        await self._send(self.control.override_command(mode_id))

    @loxone_command
    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Send what the library's ``set_temperature_plan`` returns for the reported state (§1.3).

        The economy offsets and the building-protection targets are refused
        until their checks pass (``LC-I.G11-1``, library ``LC-A.11-7``); a plan
        that is already in force sends nothing.

        Everything is decided before the first send, so a refusal means nothing
        was sent, ``hvac_mode`` included (review C1). When ``hvac_mode`` comes
        along, the plan is computed against the operating mode this same call
        writes, not the one last reported (review C2): from ``auto``,
        ``hvac_mode=heat`` with a target is a manual target. That is planning
        input only; the displayed mode still waits for the read-back (§6).
        """
        target: float | None = kwargs.get(ATTR_TEMPERATURE)
        low: float | None = kwargs.get(ATTR_TARGET_TEMP_LOW)
        high: float | None = kwargs.get(ATTR_TARGET_TEMP_HIGH)
        self._check_range(target, low, high)
        actions: list[str] = []
        operating_mode = self._operating_mode
        if (hvac_mode := kwargs.get(ATTR_HVAC_MODE)) is not None:
            operating_mode = self._operating_mode_for(hvac_mode)
            actions.append(self.control.command_set_operating_mode(operating_mode))
        plan = self.control.command_set_temperature_plan(self._target_state(operating_mode), low, high, target)
        self._refuse_unverified(plan)
        await self._send_all([*actions, *plan])

    def _target_state(self, operating_mode: OperatingMode | None) -> ClimateTargetState:
        """Return the states the library plans against; ``None`` stays unknown (§1.3: checked, not truthy)."""
        values = self.values
        return ClimateTargetState(
            operating_mode=operating_mode,
            active_state=self._active if self._active is not None else ActiveState(mode=None, custom=None),
            range_possible=self._range,
            comfort_temperature=number(values.get("comfortTemperature")),
            comfort_temperature_cool=number(values.get("comfortTemperatureCool")),
            frost_protect_temperature=number(values.get("frostProtectTemperature")),
            heat_protect_temperature=number(values.get("heatProtectTemperature")),
            absent_min_offset=number(values.get("absentMinOffset")),
            absent_max_offset=number(values.get("absentMaxOffset")),
        )

    def _refuse_unverified(self, plan: Iterable[str]) -> None:
        """Refuse a plan that writes what no check has confirmed yet (§1.3); the words are the library's own.

        The economy offsets wait for ``LC-I.G11-1``. The building-protection
        target is read-only until library ``LC-A.11-7``: an Eco+ writer, and the
        single-number fallback the plan takes while building protection is
        active, would both change a target other than the one shown.
        """
        control = self.control
        words = {_word(action) for action in plan}
        offsets = {_word(control.command_absent_min_temperature(0)), _word(control.command_absent_max_temperature(0))}
        eco_plus = {
            _word(control.command_eco_plus_min_temperature(0)),
            _word(control.command_eco_plus_max_temperature(0)),
        }
        if words & offsets:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="economy_offset_unverified")
        building = self._active is not None and self._active.mode is ActiveMode.BUILDING_PROTECT
        if words & eco_plus or (building and _word(control.command_comfort_mode_temp(0)) in words):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="building_protection_target_unverified"
            )


class LoxoneRoomController(LoxoneClimate):
    """A legacy ``IRoomController`` (``climate.md`` §2): read-only until ``F#4``."""

    control: IRoomController

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        control: Control,
        description: LoxoneEntityDescription,
        *,
        device_control: Control,
    ) -> None:
        """Bind the controller; off plus the library's ``restrictedToMode``-filtered modes (§2) [D p. 79-80]."""
        super().__init__(entry, control, description, device_control=device_control)
        self._attr_hvac_modes = [HVACMode.OFF, *(HVACMode(mode.value) for mode in self.control.climate_modes())]
        features = ClimateEntityFeature.TARGET_TEMPERATURE
        if LEGACY_ROOM_CONTROLLER_VERIFIED:
            features |= ClimateEntityFeature.TURN_ON | ClimateEntityFeature.TURN_OFF
        self._attr_supported_features = features
        self._attr_min_temp, self._attr_max_temp = fallback_span(self._unit)

    @property
    def hvac_mode(self) -> HVACMode | None:
        """The library's ``climate_mode`` (service mode 1 is off, unknown codes off); unknown until reported (§2)."""
        service = self.values.get("serviceMode")
        if code(service) != IRoomController.SERVICE_OFF and self.values.get("mode") is None:
            return None
        return HVACMode(self.control.climate_mode(self.values.get("mode"), service).value)

    @property
    def native_target_temperature(self) -> float | None:
        """``tempTarget`` [D p. 80]; changes only on read-back."""
        return number(self.values.get("tempTarget"))

    def _require_verified(self) -> None:
        """Refuse every write until ``F#4`` passes: the spec ships this family read-only (§2)."""
        if not LEGACY_ROOM_CONTROLLER_VERIFIED:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="legacy_room_controller_unverified")

    @loxone_command
    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """``service/1`` for off; otherwise ``service/0`` when it was off, then ``mode/{0,3,4}`` (§2)."""
        self._require_verified()
        if hvac_mode not in self.hvac_modes:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="mode_not_supported",
                translation_placeholders={"mode": str(hvac_mode)},
            )
        if hvac_mode is HVACMode.OFF:
            await self._send(self.control.command_service(IRoomController.SERVICE_OFF))
            return
        actions = []
        if code(self.values.get("serviceMode")) == IRoomController.SERVICE_OFF:
            actions.append(self.control.command_service(IRoomController.SERVICE_NORMAL))
        actions.append(self.control.command_for_mode(ClimateMode(hvac_mode.value)))
        await self._send_all(actions)

    async def async_turn_on(self) -> None:
        """Send the ``auto`` row (§1.5)."""
        await self.async_set_hvac_mode(HVACMode.AUTO)

    async def async_turn_off(self) -> None:
        """Send the ``off`` row: service mode 1 (§1.5)."""
        await self.async_set_hvac_mode(HVACMode.OFF)

    @loxone_command
    async def async_set_temperature(self, **kwargs: Any) -> None:
        """``settemp/{index}/{t}`` on the index the reported mode uses (§2) [D index rule; I form -> ``F#4``]."""
        self._require_verified()
        target: float | None = kwargs.get(ATTR_TEMPERATURE)
        self._check_range(target)
        if (hvac_mode := kwargs.get(ATTR_HVAC_MODE)) is not None:
            await self.async_set_hvac_mode(hvac_mode)
        if target is None:
            return
        values = self.values
        index = self.control.temperature_id_for(
            values.get("mode"), values.get("currHeatTempIx"), values.get("currCoolTempIx")
        )
        if index is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="legacy_target_index_unknown")
        await self._send(self.control.command_set_temperature(index, target))


class LoxoneAcControl(LoxoneClimate):
    """An ``AcControl`` (``climate.md`` §3)."""

    control: AcControl
    _current_state = "temperature"

    #: The configured-name lists, by state name (``climate.md`` §3) [D p. 151].
    _LISTS: Final = ("operatingmodes", "fanspeeds", "airflows")

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        control: Control,
        description: LoxoneEntityDescription,
        *,
        device_control: Control,
    ) -> None:
        """Bind the unit; an inline list is parsed once here, a streamed one once per push (§3)."""
        self._lists: dict[str, tuple[NamedMode, ...]] = dict.fromkeys(self._LISTS, ())
        self._ac_mode: int | None = None
        #: Lists the unit published as text that did not parse (``LC-R.5a-18``: the shape is open).
        self._unreadable: set[str] = set()
        super().__init__(entry, control, description, device_control=device_control)
        for name, text in self.control.inline_mode_lists.items():
            self._store_list(name, text)

    def _store_list(self, name: str, value: RawValue) -> None:
        """Parse one published list once; remember a non-empty text that yields no entry as unreadable."""
        self._lists[name] = parse_named_modes(value)
        if isinstance(value, str) and value.strip() and not self._lists[name]:
            self._unreadable.add(name)
        else:
            self._unreadable.discard(name)

    def _streams(self) -> dict[str, str]:
        """Return the described streams, minus a list the structure file carries inline (it is no uuid)."""
        inline = self.control.inline_mode_lists
        return {name: uuid for name, uuid in super()._streams().items() if name not in inline}

    def _apply(self, name: str, value: RawValue) -> bool:
        """Store the value; parse a pushed list once, and keep the last known mode on an unknown code."""
        changed = super()._apply(name, value)
        if changed and name in self._LISTS:
            self._store_list(name, value)
        elif changed and name == "mode":
            mode = code(value)
            if ac_known_mode(mode):
                self._ac_mode = mode
            else:
                self._warn_once(name, value)
        return changed

    # ------------------------------------------------------------- reading

    @property
    def supported_features(self) -> ClimateEntityFeature:
        """Fan and swing only while the unit publishes the list (§3: no list, no feature)."""
        features = _AC_BASE_FEATURES
        if self._lists["fanspeeds"]:
            features |= ClimateEntityFeature.FAN_MODE
        if self._lists["airflows"]:
            features |= ClimateEntityFeature.SWING_MODE
        return features

    @property
    def hvac_modes(self) -> list[HVACMode]:
        """:func:`ac_hvac_modes` over the published ``operatingmodes``."""
        return ac_hvac_modes(self._lists["operatingmodes"], unreadable="operatingmodes" in self._unreadable)

    @property
    def _is_on(self) -> bool | None:
        """``status`` through the shared on/off decoder (``foundation.md`` §7); unknown until reported."""
        status = self.values.get("status")
        return None if status is None else digital_value_is_on(status)

    @property
    def hvac_mode(self) -> HVACMode | None:
        """Off while ``status`` is off; else the reported mode through the library's table (§3)."""
        on = self._is_on
        if on is None:
            return None
        if not on:
            return HVACMode.OFF
        return None if self._ac_mode is None else HVACMode(ac_climate_mode(_AC_ON, self._ac_mode).value)

    @property
    def hvac_action(self) -> HVACAction | None:
        """The library's ``ac_action`` (off wins over any mode); unknown until ``status`` is reported (§3)."""
        on = self._is_on
        if on is None:
            return None
        return HVACAction(ac_action(_AC_ON if on else 0, self._ac_mode).value)

    @property
    def native_target_temperature(self) -> float | None:
        """``targetTemperature`` [D p. 152]; changes only on read-back."""
        return number(self.values.get("targetTemperature"))

    def _limits(self) -> tuple[float, float]:
        """``minTemp``/``maxTemp`` (15.3+) once both are reported as a real span, else the fallback [D p. 152].

        A pair that is no span (both 0 before a firmware fills them, or min at or
        above max) would refuse every target; it reads as "not reported".
        """
        low, high = number(self.values.get("minTemp")), number(self.values.get("maxTemp"))
        if low is None or high is None or low >= high:
            return fallback_span(self._unit)
        return low, high

    @property
    def min_temp(self) -> float:
        """The lower limit of :meth:`_limits`."""
        return self._limits()[0]

    @property
    def max_temp(self) -> float:
        """The upper limit of :meth:`_limits`."""
        return self._limits()[1]

    @property
    def fan_modes(self) -> list[str] | None:
        """The published fan speed names (``fanspeeds``) [D p. 151]."""
        return [mode.name for mode in self._lists["fanspeeds"]] or None

    @property
    def fan_mode(self) -> str | None:
        """The name of the reported ``fan`` id; unknown while it names no entry."""
        fan = self.values.get("fan")
        return None if fan is None else named_mode_name(self._lists["fanspeeds"], fan)

    @property
    def swing_modes(self) -> list[str] | None:
        """The published airflow names (``airflows``) [D p. 151]."""
        return [mode.name for mode in self._lists["airflows"]] or None

    @property
    def swing_mode(self) -> str | None:
        """The name of the reported ``ventMode`` id; unknown while it names no entry."""
        airflow = self.values.get("ventMode")
        return None if airflow is None else named_mode_name(self._lists["airflows"], airflow)

    @property
    def extra_state_attributes(self) -> Mapping[str, Any]:
        """The shared and raw attributes, plus the published name of the reported mode (§3, §4)."""
        attributes = dict(super().extra_state_attributes)
        if self._ac_mode is not None:
            _put(attributes, ATTR_OPERATING_MODE_NAME, named_mode_name(self._lists["operatingmodes"], self._ac_mode))
        return attributes

    # ------------------------------------------------------------- writing

    @loxone_command
    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """``off``; otherwise ``on`` then ``setMode/{n}`` from the inverted read table (§3) [D p. 153]."""
        if hvac_mode is HVACMode.OFF:
            await self._send(self.control.command_off())
            return
        mode = ac_mode_code(hvac_mode)
        if mode is None or hvac_mode not in self.hvac_modes:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="mode_not_supported",
                translation_placeholders={"mode": str(hvac_mode)},
            )
        await self._send_all((self.control.command_on(), self.control.command_set_mode(mode)))

    async def async_turn_on(self) -> None:
        """``on`` [D p. 153]."""
        await self._send(self.control.command_on())

    async def async_turn_off(self) -> None:
        """``off`` [D p. 153]."""
        await self._send(self.control.command_off())

    @loxone_command
    async def async_set_temperature(self, **kwargs: Any) -> None:
        """``setTarget/{t}`` [D p. 153]; 0 is sent as 0, a missing target sends nothing (§1.3, §6)."""
        target: float | None = kwargs.get(ATTR_TEMPERATURE)
        self._check_range(target)
        if (hvac_mode := kwargs.get(ATTR_HVAC_MODE)) is not None:
            await self.async_set_hvac_mode(hvac_mode)
        if target is not None:
            await self._send(self.control.command_set_target(target))

    @loxone_command
    async def async_set_fan_mode(self, fan_mode: str) -> None:
        """``setFan/{id}`` with the id the published list gives that name (§3)."""
        await self._send(self.control.command_set_fan(self._list_id("fanspeeds", fan_mode)))

    @loxone_command
    async def async_set_swing_mode(self, swing_mode: str) -> None:
        """``setAirDir/{id}`` with the id the published list gives that name (§3)."""
        await self._send(self.control.command_set_air_dir(self._list_id("airflows", swing_mode)))

    def _list_id(self, name: str, entry: str) -> int | str:
        """Return the id of a published name; a name the list does not carry is refused."""
        identifier = named_mode_id(self._lists[name], entry)
        if identifier is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="mode_not_supported",
                translation_placeholders={"mode": entry},
            )
        return identifier


# ------------------------------------------------------------------------ rows


SCHEMAS: tuple[ControlSchema, ...] = (
    ControlSchema(
        control_types=frozenset({IRoomControllerV2.loxone_type}),
        platform=Platform.CLIMATE,
        description=LoxoneClimateDescription(
            key="room_controller",
            translation_key="room_controller",
            state_keys=(
                "tempActual",
                "tempTarget",
                "operatingMode",
                "currentMode",
                "activeMode",
                "prepareState",
                "openWindow",
                "comfortTemperature",
                "comfortTemperatureCool",
                "absentMinOffset",
                "absentMaxOffset",
                "frostProtectTemperature",
                "heatProtectTemperature",
                "overrideReason",
                "overrideEntries",
            ),
            attrs_fn=irc_attributes,
            writes=True,
            primary=True,
        ),
        entity_cls=LoxoneRoomControllerV2,
    ),
    ControlSchema(
        control_types=frozenset({IRoomController.loxone_type}),
        platform=Platform.CLIMATE,
        description=LoxoneClimateDescription(
            key="legacy_room_controller",
            state_keys=("tempActual", "tempTarget", "mode", "serviceMode", "currHeatTempIx", "currCoolTempIx"),
            attrs_fn=legacy_attributes,
            writes=True,
            primary=True,
        ),
        entity_cls=LoxoneRoomController,
    ),
    ControlSchema(
        # The library's registered type name is the one filter (``climate.md``
        # type-name caution): whether real files spell it so is ``LC-R.5a-18``.
        control_types=frozenset({AcControl.loxone_type}),
        platform=Platform.CLIMATE,
        description=LoxoneClimateDescription(
            key="ac_control",
            state_keys=(
                "temperature",
                "targetTemperature",
                "status",
                "mode",
                "fan",
                "ventMode",
                "operatingmodes",
                "fanspeeds",
                "airflows",
                "minTemp",
                "maxTemp",
            ),
            attrs_fn=ac_attributes,
            writes=True,
            primary=True,
        ),
        entity_cls=LoxoneAcControl,
    ),
    ControlSchema(
        # ``climate.md`` intro: "Daytimer sub-controls create no entity. A room
        # controller's schedule blocks (IRCV2Daytimer, and the legacy
        # IRCDaytimer) are parsed as the schedule data the presets describe —
        # never as entities of their own … A standalone daytimer block
        # contributes no entity in 1.0 either." The row makes the four daytimer
        # types *known* (no ``-unsupported`` sensor, no Unsupported row on the
        # generated page) while the ``exclude`` builds nothing — the same
        # supported-but-never-built row ``energy.py`` keeps for the first-
        # generation energy blocks. Whether a standalone ``Daytimer`` should
        # become visible is an owner question (WP-B.26 report), not a call here.
        control_types=frozenset(
            {
                Daytimer.loxone_type,
                IRCDaytimer.loxone_type,
                IRCV2Daytimer.loxone_type,
                PoolDaytimer.loxone_type,
            }
        ),
        platform=Platform.CLIMATE,
        description=LoxoneClimateDescription(key="daytimer_schedule"),
        entity_cls=LoxoneClimate,
        sub_controls=True,  # the sub-control under a room controller carries a parent
        exclude=nothing_built,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: LoxoneConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Build this platform's entities from the registry."""
    await platform_setup.async_setup_platform(hass, entry, async_add_entities, Platform.CLIMATE)
