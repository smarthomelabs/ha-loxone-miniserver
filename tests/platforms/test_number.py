"""The number platform on the fake Miniserver (WP-B.18, ``docs/spec/entities/number.md``).

Real ``hass``, real ``number`` service calls with ``blocking=True``, the library's
fake: the fixture house plus the frozen parity controls (a ``Slider`` "Heating
Setpoint" 0-30 step 0.5, a ``ValueSelector`` "Fan Level" whose **details** carry
0-4 while its range states are absent, an ``UpDownAnalog`` "Volume Rocker"
0-100 step 10) and ``tests/fixtures/controls/B.18.json``:

* "Hall Light Rocker": an ``UpDownAnalog`` 10-90 step 5, percent format, with a
  lockable address and an ``error`` state;
* "Pool Setpoint": a ``Slider`` 10-40 with no step detail (default 1), a Celsius
  format and an ``error`` state;
* "Nameless Level": a ``Slider`` whose details carry a ``min`` but no ``max`` -
  skipped with one log line (``number.md`` §2);
* "Level Without Minimum": a ``Slider`` whose details carry a ``max`` but no
  ``min`` - likewise skipped with one log line;
* "Light Level Selector": a ``ValueSelector`` advertising ``min``/``max``/``step``
  states and ``increaseOnly``.

Every value is synthetic. The fake starts **without** any of the number's read
states, so each entity begins unknown; no echo is taught: a command never moves
a state here, only the next ``value`` push does (``number.md`` §3).
"""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING, Final, cast

import pytest
from aioloxone.structure import parse_structure
from aioloxone.testing import Fault
from custom_components.loxone_miniserver import number
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.components.number import ATTR_VALUE
from homeassistant.components.number import DOMAIN as NUMBER_DOMAIN
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE, STATE_UNKNOWN, Platform
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import snapshot_platform
from tests.conftest import initial_states
from tests.helpers import wait_until

if TYPE_CHECKING:
    from collections.abc import Callable

    from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
    from homeassistant.core import HomeAssistant, State
    from pytest_homeassistant.common import MockConfigEntry
    from syrupy.assertion import SnapshotAssertion
    from tests.conftest import FakeConfigFactory, Loxapp3With, SetupIntegration

P: Final = "00000000-0000-0000-000000000000"
SETPOINT, SETPOINT_VALUE = P + "af01", P + "af02"  # parity: Slider 0-30 step 0.5, "%.1f"
SELECTOR, SELECTOR_VALUE = P + "b001", P + "b002"  # parity: ValueSelector, details 0-4 (never read)
ROCKER, ROCKER_VALUE, ROCKER_ERROR = P + "b101", P + "b102", P + "b103"  # parity: 0-100 step 10, "%%"
HALL, HALL_VALUE, HALL_ERROR, HALL_LOCK = P + "f001", P + "f002", P + "f003", P + "f004"
POOL, POOL_VALUE, POOL_ERROR = P + "f011", P + "f012", P + "f013"
NO_MAX, NO_MAX_VALUE = P + "f021", P + "f022"  # a min but no max: no entity (number.md §2)
NO_MIN, NO_MIN_VALUE = P + "f041", P + "f042"  # a max but no min: likewise no entity
LEVEL = P + "f031"
LEVEL_VALUE, LEVEL_MIN, LEVEL_MAX, LEVEL_STEP = P + "f032", P + "f033", P + "f034", P + "f035"

#: The read streams of every number: the fake does not serve them, so each starts unknown.
READ_STATES: Final = frozenset(
    {
        SETPOINT_VALUE,
        SELECTOR_VALUE,
        ROCKER_VALUE,
        ROCKER_ERROR,
        HALL_VALUE,
        HALL_ERROR,
        POOL_VALUE,
        POOL_ERROR,
        LEVEL_VALUE,
        LEVEL_MIN,
        LEVEL_MAX,
        LEVEL_STEP,
    }
)


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The fixture house plus parity and the WP-B.18 overlay, the numbers' read states not served."""
    document = loxapp3_with("parity", "B.18")
    states = initial_states(document)
    for uuid in READ_STATES:
        states.pop(uuid, None)
    return loxone_fake_config_factory(document, states=states)


