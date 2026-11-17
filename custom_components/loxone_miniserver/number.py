"""The ``number`` platform: slider, +/- selector and analog rocker (WP-B.18, ``docs/spec/entities/number.md``).

One entity class, :class:`LoxoneNumberEntity`, driven by descriptions that carry
three functions: ``range_fn`` (the limits and step), ``value_fn`` (the reading)
and ``set_cmd`` (the library builder for a write). The rows (``number.md`` §1):

* ``Slider`` — a virtual analog slider: bounds and step sit in the control's
  ``details``, the value arrives on ``value`` and ``error`` says the block
  considers that value invalid [D Structure File v17 p. 120];
* ``ValueSelector`` — the +/- push button: its bounds and step arrive as
  **states** and can change at runtime; until each state has arrived its own
  placeholder applies (0-100, step 1); the entity is unavailable until its
  value has been seen, after which a placeholder limit is settable until the
  real one arrives (report §5.8) [D Structure File v17 p. 135-136];
* ``UpDownAnalog`` — the virtual analog rocker input: structurally a slider
  (``value`` + ``error``, bounds in the details) that the installer operates as
  a rocker, so the number domain owns it exactly like ``Slider``
  [D Structure File v17 p. 128-129]. The section is headed
  ``UpDownLeftRight analog`` while the wire type string is ``UpDownAnalog``
  [D registry note]; only the library's spelling is registered, and the
  structure-file sweep of ``LC-R.5a-9`` (shared with the digital rocker) still
  confirms it on hardware.

Nothing here reads the protocol: every range field, the value decoder and the
command's decimal wire form are the library's (``aioloxone.controls.inputs``:
``command_set_value``, ``analog_value`` — no marker, every number is a reading).
A number is **rejected, not clamped** (``number.md`` §3): Home Assistant's own
``number`` service validates the requested value against the entity's limits and
raises its translated error before anything is sent; the integration adds no
second clamp and never rewrites a rejected number. What the entity shows is
what the Miniserver reported: a write does not move the value, the next
``value`` does (``number.md`` §3, ``foundation.md`` §3). A control whose limits
are missing gets **no entity and one log line** — never a guessed range.
``PARALLEL_UPDATES`` follows ``foundation.md`` §3 (the platform sends commands).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, cast

from aioloxone import Command
from aioloxone.controls.inputs import Slider, UpDownAnalog, ValueSelector
from homeassistant.components.number import NumberEntity, NumberEntityDescription, NumberMode
from homeassistant.const import Platform

from . import platform_setup, unique_ids, units
from .commands import async_send, loxone_command
from .entity import LoxoneEntity, LoxoneEntityDescription
from .registry import ControlSchema

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from aioloxone.structure import Control, Structure
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .entity import RawValue
    from .runtime import LoxoneConfigEntry

_LOGGER = logging.getLogger(__name__)

#: commands are serialised per platform; the latency is the accepted cost (``foundation.md`` §3, owner decision O2).
PARALLEL_UPDATES = 1

_VALUE_STATE: Final = "value"
_ERROR_STATE: Final = "error"
_MIN_STATE: Final = "min"
_MAX_STATE: Final = "max"
_STEP_STATE: Final = "step"

#: The ``ValueSelector`` placeholder, in force only until the control's own
#: ``min``/``max``/``step`` states arrive (``number.md`` §2). The entity is
#: unavailable until its value has been seen; after that a placeholder still in
#: force is part of the settable range (report §5.8).
PLACEHOLDER_MIN: Final = 0.0
PLACEHOLDER_MAX: Final = 100.0
#: The documented step default of all three controls (``number.md`` §2).
DEFAULT_STEP: Final = 1.0

#: The controls this platform builds, for the one cast the decoders share.
type _NumberControl = Slider | UpDownAnalog | ValueSelector
#: The two rows whose bounds live in the details (the selector's are states).
type _DetailedControl = Slider | UpDownAnalog

# --------------------------------------------------------------------- ranges


@dataclass(frozen=True, slots=True)
class NumberRange:
    """The limits and step one row offers; a component of ``None`` is no information.

    The entity keeps the last known value of every component and falls back to
    the row's placeholder only where nothing is known yet (``number.md`` §2) —
    a component is never guessed and a maximum is never repurposed as a step.
    """

    minimum: float | None = None
    maximum: float | None = None
    step: float | None = None


def _first_known(*candidates: float | None) -> float:
    """Return the first candidate that is not ``None`` (``foundation.md`` §7: never truthiness)."""
    return next(value for value in candidates if value is not None)


def details_range(control: Control, _values: Mapping[str, RawValue]) -> NumberRange:
    """Read the slider/rocker bounds and step from the control's ``details`` (``number.md`` §2).

    [D SF17 p. 120, p. 128-129]. The step defaults to 1 when the details carry none; a non-positive step
    would make the entity unsettable and counts as none.
    """
    details = cast("_DetailedControl", control).typed_details
    step = details.step if details.step is not None and details.step > 0 else DEFAULT_STEP
    return NumberRange(details.min, details.max, step)


def has_details_range(control: Control) -> bool:
    """Match a slider or rocker whose details carry **both** limits (``number.md`` §2).

    A Home Assistant number without a valid range cannot be created, and a
    guessed range lets a caller write a value the control will reject, so a
    control with a missing limit is skipped here with one debug line — never
    an entity with a fictional range (``number.md`` §6: skip, don't half-build).
    """
    details = cast("_DetailedControl", control).typed_details
    if details.min is not None and details.max is not None:
        return True
    _LOGGER.debug(
        "%s (%s): the %s details carry no min/max pair, so no number is built for it",
        control.name,
        control.uuid_action,
        control.type,
    )
    return False


def selector_range(control: Control, values: Mapping[str, RawValue]) -> NumberRange:
    """Read the selector's limits and step: **states** that may change at runtime (``number.md`` §2).

    [D SF17 p. 135-136]. Each component carries the placeholder until **its own** state has arrived;
    a non-positive ``step`` state is ignored — it would make the entity
    unsettable — and the step is always the step state, never the maximum.
    The details of this type carry no range at all [D], so none is read here.
    """
    selector = cast("ValueSelector", control)
    step = selector.decode(_STEP_STATE, values.get(_STEP_STATE))
    return NumberRange(
        selector.decode(_MIN_STATE, values.get(_MIN_STATE)),
        selector.decode(_MAX_STATE, values.get(_MAX_STATE)),
        step if step is not None and step > 0 else None,
    )


# ----------------------------------------------------------- reads and writes


def analog_reading(control: Control, values: Mapping[str, RawValue]) -> float | None:
    """Read the ``value`` state through the library's ``analog_value`` (``number.md`` §3).

    Every number, negatives included, is a reading; a non-number is no
    information and the caller keeps what it had.
    """
    value = cast("_NumberControl", control).decode(_VALUE_STATE, values.get(_VALUE_STATE))
    return value if isinstance(value, float) else None


def set_value_command(control: Control, value: float) -> str:
    """Build the bare value as one path segment through the library (``number.md`` §3).

    [D SF17 p. 120, 128-129, 135-136]. There is no command word in front of it and none is added. The library's
    clamp of a continuous setter (``controls/README.md`` §Arguments out of range)
    is the **complement** of this platform's rule, not a second one: Home
    Assistant's validation refuses an out-of-range write first, and a value
    that reaches this builder is inside the entity's own limits already.
    """
    return cast("_NumberControl", control).command_set_value(value)


def increase_only_attribute(control: Control, _values: Mapping[str, RawValue]) -> Mapping[str, object]:
    """Report ``increase_only`` from the block's ``increaseOnly`` detail (``number.md`` §3) [D SF17 p. 135-136].

    An automation reads this to tell a ``+``-only control from a ``+``/``-`` one.
    """
    return {"increase_only": cast("ValueSelector", control).typed_details.increase_only}


def _value_reported(entity: LoxoneEntity) -> bool:
    """Answer the ``ValueSelector`` row's availability gate (``number.md`` §2).

    The entity is unavailable until its value has been seen. The limit states
    are not part of this gate (``number.md`` §2 as written; report §5.8).
    """
    return cast("LoxoneNumberEntity", entity).value_seen


def _number_format(control: Control, structure: Structure) -> units.SensorFormat:
    """Classify the control's ``format`` detail with the sensors' unit rules (§2, §6)."""
    details = cast("_NumberControl", control).typed_details
    wording = units.words(control.name, control.category.name if control.category is not None else None)
    return units.classify_format(details.format, structure.ms_info, wording)


# ------------------------------------------------------------------ entities


@dataclass(frozen=True, kw_only=True)
class LoxoneNumberDescription(LoxoneEntityDescription, NumberEntityDescription):
    """A Loxone number: its limits, its reading and its write builder.

    Attributes:
        range_fn: The limits and step from the control (static) or from its
            reported states (dynamic); ``None`` components are no information.
        value_fn: The reading of the ``value`` state, ``None`` while the
            Miniserver has not reported a number.
        set_cmd: The library builder for a write; every row of this platform
            writes, so every row carries one.
    """

    range_fn: Callable[[Control, Mapping[str, RawValue]], NumberRange] = lambda _control, _values: NumberRange()
    value_fn: Callable[[Control, Mapping[str, RawValue]], float | None] = lambda _control, _values: None
    set_cmd: Callable[[Control, float], str]


class LoxoneNumberEntity(LoxoneEntity, NumberEntity):
    """One number per control; what it shows is what the Miniserver reported (``number.md`` §2/§3)."""

    entity_description: LoxoneNumberDescription

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        control: Control,
        description: LoxoneEntityDescription,
        *,
        device_control: Control,
    ) -> None:
        """Bind the entity; the range starts from the row's first answer and the unit from the format detail."""
        self._value: float | None = None
        self._error = False
        self._range: NumberRange | None = None
        super().__init__(entry, control, description, device_control=device_control)
        self._refresh_range()
        found = _number_format(control, entry.runtime_data.structure)
        self._attr_native_unit_of_measurement = found.native_unit
        # ``found.precision`` is deliberately not applied: Home Assistant 2026.11 gives the
        # number domain no display precision at all (``components/number/entity.py`` has no
        # such attribute, and the registry keeps precision options for the sensor domain
        # only). So a number shows the reported value unrounded and can show more digits than
        # a sensor with the same format; this is a deviation from ``number.md`` §2 (precision)
        # recorded for the coordinator.

    # ----------------------------------------------------------------- reading

    @property
    def native_value(self) -> float | None:
        """The last value the Miniserver reported; ``None`` (unknown) until then. A command never changes it (§3)."""
        return self._value

    @property
    def value_seen(self) -> bool:
        """Whether the control has reported its value at least once (the row's availability gate reads this)."""
        return self._value is not None

    @property
    def available(self) -> bool:
        """Add the invalid-value gate to the shared rule: ``error`` set means unavailable (``number.md`` §3)."""
        return super().available and not self._error

    # -------------------------------------------------------------- lifecycle

    def _apply(self, name: str, value: RawValue) -> bool:
        """Store what changed; keep the last reading on a non-number, fold a new limit in, watch the error flag."""
        if name == _VALUE_STATE:
            decoded = self.entity_description.value_fn(self.control, {name: value})
            if decoded is None:
                _LOGGER.debug(
                    "%s (%s): %s reported %r, which is not a number; the reading is untouched",
                    self.control.name,
                    self.control.uuid_action,
                    name,
                    value,
                )
                return False
            changed = decoded != self._value
            super()._apply(name, value)
            self._value = decoded
            return changed
        if name == _ERROR_STATE:
            decoded_error = cast("_NumberControl", self.control).decode(name, value)
            if not isinstance(decoded_error, bool) or decoded_error == self._error:
                return False  # no information keeps the flag; an unchanged flag writes nothing
            self._error = decoded_error
            if decoded_error:
                _LOGGER.info(
                    "%s (%s): the control reports its value as invalid; the number is unavailable until it clears",
                    self.control.name,
                    self.control.uuid_action,
                )
            return True
        changed = super()._apply(name, value)
        if changed and name in (_MIN_STATE, _MAX_STATE, _STEP_STATE):
            self._refresh_range()
        return changed

    def _refresh_range(self) -> None:
        """Fold the row's answer into the known range; only unknown parts fall back (§2)."""
        candidate = self.entity_description.range_fn(self.control, self._values)
        known = self._range
        minimum = _first_known(candidate.minimum, known.minimum if known else None, PLACEHOLDER_MIN)
        maximum = _first_known(candidate.maximum, known.maximum if known else None, PLACEHOLDER_MAX)
        step = _first_known(candidate.step, known.step if known else None, DEFAULT_STEP)
        self._range = NumberRange(minimum, maximum, step)
        # Writing the ``_attr_`` of a cached property is what invalidates the
        # cached value, so a limit that changes at runtime reaches HA validation.
        self._attr_native_min_value = minimum
        self._attr_native_max_value = maximum
        self._attr_native_step = step

    # ----------------------------------------------------------------- writing

    @loxone_command
    async def async_set_native_value(self, value: float) -> None:
        """Send the bare formatted value at the control address, awaiting its reply (``number.md`` §3).

        Nothing is clamped and nothing is rewritten: an out-of-range request
        never reaches this method — Home Assistant's own validation refuses it
        with a translated error and sends nothing (``number.md`` §3).
        """
        await async_send(
            self, Command(uuid=self.control.uuid_action, action=self.entity_description.set_cmd(self.control, value))
        )


# ----------------------------------------------------------------------- rows


SCHEMAS: tuple[ControlSchema, ...] = (
    ControlSchema(
        control_types=frozenset({Slider.loxone_type}),
        platform=Platform.NUMBER,
        description=LoxoneNumberDescription(
            key="slider",
            state_keys=(_VALUE_STATE, _ERROR_STATE),
            unique_id_fn=unique_ids.primary,
            primary=True,
            range_fn=details_range,
            value_fn=analog_reading,
            set_cmd=set_value_command,
            mode=NumberMode.SLIDER,  # the installer operates a continuous slider, so the UI shows one
            writes=True,
        ),
        entity_cls=LoxoneNumberEntity,
        predicate=has_details_range,
    ),
    ControlSchema(
        control_types=frozenset({ValueSelector.loxone_type}),
        platform=Platform.NUMBER,
        description=LoxoneNumberDescription(
            key="value_selector",
            state_keys=(_MIN_STATE, _MAX_STATE, _STEP_STATE, _VALUE_STATE),
            unique_id_fn=unique_ids.primary,
            primary=True,
            range_fn=selector_range,
            value_fn=analog_reading,
            set_cmd=set_value_command,
            available_fn=_value_reported,  # unavailable until the value is seen (number.md §2)
            attrs_fn=increase_only_attribute,
            mode=NumberMode.BOX,  # a stepped +/- value, not a slider the UI should drag
            writes=True,
        ),
        entity_cls=LoxoneNumberEntity,
    ),
    ControlSchema(
        control_types=frozenset({UpDownAnalog.loxone_type}),
        platform=Platform.NUMBER,
        description=LoxoneNumberDescription(
            key="analog_rocker",
            state_keys=(_VALUE_STATE, _ERROR_STATE),
            unique_id_fn=unique_ids.primary,
            primary=True,
            range_fn=details_range,
            value_fn=analog_reading,
            set_cmd=set_value_command,
            mode=NumberMode.BOX,  # the rocker steps through values; the number box mirrors that step
            writes=True,
        ),
        entity_cls=LoxoneNumberEntity,
        predicate=has_details_range,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: LoxoneConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Build this platform's entities from the registry."""
    await platform_setup.async_setup_platform(hass, entry, async_add_entities, Platform.NUMBER)
