"""The alarm_control_panel platform on the fake Miniserver (WP-B.20, ``docs/spec/entities/alarm_control_panel.md``).

Real ``hass``, real ``alarm_control_panel.*`` calls with ``blocking=True``, the
library's fake: the fixture house plus ``tests/fixtures/controls/B.20.json``:

* "House Alarm" (unsecured ``Alarm``): the full state set — ``armed`` d592,
  ``level`` d593, ``disabledMove`` d594, ``armedAt`` d595, ``nextLevelAt`` d596,
  ``jLocked`` d597, ``nextLevel`` d598 — the control the state-model, command
  and lock tests drive;
* "Vault Alarm" (``isSecured``): ``armed`` d5a2 … ``nextLevelAt`` d5a6, the
  panel the code tests drive; the fake accepts the visualisation password
  ``ab12`` (synthetic, ``visu_code``).

The fake starts **without** any of the twelve Alarm states, so both panels are
``unknown`` after setup (``alarm_control_panel.md`` §2: "disarmed" there would
be a safety lie). Values are pushed with ``harness.push`` and every assertion
runs only after a ``wait_until`` on an observable effect or on a sentinel pushed
afterwards on the same socket — delivery order, never ``async_block_till_done``
alone (B.17-19 lesson). The arm direction is the live-verified ``F#1`` row
(read back 2026-09-13), the ``arming`` row is the [I] exit-delay reading
(``LC-R.5a-12``, open); the code never leaves the secured request
(``foundation.md`` §10).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Final, cast

import pytest
from aioloxone.testing import Fault
from custom_components.loxone_miniserver.alarm_control_panel import (
    ATTR_ARMED_AT,
    ATTR_ARMED_DELAY,
    ATTR_LEVEL,
    ATTR_NEXT_LEVEL,
    ATTR_NEXT_LEVEL_AT,
)
from custom_components.loxone_miniserver.const import (
    ALARM_CODE_FORMAT_NUMBER,
    ATTR_LOCKED,
    CONF_ALARM_CODE_FORMAT,
    DOMAIN,
)
from freezegun.api import FrozenDateTimeFactory, freeze_time
from homeassistant.components.alarm_control_panel import (
    AlarmControlPanelEntityFeature,
    AlarmControlPanelService,
    AlarmControlPanelState,
    CodeFormat,
)
from homeassistant.components.alarm_control_panel.const import ATTR_CODE_ARM_REQUIRED
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import (
    ATTR_CODE,
    ATTR_CODE_FORMAT,
    ATTR_ENTITY_ID,
    ATTR_SUPPORTED_FEATURES,
    STATE_UNKNOWN,
    Platform,
)
from homeassistant.core import DOMAIN as HOMEASSISTANT_DOMAIN
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError, ServiceNotSupported, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed, snapshot_platform
from tests.config_flow.conftest import submit_options
from tests.conftest import initial_states
from tests.helpers import wait_until

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
    from homeassistant.core import HomeAssistant, State
    from pytest_homeassistant.common import MockConfigEntry
    from syrupy.assertion import SnapshotAssertion
    from tests.conftest import FakeConfigFactory, Loxapp3With, SetupIntegration

P: Final = "00000000-0000-0000-000000000000"
HOUSE = P + "d591"
HOUSE_ARMED, HOUSE_LEVEL, HOUSE_DISABLED_MOVE = P + "d592", P + "d593", P + "d594"
HOUSE_ARMED_AT, HOUSE_NEXT_LEVEL_AT, HOUSE_JLOCKED, HOUSE_NEXT_LEVEL = P + "d595", P + "d596", P + "d597", P + "d598"
VAULT = P + "d5a1"
VAULT_ARMED, VAULT_LEVEL, VAULT_DISABLED_MOVE, VAULT_ARMED_AT, VAULT_NEXT_LEVEL_AT = (
    P + "d5a2",
    P + "d5a3",
    P + "d5a4",
    P + "d5a5",
    P + "d5a6",
)

#: The synthetic visualisation password the fake accepts for the secured block.
TEST_CODE: Final = "ab12"  # synthetic fixture code, never a real password

#: Every Alarm state uuid of the overlay: the fake does not serve them, so both
#: panels start unknown (``alarm_control_panel.md`` §2).
PANEL_STATE_UUIDS: Final = frozenset(
    {
        HOUSE_ARMED,
        HOUSE_LEVEL,
        HOUSE_DISABLED_MOVE,
        HOUSE_ARMED_AT,
        HOUSE_NEXT_LEVEL_AT,
        HOUSE_JLOCKED,
        HOUSE_NEXT_LEVEL,
        VAULT_ARMED,
        VAULT_LEVEL,
        VAULT_DISABLED_MOVE,
        VAULT_ARMED_AT,
        VAULT_NEXT_LEVEL_AT,
    }
)

#: The visualisation-password hash inside a secured route (``jdev/sps/ios/{hash}/{uuid}/{cmd}``).
SECURED_PREFIX: Final = "jdev/sps/ios/"


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The fixture house plus the WP-B.20 overlay; the Alarm states not served, the fake's visu code is ``ab12``."""
    document = loxapp3_with("B.20")
    states = initial_states(document)
    for uuid in PANEL_STATE_UUIDS:
        states.pop(uuid, None)
    return loxone_fake_config_factory(document, states=states, visu_code=TEST_CODE)


