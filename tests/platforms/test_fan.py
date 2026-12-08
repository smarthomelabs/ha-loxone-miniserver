"""The fan platform on the fake Miniserver (WP-B.10, ``docs/spec/entities/fan.md``).

Real ``hass``, real ``fan`` service calls with ``blocking=True``, the library's
fake: the fixture house plus ``tests/fixtures/controls/B.10.json``:

* "Living Ventilation": a ``Ventilation`` with three airflow modes (ids 2, 1, 0)
  and three timer profiles in the Structure File v17 shape (p. 136-138) —
  "Resting" (index **0**, 1800 s, 30 %), "Quick Ventilating" (900 s, 100 %) and
  "Party" (7200 s, 60 %, ``speed.enabled`` false) — lockable, with a
  ``presence`` state (B.13's binary sensor, never a fan here);
* "Attic Ventilation": a ``Ventilation`` with no modes and four profiles that
  cannot be sent (interval 0, no ``defaultMode``, no ``speed.value``, and an
  ``interval`` the file never states — ``None`` in the library's model);
* "Cellar Ventilation": a read-only one (``restrictions`` bit 1);
* "Heat Pump": a ``ClimateController`` (HVAC; nothing on the fan platform).

Every value is synthetic. The fake starts **without** the fans' read states, so
each fan begins unknown; a command never moves a state here (no echo is taught):
the state is what the Miniserver reports (``foundation.md`` §3).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

import pytest
from aioloxone.controls.climate import VentilationPreset
from custom_components.loxone_miniserver import fan
from custom_components.loxone_miniserver.const import CONF_FAN_OVERRIDE_DURATION, DOMAIN
from homeassistant.components.fan import ATTR_PERCENTAGE, ATTR_PRESET_MODE, ATTR_PRESET_MODES, FanEntityFeature
from homeassistant.const import ATTR_SUPPORTED_FEATURES, STATE_OFF, STATE_ON, STATE_UNKNOWN, Platform
from homeassistant.exceptions import ServiceNotSupported, ServiceValidationError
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
LIVING, SPEED, MODE, PROFILE = P + "e101", P + "e102", P + "e103", P + "e104"
LIVING_PRESENCE, LIVING_LOCK = P + "e107", P + "e109"
ATTIC, ATTIC_SPEED, ATTIC_MODE, ATTIC_PROFILE = P + "e111", P + "e112", P + "e113", P + "e114"
CELLAR: Final = P + "e121"
HEAT_PUMP: Final = P + "e131"

#: The read streams of every fan: the fake does not serve them, so each fan starts unknown.
READ_STATES: Final = frozenset({SPEED, MODE, PROFILE, ATTIC_SPEED, ATTIC_MODE, ATTIC_PROFILE})

PRESETS: Final = ["automatic", "Resting", "Quick Ventilating", "Party"]
#: The attic's profiles and the detail each one lacks (ADR B.10 §3).
INCOMPLETE: Final = {"No Interval": "interval", "No Mode": "defaultMode", "No Speed": "speed.value"}
#: The attic's fourth profile: the file states no ``interval`` at all, so the library reads ``None``.
UNSTATED_INTERVAL: Final = "No Interval Stated"


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The fixture house plus the WP-B.10 overlay, the fans' read states not served."""
    document = loxapp3_with("B.10")
    states = initial_states(document)
    for uuid in READ_STATES:
        states.pop(uuid, None)
    return loxone_fake_config_factory(document, states=states)


async def _set_up(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    options: dict[str, Any] | None = None,
) -> None:
    entry.add_to_hass(hass)
    if options is not None:
        hass.config_entries.async_update_entry(entry, options=options)
    await setup_integration(hass, entry, platforms=[Platform.FAN])


