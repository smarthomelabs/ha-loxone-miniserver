"""The cover platform on the fake Miniserver (WP-B.8, ``docs/spec/entities/cover.md``).

Real ``hass``, real ``cover`` service calls with ``blocking=True``, the library's
fake: the fixture house plus ``tests/fixtures/controls/B.8.json``:

* "Living Blind": an automatic ``Jalousie``, animation 0 (blinds), every
  documented state plus the field-delivery ``autoInfoText`` and a ``mode``
  state that must never be read; lockable;
* "Bedroom Shutter": a non-automatic ``Jalousie``, animation 1, which reports a
  ``shadePosition`` the shutter must not turn into tilt;
* "Studio Curtain" (``animation: true``), "Attic Blind" (3, "Not supported") and
  "Terrace Blind" (6, in no document): ``Jalousie`` controls with no class;
* "Driveway Gate" (animation 1) and "Shed Door" (4): ``Gate`` controls;
* "Roof Window": a ``Window``; "Cellar Blind": a read-only ``Jalousie``;
* "Pergola Blind" and "Vent Window": a ``Jalousie`` and a ``Window`` that
  report no ``position`` stream at all.

Every value is synthetic. A command never moves a state here: the state is what
the Miniserver reports (``cover.md`` §2, §8).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

import pytest
from aioloxone.controls.shading import CoverKind, MotionDirection
from aioloxone.testing import Fault
from custom_components.loxone_miniserver import cover
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.components.cover import CoverDeviceClass, CoverEntityFeature
from homeassistant.const import STATE_CLOSED, STATE_CLOSING, STATE_OPEN, STATE_OPENING, STATE_UNKNOWN, Platform
from homeassistant.exceptions import HomeAssistantError, ServiceNotSupported, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import snapshot_platform
from tests.conftest import initial_states
from tests.helpers import wait_until
from tests.snapshot_compat import COVER_CLOSED_TILT_POSITIONS, COVER_OPEN_TILT_POSITION, HA_STORES_2026_12_CAPABILITIES

if TYPE_CHECKING:
    from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
    from homeassistant.core import HomeAssistant, State
    from pytest_homeassistant.common import MockConfigEntry
    from syrupy.assertion import SnapshotAssertion
    from tests.conftest import FakeConfigFactory, Loxapp3With, SetupIntegration

P: Final = "00000000-0000-0000-000000000000"
BLIND: Final = P + "d801"
BLIND_UP, BLIND_DOWN, BLIND_POSITION, BLIND_SHADE = P + "d802", P + "d803", P + "d804", P + "d805"
BLIND_SAFETY, BLIND_AUTO, BLIND_LOCKED = P + "d806", P + "d808", P + "d809"
BLIND_TARGET, BLIND_MODE, BLIND_AUTO_TEXT, BLIND_LOCK = P + "d80b", P + "d80d", P + "d80e", P + "d80f"
SHUTTER: Final = P + "d811"
SHUTTER_SHADE: Final = P + "d815"
CURTAIN: Final = P + "d821"
ATTIC: Final = P + "d831"
TERRACE: Final = P + "d841"
GATE: Final = P + "d851"
GATE_POSITION, GATE_ACTIVE, GATE_PREVENT_OPEN, GATE_PREVENT_CLOSE = P + "d852", P + "d853", P + "d854", P + "d855"
SHED: Final = P + "d861"
WINDOW: Final = P + "d871"
WINDOW_POSITION, WINDOW_DIRECTION, WINDOW_TARGET = P + "d872", P + "d873", P + "d874"
CELLAR: Final = P + "d881"
PERGOLA: Final = P + "d891"
VENT: Final = P + "d8a1"

#: Every state the "Living Blind" reads for its position, slats, motion and automation.
BLIND_REPORTS: Final = frozenset({BLIND_UP, BLIND_DOWN, BLIND_POSITION, BLIND_SHADE, BLIND_AUTO, BLIND_AUTO_TEXT})


@pytest.fixture
def dropped() -> frozenset[str]:
    """State uuids the fake does not serve at all (a test parametrizes this to start from nothing)."""
    return frozenset()


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With, dropped: frozenset[str]
) -> FakeMiniserverConfig:
    """The fixture house plus the WP-B.8 overlay; the automation text as text."""
    document = loxapp3_with("B.8")
    states = initial_states(document)
    states[BLIND_AUTO_TEXT] = ""
    for uuid in dropped:
        states.pop(uuid, None)
    return loxone_fake_config_factory(document, states=states)


async def _set_up(hass: HomeAssistant, entry: MockConfigEntry, setup_integration: SetupIntegration) -> None:
    entry.add_to_hass(hass)
    await setup_integration(hass, entry, platforms=[Platform.COVER])


def _entity_id(hass: HomeAssistant, uid: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id("cover", DOMAIN, uid)
    assert entity_id is not None, uid
    return entity_id


def _state(hass: HomeAssistant, uid: str) -> State:
    state = hass.states.get(_entity_id(hass, uid))
    assert state is not None, uid
    return state


def _entity(hass: HomeAssistant, uid: str) -> Any:
    """The live entity object (the entity methods have no service before WP-B.28)."""
    return hass.data["cover"].get_entity(_entity_id(hass, uid))


def _writes(harness: MiniserverHarness) -> list[str]:
    """Every ``io`` write the fake accepted, as ``<uuid>/<action>``."""
    prefix = "jdev/sps/io/"
    return [sent.command.removeprefix(prefix) for sent in harness.sent if sent.command.startswith(prefix)]


async def _call(hass: HomeAssistant, service: str, uid: str, **data: Any) -> None:
    await hass.services.async_call("cover", service, {"entity_id": _entity_id(hass, uid), **data}, blocking=True)


async def _push(hass: HomeAssistant, harness: MiniserverHarness, uid: str, uuid: str, value: float | str) -> State:
    """Push one value and wait until the entity has written a state that differs from the one before."""
    before = _state(hass, uid)
    harness.push(uuid, value)
    await wait_until(lambda: _state(hass, uid) != before)
    return _state(hass, uid)


# ------------------------------------------------------------------ inventory


async def test_one_cover_per_writable_control_on_its_own_device(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """Every Jalousie, Gate and Window is one main cover on its own device; a read-only one is none (§1)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    entities = er.async_get(hass)
    devices = dr.async_get(hass)

    built = {entry.unique_id for entry in er.async_entries_for_config_entry(entities, mock_config_entry.entry_id)}

    assert built == {BLIND, SHUTTER, CURTAIN, ATTIC, TERRACE, GATE, SHED, WINDOW, PERGOLA, VENT}
    for uid, model in ((BLIND, "Jalousie"), (GATE, "Gate"), (WINDOW, "Window")):
        entry = entities.async_get(_entity_id(hass, uid))
        assert entry is not None
        assert entry.original_name is None
        device = devices.async_get(entry.device_id)  # type: ignore[arg-type]
        assert isinstance(device, dr.DeviceEntry)
        assert device.identifiers == {(DOMAIN, uid)}
        assert device.model == model


