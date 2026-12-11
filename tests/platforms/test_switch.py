"""The switch platform on the fake Miniserver (WP-B.14, ``docs/spec/entities/switch.md``).

Real ``hass``, real ``switch`` service calls with ``blocking=True``, the library's
fake: the fixture house ("Hall Light", a ``Switch``) plus
``tests/fixtures/controls/B.14.json``:

* "Stairwell" / "Bathroom Fan" / "Old Timer": ``TimedSwitch`` with
  ``isStairwayLs`` true / false / not published;
* "Porch Switch": a lockable ``Switch``; "Garage Socket": a read-only one
  (``restrictions`` bit 1);
* "Door Intercom": an ``IntercomV2`` with ``muted``;
* "Bedroom Climate" (with ``timerModes``) / "Study Climate" (without): ``IRoomControllerV2``;
* "Lounge" (with a ``presence`` state) / "Pantry" (without): ``LightControllerV2``;
* "Bath Speaker" (presence mask 3) / "Den Speaker" (mask 2): ``AudioZoneV2``.

Every value is synthetic. The fake starts **without** any of the switches' read
states, so each switch begins unknown; a command never moves a state here (no
echo is taught): the state is what the Miniserver reports (``switch.md`` §2).
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, Final

import pytest
from aioloxone.structure import parse_structure
from aioloxone.testing import Fault
from custom_components.loxone_miniserver import switch
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNKNOWN, EntityCategory, Platform
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import snapshot_platform
from tests.conftest import initial_states
from tests.helpers import wait_until

if TYPE_CHECKING:
    from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
    from homeassistant.core import HomeAssistant, State
    from pytest_homeassistant.common import MockConfigEntry
    from syrupy.assertion import SnapshotAssertion
    from tests.conftest import FakeConfigFactory, Loxapp3With, SetupIntegration

P: Final = "00000000-0000-0000-000000000000"
HALL_LIGHT: Final = "00000000-0000-0000-0000000000001001"
HALL_LIGHT_ACTIVE: Final = "00000000-0000-0000-0000000000001002"
STAIRWELL, STAIRWELL_DELAY, STAIRWELL_TOTAL = P + "d401", P + "d402", P + "d403"
FAN, FAN_DELAY = P + "d411", P + "d412"
OLD_TIMER, OLD_TIMER_DELAY = P + "d421", P + "d422"
PORCH, PORCH_LOCK = P + "d431", P + "d439"
GARAGE: Final = P + "d441"
INTERCOM, INTERCOM_MUTED = P + "d451", P + "d452"
MUTE: Final = INTERCOM + "/mute"
BEDROOM, BEDROOM_ENTRIES = P + "d461", P + "d462"
BEDROOM_OVERRIDE: Final = BEDROOM + "_override"
STUDY, STUDY_ENTRIES = P + "d471", P + "d472"
STUDY_OVERRIDE: Final = STUDY + "_override"
LOUNGE, LOUNGE_PRESENCE = P + "d481", P + "d484"
PANTRY: Final = P + "d4b1"
BATH_SPEAKER, BATH_PRESENCE = P + "d491", P + "d493"
DEN_SPEAKER, DEN_PRESENCE = P + "d4a1", P + "d4a3"

#: The read streams of every switch: the fake does not serve them, so each switch starts unknown.
READ_STATES: Final = frozenset(
    {
        HALL_LIGHT_ACTIVE,
        STAIRWELL_DELAY,
        STAIRWELL_TOTAL,
        FAN_DELAY,
        P + "d413",
        OLD_TIMER_DELAY,
        P + "d423",
        P + "d432",
        INTERCOM_MUTED,
        BEDROOM_ENTRIES,
        STUDY_ENTRIES,
        LOUNGE_PRESENCE,
        BATH_PRESENCE,
        DEN_PRESENCE,
    }
)

#: ``overrideEntries`` payloads (``start``/``end`` seconds since 2009, ``end`` 0 = still active).
NO_OVERRIDE: Final = "[]"
COMFORT_ENTRY: Final = '[{"start":100,"end":0,"reason":3}]'
PRESENCE_ENTRY: Final = '[{"start":100,"end":0,"reason":1}]'
PRESENCE_AND_COMFORT: Final = '[{"start":100,"end":0,"reason":1},{"start":200,"end":0,"reason":3}]'
WINDOW_AND_LOAD_SHEDDING: Final = '[{"start":100,"end":0,"reason":2},{"start":200,"end":0,"reason":17}]'


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The fixture house plus the WP-B.14 overlay, the switches' read states not served."""
    document = loxapp3_with("B.14")
    states = initial_states(document)
    for uuid in READ_STATES:
        states.pop(uuid, None)
    return loxone_fake_config_factory(document, states=states)


