"""The button platform on the fake Miniserver (WP-B.15, ``docs/spec/entities/button.md``).

Real ``hass``, real ``button.press`` calls with ``blocking=True``, the library's
fake: the fixture house ("Hallway Button", a plain ``Pushbutton``) plus
``tests/fixtures/controls/B.15.json``:

* "Doorbell Button" (plain), "Movie Scene" (``details.type`` 511 → a scene, no
  button), "Virtual Input" (``details.type`` 71 → behaves as a push button),
  "Read-only Button" (``restrictions`` bit 1 → no button), "Locked Button"
  (lockable: it builds, but a press is refused);
* "Blind Rocker" (``UpDownDigital``): ``Up`` and ``Down``;
* "Old Entry" (``Intercom``) with a door-strike output, "Front Door"
  (``IntercomV2``) with a buzzer and a garage-release output: an ``Answer`` button
  plus one button per output on the intercom's device;
* "Kitchen Smoke" (``availableAlarms``) → Mute/Confirm; "Cellar Smoke" (no detail)
  → neither;
* "House Alarm" (unsecured) → Acknowledge; "Vault Alarm" (``isSecured``) → none;
* "Bathroom Vent" (``Ventilation``) → Acknowledge filter change.

A button has no state to read back (``button.md`` §1): every test asserts the wire
command the fake received and the identity in the registry, never an invented state.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, Final

import pytest
from aioloxone.structure import parse_structure
from aioloxone.testing import Fault
from custom_components.loxone_miniserver import button
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.const import STATE_UNAVAILABLE, Platform
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import snapshot_platform
from tests.conftest import initial_states
from tests.helpers import wait_until

if TYPE_CHECKING:
    from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
    from homeassistant.core import HomeAssistant, State
    from homeassistant.helpers.entity_registry import RegistryEntry
    from pytest_homeassistant.common import MockConfigEntry
    from syrupy.assertion import SnapshotAssertion
    from tests.conftest import FakeConfigFactory, Loxapp3With, SetupIntegration

P: Final = "00000000-0000-0000-000000000000"
HALL_BUTTON: Final = P + "5001"
DOORBELL: Final = P + "d501"
MOVIE_SCENE: Final = P + "d511"
VIRTUAL_INPUT: Final = P + "d521"
READ_ONLY: Final = P + "d531"
LOCKED, LOCKED_JLOCK = P + "d5c1", P + "d5c9"
ROCKER = P + "d541"
ROCKER_UP: Final = ROCKER + "/up"
ROCKER_DOWN: Final = ROCKER + "/down"
INTERCOM = P + "d551"
INTERCOM_ANSWER: Final = INTERCOM + "/answer"
INTERCOM_STRIKE: Final = INTERCOM + "/S1"
INTERCOM_V2 = P + "d561"
INTERCOM_V2_ANSWER: Final = INTERCOM_V2 + "/answer"
BUZZER: Final = INTERCOM_V2 + "/S1"
GARAGE_RELEASE: Final = INTERCOM_V2 + "/S2"
SMOKE = P + "d571"
SMOKE_MUTE: Final = SMOKE + "/mute"
SMOKE_CONFIRM: Final = SMOKE + "/confirm"
SMOKE_SILENT: Final = P + "d581"
ALARM = P + "d591"
ALARM_QUIT: Final = ALARM + "/quit"
ALARM_SECURED: Final = P + "d5a1"
VENT = P + "d5b1"
VENT_FILTER: Final = VENT + "/ack-filter-change"

#: Every button the platform must build, and the state it must build (button.md §1).
BUILT: Final = frozenset(
    {
        HALL_BUTTON,
        DOORBELL,
        VIRTUAL_INPUT,
        LOCKED,
        ROCKER_UP,
        ROCKER_DOWN,
        INTERCOM_ANSWER,
        INTERCOM_STRIKE,
        INTERCOM_V2_ANSWER,
        BUZZER,
        GARAGE_RELEASE,
        SMOKE_MUTE,
        SMOKE_CONFIRM,
        ALARM_QUIT,
        VENT_FILTER,
    }
)

#: The controls the platform must build nothing for: a scene button, a read-only
#: button, a silent smoke detector and a secured alarm (``button.md`` §1-§2).
ABSENT: Final = frozenset(
    {MOVIE_SCENE, READ_ONLY, f"{SMOKE_SILENT}/mute", f"{SMOKE_SILENT}/confirm", f"{ALARM_SECURED}/quit"}
)


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The fixture house plus the WP-B.15 overlay; buttons read no state, so nothing is pre-served specially."""
    document = loxapp3_with("B.15")
    return loxone_fake_config_factory(document, states=initial_states(document))


