"""The binary-sensor platform on the fake Miniserver (WP-B.13, ``docs/spec/entities/binary_sensor.md``).

Real ``hass``, the library's fake Miniserver, no mocked Home Assistant API: the
fixture house plus ``tests/fixtures/controls/B.13.json`` —

* "Front Door Contact" (fixture house) and "Attic Hatch": ``InfoOnlyDigital``
  blocks whose on/off texts name what they sense; "Cellar Status": one whose
  German texts and whose category "Sensors" name nothing;
* four ``SmokeAlarm`` blocks: "Basement Detector" (smoke only), "Kitchen
  Detector" (smoke and water, a ``jLocked`` state so a lock push can arrive before
  the first cause mask, and the four §2 alarm states that stay attributes),
  "Study Detector" (arc fault) and "Attic
  Detector" (no capability detail, no ``alarmCause`` state at all);
* "Hall Presence": a ``PresenceDetector``, which also carries ``activeSince`` and
  ``time`` states that build nothing here;
* "Air Handler": a ``Ventilation`` with a ``presence`` state; "Bath Extractor":
  one without it;
* "Garden Pump": a lockable ``Switch`` — lock state is an attribute of the
  control's own entities, never a binary sensor;
* "Windows" and "Central Monitor": two ``WindowMonitor`` blocks — the second
  re-reports the first one's contact and owns a contact of its own, one whose
  details carry no install place — plus "Garage Monitor": a monitor with no
  ``windowStates``.

Every state this platform reads starts **unserved**, so each sensor is unknown
until the Miniserver reports it (``binary_sensor.md`` §2). No command moves a
state here: the value is only what the Miniserver pushes.
"""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING, Final

