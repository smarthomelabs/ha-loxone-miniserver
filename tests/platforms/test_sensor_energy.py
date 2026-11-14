"""The energy blocks on the ``sensor`` platform (WP-B.12, ``docs/spec/entities/sensor.md`` §2).

Real ``hass``, the library's fake Miniserver, the fixture house plus
``tests/fixtures/controls/B.12.json`` — every value and name synthetic, the uuid
family ``…f0xx``:

* **Grid Meter** (``Meter``, bidirectional): ``actual`` / ``total`` / ``totalNeg``,
  each with its own format detail, plus the eight period totals;
* **Battery Store Meter** (``Meter``, storage): ``storage`` with
  ``storageMax`` 12000 (§2.2);
* **Cellar Counter** (``Meter``, free-form ``Module Meter``): ``totalNeg`` with no
  ``totalFormatNeg``, and a ``storage`` register with no ``storageMax``;
* **Attic Meter** (``Meter``): no format detail at all — the ``%.1f`` tail of the
  documented chain, which carries no unit;
* **Loft Meter** (``Meter``, ``type: legacy``): the document's label for old
  meter objects, which §2.1 shows on the device card;
* **Yard Meter** (``Meter``, bidirectional) and **Broken Store Meter** (``Meter``,
  storage, ``storageMax`` of -1): each carries a ``storage`` register with a
  ``storageMax`` that makes it **no** state of charge (§2.2);
* **Energy Manager** / **Attic Manager** (``EnergyManager2``): the first also
  advertises the four Meter registers the legacy loop used to run here (§2.6 -
  those cards must not come back), the second carries ``MaxSpwrLocked``;
* **Old Energy Manager** (``EnergyManager``) and **Energy Flow**
  (``EnergyFlowMonitor``): supported blocks with no sensor in 1.0;
* **Backup Unit** (``PowerUnit``): three advertised ``CP`` states of the
  documented seven, plus the ``fuse`` / ``deviceInfo`` bitmasks;
* **Car Wallbox** (``Wallbox``, the alias spelling, rate price format) and
* **Garage Wallbox** (``Wallbox2``, bare-currency format).

The fake starts **without** any of these states, so every energy sensor begins
unknown and each test pushes what it needs (``foundation.md`` §3).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

import pytest
from custom_components.loxone_miniserver import energy, registry
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import STATE_UNKNOWN, EntityCategory, Platform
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

GRID, GRID_ACTUAL, GRID_TOTAL, GRID_NEG = P + "f001", P + "f002", P + "f003", P + "f004"
GRID_DAY, GRID_NEG_WEEK = P + "f005", P + "f00a"
STORE, STORE_STORAGE = P + "f011", P + "f014"
CELLAR_METER, CELLAR_TOTAL, CELLAR_NEG, CELLAR_STORAGE = P + "f021", P + "f022", P + "f024", P + "f023"
YARD_METER, YARD_TOTAL, YARD_STORAGE = P + "f0e1", P + "f0e2", P + "f0e3"
BROKEN_STORE, BROKEN_STORAGE = P + "f0f1", P + "f0f2"
LOFT_METER, LOFT_ACTUAL, LOFT_TOTAL = P + "f0f4", P + "f0f5", P + "f0f6"
ATTIC_METER, ATTIC_ACTUAL, ATTIC_TOTAL = P + "f0a1", P + "f0a2", P + "f0a3"

EM2, EM2_GPWR, EM2_SSOC, EM2_MINSOC, EM2_MAXSPWR = P + "f031", P + "f032", P + "f035", P + "f036", P + "f037"
#: The four Meter registers this block advertises and never pushes (§2.6).
EM2_FICTION: Final = (P + "f039", P + "f03a", P + "f03b", P + "f03c")

EM2_LOCKED, LOCKED_GPWR, LOCKED_MAXSPWR = P + "f041", P + "f042", P + "f043"
EM1, EM1_LOADS = P + "f051", P + "f052"

UNIT, UNIT_OUT, UNIT_CP1, UNIT_CP2, UNIT_CP3 = P + "f061", P + "f062", P + "f063", P + "f064", P + "f065"
UNIT_SOC, UNIT_SUPPLY, UNIT_FUSE, UNIT_INFO = P + "f066", P + "f067", P + "f068", P + "f069"

WALLBOX, WALLBOX_ACTUAL, WALLBOX_TOTAL, WALLBOX_LIMIT = P + "f071", P + "f072", P + "f073", P + "f074"
WALLBOX_PRICE_HOUR, WALLBOX_PRICE_KWH, WALLBOX_SESSION = P + "f075", P + "f076", P + "f077"
WALLBOX_NEG, WALLBOX_STORAGE = P + "f078", P + "f079"

WALLBOX2, WALLBOX2_ACTUAL, WALLBOX2_PRICE = P + "f081", P + "f082", P + "f085"
WALLBOX2_SESSION = P + "f086"
BIKE, BIKE_ACTUAL, BIKE_PRICE = P + "f0b1", P + "f0b2", P + "f0b3"

EFM, EFM_GRID_STATE, EFM_CHILD_STATE = P + "f091", P + "f093", P + "f095"
PLAIN_UNIT, PLAIN_OUT, PLAIN_SOC = P + "f0c1", P + "f0c2", P + "f0c3"

#: The wallbox ``session`` document of the fake: Unix seconds, a synthetic driver.
SESSION_JSON: Final = (
    '{"connect":1730000000,"disconnect":0,"start":1730000100,"energy":4.2,"power":7.4,'
    '"user":"Synthetic Driver","price":-1337,"extAuthority":""}'
)


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The fixture house plus the WP-B.12 overlay, whose states all start with no value."""
    document = loxapp3_with("B.12")
    states = {uuid: value for uuid, value in initial_states(document).items() if not uuid.startswith(P + "f")}
    return loxone_fake_config_factory(document, states=states)