async def _set_up(hass: HomeAssistant, entry: MockConfigEntry, setup_integration: SetupIntegration) -> None:
    entry.add_to_hass(hass)
    await setup_integration(hass, entry, platforms=[Platform.BUTTON])


def _entity_id(hass: HomeAssistant, uid: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id("button", DOMAIN, uid)
    assert entity_id is not None, uid
    return entity_id


def _state(hass: HomeAssistant, uid: str) -> State:
    state = hass.states.get(_entity_id(hass, uid))
    assert state is not None, uid
    return state


def _entry(hass: HomeAssistant, uid: str) -> RegistryEntry:
    entry = er.async_get(hass).async_get(_entity_id(hass, uid))
    assert entry is not None, uid
    return entry


def _writes(harness: MiniserverHarness) -> list[str]:
    """Every ``io`` write the fake accepted, as ``<uuid>/<action>``."""
    prefix = "jdev/sps/io/"
    return [sent.command.removeprefix(prefix) for sent in harness.sent if sent.command.startswith(prefix)]


async def _press(hass: HomeAssistant, uid: str, **data: Any) -> None:
    await hass.services.async_call("button", "press", {"entity_id": _entity_id(hass, uid), **data}, blocking=True)


# ------------------------------------------------------------------- inventory


async def test_the_button_inventory(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """``button.md`` §1: the frozen and new ids, their names; the scene, read-only, silent and secured ones absent."""
    await _set_up(hass, mock_config_entry, setup_integration)
    entities = er.async_get(hass)
    registered = er.async_entries_for_config_entry(entities, mock_config_entry.entry_id)
    built = {entry.unique_id: entry for entry in registered}

    assert set(built) == set(BUILT)
    assert ABSENT.isdisjoint(built)

    # main entities take the device name (no own name); the outputs take their own Loxone name.
    for uid in (HALL_BUTTON, DOORBELL, VIRTUAL_INPUT, LOCKED):
        assert built[uid].original_name is None
        assert built[uid].translation_key is None
    # the door-strike output's name is prefixed with its intercom's, so the prefix is stripped (§2).
    assert built[INTERCOM_STRIKE].original_name == "Door Strike"
    assert built[BUZZER].original_name == "Buzzer"
    assert built[GARAGE_RELEASE].original_name == "Garage Release"
    for uid in (INTERCOM_STRIKE, BUZZER, GARAGE_RELEASE):
        assert built[uid].translation_key is None

    named = {
        ROCKER_UP: ("up", "Up"),
        ROCKER_DOWN: ("down", "Down"),
        INTERCOM_ANSWER: ("answer", "Answer"),
        INTERCOM_V2_ANSWER: ("answer", "Answer"),
        ALARM_QUIT: ("acknowledge_alarm", "Acknowledge"),
        SMOKE_MUTE: ("mute_smoke_alarm", "Mute siren"),
        SMOKE_CONFIRM: ("confirm_smoke_alarm", "Confirm alarm"),
        VENT_FILTER: ("acknowledge_filter", "Acknowledge filter change"),
    }
    for uid, (key, name) in named.items():
        assert (built[uid].translation_key, built[uid].original_name) == (key, name)
        assert built[uid].disabled_by is None


async def test_a_button_is_available_before_any_report(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """A button has no state to read, so it is available on the connection alone — never "unavailable" (§1)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert _state(hass, DOORBELL).state != STATE_UNAVAILABLE


async def test_an_output_rides_the_intercom_device(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """An intercom output button rides the intercom's device, not one of its own (``button.md`` §4, I-D1)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    devices = dr.async_get(hass)
    intercom = devices.async_get_device_by_identifier((DOMAIN, INTERCOM), mock_config_entry.entry_id)
    assert intercom is not None

    assert _entry(hass, INTERCOM_STRIKE).device_id == intercom.id
    assert _entry(hass, INTERCOM_ANSWER).device_id == intercom.id
    assert devices.async_get_device_by_identifier((DOMAIN, INTERCOM_STRIKE), mock_config_entry.entry_id) is None


# ---------------------------------------------------------------------- presses


PRESSES: Final = [
    pytest.param(HALL_BUTTON, f"{HALL_BUTTON}/pulse", id="pushbutton"),
    pytest.param(VIRTUAL_INPUT, f"{VIRTUAL_INPUT}/pulse", id="virtual-input-71-is-a-push-button"),
    pytest.param(ROCKER_UP, f"{ROCKER}/PulseUp", id="rocker-up"),
    pytest.param(ROCKER_DOWN, f"{ROCKER}/PulseDown", id="rocker-down"),
    pytest.param(INTERCOM_ANSWER, f"{INTERCOM}/answer", id="intercom-answer"),
    pytest.param(INTERCOM_V2_ANSWER, f"{INTERCOM_V2}/answer", id="intercomv2-answer"),
    pytest.param(INTERCOM_STRIKE, f"{INTERCOM_STRIKE}/pulse", id="intercom-output-own-uuid"),
    pytest.param(BUZZER, f"{BUZZER}/pulse", id="intercomv2-output-one"),
    pytest.param(GARAGE_RELEASE, f"{GARAGE_RELEASE}/pulse", id="intercomv2-output-two"),
    pytest.param(ALARM_QUIT, f"{ALARM}/quit", id="alarm-acknowledge"),
    pytest.param(SMOKE_MUTE, f"{SMOKE}/mute", id="smoke-mute"),
    pytest.param(SMOKE_CONFIRM, f"{SMOKE}/confirm", id="smoke-confirm"),
    pytest.param(VENT_FILTER, f"{VENT}/ackFilterChange", id="ventilation-filter"),
]


@pytest.mark.parametrize(("uid", "wire"), PRESSES)
async def test_a_press_sends_the_documented_command_once(  # noqa: PLR0913 - the fixtures plus the parameter row
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    uid: str,
    wire: str,
) -> None:
    """``button.md`` §2: the impulse word to the right uuid; a press sends one command (``foundation.md`` §4)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _press(hass, uid)
    await hass.async_block_till_done()

    assert _writes(loxone_harness) == [wire]


# ------------------------------------------------------------- refusals, errors


async def test_a_locked_button_refuses_and_sends_nothing(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``jLocked.locked = 1`` → the translated refusal, and nothing leaves the house (``foundation.md`` §5)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(LOCKED_JLOCK, '{"locked":1,"reason":"x"}')
    await wait_until(lambda: _state(hass, LOCKED).attributes["locked"] is True)

    with pytest.raises(ServiceValidationError) as raised:
        await _press(hass, LOCKED)

    assert raised.value.translation_domain == DOMAIN
    assert raised.value.translation_key == "control_locked_by_visualisation"
    assert _writes(loxone_harness) == []


async def test_a_rejected_press_raises_command_failed(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A press the Miniserver refuses reaches the caller as a translated ``HomeAssistantError`` (§4)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.inject(Fault.LL_CODE_477, route=f"jdev/sps/io/{DOORBELL}")

    with pytest.raises(HomeAssistantError) as raised:
        await _press(hass, DOORBELL)

    assert type(raised.value) is HomeAssistantError
    assert raised.value.translation_key == "command_failed"


# -------------------------------------------------------------------- snapshot


async def test_every_button_entity(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    snapshot: SnapshotAssertion,
) -> None:
    """Registry entry and state of every button this house builds."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await snapshot_platform(hass, er.async_get(hass), snapshot, mock_config_entry.entry_id)


# --------------------------------------------------------------------- helpers


def test_the_description_default_is_never_a_silent_press() -> None:
    """A row without a command is a defect: it raises instead of pressing nothing."""
    description = button.LoxoneButtonDescription(key="bare")

    assert description.writes is True
    with pytest.raises(NotImplementedError):
        description.press_cmd(None)  # type: ignore[arg-type]


def test_a_detector_advertises_handling_only_when_it_can_raise(loxapp3_with: Loxapp3With) -> None:
    """``availableAlarms`` read through the library: a mask names a capability, its absence names none."""
    structure = parse_structure(json.dumps(loxapp3_with("B.15")).encode())

    assert button.smoke_alarm_advertises_handling(structure.all_controls[SMOKE]) is True
    assert button.smoke_alarm_advertises_handling(structure.all_controls[SMOKE_SILENT]) is False