def _entity_id(hass: HomeAssistant, uid: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id("fan", DOMAIN, uid)
    assert entity_id is not None, uid
    return entity_id


def _state(hass: HomeAssistant, uid: str = LIVING) -> State:
    state = hass.states.get(_entity_id(hass, uid))
    assert state is not None, uid
    return state


def _writes(harness: MiniserverHarness) -> list[str]:
    """Every ``io`` write the fake accepted, as ``<uuid>/<action>``."""
    prefix = "jdev/sps/io/"
    return [sent.command.removeprefix(prefix) for sent in harness.sent if sent.command.startswith(prefix)]


async def _call(hass: HomeAssistant, service: str, uid: str = LIVING, **data: Any) -> None:
    await hass.services.async_call("fan", service, {"entity_id": _entity_id(hass, uid), **data}, blocking=True)


async def _push(
    hass: HomeAssistant, harness: MiniserverHarness, uuid: str, value: float | str, uid: str = LIVING
) -> State:
    """Push one value and wait until the entity has written a state that differs from the one before."""
    before = _state(hass, uid)
    harness.push(uuid, value)
    await wait_until(lambda: _state(hass, uid) != before)
    return _state(hass, uid)


def _entity(hass: HomeAssistant, uid: str = LIVING) -> fan.LoxoneVentilationFan:
    entity: fan.LoxoneVentilationFan = hass.data["fan"].get_entity(_entity_id(hass, uid))
    return entity


async def _push_reading(  # noqa: PLR0913 - the target and the reading
    hass: HomeAssistant, harness: MiniserverHarness, uuid: str, name: str, value: float, uid: str = LIVING
) -> None:
    """Push a value that may move no visible attribute: wait on the entity's own reading of it."""
    entity = _entity(hass, uid)
    harness.push(uuid, value)
    await wait_until(lambda: entity.values.get(name) == value)


async def _push_mode(hass: HomeAssistant, harness: MiniserverHarness, mode: float, uid: str = LIVING) -> None:
    """Push the airflow mode (no visible attribute; ``fan.md`` §5)."""
    await _push_reading(hass, harness, MODE if uid == LIVING else ATTIC_MODE, "mode", mode, uid)


# ------------------------------------------------------------------ inventory


async def test_the_fan_inventory(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """``fan.md`` §1: one fan per writable ``Ventilation``; no presence fan, nothing for a climate controller."""
    await _set_up(hass, mock_config_entry, setup_integration)
    entries = er.async_entries_for_config_entry(er.async_get(hass), mock_config_entry.entry_id)
    built = {entry.unique_id: entry for entry in entries}

    assert set(built) == {LIVING, ATTIC}
    # CELLAR: read-only; HEAT_PUMP: a ClimateController (ADR B.10 §5); LIVING_PRESENCE: B.13's binary_sensor.
    assert {CELLAR, HEAT_PUMP, LIVING_PRESENCE}.isdisjoint(built)
    assert all(entry.domain == "fan" for entry in entries)
    for entry in built.values():
        assert entry.original_name is None  # the main entity takes the device name (foundation.md §2)
        assert entry.translation_key == "ventilation"
        assert entry.disabled_by is None


async def test_speed_and_presets_only_never_turn_on_or_off(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """``fan.md`` §4: ``TURN_ON``/``TURN_OFF`` are not advertised until ``LC-R.5a-3``; the calls refuse."""
    await _set_up(hass, mock_config_entry, setup_integration)
    state = _state(hass)

    features = FanEntityFeature(state.attributes[ATTR_SUPPORTED_FEATURES])
    assert features == FanEntityFeature.SET_SPEED | FanEntityFeature.PRESET_MODE
    for service in ("turn_on", "turn_off", "toggle"):
        with pytest.raises(ServiceNotSupported):
            await _call(hass, service)


async def test_the_presets_are_automatic_and_the_installers_profiles(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """``fan.md`` §3: ``automatic`` plus every ``timerProfiles`` name, index 0 included; airflow modes never."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert _state(hass).attributes[ATTR_PRESET_MODES] == PRESETS
    assert _state(hass, ATTIC).attributes[ATTR_PRESET_MODES] == ["automatic", *INCOMPLETE, UNSTATED_INTERVAL]
    assert not {"Heat exchanger", "Exhaust", "Supply"} & set(_state(hass).attributes[ATTR_PRESET_MODES])


async def test_everything_is_unknown_before_the_first_report(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """Unknown percentage, preset and on/off until the Miniserver reports (``fan.md`` §7) — not 0 %, not off."""
    await _set_up(hass, mock_config_entry, setup_integration)
    state = _state(hass)

    assert state.state == STATE_UNKNOWN
    assert state.attributes[ATTR_PERCENTAGE] is None
    assert state.attributes[ATTR_PRESET_MODE] is None


# ------------------------------------------------------------------ reading


@pytest.mark.parametrize(
    ("value", "expected", "percentage"),
    [
        (0.0, STATE_OFF, 0),
        ("0", STATE_OFF, 0),
        (45.0, STATE_ON, 45),
        (100.4, STATE_ON, 100),
        ("junk", STATE_UNKNOWN, None),
    ],
    ids=["zero", "zero-text", "running", "clamped", "unreadable"],
)
async def test_on_and_off_is_the_reported_speed(  # noqa: PLR0913 - the fixtures plus three parameters
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    value: float | str,
    expected: str,
    percentage: int | None,
) -> None:
    """``fan.md`` §2/§4: on above 0, off at exactly 0 (``0`` and ``"0"``), unreadable stays unknown."""
    await _set_up(hass, mock_config_entry, setup_integration)
    if expected != STATE_UNKNOWN:
        await _push(hass, loxone_harness, SPEED, value)
    else:
        await _push(hass, loxone_harness, SPEED, 10.0)
        await _push(hass, loxone_harness, SPEED, value)
    state = _state(hass)

    assert state.state == expected
    assert state.attributes[ATTR_PERCENTAGE] == percentage


@pytest.mark.parametrize(
    ("profile", "expected"),
    [(-2.0, "automatic"), (-3.0, None), (-1.0, None), (0.0, "Resting"), (2.0, "Party"), (7.0, None)],
    ids=["no-timer", "someone-else", "manual", "index-0", "index-2", "unlisted"],
)
async def test_the_preset_follows_the_active_timer_profile(  # noqa: PLR0913 - the fixtures plus two parameters
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    profile: float,
    expected: str | None,
) -> None:
    """``fan.md`` §3: -2 automatic, -3 and -1 no preset (percentage still shown), any index - 0 included."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, SPEED, 50.0)
    await _push_reading(hass, loxone_harness, PROFILE, "activeTimerProfile", profile)
    state = _state(hass)

    assert state.attributes[ATTR_PRESET_MODE] == expected
    assert state.attributes[ATTR_PERCENTAGE] == 50
    assert state.state == STATE_ON  # the preset never decides on/off (§4)


async def test_automatic_at_zero_percent_is_off(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """ADR B.10 §5: speed alone decides; the ``automatic`` preset at 0 % is **off**, not on."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, PROFILE, -2.0)
    assert _state(hass).state == STATE_UNKNOWN  # a preset without a speed decides nothing
    state = await _push(hass, loxone_harness, SPEED, 0.0)

    assert state.state == STATE_OFF
    assert state.attributes[ATTR_PRESET_MODE] == "automatic"
    assert state.attributes[ATTR_PERCENTAGE] == 0


# ------------------------------------------------------------------ writing


async def test_a_percentage_is_a_timed_override_in_the_current_mode(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``fan.md`` §2: ``setTimer/{fan_override_duration}/{speed}/{current mode}/-1``; nothing moves until reported."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, SPEED, 20.0)
    await _push_mode(hass, loxone_harness, 2.0)

    await _call(hass, "set_percentage", percentage=60)
    await hass.async_block_till_done()
    assert _writes(loxone_harness) == [f"{LIVING}/setTimer/3600/60/2/-1"]
    assert _state(hass).attributes[ATTR_PERCENTAGE] == 20  # the reply proves nothing

    await _push_mode(hass, loxone_harness, 0.0)  # mode id 0 is a real id, not "unknown"
    await _call(hass, "set_percentage", percentage=0)
    assert _writes(loxone_harness)[-1] == f"{LIVING}/setTimer/3600/0/0/-1"  # 0 % is the same override (§4)
    assert _state(hass).state == STATE_ON

    state = await _push(hass, loxone_harness, SPEED, 0.0)
    assert state.state == STATE_OFF


@pytest.mark.parametrize(
    ("stored", "interval"),
    [(900, 900), (0, 60), (-5, 60), (10**6, 86_400)],
    ids=["option", "zero-clamped", "negative-clamped", "huge-clamped"],
)
async def test_the_override_lasts_the_entry_option(  # noqa: PLR0913 - the fixtures plus two parameters
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    stored: int,
    interval: int,
) -> None:
    """``fan_override_duration`` is the interval (``storage-layout.md`` §1), clamped to 60 … 86 400 s.

    A stored 0 must never become ``setTimer/0/…`` (undocumented; only the bare
    ``setTimer/0`` is [D p. 141]).
    """
    await _set_up(hass, mock_config_entry, setup_integration, options={CONF_FAN_OVERRIDE_DURATION: stored})
    await _push_mode(hass, loxone_harness, 1.0)

    await _call(hass, "set_percentage", percentage=35)

    assert _writes(loxone_harness) == [f"{LIVING}/setTimer/{interval}/35/1/-1"]


@pytest.mark.parametrize(("preset", "detail"), list(INCOMPLETE.items()), ids=list(INCOMPLETE.values()))
async def test_an_incomplete_profile_is_offered_but_refused(  # noqa: PLR0913 - the fixtures plus two parameters
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    preset: str,
    detail: str,
) -> None:
    """ADR B.10 §3: a profile without interval, default mode or speed is refused naming it; nothing is sent."""
    await _set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "set_preset_mode", ATTIC, preset_mode=preset)

    assert raised.value.translation_domain == DOMAIN
    assert raised.value.translation_key == "ventilation_profile_incomplete"
    assert raised.value.translation_placeholders == {"profile": preset, "detail": detail}
    assert _writes(loxone_harness) == []


async def test_a_profile_with_no_stated_interval_is_offered_but_refused(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A profile whose ``interval`` the file never states is offered, and refused naming ``interval``.

    The library reads an unstated interval as ``None``, never as ``0`` (its
    ``ventilation_presets`` docstring), so the refusal has to treat the absence
    like a non-positive interval instead of comparing it to a number. Nothing
    is sent: only the bare ``setTimer/0`` is documented [D p. 141] and a
    zero-duration ``setTimer/0/…`` is not the profile's timer (ADR B.10 §3).
    """
    await _set_up(hass, mock_config_entry, setup_integration)

    assert UNSTATED_INTERVAL in _state(hass, ATTIC).attributes[ATTR_PRESET_MODES]
    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "set_preset_mode", ATTIC, preset_mode=UNSTATED_INTERVAL)

    assert raised.value.translation_domain == DOMAIN
    assert raised.value.translation_key == "ventilation_profile_incomplete"
    assert raised.value.translation_placeholders == {"profile": UNSTATED_INTERVAL, "detail": "interval"}
    assert _writes(loxone_harness) == []


async def test_an_unknown_mode_refuses_the_override(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``fan.md`` §2: no reported mode → a translated refusal naming why; nothing sent, no invented id."""
    await _set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "set_percentage", percentage=60)

    assert raised.value.translation_domain == DOMAIN
    assert raised.value.translation_key == "ventilation_mode_unknown"
    assert _writes(loxone_harness) == []


async def test_an_unlisted_mode_refuses_the_override(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A reported mode the block does not list (``details.modes``) is refused with the id in the message."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push_mode(hass, loxone_harness, 5.0, uid=ATTIC)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "set_percentage", ATTIC, percentage=60)

    assert raised.value.translation_key == "ventilation_mode_not_listed"
    assert raised.value.translation_placeholders == {"mode": "5"}
    assert _writes(loxone_harness) == []


@pytest.mark.parametrize(
    ("preset", "wire"),
    [
        ("Resting", "setTimer/1800/30/2/0"),
        ("Quick Ventilating", "setTimer/900/100/1/1"),
        ("Party", "setTimer/7200/60/2/2"),
        ("automatic", "setTimer/0"),
    ],
    ids=["index-0", "index-1", "speed-not-changeable", "automatic"],
)
async def test_a_preset_sends_the_profiles_own_timer(  # noqa: PLR0913 - the fixtures plus two parameters
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    preset: str,
    wire: str,
) -> None:
    """``fan.md`` §3: the profile's interval, speed and default mode at its index; automatic is ``setTimer/0``."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push_mode(hass, loxone_harness, 0.0)  # the current mode is not the profile's default

    await _call(hass, "set_preset_mode", preset_mode=preset)
    await hass.async_block_till_done()

    assert _writes(loxone_harness) == [f"{LIVING}/{wire}"]
    assert _state(hass).attributes[ATTR_PRESET_MODE] is None  # nothing reported yet


async def test_an_airflow_mode_is_not_a_preset(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``F#2``: an airflow-mode name is refused by Home Assistant; no ``setMode`` is ever sent."""
    await _set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(ServiceValidationError):
        await _call(hass, "set_preset_mode", preset_mode="Exhaust")

    assert _writes(loxone_harness) == []


async def test_no_write_is_ever_set_mode(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``F#2``: every fan write is a ``setTimer`` — the speed, each preset, automatic."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push_mode(hass, loxone_harness, 1.0)

    await _call(hass, "set_percentage", percentage=40)
    await _call(hass, "increase_speed", percentage_step=10)
    for preset in PRESETS:
        await _call(hass, "set_preset_mode", preset_mode=preset)

    writes = _writes(loxone_harness)
    assert len(writes) == 2 + len(PRESETS)
    assert all(write.startswith(f"{LIVING}/setTimer/") for write in writes)
    assert not any("setMode" in write for write in writes)


async def test_a_locked_fan_refuses_and_sends_nothing(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``jLocked.locked = 1`` → the translated ``ServiceValidationError``, nothing sent (``foundation.md`` §5)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push_mode(hass, loxone_harness, 2.0)
    loxone_harness.push(LIVING_LOCK, '{"locked":1,"reason":"x"}')
    await wait_until(lambda: _state(hass).attributes["locked"] is True)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "set_percentage", percentage=60)
    assert raised.value.translation_key == "control_locked_by_visualisation"
    with pytest.raises(ServiceValidationError):
        await _call(hass, "set_preset_mode", preset_mode="automatic")
    assert _writes(loxone_harness) == []


# ------------------------------------------------------------------ snapshot


async def test_every_fan_entity(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    snapshot: SnapshotAssertion,
) -> None:
    """Registry entry and state of every fan, one of them reported."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, SPEED, 30.0)
    await _push(hass, loxone_harness, PROFILE, 0.0)

    await snapshot_platform(hass, er.async_get(hass), snapshot, mock_config_entry.entry_id)


# ------------------------------------------------------------------- helpers


def _profile(index: int, name: str) -> VentilationPreset:
    return VentilationPreset(
        index=index,
        name=name,
        interval_seconds=60,
        speed_percent=10,
        speed_changeable=True,
        mode_ids=(),
        default_mode=None,
        use_case="",
    )


def test_every_profile_gets_a_unique_selectable_label() -> None:
    """Duplicates, an empty name and a profile called ``automatic`` stay selectable under their own label."""
    profiles = [
        _profile(0, "Resting"),
        _profile(1, "Resting"),
        _profile(2, ""),
        _profile(3, "automatic"),
        _profile(4, "Party"),
    ]

    labels = fan.preset_labels(profiles)

    assert list(labels) == ["Resting", "Resting #1", "#2", "automatic #3", "Party"]
    assert [preset.index for preset in labels.values()] == [0, 1, 2, 3, 4]


def test_a_fallback_label_never_takes_an_installers_name() -> None:
    """``Resting``, ``Resting #2``, ``Resting``: the third profile's fallback would be the second's own name."""
    labels = fan.preset_labels([_profile(0, "Resting"), _profile(1, "Resting #2"), _profile(2, "Resting")])

    assert len(labels) == 3
    assert [preset.index for preset in labels.values()] == [0, 1, 2]
    assert labels["Resting"].index == 0
    assert labels["Resting #2"].index == 1
    assert labels["Resting #2 #2"].index == 2


def test_an_installers_name_stays_on_its_own_profile() -> None:
    """``Resting``, ``Resting``, ``Resting #1``: the second's fallback must not take the third's own name."""
    labels = fan.preset_labels([_profile(0, "Resting"), _profile(1, "Resting"), _profile(2, "Resting #1")])

    assert [preset.index for preset in labels.values()] == [0, 1, 2]
    assert labels["Resting #1"].index == 2
    assert labels["Resting #1 #1"].index == 1


def test_the_platform_updates_serially() -> None:
    """``foundation.md`` §3: a platform that sends commands updates one entity at a time."""
    assert fan.PARALLEL_UPDATES == 1