async def _set_up(hass: HomeAssistant, entry: MockConfigEntry, setup_integration: SetupIntegration) -> None:
    await setup_integration(hass, entry, platforms=[Platform.SENSOR])


def _entity_id(hass: HomeAssistant, uid: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, uid)
    assert entity_id is not None, uid
    return entity_id


def _state(hass: HomeAssistant, uid: str) -> State:
    state = hass.states.get(_entity_id(hass, uid))
    assert state is not None, uid
    return state


def _entity(hass: HomeAssistant, uid: str) -> Any:
    entity = hass.data[str(Platform.SENSOR)].get_entity(_entity_id(hass, uid))
    assert entity is not None, uid
    return entity


def _registered(hass: HomeAssistant, uid: str) -> er.RegistryEntry:
    entry = er.async_get(hass).async_get(_entity_id(hass, uid))
    assert entry is not None
    return entry


def _built(hass: HomeAssistant, uid: str) -> bool:
    return er.async_get(hass).async_get_entity_id("sensor", DOMAIN, uid) is not None


def _names(hass: HomeAssistant, entry: MockConfigEntry, *prefixes: str) -> list[str]:
    """The names of this entry's sensors whose unique id starts with one of ``prefixes``."""
    entries = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    return sorted(
        str(item.original_name)
        for item in entries
        if item.unique_id is not None and item.unique_id.startswith(prefixes)
    )


def _precision(hass: HomeAssistant, uid: str) -> int | None:
    options = _registered(hass, uid).options
    if options is None:
        return None
    precision: int = options["sensor"]["suggested_display_precision"]
    return precision


async def _push_quiet(hass: HomeAssistant, harness: MiniserverHarness, uuid: str, value: float | str) -> None:
    """Push a value that need not move the state (unknown may legitimately stay unknown)."""
    if isinstance(value, str):
        harness.push_text(uuid, value)
    else:
        harness.push(uuid, value)
    await hass.async_block_till_done()


async def _push(hass: HomeAssistant, harness: MiniserverHarness, uid: str, uuid: str, value: float | str) -> State:
    """Push one value and wait until the sensor ``uid`` wrote a new state."""
    before = _state(hass, uid)
    if isinstance(value, str):
        harness.push_text(uuid, value)
    else:
        harness.push(uuid, value)
    await wait_until(lambda: _state(hass, uid).last_updated != before.last_updated)
    return _state(hass, uid)


# ------------------------------------------------------------------- §2.1 the Meter registers