import pytest
from aioloxone.controls.inputs import DigitalKind
from aioloxone.controls.security import SmokeCause
from aioloxone.structure import Structure, parse_structure
from custom_components.loxone_miniserver import binary_sensor
from custom_components.loxone_miniserver.const import (
    ATTR_DEVICE_TYPE_SUB,
    ATTR_LOCK_REASON,
    ATTR_LOCKED,
    ATTR_LOCKED_BY,
    DOMAIN,
)
from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.const import (
    ATTR_DEVICE_CLASS,
    ATTR_FRIENDLY_NAME,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    EntityCategory,
    Platform,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import snapshot_platform
from tests.conftest import initial_states
from tests.helpers import wait_until

if TYPE_CHECKING:
    from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
    from homeassistant.core import State
    from pytest_homeassistant.common import MockConfigEntry
    from syrupy.assertion import SnapshotAssertion
    from tests.conftest import FakeConfigFactory, Loxapp3With, SetupIntegration

P: Final = "00000000-0000-0000-"
#: The fixture house's ``InfoOnlyDigital``: ``details.text`` "Open" / "Closed".
FRONT_DOOR: Final = P + "0000000000004001"
FRONT_DOOR_ACTIVE: Final = P + "0000000000004002"
HATCH, HATCH_ACTIVE = P + "000000000000d601", P + "000000000000d602"
CELLAR, CELLAR_ACTIVE = P + "000000000000d611", P + "000000000000d612"
BASEMENT, BASEMENT_LEVEL, BASEMENT_CAUSE = P + "000000000000d621", P + "000000000000d622", P + "000000000000d623"
KITCHEN, KITCHEN_LEVEL, KITCHEN_CAUSE, KITCHEN_LOCKED = (
    P + "000000000000d631",
    P + "000000000000d632",
    P + "000000000000d633",
    P + "000000000000d634",
)
#: The alarm states of §2 that stay attributes of the main sensor.
KITCHEN_ACOUSTIC, KITCHEN_TEST, KITCHEN_SERVICE, KITCHEN_SIGNALS = (
    P + "000000000000d635",
    P + "000000000000d636",
    P + "000000000000d637",
    P + "000000000000d638",
)
STUDY, STUDY_LEVEL, STUDY_CAUSE = P + "000000000000d641", P + "000000000000d642", P + "000000000000d643"
ATTIC, ATTIC_LEVEL = P + "000000000000d651", P + "000000000000d652"
DETECTOR, DETECTOR_ACTIVE, DETECTOR_SINCE, DETECTOR_TIME = (
    P + "000000000000d661",
    P + "000000000000d662",
    P + "000000000000d663",
    P + "000000000000d664",
)
AIR, AIR_PRESENCE = P + "000000000000d671", P + "000000000000d672"
BATH: Final = P + "000000000000d681"
PUMP, PUMP_ACTIVE, PUMP_LOCK = P + "000000000000d691", P + "000000000000d692", P + "000000000000d699"
MONITOR, WINDOW_STATES = P + "000000000000d701", P + "000000000000d702"
#: The contacts of "Windows"; "Central Monitor" re-reports the first one and owns the third.
STUDY_WINDOW: Final = P + "000000000000d711"
BALCONY: Final = P + "000000000000d712"
ROOFLIGHT: Final = P + "000000000000d713"
CENTRAL, CENTRAL_STATES = P + "000000000000d721", P + "000000000000d722"
GARAGE_MONITOR, GARAGE_CONTACT = P + "000000000000d731", P + "000000000000d741"

#: Every state this platform reads: the fake does not serve it, so each sensor starts unknown.
READ_STATES: Final = frozenset(
    {
        FRONT_DOOR_ACTIVE,
        HATCH_ACTIVE,
        CELLAR_ACTIVE,
        BASEMENT_LEVEL,
        BASEMENT_CAUSE,
        KITCHEN_LEVEL,
        KITCHEN_CAUSE,
        KITCHEN_LOCKED,
        KITCHEN_ACOUSTIC,
        KITCHEN_TEST,
        KITCHEN_SERVICE,
        KITCHEN_SIGNALS,
        STUDY_LEVEL,
        STUDY_CAUSE,
        ATTIC_LEVEL,
        DETECTOR_ACTIVE,
        AIR_PRESENCE,
        WINDOW_STATES,
        CENTRAL_STATES,
    }
)

#: The window-contact bits of ``binary_sensor.md`` §4 [D SF17 p. 142].
CLOSED, TILTED, OPEN, LOCKED, UNLOCKED, OFFLINE = 1, 2, 4, 8, 16, 0

#: ``<unique id>`` → ``(entity id, device class)`` for the whole overlay house: the
#: frozen ids of ``storage-layout.md`` §3, nothing invented (``binary_sensor.md`` §1).
INVENTORY: Final = {
    FRONT_DOOR: ("binary_sensor.hallway_front_door_contact", BinarySensorDeviceClass.OPENING),
    HATCH: ("binary_sensor.living_room_attic_hatch", BinarySensorDeviceClass.DOOR),
    CELLAR: ("binary_sensor.living_room_cellar_status", None),
    BASEMENT: ("binary_sensor.living_room_basement_detector", BinarySensorDeviceClass.SMOKE),
    f"{BASEMENT}-cause_smoke": (
        "binary_sensor.living_room_basement_detector_smoke_cause",
        BinarySensorDeviceClass.SMOKE,
    ),
    KITCHEN: ("binary_sensor.living_room_kitchen_detector", BinarySensorDeviceClass.SMOKE),
    f"{KITCHEN}-cause_smoke": (
        "binary_sensor.living_room_kitchen_detector_smoke_cause",
        BinarySensorDeviceClass.SMOKE,
    ),
    f"{KITCHEN}-cause_water": (
        "binary_sensor.living_room_kitchen_detector_water_cause",
        BinarySensorDeviceClass.MOISTURE,
    ),
    STUDY: ("binary_sensor.living_room_study_detector", BinarySensorDeviceClass.PROBLEM),
    f"{STUDY}-cause_arc_fault": (
        "binary_sensor.living_room_study_detector_arc_fault_cause",
        BinarySensorDeviceClass.PROBLEM,
    ),
    ATTIC: ("binary_sensor.living_room_attic_detector", BinarySensorDeviceClass.SMOKE),
    DETECTOR: ("binary_sensor.hallway_hall_presence", BinarySensorDeviceClass.PRESENCE),
    AIR_PRESENCE: ("binary_sensor.living_room_air_handler_presence", BinarySensorDeviceClass.PRESENCE),
    f"{STUDY_WINDOW}-window": ("binary_sensor.study_window", BinarySensorDeviceClass.WINDOW),
    f"{BALCONY}-window": ("binary_sensor.balcony_door", BinarySensorDeviceClass.WINDOW),
    f"{ROOFLIGHT}-window": ("binary_sensor.roof_light", BinarySensorDeviceClass.WINDOW),
}

#: The frozen cause-sensor display names, spelled as the library's cause names (§3).
CAUSE_NAMES: Final = {
    SmokeCause.SMOKE: "Smoke cause",
    SmokeCause.WATER: "Water cause",
    SmokeCause.TEMPERATURE: "Temperature cause",
    SmokeCause.ARC_FAULT: "Arc fault cause",
}


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The fixture house plus the WP-B.13 overlay, this platform's read states unserved."""
    document = loxapp3_with("B.13")
    states = {uuid: value for uuid, value in initial_states(document).items() if uuid not in READ_STATES}
    return loxone_fake_config_factory(document, states=states)


@pytest.fixture
def structure(loxapp3_with: Loxapp3With) -> Structure:
    """The same house as the fake serves, parsed by the library for the pure §3 tests."""
    return parse_structure(json.dumps(loxapp3_with("B.13")).encode())


async def _set_up(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    platforms: list[Platform] | None = None,
) -> None:
    await setup_integration(hass, entry, platforms=platforms or [Platform.BINARY_SENSOR])


def _entity_id(hass: HomeAssistant, uid: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id("binary_sensor", DOMAIN, uid)
    assert entity_id is not None, uid
    return entity_id


def _state(hass: HomeAssistant, uid: str) -> State:
    state = hass.states.get(_entity_id(hass, uid))
    assert state is not None, uid
    return state


def _state_of(hass: HomeAssistant, entity_id: str) -> State:
    state = hass.states.get(entity_id)
    assert state is not None, entity_id
    return state


def _entity(hass: HomeAssistant, uid: str) -> binary_sensor.LoxoneBinarySensor:
    entity: binary_sensor.LoxoneBinarySensor | None = hass.data["binary_sensor"].get_entity(_entity_id(hass, uid))
    assert entity is not None, uid
    return entity


def _registered(hass: HomeAssistant, uid: str) -> er.RegistryEntry:
    entry = er.async_get(hass).async_get(_entity_id(hass, uid))
    assert entry is not None
    return entry


def _built(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, er.RegistryEntry]:
    """This entry's binary sensors by unique id (other platforms of the same entry excluded)."""
    return {
        item.unique_id: item
        for item in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
        if item.platform == DOMAIN and item.domain == "binary_sensor" and item.unique_id is not None
    }


def _device(hass: HomeAssistant, entry: MockConfigEntry, identifier: str) -> dr.DeviceEntry:
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, identifier), entry.entry_id)
    assert device is not None, identifier
    return device


async def _arrived(hass: HomeAssistant, uid: str, name: str, value: object) -> None:
    """Wait until one entity holds *value*: values arrive in order on one socket.

    Waiting on the entity's own reported values proves the push was handled
    without a second push moving something the test is watching.
    """
    entity = _entity(hass, uid)
    await wait_until(lambda: entity.values.get(name) == value)
    await hass.async_block_till_done()


