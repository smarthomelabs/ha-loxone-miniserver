"""The sensor platform, core part, on the fake Miniserver (WP-B.11, ``docs/spec/entities/sensor.md``).

Real ``hass``, the library's fake: the fixture house plus
``tests/fixtures/controls/B.11.json`` (every value synthetic):

* virtual analog values with a ``°C``, a bare ``°``, a ``%s`` and a ``%%``
  format and one without a format; an ``InfoOnlyText``; a ``TextState``;
* "Bedroom Climate": an ``IRoomControllerV2`` with comfort, comfort-cool and
  override-reason states;
* "Garage Keypad": an ``NfcCodeTouch`` with every state, the four credential
  states included; "Side Keypad": one without ``historyDate``;
* "Window Monitor" (three contacts, the third one a ``Gate``'s uuid) with all six
  counters, and "Central Monitor" re-reporting the first contact;
* "Door Log" (``Tracker``), "House Alarm" with a nested tracker, "Heat Pump"
  (``ClimateController``), "Air Handler" (``Ventilation``), "Hall Motion" (a
  presence detector as the structure file documents it) and "Office Motion"
  (one with synthetic ``illuminance`` / ``noise`` states — the guarded path,
  ``F#23``: no real block is known to publish them);
* a message-centre block and the global notification state.

The fake serves **no** value for the overlay's states at the start, so every
sensor begins unknown; each test pushes what it needs. A command never moves a
state here; the state is what the Miniserver reports.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Final, cast

import pytest
from aioloxone.contract import SessionStats
from aioloxone.controls.system import MessageCenter
from aioloxone.structure import REDACTION
from aioloxone.transport import MiniserverClient
from custom_components.loxone_miniserver import sensor
from custom_components.loxone_miniserver.const import CONF_SHOW_NFC_USER_NAMES, DOMAIN
from custom_components.loxone_miniserver.window_contacts import monitored_contacts
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import (
    ATTR_DEVICE_CLASS,
    ATTR_UNIT_OF_MEASUREMENT,
    MATCH_ALL,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    EntityCategory,
    Platform,
)
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed, snapshot_platform
from tests.conftest import FAKE_SERIAL, initial_states
from tests.helpers import appender, wait_until

if TYPE_CHECKING:
    from aioloxone.testing import FakeMiniserver, FakeMiniserverConfig, MiniserverHarness
    from homeassistant.components.sensor import SensorEntity
    from homeassistant.core import Event, HomeAssistant, State
    from pytest_homeassistant.common import MockConfigEntry
    from syrupy.assertion import SnapshotAssertion
    from tests.conftest import FakeConfigFactory, Loxapp3With, SetupIntegration

P: Final = "00000000-0000-0000-000000000000"
LIVING_TEMP, LIVING_TEMP_VALUE = P + "d001", P + "d002"
ATTIC_TEMP, ATTIC_TEMP_VALUE = P + "d011", P + "d012"
CODE_DISPLAY, CODE_DISPLAY_VALUE = P + "d021", P + "d022"
BATH_HUMIDITY, BATH_HUMIDITY_VALUE = P + "d031", P + "d032"
RAIN, RAIN_VALUE = P + "d041", P + "d042"
INFO_TEXT, INFO_TEXT_VALUE = P + "d051", P + "d052"
STATUS_TEXT, STATUS_ICON = P + "d062", P + "d063"
BEDROOM = P + "d071"
COMFORT, COMFORT_COOL, OVERRIDE_REASON = P + "d072", P + "d073", P + "d074"
KEYPAD = P + "d081"
LAST_USER, CODE_DATE, HISTORY_DATE, DEVICE_STATE = P + "d082", P + "d083", P + "d084", P + "d085"
LAST_CODE, LAST_TAG, EVENTS, LAST_ID = P + "d086", P + "d087", P + "d088", P + "d089"
SIDE_KEYPAD = P + "d091"
MONITOR, WINDOW_STATES = P + "d0a1", P + "d0a2"
NUM_OPEN, NUM_TILTED, NUM_CLOSED = P + "d0a3", P + "d0a4", P + "d0a5"
NUM_LOCKED, NUM_UNLOCKED, NUM_OFFLINE = P + "d0a6", P + "d0a7", P + "d0a8"
KITCHEN_WINDOW, BATH_WINDOW, GARAGE_DOOR = P + "d0b1", P + "d0b2", P + "d0d1"
CENTRAL_STATES = P + "d0c2"
DOOR_LOG, DOOR_LOG_ENTRIES = P + "d0e1", P + "d0e2"
HEAT_PUMP, HEAT_PUMP_ROOMS = P + "d0f1", P + "d0f2"
AIR = P + "d101"
AIR_INDOOR, AIR_OUTDOOR, AIR_TARGET, AIR_HUMIDITY = P + "d102", P + "d103", P + "d104", P + "d105"
AIR_HUMIDITY_MAX, AIR_QUALITY, AIR_QUALITY_MAX = P + "d106", P + "d107", P + "d108"
AIR_PRESENCE_MIN, AIR_FROST, AIR_UNTIL, AIR_REASON = P + "d109", P + "d10d", P + "d10e", P + "d10f"
AIR_MODE, AIR_INFO, AIR_SPEED, AIR_PRESENCE = P + "d110", P + "d111", P + "d112", P + "d113"
HALL_MOTION, OFFICE_MOTION = P + "d121", P + "d131"
OFFICE_LUX, OFFICE_NOISE = P + "d133", P + "d134"
ALARM, ALARM_TRACKER, ALARM_TRACKER_ENTRIES = P + "d141", P + "d143", P + "d144"
MESSAGE_CENTER, MESSAGE_CENTER_CHANGED = P + "d151", P + "d152"
NOTIFICATIONS = P + "d161"

#: The reader's four credential state names (library ``CREDENTIAL_STATES``) and their synthetic uuids.
CREDENTIAL_NAMES: Final = ("lastcode", "lasttag", "events", "lastid")
CREDENTIAL_UUIDS: Final = (LAST_CODE, LAST_TAG, EVENTS, LAST_ID)

#: Synthetic credentials: none of these may reach any user-facing channel (``sensor.md`` §6).
SECRET_CODE: Final = "735921"  # noqa: S105 - synthetic, the point of the test
SECRET_TAG: Final = "04A1B2C3D4E5F6"  # noqa: S105 - synthetic
SECRET_ID: Final = "TAGID98765"  # noqa: S105 - synthetic

#: An instant in 2026 as Unix milliseconds (``codeDate`` / ``historyDate``, ``sensor.md`` §6).
MOMENT: Final = datetime(2026, 11, 2, 7, 30, tzinfo=UTC)
MOMENT_MS: Final = int(MOMENT.timestamp() * 1000)


def _document(loxapp3_with: Loxapp3With, *, temp_unit: int = 0) -> dict[str, Any]:
    document = loxapp3_with("B.11")
    document["msInfo"]["tempUnit"] = temp_unit
    document["globalStates"]["notifications"] = NOTIFICATIONS
    # the reader's credential states, added here so no fixture file pairs a credential name with a value
    document["controls"][KEYPAD]["states"].update(dict(zip(CREDENTIAL_NAMES, CREDENTIAL_UUIDS, strict=True)))
    document["messageCenter"] = {
        MESSAGE_CENTER: {
            "uuid": MESSAGE_CENTER,
            "name": "System Status",
            "uuidAction": MESSAGE_CENTER,
            "states": {"changed": MESSAGE_CENTER_CHANGED},
        }
    }
    return document


@pytest.fixture
def temp_unit() -> int:
    """``msInfo.tempUnit``: 0 Celsius, 1 Fahrenheit (a test parametrizes it)."""
    return 0


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With, temp_unit: int
) -> FakeMiniserverConfig:
    """The fixture house plus the WP-B.11 overlay; the overlay's states start with no value at all."""
    document = _document(loxapp3_with, temp_unit=temp_unit)
    states = {uuid: value for uuid, value in initial_states(document).items() if not uuid.startswith(P + "d")}
    return loxone_fake_config_factory(document, states=states)


