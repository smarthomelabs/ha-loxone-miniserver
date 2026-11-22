"""A test-only control schema set that drives the registry machinery end to end (WP-B.5).

No production schema exists in WP-B.5, so these rows stand in for the platform
packages: a writable switch for ``Switch`` controls, a read-only binary sensor
for the same controls, and a light for every ``Dimmer`` - standalone or a
lighting-controller circuit (``sub_controls=True``). They use the real
:class:`LoxoneEntity`, the real command path and the library's command builders;
only the names are hard-coded English, which is fine in a test.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, ClassVar, Final

from aioloxone import Command, CommandResult, LoxoneArgumentError, VerifySpec
from aioloxone.controls.inputs import digital_value_is_on
from custom_components.loxone_miniserver import (
    alarm_control_panel,
    binary_sensor,
    button,
    camera,
    climate,
    cover,
    event,
    fan,
    light,
    media_player,
    number,
    scene,
    select,
    sensor,
    switch,
    text,
    unique_ids,
    weather,
)
from custom_components.loxone_miniserver.commands import async_send, loxone_command
from custom_components.loxone_miniserver.entity import LoxoneEntity, LoxoneEntityDescription
from custom_components.loxone_miniserver.registry import ControlSchema
from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorEntityDescription
from homeassistant.components.light import ColorMode, LightEntity, LightEntityDescription
from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import Platform

if TYPE_CHECKING:
    from collections.abc import Mapping

    import pytest
    from aioloxone.structure import Control

#: Seconds the dummy switch waits for its read-back (short: the fake answers at once).
VERIFY_TIMEOUT: Final = 0.3


def is_on_from(state: str) -> Any:
    """``value_fn`` for one on/off state through the library's shared decoder (``foundation.md`` §7)."""

    def value(_control: Control, values: Mapping[str, float | str]) -> bool | None:
        return digital_value_is_on(values.get(state))

    return value


@dataclass(frozen=True, kw_only=True)
class DummySwitchDescription(LoxoneEntityDescription, SwitchEntityDescription):
    """The platform pattern: one description class per platform, both bases."""


@dataclass(frozen=True, kw_only=True)
class DummyReadingDescription(LoxoneEntityDescription, BinarySensorEntityDescription):
    """The read-only entity's description."""


@dataclass(frozen=True, kw_only=True)
class DummyLightDescription(LoxoneEntityDescription, LightEntityDescription):
    """The light's description."""


