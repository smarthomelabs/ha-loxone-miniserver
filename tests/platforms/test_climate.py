"""The climate platform on the fake Miniserver (WP-B.9, ``docs/spec/entities/climate.md``).

Real ``hass``, real ``climate`` service calls with ``blocking=True``, the library's
fake: the fixture house plus ``tests/fixtures/controls/B.9.json``:

* "Bath Climate": an ``IRoomControllerV2`` that can heat and cool (mask 3),
  three timer modes, every state this platform reads, a linked AC unit, a
  schedule (``IRCV2Daytimer``) sub-control, lockable;
* "Hall Climate": a heat-only (mask 1), single-comfort controller whose format
  carries a label with an "F" in it and whose installer named a timer mode
  "schedule";
* "Guest Climate": a controller with no ``details`` at all (the safe superset);
* "Cellar Climate": a legacy ``IRoomController`` restricted to heating;
* "Office AC": an ``AcControl`` that streams its mode, fan and airflow lists;
* "Attic AC": an ``AcControl`` with an inline mode list and no fan or airflow list.

Every value is synthetic. A command never moves a state here: the state is what
the Miniserver reports (``climate.md`` §6).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, Final

import pytest
from aioloxone.controls.climate import OperatingMode, packed_custom_temperature
from aioloxone.testing import Fault
from custom_components.loxone_miniserver import climate
from custom_components.loxone_miniserver.const import CONF_CLIMATE_AUTO_MODE, DOMAIN
from homeassistant.components.climate import ClimateEntityFeature, HVACAction, HVACMode
from homeassistant.components.climate.const import ClimateEntityCapabilityAttribute
from homeassistant.const import ATTR_TEMPERATURE, STATE_UNKNOWN, Platform, UnitOfTemperature
from homeassistant.exceptions import HomeAssistantError, ServiceNotSupported, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import snapshot_platform
from tests.conftest import initial_states
from tests.helpers import wait_until
from tests.snapshot_compat import CLIMATE_TEMPERATURE_UNIT, HA_STORES_2026_12_CAPABILITIES

if TYPE_CHECKING:
    from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
    from homeassistant.core import HomeAssistant, State
    from pytest_homeassistant.common import MockConfigEntry
    from syrupy.assertion import SnapshotAssertion
    from tests.conftest import FakeConfigFactory, Loxapp3With, SetupIntegration

P: Final = "00000000-0000-0000-000000000000"
BATH: Final = P + "e901"
BATH_ACTUAL, BATH_TARGET, BATH_OPERATING, BATH_CURRENT = P + "e902", P + "e903", P + "e904", P + "e905"
BATH_ACTIVE, BATH_PREPARE, BATH_WINDOW = P + "e906", P + "e907", P + "e908"
BATH_COMFORT, BATH_COMFORT_COOL, BATH_ABSENT_MIN, BATH_ABSENT_MAX = P + "e909", P + "e90a", P + "e90b", P + "e90c"
BATH_FROST, BATH_HEAT_PROTECT, BATH_REASON, BATH_ENTRIES, BATH_LOCK = (
    P + "e90d",
    P + "e90e",
    P + "e90f",
    P + "e910",
    P + "e911",
)
BATH_SCHEDULE: Final = P + "e912"
HALL: Final = P + "e921"
HALL_ACTUAL, HALL_ACTIVE = P + "e922", P + "e925"
CELLAR: Final = P + "e931"
CELLAR_TARGET, CELLAR_MODE, CELLAR_SERVICE, CELLAR_HEAT_IX = P + "e933", P + "e934", P + "e935", P + "e936"
OFFICE_AC: Final = P + "e941"
AC_STATUS, AC_MODE, AC_FAN, AC_VENT, AC_MODES, AC_FANS, AC_AIRFLOWS = (
    P + "e942",
    P + "e943",
    P + "e944",
    P + "e945",
    P + "e946",
    P + "e947",
    P + "e948",
)
AC_TARGET, AC_MIN, AC_MAX = P + "e94a", P + "e94b", P + "e94c"
ATTIC_AC: Final = P + "e951"
GUEST: Final = P + "e971"
LOFT: Final = P + "e981"  # single comfort temperature, no capability mask
PORCH: Final = P + "e991"  # a readable mask with neither heat nor cooling (shading only)
STUDIO: Final = P + "e9b1"  # no configured mask, an inline runtime ``capabilities`` mask 1 (heat)
GARAGE_AC: Final = P + "e961"  # publishes fan speeds, no airflows
GARAGE_FANS: Final = P + "e963"
CABIN_AC: Final = P + "e9a1"  # publishes an operating-mode list that does not parse
CABIN_MODES: Final = P + "e9a3"

#: Every state "Bath Climate" reads; a test drops them all to start from nothing.
BATH_STATES: Final = frozenset(
    {
        BATH_ACTUAL,
        BATH_TARGET,
        BATH_OPERATING,
        BATH_CURRENT,
        BATH_ACTIVE,
        BATH_PREPARE,
        BATH_WINDOW,
        BATH_COMFORT,
        BATH_COMFORT_COOL,
        BATH_ABSENT_MIN,
        BATH_ABSENT_MAX,
        BATH_FROST,
        BATH_HEAT_PROTECT,
        BATH_REASON,
        BATH_ENTRIES,
    }
)
AC_STATES: Final = frozenset({AC_STATUS, AC_MODE, AC_FAN, AC_VENT, AC_TARGET, AC_MIN, AC_MAX, P + "e949"})

#: The unit's own lists, `{id, name}` records (``climate.md`` §3; the shape is ``LC-R.5a-18``).
MODES_JSON: Final = '[{"id":1,"name":"Automatic"},{"id":2,"name":"Heating"},{"id":3,"name":"Cooling"}]'
FANS_JSON: Final = '[{"id":1,"name":"Auto"},{"id":2,"name":"Low"},{"id":3,"name":"High"}]'
AIRFLOWS_JSON: Final = '[{"id":1,"name":"Fixed"},{"id":5,"name":"Swing"}]'
INLINE_MODES: Final = '[{"id":2,"name":"Warm"},{"id":3,"name":"Cold"},{"id":4,"name":"Dry"}]'

ALL_RANGE: Final = [HVACMode.OFF, HVACMode.AUTO, HVACMode.HEAT, HVACMode.COOL, HVACMode.HEAT_COOL]


@pytest.fixture
def dropped() -> frozenset[str]:
    """State uuids the fake does not serve at all (a test parametrizes this to start from nothing)."""
    return frozenset()


@pytest.fixture
def temp_unit() -> int:
    """``msInfo.tempUnit`` of the fake house (0 Celsius; a test parametrizes 1 for Fahrenheit)."""
    return 0


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory,
    loxapp3_with: Loxapp3With,
    dropped: frozenset[str],
    temp_unit: int,
) -> FakeMiniserverConfig:
    """The fixture house plus the WP-B.9 overlay; the AC lists as JSON text, the inline list no stream."""
    document = loxapp3_with("B.9")
    document["msInfo"]["tempUnit"] = temp_unit
    states = initial_states(document)
    states.pop(INLINE_MODES, None)
    states.pop("1", None)  # "Studio Climate"'s inline runtime mask is no stream
    states.update(
        {
            AC_MODES: MODES_JSON,
            AC_FANS: FANS_JSON,
            AC_AIRFLOWS: AIRFLOWS_JSON,
            BATH_ENTRIES: "[]",
            GARAGE_FANS: FANS_JSON,
            CABIN_MODES: '["Auto", "Cool"]',
        }
    )
    for uuid in dropped:
        states.pop(uuid, None)
    return loxone_fake_config_factory(document, states=states)


async def _set_up(
    hass: HomeAssistant, entry: MockConfigEntry, setup_integration: SetupIntegration, **options: Any
) -> None:
    entry.add_to_hass(hass)
    if options:
        hass.config_entries.async_update_entry(entry, options=options)
    await setup_integration(hass, entry, platforms=[Platform.CLIMATE])


@pytest.fixture
async def ready(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> MiniserverHarness:
    """The climate platform set up with default options; the fake's harness."""
    await _set_up(hass, mock_config_entry, setup_integration)
    return loxone_harness


