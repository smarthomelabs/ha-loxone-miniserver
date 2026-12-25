"""The light platform on the fake Miniserver (WP-B.6, ``docs/spec/entities/light.md``).

Real ``hass``, real ``light`` service calls with ``blocking=True``, the library's
fake: the fixture house plus ``tests/fixtures/controls/B.6.json``:

* "Kitchen" (Living Room): a ``LightControllerV2`` with a master dimmer (AI5) and
  a master colour (AI6), and circuits Downlight (Dimmer), Island (Switch), Colour
  (Rgb picker, 2200-6000 K), Pantry (EIBDimmer), White (TunableWhite, 2700-5000 K)
  and Legacy (a picker whose ``pickerType`` is the integer 0);
* "Hall Lights" (Hallway): a controller **without** a master, a dimmer and a switch circuit;
* "Study" (Living Room): a controller with a master and one switch circuit that
  reports no level stream at all;
* "Stairs": a ``LightsceneRGB``; "Porch Dimmer": lockable; "Cellar Dimmer": read-only
  (``restrictions`` bit 1); "Front Door": an intercom with a ``Switch`` sub-control.

Every value is synthetic. A command never moves a state here unless a test
teaches the fake an echo (``harness.echo``): the state is what the Miniserver
reports (``light.md`` §9).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

import pytest
from aioloxone.controls.lighting import HsvColor, TempColor
from aioloxone.testing import Fault
from custom_components.loxone_miniserver import light, registry
from custom_components.loxone_miniserver.const import (
    CONF_CREATE_AREAS,
    CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS,
    DOMAIN,
)
from custom_components.loxone_miniserver.options_flow import OPTION_DEFAULTS
from custom_components.loxone_miniserver.platform_setup import Unplanned, device_controls
from homeassistant.components.light import ColorMode, LightEntityFeature
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNKNOWN, Platform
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
KITCHEN: Final = P + "c001"
KITCHEN_MOODS: Final = P + "c002"
KITCHEN_MOOD_LIST: Final = P + "c003"
DOWNLIGHT: Final = KITCHEN + "/AI1"
DOWNLIGHT_POSITION, DOWNLIGHT_MIN, DOWNLIGHT_MAX = P + "c011", P + "c012", P + "c013"
ISLAND: Final = KITCHEN + "/AI2"
ISLAND_ACTIVE: Final = P + "c021"
COLOUR: Final = KITCHEN + "/AI3"
COLOUR_COLOR: Final = P + "c031"
PANTRY: Final = KITCHEN + "/AI4"
MASTER: Final = KITCHEN + "/AI5"
MASTER_COLOUR: Final = KITCHEN + "/AI6"
WHITE: Final = KITCHEN + "/AI7"
WHITE_COLOR: Final = P + "c071"
LEGACY: Final = KITCHEN + "/AI8"
HALL: Final = P + "c101"
HALL_MOODS, HALL_MOOD_LIST = P + "c102", P + "c103"
HALL_SPOTS_POSITION: Final = P + "c111"
HALL_STRIP_ACTIVE: Final = P + "c121"
STUDY: Final = P + "c601"
STUDY_MOODS, STUDY_MOOD_LIST = P + "c602", P + "c603"
STUDY_MASTER: Final = STUDY + "/AI1"
STUDY_MASTER_POSITION: Final = P + "c611"
STAIRS: Final = P + "c201"
STAIRS_SCENE, STAIRS_COLOR = P + "c202", P + "c203"
PORCH: Final = P + "c301"
PORCH_LOCK: Final = P + "c309"
CELLAR: Final = P + "c401"
FRONT_DOOR: Final = P + "c501"
FRONT_DOOR_LIGHT: Final = FRONT_DOOR + "/AI1"
#: The standalone dimmer of the fixture house.
LIVING_DIMMER: Final = "00000000-0000-0000-0000000000002001"
LIVING_DIMMER_POSITION: Final = "00000000-0000-0000-0000000000002002"

#: A project mood list: the off mood, a mood, the all-on mood and the field-known off token.
MOODS: Final = '[{"id":0,"name":"Off"},{"id":3,"name":"Cosy"},{"id":777,"name":"Bright"},{"id":778,"name":"All off"}]'
CIRCUITS_ON: Final = {CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS: True}
CIRCUITS_OFF: Final = {CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS: False}
#: Every circuit light of the overlay (masters excluded).
CIRCUITS: Final = frozenset(
    {DOWNLIGHT, ISLAND, COLOUR, PANTRY, WHITE, LEGACY, HALL + "/AI1", HALL + "/AI2", STUDY + "/AI2"}
)
#: The controls that own a light device: the controllers, the lightscene, the writable dimmers.
LIGHT_DEVICES: Final = frozenset({KITCHEN, HALL, STUDY, STAIRS, PORCH, LIVING_DIMMER})


@pytest.fixture
def dropped() -> frozenset[str]:
    """State uuids the fake does not serve at all (a test parametrizes this to start from nothing)."""
    return frozenset()


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With, dropped: frozenset[str]
) -> FakeMiniserverConfig:
    """The fixture house plus the WP-B.6 overlay; the controllers' mood lists as text."""
    document = loxapp3_with("B.6")
    states = initial_states(document)
    for controller in document["controls"].values():
        for sub in controller.get("subControls", {}).values():
            states.update(dict.fromkeys(sub["states"].values(), 0.0))
    states.update({KITCHEN_MOOD_LIST: MOODS, HALL_MOOD_LIST: MOODS, STUDY_MOOD_LIST: MOODS})
    for uuid in dropped:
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
    await setup_integration(hass, entry, platforms=[Platform.LIGHT])