class DummySwitch(LoxoneEntity, SwitchEntity):
    """A writable switch: ``turn_on`` goes through ``async_send`` with a read-back."""

    entity_description: DummySwitchDescription
    instances: ClassVar[list[DummySwitch]] = []
    #: The visualisation password the dummy sends for an ``isSecured`` control.
    code: ClassVar[str | None] = None

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Remember every instance and its command results for the test to read."""
        super().__init__(*args, **kwargs)
        self.results: list[CommandResult] = []
        DummySwitch.instances.append(self)

    @property
    def is_on(self) -> bool | None:
        """On, off, or unknown until the Miniserver reported ``active``."""
        value: bool | None = self.described_value
        return value

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Send ``on`` and read ``active`` back (``foundation.md`` §4)."""
        command = Command(
            uuid=self.control.uuid_action,
            action="on",
            verify=VerifySpec(state_uuid=self.control.states["active"], predicate="== 1", timeout=VERIFY_TIMEOUT),
        )
        secured_code = self.code if self.control.is_secured else None
        self.results.append(await async_send(self, command, secured_code=secured_code))

    async def async_toggle(self, **kwargs: Any) -> None:
        """Send ``pulse`` without its read-back: the result is honestly ``verified=None``."""
        command = Command(
            uuid=self.control.uuid_action,
            action="pulse",
            verify=VerifySpec(state_uuid=self.control.states["active"], predicate="== 1", timeout=VERIFY_TIMEOUT),
        )
        self.results.append(await async_send(self, command, verify=False))

    @loxone_command
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Refuse like a library builder would, before anything is sent (the decorator translates)."""
        message = "off is out of range for the dummy"
        raise LoxoneArgumentError(message, reason="argument_out_of_range")


class DummyReading(LoxoneEntity, BinarySensorEntity):
    """A read-only entity of the same controls: it is built even for a read-only control."""

    entity_description: DummyReadingDescription

    @property
    def is_on(self) -> bool | None:
        """The ``active`` state through the shared decoder."""
        value: bool | None = self.described_value
        return value


class DummyLight(LoxoneEntity, LightEntity):
    """A dimmer as an on/off light; a circuit rides its controller's device (I-D1)."""

    entity_description: DummyLightDescription
    _attr_color_mode = ColorMode.ONOFF

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Declare the one colour mode."""
        super().__init__(*args, **kwargs)
        self._attr_supported_color_modes = {ColorMode.ONOFF}

    @property
    def is_on(self) -> bool | None:
        """On when ``position`` is above zero; unknown until it was reported (reads ``values``)."""
        return digital_value_is_on(self.values.get("position"))


SWITCH_ROW: Final = ControlSchema(
    control_types=frozenset({"Switch"}),
    platform=Platform.SWITCH,
    description=DummySwitchDescription(
        key="dummy_switch", state_keys=("active",), value_fn=is_on_from("active"), writes=True, primary=True
    ),
    entity_cls=DummySwitch,
)

READING_ROW: Final = ControlSchema(
    control_types=frozenset({"Switch"}),
    platform=Platform.BINARY_SENSOR,
    description=DummyReadingDescription(
        key="dummy_reading", name="Reading", state_keys=("active",), value_fn=is_on_from("active")
    ),
    entity_cls=DummyReading,
)


def _circuit_or_primary(control: Control) -> str:
    """A circuit keeps its own ``…/AI<n>`` uuid; a standalone dimmer its ``uuidAction``."""
    return unique_ids.sub_control(control.uuid_action) if control.parent else unique_ids.primary(control)


LIGHT_ROW: Final = ControlSchema(
    control_types=frozenset({"Dimmer"}),
    platform=Platform.LIGHT,
    description=DummyLightDescription(
        key="dummy_light",
        state_keys=("position",),
        unique_id_fn=_circuit_or_primary,
        writes=True,
        primary=True,
    ),
    entity_cls=DummyLight,
    sub_controls=True,
)

#: The platforms the dummy rows live on.
DUMMY_PLATFORMS: Final = [Platform.SWITCH, Platform.BINARY_SENSOR, Platform.LIGHT]


def switch_for(uuid: str) -> DummySwitch:
    """The dummy switch built for the control ``uuid``."""
    return next(entity for entity in DummySwitch.instances if entity.control.uuid == uuid)


def install(monkeypatch: pytest.MonkeyPatch) -> None:
    """Register the dummy rows in the platform modules' ``SCHEMAS`` for one test."""
    DummySwitch.instances.clear()
    monkeypatch.setattr(DummySwitch, "code", None)
    monkeypatch.setattr(switch, "SCHEMAS", (SWITCH_ROW,))
    # WP-B.14 (switch) and WP-B.6 (light) are delivered too: the dummy row replaces
    # their rows, so a production row cannot plan into a dummy test either. The
    # binary_sensor row is replaced, not blanked: this row *is* the dummy suite's
    # read row, so it stays the row a read-only control must never plan.
    monkeypatch.setattr(binary_sensor, "SCHEMAS", (READING_ROW,))
    monkeypatch.setattr(light, "SCHEMAS", (LIGHT_ROW,))
    monkeypatch.setattr(cover, "SCHEMAS", ())  # a delivered platform's rows stay out of the dummy suites
    monkeypatch.setattr(sensor, "SCHEMAS", ())  # likewise WP-B.11's sensor rows
    monkeypatch.setattr(fan, "SCHEMAS", ())
    monkeypatch.setattr(climate, "SCHEMAS", ())
    monkeypatch.setattr(button, "SCHEMAS", ())  # WP-B.15's button rows stay out too
    monkeypatch.setattr(event, "SCHEMAS", ())  # WP-B.16's event rows stay out too
    monkeypatch.setattr(select, "SCHEMAS", ())  # WP-B.17's select rows stay out too
    monkeypatch.setattr(number, "SCHEMAS", ())  # WP-B.18's number rows stay out too
    monkeypatch.setattr(text, "SCHEMAS", ())  # WP-B.19's text row stays out too
    monkeypatch.setattr(alarm_control_panel, "SCHEMAS", ())  # WP-B.20's alarm panel row stays out too
    monkeypatch.setattr(media_player, "SCHEMAS", ())  # WP-B.21's audio-zone row stays out too
    monkeypatch.setattr(camera, "SCHEMAS", ())  # WP-B.22's intercom-camera rows stay out too
    monkeypatch.setattr(weather, "SCHEMAS", ())  # WP-B.23's weather row is hub-level, never a registry row
    monkeypatch.setattr(scene, "SCHEMAS", ())  # WP-B.7's scene rows stay out too