async def _set_up(hass: HomeAssistant, entry: MockConfigEntry, setup_integration: SetupIntegration) -> None:
    entry.add_to_hass(hass)
    await setup_integration(hass, entry, platforms=[Platform.SWITCH])


def _entity_id(hass: HomeAssistant, uid: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id("switch", DOMAIN, uid)
    assert entity_id is not None, uid
    return entity_id


def _state(hass: HomeAssistant, uid: str) -> State:
    state = hass.states.get(_entity_id(hass, uid))
    assert state is not None, uid
    return state


def _writes(harness: MiniserverHarness) -> list[str]:
    """Every ``io`` write the fake accepted, as ``<uuid>/<action>``."""
    prefix = "jdev/sps/io/"
    return [sent.command.removeprefix(prefix) for sent in harness.sent if sent.command.startswith(prefix)]


async def _call(hass: HomeAssistant, service: str, uid: str, **data: Any) -> None:
    await hass.services.async_call("switch", service, {"entity_id": _entity_id(hass, uid), **data}, blocking=True)


async def _push(hass: HomeAssistant, harness: MiniserverHarness, uid: str, uuid: str, value: float | str) -> State:
    """Push one value and wait until the entity has written a state that differs from the one before."""
    before = _state(hass, uid)
    harness.push(uuid, value)
    await wait_until(lambda: _state(hass, uid) != before)
    return _state(hass, uid)


# ------------------------------------------------------------------ inventory


async def test_the_switch_inventory(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """``switch.md`` §1: frozen ids, names, categories; the read-only, presence-less and denied ones are absent."""
    await _set_up(hass, mock_config_entry, setup_integration)
    entities = er.async_get(hass)
    devices = dr.async_get(hass)

    entries = er.async_entries_for_config_entry(entities, mock_config_entry.entry_id)
    built = {entry.unique_id: entry for entry in entries}

    assert set(built) == {
        HALL_LIGHT,
        STAIRWELL,
        FAN,
        OLD_TIMER,
        PORCH,
        MUTE,
        BEDROOM_OVERRIDE,
        STUDY_OVERRIDE,
        LOUNGE_PRESENCE,
        BATH_PRESENCE,
    }
    # GARAGE: read-only (restrictions bit 1); PANTRY: no presence state; DEN_SPEAKER: one presence bit only.
    assert {GARAGE, PANTRY, DEN_PRESENCE}.isdisjoint(built)
    for uid in (HALL_LIGHT, STAIRWELL, FAN, OLD_TIMER, PORCH):
        assert built[uid].original_name is None
        assert built[uid].entity_category is None
    expected = {
        MUTE: ("mute", "Mute", None, INTERCOM),
        BEDROOM_OVERRIDE: ("comfort_override", "Comfort override", EntityCategory.CONFIG, BEDROOM),
        LOUNGE_PRESENCE: ("presence_detection", "Presence", EntityCategory.CONFIG, LOUNGE),
        BATH_PRESENCE: ("presence_simulation", "Presence", EntityCategory.CONFIG, BATH_SPEAKER),
    }
    for uid, (key, name, category, owner) in expected.items():
        entry = built[uid]
        assert (entry.translation_key, entry.original_name, entry.entity_category) == (key, name, category)
        device = devices.async_get_device_by_identifier((DOMAIN, owner), mock_config_entry.entry_id)
        assert device is not None
        assert entry.device_id == device.id  # rides its control's own device, no device of its own (I-D1)
        assert entry.disabled_by is None
    assert "device_type" not in _state(hass, STAIRWELL).attributes  # compat entries only (D-4)


async def test_a_compat_switch_keeps_the_frozen_device_type(
    hass: HomeAssistant, legacy_compat_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """The stairwell timer keeps ``TimeSwitch`` on a compat entry (``foundation.md`` §9, frozen).

    Audit P.2 7c: the static attributes are only on the states of a taken-over
    entry with *Legacy compatibility* on (owner decision D-4), so this one
    assertion runs there while the behaviour test above runs on a plain entry.
    """
    await _set_up(hass, legacy_compat_entry, setup_integration)
    assert _state(hass, STAIRWELL).attributes["device_type"] == "TimeSwitch"


# ------------------------------------------------------- read back, never optimistic

ROUND_TRIPS: Final = [
    pytest.param(HALL_LIGHT, HALL_LIGHT_ACTIVE, 1.0, 0.0, f"{HALL_LIGHT}/on", f"{HALL_LIGHT}/off", id="switch"),
    pytest.param(STAIRWELL, STAIRWELL_DELAY, 30.0, 0.0, f"{STAIRWELL}/pulse", f"{STAIRWELL}/off", id="stairwell"),
    pytest.param(FAN, FAN_DELAY, -1.0, 0.0, f"{FAN}/on", f"{FAN}/off", id="comfort-timer"),
    pytest.param(MUTE, INTERCOM_MUTED, 1.0, 0.0, f"{INTERCOM}/mute/1", f"{INTERCOM}/mute/0", id="mute"),
    pytest.param(
        BEDROOM_OVERRIDE,
        BEDROOM_ENTRIES,
        COMFORT_ENTRY,
        NO_OVERRIDE,
        f"{BEDROOM}/override/1",
        f"{BEDROOM}/stopOverride",
        id="override-timer-modes",
    ),
    pytest.param(
        STUDY_OVERRIDE,
        STUDY_ENTRIES,
        COMFORT_ENTRY,
        NO_OVERRIDE,
        f"{STUDY}/override/1",
        f"{STUDY}/stopOverride",
        id="override-no-list",
    ),
    pytest.param(
        LOUNGE_PRESENCE, LOUNGE_PRESENCE, 3.0, 2.0, f"{LOUNGE}/presence/on", f"{LOUNGE}/presence/off", id="lcv2"
    ),
    pytest.param(
        BATH_PRESENCE,
        BATH_PRESENCE,
        1.0,
        0.0,
        f"{BATH_SPEAKER}/presence/on",
        f"{BATH_SPEAKER}/presence/off",
        id="zone",
    ),
]


@pytest.mark.parametrize(("uid", "stream", "on_value", "off_value", "on_wire", "off_wire"), ROUND_TRIPS)
async def test_a_switch_reads_back_and_never_assumes(  # noqa: PLR0913 - the fixtures plus the parameter row
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    uid: str,
    stream: str,
    on_value: float | str,
    off_value: float | str,
    on_wire: str,
    off_wire: str,
) -> None:
    """Unknown until reported; pushed values decide; each command is the exact lowercase wire word and moves nothing."""
    await _set_up(hass, mock_config_entry, setup_integration)
    assert _state(hass, uid).state == STATE_UNKNOWN

    assert (await _push(hass, loxone_harness, uid, stream, off_value)).state == STATE_OFF
    await _call(hass, "turn_on", uid)
    await hass.async_block_till_done()
    assert _writes(loxone_harness) == [on_wire]
    assert _state(hass, uid).state == STATE_OFF  # the reply proves nothing; the Miniserver did not report

    assert (await _push(hass, loxone_harness, uid, stream, on_value)).state == STATE_ON
    await _call(hass, "turn_off", uid)
    await hass.async_block_till_done()
    assert _writes(loxone_harness) == [on_wire, off_wire]
    assert _state(hass, uid).state == STATE_ON


# ------------------------------------------------------------------ TimedSwitch


async def test_a_timed_switch_without_its_kind_refuses_turn_on(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``isStairwayLs`` missing: a translated refusal naming the detail, nothing sent; turn-off is still ``off``."""
    await _set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "turn_on", OLD_TIMER)

    assert raised.value.translation_domain == DOMAIN
    assert raised.value.translation_key == "timed_switch_kind_unknown"
    assert raised.value.translation_placeholders == {"detail": "isStairwayLs"}
    assert _writes(loxone_harness) == []

    await _call(hass, "turn_off", OLD_TIMER)
    assert _writes(loxone_harness) == [f"{OLD_TIMER}/off"]


async def test_a_timed_switch_shows_its_countdown(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Remaining and total are attributes; remaining only while counting down; ``-1`` is on (``switch.md`` §2/§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    assert switch.ATTR_DEACTIVATION_DELAY not in _state(hass, STAIRWELL).attributes

    await _push(hass, loxone_harness, STAIRWELL, STAIRWELL_TOTAL, 120.0)
    state = await _push(hass, loxone_harness, STAIRWELL, STAIRWELL_DELAY, 30.0)
    assert state.state == STATE_ON
    assert state.attributes[switch.ATTR_DEACTIVATION_DELAY] == 30.0
    assert state.attributes[switch.ATTR_DEACTIVATION_DELAY_TOTAL] == 120.0

    state = await _push(hass, loxone_harness, STAIRWELL, STAIRWELL_DELAY, 0.0)
    assert state.state == STATE_OFF
    assert switch.ATTR_DEACTIVATION_DELAY not in state.attributes
    assert state.attributes[switch.ATTR_DEACTIVATION_DELAY_TOTAL] == 120.0

    state = await _push(hass, loxone_harness, STAIRWELL, STAIRWELL_DELAY, -1.0)
    assert state.state == STATE_ON  # permanently on: a real value, not "no value"
    assert switch.ATTR_DEACTIVATION_DELAY not in state.attributes


# --------------------------------------------------------------- comfort override


@pytest.mark.parametrize(
    ("entries", "expected"),
    [
        (NO_OVERRIDE, STATE_OFF),
        (PRESENCE_ENTRY, STATE_OFF),
        (WINDOW_AND_LOAD_SHEDDING, STATE_OFF),
        (COMFORT_ENTRY, STATE_ON),
        (PRESENCE_AND_COMFORT, STATE_ON),
    ],
    ids=["none", "presence-only", "window-and-load-shedding", "comfort", "presence-and-comfort"],
)
async def test_the_override_switch_reads_only_the_comfort_reason(  # noqa: PLR0913 - the fixtures plus two parameters
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    entries: str,
    expected: str,
) -> None:
    """A non-empty list is not enough: only a reason-3 entry is the owner's comfort override (``switch.md`` §2)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert (await _push(hass, loxone_harness, BEDROOM_OVERRIDE, BEDROOM_ENTRIES, entries)).state == expected


# --------------------------------------------------------------- presence bitmask


@pytest.mark.parametrize(
    ("mask", "expected"),
    [(1.0, STATE_OFF), (2.0, STATE_OFF), (3.0, STATE_ON), (4.0, STATE_OFF), (7.0, STATE_ON)],
    ids=["disp-only", "app-only", "both", "used-only", "all"],
)
async def test_lcv2_presence_needs_both_bits(  # noqa: PLR0913 - the fixtures plus two parameters
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    mask: float,
    expected: str,
) -> None:
    """Bits 0 **and** 1 allow presence; bit 1 alone does not (Structure File v17 p. 97)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert (await _push(hass, loxone_harness, LOUNGE_PRESENCE, LOUNGE_PRESENCE, mask)).state == expected


# ------------------------------------------------------------ refusals, errors


async def test_a_locked_switch_refuses_and_sends_nothing(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``jLocked.locked = 1`` → the translated ``ServiceValidationError``, nothing sent (``foundation.md`` §5)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(PORCH_LOCK, '{"locked":1,"reason":"x"}')
    await wait_until(lambda: _state(hass, PORCH).attributes["locked"] is True)

    for service in ("turn_on", "turn_off"):
        with pytest.raises(ServiceValidationError) as raised:
            await _call(hass, service, PORCH)
        assert raised.value.translation_key == "control_locked_by_visualisation"
    assert _writes(loxone_harness) == []


async def test_a_rejected_command_raises_command_failed(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A write the Miniserver refuses reaches the caller as the translated ``HomeAssistantError``."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.inject(Fault.LL_CODE_477, route=f"jdev/sps/io/{INTERCOM}")

    with pytest.raises(HomeAssistantError) as raised:
        await _call(hass, "turn_on", MUTE)

    assert type(raised.value) is HomeAssistantError
    assert raised.value.translation_key == "command_failed"


# ------------------------------------------------------------------ snapshot


async def test_every_switch_entity(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    snapshot: SnapshotAssertion,
) -> None:
    """Registry entry and state of every switch, a few of them reported."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, HALL_LIGHT, HALL_LIGHT_ACTIVE, 1.0)
    await _push(hass, loxone_harness, STAIRWELL, STAIRWELL_TOTAL, 120.0)
    await _push(hass, loxone_harness, STAIRWELL, STAIRWELL_DELAY, 45.0)
    await _push(hass, loxone_harness, BEDROOM_OVERRIDE, BEDROOM_ENTRIES, PRESENCE_ENTRY)

    await snapshot_platform(hass, er.async_get(hass), snapshot, mock_config_entry.entry_id)


# ------------------------------------------------------------------- helpers


def test_the_description_defaults_are_never_a_silent_switch() -> None:
    """A row without a read is unknown; a row without a command raises instead of sending nothing."""
    description = switch.LoxoneSwitchDescription(key="bare")

    assert description.writes is True
    assert description.is_on_fn(None, {}) is None  # type: ignore[arg-type]
    with pytest.raises(NotImplementedError):
        description.turn_on_cmd(None)  # type: ignore[arg-type]


def test_the_comfort_id_comes_from_the_timer_modes_or_is_the_documented_one(
    loxapp3_with: Loxapp3With,
) -> None:
    """``details.timerModes``' comfort entry; a block without it gets ``1`` (``switch.md`` §2)."""
    document = loxapp3_with("B.14")
    document["controls"][STUDY]["details"]["timerModes"] = [{"id": 0, "name": "Economy"}]
    structure = parse_structure(json.dumps(document).encode())

    assert switch.comfort_mode_id(structure.all_controls[BEDROOM]) == 1
    assert switch.comfort_mode_id(structure.all_controls[STUDY]) == 1


def test_a_writable_switch_row_names_both_builders() -> None:
    """Review minor 1 (the table-build assert as a test): a row that writes
    names both command builders; the ``_no_command`` sentinel is never shipped
    behind a writable row, where it would raise ``NotImplementedError``."""
    bad = [
        d.key
        for row in switch.SCHEMAS
        if isinstance(d := row.description, switch.LoxoneSwitchDescription)
        and d.writes
        # sentinel identity: the module's own default, not an equal lambda
        and (d.turn_on_cmd is switch._no_command or d.turn_off_cmd is switch._no_command)  # noqa: SLF001 - the sentinel is private on purpose
    ]
    assert not bad, f"writable switch rows without a command builder: {bad}"