def _entity_id(hass: HomeAssistant, uid: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id("climate", DOMAIN, uid)
    assert entity_id is not None, uid
    return entity_id


def _state(hass: HomeAssistant, uid: str) -> State:
    state = hass.states.get(_entity_id(hass, uid))
    assert state is not None, uid
    return state


def _entity(hass: HomeAssistant, uid: str) -> Any:
    """The live entity object (for the native values and the refusals a service already filters)."""
    return hass.data["climate"].get_entity(_entity_id(hass, uid))


def _writes(harness: MiniserverHarness) -> list[str]:
    """Every ``io`` write the fake accepted, as ``<uuid>/<action>``."""
    prefix = "jdev/sps/io/"
    return [sent.command.removeprefix(prefix) for sent in harness.sent if sent.command.startswith(prefix)]


async def _call(hass: HomeAssistant, service: str, uid: str, **data: Any) -> None:
    await hass.services.async_call("climate", service, {"entity_id": _entity_id(hass, uid), **data}, blocking=True)


async def _report(hass: HomeAssistant, harness: MiniserverHarness, uid: str, **values: float | str) -> None:
    """Push state values by name and wait until the entity has stored every one of them."""
    entity = _entity(hass, uid)
    uuids = entity.control.states
    for name, value in values.items():
        harness.push(uuids[name], value)
    await wait_until(lambda: all(entity.values.get(name) == value for name, value in values.items()))
    await hass.async_block_till_done()


# ------------------------------------------------------------------ inventory


async def test_one_climate_per_controller_on_its_own_device(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """Every room controller and AC unit is one main entity on its own device; a schedule is none (§1)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    entities = er.async_get(hass)
    devices = dr.async_get(hass)

    built = {entry.unique_id for entry in er.async_entries_for_config_entry(entities, mock_config_entry.entry_id)}

    assert built == {BATH, HALL, GUEST, LOFT, PORCH, STUDIO, CELLAR, OFFICE_AC, ATTIC_AC, GARAGE_AC, CABIN_AC}
    assert BATH_SCHEDULE not in built
    for uid, model in ((BATH, "IRoomControllerV2"), (CELLAR, "IRoomController"), (OFFICE_AC, "AcControl")):
        entry = entities.async_get(_entity_id(hass, uid))
        assert entry is not None
        assert entry.original_name is None
        device = devices.async_get(entry.device_id)  # type: ignore[arg-type]
        assert isinstance(device, dr.DeviceEntry)
        assert device.identifiers == {(DOMAIN, uid)}
        assert device.model == model
    assert "device_type" not in _state(hass, CELLAR).attributes  # compat entries only (D-4)


async def test_a_compat_climate_keeps_the_frozen_device_type(
    hass: HomeAssistant,
    legacy_compat_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """The old room controller keeps its frozen ``RoomController`` label on a compat entry.

    Audit P.2 7c: the static attributes are only on the states of a taken-over
    entry with *Legacy compatibility* on (owner decision D-4), so this one
    assertion runs there while the behaviour test above runs on a plain entry.
    """
    await _set_up(hass, legacy_compat_entry, setup_integration)
    assert _state(hass, CELLAR).attributes["device_type"] == "RoomController"


# --------------------------------------------------------- room controller V2


@pytest.mark.parametrize("dropped", [BATH_STATES], ids=["nothing-reported"])
async def test_a_room_controller_is_unknown_until_reported(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """No state, no temperature, no preset, no action before the Miniserver reports; 0 °C is a reading (§6)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    state = _state(hass, BATH)
    assert state.state == STATE_UNKNOWN
    assert state.attributes["current_temperature"] is None
    assert state.attributes["temperature"] is None
    assert state.attributes["target_temp_low"] is None
    assert state.attributes["preset_mode"] is None
    assert "hvac_action" not in state.attributes

    await _report(hass, loxone_harness, BATH, tempActual=0.0)

    assert _state(hass, BATH).attributes["current_temperature"] == 0


async def test_hvac_modes_follow_the_capabilities(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """Mask 3 offers the range; heat-only single-comfort offers no cooling and no range; no mask is the superset."""
    await _set_up(hass, mock_config_entry, setup_integration)
    range_feature = ClimateEntityFeature.TARGET_TEMPERATURE_RANGE

    bath, hall, guest = (_state(hass, uid).attributes for uid in (BATH, HALL, GUEST))

    assert bath["hvac_modes"] == ALL_RANGE
    assert bath["supported_features"] & range_feature
    assert hall["hvac_modes"] == [HVACMode.OFF, HVACMode.AUTO, HVACMode.HEAT]
    assert not hall["supported_features"] & range_feature
    assert guest["hvac_modes"] == ALL_RANGE
    loft, porch, studio = (_state(hass, uid).attributes for uid in (LOFT, PORCH, STUDIO))
    assert loft["hvac_modes"] == [HVACMode.OFF, HVACMode.AUTO, HVACMode.HEAT, HVACMode.COOL]  # superset, no range
    assert not loft["supported_features"] & range_feature
    assert porch["hvac_modes"] == [HVACMode.OFF]  # a readable mask without heat/cool bits
    assert not porch["supported_features"] & ClimateEntityFeature.TURN_ON  # no auto, so nothing to turn on to
    assert porch["supported_features"] & ClimateEntityFeature.TURN_OFF
    assert studio["hvac_modes"] == [HVACMode.OFF, HVACMode.AUTO, HVACMode.HEAT]  # the runtime mask (review S3)
    for attributes in (bath, hall, guest):
        assert attributes["supported_features"] & ClimateEntityFeature.TURN_ON
        assert attributes["supported_features"] & ClimateEntityFeature.TURN_OFF
        assert "fan_modes" not in attributes  # setFan/setAirDir are not built, linked AC unit or not
        assert "swing_modes" not in attributes


@pytest.mark.parametrize(
    ("operating", "expected"),
    [
        (-1.0, HVACMode.OFF),
        (0.0, HVACMode.AUTO),
        (1.0, HVACMode.AUTO),
        (2.0, HVACMode.AUTO),
        (3.0, HVACMode.HEAT_COOL),
        (4.0, HVACMode.HEAT),
        (5.0, HVACMode.COOL),
    ],
)
async def test_the_operating_mode_reads_through_the_one_table(
    hass: HomeAssistant,
    ready: MiniserverHarness,
    operating: float,
    expected: HVACMode,
) -> None:
    """Every automatic code reads ``auto``, never heat or cool (§1.1)."""
    await _report(hass, ready, BATH, operatingMode=-1.0 if operating != -1.0 else 4.0)

    await _report(hass, ready, BATH, operatingMode=operating)

    assert _state(hass, BATH).state == expected
    assert _state(hass, BATH).attributes["operating_mode"] == int(operating)


async def test_an_unknown_operating_mode_keeps_the_last_mode_and_warns_once(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Code 9 invents no mode; the warning names it once per distinct value (§1.1, §6)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _report(hass, loxone_harness, BATH, operatingMode=3.0)
    caplog.set_level(logging.WARNING, logger=climate.__name__)

    for value in (9.0, 3.0, 9.0):
        await _report(hass, loxone_harness, BATH, operatingMode=value)

    assert _state(hass, BATH).state == HVACMode.HEAT_COOL
    warnings = [record.getMessage() for record in caplog.records if "operatingMode" in record.getMessage()]
    assert len(warnings) == 1
    assert "operatingMode = 9.0" in warnings[0]


async def test_an_undecodable_active_mode_keeps_the_last_preset(
    hass: HomeAssistant,
    ready: MiniserverHarness,
) -> None:
    """``activeMode`` 7 is neither a timer mode nor a packed temperature: no guessed label (§1.2)."""
    await _report(hass, ready, BATH, activeMode=0.0)

    await _report(hass, ready, BATH, activeMode=7.0)

    assert _state(hass, BATH).attributes["preset_mode"] == "Economy"


async def test_the_legacy_controller_refuses_a_mode_outside_its_restriction(
    hass: HomeAssistant,
    ready: MiniserverHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``restrictedToMode`` 2 (heating only) offers no ``cool``; a direct call sends nothing (§2) [D p. 79]."""
    monkeypatch.setattr(climate, "LEGACY_ROOM_CONTROLLER_VERIFIED", True)

    with pytest.raises(ServiceValidationError) as raised:
        await _entity(hass, CELLAR).async_set_hvac_mode(HVACMode.COOL)

    assert raised.value.translation_key == "mode_not_supported"
    assert _writes(ready) == []


@pytest.mark.parametrize(
    ("mode", "action"),
    [
        (HVACMode.OFF, "setOperatingMode/-1"),
        (HVACMode.HEAT_COOL, "setOperatingMode/3"),
        # LC-I.G11-2 (open, blocking): heat/cool send the manual codes 4/5, not the automatic 1/2;
        # the rows are reached only with the flag on.
        (HVACMode.HEAT, "setOperatingMode/4"),
        (HVACMode.COOL, "setOperatingMode/5"),
    ],
    ids=["off", "heat_cool", "heat-LC-I.G11-2", "cool-LC-I.G11-2"],
)
async def test_hvac_mode_writes_the_one_table(
    hass: HomeAssistant,
    ready: MiniserverHarness,
    monkeypatch: pytest.MonkeyPatch,
    mode: HVACMode,
    action: str,
) -> None:
    """Each HVAC mode sends its row of ``climate.md`` §1.1, and the mode is not assumed (§6)."""
    monkeypatch.setattr(climate, "IRC_HEAT_COOL_WRITES_VERIFIED", True)
    await _report(hass, ready, BATH, operatingMode=0.0)

    await _call(hass, "set_hvac_mode", BATH, hvac_mode=mode)

    assert _writes(ready) == [f"{BATH}/{action}"]
    assert _state(hass, BATH).state == HVACMode.AUTO


@pytest.mark.parametrize("mode", [HVACMode.HEAT, HVACMode.COOL])
async def test_heat_and_cool_writes_are_refused_while_lc_i_g11_2_is_open(
    hass: HomeAssistant,
    ready: MiniserverHarness,
    mode: HVACMode,
) -> None:
    """Heat and cool stay offered and readable; their writes are refused naming the check (review C3)."""
    await _report(hass, ready, BATH, operatingMode=4.0)
    assert _state(hass, BATH).state == HVACMode.HEAT
    assert mode in _state(hass, BATH).attributes["hvac_modes"]

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "set_hvac_mode", BATH, hvac_mode=mode)
    assert raised.value.translation_key == "heat_cool_write_unverified"
    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "set_temperature", BATH, hvac_mode=mode, temperature=20)
    assert raised.value.translation_key == "heat_cool_write_unverified"
    assert _writes(ready) == []


@pytest.mark.parametrize("auto_mode", [0, 1, 2])
async def test_auto_and_turn_on_send_the_registered_auto_mode(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    auto_mode: int,
) -> None:
    """``auto`` and ``turn_on`` send the ``climate_auto_mode`` option; ``turn_off`` the off row (§1.1, §1.5)."""
    await _set_up(hass, mock_config_entry, setup_integration, **{CONF_CLIMATE_AUTO_MODE: auto_mode})

    await _call(hass, "set_hvac_mode", BATH, hvac_mode=HVACMode.AUTO)
    await _call(hass, "turn_on", BATH)
    await _call(hass, "turn_off", BATH)

    assert _writes(loxone_harness) == [
        f"{BATH}/setOperatingMode/{auto_mode}",
        f"{BATH}/setOperatingMode/{auto_mode}",
        f"{BATH}/setOperatingMode/-1",
    ]


def test_every_write_reads_back_as_the_mode_written() -> None:
    """Read/write symmetry (§6): every written code decodes to the mode the owner picked, each auto option too."""
    for mode in (*climate.IRC_HVAC_TO_MODE, HVACMode.AUTO):
        for auto_mode in (0, 1, 2, 7):
            written = climate.irc_write_mode(mode, auto_mode)
            assert written is not None
            assert HVACMode(written.climate_mode.value) is mode, (mode, auto_mode)
    assert climate.irc_write_mode(HVACMode.AUTO, 7) is OperatingMode.AUTO_HEAT_COOL
    assert climate.irc_write_mode(HVACMode.DRY, 0) is None
    for mode in (HVACMode.AUTO, HVACMode.HEAT, HVACMode.COOL, HVACMode.DRY, HVACMode.FAN_ONLY):
        code = climate.ac_mode_code(mode)
        assert code is not None
        assert climate.ac_hvac_modes([])[1:][code - 1] is mode


async def test_a_mode_without_a_documented_code_sends_nothing(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``dry`` is offered by no room controller; called directly it is refused with ``mode_not_supported``."""
    await _set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(ServiceValidationError):
        await _call(hass, "set_hvac_mode", BATH, hvac_mode=HVACMode.DRY)
    with pytest.raises(ServiceValidationError) as raised:
        await _entity(hass, BATH).async_set_hvac_mode(HVACMode.DRY)

    assert raised.value.translation_key == "mode_not_supported"
    assert _writes(loxone_harness) == []


PACKED_22_5_HEAT: Final = 57648  # the document's own worked example [D p. 76]


@pytest.mark.parametrize(
    ("reported", "asked", "expected"),
    [
        ({"operatingMode": 4.0, "activeMode": 1.0}, {ATTR_TEMPERATURE: 22.5}, ["setManualTemperature/22.5"]),
        ({"operatingMode": 0.0, "activeMode": 3.0}, {ATTR_TEMPERATURE: 19}, ["setManualTemperature/19"]),
        (
            {"operatingMode": 0.0, "activeMode": 1.0, "comfortTemperature": 21.0, "comfortTemperatureCool": 24.0},
            {"target_temp_low": 20, "target_temp_high": 25},
            ["setComfortTemperature/20", "setComfortTemperatureCool/25"],
        ),
        (
            {"operatingMode": 0.0, "activeMode": 1.0, "comfortTemperature": 21.0, "comfortTemperatureCool": 24.0},
            {"target_temp_low": 21, "target_temp_high": 26},
            ["setComfortTemperatureCool/26"],
        ),
        (
            {"operatingMode": 0.0, "activeMode": 1.0, "comfortTemperature": 21.0, "comfortTemperatureCool": 24.0},
            {"target_temp_low": 21, "target_temp_high": 24},
            [],
        ),
        ({"operatingMode": 1.0, "activeMode": 1.0}, {ATTR_TEMPERATURE: 22}, ["setComfortModeTemp/22"]),
        (
            {"operatingMode": 0.0, "activeMode": float(PACKED_22_5_HEAT)},
            {ATTR_TEMPERATURE: 21},
            [f"override/{packed_custom_temperature(21, heating=True, cooling=False)}/-1/21"],
        ),
    ],
    ids=[
        "manual-mode",
        "manual-active",
        "comfort-pair",
        "comfort-changed-half",
        "already-in-force",
        "one-number",
        "custom",
    ],
)
async def test_set_temperature_sends_what_the_library_plans(
    hass: HomeAssistant,
    ready: MiniserverHarness,
    reported: dict[str, float],
    asked: dict[str, float],
    expected: list[str],
) -> None:
    """``set_temperature_plan`` decides per operating and active mode; a temperature override has the open-end fill."""
    await _report(hass, ready, BATH, **reported)

    await _call(hass, "set_temperature", BATH, **asked)

    assert _writes(ready) == [f"{BATH}/{action}" for action in expected]


async def test_a_target_with_a_mode_is_planned_against_the_mode_written(
    hass: HomeAssistant,
    ready: MiniserverHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """From ``auto``, ``hvac_mode=heat`` with 20 is manual heating at 20, not a comfort change (review C2)."""
    monkeypatch.setattr(climate, "IRC_HEAT_COOL_WRITES_VERIFIED", True)
    await _report(hass, ready, BATH, operatingMode=0.0, activeMode=1.0)

    await _call(hass, "set_temperature", BATH, hvac_mode=HVACMode.HEAT, temperature=20)

    assert _writes(ready) == [f"{BATH}/setOperatingMode/4", f"{BATH}/setManualTemperature/20"]
    assert _state(hass, BATH).state == HVACMode.AUTO  # the mode still waits for its read-back


@pytest.mark.parametrize(
    ("reported", "asked", "refusal"),
    [
        (
            {"activeMode": 0.0, "comfortTemperature": 21.0, "comfortTemperatureCool": 24.0},
            {"target_temp_low": 17, "target_temp_high": 26},
            "economy_offset_unverified",
        ),
        ({"activeMode": 2.0}, {"target_temp_low": 6, "target_temp_high": 34}, "building_protection_target_unverified"),
        ({"activeMode": 2.0}, {ATTR_TEMPERATURE: 21}, "building_protection_target_unverified"),
    ],
    ids=["economy", "building-protection-pair", "building-protection-one-number"],
)
async def test_a_refused_target_with_a_mode_sends_nothing(
    hass: HomeAssistant,
    ready: MiniserverHarness,
    reported: dict[str, float],
    asked: dict[str, float],
    refusal: str,
) -> None:
    """The refusal comes before the mode write: "Nothing was sent" is true, ``hvac_mode`` included (review C1)."""
    await _report(hass, ready, BATH, operatingMode=0.0, **reported)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "set_temperature", BATH, hvac_mode=HVACMode.AUTO, **asked)

    assert raised.value.translation_key == refusal
    assert _writes(ready) == []


async def test_the_target_changes_only_on_read_back(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A write moves nothing; the reported ``tempTarget`` does (§6)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _report(hass, loxone_harness, BATH, operatingMode=4.0, tempTarget=20.0)

    await _call(hass, "set_temperature", BATH, temperature=23)
    assert _state(hass, BATH).attributes["temperature"] == 20

    await _report(hass, loxone_harness, BATH, tempTarget=23.0)
    assert _state(hass, BATH).attributes["temperature"] == 23


async def test_economy_offsets_are_refused_while_lc_i_g11_1_is_open(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The economy window is shown as comfort ∓ offset and its write is refused naming the open check (§1.3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _report(
        hass,
        loxone_harness,
        BATH,
        operatingMode=0.0,
        activeMode=0.0,
        comfortTemperature=21.0,
        comfortTemperatureCool=24.0,
        absentMinOffset=3.0,
        absentMaxOffset=2.0,
    )

    attributes = _state(hass, BATH).attributes
    assert (attributes["target_temp_low"], attributes["target_temp_high"]) == (18, 26)
    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "set_temperature", BATH, target_temp_low=17, target_temp_high=26)

    assert raised.value.translation_key == "economy_offset_unverified"
    assert _writes(loxone_harness) == []


@pytest.mark.parametrize(
    "asked",
    [{"target_temp_low": 6, "target_temp_high": 34}, {ATTR_TEMPERATURE: 21}],
    ids=["eco-plus-pair", "one-number"],
)
async def test_the_building_protection_target_is_read_only_while_lc_a11_7_is_open(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    asked: dict[str, float],
) -> None:
    """Frost and heat protection are shown; a target write in that window is refused, nothing sent (§1.3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _report(
        hass,
        loxone_harness,
        BATH,
        operatingMode=0.0,
        activeMode=2.0,
        frostProtectTemperature=7.0,
        heatProtectTemperature=32.0,
    )

    attributes = _state(hass, BATH).attributes
    assert (attributes["target_temp_low"], attributes["target_temp_high"]) == (7, 32)
    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "set_temperature", BATH, **asked)

    assert raised.value.translation_key == "building_protection_target_unverified"
    assert _writes(loxone_harness) == []


@pytest.mark.parametrize(
    ("reported", "low", "high"),
    [
        ({"activeMode": 1.0, "comfortTemperature": 21.0, "comfortTemperatureCool": 24.0}, 21, 24),
        ({"activeMode": 3.0, "tempTarget": 19.5}, 19.5, 19.5),
        ({"activeMode": float(PACKED_22_5_HEAT)}, 22.5, 22.5),
        ({"activeMode": 4.0}, None, None),
    ],
    ids=["comfort", "manual", "custom", "off"],
)
async def test_the_range_follows_the_active_mode(
    hass: HomeAssistant,
    ready: MiniserverHarness,
    reported: dict[str, float],
    low: float | None,
    high: float | None,
) -> None:
    """Comfort pair, manual target, the unpacked custom temperature; nothing for a mode without targets (§1.3)."""

    await _report(hass, ready, BATH, **reported)

    attributes = _state(hass, BATH).attributes
    assert (attributes["target_temp_low"], attributes["target_temp_high"]) == (low, high)


async def test_presets_are_the_timer_modes_schedule_and_a_read_only_custom(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """One list; a timer preset overrides with no end; "Custom" appears only while active and is refused (§1.4)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _report(hass, loxone_harness, BATH, activeMode=1.0)

    attributes = _state(hass, BATH).attributes
    assert attributes["preset_modes"] == ["Economy", "Comfort", "Building protection", "schedule"]
    assert attributes["preset_mode"] == "Comfort"
    await _call(hass, "set_preset_mode", BATH, preset_mode="Building protection")
    assert _writes(loxone_harness) == [f"{BATH}/override/2"]

    await _report(hass, loxone_harness, BATH, activeMode=float(PACKED_22_5_HEAT))
    attributes = _state(hass, BATH).attributes
    assert attributes["preset_mode"] == "custom"
    assert attributes["preset_modes"][-1] == "custom"
    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "set_preset_mode", BATH, preset_mode="custom")
    assert raised.value.translation_key == "custom_preset_read_only"
    assert _writes(loxone_harness) == [f"{BATH}/override/2"]


async def test_a_timer_mode_named_like_a_platform_preset_is_not_offered(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """The installer's "schedule" timer mode would shadow the platform's own key; the platform's wins (§1.4)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert _state(hass, HALL).attributes["preset_modes"] == ["Economy", "Comfort", "Building protection", "schedule"]


@pytest.mark.parametrize(
    ("reported", "expected"),
    [
        ({"overrideReason": 0.0, "overrideEntries": "[]"}, "setOperatingMode/0"),
        ({"overrideReason": 3.0}, "stopOverride"),
        ({"overrideEntries": '[{"start":500000000,"end":0,"reason":3}]'}, "stopOverride"),
    ],
    ids=["following-the-schedule", "override-reason", "override-entry"],
)
async def test_the_schedule_preset_ends_an_override_or_returns_to_automatic(
    hass: HomeAssistant,
    ready: MiniserverHarness,
    reported: dict[str, float | str],
    expected: str,
) -> None:
    """``stopOverride`` while overridden, else ``setOperatingMode/0`` (library ``schedule_preset_commands``, F#32)."""
    await _report(hass, ready, BATH, operatingMode=1.0, **reported)

    await _call(hass, "set_preset_mode", BATH, preset_mode="schedule")

    assert _writes(ready) == [f"{BATH}/{expected}"]


@pytest.mark.parametrize(
    ("reported", "expected"),
    [
        ({"openWindow": 1.0, "prepareState": 1.0}, HVACAction.IDLE),
        ({"prepareState": 1.0}, HVACAction.PREHEATING),
        ({"prepareState": -1.0}, HVACAction.COOLING),
        ({"currentMode": -1.0}, HVACAction.OFF),
        ({"currentMode": 4.0}, HVACAction.IDLE),
    ],
    ids=["open-window", "heating-up", "cooling-down", "off", "idle"],
)
async def test_the_action_comes_from_window_prepare_and_current_mode(
    hass: HomeAssistant,
    ready: MiniserverHarness,
    reported: dict[str, float],
    expected: HVACAction,
) -> None:
    """``climate.md`` §1.5: window idle, prepare 1 preheating, -1 cooling, off mode off, otherwise idle."""
    await _report(hass, ready, BATH, openWindow=0.0, prepareState=0.0, currentMode=0.0)

    await _report(hass, ready, BATH, **reported)

    assert _state(hass, BATH).attributes["hvac_action"] == expected


@pytest.mark.parametrize("temp_unit", [1], ids=["fahrenheit-house"])
async def test_a_fahrenheit_miniserver_reports_in_its_own_unit(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``msInfo.tempUnit = 1``: the native unit is °F and Home Assistant converts; a label "F" never flips one.

    "Bath Climate" carries a bare ``°`` and follows the Miniserver; "Hall Climate"
    carries ``°C Floor``, whose whole ``°C`` token decides Celsius (``foundation.md``
    §6, no ``"F" in fmt``).
    """
    await _set_up(hass, mock_config_entry, setup_integration)

    await _report(hass, loxone_harness, BATH, tempActual=68.0)
    await _report(hass, loxone_harness, HALL, tempActual=20.0)

    bath, hall = _state(hass, BATH), _state(hass, HALL)
    assert bath.attributes["temperature_unit"] == UnitOfTemperature.CELSIUS
    assert bath.attributes["current_temperature"] == 20
    assert (bath.attributes["min_temp"], bath.attributes["max_temp"]) == (5, 40)
    assert _entity(hass, BATH).native_temperature_unit == UnitOfTemperature.FAHRENHEIT
    assert _entity(hass, BATH).native_current_temperature == 68
    assert _entity(hass, HALL).native_temperature_unit == UnitOfTemperature.CELSIUS
    assert hall.attributes["current_temperature"] == 20


async def test_a_locked_controller_refuses_with_the_translated_error(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``jLocked.locked = 1`` → ``control_locked_by_visualisation``, nothing sent (``foundation.md`` §5)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _report(hass, loxone_harness, BATH, operatingMode=4.0)
    loxone_harness.push(BATH_LOCK, '{"locked":1,"reason":"x"}')
    await wait_until(lambda: _state(hass, BATH).attributes["locked"] is True)

    for service, data in (
        ("set_hvac_mode", {"hvac_mode": HVACMode.OFF}),
        ("set_temperature", {ATTR_TEMPERATURE: 21}),
        ("set_preset_mode", {"preset_mode": "Comfort"}),
    ):
        with pytest.raises(ServiceValidationError) as raised:
            await _call(hass, service, BATH, **data)
        assert raised.value.translation_key == "control_locked_by_visualisation"
    assert _writes(loxone_harness) == []


async def test_a_target_outside_the_range_is_refused_before_anything_is_sent(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The service checks the range; a direct caller meets the entity's own ``temperature_out_of_range``."""
    await _set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(ServiceValidationError):
        await _call(hass, "set_temperature", BATH, temperature=45)
    with pytest.raises(ServiceValidationError) as raised:
        await _entity(hass, BATH).async_set_temperature(temperature=45)

    assert raised.value.translation_key == "temperature_out_of_range"
    assert raised.value.translation_placeholders == {"temperature": "45", "min_temp": "5.0", "max_temp": "40.0"}
    assert _writes(loxone_harness) == []


async def test_a_failed_command_raises_command_failed(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A refused write reaches the caller as the translated ``HomeAssistantError``."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.inject(Fault.LL_CODE_477, route=f"jdev/sps/io/{BATH}")

    with pytest.raises(HomeAssistantError) as raised:
        await _call(hass, "turn_off", BATH)

    assert type(raised.value) is HomeAssistantError
    assert raised.value.translation_key == "command_failed"


# ------------------------------------------------------- legacy room controller


@pytest.mark.parametrize(
    ("service_mode", "mode", "expected"),
    [
        (1.0, 3.0, HVACMode.OFF),
        (0.0, 0.0, HVACMode.AUTO),
        (0.0, 1.0, HVACMode.AUTO),
        (0.0, 2.0, HVACMode.AUTO),
        (0.0, 3.0, HVACMode.HEAT),
        (0.0, 4.0, HVACMode.COOL),
        (0.0, 5.0, HVACMode.HEAT),
        (0.0, 6.0, HVACMode.COOL),
        (0.0, 9.0, HVACMode.OFF),
    ],
)
async def test_the_legacy_controller_reads_service_mode_first(
    hass: HomeAssistant,
    ready: MiniserverHarness,
    service_mode: float,
    mode: float,
    expected: HVACMode,
) -> None:
    """Service mode 1 is off whatever the mode says; 1/2 read auto; an unknown code reads off (§2)."""
    await _report(hass, ready, CELLAR, mode=7.0)

    await _report(hass, ready, CELLAR, serviceMode=service_mode, mode=mode)

    assert _state(hass, CELLAR).state == expected


async def test_the_legacy_controller_is_read_only_while_f4_is_open(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """No turn on/off; a mode or target write is refused naming the open check; nothing sent (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    attributes = _state(hass, CELLAR).attributes

    assert attributes["hvac_modes"] == [HVACMode.OFF, HVACMode.AUTO, HVACMode.HEAT]
    assert not attributes["supported_features"] & ClimateEntityFeature.TURN_OFF
    with pytest.raises(ServiceNotSupported):
        await _call(hass, "turn_off", CELLAR)
    for service, data in (("set_hvac_mode", {"hvac_mode": HVACMode.OFF}), ("set_temperature", {ATTR_TEMPERATURE: 20})):
        with pytest.raises(ServiceValidationError) as raised:
            await _call(hass, service, CELLAR, **data)
        assert raised.value.translation_key == "legacy_room_controller_unverified"
    assert _writes(loxone_harness) == []


async def test_the_legacy_write_table_round_trips_once_f4_passes(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The flag alone opens §2's table; every write reads back as the mode written (F#4, ``LC-A.11-4``)."""
    monkeypatch.setattr(climate, "LEGACY_ROOM_CONTROLLER_VERIFIED", True)
    await _set_up(hass, mock_config_entry, setup_integration)
    await _report(hass, loxone_harness, CELLAR, serviceMode=1.0, mode=0.0, currHeatTempIx=1.0)

    await _call(hass, "set_hvac_mode", CELLAR, hvac_mode=HVACMode.HEAT)
    await _report(hass, loxone_harness, CELLAR, serviceMode=0.0, mode=3.0)
    assert _state(hass, CELLAR).state == HVACMode.HEAT
    await _call(hass, "set_hvac_mode", CELLAR, hvac_mode=HVACMode.AUTO)
    await _report(hass, loxone_harness, CELLAR, mode=0.0)
    assert _state(hass, CELLAR).state == HVACMode.AUTO
    await _call(hass, "turn_off", CELLAR)
    await _report(hass, loxone_harness, CELLAR, serviceMode=1.0)
    assert _state(hass, CELLAR).state == HVACMode.OFF
    await _call(hass, "set_temperature", CELLAR, temperature=21)

    assert _writes(loxone_harness) == [
        f"{CELLAR}/service/0",
        f"{CELLAR}/mode/3",
        f"{CELLAR}/mode/0",
        f"{CELLAR}/service/1",
        f"{CELLAR}/settemp/1/21",
    ]


async def test_a_legacy_target_needs_a_reported_index(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without ``currHeatTempIx`` the target would land on an arbitrary temperature; it is refused (§2)."""
    monkeypatch.setattr(climate, "LEGACY_ROOM_CONTROLLER_VERIFIED", True)
    await _set_up(hass, mock_config_entry, setup_integration)
    await _report(hass, loxone_harness, CELLAR, currHeatTempIx="")

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "set_temperature", CELLAR, temperature=21)

    assert raised.value.translation_key == "legacy_target_index_unknown"
    assert _writes(loxone_harness) == []


# -------------------------------------------------------------------- AC unit


@pytest.mark.parametrize("dropped", [AC_STATES], ids=["nothing-reported"])
async def test_an_ac_unit_is_unknown_until_reported(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """No mode, no action before ``status``; an "on" unit without a reported mode has no mode yet (§3, §6)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    assert _state(hass, OFFICE_AC).state == STATE_UNKNOWN
    assert "hvac_action" not in _state(hass, OFFICE_AC).attributes

    await _report(hass, loxone_harness, OFFICE_AC, status=1.0)

    assert _state(hass, OFFICE_AC).state == STATE_UNKNOWN
    assert _state(hass, OFFICE_AC).attributes["hvac_action"] == HVACAction.IDLE


async def test_ac_modes_fan_and_swing_come_from_the_published_lists(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """Streamed or inline ``operatingmodes`` decide the modes; no ``fanspeeds``/``airflows``, no feature (§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    fan_swing = ClimateEntityFeature.FAN_MODE | ClimateEntityFeature.SWING_MODE

    office, attic = _state(hass, OFFICE_AC).attributes, _state(hass, ATTIC_AC).attributes

    assert office["hvac_modes"] == [HVACMode.OFF, HVACMode.AUTO, HVACMode.HEAT, HVACMode.COOL]
    assert office["fan_modes"] == ["Auto", "Low", "High"]
    assert office["swing_modes"] == ["Fixed", "Swing"]
    assert office["supported_features"] & fan_swing == fan_swing
    assert attic["hvac_modes"] == [HVACMode.OFF, HVACMode.HEAT, HVACMode.COOL, HVACMode.DRY]
    assert not attic["supported_features"] & fan_swing
    assert "fan_modes" not in attic
    garage = _state(hass, GARAGE_AC).attributes
    assert garage["supported_features"] & fan_swing == ClimateEntityFeature.FAN_MODE  # fan list only, no swing
    assert garage["fan_modes"] == ["Auto", "Low", "High"]
    # a published list that does not parse: the documented range without the optional dry and fan-only
    assert _state(hass, CABIN_AC).attributes["hvac_modes"] == [
        HVACMode.OFF,
        HVACMode.AUTO,
        HVACMode.HEAT,
        HVACMode.COOL,
    ]


async def test_ac_reads_mode_action_fan_swing_and_target(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``status``/``mode`` through the library's tables, the list names, ``targetTemperature`` (§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _report(hass, loxone_harness, OFFICE_AC, status=1.0, mode=3.0, fan=3.0, ventMode=5.0, targetTemperature=22.5)

    state = _state(hass, OFFICE_AC)
    assert state.state == HVACMode.COOL
    assert state.attributes["hvac_action"] == HVACAction.COOLING
    assert (state.attributes["fan_mode"], state.attributes["swing_mode"]) == ("High", "Swing")
    assert state.attributes["temperature"] == 22.5
    assert (state.attributes["operating_mode"], state.attributes["operating_mode_name"]) == (3, "Cooling")
    await _report(hass, loxone_harness, OFFICE_AC, status=0.0)
    assert (_state(hass, OFFICE_AC).state, _state(hass, OFFICE_AC).attributes["hvac_action"]) == ("off", "off")


async def test_ac_writes(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``on`` + ``setMode``, ``off``, ``setTarget``, ``setFan``/``setAirDir`` by the list's own ids (§3) [D p. 153]."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _report(hass, loxone_harness, OFFICE_AC, minTemp=-10.0, maxTemp=30.0)

    await _call(hass, "set_hvac_mode", OFFICE_AC, hvac_mode=HVACMode.HEAT)
    await _call(hass, "set_hvac_mode", OFFICE_AC, hvac_mode=HVACMode.OFF)
    await _call(hass, "turn_on", OFFICE_AC)
    await _call(hass, "turn_off", OFFICE_AC)
    await _call(hass, "set_temperature", OFFICE_AC, temperature=0)
    await _call(hass, "set_fan_mode", OFFICE_AC, fan_mode="High")
    await _call(hass, "set_swing_mode", OFFICE_AC, swing_mode="Swing")

    assert _writes(loxone_harness) == [
        f"{OFFICE_AC}/on",
        f"{OFFICE_AC}/setMode/2",
        f"{OFFICE_AC}/off",
        f"{OFFICE_AC}/on",
        f"{OFFICE_AC}/off",
        f"{OFFICE_AC}/setTarget/0",
        f"{OFFICE_AC}/setFan/3",
        f"{OFFICE_AC}/setAirDir/5",
    ]


async def test_ac_refuses_a_mode_it_does_not_publish(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``dry`` is not in the Office unit's list; a direct call is ``mode_not_supported``, nothing sent."""
    await _set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(ServiceValidationError) as raised:
        await _entity(hass, OFFICE_AC).async_set_hvac_mode(HVACMode.DRY)
    assert raised.value.translation_key == "mode_not_supported"
    with pytest.raises(ServiceValidationError) as raised:
        await _entity(hass, OFFICE_AC).async_set_fan_mode("Turbo")
    assert raised.value.translation_key == "mode_not_supported"
    assert _writes(loxone_harness) == []


async def test_ac_limits_come_from_the_unit_once_reported(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``minTemp``/``maxTemp`` (15.3+) replace the fallback span [D p. 152]; an unknown mode code is kept out."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _report(hass, loxone_harness, OFFICE_AC, minTemp=0.0, maxTemp=0.0)
    assert (_entity(hass, OFFICE_AC).min_temp, _entity(hass, OFFICE_AC).max_temp) == (5, 40)  # no span: fallback
    await _report(hass, loxone_harness, OFFICE_AC, minTemp=16.0, maxTemp=30.0, status=1.0, mode=2.0)
    await _report(hass, loxone_harness, OFFICE_AC, mode=9.0)

    state = _state(hass, OFFICE_AC)
    assert (state.attributes["min_temp"], state.attributes["max_temp"]) == (16, 30)
    assert state.state == HVACMode.HEAT


# ------------------------------------------------------------------ snapshot


async def test_every_climate_entity(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    snapshot: SnapshotAssertion,
) -> None:
    """Registry entry and state of every climate entity."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _report(
        hass, loxone_harness, BATH, tempActual=21.5, operatingMode=0.0, activeMode=1.0, comfortTemperature=21.0
    )
    await _report(hass, loxone_harness, OFFICE_AC, status=1.0, mode=1.0, fan=1.0, ventMode=1.0)

    await snapshot_platform(hass, er.async_get(hass), snapshot, mock_config_entry.entry_id)


@pytest.mark.skipif(
    not HA_STORES_2026_12_CAPABILITIES,
    reason="core#191531 moved the climate temperature unit into the capability attributes for Home Assistant 2026.12",
)
@pytest.mark.usefixtures("ready")
async def test_home_assistant_2026_12_stores_the_temperature_unit_in_the_registry_capabilities(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
) -> None:
    """Pin what HA 2026.12 really stores (core#191531, [D] installed source 2026.12.0b3).

    The snapshot tests normalize this attribute away on purpose
    (``tests/snapshot_compat.py``); this test is why that list cannot rot:
    if a future core moves or renames the attribute, it fails here.
    """
    await _report(
        hass, loxone_harness, BATH, tempActual=21.5, operatingMode=0.0, activeMode=1.0, comfortTemperature=21.0
    )
    registry_entry = er.async_get(hass).async_get(_entity_id(hass, BATH))
    assert registry_entry is not None
    assert registry_entry.capabilities is not None
    assert registry_entry.capabilities[CLIMATE_TEMPERATURE_UNIT] == UnitOfTemperature.CELSIUS


@pytest.mark.skipif(
    HA_STORES_2026_12_CAPABILITIES,
    reason="before core#191531 (Home Assistant 2026.12) the climate capability attributes carried no unit",
)
@pytest.mark.usefixtures("ready")
async def test_home_assistant_2026_11_keeps_the_unit_out_of_the_registry_capabilities(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
) -> None:
    """Pin the floor behaviour the 2026.12 pin above contrasts with (core#191531, [D] installed source 2026.11.0)."""
    await _report(
        hass, loxone_harness, BATH, tempActual=21.5, operatingMode=0.0, activeMode=1.0, comfortTemperature=21.0
    )
    registry_entry = er.async_get(hass).async_get(_entity_id(hass, BATH))
    assert registry_entry is not None
    assert registry_entry.capabilities is not None
    assert CLIMATE_TEMPERATURE_UNIT not in registry_entry.capabilities
    assert ClimateEntityCapabilityAttribute.HVAC_MODES in registry_entry.capabilities


# ------------------------------------------------------------------- helpers


def test_the_helpers_keep_unknown_unknown() -> None:
    """``None`` and text that is no number stay unknown; 0 is a value; offsets are deviations (``LC-I.G11-1``)."""
    assert climate.number(None) is None
    assert climate.number("x") is None
    assert climate.number(0.0) == 0
    assert climate.code(2.5) is None
    assert climate.economy_targets(21.0, None, 3.0, 2.0) == (18.0, 23.0)
    assert climate.economy_targets(None, 24.0, 3.0, 2.0) == (None, 26.0)
    assert climate.irc_targets(None, {}) == (None, None)
    assert climate.irc_action({}) is None
    assert climate.is_overridden({}) is False
    assert climate.ac_known_mode(None) is False


async def test_a_controller_without_a_range_shows_no_range(
    hass: HomeAssistant,
    ready: MiniserverHarness,
) -> None:
    """A heat-only single-comfort controller has no low/high pair, even in a comfort window (§1.3)."""
    await _report(hass, ready, HALL, activeMode=1.0, comfortTemperature=21.0)

    entity = _entity(hass, HALL)
    assert (entity.native_target_temperature_low, entity.native_target_temperature_high) == (None, None)


async def test_unsupported_names_are_refused_before_anything_is_sent(
    hass: HomeAssistant,
    ready: MiniserverHarness,
) -> None:
    """An unknown preset and an AC ``heat_cool`` (no AC code) are ``mode_not_supported`` when called directly."""
    with pytest.raises(ServiceValidationError) as raised:
        await _entity(hass, BATH).async_set_preset_mode("Holiday")
    assert raised.value.translation_key == "mode_not_supported"
    with pytest.raises(ServiceValidationError) as raised:
        await _entity(hass, OFFICE_AC).async_set_hvac_mode(HVACMode.HEAT_COOL)
    assert raised.value.translation_key == "mode_not_supported"
    assert climate.ac_mode_code(HVACMode.HEAT_COOL) is None
    assert _writes(ready) == []


async def test_a_mode_alongside_a_target_on_the_legacy_controller_and_the_ac_unit(
    hass: HomeAssistant,
    ready: MiniserverHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``hvac_mode`` with a target: the mode first, then the target; a mode alone sends only the mode."""
    monkeypatch.setattr(climate, "LEGACY_ROOM_CONTROLLER_VERIFIED", True)
    await _report(hass, ready, CELLAR, serviceMode=0.0, mode=0.0, currHeatTempIx=1.0)

    await _call(hass, "set_temperature", CELLAR, hvac_mode=HVACMode.HEAT, temperature=21)
    await _entity(hass, CELLAR).async_set_temperature(hvac_mode=HVACMode.AUTO)
    await _call(hass, "set_temperature", OFFICE_AC, hvac_mode=HVACMode.COOL, temperature=22)
    await _entity(hass, OFFICE_AC).async_set_temperature(hvac_mode=HVACMode.OFF)

    assert _writes(ready) == [
        f"{CELLAR}/mode/3",
        f"{CELLAR}/settemp/1/21",
        f"{CELLAR}/mode/0",
        f"{OFFICE_AC}/on",
        f"{OFFICE_AC}/setMode/3",
        f"{OFFICE_AC}/setTarget/22",
        f"{OFFICE_AC}/off",
    ]