async def _set_up(hass: HomeAssistant, entry: MockConfigEntry, setup_integration: SetupIntegration) -> None:
    await setup_integration(hass, entry, platforms=[Platform.SENSOR])


def _maybe_state(hass: HomeAssistant, uid: str) -> State | None:
    """The sensor ``uid``'s state, or ``None`` while no such entity exists."""
    entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, uid)
    return None if entity_id is None else hass.states.get(entity_id)


def _entity_id(hass: HomeAssistant, uid: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, uid)
    assert entity_id is not None, uid
    return entity_id


def _state(hass: HomeAssistant, uid: str) -> State:
    state = hass.states.get(_entity_id(hass, uid))
    assert state is not None, uid
    return state


def _entity(hass: HomeAssistant, uid: str) -> SensorEntity:
    entity = hass.data["sensor"].get_entity(_entity_id(hass, uid))
    assert entity is not None, uid
    return entity  # type: ignore[no-any-return]


def _registered(hass: HomeAssistant, uid: str) -> er.RegistryEntry:
    entry = er.async_get(hass).async_get(_entity_id(hass, uid))
    assert entry is not None
    return entry


def _device(hass: HomeAssistant, entry: MockConfigEntry, identifier: str) -> dr.DeviceEntry:
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, identifier), entry.entry_id)
    assert device is not None, identifier
    return device


async def _push(hass: HomeAssistant, harness: MiniserverHarness, uid: str, uuid: str, value: float | str) -> State:
    """Push one value and wait until the sensor ``uid`` wrote a new state."""
    before = _state(hass, uid)
    if isinstance(value, str):
        harness.push_text(uuid, value)
    else:
        harness.push(uuid, value)
    await wait_until(lambda: _state(hass, uid).last_updated != before.last_updated)
    return _state(hass, uid)


async def _barrier(hass: HomeAssistant, harness: MiniserverHarness) -> None:
    """Wait until everything pushed before has been handled: values arrive in order on one socket."""
    marker = _state(hass, RAIN).state
    await _push(hass, harness, RAIN, RAIN_VALUE, (float(marker) + 1) if marker != STATE_UNKNOWN else 1.0)


async def _enable(hass: HomeAssistant, entry: MockConfigEntry, *uids: str) -> None:
    """Enable disabled-by-default sensors and reload so they are added."""
    registry = er.async_get(hass)
    for uid in uids:
        registry.async_update_entity(_entity_id(hass, uid), disabled_by=None)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()


# ------------------------------------------------------------------- §1 numbers and units