async def test_device_classes_come_from_the_animation(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """Blind, shutter, gate, door, window; no class for ``true``, 3 ("Not supported") and 6 (§5)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    classes = {uid: _state(hass, uid).attributes.get("device_class") for uid in (BLIND, SHUTTER, GATE, SHED, WINDOW)}

    assert classes == {
        BLIND: CoverDeviceClass.BLIND,
        SHUTTER: CoverDeviceClass.SHUTTER,
        GATE: CoverDeviceClass.GATE,
        SHED: CoverDeviceClass.DOOR,
        WINDOW: CoverDeviceClass.WINDOW,
    }
    for uid in (CURTAIN, ATTIC, TERRACE):
        assert "device_class" not in _state(hass, uid).attributes, uid


async def test_features_follow_the_control(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """Tilt only on the blind animation; position only with a position stream, read-only on a gate (§4)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    base = CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE | CoverEntityFeature.STOP
    tilt = CoverEntityFeature.OPEN_TILT | CoverEntityFeature.CLOSE_TILT | CoverEntityFeature.SET_TILT_POSITION

    covers = (BLIND, SHUTTER, GATE, WINDOW, PERGOLA, VENT)

    features = {uid: _state(hass, uid).attributes["supported_features"] for uid in covers}

    assert features == {
        BLIND: base | CoverEntityFeature.SET_POSITION | tilt,
        SHUTTER: base | CoverEntityFeature.SET_POSITION,  # a shadePosition state alone gives no slats
        GATE: base,
        WINDOW: base | CoverEntityFeature.SET_POSITION,
        PERGOLA: base,  # no position stream, no position command
        VENT: base,
    }


# ------------------------------------------------------------------- jalousie


@pytest.mark.parametrize("dropped", [BLIND_REPORTS])
async def test_a_jalousie_is_unknown_until_reported(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """No position, tilt, motion, closed flag or automation before the Miniserver reports them (§2, §6, §8)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    state = _state(hass, BLIND)

    assert state.state == STATE_UNKNOWN
    assert "current_position" not in state.attributes
    assert "current_tilt_position" not in state.attributes
    assert "is_sun_automation_enabled" not in state.attributes
    assert "automatic_text" not in state.attributes
    blind = _entity(hass, BLIND)
    assert (blind.is_opening, blind.is_closing, blind.is_closed) == (None, None, None)


async def test_a_jalousie_position_and_tilt_are_inverted(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Loxone 0.25 → 75 % open, slats 0.3 → tilt 70; 1.0 is closed ([O] 2026-09-10 sweep, §2)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    state = await _push(hass, loxone_harness, BLIND, BLIND_POSITION, 0.25)
    assert (state.state, state.attributes["current_position"]) == (STATE_OPEN, 75)
    state = await _push(hass, loxone_harness, BLIND, BLIND_SHADE, 0.3)
    assert state.attributes["current_tilt_position"] == 70
    state = await _push(hass, loxone_harness, BLIND, BLIND_POSITION, 1.0)
    assert (state.state, state.attributes["current_position"]) == (STATE_CLOSED, 0)


async def test_a_shutter_has_no_tilt_even_with_a_slat_state(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``shadePosition`` matters only for animation 0 (§2): a shutter's report is not a tilt."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(SHUTTER_SHADE, 0.3)
    await wait_until(lambda: _entity(hass, SHUTTER).values.get("shadePosition") == 0.3)

    assert "current_tilt_position" not in _state(hass, SHUTTER).attributes


async def test_a_jalousie_position_write_is_inverted_and_not_optimistic(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``set_cover_position`` 30 sends ``manualPosition/70``; the state waits for the Miniserver (§3, §8)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    before = await _push(hass, loxone_harness, BLIND, BLIND_POSITION, 0.25)

    await _call(hass, "set_cover_position", BLIND, position=30)

    assert _writes(loxone_harness) == [f"{BLIND}/manualPosition/70"]
    assert _state(hass, BLIND) == before  # unchanged until the Miniserver reports the position
    state = await _push(hass, loxone_harness, BLIND, BLIND_POSITION, 0.7)
    assert state.attributes["current_position"] == 30


async def test_slat_commands_are_bare(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Tilt 40 sends ``manualLamelle/60`` exactly - no jitter digits (§3, owner Q1, library LC-A.10-1)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _call(hass, "set_cover_tilt_position", BLIND, tilt_position=40)
    await _call(hass, "set_cover_tilt_position", BLIND, tilt_position=40)
    await _call(hass, "open_cover_tilt", BLIND)
    await _call(hass, "close_cover_tilt", BLIND)

    assert _writes(loxone_harness) == [
        f"{BLIND}/manualLamelle/60",
        f"{BLIND}/manualLamelle/60",  # a repeat is the same command, not a perturbed one
        f"{BLIND}/manualLamelle/0",
        f"{BLIND}/manualLamelle/100",
    ]


async def test_jalousie_open_close_stop_words(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``FullUp``, ``FullDown``, ``stop`` - and a close is sent even when the blind already reads closed (§3, §8)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, BLIND, BLIND_POSITION, 1.0)

    for service in ("open_cover", "close_cover", "stop_cover"):
        await _call(hass, service, BLIND)

    assert _writes(loxone_harness) == [f"{BLIND}/FullUp", f"{BLIND}/FullDown", f"{BLIND}/stop"]


async def test_jalousie_motion_comes_from_up_and_down(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``up`` → opening, ``down`` → closing, neither → the position decides (§2) [D p. 87]."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, BLIND, BLIND_POSITION, 0.5)

    assert (await _push(hass, loxone_harness, BLIND, BLIND_UP, 1.0)).state == STATE_OPENING
    assert (await _push(hass, loxone_harness, BLIND, BLIND_UP, 0.0)).state == STATE_OPEN
    assert (await _push(hass, loxone_harness, BLIND, BLIND_DOWN, 1.0)).state == STATE_CLOSING


async def test_jalousie_attributes(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Raw-scale target and position, the two flags, and the automation from ``autoActive`` - not ``mode`` (§6)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, BLIND, BLIND_POSITION, 0.25)
    await _push(hass, loxone_harness, BLIND, BLIND_TARGET, 0.4)
    await _push(hass, loxone_harness, BLIND, BLIND_SAFETY, 1.0)
    await _push(hass, loxone_harness, BLIND, BLIND_AUTO, 1.0)
    state = await _push(hass, loxone_harness, BLIND, BLIND_AUTO_TEXT, "Sun protection")

    attributes = state.attributes
    assert attributes["target_position"] == 0.4  # the raw Loxone scale, not an open percent
    assert attributes["current_position_loxone_style"] == 0.25
    assert (attributes["safety_active"], attributes["movement_locked"]) == (True, False)
    assert attributes["is_sun_automation_enabled"] is True
    assert attributes["automatic_text"] == "Sun protection"
    assert "device_type" not in attributes  # compat entries only (D-4)

    loxone_harness.push(BLIND_MODE, 1.0)  # the undocumented ConfigMode never decides anything
    state = await _push(hass, loxone_harness, BLIND, BLIND_AUTO, 0.0)
    assert state.attributes["is_sun_automation_enabled"] is False
    assert "is_sun_automation_enabled" not in _state(hass, SHUTTER).attributes  # not automatic


async def test_sun_automation_entity_methods(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The three methods WP-B.28 calls send ``auto``, ``NoAuto``, ``shade`` (§4, ``select.md`` §3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    blind = _entity(hass, BLIND)

    await blind.async_enable_sun_automation()
    await blind.async_disable_sun_automation()
    await blind.async_quick_shade()

    assert _writes(loxone_harness) == [f"{BLIND}/auto", f"{BLIND}/NoAuto", f"{BLIND}/shade"]


async def test_sun_automation_is_refused_without_the_automatic(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A Jalousie without ``isAutomatic`` refuses all three; quick shade needs slats too (§4)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    shutter = _entity(hass, SHUTTER)

    for method in (shutter.async_enable_sun_automation, shutter.async_disable_sun_automation):
        with pytest.raises(ServiceValidationError) as raised:
            await method()
        assert raised.value.translation_key == "sun_automation_unsupported"
    with pytest.raises(ServiceValidationError) as raised:
        await shutter.async_quick_shade()
    assert raised.value.translation_key == "quick_shade_unsupported"
    assert _writes(loxone_harness) == []


# ------------------------------------------------------------------------ gate


async def test_a_gate_reads_active_and_an_uninverted_position(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``active`` 1 opening, -1 closing; ``position`` 0.5 is 50 %, 1 = open (§2) [D p. 68]."""
    await _set_up(hass, mock_config_entry, setup_integration)

    state = await _push(hass, loxone_harness, GATE, GATE_POSITION, 0.5)
    assert (state.state, state.attributes["current_position"]) == (STATE_OPEN, 50)
    assert (await _push(hass, loxone_harness, GATE, GATE_ACTIVE, 1.0)).state == STATE_OPENING
    assert (await _push(hass, loxone_harness, GATE, GATE_ACTIVE, -1.0)).state == STATE_CLOSING
    assert (await _push(hass, loxone_harness, GATE, GATE_ACTIVE, 0.0)).state == STATE_OPEN
    state = await _push(hass, loxone_harness, GATE, GATE_PREVENT_OPEN, 1.0)
    assert (state.attributes["prevent_open"], state.attributes["prevent_close"]) == (True, False)


async def test_gate_open_close_stop_words(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``open``, ``close`` and the library's ``gate_stop_command`` (``F#34``)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    for service in ("open_cover", "close_cover", "stop_cover"):
        await _call(hass, service, GATE)

    assert _writes(loxone_harness) == [f"{GATE}/open", f"{GATE}/close", f"{GATE}/stop"]


async def test_a_gate_position_write_is_refused_while_lc_r5a_5_is_open(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """No ``SET_POSITION``; the service and the method both refuse; nothing is sent (§3, §4)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert not _state(hass, GATE).attributes["supported_features"] & CoverEntityFeature.SET_POSITION
    with pytest.raises(ServiceNotSupported):
        await _call(hass, "set_cover_position", GATE, position=30)
    with pytest.raises(ServiceValidationError) as raised:
        await _entity(hass, GATE).async_set_cover_position(position=30)
    assert raised.value.translation_key == "gate_position_unverified"
    assert _writes(loxone_harness) == []


async def test_the_gate_flag_is_the_single_flip_point(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Once ``LC-R.5a-5`` passes, the flag alone opens ``SET_POSITION`` and the library's word goes out."""
    monkeypatch.setattr(cover, "GATE_POSITION_VERIFIED", True)
    await _set_up(hass, mock_config_entry, setup_integration)

    assert _state(hass, GATE).attributes["supported_features"] & CoverEntityFeature.SET_POSITION
    await _call(hass, "set_cover_position", GATE, position=30)

    assert _writes(loxone_harness) == [f"{GATE}/manualPosition/30"]


# ---------------------------------------------------------------------- window


async def test_window_words_and_position(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``fullopen``, ``fullclose``, ``moveToPosition/30`` (0 = closed) and ``stop`` (§3) [D p. 142]."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _call(hass, "open_cover", WINDOW)
    await _call(hass, "close_cover", WINDOW)
    await _call(hass, "set_cover_position", WINDOW, position=30)
    await _call(hass, "stop_cover", WINDOW)

    assert _writes(loxone_harness) == [
        f"{WINDOW}/fullopen",
        f"{WINDOW}/fullclose",
        f"{WINDOW}/moveToPosition/30",
        f"{WINDOW}/stop",
    ]


@pytest.mark.parametrize("direction", [None, 0.0, 1.0, -1.0], ids=["unreported", "idle", "opening", "closing"])
async def test_window_stop_is_unconditional(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    direction: float | None,
) -> None:
    """``stop`` goes out whatever the window reports about its motion (library ``LC-A.10-2``)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    if direction is not None:
        loxone_harness.push(WINDOW_DIRECTION, direction)
        await wait_until(lambda: _entity(hass, WINDOW).values.get("direction") == direction)

    await _call(hass, "stop_cover", WINDOW)

    assert _writes(loxone_harness) == [f"{WINDOW}/stop"]


async def test_window_reads_direction_position_and_target(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``direction`` 1 opening, -1 closing; ``position`` 0.25 is 25 %, not inverted (§2) [D p. 141]."""
    await _set_up(hass, mock_config_entry, setup_integration)

    state = await _push(hass, loxone_harness, WINDOW, WINDOW_POSITION, 0.25)
    assert (state.state, state.attributes["current_position"]) == (STATE_OPEN, 25)
    assert (await _push(hass, loxone_harness, WINDOW, WINDOW_DIRECTION, 1.0)).state == STATE_OPENING
    assert (await _push(hass, loxone_harness, WINDOW, WINDOW_DIRECTION, -1.0)).state == STATE_CLOSING
    state = await _push(hass, loxone_harness, WINDOW, WINDOW_TARGET, 0.6)
    assert state.attributes["target_position"] == 0.6


# ------------------------------------------------------------ refusals, errors


async def test_a_locked_jalousie_refuses_commands(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``jLocked.locked = 1`` → the translated ``ServiceValidationError``, nothing sent (``foundation.md`` §5)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(BLIND_LOCK, '{"locked":1,"reason":"x"}')
    await wait_until(lambda: _state(hass, BLIND).attributes["locked"] is True)

    for service, data in (("open_cover", {}), ("set_cover_position", {"position": 30})):
        with pytest.raises(ServiceValidationError) as raised:
            await _call(hass, service, BLIND, **data)
        assert raised.value.translation_key == "control_locked_by_visualisation"
    with pytest.raises(ServiceValidationError) as raised:
        await _entity(hass, BLIND).async_enable_sun_automation()
    assert raised.value.translation_key == "control_locked_by_visualisation"
    assert _writes(loxone_harness) == []


async def test_a_failed_command_raises_command_failed(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A refused write reaches the caller as the translated ``HomeAssistantError``."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.inject(Fault.LL_CODE_477, route=f"jdev/sps/io/{GATE}")

    with pytest.raises(HomeAssistantError) as raised:
        await _call(hass, "stop_cover", GATE)

    assert type(raised.value) is HomeAssistantError
    assert raised.value.translation_key == "command_failed"


# ------------------------------------------------------------------ snapshot


async def test_every_cover_entity(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    snapshot: SnapshotAssertion,
) -> None:
    """Registry entry and state of every cover."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, BLIND, BLIND_POSITION, 0.25)
    await _push(hass, loxone_harness, GATE, GATE_ACTIVE, 1.0)

    await snapshot_platform(hass, er.async_get(hass), snapshot, mock_config_entry.entry_id)


@pytest.mark.skipif(
    not HA_STORES_2026_12_CAPABILITIES,
    reason="core#193982 added the cover tilt capability attributes for Home Assistant 2026.12",
)
async def test_home_assistant_2026_12_stores_the_tilt_defaults_in_the_registry_capabilities(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Pin what HA 2026.12 stores for a ``SET_TILT_POSITION`` cover (core#193982, [D] installed source 2026.12.0b3).

    The values are core's defaults (100 and ``[0]``), not this
    integration's — which is why ``tests/snapshot_compat.py`` normalizes
    them; this test is why that list cannot rot.
    """
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, BLIND, BLIND_POSITION, 0.25)
    registry_entry = er.async_get(hass).async_get(_entity_id(hass, BLIND))
    assert registry_entry is not None
    assert registry_entry.capabilities == {COVER_OPEN_TILT_POSITION: 100, COVER_CLOSED_TILT_POSITIONS: [0]}


@pytest.mark.skipif(
    HA_STORES_2026_12_CAPABILITIES,
    reason="before core#193982 (Home Assistant 2026.12) a cover stored capabilities only for supported speeds",
)
async def test_home_assistant_2026_11_keeps_tilt_out_of_the_registry_capabilities(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Pin the floor behaviour the 2026.12 pin above contrasts with (core#193982, [D] installed source 2026.11.0)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, BLIND, BLIND_POSITION, 0.25)
    registry_entry = er.async_get(hass).async_get(_entity_id(hass, BLIND))
    assert registry_entry is not None
    assert registry_entry.capabilities is None


# ------------------------------------------------------------------- helpers


def test_the_helpers_keep_unknown_unknown() -> None:
    """No kind is no class (and ``AWNING`` has no row); ``None`` stays unknown; motion maps one to one."""
    assert cover.device_class_of(None) is None
    assert cover.device_class_of(CoverKind.AWNING) is None
    assert cover.device_class_of(CoverKind.GARAGE) is CoverDeviceClass.GARAGE
    assert cover.whole_percent(None) is None
    assert cover.whole_percent(74.6) == 75
    assert cover.motion_flags(None) == (None, None)
    assert cover.motion_flags(MotionDirection.STOPPED) == (False, False)
    assert cover.motion_flags(MotionDirection.OPENING) == (True, False)
    assert cover.motion_flags(MotionDirection.CLOSING) == (False, True)


async def test_a_compat_jalousie_keeps_the_frozen_device_type(
    hass: HomeAssistant,
    legacy_compat_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """The jalousie keeps its ``Jalousie`` label on a compat entry.

    Audit P.2 7c: the static attributes are only on the states of a taken-over
    entry with *Legacy compatibility* on (owner decision D-4), so this one
    assertion runs there while the behaviour test above runs on a plain entry.
    """
    await _set_up(hass, legacy_compat_entry, setup_integration)
    assert _state(hass, BLIND).attributes["device_type"] == "Jalousie"