@pytest.mark.parametrize(
    ("uuid", "value", "unit", "device_class", "state_class", "precision"),
    [
        pytest.param(GRID_ACTUAL, 3.5, "kW", SensorDeviceClass.POWER, SensorStateClass.MEASUREMENT, 2, id="actual"),
        pytest.param(
            GRID_TOTAL, 12.0, "kWh", SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING, 1, id="total"
        ),
        pytest.param(
            GRID_NEG, 4.0, "kWh", SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING, 3, id="total-neg-format"
        ),
        pytest.param(
            CELLAR_TOTAL, 9.0, "kWh", SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING, 2, id="cellar-total"
        ),
        pytest.param(
            CELLAR_NEG,
            1.5,
            "kWh",
            SensorDeviceClass.ENERGY,
            SensorStateClass.TOTAL_INCREASING,
            2,
            id="total-neg-falls-back",
        ),
    ],
)
async def test_a_meter_register_reads_its_own_format_detail(  # noqa: PLR0913 - the fixtures plus five parameters
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    uuid: str,
    value: float,
    unit: str,
    device_class: SensorDeviceClass,
    state_class: SensorStateClass,
    precision: int,
) -> None:
    """Unit and precision from the register's format detail, classes from its role (§2.1) [O 2026-09-10]."""
    await _set_up(hass, mock_config_entry, setup_integration)

    state = await _push(hass, loxone_harness, uuid, uuid, value)

    entity = _entity(hass, uuid)
    assert state.state == str(value)
    assert (entity.native_unit_of_measurement, entity.device_class, entity.state_class) == (
        unit,
        device_class,
        state_class,
    )
    assert _precision(hass, uuid) == precision


async def test_a_missing_format_detail_is_a_plain_number(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """No format detail at all: the ``%.1f`` default carries no unit, so no device class either (§2.1, LC-B.12-1)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _push(hass, loxone_harness, ATTIC_ACTUAL, ATTIC_ACTUAL, 2.0)
    total = await _push(hass, loxone_harness, ATTIC_TOTAL, ATTIC_TOTAL, 8.0)

    actual = _entity(hass, ATTIC_ACTUAL)
    assert (actual.native_unit_of_measurement, actual.device_class) == (None, None)
    assert actual.state_class is SensorStateClass.MEASUREMENT
    assert (_entity(hass, ATTIC_TOTAL).native_unit_of_measurement, _entity(hass, ATTIC_TOTAL).device_class) == (
        None,
        None,
    )
    assert _entity(hass, ATTIC_TOTAL).state_class is SensorStateClass.TOTAL_INCREASING
    assert "unit_of_measurement" not in total.attributes


async def test_the_period_totals_are_registered_disabled(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """The four totals per direction restate the running total: off by default (§2.1, LC-R.5a-11)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert _registered(hass, GRID_DAY).disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert _registered(hass, GRID_NEG_WEEK).disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert _registered(hass, GRID_TOTAL).disabled_by is None


async def test_a_meter_named_after_a_meter_still_reports_power_on_actual(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Classes come from the register's role, never from the block's wording (§2.1 versus §1.2)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _push(hass, loxone_harness, GRID_ACTUAL, GRID_ACTUAL, 1.0)

    assert _entity(hass, GRID_ACTUAL).device_class is SensorDeviceClass.POWER


@pytest.mark.parametrize(
    ("uid", "model"),
    [
        pytest.param(GRID, "Meter", id="bidirectional"),
        pytest.param(STORE, "Meter", id="storage"),
        pytest.param(CELLAR_METER, "Module Meter Meter", id="free-form-text"),
        pytest.param(LOFT_METER, "Legacy Meter", id="legacy-label"),
    ],
)
async def test_the_meter_device_model_follows_its_type_text(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    uid: str,
    model: str,
) -> None:
    """§2.1: the control type, or the block's own ``details.type`` text plus ``Meter``.

    The composition is literal and the rest of the text is kept as the block
    spells it: the string sits on the device card. [I] the exact spelling is
    ``LC-R.5a-11``.
    """
    await _set_up(hass, mock_config_entry, setup_integration)

    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, uid), mock_config_entry.entry_id)
    assert device is not None, uid

    assert device.model == model


# ---------------------------------------------------------------------- §2.2 the storage register