async def test_every_sensor_is_unknown_until_its_first_value(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """Nothing reported yet: every enabled overlay sensor is unknown, never a guessed 0 (``foundation.md`` §3)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    overlay = [
        state
        for entry in er.async_entries_for_config_entry(er.async_get(hass), mock_config_entry.entry_id)
        if (entry.unique_id.startswith(P + "d")) and (state := hass.states.get(entry.entity_id)) is not None
    ]
    # the ventilation's indoor temperature waits for its first real reading (WP-P.25), so it is not here
    assert er.async_get(hass).async_get_entity_id("sensor", DOMAIN, AIR_INDOOR) is None
    assert len(overlay) >= 29
    assert {state.entity_id: state.state for state in overlay if state.state != STATE_UNKNOWN} == {}


async def test_a_celsius_format_is_a_temperature_measurement(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """``%.1f°C`` → °C, temperature, measurement, one decimal (``sensor.md`` §1.1)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    state = await _push(hass, loxone_harness, LIVING_TEMP, LIVING_TEMP_VALUE, 21.5)

    assert state.state == "21.5"
    # the state machine is the observable contract: what the card shows (minor m5)
    assert state.attributes[ATTR_UNIT_OF_MEASUREMENT] == "°C"
    assert state.attributes[ATTR_DEVICE_CLASS] == SensorDeviceClass.TEMPERATURE
    assert state.attributes["state_class"] == SensorStateClass.MEASUREMENT
    assert _registered(hass, LIVING_TEMP).options["sensor"]["suggested_display_precision"] == 1


@pytest.mark.parametrize("temp_unit", [1])
async def test_a_bare_degree_follows_a_fahrenheit_installation(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """``%.1f°`` on a Miniserver whose ``msInfo.tempUnit`` is 1 is °F (``foundation.md`` §6)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert _entity(hass, ATTIC_TEMP).native_unit_of_measurement == "°F"
    assert _entity(hass, LIVING_TEMP).native_unit_of_measurement == "°C"  # its own token wins
    assert _entity(hass, COMFORT).native_unit_of_measurement == "°F"


async def test_formats_without_a_number_get_no_state_class(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """A ``%s`` format is text: no unit, no class, no state class; no format is a plain measurement (§1.2)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    text = _entity(hass, CODE_DISPLAY)
    assert (text.native_unit_of_measurement, text.device_class, text.state_class) == (None, None, None)
    plain = _entity(hass, RAIN)
    assert (plain.native_unit_of_measurement, plain.device_class) == (None, None)
    assert plain.state_class is SensorStateClass.MEASUREMENT
    humidity = _entity(hass, BATH_HUMIDITY)
    assert (humidity.native_unit_of_measurement, humidity.device_class) == ("%", SensorDeviceClass.HUMIDITY)


async def test_minus_one_is_a_reading(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The library's ``analog_value`` passes -1; the integration adds no rule of its own (``foundation.md`` §6)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert (await _push(hass, loxone_harness, LIVING_TEMP, LIVING_TEMP_VALUE, -1.0)).state == "-1.0"
    assert (await _push(hass, loxone_harness, LIVING_TEMP, LIVING_TEMP_VALUE, 0.0)).state == "0.0"


async def test_text_and_status(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """InfoOnlyText is bounded; the status icon and colour are attributes, never the entity icon (§3, ``F#25``)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    status_id = P + "d062"  # the TextState sensor is keyed on its text state's uuid

    long_text = await _push(hass, loxone_harness, INFO_TEXT, INFO_TEXT_VALUE, "x" * 400)
    loxone_harness.push_text(STATUS_ICON, '{"icon":"IconsFilled/shield.svg","color":"#69C350"}')
    status = await _push(hass, loxone_harness, status_id, STATUS_TEXT, "All quiet")

    assert len(long_text.state) == sensor.MAX_TEXT_LENGTH
    assert status.state == "All quiet"
    assert status.attributes["loxone_icon"] == "IconsFilled/shield.svg"
    assert status.attributes["color"] == "#69C350"
    assert "icon" not in status.attributes
    assert _entity(hass, status_id).state_class is None


# ------------------------------------------------------------------- §5 climate


async def test_room_controller_sub_sensors(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Comfort and comfort-cool are diagnostic temperatures; the override reason is a translated enum (§4, §5)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    cool = await _push(hass, loxone_harness, COMFORT_COOL, COMFORT_COOL, 24.0)
    reason = await _push(hass, loxone_harness, OVERRIDE_REASON, OVERRIDE_REASON, 19)

    assert cool.state == "24.0"
    assert _entity(hass, COMFORT).device_class is SensorDeviceClass.TEMPERATURE
    assert _registered(hass, COMFORT_COOL).entity_category is EntityCategory.DIAGNOSTIC
    assert _registered(hass, COMFORT_COOL).translation_key == "comfort_temperature_cool"
    assert reason.state == "device_offline"
    assert reason.attributes["options"] == list(sensor.OVERRIDE_REASONS)
    assert "unknown" not in reason.attributes["options"]
    assert _registered(hass, OVERRIDE_REASON).translation_key == "override_reason"
    # a code the document does not list: Home Assistant's own unknown, no phantom option
    assert (await _push(hass, loxone_harness, OVERRIDE_REASON, OVERRIDE_REASON, 42)).state == STATE_UNKNOWN


async def test_climate_controller_demand_summary(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The ``controls`` list counted by demand; an unparsable list keeps the previous summary (§5)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    rooms = [{"uuid": "a", "demand": 1}, {"uuid": "b", "demand": -1}, {"uuid": "c", "demand": 1}, {"uuid": "d"}]

    state = await _push(hass, loxone_harness, HEAT_PUMP, HEAT_PUMP_ROOMS, json.dumps(rooms))
    loxone_harness.push_text(HEAT_PUMP_ROOMS, "not json")
    await _barrier(hass, loxone_harness)

    assert state.state == "3"
    assert (state.attributes["rooms_heating"], state.attributes["rooms_cooling"], state.attributes["rooms"]) == (
        2,
        1,
        4,
    )
    assert _state(hass, HEAT_PUMP).state == "3"


# ------------------------------------------------------------------- §6 NFC


async def test_nfc_dates_are_unix_milliseconds(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """``codeDate`` / ``historyDate`` in ms → the 2026 moment, not 2065 and not 1970; both spellings (§6)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    code_date, history_date = KEYPAD + "-code_date", KEYPAD + "-history_date"

    code = await _push(hass, loxone_harness, code_date, CODE_DATE, float(MOMENT_MS))
    history = await _push(hass, loxone_harness, history_date, HISTORY_DATE, "2026-11-02T07:30:00Z")

    assert dt_util.parse_datetime(code.state) == MOMENT
    assert dt_util.parse_datetime(history.state) == MOMENT
    assert _registered(hass, code_date).original_name == "Codes last changed"
    assert _entity(hass, code_date).device_class is SensorDeviceClass.TIMESTAMP
    # 0 means "nothing yet"
    assert (await _push(hass, loxone_harness, code_date, CODE_DATE, 0.0)).state == STATE_UNKNOWN


async def test_a_reader_without_history_gets_no_last_access_sensor(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """``-history_date`` exists only when the reader advertises ``historyDate`` (§6)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    registry = er.async_get(hass)

    assert registry.async_get_entity_id("sensor", DOMAIN, SIDE_KEYPAD + "-code_date") is not None
    assert registry.async_get_entity_id("sensor", DOMAIN, SIDE_KEYPAD + "-history_date") is None
    assert registry.async_get_entity_id("sensor", DOMAIN, SIDE_KEYPAD + "-device_state") is None


async def test_the_device_state_is_a_bitmap(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Bit 0 decides online/offline; bits 1-2 are translated flags; diagnostic, off by default (§6, ``LC-I.F9-2``)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    uid = KEYPAD + "-device_state"
    assert _registered(hass, uid).disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert _registered(hass, uid).entity_category is EntityCategory.DIAGNOSTIC
    await _enable(hass, mock_config_entry, uid)

    online_dead_nfc = await _push(hass, loxone_harness, uid, DEVICE_STATE, 4.0)
    offline_dummy = await _push(hass, loxone_harness, uid, DEVICE_STATE, 3.0)

    assert (online_dead_nfc.state, online_dead_nfc.attributes["flags"]) == ("online", ["nfc_unavailable"])
    assert (offline_dummy.state, offline_dummy.attributes["flags"]) == ("offline", ["dummy"])
    assert (await _push(hass, loxone_harness, uid, DEVICE_STATE, 0.0)).attributes["flags"] == []


async def test_the_last_user_is_the_readers_main_entity(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """``lastuser`` is a display name, not a credential: the reader device's unnamed main sensor (§6, ``F#21``)."""
    mock_config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(mock_config_entry, options={CONF_SHOW_NFC_USER_NAMES: True})
    await _set_up(hass, mock_config_entry, setup_integration)

    state = await _push(hass, loxone_harness, KEYPAD, LAST_USER, "Synthetic User")

    assert state.state == "Synthetic User"
    assert _registered(hass, KEYPAD).original_name is None


async def test_nfc_credentials_reach_no_channel(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``lastcode``/``lasttag``/``events``/``lastid`` never reach a state, attribute, event or log (§6).

    Not even redacted: no entity reads a credential stream at all, so neither
    the secret nor the transport's redaction marker appears anywhere.
    """
    caplog.set_level(logging.DEBUG)
    events: list[Event[Any]] = []
    hass.bus.async_listen(MATCH_ALL, appender(events))
    mock_config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(mock_config_entry, options={CONF_SHOW_NFC_USER_NAMES: True})
    await _set_up(hass, mock_config_entry, setup_integration)

    loxone_harness.push_text(LAST_CODE, SECRET_CODE)
    loxone_harness.push_text(LAST_TAG, SECRET_TAG)
    loxone_harness.push_text(EVENTS, f"Door opened with code {SECRET_CODE}")
    loxone_harness.push_text(LAST_ID, SECRET_ID)
    await _push(hass, loxone_harness, KEYPAD, LAST_USER, "Synthetic User")
    await hass.async_block_till_done()

    seen = [
        json.dumps({"state": state.state, "attributes": dict(state.attributes)}, default=str)
        for state in hass.states.async_all()
    ]
    seen += [json.dumps(event.data, default=str) for event in events]
    seen += [record.getMessage() for record in caplog.records]
    for secret in (SECRET_CODE, SECRET_TAG, SECRET_ID, REDACTION):
        assert not [text for text in seen if secret in text], secret
    assert not [text for text in seen if '"lastcode"' in text or '"lasttag"' in text]


async def test_no_sensor_description_names_a_credential_state() -> None:
    """The library's credential table (``CREDENTIAL_STATES``) and every row's state keys never meet (§6)."""
    from aioloxone.controls.security import CREDENTIAL_STATES

    named = {key.lower() for schema in sensor.SCHEMAS for key in schema.description.state_keys}
    credentials = {name.lower() for names in CREDENTIAL_STATES.values() for name in names}

    assert named
    assert not named & credentials
    assert "lastuser" in named  # the display name is not a credential (F#21)


# ------------------------------------------------------------------- §4, §9 window monitor


async def test_window_positions_ride_the_contact_devices(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """One ``<contact uuid>-state`` enum per contact, on the contact's own device; each contact once (§4)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    kitchen, bath = KITCHEN_WINDOW + "-state", BATH_WINDOW + "-state"

    state = await _push(hass, loxone_harness, kitchen, WINDOW_STATES, "4,2,1")

    assert state.state == "open"
    assert _state(hass, bath).state == "tilted"
    assert state.attributes["options"] == ["closed", "tilted", "open"]
    assert (state.attributes["raw_state"], state.attributes["monitor"]) == (4, "Window Monitor")
    assert state.attributes["install_place"] == "North wall"
    device = _device(hass, mock_config_entry, KITCHEN_WINDOW)
    assert _registered(hass, kitchen).device_id == device.id
    assert (device.name, device.model) == ("Kitchen Window", "WindowMonitor")
    assert device.identifiers == {(DOMAIN, KITCHEN_WINDOW)}
    # the central monitor re-reports the kitchen window: it builds no second entity, and none is dropped
    assert er.async_get(hass).async_get_entity_id("sensor", DOMAIN, GARAGE_DOOR + "-state") is None
    reported = [item.contact.uuid for item in monitored_contacts(mock_config_entry.runtime_data.structure)]
    assert reported == [KITCHEN_WINDOW, BATH_WINDOW]
    assert "already exists" not in caplog.text
    assert not [record for record in caplog.records if record.levelno >= logging.ERROR]
    loxone_harness.push_text(CENTRAL_STATES, "1")
    await _barrier(hass, loxone_harness)
    assert _state(hass, kitchen).state == "open"


async def test_an_offline_or_missing_contact_is_unavailable(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """0 = offline, and a list shorter than the contacts, make the contact unavailable (``binary_sensor.md`` §4)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    kitchen, bath = KITCHEN_WINDOW + "-state", BATH_WINDOW + "-state"

    state = await _push(hass, loxone_harness, kitchen, WINDOW_STATES, "0")

    assert state.state == STATE_UNAVAILABLE
    assert _state(hass, bath).state == STATE_UNAVAILABLE
    assert (await _push(hass, loxone_harness, kitchen, WINDOW_STATES, "9,1")).state == "closed"


async def test_window_counters_ride_the_monitor(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Integer counts, no unit, no device class, measurement, the monitor's device; split ``LC-R.5a-11`` (§9)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    monitor = _device(hass, mock_config_entry, MONITOR)

    state = await _push(hass, loxone_harness, NUM_OPEN, NUM_OPEN, 2.0)

    assert state.state == "2"
    assert (ATTR_UNIT_OF_MEASUREMENT in state.attributes, ATTR_DEVICE_CLASS in state.attributes) == (False, False)
    assert state.attributes["state_class"] == SensorStateClass.MEASUREMENT
    enabled = {uid: _registered(hass, uid).disabled_by is None for uid in (NUM_OPEN, NUM_TILTED, NUM_CLOSED)}
    enabled |= {uid: _registered(hass, uid).disabled_by is None for uid in (NUM_LOCKED, NUM_UNLOCKED, NUM_OFFLINE)}
    assert enabled == {
        NUM_OPEN: True,
        NUM_TILTED: True,
        NUM_CLOSED: False,
        NUM_LOCKED: False,
        NUM_UNLOCKED: False,
        NUM_OFFLINE: False,
    }
    assert _registered(hass, NUM_OFFLINE).entity_category is EntityCategory.DIAGNOSTIC
    for uid in (NUM_OPEN, NUM_TILTED, NUM_CLOSED, NUM_LOCKED, NUM_UNLOCKED, NUM_OFFLINE):
        assert _registered(hass, uid).device_id == monitor.id


# ------------------------------------------------------------------- §4 tracker


async def test_tracker_entries(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """``|``-separated entries with ``\\x14`` newlines; an unreadable payload keeps the list (§4, ``F#17``)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    state = await _push(hass, loxone_harness, DOOR_LOG, DOOR_LOG_ENTRIES, "Door opened|Door\x14closed")
    loxone_harness.push(DOOR_LOG_ENTRIES, 1.5)
    await _barrier(hass, loxone_harness)

    assert state.state == "Door opened, Door closed"
    assert state.attributes["entries"] == ["Door opened", "Door\nclosed"]
    assert state.attributes["count"] == 2
    assert _state(hass, DOOR_LOG).state == "Door opened, Door closed"
    empty = await _push(hass, loxone_harness, DOOR_LOG, DOOR_LOG_ENTRIES, "")
    assert (empty.state, empty.attributes["count"]) == ("", 0)
    long = await _push(hass, loxone_harness, DOOR_LOG, DOOR_LOG_ENTRIES, "|".join(["x" * 50] * 10))
    assert len(long.state) == sensor.MAX_TEXT_LENGTH  # the readable list, bounded (§3, §4)
    assert long.attributes["count"] == 10  # the attribute keeps every entry


async def test_a_nested_tracker_rides_its_parent(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """A tracker under an alarm: its own ``uuidAction``, the alarm's device, its name stripped (§4)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    alarm = _device(hass, mock_config_entry, ALARM)

    state = await _push(hass, loxone_harness, ALARM_TRACKER, ALARM_TRACKER_ENTRIES, "Armed")

    assert state.state == "Armed"
    assert _registered(hass, ALARM_TRACKER).device_id == alarm.id
    assert _registered(hass, ALARM_TRACKER).original_name == "Sensors"


# ------------------------------------------------------------------- §2.8 ventilation


async def test_ventilation_readings(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Every reading on its state uuid and the unit's device; ``speed`` and ``presence`` get no sensor (§2.8)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    air = _device(hass, mock_config_entry, AIR)

    loxone_harness.push(AIR_INDOOR, 21.0)  # the first real reading adds the indoor sensor (WP-P.25)
    await wait_until(lambda: (state := _maybe_state(hass, AIR_INDOOR)) is not None and state.state == "21.0")
    indoor = _state(hass, AIR_INDOOR)
    humidity = await _push(hass, loxone_harness, AIR_HUMIDITY, AIR_HUMIDITY, 45.0)
    quality = await _push(hass, loxone_harness, AIR_QUALITY, AIR_QUALITY, 800.0)

    assert (indoor.state, _entity(hass, AIR_INDOOR).device_class) == ("21.0", SensorDeviceClass.TEMPERATURE)
    assert (humidity.state, humidity.attributes["unit_of_measurement"]) == ("45.0", "%")
    assert _entity(hass, AIR_HUMIDITY).device_class is SensorDeviceClass.HUMIDITY
    assert (quality.attributes["unit_of_measurement"], _entity(hass, AIR_QUALITY).device_class) == (
        "ppm",
        SensorDeviceClass.CO2,
    )
    registry = er.async_get(hass)
    for uid in (AIR_INDOOR, AIR_OUTDOOR, AIR_HUMIDITY, AIR_QUALITY):
        assert _registered(hass, uid).disabled_by is None
        assert _registered(hass, uid).device_id == air.id
    for uid in (AIR_TARGET, AIR_HUMIDITY_MAX, AIR_QUALITY_MAX, AIR_PRESENCE_MIN, AIR_FROST, AIR_UNTIL, AIR_REASON):
        assert _registered(hass, uid).disabled_by is er.RegistryEntryDisabler.INTEGRATION
        assert _registered(hass, uid).entity_category is EntityCategory.DIAGNOSTIC
    for uid in (AIR_SPEED, AIR_PRESENCE):
        assert registry.async_get_entity_id("sensor", DOMAIN, uid) is None
    # one home per reading: no other entity carries these values as attributes
    shadowed = {"temperatureIndoor", "humidityIndoor", "airQualityIndoor", "indoor_temperature", "humidity"}
    assert not [state for state in hass.states.async_all() if shadowed & set(state.attributes)]


async def test_ventilation_diagnostic_readings(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Override end (Unix s, 0 = no timer), reason (documented codes only), airflow mode, service message (§2.8)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _enable(hass, mock_config_entry, AIR_UNTIL, AIR_REASON, AIR_MODE, AIR_INFO)
    info = {"level": 2, "title": "Filter", "desc": "Change the filter", "action": {"name": "Ack", "cmd": "ackFilter"}}

    until = await _push(hass, loxone_harness, AIR_UNTIL, AIR_UNTIL, MOMENT.timestamp())
    reason = await _push(hass, loxone_harness, AIR_REASON, AIR_REASON, 9.0)
    mode = await _push(hass, loxone_harness, AIR_MODE, AIR_MODE, 2.0)
    message = await _push(hass, loxone_harness, AIR_INFO, AIR_INFO, json.dumps(info))

    assert dt_util.parse_datetime(until.state) == MOMENT
    assert reason.state == "fall_asleep"
    assert mode.state == "Boost Flow"
    assert (message.state, message.attributes["title"], message.attributes["desc"]) == (
        "warning",
        "Filter",
        "Change the filter",
    )
    assert "ackFilter" not in json.dumps(dict(message.attributes), default=str)
    assert (await _push(hass, loxone_harness, AIR_UNTIL, AIR_UNTIL, 0.0)).state == STATE_UNKNOWN
    assert (await _push(hass, loxone_harness, AIR_REASON, AIR_REASON, 2.0)).state == STATE_UNKNOWN
    assert (await _push(hass, loxone_harness, AIR_MODE, AIR_MODE, 7.0)).state == STATE_UNKNOWN


# ------------------------------------------------------------------- §10 presence (guarded)


async def test_presence_sub_readings_are_guarded(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """A detector as documented gets no lux/noise sensor; a synthetic one with the states does (§10, ``F#23``)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    registry = er.async_get(hass)

    hall = [
        entry
        for entry in er.async_entries_for_config_entry(registry, mock_config_entry.entry_id)
        if entry.unique_id.startswith(HALL_MOTION[:-4] + "d12")
    ]
    assert hall == []
    lux, noise = _entity(hass, OFFICE_LUX), _entity(hass, OFFICE_NOISE)
    assert (lux.native_unit_of_measurement, lux.device_class) == ("lx", SensorDeviceClass.ILLUMINANCE)
    assert (noise.native_unit_of_measurement, noise.device_class) == ("dB", SensorDeviceClass.SOUND_PRESSURE)
    office = _device(hass, mock_config_entry, OFFICE_MOTION)
    assert _registered(hass, OFFICE_LUX).device_id == office.id


# ------------------------------------------------------------------- §7 notifications and message centre


async def test_the_notification_sensor_shows_the_text(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The documented object shows its message; plain text shows as it is (§7)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    note = {"uid": "n1", "ts": 1, "type": 10, "title": "Hello", "message": "Battery low", "data": {"lvl": 1}}

    parsed = await _push(hass, loxone_harness, NOTIFICATIONS, NOTIFICATIONS, json.dumps(note))
    plain = await _push(hass, loxone_harness, NOTIFICATIONS, NOTIFICATIONS, "Plain words")

    assert parsed.state == "Battery low"
    assert plain.state == "Plain words"
    assert _registered(hass, NOTIFICATIONS).entity_category is EntityCategory.DIAGNOSTIC


def _entries_handler(fake: FakeMiniserver, replies: list[asyncio.Event], payload: dict[str, Any]) -> list[str]:
    """Answer ``getEntries`` on the message centre: each request waits for its own release event."""
    seen: list[str] = []

    async def handler(command: str, _args: tuple[str, ...], _fake: Any) -> str:
        seen.append(command)
        release = asyncio.Event()
        replies.append(release)
        await release.wait()
        return json.dumps(payload)

    fake.add_handler(f"jdev/sps/io/{MESSAGE_CENTER}/getEntries", handler)
    return seen


ENTRIES: Final = {
    "entries": [
        {"entryUuid": "e1", "severity": 3, "title": "Battery", "timestamps": [1], "isHistoric": False},
        {"entryUuid": "e2", "severity": 1, "title": "Info", "timestamps": [1], "isHistoric": False},
        {"entryUuid": "e3", "severity": 5, "title": "Gone", "timestamps": [1], "isHistoric": True},
    ]
}


async def test_the_message_centre_resyncs_once_per_change(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """One request per ``changed`` advance, through ``command()``; moves during a request coalesce (§7)."""
    replies: list[asyncio.Event] = []
    seen = _entries_handler(loxone_harness.fake, replies, ENTRIES)
    await _set_up(hass, mock_config_entry, setup_integration)
    status = _entity_id(hass, MESSAGE_CENTER)

    loxone_harness.push(MESSAGE_CENTER_CHANGED, 100.0)
    await wait_until(lambda: len(seen) == 1)
    loxone_harness.push(MESSAGE_CENTER_CHANGED, 200.0)  # two moves while the first request is in flight
    loxone_harness.push(MESSAGE_CENTER_CHANGED, 300.0)
    await asyncio.sleep(0.2)
    assert len(seen) == 1
    replies[0].set()  # the stale reply is dropped ...
    await wait_until(lambda: len(seen) == 2)
    assert hass.states.get(status).state == STATE_UNKNOWN  # type: ignore[union-attr]
    replies[1].set()
    await wait_until(lambda: hass.states.get(status).state != STATE_UNKNOWN)  # type: ignore[union-attr]
    await asyncio.sleep(0.2)

    assert len(seen) == 2
    assert all(command.endswith(f"io/{MESSAGE_CENTER}/getEntries/2") for command in seen)
    state = hass.states.get(status)
    assert state is not None
    assert state.state == "error"
    assert (state.attributes["error"], state.attributes["warning"], state.attributes["critical"]) == (1, 1, 0)


async def test_the_message_centre_never_polls(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """No ``changed`` move, no request — however much time passes (§7)."""
    replies: list[asyncio.Event] = []
    seen = _entries_handler(loxone_harness.fake, replies, ENTRIES)
    await _set_up(hass, mock_config_entry, setup_integration)

    for minutes in (1, 5, 30, 120):
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=minutes))
        await hass.async_block_till_done()

    assert seen == []
    assert _state(hass, MESSAGE_CENTER).state == STATE_UNKNOWN


def _entries_sent(harness: MiniserverHarness) -> int:
    """How many ``getEntries`` requests reached the device (answered by a fault or the handler)."""
    return sum(1 for sent in harness.sent if f"{MESSAGE_CENTER}/getEntries" in sent.command)


def _answer_entries(fake: FakeMiniserver, payload: dict[str, Any]) -> None:
    """Answer ``getEntries`` at once with ``payload``."""

    def handler(_command: str, _args: tuple[str, ...], _fake: Any) -> str:
        return json.dumps(payload)

    fake.add_handler(f"jdev/sps/io/{MESSAGE_CENTER}/getEntries", handler)


async def test_a_failed_entries_request_keeps_the_previous_status(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """A refused request changes nothing and is not retried on its own; the next ``changed`` asks again (§7)."""
    from aioloxone.testing import Fault

    _answer_entries(loxone_harness.fake, ENTRIES)
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(MESSAGE_CENTER_CHANGED, 100.0)
    await wait_until(lambda: _state(hass, MESSAGE_CENTER).state == "error")
    assert _entries_sent(loxone_harness) == 1

    loxone_harness.inject(Fault.LL_CODE_477, route=f"jdev/sps/io/{MESSAGE_CENTER}/getEntries")
    loxone_harness.push(MESSAGE_CENTER_CHANGED, 200.0)
    await wait_until(lambda: _entries_sent(loxone_harness) == 2)
    await asyncio.sleep(0.2)
    await _barrier(hass, loxone_harness)

    assert _entries_sent(loxone_harness) == 2  # refused once, no retry loop
    assert _state(hass, MESSAGE_CENTER).state == "error"  # the previous status stands
    loxone_harness.push(MESSAGE_CENTER_CHANGED, 300.0)
    await wait_until(lambda: _entries_sent(loxone_harness) == 3)  # the next change asks again
    await asyncio.sleep(0.2)
    assert _entries_sent(loxone_harness) == 3


async def test_a_failed_request_still_fetches_a_newer_change(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """A request refused while a newer ``changed`` arrived: exactly one request for the newest value follows (§7)."""
    from aioloxone.testing import Fault

    _answer_entries(loxone_harness.fake, ENTRIES)
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.inject(Fault.LL_CODE_477, route=f"jdev/sps/io/{MESSAGE_CENTER}/getEntries")
    loxone_harness.inject(Fault.REPLY_DELAY, seconds=0.5)  # the refusal arrives late ...

    loxone_harness.push(MESSAGE_CENTER_CHANGED, 100.0)
    await wait_until(lambda: _entries_sent(loxone_harness) == 1)
    loxone_harness.push(MESSAGE_CENTER_CHANGED, 200.0)  # ... after a newer change
    await _barrier(hass, loxone_harness)
    loxone_harness.clear_faults()
    await wait_until(lambda: _state(hass, MESSAGE_CENTER).state == "error")
    await asyncio.sleep(0.2)

    assert _entries_sent(loxone_harness) == 2


async def test_an_identical_changed_sends_no_fetch(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """A re-pushed ``changed`` that did not move (a reconnect's initial table) asks for nothing (§7)."""
    _answer_entries(loxone_harness.fake, ENTRIES)
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(MESSAGE_CENTER_CHANGED, 100.0)
    await wait_until(lambda: _state(hass, MESSAGE_CENTER).state == "error")

    loxone_harness.push(MESSAGE_CENTER_CHANGED, 100.0)
    await _barrier(hass, loxone_harness)
    await asyncio.sleep(0.2)

    assert _entries_sent(loxone_harness) == 1


async def test_a_removed_message_centre_cancels_its_fetch_and_a_new_one_seeds(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Removal mid-request cancels the fetch cleanly; a sensor added later fetches from the snapshot (§7)."""
    replies: list[asyncio.Event] = []
    seen = _entries_handler(loxone_harness.fake, replies, ENTRIES)
    await _set_up(hass, mock_config_entry, setup_integration)
    entity_id = _entity_id(hass, MESSAGE_CENTER)
    old = cast("sensor.LoxoneMessageCenterSensor", _entity(hass, MESSAGE_CENTER))
    loxone_harness.push(MESSAGE_CENTER_CHANGED, 100.0)
    await wait_until(lambda: len(seen) == 1)
    task = old._task  # noqa: SLF001 - the in-flight fetch is what removal must stop

    er.async_get(hass).async_remove(entity_id)
    await hass.async_block_till_done()
    replies[0].set()
    await asyncio.sleep(0.2)

    assert task is not None
    assert task.cancelled()
    assert hass.states.get(entity_id) is None
    assert not [record for record in caplog.records if record.levelno >= logging.ERROR]

    # a message-centre sensor added after the stream started (B.25's path) seeds from the snapshot
    runtime = mock_config_entry.runtime_data
    block = MessageCenter.all_from_structure(runtime.structure)[0]
    runtime.add_entities[Platform.SENSOR](
        [sensor.LoxoneMessageCenterSensor(mock_config_entry, sensor.MESSAGE_CENTER, block)]
    )
    await wait_until(lambda: len(seen) == 2)  # no new push: the seeded ``changed`` asked
    replies[1].set()
    await wait_until(lambda: _state(hass, MESSAGE_CENTER).state == "error")


# ------------------------------------------------------------------- §8 hub diagnostics


async def test_hub_diagnostics(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """Serial-prefixed ids on the hub device; firmware from the probe; keep-alive off by default (§8)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    hub = _device(hass, mock_config_entry, FAKE_SERIAL)
    ids = {
        kind: f"{FAKE_SERIAL}-{kind}"
        for kind in (
            "loxone_keep_alive_sensor_uuid",
            "loxone_software_version_uuid",
            "loxone_traffic_inbound",
            "loxone_traffic_outbound",
        )
    }

    for uid in ids.values():
        assert _registered(hass, uid).device_id == hub.id
        assert _registered(hass, uid).entity_category is EntityCategory.DIAGNOSTIC
    assert _registered(hass, ids["loxone_keep_alive_sensor_uuid"]).disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert _state(hass, ids["loxone_software_version_uuid"]).state == "17.0.0.0"
    assert _registered(hass, NOTIFICATIONS).device_id == hub.id
    assert _registered(hass, MESSAGE_CENTER).device_id == hub.id


async def test_traffic_rates_are_sampled(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Messages per minute per interval; an idle interval reads 0; the counter is ``total`` (§8)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    inbound = f"{FAKE_SERIAL}-loxone_traffic_inbound"
    assert _state(hass, inbound).state == STATE_UNKNOWN

    for value in (1.0, 2.0, 3.0):
        loxone_harness.push(LIVING_TEMP_VALUE, value)
    await wait_until(lambda: _state(hass, LIVING_TEMP).state == "3.0")
    async_fire_time_changed(hass, dt_util.utcnow() + sensor.SAMPLE_INTERVAL)
    await hass.async_block_till_done()
    busy = _state(hass, inbound)
    async_fire_time_changed(hass, dt_util.utcnow() + 2 * sensor.SAMPLE_INTERVAL)
    await hass.async_block_till_done()
    idle = _state(hass, inbound)

    assert float(busy.state) >= 3
    assert busy.attributes["total"] >= 3
    assert idle.state == "0.0"
    assert _entity(hass, inbound).native_unit_of_measurement == "msg/min"


async def test_the_keep_alive_sensor_reads_the_last_reply(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``now - seconds_since_keepalive``; unknown before the first reply (§8).

    The library's keep-alive runs every 30 s on its own clock, which a test
    cannot advance; the session counter is set here instead (ha-testing rule 4:
    a value the fake cannot produce in test time).
    """
    await _set_up(hass, mock_config_entry, setup_integration)
    uid = f"{FAKE_SERIAL}-loxone_keep_alive_sensor_uuid"
    await _enable(hass, mock_config_entry, uid)
    assert _state(hass, uid).state == STATE_UNKNOWN

    monkeypatch.setattr(MiniserverClient, "stats", property(lambda _self: SessionStats(seconds_since_keepalive=12.0)))
    async_fire_time_changed(hass, dt_util.utcnow() + sensor.SAMPLE_INTERVAL)
    await hass.async_block_till_done()

    moment = dt_util.parse_datetime(_state(hass, uid).state)
    assert moment is not None
    assert abs((dt_util.utcnow() - moment).total_seconds() - 12) < 5


async def test_hub_sensors_follow_the_connection(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Hub sensors are unavailable while the entry is disconnected (``foundation.md`` §3)."""
    from aioloxone.testing import Fault

    await _set_up(hass, mock_config_entry, setup_integration)
    firmware = f"{FAKE_SERIAL}-loxone_software_version_uuid"

    loxone_harness.inject(Fault.DROP_TCP)
    await wait_until(lambda: _state(hass, firmware).state == STATE_UNAVAILABLE, within=15)

    assert _state(hass, NOTIFICATIONS).state == STATE_UNAVAILABLE


# ------------------------------------------------------------------- snapshot


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_snapshot(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    snapshot: SnapshotAssertion,
) -> None:
    """Registry entry and state of every sensor of the fixture house plus the WP-B.11 overlay."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, LIVING_TEMP, LIVING_TEMP_VALUE, 21.5)
    await _push(hass, loxone_harness, KITCHEN_WINDOW + "-state", WINDOW_STATES, "1,2,4")
    await _push(hass, loxone_harness, OVERRIDE_REASON, OVERRIDE_REASON, 3.0)
    loxone_harness.push(AIR_INDOOR, 21.0)  # the indoor sensor exists from its first real reading (WP-P.25)
    await wait_until(lambda: (state := _maybe_state(hass, AIR_INDOOR)) is not None and state.state == "21.0")

    await snapshot_platform(hass, er.async_get(hass), snapshot, mock_config_entry.entry_id)


# ------------------------------------------------------------------- helpers


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (0.0, ("online", ())),
        (1.0, ("offline", ())),
        (7.0, ("offline", ("dummy", "nfc_unavailable"))),
        (-1.0, None),
        (1.5, None),
        ("junk", None),
        (None, None),
    ],
)
def test_nfc_device_state_decoding(raw: float | str | None, expected: tuple[str, tuple[str, ...]] | None) -> None:
    """Bit 0 alone decides online/offline; a fraction, a negative or junk is no information (§6)."""
    assert sensor.nfc_device_state(raw) == expected


def test_nfc_dates_are_never_seconds_or_the_2009_epoch() -> None:
    """The helper reads milliseconds: a 2026 stamp lands in 2026 (§6, ``F#21``)."""
    assert sensor.nfc_date(float(MOMENT_MS)) == MOMENT
    assert sensor.nfc_date(None) is None
    assert sensor.nfc_date(0.0) is None


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ('[{"uuid":"a","demand":1},{"uuid":"b","demand":0}]', sensor.DemandSummary(1, 0, 2)),
        ("[]", sensor.DemandSummary(0, 0, 0)),
        ('{"demand":1}', None),
        ("junk", None),
        (3.0, None),
    ],
)
def test_demand_summary(raw: float | str, expected: sensor.DemandSummary | None) -> None:
    """The documented list counted by demand; anything else is no information (§5)."""
    assert sensor.demand_summary(raw) == expected