@pytest.fixture
def freezer() -> Iterator[FrozenDateTimeFactory]:
    """Freeze the wall clock with ``tick=True`` (``ha-testing`` rule 9).

    The plugin's ``patch_time`` makes ``dt_util.utcnow`` follow freezegun;
    ``tick=True`` is required because the event loop captures ``time.monotonic``
    when it is created (after this fixture): monotonic must keep advancing or no
    loop timer ever fires again. A +594 s window still lies in the future for the
    whole test either way.
    """
    with freeze_time(tick=True) as frozen_clock:
        # ``tick=True`` above is what freezegun's union return keys on.
        yield cast("FrozenDateTimeFactory", frozen_clock)


async def _set_up(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    options: dict[str, str] | None = None,
) -> None:
    """Set the entry up with only the alarm platform; ``options`` is stored before setup, not reloaded in."""
    entry.add_to_hass(hass)
    if options is not None:
        hass.config_entries.async_update_entry(entry, options=options)
    await setup_integration(hass, entry, platforms=[Platform.ALARM_CONTROL_PANEL])


def _entity_id(hass: HomeAssistant, uid: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(Platform.ALARM_CONTROL_PANEL, DOMAIN, uid)
    assert entity_id is not None, uid
    return entity_id


def _state(hass: HomeAssistant, uid: str) -> State:
    state = hass.states.get(_entity_id(hass, uid))
    assert state is not None, uid
    return state


def _panel_shows(hass: HomeAssistant, uid: str, panel: AlarmControlPanelState) -> Callable[[], bool]:
    """A ``wait_until`` predicate: the panel reports *panel*, so everything pushed before it was applied."""
    return lambda: hass.states.get(_entity_id(hass, uid)) is not None and _state(hass, uid).state == panel


def _attribute_shows(hass: HomeAssistant, uid: str, name: str, value: object) -> Callable[[], bool]:
    """A ``wait_until`` predicate on an attribute: its value landed in this order on the socket."""
    return lambda: _state(hass, uid).attributes.get(name) == value


def _attribute_gone(hass: HomeAssistant, uid: str, name: str) -> Callable[[], bool]:
    return lambda: name not in _state(hass, uid).attributes


async def _call(hass: HomeAssistant, uid: str, service: AlarmControlPanelService, code: str | None = None) -> None:
    await hass.services.async_call(
        Platform.ALARM_CONTROL_PANEL,
        service,
        {ATTR_ENTITY_ID: _entity_id(hass, uid), **({ATTR_CODE: code} if code is not None else {})},
        blocking=True,
    )


def _writes(harness: MiniserverHarness) -> list[str]:
    """Every plain ``io`` write the fake accepted, as ``<uuid>/<action>`` (a secured write is not one)."""
    prefix = "jdev/sps/io/"
    return [sent.command.removeprefix(prefix) for sent in harness.sent if sent.command.startswith(prefix)]


# ------------------------------------------------------------------- inventory


async def test_the_alarm_panel_inventory(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """``alarm_control_panel.md`` §1: one main panel per Alarm, unique id = ``uuidAction``, on its own device."""
    await _set_up(hass, mock_config_entry, setup_integration)
    entities = er.async_get(hass)
    devices = dr.async_get(hass)
    entry_id = mock_config_entry.entry_id

    built = {entry.unique_id: entry for entry in er.async_entries_for_config_entry(entities, entry_id)}

    assert set(built) == {HOUSE, VAULT}
    for uid in (HOUSE, VAULT):
        record = built[uid]
        assert (record.original_name, record.translation_key, record.entity_category) == (None, None, None)
        assert record.disabled_by is None  # enabled by default (§1)
        device = devices.async_get_device_by_identifier((DOMAIN, uid), entry_id)
        assert device is not None  # one device per control, the panel rides it (I-D1)
        assert record.device_id == device.id

    # main entity, no own name: the entity id derives from the device name (§2 naming rules).
    assert (built[HOUSE].entity_id, built[VAULT].entity_id) == (
        "alarm_control_panel.hallway_house_alarm",
        "alarm_control_panel.hallway_vault_alarm",
    )
    assert _state(hass, HOUSE).attributes["friendly_name"] == "House Alarm"
    assert _state(hass, VAULT).attributes["friendly_name"] == "Vault Alarm"

    # the four arm features, no TRIGGER (§3): the panel cannot be told to raise the alarm.
    expected_features = (
        AlarmControlPanelEntityFeature.ARM_HOME
        | AlarmControlPanelEntityFeature.ARM_AWAY
        | AlarmControlPanelEntityFeature.ARM_NIGHT
        | AlarmControlPanelEntityFeature.ARM_VACATION
    )
    for uid in (HOUSE, VAULT):
        features = _state(hass, uid).attributes[ATTR_SUPPORTED_FEATURES]
        assert features == expected_features
        assert not features & AlarmControlPanelEntityFeature.TRIGGER


# ------------------------------------------------------------- the state model


async def test_a_panel_is_unknown_until_the_miniserver_reports(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """Nothing received yet → ``unknown``, never ``disarmed``: a defaulted "disarmed" would be a safety lie (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    state = _state(hass, HOUSE)

    assert state.state == STATE_UNKNOWN
    assert state.state != AlarmControlPanelState.DISARMED
    assert "uuid" not in state.attributes  # static attributes: compat entries only (D-4)


async def test_a_compat_panel_carries_the_static_attributes(
    hass: HomeAssistant, legacy_compat_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """The panel's frozen ``uuid``, ``state_uuid`` and ``device_type`` on a compat entry.

    Audit P.2 7c: the static attributes are only on the states of a taken-over
    entry with *Legacy compatibility* on (owner decision D-4), so this one
    assertion runs there while the behaviour test above runs on a plain entry.
    """
    await _set_up(hass, legacy_compat_entry, setup_integration)
    state = _state(hass, HOUSE)

    assert state.attributes["uuid"] == HOUSE
    assert state.attributes["state_uuid"] == HOUSE_ARMED
    assert state.attributes["device_type"] == "Alarm"


async def test_the_movement_flag_decides_home_from_away(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Armed + movement disabled → ``armed_home``, with movement armed → ``armed_away`` (§2, ``F#1``)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    loxone_harness.push(HOUSE_ARMED, 1.0)
    loxone_harness.push(HOUSE_DISABLED_MOVE, 1.0)
    await wait_until(_panel_shows(hass, HOUSE, AlarmControlPanelState.ARMED_HOME))

    loxone_harness.push(HOUSE_DISABLED_MOVE, 0.0)
    await wait_until(_panel_shows(hass, HOUSE, AlarmControlPanelState.ARMED_AWAY))


async def test_armed_without_the_movement_flag_stays_undecided(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``armed`` alone does not say home or away: the panel stays ``unknown``, it never guesses (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    loxone_harness.push(HOUSE_ARMED, 1.0)
    loxone_harness.push(HOUSE_JLOCKED, '{"locked":1,"reason":"x"}')  # same socket: its landing proves the push landed
    await wait_until(lambda: _state(hass, HOUSE).attributes[ATTR_LOCKED] is True)

    assert _state(hass, HOUSE).state == STATE_UNKNOWN


@pytest.mark.parametrize(
    ("armed", "level"),
    [
        pytest.param(0.0, 2.0, id="level-2-with-the-armed-flag-clear"),
        pytest.param(1.0, 1.0, id="level-1-while-armed"),
    ],
)
async def test_an_active_level_outranks_the_armed_flag(  # noqa: PLR0913 - the fixtures plus the parameter row
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    armed: float,
    level: float,
) -> None:
    """Level ≥ 1 triggers whatever the armed flag says (§2: ids [D SF v17 p. 28], the outranking [I] → LC-B.20-1)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    loxone_harness.push(HOUSE_ARMED, armed)
    loxone_harness.push(HOUSE_LEVEL, level)
    await wait_until(_panel_shows(hass, HOUSE, AlarmControlPanelState.TRIGGERED))


async def test_the_level_and_the_armed_flag_are_read_in_any_order(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Triggered on the level alone; still triggered when ``armed=0`` lands behind it; disarmed when it clears (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    loxone_harness.push(HOUSE_LEVEL, 2.0)
    await wait_until(_panel_shows(hass, HOUSE, AlarmControlPanelState.TRIGGERED))

    loxone_harness.push(HOUSE_ARMED, 0.0)
    loxone_harness.push(HOUSE_JLOCKED, '{"locked":1,"reason":"x"}')  # sentinel: its landing proves armed=0 was applied
    await wait_until(lambda: _state(hass, HOUSE).attributes[ATTR_LOCKED] is True)
    assert _state(hass, HOUSE).state == AlarmControlPanelState.TRIGGERED

    loxone_harness.push(HOUSE_LEVEL, 0.0)
    await wait_until(_panel_shows(hass, HOUSE, AlarmControlPanelState.DISARMED))


async def test_a_future_armed_at_on_an_unarmed_block_reads_as_arming(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Not armed with ``armedAt`` in the future → ``arming``: the exit-delay reading, [I] ``LC-R.5a-12`` open (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    future = int(dt_util.utcnow().timestamp()) + 594  # the armed instant, Unix seconds, still ahead of the frozen clock

    loxone_harness.push(HOUSE_ARMED_AT, future)
    loxone_harness.push(HOUSE_ARMED, 0.0)
    await wait_until(_panel_shows(hass, HOUSE, AlarmControlPanelState.ARMING))


async def test_arming_ends_when_armed_at_passes_without_a_new_push(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The panel re-evaluates at ``armedAt`` itself: no push at the arm instant is required (review 3).

    Whether the block pushes anything when the countdown completes — or when
    the owner disarms during it — is unknown (``LC-R.5a-12``), so ``arming``
    may not outlive the timestamp it is keyed on. Clock advanced past
    ``armedAt`` with ``async_fire_time_changed``; nothing is pushed after the
    arming was established. The offset stays under the library's 90 s read
    watchdog on purpose: a longer frozen jump closes the socket, and the
    connection signal then writes the state instead — which would prove
    nothing about this timer.
    """
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(HOUSE_ARMED_AT, int(dt_util.utcnow().timestamp()) + 30)
    loxone_harness.push(HOUSE_ARMED, 0.0)
    await wait_until(_panel_shows(hass, HOUSE, AlarmControlPanelState.ARMING))

    freezer.tick(31)  # past the armed instant; the block pushes nothing
    async_fire_time_changed(hass, dt_util.utcnow())
    await wait_until(_panel_shows(hass, HOUSE, AlarmControlPanelState.DISARMED))


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(0, id="the-documented-zero-never-armed"),
        pytest.param(-600, id="a-timestamp-in-the-past"),
    ],
)
async def test_a_zero_or_past_armed_at_reads_as_disarmed(  # noqa: PLR0913 - the fixtures plus the parameter row
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    freezer: FrozenDateTimeFactory,
    value: int,
) -> None:
    """Not armed with ``armedAt`` = 0 (never armed) or in the past → ``disarmed``, not ``arming``.

    §2: the documented ``0`` = never armed is [D p. 28]; reading a past
    timestamp as not-arming rides the [I] arming row (``LC-R.5a-12``).
    """
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(HOUSE_ARMED_AT, int(dt_util.utcnow().timestamp()) + 594)
    loxone_harness.push(HOUSE_ARMED, 0.0)
    await wait_until(_panel_shows(hass, HOUSE, AlarmControlPanelState.ARMING))

    loxone_harness.push(HOUSE_ARMED_AT, int(dt_util.utcnow().timestamp()) + value)
    await wait_until(_panel_shows(hass, HOUSE, AlarmControlPanelState.DISARMED))


async def test_a_future_next_level_at_never_shows_pending(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A future ``nextLevelAt`` on an armed block keeps ``armed_away``: it is no entry delay (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(HOUSE_ARMED, 1.0)
    loxone_harness.push(HOUSE_DISABLED_MOVE, 0.0)
    await wait_until(_panel_shows(hass, HOUSE, AlarmControlPanelState.ARMED_AWAY))

    loxone_harness.push(HOUSE_NEXT_LEVEL_AT, int(dt_util.utcnow().timestamp()) + 594)
    loxone_harness.push(HOUSE_NEXT_LEVEL, 2.0)
    await wait_until(_attribute_shows(hass, HOUSE, ATTR_NEXT_LEVEL, 2))

    state = _state(hass, HOUSE)
    assert state.state == AlarmControlPanelState.ARMED_AWAY
    assert "pending" not in state.state
    assert not any("pending" in f"{key}:{value}".lower() for key, value in state.attributes.items())


@pytest.mark.parametrize(
    "junk",
    [
        pytest.param("hello", id="text-that-is-no-number"),
        pytest.param("inf", id="text-that-parses-as-non-finite"),
    ],
)
async def test_junk_on_the_level_stream_changes_nothing(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    junk: str,
) -> None:
    """``level`` junk — text or a non-finite parse — is no information: no trigger, no level attribute (§2, §7)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(HOUSE_ARMED, 1.0)
    loxone_harness.push(HOUSE_DISABLED_MOVE, 0.0)
    await wait_until(_panel_shows(hass, HOUSE, AlarmControlPanelState.ARMED_AWAY))
    assert ATTR_LEVEL not in _state(hass, HOUSE).attributes  # level has not been reported yet

    loxone_harness.push(HOUSE_LEVEL, junk)
    loxone_harness.push(HOUSE_NEXT_LEVEL, 2.0)  # sentinel on the same socket: its landing proves the junk was delivered
    await wait_until(_attribute_shows(hass, HOUSE, ATTR_NEXT_LEVEL, 2))

    # Delivered in order before the sentinel, the junk left nothing: it neither triggers
    # (float("inf") >= 1 would) nor leaves a level attribute of its own (§2, foundation.md §7).
    assert _state(hass, HOUSE).state == AlarmControlPanelState.ARMED_AWAY
    assert ATTR_LEVEL not in _state(hass, HOUSE).attributes


async def test_junk_after_a_real_trigger_keeps_the_trigger(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Junk after a trigger never clears it: the level is ignored, the last decoded one stays (ruling 2026-11-18).

    ``test_junk_on_the_level_stream_changes_nothing`` can only see junk *before*
    any level; this is the other half — junk arriving behind a real level 2
    must not drop the panel from ``triggered`` to armed-and-quiet (review 2).
    """
    caplog.set_level(logging.DEBUG)
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(HOUSE_ARMED, 1.0)
    loxone_harness.push(HOUSE_DISABLED_MOVE, 0.0)
    loxone_harness.push(HOUSE_LEVEL, 2.0)
    await wait_until(_panel_shows(hass, HOUSE, AlarmControlPanelState.TRIGGERED))

    caplog.clear()  # count only the records the junk itself can produce
    loxone_harness.push(HOUSE_LEVEL, "inf")
    loxone_harness.push(HOUSE_NEXT_LEVEL, 2.0)  # sentinel on the same socket: its landing proves the junk was delivered
    await wait_until(_attribute_shows(hass, HOUSE, ATTR_NEXT_LEVEL, 2))

    state = _state(hass, HOUSE)
    assert state.state == AlarmControlPanelState.TRIGGERED  # a junk value never clears a trigger
    assert state.attributes[ATTR_LEVEL] == 2  # the last decoded level stays in force
    ignored = [record for record in caplog.records if "unreadable level" in record.getMessage()]
    assert [record.levelno for record in ignored] == [logging.DEBUG]  # exactly one debug line


# -------------------------------------------------------------------- commands


ARM_ROWS: Final = [
    (AlarmControlPanelService.ARM_HOME, "delayedon/0"),
    (AlarmControlPanelService.ARM_NIGHT, "delayedon/0"),
    (AlarmControlPanelService.ARM_AWAY, "delayedon/1"),
    (AlarmControlPanelService.ARM_VACATION, "delayedon/1"),
    (AlarmControlPanelService.DISARM, "off"),
]

ARM_COMMANDS: Final = [
    pytest.param(service, action, id=id_)
    for (service, action), id_ in zip(
        ARM_ROWS,
        ("arm-home", "arm-night-is-home", "arm-away", "arm-vacation-is-away", "disarm"),
        strict=True,
    )
]


@pytest.mark.parametrize(("service", "action"), ARM_COMMANDS)
async def test_an_arm_call_sends_the_live_verified_command_once(  # noqa: PLR0913 - the fixtures plus the parameter row
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    service: AlarmControlPanelService,
    action: str,
) -> None:
    """The unsecured panel sends the ``F#1``-verified command to ``uuidAction``, unsecured, assuming nothing (§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _call(hass, HOUSE, service)
    await hass.async_block_till_done()

    assert _writes(loxone_harness) == [f"{HOUSE}/{action}"]
    assert [sent.secured for sent in loxone_harness.sent if HOUSE in sent.command] == [False]
    # Code 200 proves nothing: the panel keeps showing what it showed before the call (§3, foundation.md §4).
    assert _state(hass, HOUSE).state == STATE_UNKNOWN


async def test_the_state_after_an_arm_comes_only_from_the_next_push(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """No optimistic arming: ``arm_home`` leaves the panel untouched until ``armed`` + ``disabledMove`` arrive (§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _call(hass, HOUSE, AlarmControlPanelService.ARM_HOME)
    await hass.async_block_till_done()
    assert _state(hass, HOUSE).state == STATE_UNKNOWN

    loxone_harness.push(HOUSE_ARMED, 1.0)
    loxone_harness.push(HOUSE_DISABLED_MOVE, 1.0)
    await wait_until(_panel_shows(hass, HOUSE, AlarmControlPanelState.ARMED_HOME))


async def test_the_panel_offers_no_trigger_and_never_sends_quit(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """No TRIGGER feature (core refuses an explicit call) and no panel service ever sends ``quit`` (§3, E-83)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(ServiceNotSupported) as raised:
        await _call(hass, HOUSE, AlarmControlPanelService.TRIGGER)

    # core's own refusal: HomeAssistant domain translation, the alarm service and entity as placeholders.
    assert raised.value.translation_domain == HOMEASSISTANT_DOMAIN
    assert raised.value.translation_key == "service_not_supported"
    assert raised.value.domain == Platform.ALARM_CONTROL_PANEL
    for service, _action in ARM_ROWS:
        await _call(hass, HOUSE, service)
    assert [sent.command for sent in loxone_harness.sent if "quit" in sent.command] == []
    assert not any(
        sent.command.startswith(SECURED_PREFIX) for sent in loxone_harness.sent
    )  # the unsecured panel has no secured path either (§4)


# ----------------------------------------------------------------- attributes


async def test_the_timestamp_attributes_describe_the_delay(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    freezer: FrozenDateTimeFactory,
) -> None:
    """§5 attributes: ``level``/``next_level`` ids, the stamps land, ``armed_delay`` is their window."""
    await _set_up(hass, mock_config_entry, setup_integration)
    now = int(dt_util.utcnow().timestamp())

    loxone_harness.push(HOUSE_ARMED_AT, now + 60)
    await wait_until(lambda: ATTR_ARMED_AT in _state(hass, HOUSE).attributes)
    loxone_harness.push(HOUSE_NEXT_LEVEL_AT, now + 660)
    await wait_until(lambda: ATTR_NEXT_LEVEL_AT in _state(hass, HOUSE).attributes)
    loxone_harness.push(HOUSE_LEVEL, 0.0)
    await wait_until(_attribute_shows(hass, HOUSE, ATTR_LEVEL, 0))
    loxone_harness.push(HOUSE_NEXT_LEVEL, 2.0)
    await wait_until(_attribute_shows(hass, HOUSE, ATTR_NEXT_LEVEL, 2))

    attributes = _state(hass, HOUSE).attributes
    assert attributes[ATTR_ARMED_AT].timestamp() == now + 60
    assert attributes[ATTR_NEXT_LEVEL_AT].timestamp() == now + 660
    assert attributes[ATTR_ARMED_DELAY] == 600  # whole seconds: nextLevelAt - armedAt, the library's alarm_delay


async def test_a_zero_armed_at_leaves_the_attribute_absent(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``armedAt`` 0 is the documented "never armed": the attribute disappears, no epoch date shows (§2, §5)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(HOUSE_ARMED_AT, int(dt_util.utcnow().timestamp()) + 594)
    await wait_until(lambda: ATTR_ARMED_AT in _state(hass, HOUSE).attributes)

    loxone_harness.push(HOUSE_ARMED_AT, 0)
    await wait_until(_attribute_gone(hass, HOUSE, ATTR_ARMED_AT))


# ---------------------------------------------------------------- the code rule


async def test_an_unsecured_panel_ignores_the_code_format_option(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """``isSecured`` alone asks for a code (§4); the option overrides the display per alarm."""
    await _set_up(
        hass, mock_config_entry, setup_integration, options={CONF_ALARM_CODE_FORMAT: ALARM_CODE_FORMAT_NUMBER}
    )

    house = _state(hass, HOUSE).attributes
    assert (house[ATTR_CODE_FORMAT], house[ATTR_CODE_ARM_REQUIRED]) == (None, False)
    assert _state(hass, VAULT).attributes[ATTR_CODE_FORMAT] == CodeFormat.NUMBER


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        pytest.param({}, CodeFormat.TEXT, id="absent-option-is-text"),
        pytest.param({CONF_ALARM_CODE_FORMAT: "text"}, CodeFormat.TEXT, id="the-text-option"),
        pytest.param({CONF_ALARM_CODE_FORMAT: "number"}, CodeFormat.NUMBER, id="the-number-option"),
        pytest.param({CONF_ALARM_CODE_FORMAT: "sine-wave"}, CodeFormat.TEXT, id="an-unknown-option-falls-back"),
    ],
)
async def test_a_secured_panel_shows_the_option_as_its_code_format(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    options: dict[str, str],
    expected: CodeFormat,
) -> None:
    """The secured panel asks for the code (arm and disarm) in the option's format; default is ``text`` (D14, §4)."""
    await _set_up(hass, mock_config_entry, setup_integration, options=options)

    attributes = _state(hass, VAULT).attributes
    assert (attributes[ATTR_CODE_FORMAT], attributes[ATTR_CODE_ARM_REQUIRED]) == (expected, True)


async def test_a_secured_arm_travels_as_a_secured_command(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The code rides only the secured request, checked end to end, no plain write, no optimism (§4)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _call(hass, VAULT, AlarmControlPanelService.ARM_HOME, code=TEST_CODE)
    await hass.async_block_till_done()

    # exactly one write, on the secured io route jdev/sps/ios/{hash}/{uuid}/{cmd} with the F#1 action
    # (the hash segment of the route never enters the test text, ``foundation.md`` §10); no plain io write.
    delayedon = [sent for sent in loxone_harness.sent if f"{VAULT}/delayedon" in sent.command]
    assert [sent.secured for sent in delayedon] == [True]
    assert delayedon[0].command.startswith(SECURED_PREFIX)
    assert delayedon[0].command.endswith(f"{VAULT}/delayedon/0")
    assert _writes(loxone_harness) == []
    assert _state(hass, VAULT).state == STATE_UNKNOWN  # never optimistic (§3)


async def test_a_secured_disarm_travels_as_a_secured_command(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Disarm carries the code like arm does: plain, the owner could arm but never disarm (§4, review 4)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _call(hass, VAULT, AlarmControlPanelService.DISARM, code=TEST_CODE)
    await hass.async_block_till_done()

    off = [sent for sent in loxone_harness.sent if f"{VAULT}/off" in sent.command]
    assert [sent.secured for sent in off] == [True]  # exactly one command, on the secured route
    assert off[0].command.startswith(SECURED_PREFIX)
    assert off[0].command.endswith(f"{VAULT}/off")
    assert _writes(loxone_harness) == []  # no plain io write beside it


async def test_a_wrong_code_is_the_translated_invalid_code(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The fake refuses a wrong visualisation password: the caller gets ``invalid_code`` (§4, ``foundation.md`` §5)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(HomeAssistantError) as raised:
        await _call(hass, VAULT, AlarmControlPanelService.ARM_HOME, code="not-the-code")

    assert type(raised.value) is HomeAssistantError
    assert raised.value.translation_domain == DOMAIN
    assert raised.value.translation_key == "invalid_code"
    assert _writes(loxone_harness) == []


@pytest.mark.parametrize(
    "code",
    [
        pytest.param(None, id="no-code"),
        pytest.param("", id="empty-code"),
    ],
)
async def test_disarm_without_a_usable_code_stops_before_the_wire(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    code: str | None,
) -> None:
    """Core passes these disarms through; the integration stops both as ``code_required``, nothing is sent (§4, §7)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    sent_before = len(loxone_harness.sent)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, VAULT, AlarmControlPanelService.DISARM, code=code)

    assert raised.value.translation_domain == DOMAIN
    assert raised.value.translation_key == "code_required"
    assert len(loxone_harness.sent) == sent_before


@pytest.mark.parametrize(
    "service",
    [
        pytest.param(AlarmControlPanelService.ARM_HOME, id="arm-home"),
        pytest.param(AlarmControlPanelService.ARM_NIGHT, id="arm-night"),
        pytest.param(AlarmControlPanelService.ARM_AWAY, id="arm-away"),
        pytest.param(AlarmControlPanelService.ARM_VACATION, id="arm-vacation"),
    ],
)
async def test_a_secured_arm_without_a_code_is_refused_by_core_before_the_wire(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    service: AlarmControlPanelService,
) -> None:
    """Core's own ``code_arm_required`` stops every uncoded arm on a secured panel: nothing is sent (review 6).

    The integration's own refusal would answer ``code_required`` from the
    ``loxone_miniserver`` domain; this row pins that it never gets the chance —
    core's alarm-domain error fires first — so a future core change cannot
    silently let an uncoded arm reach a secured Miniserver.
    """
    await _set_up(hass, mock_config_entry, setup_integration)
    sent_before = len(loxone_harness.sent)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, VAULT, service)

    assert raised.value.translation_domain == Platform.ALARM_CONTROL_PANEL
    assert raised.value.translation_key == "code_arm_required"
    assert len(loxone_harness.sent) == sent_before


# ------------------------------------------------------- the option and reload


async def test_changing_the_code_format_option_reloads_and_the_panel_follows(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """``OptionsFlowWithReload``: the entities step storing ``number`` reloads the entry, the panel follows (§4)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    assert _state(hass, VAULT).attributes[ATTR_CODE_FORMAT] == CodeFormat.TEXT

    init = dict(await hass.config_entries.options.async_init(mock_config_entry.entry_id))
    assert init["type"] is FlowResultType.MENU
    assert init["step_id"] == "init"
    entities = await submit_options(hass, str(init["flow_id"]), {"next_step_id": "entities"})
    result = await submit_options(hass, str(entities["flow_id"]), {CONF_ALARM_CODE_FORMAT: ALARM_CODE_FORMAT_NUMBER})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.LOADED  # the entry reloaded through the option change
    assert _state(hass, VAULT).attributes[ATTR_CODE_FORMAT] == CodeFormat.NUMBER
    assert _state(hass, HOUSE).attributes[ATTR_CODE_FORMAT] is None  # unsecured stays unasked (§4)


# ------------------------------------------------------------------- secrets


async def test_the_visualisation_code_reaches_neither_logs_nor_attributes(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Good and wrong secured attempts at DEBUG: the code in no log line and no attribute (§10)."""
    caplog.set_level(logging.DEBUG)
    await _set_up(hass, mock_config_entry, setup_integration)

    await _call(hass, VAULT, AlarmControlPanelService.ARM_HOME, code=TEST_CODE)
    with pytest.raises(HomeAssistantError):
        await _call(hass, VAULT, AlarmControlPanelService.ARM_HOME, code="not-the-code")

    assert [record.getMessage() for record in caplog.records if TEST_CODE in record.getMessage()] == []
    for uid in (HOUSE, VAULT):
        assert TEST_CODE not in str(_state(hass, uid).attributes)


# --------------------------------------------------------------- refusals, errors


async def test_a_locked_alarm_refuses_the_arm_and_sends_nothing(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``jLocked.locked = 1``: translated refusal naming the holder, nothing sent (§5)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(HOUSE_JLOCKED, '{"locked":1,"reason":"x"}')
    await wait_until(lambda: _state(hass, HOUSE).attributes[ATTR_LOCKED] is True)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, HOUSE, AlarmControlPanelService.ARM_HOME)

    assert raised.value.translation_domain == DOMAIN
    assert raised.value.translation_key == "control_locked_by_visualisation"
    assert _writes(loxone_harness) == []


async def test_a_refused_arm_raises_command_failed(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A non-success ``Code`` on the arm reaches the caller as translated ``command_failed`` (``foundation.md`` §4)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.inject(Fault.LL_CODE_477, route=f"jdev/sps/io/{HOUSE}")

    with pytest.raises(HomeAssistantError) as raised:
        await _call(hass, HOUSE, AlarmControlPanelService.ARM_HOME)

    assert type(raised.value) is HomeAssistantError
    assert raised.value.translation_key == "command_failed"


# --------------------------------------------------------------------- snapshot


async def test_every_alarm_panel_entity(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    snapshot: SnapshotAssertion,
) -> None:
    """Registry entry and state of every panel this house builds.

    House Alarm reports ``armed_home`` with its §5 attributes populated;
    Vault stays silent.
    """
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(HOUSE_ARMED, 1.0)
    loxone_harness.push(HOUSE_DISABLED_MOVE, 1.0)
    await wait_until(_panel_shows(hass, HOUSE, AlarmControlPanelState.ARMED_HOME))

    # The §5 attributes populated for the snapshot (review 6). The stamps are a fixed epoch, always in
    # the past: the state stays ``armed_home`` (no exit delay) and the .ambr never depends on run time.
    loxone_harness.push(HOUSE_ARMED_AT, 1_760_000_000)
    await wait_until(lambda: ATTR_ARMED_AT in _state(hass, HOUSE).attributes)
    loxone_harness.push(HOUSE_NEXT_LEVEL_AT, 1_760_000_600)
    await wait_until(lambda: ATTR_NEXT_LEVEL_AT in _state(hass, HOUSE).attributes)
    loxone_harness.push(HOUSE_LEVEL, 0.0)
    await wait_until(_attribute_shows(hass, HOUSE, ATTR_LEVEL, 0))

    await snapshot_platform(hass, er.async_get(hass), snapshot, mock_config_entry.entry_id)