async def test_the_storage_register_is_a_battery_level(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """``storage`` over ``storageMax``: battery, measurement, % - never energy (§2.2) [D formula]."""
    await _set_up(hass, mock_config_entry, setup_integration)

    state = await _push(hass, loxone_harness, STORE_STORAGE, STORE_STORAGE, 3000.0)

    entity = _entity(hass, STORE_STORAGE)
    assert state.state == "25.0"
    assert (entity.native_unit_of_measurement, entity.device_class, entity.state_class) == (
        "%",
        SensorDeviceClass.BATTERY,
        SensorStateClass.MEASUREMENT,
    )


async def test_an_over_full_storage_is_reported_as_it_arrives(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The percentage is never clamped: an over-full storage reads above 100 % (§2.2) [D]."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert (await _push(hass, loxone_harness, STORE_STORAGE, STORE_STORAGE, 15000.0)).state == "125.0"


async def test_a_storage_without_a_maximum_is_a_plain_number(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """No ``storageMax``: the raw value in its own format unit, with no device class (§2.2)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    state = await _push(hass, loxone_harness, CELLAR_STORAGE, CELLAR_STORAGE, 7.5)

    entity = _entity(hass, CELLAR_STORAGE)
    assert state.state == "7.5"
    assert (entity.native_unit_of_measurement, entity.device_class, entity.state_class) == (
        "kWh",
        None,
        SensorStateClass.MEASUREMENT,
    )


async def test_a_storage_register_on_a_plain_meter_is_no_level(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """§2.2: ``storage`` with a ``storageMax`` on a **bidirectional** meter stays a plain number.

    A battery card here would claim a state of charge the block never reported,
    so the type check is the whole point of this test: the same ``storageMax``
    on the storage meter above is a percentage.
    """
    await _set_up(hass, mock_config_entry, setup_integration)

    state = await _push(hass, loxone_harness, YARD_STORAGE, YARD_STORAGE, 2000.0)

    entity = _entity(hass, YARD_STORAGE)
    assert state.state == "2000.0"
    assert (entity.native_unit_of_measurement, entity.device_class, entity.state_class) == (
        "kWh",
        None,
        SensorStateClass.MEASUREMENT,
    )
    assert _registered(hass, YARD_STORAGE).original_name == "Level"


async def test_a_negative_storage_maximum_is_no_level(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """A negative ``storageMax`` divides nothing: the raw value, no percentage, no class (§2.2)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    state = await _push(hass, loxone_harness, BROKEN_STORAGE, BROKEN_STORAGE, 42.0)

    entity = _entity(hass, BROKEN_STORAGE)
    assert state.state == "42.0"
    assert (entity.native_unit_of_measurement, entity.device_class, entity.state_class) == (
        "%",
        None,
        SensorStateClass.MEASUREMENT,
    )


async def test_only_a_storage_meter_with_a_usable_maximum_is_a_level(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """The helper that decides §2.2 needs the block type **and** a positive maximum."""
    await _set_up(hass, mock_config_entry, setup_integration)

    controls = mock_config_entry.runtime_data.structure.all_controls

    assert energy.storage_is_a_level(controls[STORE]) is True
    assert energy.storage_is_a_level(controls[YARD_METER]) is False  # bidirectional
    assert energy.storage_is_a_level(controls[BROKEN_STORE]) is False  # storageMax -1
    assert energy.storage_is_a_level(controls[CELLAR_METER]) is False  # free-form type, no maximum
    assert energy.storage_is_a_level(controls[ATTIC_METER]) is False


# --------------------------------------------------------------------- §2.3 EnergyManager and its v2


async def test_the_energy_manager2_reports_its_documented_powers(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Grid / Provided / Consumed power: kW, power, measurement; a negative power is a reading (§2.3) [D p. 61]."""
    await _set_up(hass, mock_config_entry, setup_integration)

    grid = await _push(hass, loxone_harness, EM2_GPWR, EM2_GPWR, -2.4)

    entity = _entity(hass, EM2_GPWR)
    assert grid.state == "-2.4"
    assert (entity.native_unit_of_measurement, entity.device_class, entity.state_class) == (
        "kW",
        SensorDeviceClass.POWER,
        SensorStateClass.MEASUREMENT,
    )


async def test_the_state_of_charge_is_a_battery_level(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """``Ssoc`` is a storage percentage: battery, measurement, % (§2.3)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert (await _push(hass, loxone_harness, EM2_SSOC, EM2_SSOC, 64.0)).state == "64.0"
    assert _entity(hass, EM2_SSOC).device_class is SensorDeviceClass.BATTERY


async def test_the_energy_manager_limits_are_diagnostic_and_off(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """``MinSoc`` and ``MaxSpwr`` are configuration values: diagnostic and disabled by default (§2.3)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert _registered(hass, EM2_MINSOC).entity_category is EntityCategory.DIAGNOSTIC
    assert _registered(hass, EM2_MINSOC).disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert _registered(hass, EM2_MAXSPWR).disabled_by is er.RegistryEntryDisabler.INTEGRATION


async def test_a_locked_maximum_power_is_not_offered(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """``MaxSpwrLocked`` says the block will not take it, so the card is not offered at all (§2.3)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert _built(hass, LOCKED_MAXSPWR) is False
    assert _built(hass, LOCKED_GPWR) is True


# ------------------------------------------------------- §2.6-§2.7 what the spec refuses to build


async def test_the_meter_register_table_is_never_run_over_the_other_blocks(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """The legacy loop's cards on an ``EnergyManager2`` could never receive a value (§2.6)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert [_built(hass, uid) for uid in EM2_FICTION] == [False, False, False, False]
    assert _built(hass, EM2_GPWR) is True


async def test_the_wallbox_has_no_export_and_no_storage_card(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """Only ``actual`` + ``total`` of the Meter registers exist on a wallbox (§2.5) [D p. 41]."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert [_built(hass, WALLBOX_NEG), _built(hass, WALLBOX_STORAGE)] == [False, False]
    assert _built(hass, WALLBOX_TOTAL) is True


async def test_a_wallbox_without_a_session_state_still_reports_power(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The session document is an extra, not a condition: without it the power card stays (§2.5, §2.7)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    actual = await _push(hass, loxone_harness, BIKE_ACTUAL, BIKE_ACTUAL, 2.5)

    assert actual.state == "2.5"
    assert "session" not in actual.attributes


async def test_no_entity_is_invented_for_the_states_the_spec_leaves_out(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """`connected`, `active`, `mode`, `loadshed`: states the block carries and §2.3 and §2.5 give no row.

    Their binary sensors are not in 1.0 (`binary_sensor.md`, WP-B.13) and the
    limitation mode is a write, out of scope (post-1.0) — so the sensor inventory
    of these two blocks is exactly the rows of their section.
    """
    await _set_up(hass, mock_config_entry, setup_integration)

    assert _names(hass, mock_config_entry, P + "f03") == [
        "Consumed Power",
        "Grid Power",
        "Maximum Power",
        "Minimum State of Charge",
        "Provided Power",
        "State of Charge",
    ]
    assert _names(hass, mock_config_entry, P + "f07") == [
        "Actual",
        "Charge Power Limit",
        "Price per Hour",
        "Price per kWh",
        "Total",
    ]


async def test_the_blocks_without_a_sensor_in_1_0_are_supported_but_empty(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """``EnergyManager`` and ``EnergyFlowMonitor`` build nothing and are not unsupported (§2.3, §2.7)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    unmatched = {
        control.uuid_action for control in registry.unmatched_controls(mock_config_entry.runtime_data.structure)
    }

    assert _built(hass, EM1_LOADS) is False
    assert _built(hass, EFM_GRID_STATE) is False
    assert _built(hass, EFM_CHILD_STATE) is False
    assert not {EM1, EFM} & unmatched


# ----------------------------------------------------------------------------- §2.4 the PowerUnit


async def test_one_charge_power_sensor_per_advertised_output(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """Three advertised ``CP`` states of the documented seven: three cards, not seven (§2.4) [D p. 143]."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert [_built(hass, uid) for uid in (UNIT_CP1, UNIT_CP2, UNIT_CP3)] == [True, True, True]
    assert _names(hass, mock_config_entry, P + "f06") == [
        "Battery",
        "Charge Power 1",
        "Charge Power 2",
        "Charge Power 3",
        "Output Power",
        "Supply Time Remaining",
    ]


async def test_supply_time_remaining_is_the_moment_the_backup_ends(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The value is the end of the backup supply as Unix seconds, shown as a timestamp (§2.4) [D p. 143]."""
    await _set_up(hass, mock_config_entry, setup_integration)

    state = await _push(hass, loxone_harness, UNIT_SUPPLY, UNIT_SUPPLY, 1_730_000_000.0)

    entity = _entity(hass, UNIT_SUPPLY)
    assert state.state == "2024-10-27T03:33:20+00:00"
    assert entity.device_class is SensorDeviceClass.TIMESTAMP
    assert entity.state_class is None


async def test_supply_time_zero_is_unknown_and_not_1970(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """0 is the documented "unknown / not applicable" sentinel: no 1970 card (§2.4) [D p. 143]."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _push(hass, loxone_harness, UNIT_SUPPLY, UNIT_SUPPLY, 1_730_000_000.0)

    assert (await _push(hass, loxone_harness, UNIT_SUPPLY, UNIT_SUPPLY, 0.0)).state == STATE_UNKNOWN


async def test_the_power_unit_bitmasks_are_attributes(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """``fuse`` and ``deviceInfo`` are decoded attributes on the output power, never numbers (§2.4, §2.7)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _push(hass, loxone_harness, UNIT_OUT, UNIT_OUT, 4.0)
    await _push(hass, loxone_harness, UNIT_OUT, UNIT_FUSE, 5.0)
    out = await _push(hass, loxone_harness, UNIT_OUT, UNIT_INFO, 5.0)

    assert out.attributes["fuse_outputs"] == [1, 3]
    assert out.attributes["device_info_flags"] == ["BACKUP_MODE_ACTIVE", "BATTERY_MISSING"]
    assert _built(hass, UNIT_FUSE) is False
    assert _built(hass, UNIT_INFO) is False


# ------------------------------------------------------------------------------ §2.5 the wallboxes


async def test_a_power_unit_without_bitmasks_keeps_its_cards(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The bitmasks are attribute sources, not a condition for the reading: no `fuse` state, still a card (§2.4)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    out = await _push(hass, loxone_harness, PLAIN_OUT, PLAIN_OUT, 2.0)

    assert "fuse_outputs" not in out.attributes
    assert "device_info_flags" not in out.attributes
    assert _entity(hass, PLAIN_SOC).device_class is SensorDeviceClass.BATTERY


async def test_the_wallbox_alias_builds_its_rows(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The short ``Wallbox`` spelling is the same block; ``limit`` is a power (§2.5) [D alias, p. 41]."""
    await _set_up(hass, mock_config_entry, setup_integration)

    limit = await _push(hass, loxone_harness, WALLBOX_LIMIT, WALLBOX_LIMIT, 11.0)

    assert limit.state == "11.0"
    assert _entity(hass, WALLBOX_LIMIT).native_unit_of_measurement == "kW"
    assert _entity(hass, WALLBOX_ACTUAL).device_class is SensorDeviceClass.POWER


@pytest.mark.parametrize(
    ("uid", "unit", "device_class", "state_class"),
    [
        pytest.param(WALLBOX_PRICE_KWH, None, None, SensorStateClass.MEASUREMENT, id="rate-format"),
        pytest.param(WALLBOX2_PRICE, "€", SensorDeviceClass.MONETARY, SensorStateClass.TOTAL, id="bare-currency"),
    ],
)
async def test_a_price_is_only_monetary_for_a_bare_currency(  # noqa: PLR0913 - the fixtures plus four parameters
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    uid: str,
    unit: str | None,
    device_class: SensorDeviceClass | None,
    state_class: SensorStateClass | None,
) -> None:
    """A rate price carries no class and no unit; a bare currency does (§2.5, LC-I.F9-6) [I spellings]."""
    await _set_up(hass, mock_config_entry, setup_integration)

    entity = _entity(hass, uid)

    assert (entity.native_unit_of_measurement, entity.device_class, entity.state_class) == (
        unit,
        device_class,
        state_class,
    )


@pytest.mark.parametrize(
    ("lox_format", "unit", "device_class", "state_class"),
    [
        pytest.param("%.2f€", "€", SensorDeviceClass.MONETARY, SensorStateClass.TOTAL, id="bare-symbol"),
        pytest.param("%.2f€ ", "€", SensorDeviceClass.MONETARY, SensorStateClass.TOTAL, id="padded-symbol"),
        pytest.param("%.2f EUR", "EUR", SensorDeviceClass.MONETARY, SensorStateClass.TOTAL, id="bare-iso-code"),
        pytest.param("%.3f€/kWh", None, None, SensorStateClass.MEASUREMENT, id="rate"),
        pytest.param("%.2f € / kWh", None, None, SensorStateClass.MEASUREMENT, id="currency-then-rate"),
        pytest.param("%.2f EUR pro h", None, None, SensorStateClass.MEASUREMENT, id="iso-code-then-text"),
        pytest.param("%.2f eur", None, None, SensorStateClass.MEASUREMENT, id="lower-case-code"),
    ],
)
def test_only_a_whole_currency_unit_makes_a_price_monetary(
    lox_format: str,
    unit: str | None,
    device_class: SensorDeviceClass | None,
    state_class: SensorStateClass,
) -> None:
    """§2.5: the **whole** unit text has to be the currency, not merely start with it."""
    row = energy.price_format(lox_format)

    assert (row.native_unit, row.device_class, row.state_class) == (unit, device_class, state_class)


async def test_the_documented_price_sentinel_is_no_value(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """-1337 means "no price identifier": unknown, never -1337 and never 0 (§2.5) [D]."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _push(hass, loxone_harness, WALLBOX2_PRICE, WALLBOX2_PRICE, 0.31)

    assert (await _push(hass, loxone_harness, WALLBOX2_PRICE, WALLBOX2_PRICE, -1337.0)).state == STATE_UNKNOWN


async def test_a_price_without_any_format_detail_is_a_plain_number(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """No `details.format` at all: still no class and no unit — a currency is never invented (§2.5, LC-I.F9-6)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    price = await _push(hass, loxone_harness, BIKE_PRICE, BIKE_PRICE, 0.4)

    entity = _entity(hass, BIKE_PRICE)
    assert price.state == "0.4"
    assert (entity.native_unit_of_measurement, entity.device_class) == (None, None)
    assert entity.state_class is SensorStateClass.MEASUREMENT


async def test_the_charging_session_is_an_attribute(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The wallbox ``session`` document rides the power sensor as one attribute (§2.5, §2.7)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _push(hass, loxone_harness, WALLBOX_ACTUAL, WALLBOX_ACTUAL, 7.4)
    actual = await _push(hass, loxone_harness, WALLBOX_ACTUAL, WALLBOX_SESSION, SESSION_JSON)

    session = actual.attributes["session"]
    assert session["energy"] == 4.2
    assert session["price"] is None
    assert session["start"] == "2024-10-27T03:35:00+00:00"
    assert _built(hass, WALLBOX_SESSION) is False


async def test_a_wallbox_without_a_session_document_has_no_session_attribute(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """A payload that is not the documented object is no session, not a half-read one (§2.5) [D]."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _push(hass, loxone_harness, WALLBOX2_ACTUAL, WALLBOX2_ACTUAL, 3.0)
    await _push_quiet(hass, loxone_harness, WALLBOX2_SESSION, "not json")
    await _push(hass, loxone_harness, WALLBOX2_ACTUAL, WALLBOX2_ACTUAL, 3.5)

    actual = _state(hass, WALLBOX2_ACTUAL)

    assert "session" not in actual.attributes


# ------------------------------------------------------------------------- the whole platform


async def test_a_helper_only_reads_the_block_it_documents(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """The named helpers of this module refuse a block they document nothing about (§2.2, §2.4)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    controls = mock_config_entry.runtime_data.structure.all_controls

    assert energy.storage_level_value(controls[EM2], {}) is None
    assert energy.power_unit_attributes(controls[STORE], {}) == {}


def test_the_module_exposes_its_row_table_and_nothing_else() -> None:
    """The deferred module attribute builds the table once and rejects any other name."""
    assert energy.SCHEMAS is energy.SCHEMAS
    with pytest.raises(AttributeError, match="SCHEMAS_WRONG"):
        _ = energy.SCHEMAS_WRONG


async def test_every_energy_sensor_is_unknown_until_its_first_value(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """Nothing reported yet: no energy sensor guesses a zero (``foundation.md`` §3)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    overlay = [
        state
        for entry in er.async_entries_for_config_entry(er.async_get(hass), mock_config_entry.entry_id)
        if entry.unique_id is not None
        and entry.unique_id.startswith(P + "f")
        and (state := hass.states.get(entry.entity_id)) is not None
    ]

    assert len(overlay) >= 25
    assert {state.entity_id: state.state for state in overlay if state.state != STATE_UNKNOWN} == {}


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_the_energy_snapshot(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    snapshot: SnapshotAssertion,
) -> None:
    """Registry entry and state of every energy sensor of the WP-B.12 overlay."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, GRID_TOTAL, GRID_TOTAL, 12.0)
    await _push(hass, loxone_harness, STORE_STORAGE, STORE_STORAGE, 3000.0)
    await _push(hass, loxone_harness, EM2_GPWR, EM2_GPWR, -2.4)
    await _push(hass, loxone_harness, UNIT_OUT, UNIT_OUT, 4.0)
    await _push(hass, loxone_harness, WALLBOX2_PRICE, WALLBOX2_PRICE, 0.31)

    await snapshot_platform(hass, er.async_get(hass), snapshot, mock_config_entry.entry_id)