async def _set_up(hass: HomeAssistant, entry: MockConfigEntry, setup_integration: SetupIntegration) -> None:
    entry.add_to_hass(hass)
    await setup_integration(hass, entry, platforms=[Platform.NUMBER])


def _entity_id(hass: HomeAssistant, uid: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id("number", DOMAIN, uid)
    assert entity_id is not None, uid
    return entity_id


def _state(hass: HomeAssistant, uid: str) -> State:
    state = hass.states.get(_entity_id(hass, uid))
    assert state is not None, uid
    return state


def _state_shows(hass: HomeAssistant, uid: str, text: str) -> Callable[[], bool]:
    """A ``wait_until`` predicate: the number shows *text*, so everything pushed before it was delivered."""
    return lambda: _state(hass, uid).state == text


def _writes(harness: MiniserverHarness) -> list[str]:
    """Every ``io`` write the fake accepted, as ``<uuid>/<action>``."""
    prefix = "jdev/sps/io/"
    return [sent.command.removeprefix(prefix) for sent in harness.sent if sent.command.startswith(prefix)]


async def _call(hass: HomeAssistant, uid: str, value: float) -> None:
    await hass.services.async_call(
        NUMBER_DOMAIN, "set_value", {ATTR_ENTITY_ID: _entity_id(hass, uid), ATTR_VALUE: value}, blocking=True
    )


async def _push(hass: HomeAssistant, harness: MiniserverHarness, uid: str, uuid: str, value: float | str) -> State:
    """Push one value and wait until the entity has written a state that differs from the one before."""
    before = _state(hass, uid)
    harness.push(uuid, value)
    await wait_until(lambda: _state(hass, uid) != before)
    return _state(hass, uid)


# ------------------------------------------------------------------ inventory


async def test_the_number_inventory(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """``number.md`` §1: one main number per slider, selector and analog rocker, each on its own device."""
    await _set_up(hass, mock_config_entry, setup_integration)
    entities = er.async_get(hass)
    devices = dr.async_get(hass)

    built = {
        entry.unique_id: entry for entry in er.async_entries_for_config_entry(entities, mock_config_entry.entry_id)
    }

    assert set(built) == {SETPOINT, SELECTOR, ROCKER, HALL, POOL, LEVEL}
    for uid in (NO_MAX, NO_MIN):  # neither half of a min/max pair is a range (number.md §2)
        assert entities.async_get_entity_id("number", DOMAIN, uid) is None
    for uid, record in built.items():
        assert (record.original_name, record.translation_key, record.entity_category) == (None, None, None)
        assert record.disabled_by is None  # every number is enabled by default (number.md §1)
        device = devices.async_get_device_by_identifier((DOMAIN, uid), mock_config_entry.entry_id)
        assert device is not None  # one device per control, the number rides it (I-D1)
        assert record.device_id == device.id


@pytest.mark.parametrize(
    "uid",
    [pytest.param(NO_MAX, id="no-maximum"), pytest.param(NO_MIN, id="no-minimum")],
)
async def test_a_slider_missing_one_limit_is_skipped_with_one_log_line(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
    uid: str,
) -> None:
    """A missing limit is no entity plus one log line - never a guessed range (``number.md`` §2, §6)."""
    caplog.set_level(logging.DEBUG)
    await _set_up(hass, mock_config_entry, setup_integration)

    assert er.async_get(hass).async_get_entity_id("number", DOMAIN, uid) is None
    assert [record.getMessage() for record in caplog.records if uid in record.getMessage()].__len__() == 1


# ---------------------------------------------------------------- the slider


async def test_a_slider_is_unknown_until_the_miniserver_reports(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Unknown after setup; the static details range and step show from the start; the UI shows a slider (§2, §3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    state = _state(hass, SETPOINT)
    assert state.state == STATE_UNKNOWN
    assert state.attributes["min"] == 0.0
    assert state.attributes["max"] == 30.0
    assert state.attributes["step"] == 0.5
    assert state.attributes["mode"] == "slider"  # a continuous slider, not a number box (deliverables)

    assert (await _push(hass, loxone_harness, SETPOINT, SETPOINT_VALUE, 22.5)).state == "22.5"


async def test_a_slider_write_sends_the_bare_value_and_waits_for_the_push(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """One path segment with no command word; the reply proves nothing, the next ``value`` moves it (§3) [O F#27]."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, SETPOINT, SETPOINT_VALUE, 22.5)

    await _call(hass, SETPOINT, 25.0)
    await hass.async_block_till_done()

    assert _writes(loxone_harness) == [f"{SETPOINT}/25"]  # ``format_wire_number`` drops the ``.0``
    assert _state(hass, SETPOINT).state == "22.5"  # no optimistic value
    assert (await _push(hass, loxone_harness, SETPOINT, SETPOINT_VALUE, 25.0)).state == "25.0"


async def test_a_pool_slider_shows_its_unit_and_defaults_its_step(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The ``format`` detail gives the unit (the sensors' rules); a missing step defaults to 1 (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    assert _state(hass, POOL).attributes["step"] == 1.0

    state = await _push(hass, loxone_harness, POOL, POOL_VALUE, 26.5)

    assert state.state == "26.5"
    assert state.attributes["unit_of_measurement"] == "°C"  # "%.1f °C" through the A.8 parser
    # nothing is rounded to the format's decimals: the number shows what was reported, and the
    # number domain has no display precision to round with (see the note in ``number.py``)
    assert (await _push(hass, loxone_harness, POOL, POOL_VALUE, 26.25)).state == "26.25"


# --------------------------------------------------------- the value selector


async def test_the_value_selector_is_unavailable_until_its_value_arrives(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Unavailable until the value arrives - the gate is the value, not the limits - then 0-100 step 1 (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    assert _state(hass, SELECTOR).state == STATE_UNAVAILABLE

    await _call(hass, SELECTOR, 2.0)
    await hass.async_block_till_done()
    assert _writes(loxone_harness) == []  # an unavailable entity: Home Assistant drops the call, nothing is sent

    state = await _push(hass, loxone_harness, SELECTOR, SELECTOR_VALUE, 2.0)

    assert state.state == "2.0"
    # the details of this type carry no range; only the states (absent here) may set one (§2)
    assert (state.attributes["min"], state.attributes["max"], state.attributes["step"]) == (0.0, 100.0, 1.0)
    assert state.attributes["mode"] == "box"


async def test_the_value_selector_range_follows_its_states_arriving_first(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Limits pushed **before** the value are in force from the first available state (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(LEVEL_MIN, 5.0)  # same socket, in order: these are processed before the value
    loxone_harness.push(LEVEL_MAX, 20.0)
    loxone_harness.push(LEVEL_STEP, 2.0)

    state = await _push(hass, loxone_harness, LEVEL, LEVEL_VALUE, 7.0)

    assert state.state == "7.0"
    assert (state.attributes["min"], state.attributes["max"], state.attributes["step"]) == (5.0, 20.0, 2.0)


async def test_the_value_selector_range_follows_states_arriving_after_the_value(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The value may arrive first too: the placeholder rules until each limit state arrives (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    state = await _push(hass, loxone_harness, LEVEL, LEVEL_VALUE, 7.0)
    assert (state.attributes["min"], state.attributes["max"], state.attributes["step"]) == (0.0, 100.0, 1.0)

    after = await _push(hass, loxone_harness, LEVEL, LEVEL_MAX, 10.0)
    assert (after.attributes["min"], after.attributes["max"]) == (0.0, 10.0)
    assert after.attributes["step"] == 1.0  # never the maximum: the step stays the step state's (§2)

    stepped = await _push(hass, loxone_harness, LEVEL, LEVEL_STEP, 2.0)
    assert stepped.attributes["step"] == 2.0
    assert stepped.attributes["min"] == 0.0  # the min state never arrived: its placeholder stays alone (§2)


async def test_the_value_selector_ignores_a_step_state_that_would_lock_the_entity(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A non-positive or unreadable ``step`` state is ignored; the last known step keeps the entity settable (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(LEVEL_STEP, 2.0)
    state = await _push(hass, loxone_harness, LEVEL, LEVEL_VALUE, 7.0)
    assert state.attributes["step"] == 2.0

    bad_steps: tuple[float | str, ...] = (0.0, -3.0, "fast")
    for n, bad in enumerate(bad_steps):
        loxone_harness.push(LEVEL_STEP, bad)
        sentinel = str(8.0 + n)  # same socket, in order: when the value moves, the step was processed
        loxone_harness.push(LEVEL_VALUE, float(sentinel))
        await wait_until(_state_shows(hass, LEVEL, sentinel))
        assert _state(hass, LEVEL).attributes["step"] == 2.0


async def test_the_value_selector_reports_increase_only(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``increase_only`` from the detail, ``False`` when the block does not set it (``number.md`` §3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, LEVEL, LEVEL_VALUE, 7.0)

    assert _state(hass, LEVEL).attributes["increase_only"] is True
    await _push(hass, loxone_harness, SELECTOR, SELECTOR_VALUE, 2.0)
    assert _state(hass, SELECTOR).attributes["increase_only"] is False


# ------------------------------------------------------------------- refusal


@pytest.mark.parametrize(
    ("uid", "value_uuid", "value"),
    [
        pytest.param(SETPOINT, SETPOINT_VALUE, 30.5, id="above-the-slider-maximum"),
        pytest.param(SETPOINT, SETPOINT_VALUE, -0.5, id="below-the-slider-minimum"),
        pytest.param(ROCKER, ROCKER_VALUE, 105.0, id="above-the-rocker-maximum"),
    ],
)
async def test_an_out_of_range_value_is_refused_and_nothing_is_sent(  # noqa: PLR0913 - the fixtures plus the parameter row
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    uid: str,
    value_uuid: str,
    value: float,
) -> None:
    """Rejected, not clamped: Home Assistant's own validation refuses, nothing leaves the house (§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, uid, value_uuid, 20.0)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, uid, value)

    assert raised.value.translation_domain == NUMBER_DOMAIN
    assert raised.value.translation_key == "out_of_range"
    assert _writes(loxone_harness) == []
    assert _state(hass, uid).state == "20.0"  # the rejected number was never rewritten into a legal one


# ------------------------------------------------------- the analog rocker


async def test_the_analog_rocker_is_a_number_with_its_own_details_range(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The analog rocker (wire type ``UpDownAnalog``, ``LC-R.5a-9`` open) is a number with its details range (§1/§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    state = _state(hass, HALL)
    assert state.state == STATE_UNKNOWN
    assert (state.attributes["min"], state.attributes["max"], state.attributes["step"]) == (10.0, 90.0, 5.0)
    assert state.attributes["mode"] == "box"  # the rocker steps through values; a box mirrors the step (§1)

    state = await _push(hass, loxone_harness, HALL, HALL_VALUE, 30.0)
    assert state.state == "30.0"
    assert state.attributes["unit_of_measurement"] == "%"

    await _call(hass, HALL, 45.0)
    await hass.async_block_till_done()
    assert _writes(loxone_harness) == [f"{HALL}/45"]


@pytest.mark.parametrize(
    ("uid", "value_uuid", "error_uuid", "shown"),
    [
        pytest.param(HALL, HALL_VALUE, HALL_ERROR, "30.0", id="analog-rocker"),
        pytest.param(POOL, POOL_VALUE, POOL_ERROR, "26.5", id="slider"),
    ],
)
async def test_the_error_flag_makes_the_number_unavailable(  # noqa: PLR0913 - the fixtures plus the parameter row
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
    uid: str,
    value_uuid: str,
    error_uuid: str,
    shown: str,
) -> None:
    """``error`` set: unavailable with one info line, value kept; cleared: available again (§3) [D SF17]."""
    caplog.set_level(logging.INFO)
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, uid, value_uuid, shown)

    loxone_harness.push(error_uuid, 1.0)
    await wait_until(lambda: _state(hass, uid).state == STATE_UNAVAILABLE)
    assert [record.getMessage() for record in caplog.records if uid in record.getMessage()].__len__() == 1

    loxone_harness.push(error_uuid, 0.0)
    await wait_until(lambda: _state(hass, uid).state == shown)
    assert _state(hass, uid).state == shown  # the reading survived the error


async def test_a_non_numeric_value_is_ignored_with_a_debug_line(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A non-number on ``value`` never reaches the entity and never makes it unavailable (§3)."""
    caplog.set_level(logging.DEBUG)
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, POOL, POOL_VALUE, 26.5)

    def debug_seen() -> bool:
        """Whether the ignore was logged: it happens when the value arrives, not when the fake sends it."""
        return any(POOL in record.getMessage() and "not a number" in record.getMessage() for record in caplog.records)

    loxone_harness.push(POOL_VALUE, "sunny")
    await wait_until(debug_seen)

    assert _state(hass, POOL).state == "26.5"
    assert debug_seen()


# ------------------------------------------------------------ refusals, errors


async def test_a_locked_rocker_refuses_and_sends_nothing(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``jLocked.locked = 1`` → the translated ``ServiceValidationError``, nothing sent (``foundation.md`` §5)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, HALL, HALL_VALUE, 30.0)
    loxone_harness.push(HALL_LOCK, '{"locked":1,"reason":"x"}')
    await wait_until(lambda: _state(hass, HALL).attributes["locked"] is True)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, HALL, 45.0)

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
    await _push(hass, loxone_harness, LEVEL, LEVEL_VALUE, 7.0)
    loxone_harness.inject(Fault.LL_CODE_477, route=f"jdev/sps/io/{LEVEL}")

    with pytest.raises(HomeAssistantError) as raised:
        await _call(hass, LEVEL, 8.0)

    assert type(raised.value) is HomeAssistantError
    assert raised.value.translation_key == "command_failed"


# ------------------------------------------------------------------ snapshot


async def test_every_number_entity(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    snapshot: SnapshotAssertion,
) -> None:
    """Registry entry and state of every number, a few of them reported."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, SETPOINT, SETPOINT_VALUE, 22.5)
    await _push(hass, loxone_harness, HALL, HALL_VALUE, 30.0)
    loxone_harness.push(LEVEL_MIN, 5.0)
    loxone_harness.push(LEVEL_MAX, 20.0)
    await _push(hass, loxone_harness, LEVEL, LEVEL_VALUE, 7.0)

    await snapshot_platform(hass, er.async_get(hass), snapshot, mock_config_entry.entry_id)


# ------------------------------------------------------------------- helpers


def test_each_row_reads_its_range_where_the_control_publishes_it(loxapp3_with: Loxapp3With) -> None:
    """Details for the slider and the rocker, states for the selector - and a missing limit matches nothing (§2)."""
    structure = parse_structure(json.dumps(loxapp3_with("B.18")).encode())

    assert number.details_range(structure.all_controls[HALL], {}) == number.NumberRange(10.0, 90.0, 5.0)
    # no step detail: the documented default, never the maximum (Pool Setpoint is 10-40)
    assert number.details_range(structure.all_controls[POOL], {}) == number.NumberRange(10.0, 40.0, 1.0)
    assert number.has_details_range(structure.all_controls[HALL]) is True
    assert number.has_details_range(structure.all_controls[NO_MAX]) is False  # a min but no max
    assert number.has_details_range(structure.all_controls[NO_MIN]) is False  # a max but no min
    # the selector's details carry no range at all: with no states reported, every component is unknown
    assert number.selector_range(structure.all_controls[LEVEL], {}) == number.NumberRange()
    # reported values arrive per state *name*, the same mapping the entity hands over
    values = {"min": 0.0, "max": 10.0, "step": 2.0}
    assert number.selector_range(structure.all_controls[LEVEL], values) == number.NumberRange(0.0, 10.0, 2.0)
    assert number.selector_range(structure.all_controls[LEVEL], {**values, "step": -2.0}).step is None


def test_the_analog_reading_passes_numbers_and_refuses_the_rest(loxapp3_with: Loxapp3With) -> None:
    """``analog_value`` has no marker: -1 is a reading; text and nothing-at-all are no information (§3)."""
    control = parse_structure(json.dumps(loxapp3_with("parity")).encode()).all_controls[SETPOINT]

    assert number.analog_reading(control, {"value": -1.0}) == -1.0
    assert number.analog_reading(control, {"value": 0.0}) == 0.0  # zero is a reading, never "no value"
    assert number.analog_reading(control, {"value": "sunny"}) is None
    assert number.analog_reading(control, {}) is None


def test_the_rows_write_and_name_their_modes() -> None:
    """Every number row sends commands; the slider shows a slider, the stepped controls a box (deliverables)."""
    modes = {
        row.description.key: (row.description.writes, cast("number.LoxoneNumberDescription", row.description).mode)
        for row in number.SCHEMAS
    }
    assert modes == {
        "slider": (True, "slider"),
        "value_selector": (True, "box"),
        "analog_rocker": (True, "box"),
    }