def _entity_id(hass: HomeAssistant, uid: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id("light", DOMAIN, uid)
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
    await hass.services.async_call("light", service, {"entity_id": _entity_id(hass, uid), **data}, blocking=True)


async def _push(hass: HomeAssistant, harness: MiniserverHarness, uid: str, uuid: str, value: float | str) -> State:
    """Push one value and wait until the entity has written a state that differs from the one before."""
    before = _state(hass, uid)
    harness.push(uuid, value)
    await wait_until(lambda: _state(hass, uid) != before)
    return _state(hass, uid)


# ------------------------------------------------------------------ inventory


async def test_circuits_follow_the_entry_option(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """Option on: one light per circuit, on the controller's device, enabled; masters are never lights (§1, §1.1)."""
    await _set_up(hass, mock_config_entry, setup_integration, CIRCUITS_ON)
    entities = er.async_get(hass)
    devices = dr.async_get(hass)
    controller = devices.async_get_device_by_identifier((DOMAIN, KITCHEN), mock_config_entry.entry_id)
    assert controller is not None

    for circuit in (DOWNLIGHT, ISLAND, COLOUR, PANTRY, WHITE, LEGACY):
        entry = entities.async_get(_entity_id(hass, circuit))
        assert entry is not None
        assert entry.device_id == controller.id
        assert entry.disabled_by is None
        assert devices.async_get_device_by_identifier((DOMAIN, circuit), mock_config_entry.entry_id) is None  # I-D1
    for master in (MASTER, MASTER_COLOUR, STUDY_MASTER):
        assert entities.async_get_entity_id("light", DOMAIN, master) is None
    assert entities.async_get_entity_id("light", DOMAIN, FRONT_DOOR_LIGHT) is None  # not a controller's circuit
    assert entities.async_get_entity_id("light", DOMAIN, CELLAR) is None  # read-only: no writable light
    assert entities.async_get(_entity_id(hass, PANTRY)).original_name == "Pantry"  # type: ignore[union-attr]
    assert entities.async_get(_entity_id(hass, DOWNLIGHT)).original_name == "Downlight"  # type: ignore[union-attr]


@pytest.mark.parametrize("options", [None, {CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS: False}], ids=["absent", "off"])
async def test_no_circuit_lights_while_the_option_is_off(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    options: dict[str, Any] | None,
) -> None:
    """A new entry, and an entry without the key, build the controllers but none of their circuits (§1)."""
    await _set_up(hass, mock_config_entry, setup_integration, options)
    entities = er.async_get(hass)

    built = {entry.unique_id for entry in er.async_entries_for_config_entry(entities, mock_config_entry.entry_id)}

    assert built == {KITCHEN, HALL, STUDY, STAIRS, PORCH, LIVING_DIMMER}


# ------------------------------------------------------- one plan (F1, F4)


def _control_devices(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, dr.DeviceEntry]:
    """The entry's devices other than the hub, by their identifier value."""
    hub = entry.runtime_data.hub_device_id
    return {
        value: device
        for device in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
        if device.id != hub
        for domain, value in device.identifiers
        if domain == DOMAIN
    }


@pytest.mark.parametrize("options", [CIRCUITS_ON, CIRCUITS_OFF], ids=["on", "off"])
async def test_devices_entities_and_unmatched_follow_one_plan(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    options: dict[str, Any],
) -> None:
    """Devices, entities and the unmatched list agree with each other and with the option (F1).

    Either way: the light devices are exactly the controllers, the lightscene and
    the writable dimmers, and every light device carries an entity. The "Front Door" intercom gets
    no light — its ``Switch`` sub-control is no light; the intercom's own device
    belongs to its Answer button (WP-B.15), not to the light platform. That
    sub-control is unmatched (B.26's input); the circuits and masters never are,
    whatever the option says: they are supported.
    """
    await _set_up(hass, mock_config_entry, setup_integration, options)
    runtime = mock_config_entry.runtime_data
    entities = er.async_get(hass)
    devices = _control_devices(hass, mock_config_entry)
    built = {entry.unique_id for entry in er.async_entries_for_config_entry(entities, mock_config_entry.entry_id)}
    unmatched = {control.uuid for control in runtime.plan.unmatched}

    circuits_on = options[CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS]
    assert built == (LIGHT_DEVICES | CIRCUITS if circuits_on else LIGHT_DEVICES)
    # other platforms' rows (WP-B.14 switch, WP-B.8 cover) own devices too; this test forwards only the light platform
    light_owners = {control.uuid_action for control in device_controls(runtime.plan.for_platform(Platform.LIGHT))}
    assert light_owners == LIGHT_DEVICES
    assert light_owners <= set(devices)
    assert FRONT_DOOR not in light_owners  # the intercom device belongs to its Answer button, not to a light
    assert FRONT_DOOR in devices
    assert all(er.async_entries_for_device(entities, devices[owner].id) for owner in light_owners)
    assert {control.uuid_action for control in device_controls(runtime.plan.entities)} == set(devices)
    assert FRONT_DOOR_LIGHT in unmatched
    assert not unmatched & (CIRCUITS | {MASTER, MASTER_COLOUR, STUDY_MASTER})
    reasons = {item.control.uuid: item.reason for item in runtime.plan.unplanned}
    assert {reasons[master] for master in (MASTER, MASTER_COLOUR, STUDY_MASTER)} == {Unplanned.EXCLUDED}
    assert {reasons.get(circuit) for circuit in CIRCUITS} == ({None} if circuits_on else {Unplanned.NOT_WANTED})
    assert unmatched == {control.uuid for control in registry.unmatched_controls(runtime.structure)}


async def test_turning_circuits_off_removes_their_entities_on_reload(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """The real options flow turns circuits off; the reload removes their registry entries (F4).

    A circuit rides its controller's device, so the device stays (the
    controller's light is still planned); only the circuit entities go — not
    left behind as orphaned "unavailable" entries. Back on, they return.
    """
    await _set_up(hass, mock_config_entry, setup_integration, CIRCUITS_ON)
    entities = er.async_get(hass)
    kitchen = _control_devices(hass, mock_config_entry)[KITCHEN]
    assert all(entities.async_get_entity_id("light", DOMAIN, circuit) for circuit in CIRCUITS)

    for circuits_on in (False, True):
        menu = await hass.config_entries.options.async_init(mock_config_entry.entry_id)
        form = await hass.config_entries.options.async_configure(menu["flow_id"], {"next_step_id": "entities"})
        schema = form["data_schema"]
        assert schema is not None
        answer = {key: schema({})[key] for key in OPTION_DEFAULTS if key != CONF_CREATE_AREAS}
        answer[CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS] = circuits_on
        await hass.config_entries.options.async_configure(form["flow_id"], answer)
        await hass.async_block_till_done()  # OptionsFlowWithReload reloads the entry

        registered = {e.unique_id for e in er.async_entries_for_config_entry(entities, mock_config_entry.entry_id)}
        assert registered == (LIGHT_DEVICES | CIRCUITS if circuits_on else LIGHT_DEVICES)
        assert _control_devices(hass, mock_config_entry)[KITCHEN].id == kitchen.id


# ------------------------------------------------------------- the controller


@pytest.mark.parametrize("dropped", [frozenset({KITCHEN_MOODS, *(P + f"c0{n}1" for n in range(1, 9))})])
async def test_a_controller_is_unknown_until_anything_is_reported(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """No mood, no circuit, no master value: unknown, not off (§2 step 4, §9); the first mood decides."""
    await _set_up(hass, mock_config_entry, setup_integration, CIRCUITS_ON)

    assert _state(hass, KITCHEN).state == STATE_UNKNOWN

    assert (await _push(hass, loxone_harness, KITCHEN, KITCHEN_MOODS, "[3]")).state == STATE_ON


@pytest.mark.parametrize(
    ("moods", "expected"),
    [
        ("[0]", STATE_OFF),
        ("[778]", STATE_OFF),
        ("[0, 778]", STATE_OFF),
        ('["ID0"]', STATE_OFF),
        ("[3]", STATE_ON),
        ("[0, 3]", STATE_ON),
        ("[777]", STATE_ON),
    ],
)
async def test_the_mood_axis_decides_first(  # noqa: PLR0913 - the fixtures plus two parameters
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    moods: str,
    expected: str,
) -> None:
    """Off tokens ``0``/``778`` read off, any other token on — over lit circuits too (§2, F#29)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, HALL, HALL_SPOTS_POSITION, 40.0)  # a lit circuit: on by step 2
    loxone_harness.push(HALL_MOODS, moods)

    await wait_until(lambda: _state(hass, HALL).state == expected)


@pytest.mark.parametrize(("master", "expected"), [(0.0, STATE_OFF), (57.0, STATE_ON)])
async def test_an_empty_mood_list_falls_through_to_the_master(  # noqa: PLR0913 - the fixtures plus two parameters
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    master: float,
    expected: str,
) -> None:
    """``[]`` is no mood information: with no circuit level reported, the master decides (§2 step 3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, STUDY, STUDY_MOODS, "[3]")
    loxone_harness.push(STUDY_MASTER_POSITION, master)
    loxone_harness.push(STUDY_MOODS, "[]")

    await wait_until(lambda: _state(hass, STUDY).state == expected)


async def test_a_masterless_controller_reads_its_circuits(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Circuits at 0 → off; a dimmer circuit at 40 → on; back to 0, then the switch circuit on → on (§2 step 2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(HALL_MOODS, "[]")
    await wait_until(lambda: _state(hass, HALL).state == STATE_OFF)

    assert (await _push(hass, loxone_harness, HALL, HALL_SPOTS_POSITION, 40.0)).state == STATE_ON
    assert (await _push(hass, loxone_harness, HALL, HALL_SPOTS_POSITION, 0.0)).state == STATE_OFF
    assert (await _push(hass, loxone_harness, HALL, HALL_STRIP_ACTIVE, 1.0)).state == STATE_ON


@pytest.mark.parametrize("dropped", [frozenset({HALL_SPOTS_POSITION, HALL_STRIP_ACTIVE})])
async def test_a_masterless_controller_without_reports_is_unknown_not_off(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``[]``, no circuit level, no master: nothing decides, so unknown — a missing master is not 0 (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(HALL_MOODS, "[3]")
    await wait_until(lambda: _state(hass, HALL).state == STATE_ON)

    assert (await _push(hass, loxone_harness, HALL, HALL_MOODS, "[]")).state == STATE_UNKNOWN


async def test_moods_are_the_effects(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The non-off moods' own names, in list order; the effect is the first active listed non-off mood (§6)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    state = await _push(hass, loxone_harness, HALL, HALL_MOODS, "[0, 777, 3]")

    assert state.attributes["effect_list"] == ["Cosy", "Bright"]
    assert state.attributes["effect"] == "Bright"
    assert state.attributes["supported_features"] == LightEntityFeature.EFFECT
    assert state.attributes["supported_color_modes"] == [ColorMode.ONOFF]
    assert (await _push(hass, loxone_harness, HALL, HALL_MOODS, "[42, 3]")).attributes["effect"] == "Cosy"


@pytest.mark.parametrize(
    ("mood_list", "sent"),
    [
        (MOODS, "changeTo/777"),
        ('[{"id":0,"name":"Off"},{"id":5,"name":"Reading"},{"id":3,"name":"Cosy"}]', "changeTo/5"),
        ('[{"id":0,"name":"Off"},{"id":778,"name":"All off"}]', "plus"),
        ("[]", "plus"),
    ],
    ids=["all-on", "first-non-off", "only-off", "empty"],
)
async def test_a_plain_turn_on_plays_the_library_plan(  # noqa: PLR0913 - the fixtures plus two parameters
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    mood_list: str,
    sent: str,
) -> None:
    """All-on mood, else the first non-off mood, else ``plus`` — never an invented id (§6, F#29)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    if mood_list != MOODS:
        before = _state(hass, HALL).attributes.get("effect_list")
        loxone_harness.push(HALL_MOOD_LIST, mood_list)
        await wait_until(lambda: _state(hass, HALL).attributes.get("effect_list") != before)

    await _call(hass, "turn_on", HALL)

    assert _writes(loxone_harness) == [f"{HALL}/{sent}"]


async def test_effects_and_turn_off_send_change_to(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``effect`` plays ``changeTo/<token>``, turn-off ``changeTo/0`` (§6) [D p. 97]; the state waits for the push."""
    await _set_up(hass, mock_config_entry, setup_integration)
    assert _state(hass, HALL).state == STATE_OFF  # every circuit reported 0

    await _call(hass, "turn_on", HALL, effect="Cosy")
    await _call(hass, "turn_off", HALL)

    assert _writes(loxone_harness) == [f"{HALL}/changeTo/3", f"{HALL}/changeTo/0"]
    assert _state(hass, HALL).state == STATE_OFF  # no optimistic state


async def test_an_unknown_effect_is_refused_before_sending(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """An effect the controller does not list (or an off mood) is a translated validation error; nothing is sent."""
    await _set_up(hass, mock_config_entry, setup_integration)

    for effect in ("Party", "Off"):
        with pytest.raises(ServiceValidationError) as raised:
            await _call(hass, "turn_on", HALL, effect=effect)
        assert raised.value.translation_key == "effect_unknown"
        assert raised.value.translation_placeholders == {"effect": effect}

    assert _writes(loxone_harness) == []


async def test_controller_brightness_ships_after_lc_i_f8_1(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``LC-I.F8-1`` passed 2026-11-20, so a brightness request is the master write, never the plain turn-on (§1.1)."""
    assert light.CONTROLLER_BRIGHTNESS_VERIFIED  # pinned: the check passed; reverting is an owner decision
    await _set_up(hass, mock_config_entry, setup_integration)

    await _call(hass, "turn_on", STUDY, brightness=128)

    assert _state(hass, STUDY).attributes["supported_color_modes"] == [ColorMode.BRIGHTNESS]
    assert _writes(loxone_harness) == [f"{STUDY_MASTER}/50"]


async def test_controller_brightness_reads_master_position_and_writes_it(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``LC-I.F8-1`` passed, the flag is on: read the master's position, write ``{pos}`` at its address (§1.1)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, STUDY, STUDY_MOODS, "[3]")

    state = await _push(hass, loxone_harness, STUDY, STUDY_MASTER_POSITION, 50.0)
    await _call(hass, "turn_on", STUDY, brightness=255)

    assert state.attributes["color_mode"] == ColorMode.BRIGHTNESS
    assert state.attributes["brightness"] == 128
    assert _writes(loxone_harness) == [f"{STUDY_MASTER}/100"]
    assert _state(hass, HALL).attributes["supported_color_modes"] == [ColorMode.ONOFF]  # no master, no brightness
    hall = hass.data["light"].get_entity(_entity_id(hass, HALL))
    assert hall.brightness is None


# ------------------------------------------------------------------- dimmers


async def test_a_dimmer_writes_and_reads_on_its_own_span(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """On a 50-100 circuit, 128 is sent as 75 and 75 reads as 128; 50 reads as brightness 1, on (§3) [O]."""
    await _set_up(hass, mock_config_entry, setup_integration, CIRCUITS_ON)
    loxone_harness.push(DOWNLIGHT_MIN, 50.0)
    loxone_harness.push(DOWNLIGHT_MAX, 100.0)
    state = await _push(hass, loxone_harness, DOWNLIGHT, DOWNLIGHT_POSITION, 60.0)
    assert state.attributes["brightness"] == 51  # 20 % of the 50-100 span

    await _call(hass, "turn_on", DOWNLIGHT, brightness=128)
    assert _writes(loxone_harness) == [f"{DOWNLIGHT}/75"]
    assert _state(hass, DOWNLIGHT) == state  # unchanged until the Miniserver reports the position

    state = await _push(hass, loxone_harness, DOWNLIGHT, DOWNLIGHT_POSITION, 75.0)
    assert (state.state, state.attributes["brightness"]) == (STATE_ON, 128)
    state = await _push(hass, loxone_harness, DOWNLIGHT, DOWNLIGHT_POSITION, 50.0)
    assert (state.state, state.attributes["brightness"]) == (STATE_ON, 1)
    assert state.attributes["light_controller"] == "Kitchen"
    assert "device_type" not in state.attributes  # compat entries only (D-4)


async def test_a_dimmer_echo_moves_the_state(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The state follows the Miniserver's report of the write, not the request."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.echo(LIVING_DIMMER, "on", LIVING_DIMMER_POSITION, 64.0)

    await _call(hass, "turn_on", LIVING_DIMMER)

    await wait_until(lambda: _state(hass, LIVING_DIMMER).state == STATE_ON)
    assert _state(hass, LIVING_DIMMER).attributes["brightness"] == 163
    assert _writes(loxone_harness) == [f"{LIVING_DIMMER}/on"]


async def test_a_dimmer_floors_brightness_one_and_sends_on_and_off(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Brightness 1 never becomes 0 = off; plain on/off are ``on``/``off`` [D p. 60]; no span: straight percent."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _call(hass, "turn_on", LIVING_DIMMER, brightness=1)
    await _call(hass, "turn_on", LIVING_DIMMER, brightness=128)
    await _call(hass, "turn_off", LIVING_DIMMER)

    assert _writes(loxone_harness) == [f"{LIVING_DIMMER}/1", f"{LIVING_DIMMER}/50", f"{LIVING_DIMMER}/off"]
    state = _state(hass, LIVING_DIMMER)
    assert "device_type" not in state.attributes  # compat entries only (D-4)
    assert "light_controller" not in state.attributes


async def test_compat_dimmers_keep_their_frozen_device_types(
    hass: HomeAssistant,
    legacy_compat_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """A circuit keeps ``LightControllerV2``, a standalone dimmer ``Dimmer`` on a compat entry.

    Audit P.2 7c: the static attributes are only on the states of a taken-over
    entry with *Legacy compatibility* on (owner decision D-4), so this one
    assertion runs there while the behaviour test above runs on a plain entry.
    """
    await _set_up(hass, legacy_compat_entry, setup_integration, CIRCUITS_ON)
    assert _state(hass, DOWNLIGHT).attributes["device_type"] == "LightControllerV2"
    assert _state(hass, LIVING_DIMMER).attributes["device_type"] == "Dimmer"


# ------------------------------------------------------------------- pickers


async def test_picker_colour_modes_per_picker_type(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """Rgb → HS + colour temperature; TunableWhite → colour temperature; integer 0 → brightness (§4, F#13)."""
    await _set_up(hass, mock_config_entry, setup_integration, CIRCUITS_ON)

    colour, white, legacy = (_state(hass, uid).attributes for uid in (COLOUR, WHITE, LEGACY))

    assert set(colour["supported_color_modes"]) == {ColorMode.COLOR_TEMP, ColorMode.HS}
    assert (colour["min_color_temp_kelvin"], colour["max_color_temp_kelvin"]) == (2200, 6000)
    assert white["supported_color_modes"] == [ColorMode.COLOR_TEMP]
    assert (white["min_color_temp_kelvin"], white["max_color_temp_kelvin"]) == (2700, 5000)
    assert legacy["supported_color_modes"] == [ColorMode.BRIGHTNESS]


async def test_picker_reads_hsv_and_temp(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``hsv(h,s,v)`` → HS and brightness from v; ``temp(b,k)`` → Kelvin; ``hsv(0,0,0)`` is a real off (§4)."""
    await _set_up(hass, mock_config_entry, setup_integration, CIRCUITS_ON)

    state = await _push(hass, loxone_harness, COLOUR, COLOUR_COLOR, "hsv(120,50,80)")
    assert (state.state, state.attributes["color_mode"]) == (STATE_ON, ColorMode.HS)
    assert (state.attributes["hs_color"], state.attributes["brightness"]) == ((120, 50), 204)

    state = await _push(hass, loxone_harness, COLOUR, COLOUR_COLOR, "temp(60,3000)")
    assert (state.attributes["color_mode"], state.attributes["color_temp_kelvin"]) == (ColorMode.COLOR_TEMP, 3000)
    assert state.attributes["brightness"] == 153

    assert (await _push(hass, loxone_harness, COLOUR, COLOUR_COLOR, "hsv(0,0,0)")).state == STATE_OFF


async def test_picker_turn_on_is_one_command(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """One ``hsv()``/``temp()`` per turn-on; a colour alone keeps the level; off is ``setBrightness/0`` (§4)."""
    await _set_up(hass, mock_config_entry, setup_integration, CIRCUITS_ON)
    await _push(hass, loxone_harness, COLOUR, COLOUR_COLOR, "hsv(120,50,80)")

    await _call(hass, "turn_on", COLOUR, hs_color=(240, 100), brightness=255)
    await _call(hass, "turn_on", COLOUR, hs_color=(240, 100))
    await _call(hass, "turn_on", COLOUR, color_temp_kelvin=3000)
    await _call(hass, "turn_on", COLOUR, brightness=1)
    await _call(hass, "turn_on", COLOUR)
    await _call(hass, "turn_off", COLOUR)

    assert _writes(loxone_harness) == [
        f"{COLOUR}/hsv(240,100,100)",
        f"{COLOUR}/hsv(240,100,80)",  # a colour alone keeps the reported level (library ctl-lt-013)
        f"{COLOUR}/temp(80,3000)",
        f"{COLOUR}/hsv(120,50,1)",
        f"{COLOUR}/hsv(120,50,80)",
        f"{COLOUR}/setBrightness/0",
    ]


async def test_picker_kelvin_is_clamped_into_its_range(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A Kelvin outside ``TWMin..TWMax`` never reaches the wire, requested or carried over (§4, F#30)."""
    await _set_up(hass, mock_config_entry, setup_integration, CIRCUITS_ON)
    await _push(hass, loxone_harness, COLOUR, COLOUR_COLOR, "temp(50,9000)")

    await _call(hass, "turn_on", COLOUR)
    await _call(hass, "turn_on", COLOUR, color_temp_kelvin=1500)

    assert _writes(loxone_harness) == [f"{COLOUR}/temp(50,6000)", f"{COLOUR}/temp(50,2200)"]


async def test_a_dark_tunable_white_turns_on_at_its_previous_level(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Never lit: the clamped cold-start default at full scale; dark after 60 %: back at 60 %, last Kelvin (F#30)."""
    await _set_up(hass, mock_config_entry, setup_integration, CIRCUITS_ON)

    await _call(hass, "turn_on", WHITE)
    await _push(hass, loxone_harness, WHITE, WHITE_COLOR, "temp(60,3000)")
    await _push(hass, loxone_harness, WHITE, WHITE_COLOR, "temp(0,3000)")
    await _call(hass, "turn_on", WHITE)

    assert _writes(loxone_harness) == [f"{WHITE}/temp(100,4000)", f"{WHITE}/temp(60,3000)"]


async def test_a_dark_rgb_picker_turns_on_at_its_previous_level(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Dark but never reported lit: full scale; dark after 80 %: back at 80 %, never brightness 0 (F#30, §3)."""
    await _set_up(hass, mock_config_entry, setup_integration, CIRCUITS_ON)

    await _push(hass, loxone_harness, COLOUR, COLOUR_COLOR, "hsv(120,50,0)")
    await _call(hass, "turn_on", COLOUR)
    await _push(hass, loxone_harness, COLOUR, COLOUR_COLOR, "hsv(120,50,80)")
    await _push(hass, loxone_harness, COLOUR, COLOUR_COLOR, "hsv(120,50,0)")
    await _call(hass, "turn_on", COLOUR)

    assert _writes(loxone_harness) == [f"{COLOUR}/hsv(120,50,100)", f"{COLOUR}/hsv(120,50,80)"]


async def test_an_unnamed_picker_type_sets_brightness_only(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The integer picker type gets ``setBrightness`` and reads its brightness (F#13 decides the mapping)."""
    await _set_up(hass, mock_config_entry, setup_integration, CIRCUITS_ON)

    state = await _push(hass, loxone_harness, LEGACY, P + "c081", "hsv(10,20,40)")
    await _call(hass, "turn_on", LEGACY, brightness=128)

    assert (state.attributes["color_mode"], state.attributes["brightness"]) == (ColorMode.BRIGHTNESS, 102)
    assert _writes(loxone_harness) == [f"{LEGACY}/hsv(10,20,50)"]


# --------------------------------------------------- switch circuit, lightscene


async def test_a_switch_circuit_is_on_off(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``active`` through the shared decoder; ``on``/``off``."""
    await _set_up(hass, mock_config_entry, setup_integration, CIRCUITS_ON)

    assert (await _push(hass, loxone_harness, ISLAND, ISLAND_ACTIVE, 1.0)).state == STATE_ON
    await _call(hass, "turn_off", ISLAND)
    await _call(hass, "turn_on", ISLAND)

    assert _writes(loxone_harness) == [f"{ISLAND}/off", f"{ISLAND}/on"]
    assert _state(hass, ISLAND).attributes["supported_color_modes"] == [ColorMode.ONOFF]


async def test_a_lightscene_is_on_off_only(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``on``/``off`` exactly [D p. 99]; no colour feature and no colour write (§5, F#22)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    assert _state(hass, STAIRS).state == STATE_OFF  # activeScene 0, no colour reported

    assert (await _push(hass, loxone_harness, STAIRS, STAIRS_SCENE, 1.0)).state == STATE_ON
    assert (await _push(hass, loxone_harness, STAIRS, STAIRS_COLOR, "hsv(0,100,0)")).state == STATE_OFF
    await _call(hass, "turn_on", STAIRS)
    await _call(hass, "turn_off", STAIRS)

    assert _writes(loxone_harness) == [f"{STAIRS}/on", f"{STAIRS}/off"]
    assert _state(hass, STAIRS).attributes["supported_color_modes"] == [ColorMode.ONOFF]


# ------------------------------------------------------------ refusals, errors


async def test_a_locked_light_refuses_turn_on(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``jLocked.locked = 1`` → the translated ``ServiceValidationError``, nothing sent (``foundation.md`` §5)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(PORCH_LOCK, '{"locked":1,"reason":"x"}')
    await wait_until(lambda: _state(hass, PORCH).attributes["locked"] is True)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "turn_on", PORCH)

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
    loxone_harness.inject(Fault.LL_CODE_477, route=f"jdev/sps/io/{LIVING_DIMMER}")

    with pytest.raises(HomeAssistantError) as raised:
        await _call(hass, "turn_on", LIVING_DIMMER)

    assert type(raised.value) is HomeAssistantError
    assert raised.value.translation_key == "command_failed"


# ------------------------------------------------------------------ snapshot


async def test_every_light_entity(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    snapshot: SnapshotAssertion,
) -> None:
    """Registry entry and state of every light, circuits on."""
    await _set_up(hass, mock_config_entry, setup_integration, CIRCUITS_ON)
    await _push(hass, loxone_harness, KITCHEN, KITCHEN_MOODS, "[3]")
    await _push(hass, loxone_harness, COLOUR, COLOUR_COLOR, "hsv(120,50,80)")

    await snapshot_platform(hass, er.async_get(hass), snapshot, mock_config_entry.entry_id)


# ------------------------------------------------------------------- helpers


def test_the_scale_helpers_keep_zero_and_floor_at_one() -> None:
    """0 is a value both ways (N7); any level above zero is at least 1; ``None`` stays no information (§3)."""
    assert light.brightness_from_percent(None) is None
    assert light.brightness_from_percent(0.0) == 0
    assert light.brightness_from_percent(0.1) == 1
    assert light.brightness_from_percent(100.0) == 255
    assert light.percent_from_brightness(0) == 0.0
    assert light.percent_from_brightness(1) == 1.0
    assert light.percent_from_brightness(255) == 100.0
    assert light.dimmer_brightness(None, (50.0, 100.0)) is None
    assert light.dimmer_brightness(0.0, (50.0, 100.0)) == 0
    assert light.dimmer_brightness(50.0, (50.0, 100.0)) == 1
    assert light.dimmer_position(0, (50.0, 100.0)) == 0.0
    assert light.dimmer_position(1, (0.0, 100.0)) == 1.0
    assert light.dimmer_position(128, (50.0, 100.0)) == 75.0


def test_a_lightscene_reads_colour_first_then_the_scene() -> None:
    """``color`` decides when reported (either grammar), else ``activeScene`` 0 = off, else unknown (§5, LC-R.5a-6)."""
    assert light.lightscene_is_on(TempColor(brightness=40, kelvin=3000), 0) is True
    assert light.lightscene_is_on(TempColor(brightness=0, kelvin=3000), 2) is False
    assert light.lightscene_is_on(HsvColor(hue=0, saturation=0, value=0), 2) is False
    assert light.lightscene_is_on(None, 2) is True
    assert light.lightscene_is_on(None, 0) is False
    assert light.lightscene_is_on(None, None) is None


async def test_a_master_needs_a_controller_parent(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """``is_master`` answers no without a controller parent, so ``ControlSchema.excludes`` is safe to call alone."""
    await _set_up(hass, mock_config_entry, setup_integration)
    controls = mock_config_entry.runtime_data.structure.all_controls

    assert light.is_master(controls[MASTER], controls[KITCHEN])
    assert not light.is_master(controls[MASTER], None)
    assert not light.is_master(controls[FRONT_DOOR_LIGHT], controls[FRONT_DOOR])