async def _push(hass: HomeAssistant, harness: MiniserverHarness, uuid: str, value: float | str, uid: str) -> State:
    """Push one value and wait until the entity has written a state that differs from the one before."""
    before = _state(hass, uid)
    harness.push(uuid, value)
    await wait_until(lambda: _state(hass, uid).state != before.state)
    return _state(hass, uid)


async def _push_report(hass: HomeAssistant, harness: MiniserverHarness, *codes: int) -> None:
    """Push one ``windowStates`` report and wait until the contact sensor has read it."""
    report = ",".join(str(code) for code in codes)
    harness.push(WINDOW_STATES, report)
    await _arrived(hass, f"{STUDY_WINDOW}-window", "windowStates", report)


async def _push_central_report(hass: HomeAssistant, harness: MiniserverHarness, *codes: int) -> None:
    """The same for the second monitor, which reports one contact of its own."""
    report = ",".join(str(code) for code in codes)
    harness.push(CENTRAL_STATES, report)
    await _arrived(hass, f"{ROOFLIGHT}-window", "windowStates", report)


async def _enable(hass: HomeAssistant, entry: MockConfigEntry, *uids: str) -> None:
    """Enable disabled-by-default sensors and reload so they are added."""
    registry = er.async_get(hass)
    for uid in uids:
        registry.async_update_entity(_entity_id(hass, uid), disabled_by=None)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()


def _lock_id(hass: HomeAssistant, uid: str) -> str | None:
    """The id of a contact's lock sensor, whether or not it exists yet."""
    return er.async_get(hass).async_get_entity_id("binary_sensor", DOMAIN, f"{uid}-lock")


# ------------------------------------------------------- §1 the inventory, frozen ids


async def test_the_inventory_is_exactly_the_planned_binary_sensors(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """Every row of ``binary_sensor.md`` §1 and nothing else (§4, ``storage-layout.md`` §3).

    The ventilation sensor carries the ``presence`` **state** uuid, the two
    contact sensors carry their **contact** uuid while the reporting monitor only
    appears as an attribute, a contact two monitors report is built once, a
    monitor without ``windowStates`` builds nothing, and the ``Switch``, the
    detector's extra states and the ventilation's other states build nothing.
    """
    await _set_up(hass, mock_config_entry, setup_integration)

    built = _built(hass, mock_config_entry)
    assert set(built) == set(INVENTORY)
    assert {uid: (item.entity_id, item.device_class or item.original_device_class) for uid, item in built.items()} == {
        uid: (entity_id, device_class) for uid, (entity_id, device_class) in INVENTORY.items()
    }
    # the cause sensors are the only ones off by default
    assert {uid for uid, item in built.items() if item.disabled_by is not None} == {
        f"{BASEMENT}-cause_smoke",
        f"{KITCHEN}-cause_smoke",
        f"{KITCHEN}-cause_water",
        f"{STUDY}-cause_arc_fault",
    }
    assert not [uid for uid in built if CENTRAL in uid or BATH in uid or PUMP in uid or GARAGE_CONTACT in uid]


async def test_the_contact_entity_rides_the_contacts_own_device(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Keyed on the contact, named after it, modelled as the monitor's type (§4)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    device = _device(hass, mock_config_entry, STUDY_WINDOW)
    assert (device.name, device.model) == ("Study Window", "WindowMonitor")
    assert device.identifiers == {(DOMAIN, STUDY_WINDOW)}
    assert device.area_id is None  # the contact's room is a uuid in the monitor's details, not a placed control
    assert _registered(hass, f"{STUDY_WINDOW}-window").device_id == device.id
    # the monitor that reports the contact is an attribute, not part of the identity
    assert _state(hass, f"{STUDY_WINDOW}-window").attributes["monitor"] == "Windows"
    # a contact only the second monitor reports rides its own device and its own report
    await _push_central_report(hass, loxone_harness, CLOSED, TILTED)
    roof = _state(hass, f"{ROOFLIGHT}-window")
    assert roof.state == STATE_ON
    assert roof.attributes["monitor"] == "Central Monitor"
    assert roof.attributes["raw_state"] == TILTED
    assert "install_place" not in roof.attributes, "the installer left that contact's place empty"
    assert _device(hass, mock_config_entry, ROOFLIGHT).name == "Roof Light"
    # and the contact two monitors report still belongs to the first one
    assert _state(hass, f"{STUDY_WINDOW}-window").attributes["monitor"] == "Windows"


#: Each binary sensor's frozen legacy label and its refinement (§9).
DEVICE_TYPE_LABELS: Final = [
    (FRONT_DOOR, "digital_sensor", "InfoOnlyDigital"),
    (HATCH, "digital_sensor", "InfoOnlyDigital"),
    (DETECTOR, "digital_sensor", "presence"),
    (BASEMENT, "digital_sensor", "smoke"),
    (f"{BASEMENT}-cause_smoke", "digital_sensor", "smoke"),
    (AIR_PRESENCE, "Ventilation", None),
    (f"{STUDY_WINDOW}-window", "WindowMonitor", None),
]


@pytest.mark.parametrize(("uid", "device_type", "sub"), DEVICE_TYPE_LABELS)
async def test_the_device_type_refinement_rides_every_state(  # noqa: PLR0913 - the entity, its label and its refinement
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    uid: str,
    device_type: str,
    sub: str | None,
) -> None:
    """The real kind is in ``device_type_sub`` on a plain entry; the legacy label is compat-only (D-4)."""
    del device_type  # the compat test below asserts the label
    await _set_up(hass, mock_config_entry, setup_integration)
    if "-cause_" in uid:
        await _enable(hass, mock_config_entry, uid)

    attributes = _state(hass, uid).attributes
    assert "device_type" not in attributes
    assert attributes.get("device_type_sub") == sub
    # naming material, so on the state but out of the recorder (``foundation.md`` §8)
    assert ATTR_DEVICE_TYPE_SUB in _entity(hass, uid)._unrecorded_attributes  # noqa: SLF001 - the exclusion set is the contract


# ------------------------------------------------------------- §2 the shared on/off decoder


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (1.0, STATE_ON),
        ("1", STATE_ON),
        ("on", STATE_ON),
        (2.0, STATE_ON),
        (0.0, STATE_OFF),
        ("0", STATE_OFF),
        ("0.0", STATE_OFF),
        (-1.0, STATE_OFF),
        ("off", STATE_OFF),
    ],
)
async def test_a_digital_value_is_read_by_the_shared_decoder(  # noqa: PLR0913 - the value under test and its result
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    value: float | str,
    expected: str,
) -> None:
    """The library's ``digital_value_is_on`` decides, so the text ``"0"`` is off, not on (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert _state(hass, FRONT_DOOR).state == STATE_UNKNOWN, "must start unknown, never off"
    assert (await _push(hass, loxone_harness, FRONT_DOOR_ACTIVE, value, FRONT_DOOR)).state == expected


@pytest.mark.parametrize("value", ["", "not a value"])
async def test_a_value_that_carries_no_information_keeps_the_previous_decision(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    value: str,
) -> None:
    """An unreadable value is not "off": the sensor keeps what it last knew (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, FRONT_DOOR_ACTIVE, 1.0, FRONT_DOOR)

    loxone_harness.push(FRONT_DOOR_ACTIVE, value)
    await _arrived(hass, FRONT_DOOR, "active", value)

    assert _state(hass, FRONT_DOOR).state == STATE_ON


async def test_nothing_reported_yet_means_unknown_everywhere(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """No value for any of them, cause sensors included: unknown, never a guessed off (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _enable(hass, mock_config_entry, f"{KITCHEN}-cause_smoke", f"{KITCHEN}-cause_water")

    states = {
        item.entity_id: _state(hass, item.unique_id or "").state
        for item in _built(hass, mock_config_entry).values()
        if item.disabled_by is None
    }
    assert set(states.values()) == {STATE_UNKNOWN}


# ----------------------------------------------------------- §3 the class of a digital status


@pytest.mark.parametrize(
    ("uid", "expected"),
    [
        (FRONT_DOOR, BinarySensorDeviceClass.OPENING),  # "Open" / "Closed"
        (HATCH, BinarySensorDeviceClass.DOOR),  # "Door open": the more specific row wins
        (CELLAR, None),  # "Feucht" / "Trocken" and category "Sensors": nothing
    ],
)
def test_the_on_off_texts_or_the_category_name_the_class(structure: Structure, uid: str, expected: str | None) -> None:
    """The library infers the kind from the block's own words; this only puts it in HA's words (§3, **F#16**)."""
    assert binary_sensor.inferred_device_class(structure.all_controls[uid]) is expected


def test_every_digital_kind_the_library_can_infer_has_a_class() -> None:
    """A new ``DigitalKind`` without a row here would silently lose its class (§3)."""
    table: dict[DigitalKind, BinarySensorDeviceClass] = binary_sensor._DEVICE_CLASS_BY_KIND  # noqa: SLF001
    assert set(table) == set(DigitalKind)
    assert all(isinstance(item.value, str) for item in table.values())


async def test_an_unclassified_status_is_still_a_working_sensor(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """No device class is a display gap, not a broken sensor: it reports what it is told (§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert ATTR_DEVICE_CLASS not in _state(hass, CELLAR).attributes  # the observable contract (minor m5)
    assert (await _push(hass, loxone_harness, CELLAR_ACTIVE, 1.0, CELLAR)).state == STATE_ON


# --------------------------------------------------------------- §3 the smoke detector


@pytest.mark.parametrize(
    ("uid", "causes", "expected"),
    [
        (BASEMENT, frozenset({SmokeCause.SMOKE}), BinarySensorDeviceClass.SMOKE),
        (KITCHEN, frozenset({SmokeCause.SMOKE, SmokeCause.WATER}), BinarySensorDeviceClass.SMOKE),
        (STUDY, frozenset({SmokeCause.ARC_FAULT}), BinarySensorDeviceClass.PROBLEM),
        (ATTIC, frozenset(), BinarySensorDeviceClass.SMOKE),
    ],
)
def test_the_causes_a_detector_can_report_name_its_class(
    structure: Structure, uid: str, causes: frozenset[SmokeCause], expected: str
) -> None:
    """One cause names what the block senses; several or none keep the family's own class (§3).

    The last row of the §3 table is the integrator ruling of 2026-11-15: a block
    that reports several causes, or whose detail cannot be read, is shown as
    `smoke`, the class the legacy install already carries for this entity
    (``storage-layout.md`` §3a), not as `safety`.
    """
    control = structure.all_controls[uid]
    assert binary_sensor.reported_causes(control) == causes
    assert binary_sensor.smoke_device_class(control) is expected


@pytest.mark.parametrize(
    ("level", "expected"),
    [
        (0.0, STATE_OFF),
        (1.0, STATE_ON),  # 1 is the pre-alarm: still on (§2)
        (2.0, STATE_ON),
    ],
)
async def test_the_detector_follows_its_level(  # noqa: PLR0913 - the level under test and its result
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    level: float,
    expected: str,
) -> None:
    """The level decides; the main sensor keeps the device's own name (§2, §7)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    state = await _push(hass, loxone_harness, BASEMENT_LEVEL, level, BASEMENT)
    assert state.state == expected
    assert state.attributes[ATTR_FRIENDLY_NAME] == "Basement Detector"


async def test_the_cause_attribute_appears_with_the_bitmask(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """No mask, no attribute; a mask that cannot be read claims no cause; a readable one lists the causes (§3, §5)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, BASEMENT_LEVEL, 2.0, BASEMENT)

    assert "alarm_cause" not in _state(hass, BASEMENT).attributes
    loxone_harness.push(BASEMENT_CAUSE, 1.0)
    await _arrived(hass, BASEMENT, "alarmCause", 1.0)
    assert _state(hass, BASEMENT).attributes["alarm_cause"] == ["smoke"]

    loxone_harness.push(BASEMENT_CAUSE, "not a mask")
    await _arrived(hass, BASEMENT, "alarmCause", "not a mask")
    assert _state(hass, BASEMENT).attributes["alarm_cause"] == []

    loxone_harness.push(BASEMENT_CAUSE, 3.0)
    await _arrived(hass, BASEMENT, "alarmCause", 3.0)
    assert _state(hass, BASEMENT).attributes["alarm_cause"] == ["smoke", "water"]


@pytest.mark.parametrize(
    ("uid", "causes"),
    [
        (BASEMENT, [SmokeCause.SMOKE]),
        (KITCHEN, [SmokeCause.SMOKE, SmokeCause.WATER]),
        (STUDY, [SmokeCause.ARC_FAULT]),
        (ATTIC, []),  # no capability detail: no cause card at all
    ],
)
async def test_there_is_one_cause_sensor_per_reported_cause_and_they_are_off_by_default(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    uid: str,
    causes: list[SmokeCause],
) -> None:
    """``<uuidAction>-cause_<name>``, diagnostic and disabled: a water-only block grows no smoke card (§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    built = [item for item in _built(hass, mock_config_entry) if item.startswith(f"{uid}-cause_")]
    assert built == [f"{uid}-cause_{cause.value}" for cause in causes]
    for cause in causes:
        registered = _registered(hass, f"{uid}-cause_{cause.value}")
        assert registered.entity_category is EntityCategory.DIAGNOSTIC
        assert registered.disabled_by is er.RegistryEntryDisabler.INTEGRATION
        assert registered.original_name == CAUSE_NAMES[cause]


async def test_a_cause_sensor_follows_its_bit(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The mask decides each cause sensor on its own; an unreadable mask claims no cause (§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _enable(hass, mock_config_entry, f"{KITCHEN}-cause_smoke", f"{KITCHEN}-cause_water")
    smoke, water = f"{KITCHEN}-cause_smoke", f"{KITCHEN}-cause_water"
    assert (_state(hass, smoke).state, _state(hass, water).state) == (STATE_UNKNOWN, STATE_UNKNOWN)

    for mask, expected in (
        (1.0, (STATE_ON, STATE_OFF)),
        (2.0, (STATE_OFF, STATE_ON)),
        (3.0, (STATE_ON, STATE_ON)),
        (0.0, (STATE_OFF, STATE_OFF)),
    ):
        loxone_harness.push(KITCHEN_CAUSE, mask)
        await _arrived(hass, KITCHEN, "alarmCause", mask)
        assert (_state(hass, smoke).state, _state(hass, water).state) == expected, mask


async def test_a_lock_push_before_the_first_mask_leaves_the_cause_unknown(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A value that is not the mask decides nothing: ``jLocked`` first, the mask later (§3).

    Every entity of a control also follows that control's ``jLocked``
    (``foundation.md`` §5), so a cause sensor is asked to decide before any mask
    has arrived. It stays unknown, the lock attributes still reach its state, and
    no subscriber raises.
    """
    caplog.set_level(logging.DEBUG)
    await _set_up(hass, mock_config_entry, setup_integration)
    await _enable(hass, mock_config_entry, f"{KITCHEN}-cause_smoke", f"{KITCHEN}-cause_water")
    smoke, water = f"{KITCHEN}-cause_smoke", f"{KITCHEN}-cause_water"
    assert (_state(hass, smoke).state, _state(hass, water).state) == (STATE_UNKNOWN, STATE_UNKNOWN)

    def lock_shown() -> bool:
        return _state(hass, smoke).attributes.get(ATTR_LOCKED) is True

    loxone_harness.push(KITCHEN_LOCKED, '{"locked":1,"reason":"Installer"}')
    await wait_until(lock_shown)
    await hass.async_block_till_done()

    # the lock is an attribute of every entity of the control, the cause sensors included
    assert _state(hass, water).attributes[ATTR_LOCKED] is True
    assert _state(hass, smoke).attributes[ATTR_LOCKED_BY] == "visualisation"
    assert _state(hass, smoke).attributes[ATTR_LOCK_REASON] == "Installer"
    assert (_state(hass, smoke).state, _state(hass, water).state) == (STATE_UNKNOWN, STATE_UNKNOWN)
    assert not [record for record in caplog.records if "subscriber callback raised" in record.getMessage()], (
        "a value that is not the mask must not raise in a subscriber"
    )
    # the mask still decides once it arrives
    loxone_harness.push(KITCHEN_CAUSE, 1.0)
    await _arrived(hass, KITCHEN, "alarmCause", 1.0)
    assert (_state(hass, smoke).state, _state(hass, water).state) == (STATE_ON, STATE_OFF)


async def test_the_detectors_own_alarm_states_stay_attributes(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Pre-alarm and main alarm apart, acoustic, test, service mode and signals off: attributes, never entities (§2).

    ``level`` and ``timeServiceMode`` carry the number as reported — 1 is the
    pre-alarm, 2 the main alarm, 99999 in ``timeServiceMode`` is "infinite" and
    not a duration to format — because the library owns those decoders and has
    none yet. The digital three go through the shared decoder, so ``"0"`` is off.
    """
    await _set_up(hass, mock_config_entry, setup_integration)
    assert "level" not in _state(hass, KITCHEN).attributes

    loxone_harness.push(KITCHEN_LEVEL, 1.0)
    await _arrived(hass, KITCHEN, "level", 1.0)
    assert (_state(hass, KITCHEN).state, _state(hass, KITCHEN).attributes["level"]) == (STATE_ON, 1.0)

    loxone_harness.push(KITCHEN_LEVEL, 2.0)
    await _arrived(hass, KITCHEN, "level", 2.0)
    assert (_state(hass, KITCHEN).state, _state(hass, KITCHEN).attributes["level"]) == (
        STATE_ON,
        2.0,
    ), "the main alarm reads on too, and the attribute says which one it is"

    for name, uuid, value, expected in (
        ("acousticAlarm", KITCHEN_ACOUSTIC, 1.0, True),
        ("testAlarm", KITCHEN_TEST, "1", True),
        ("areAlarmSignalsOff", KITCHEN_SIGNALS, 1.0, True),
        ("timeServiceMode", KITCHEN_SERVICE, 99999.0, 99999.0),
    ):
        loxone_harness.push(uuid, value)
        await _arrived(hass, KITCHEN, name, value)
        assert _state(hass, KITCHEN).attributes[name] == expected, name

    loxone_harness.push(KITCHEN_ACOUSTIC, "0")
    await _arrived(hass, KITCHEN, "acousticAlarm", "0")
    assert _state(hass, KITCHEN).attributes["acousticAlarm"] is False, '"0" is off, not on'

    loxone_harness.push(KITCHEN_TEST, "not a value")
    await _arrived(hass, KITCHEN, "testAlarm", "not a value")
    assert "testAlarm" not in _state(hass, KITCHEN).attributes, "no information is absent, not off"

    # none of these states is an entity of its own (§2)
    assert sorted(_built(hass, mock_config_entry)) == sorted(INVENTORY)


async def test_a_short_contact_report_is_logged_once_per_monitor(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A report with fewer values than the monitor has contacts is said once per monitor (§4).

    Three short reports from each of the two monitors: a house with ten windows on
    one monitor must not write ten lines every time one of them moves.
    """
    caplog.set_level(logging.WARNING)
    await _set_up(hass, mock_config_entry, setup_integration)

    for code in (OPEN, CLOSED, OPEN):
        await _push_report(hass, loxone_harness, code)  # one value for the monitor's two contacts
        await _push_central_report(hass, loxone_harness, CLOSED)  # the second monitor runs short too

    def lines_for(monitor_uuid: str) -> list[str]:
        return [record.getMessage() for record in caplog.records if monitor_uuid in record.getMessage()]

    assert len(lines_for(MONITOR)) == 1, "once per monitor, not once per contact per update"
    assert len(lines_for(CENTRAL)) == 1, "each monitor says it for itself"
    assert _state(hass, f"{BALCONY}-window").state == STATE_UNAVAILABLE, "the contact left out is unavailable"


async def test_the_cause_attribute_carries_the_library_names_not_labels(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The list holds the library's cause names, because Home Assistant cannot translate a list item (§3, §5).

    Attribute values are looked up as one value (`…state_attributes.<attribute>
    .state.<value>`) and a value that is neither a string nor an Enum comes back
    unchanged, so what is written here is what any language shows. `arc_fault`
    keeps its underscore, exactly as the unique id does. LC-B.13-3 asks whether one
    translated value would be the better shape.
    """
    await _set_up(hass, mock_config_entry, setup_integration)

    for mask, expected in (
        (1.0, ["smoke"]),
        (8.0, ["arc_fault"]),
        (15.0, ["smoke", "water", "temperature", "arc_fault"]),
    ):
        loxone_harness.push(BASEMENT_CAUSE, mask)
        await _arrived(hass, BASEMENT, "alarmCause", mask)
        assert _state(hass, BASEMENT).attributes["alarm_cause"] == expected, mask


# --------------------------------------------------------- §1 the presence detector


async def test_the_presence_detector_stays_presence(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Class ``presence``, never ``occupancy``; the detector's other states build nothing (§1, §2)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert _state(hass, DETECTOR).attributes[ATTR_DEVICE_CLASS] == BinarySensorDeviceClass.PRESENCE
    assert _state(hass, DETECTOR).attributes[ATTR_FRIENDLY_NAME] == "Hall Presence"
    assert (await _push(hass, loxone_harness, DETECTOR_ACTIVE, 1.0, DETECTOR)).state == STATE_ON
    assert (await _push(hass, loxone_harness, DETECTOR_ACTIVE, 0.0, DETECTOR)).state == STATE_OFF
    registry = er.async_get(hass)
    for uid in (DETECTOR_SINCE, DETECTOR_TIME, f"{DETECTOR}-time"):
        assert registry.async_get_entity_id("binary_sensor", DOMAIN, uid) is None


# ------------------------------------------------------- §1 the ventilation presence


async def test_the_ventilation_presence_is_the_presence_state_uuid(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The id is the block's ``presence`` **state** uuid with no suffix, next to the fan entity (§1)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert _registered(hass, AIR_PRESENCE).original_name == "Presence"
    assert _state(hass, AIR_PRESENCE).attributes[ATTR_DEVICE_CLASS] == BinarySensorDeviceClass.PRESENCE
    assert (await _push(hass, loxone_harness, AIR_PRESENCE, 1.0, AIR_PRESENCE)).state == STATE_ON
    assert (await _push(hass, loxone_harness, AIR_PRESENCE, 0.0, AIR_PRESENCE)).state == STATE_OFF


async def test_a_ventilation_without_a_presence_state_builds_nothing(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """No ``presence`` state to key an id on, so no sensor — never an invented one (§1)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert [uid for uid in _built(hass, mock_config_entry) if BATH in uid] == []


# ------------------------------------------------------------------ §4 the contacts


async def test_a_contact_is_on_when_tilted_or_open(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Bit 1 is off, bits 2 and 4 are on; each contact follows its own field (§4)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    window, door = f"{STUDY_WINDOW}-window", f"{BALCONY}-window"

    for code, expected in ((CLOSED, STATE_OFF), (TILTED, STATE_ON), (OPEN, STATE_ON)):
        await _push_report(hass, loxone_harness, code, CLOSED)
        assert (_state(hass, window).state, _state(hass, door).state) == (expected, STATE_OFF), code
        assert _state(hass, window).attributes["raw_state"] == code
        assert _state(hass, window).attributes["install_place"] == "Study"

    await _push_report(hass, loxone_harness, CLOSED, OPEN)
    assert (_state(hass, window).state, _state(hass, door).state) == (STATE_OFF, STATE_ON)
    assert _state(hass, door).attributes["install_place"] == "Balcony"


async def test_a_contact_the_monitor_does_not_report_is_unavailable(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Bit 0 is "sensor offline" and a short report has no entry: unavailable, never off (§4)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    window, door = f"{STUDY_WINDOW}-window", f"{BALCONY}-window"
    await _push_report(hass, loxone_harness, OPEN, OPEN)

    await _push_report(hass, loxone_harness, OFFLINE, OPEN)
    assert _state(hass, window).state == STATE_UNAVAILABLE
    assert _state(hass, door).state == STATE_ON

    await _push_report(hass, loxone_harness, OPEN)
    assert _state(hass, window).state == STATE_ON
    assert _state(hass, door).state == STATE_UNAVAILABLE


async def test_the_lock_sensor_appears_only_with_a_lock_bit(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """No lock bit, no lock sensor; the first report that carries lock information builds it (§4)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    window = f"{STUDY_WINDOW}-window"
    assert _lock_id(hass, STUDY_WINDOW) is None

    await _push_report(hass, loxone_harness, CLOSED, CLOSED)
    assert _lock_id(hass, STUDY_WINDOW) is None, "a position-only report must not build a lock sensor"

    await _push_report(hass, loxone_harness, LOCKED, CLOSED)
    lock = _lock_id(hass, STUDY_WINDOW)
    assert lock is not None, "a lock bit must build the contact's lock sensor"
    registered = er.async_get(hass).async_get(lock)
    assert registered is not None
    assert registered.original_name == "Lock"
    assert (_state_of(hass, lock).state, _state(hass, window).state) == (STATE_OFF, STATE_OFF)

    await _push_report(hass, loxone_harness, UNLOCKED, CLOSED)
    assert _state_of(hass, lock).state == STATE_ON  # on means unlocked
    assert _state(hass, f"{STUDY_WINDOW}-lock").attributes[ATTR_DEVICE_CLASS] == BinarySensorDeviceClass.LOCK
    # the contact that never reported a lock bit still has no lock sensor
    assert _lock_id(hass, BALCONY) is None


async def test_several_lock_reports_build_one_lock_sensor(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The contact that proves the lock input asks for it once, whoever reports it (§4)."""
    caplog.set_level(logging.DEBUG)
    await _set_up(hass, mock_config_entry, setup_integration)

    for code in (LOCKED, UNLOCKED, LOCKED | CLOSED, UNLOCKED | OPEN, LOCKED | TILTED):
        await _push_report(hass, loxone_harness, code, CLOSED)
    await hass.async_block_till_done()

    assert _state(hass, f"{STUDY_WINDOW}-lock").state == STATE_ON, "the last report is tilted: §4 reads unlocked"
    assert len([item for item in _built(hass, mock_config_entry) if item.endswith("-lock")]) == 1
    assert not [record for record in caplog.records if record.levelno >= logging.ERROR]


async def test_a_contact_that_opens_reads_unlocked_even_after_a_locked_one(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """An open or tilted contact cannot be locked (§4): the position alone decides the lock sensor.

    The reporter's sequence `8 → 16 → 4 → 16 → 8` (`F#24`, open) is not the only
    one a house can send: a bare `4` or `2` carries no lock bit at all, and
    keeping the older locked reading would say a window is shut and locked while
    the contact beside it reports open.
    """
    await _set_up(hass, mock_config_entry, setup_integration)
    lock = f"{STUDY_WINDOW}-lock"

    await _push_report(hass, loxone_harness, LOCKED | CLOSED, CLOSED)
    assert _state(hass, lock).state == STATE_OFF

    await _push_report(hass, loxone_harness, OPEN, CLOSED)
    assert _state(hass, lock).state == STATE_ON, "open: it cannot be locked"

    await _push_report(hass, loxone_harness, LOCKED | CLOSED, CLOSED)
    assert _state(hass, lock).state == STATE_OFF, "shut and locked again"

    await _push_report(hass, loxone_harness, TILTED, CLOSED)
    assert _state(hass, lock).state == STATE_ON, "tilted: it cannot be locked either"


async def test_a_lock_sensor_the_report_leaves_out_is_unavailable(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """A report shorter than the contact list says nothing about the contact it dropped (§4).

    Not even the position rule applies to a contact that is not in the report:
    that sensor is unavailable, it does not fall through to "unlocked".
    """
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push_report(hass, loxone_harness, CLOSED, LOCKED)
    lock = _lock_id(hass, BALCONY)
    assert lock is not None, "the second contact proved its lock input"
    assert _state_of(hass, lock).state == STATE_OFF

    await _push_report(hass, loxone_harness, OPEN)
    assert _state_of(hass, lock).state == STATE_UNAVAILABLE


async def test_a_lock_sensor_the_registry_already_holds_is_built_again(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    entity_registry: er.EntityRegistry,
) -> None:
    """A takeover left the frozen ``-lock`` id behind: it is rebuilt before any lock bit arrives (§4)."""
    entity_registry.async_get_or_create(
        "binary_sensor", DOMAIN, f"{STUDY_WINDOW}-lock", suggested_object_id="study_window_lock"
    )

    await _set_up(hass, mock_config_entry, setup_integration)

    assert _state(hass, f"{STUDY_WINDOW}-lock").attributes[ATTR_DEVICE_CLASS] == BinarySensorDeviceClass.LOCK
    assert _state(hass, f"{STUDY_WINDOW}-lock").state == STATE_UNKNOWN


async def test_the_lock_sensor_a_takeover_left_is_not_built_twice(  # noqa: PLR0913 - the fake, the registry left behind and the log
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    entity_registry: er.EntityRegistry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The id a takeover left is rebuilt, and the first lock bit adds no second one (§4)."""
    caplog.set_level(logging.DEBUG)
    entity_registry.async_get_or_create(
        "binary_sensor", DOMAIN, f"{STUDY_WINDOW}-lock", suggested_object_id="study_window_lock"
    )
    await _set_up(hass, mock_config_entry, setup_integration)

    await _push_report(hass, loxone_harness, UNLOCKED, CLOSED)

    lock = _lock_id(hass, STUDY_WINDOW)
    assert lock is not None
    assert _state_of(hass, lock).state == STATE_ON
    assert len([item for item in _built(hass, mock_config_entry) if item.endswith("-lock")]) == 1
    assert not [record for record in caplog.records if record.levelno >= logging.ERROR]


# ---------------------------------------------------- §5 the lock of a lockable control


async def test_a_lockable_control_never_grows_a_locked_sensor(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The lock fact is an attribute of the control's own entities — there is no ``-locked`` sensor (§5)."""
    await _set_up(hass, mock_config_entry, setup_integration, platforms=[Platform.BINARY_SENSOR, Platform.SWITCH])
    registry = er.async_get(hass)
    assert registry.async_get_entity_id("binary_sensor", DOMAIN, f"{PUMP}-locked") is None
    switch = registry.async_get_entity_id("switch", DOMAIN, PUMP)
    assert switch is not None

    def lock_shown() -> bool:
        state = hass.states.get(switch)
        return state is not None and ATTR_LOCKED_BY in state.attributes

    loxone_harness.push(PUMP_LOCK, '{"locked":1,"reason":"Installer"}')
    await wait_until(lock_shown)

    state = hass.states.get(switch)
    assert state is not None
    assert (state.attributes[ATTR_LOCKED], state.attributes[ATTR_LOCKED_BY]) == (True, "visualisation")
    assert state.attributes[ATTR_LOCK_REASON] == "Installer"
    assert _state(hass, f"{STUDY_WINDOW}-window").state == STATE_UNKNOWN
    assert sorted(_built(hass, mock_config_entry)) == sorted(INVENTORY)


# ------------------------------------------------------------------------ the whole picture


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_the_binary_sensor_platform(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    snapshot: SnapshotAssertion,
) -> None:
    """Registry entry and state of every binary sensor of the house plus the WP-B.13 overlay.

    Every entity is shown enabled here (the fixture's point); the off-by-default
    state of the cause sensors is pinned by
    :func:`test_there_is_one_cause_sensor_per_reported_cause_and_they_are_off_by_default`
    and by the parity oracle.
    """
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, HATCH_ACTIVE, 1.0, HATCH)
    await _push(hass, loxone_harness, BASEMENT_LEVEL, 2.0, BASEMENT)
    loxone_harness.push(BASEMENT_CAUSE, 1.0)
    await _arrived(hass, BASEMENT, "alarmCause", 1.0)
    await _push(hass, loxone_harness, DETECTOR_ACTIVE, 1.0, DETECTOR)
    await _push(hass, loxone_harness, AIR_PRESENCE, 0.0, AIR_PRESENCE)
    await _push_report(hass, loxone_harness, LOCKED | OPEN, TILTED)

    await snapshot_platform(hass, er.async_get(hass), snapshot, mock_config_entry.entry_id)


@pytest.mark.parametrize(("uid", "device_type", "sub"), DEVICE_TYPE_LABELS)
async def test_the_device_type_keeps_the_frozen_legacy_label_on_a_compat_entry(  # noqa: PLR0913 - the entity, its label and its refinement
    hass: HomeAssistant,
    legacy_compat_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    uid: str,
    device_type: str,
    sub: str | None,
) -> None:
    """The legacy label stays in ``device_type``, the real kind in ``device_type_sub`` (§9).

    Audit P.2 7c: the static attributes are only on the states of a taken-over
    entry with *Legacy compatibility* on (owner decision D-4), so this one
    assertion runs there while the behaviour test above runs on a plain entry.
    """
    await _set_up(hass, legacy_compat_entry, setup_integration)
    if "-cause_" in uid:
        await _enable(hass, legacy_compat_entry, uid)

    attributes = _state(hass, uid).attributes
    assert attributes["device_type"] == device_type
    assert attributes.get("device_type_sub") == sub
