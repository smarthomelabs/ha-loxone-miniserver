"""Typed runtime data, the hub device, the setup order, availability and the harness (WP-B.3).

Every test runs the real ``hass`` fixture against the library's fake Miniserver
(``loxone_harness``); no Home Assistant API is mocked. The "probe platform" is
an integration platform registered for this test only (``mock_platform``, the
pattern core uses for test platforms): it records what the session looked like
when Home Assistant set the platform up, which is how the setup order of
``foundation.md`` §3 becomes observable before WP-B.5 ships a real platform.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

import pytest
from aioloxone import Command, ConnectionState, StateValue
from aioloxone.structure import MiniserverType, Structure, software_version_string
from aioloxone.testing import Fault, MiniserverHarness
from aioloxone.transport import MiniserverClient
from custom_components.loxone_miniserver import dynamic, health
from custom_components.loxone_miniserver.compat.takeover import shims
from custom_components.loxone_miniserver.const import CONF_HOST, CONF_PORT, CONF_SSL, DOMAIN, MANUFACTURER
from custom_components.loxone_miniserver.devices import PLAIN_MODEL, hub_device_info, hub_model, miniserver_url
from custom_components.loxone_miniserver.runtime import LoxoneRuntime, signal_connection
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.typing import UNDEFINED
from pytest_homeassistant.common import MockConfigEntry
from tests.helpers import appender, install_probe_platform, wait_for_connection, wait_until

if TYPE_CHECKING:
    from tests.conftest import EntryFactory, FakeConfigFactory, HarnessFactory, Loxapp3With, SetupIntegration

#: Fixture uuids (``tests/fixtures/LoxAPP3.json``): the switch and its ``active`` state.
SWITCH_UUID = "00000000-0000-0000-0000000000001001"
SWITCH_ACTIVE_UUID = "00000000-0000-0000-0000000000001002"
TEMPERATURE_VALUE_UUID = "00000000-0000-0000-0000000000003002"
STATUS_TEXT_UUID = "00000000-0000-0000-0000000000006002"

_OUR_LOGGER = "custom_components.loxone_miniserver"


# --------------------------------------------------------------------- runtime_data


async def test_runtime_data_is_the_typed_runtime(
    hass: HomeAssistant,
    forward_importable_platforms: list[Platform],
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """``entry.runtime_data`` is a ``LoxoneRuntime`` holding the live session and nothing in ``hass.data``."""
    await setup_integration(hass, mock_config_entry)

    runtime = mock_config_entry.runtime_data
    assert isinstance(runtime, LoxoneRuntime)
    assert isinstance(runtime.session, MiniserverClient)
    assert isinstance(runtime.structure, Structure)
    assert runtime.structure is runtime.session.structure
    assert runtime.serial == loxone_harness.fake.config.serial
    assert runtime.connected is True
    assert set(runtime.add_entities) == set(forward_importable_platforms)  # every forwarded platform registered
    assert DOMAIN not in hass.data
    hub = dr.async_get(hass).async_get(runtime.hub_device_id)
    assert hub is not None
    assert hub.identifiers == {(DOMAIN, runtime.serial)}


async def test_the_transient_state_lives_on_the_runtime_not_in_module_stores(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """Audit M5: health pass, structure watch and compat bridge are runtime fields.

    Non-vacuous before the fix twice over: the fields did not exist on
    ``LoxoneRuntime`` (AttributeError) and the three module-global stores
    (``health._MONITORS``, ``dynamic.STRUCTURE_WATCH``, ``shims.LEGACY_BRIDGES``)
    still existed. Module globals outlive an entry (and a test session); a
    runtime cannot.
    """
    await setup_integration(hass, mock_config_entry)
    await wait_until(lambda: mock_config_entry.runtime_data.health is not None)
    runtime = mock_config_entry.runtime_data
    assert runtime.health is not None  # the health pass, once the first pass started
    assert runtime.structure_watch is not None  # the debounce watch, armed at setup
    assert runtime.legacy_bridge is None  # only a taken-over entry with compat gets one
    for module in (health, dynamic, shims):
        for name in ("_MONITORS", "STRUCTURE_WATCH", "LEGACY_BRIDGES"):
            assert not hasattr(module, name), f"{module.__name__} still keeps {name}"


# ------------------------------------------------------------------------ hub device


async def test_hub_device_fields(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The hub is a main device keyed by the probe serial; its connection is the MAC the serial is (D-2)."""
    await setup_integration(hass, mock_config_entry)

    registry = dr.async_get(hass)
    fake = loxone_harness.fake.config
    hub = registry.async_get_device_by_identifier((DOMAIN, fake.serial), mock_config_entry.entry_id)
    assert hub is not None
    assert hub.id == mock_config_entry.runtime_data.hub_device_id
    assert hub.config_entry_id == mock_config_entry.entry_id
    assert hub.identifiers == {(DOMAIN, "504F94000001")}
    assert hub.serial_number == "504F94000001"
    assert hub.connections == {(CONNECTION_NETWORK_MAC, "50:4f:94:00:00:01")}  # the serial, spelled as a MAC
    assert hub.manufacturer == MANUFACTURER
    assert hub.model == "Miniserver (Gen 2)"  # fixture msInfo.miniserverType 2
    assert hub.name == "Test Miniserver"
    assert hub.sw_version == software_version_string(fake.firmware_version)
    assert hub.sw_version == "17.0.0.0"
    url = loxone_harness.fake.url
    assert hub.configuration_url == f"{url}"
    assert hub.via_device_id is None
    assert hub.area_id is None  # no suggested_area: areas follow foundation.md §1.4 only
    devices = dr.async_entries_for_config_entry(registry, mock_config_entry.entry_id)
    assert [device for device in devices if device.via_device_id is None] == [hub]  # one hub; controls hang off it


async def test_hub_device_info_leaves_unset_fields_undefined(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """Area and parent stay unset (``UNDEFINED``); the MAC connection is set (D-2)."""
    await setup_integration(hass, mock_config_entry)
    runtime = mock_config_entry.runtime_data
    assert runtime.session.probe is not None

    info = hub_device_info(runtime.session.probe, runtime.structure, mock_config_entry)

    assert info.connections == {(CONNECTION_NETWORK_MAC, "50:4f:94:00:00:01")}
    assert info.suggested_area is UNDEFINED
    assert info.via_device_id is UNDEFINED
    assert info.identifiers == {(DOMAIN, "504F94000001")}
    assert info.as_dict()["serial_number"] == "504F94000001"
    assert info.as_dict()["connections"] == {(CONNECTION_NETWORK_MAC, "50:4f:94:00:00:01")}


@pytest.mark.parametrize(
    ("code", "model"),
    [
        pytest.param(0, "Miniserver (Gen 1)", id="gen1"),
        pytest.param(1, "Miniserver Go (Gen 1)", id="go-gen1"),
        pytest.param(2, "Miniserver (Gen 2)", id="gen2"),
        pytest.param(3, "Miniserver Go (Gen 2)", id="go-gen2"),
        pytest.param(4, "Miniserver Compact", id="compact"),
        pytest.param(9, PLAIN_MODEL, id="unknown-code"),
    ],
)
async def test_hub_model_from_the_type_code(  # noqa: PLR0913 - pytest fixtures and parameters
    hass: HomeAssistant,
    loxapp3: dict[str, Any],
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_harness_factory: HarnessFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    code: int,
    model: str,
) -> None:
    """``msInfo.miniserverType`` picks the model; an unknown code gives the plain ``Miniserver``, never blank."""
    loxapp3["msInfo"]["miniserverType"] = code
    harness = await loxone_harness_factory(loxone_fake_config_factory(loxapp3))
    entry = loxone_entry_factory(harness)

    await setup_integration(hass, entry)

    hub = dr.async_get(hass).async_get(entry.runtime_data.hub_device_id)
    assert isinstance(hub, dr.DeviceEntry)  # a main device, never a child (I-D1)
    assert hub.model == model


def test_hub_model_maps_unknown_to_the_plain_label() -> None:
    """The library's ``UNKNOWN`` label never reaches the registry."""
    assert hub_model(MiniserverType.UNKNOWN) == "Miniserver"
    assert hub_model(MiniserverType.COMPACT) == "Miniserver Compact"


@pytest.mark.parametrize(
    ("data", "url"),
    [
        pytest.param({CONF_HOST: "192.0.2.10", CONF_PORT: 80}, "http://192.0.2.10", id="plain-default"),
        pytest.param({CONF_HOST: "192.0.2.10", CONF_PORT: 8080, CONF_SSL: False}, "http://192.0.2.10:8080", id="plain"),
        pytest.param({CONF_HOST: "192.0.2.10", CONF_PORT: 443, CONF_SSL: True}, "https://192.0.2.10", id="tls"),
        pytest.param(
            {CONF_HOST: "192.0.2.10", CONF_PORT: 443, CONF_SSL: False}, "http://192.0.2.10:443", id="443-plain"
        ),
    ],
)
def test_miniserver_url_follows_the_tls_choice_not_the_port(data: dict[str, Any], url: str) -> None:
    """The scheme is the entry's TLS choice; port 443 alone never means HTTPS (TEST-NET-1 addresses)."""
    assert str(miniserver_url(data)) == url


# ----------------------------------------------------------------------- setup order


async def test_no_value_reaches_a_platform_before_it_is_set_up(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Platforms are forwarded before ``start_updates()``; the first values follow (``foundation.md`` §3).

    When the platform sets up, the session is still ``CONNECTING``, has no
    snapshot and has not sent ``enablebinstatusupdate``; once the setup
    finished, the initial value the platform subscribed to has arrived.
    Non-vacuity: with ``start_updates()`` moved before
    ``async_forward_entry_setups`` this test fails (commit body).
    """
    record = await install_probe_platform(hass, loxone_harness, TEMPERATURE_VALUE_UUID)

    await setup_integration(hass, mock_config_entry, platforms=[Platform.SENSOR])

    assert record.state_at_setup is ConnectionState.CONNECTING
    assert record.snapshot_at_setup is None
    assert record.enable_sent_at_setup is False
    assert Platform.SENSOR in mock_config_entry.runtime_data.add_entities
    assert [value.value for value in record.values] == [0.0]  # the initial table, after the platform subscribed
    assert record.values[0].confirmed is True


# -------------------------------------------------------------------------- harness


async def test_harness_push_reaches_a_session_subscriber(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """``harness.push``/``push_text`` reach subscribers registered on ``runtime.session``."""
    await setup_integration(hass, mock_config_entry)
    session = mock_config_entry.runtime_data.session
    values: list[StateValue] = []
    texts: list[StateValue] = []
    session.subscribe(SWITCH_ACTIVE_UUID, values.append)
    session.subscribe(STATUS_TEXT_UUID, texts.append)

    loxone_harness.push(SWITCH_ACTIVE_UUID, 1.0)
    loxone_harness.push_text(STATUS_TEXT_UUID, "All quiet")
    await wait_until(lambda: bool(values) and bool(texts))

    assert [value.value for value in values] == [1.0]
    assert [text.value for text in texts] == ["All quiet"]


async def test_harness_sent_records_a_session_command(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """``harness.sent`` shows the command the integration's session sent, decrypted."""
    await setup_integration(hass, mock_config_entry)

    await mock_config_entry.runtime_data.session.command(Command(uuid=SWITCH_UUID, action="on"))

    commands = [sent.command for sent in loxone_harness.sent]
    assert f"jdev/sps/io/{SWITCH_UUID}/on" in commands


def test_loxapp3_with_merges_overlays_and_shifts_uuids(loxapp3_with: Loxapp3With, loxapp3: dict[str, Any]) -> None:
    """``loxapp3_with`` adds controls from a file or a dict and can move the whole uuid family."""
    extra = {"00000000-0000-0000-0000000000009001": {"name": "Extra", "type": "Switch"}}
    merged = loxapp3_with("B.3", extra)
    assert "00000000-0000-0000-0000000000007001" in merged["controls"]  # tests/fixtures/controls/B.3.json
    assert merged["controls"]["00000000-0000-0000-0000000000009001"]["name"] == "Extra"
    assert set(loxapp3["controls"]) < set(merged["controls"])

    patched = loxapp3_with({"00000000-0000-0000-0000000000001001": {"name": "Renamed"}})
    assert patched["controls"]["00000000-0000-0000-0000000000001001"]["name"] == "Renamed"
    assert patched["controls"]["00000000-0000-0000-0000000000001001"]["type"] == "Switch"  # deep merge kept it

    shifted = loxapp3_with(uuid_shift=1)
    assert set(shifted["controls"]).isdisjoint(loxapp3["controls"])
    assert "00000001-0000-0000-0000000000001001" in shifted["controls"]
    assert loxapp3_with() == loxapp3


# ---------------------------------------------------------------------- availability


async def test_connection_loss_and_recovery_flip_availability_and_log_once_each(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """One connection signal per entry; the loss and the recovery are each logged once, at info (R7).

    Non-vacuity: logging the loss at warning fails this test (commit body).
    """
    await setup_integration(hass, mock_config_entry)
    runtime = mock_config_entry.runtime_data
    flips: list[bool] = []
    unsubscribe = async_dispatcher_connect(hass, signal_connection(mock_config_entry.entry_id), appender(flips))
    caplog.clear()
    caplog.set_level(logging.DEBUG, logger=_OUR_LOGGER)

    loxone_harness.inject(Fault.DROP_TCP)
    await wait_for_connection(runtime.session, ConnectionState.RECONNECTING)
    await hass.async_block_till_done()
    assert runtime.connected is False
    assert flips == [False]

    await wait_for_connection(runtime.session, ConnectionState.CONNECTED)
    await hass.async_block_till_done()
    assert runtime.connected is True
    assert flips == [False, True]
    unsubscribe()

    # the coordinator's pass bookkeeping (its debug timing line, the debug line for
    # the read that failed while the session was down) is not entry availability
    # logging; only the loss and the recovery lines are judged here
    ours = [r for r in caplog.records if r.name.startswith(_OUR_LOGGER) and r.levelno > logging.DEBUG]
    assert [record.levelno for record in ours] == [logging.INFO, logging.INFO]
    assert "Lost the connection" in ours[0].getMessage()
    assert "is back" in ours[1].getMessage()
    assert loxone_harness.fake.connections_opened == 2


#: A probe serial that differs from the structure's ``msInfo.serialNr`` (synthetic).
PROBE_ONLY_SERIAL = "504F940000FF"


async def test_hub_serial_comes_from_the_probe_not_from_msinfo(
    hass: HomeAssistant,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The probe's ``snr`` is the identity; ``msInfo.serialNr`` never is (``foundation.md`` §1.2).

    The fake keeps ``msInfo.serialNr`` equal to its ``serial``, so the probe
    route answers a different ``snr`` here through ``fake.add_handler``. The
    entry already belongs to that probe serial: a probe that disagrees with the
    entry is a hardware swap (D-3), not a spelling of the same box.
    Non-vacuity: keying the hub on ``structure.ms_info.serial_nr`` fails this test.
    """
    config = loxone_harness.fake.config

    def api_key(command: str, args: tuple[str, ...], fake: Any) -> str:
        return (
            f"{{'snr': '{PROBE_ONLY_SERIAL}', 'version': '{config.firmware_version}', "
            f"'key': '{config.api_key}', 'local': true, 'isInTrust': false}}"
        )

    loxone_harness.fake.add_handler("jdev/cfg/apiKey", api_key)
    base = loxone_entry_factory(loxone_harness)
    entry = MockConfigEntry(
        domain=DOMAIN, entry_id="probe-only", title="Test Miniserver", unique_id=PROBE_ONLY_SERIAL, data=dict(base.data)
    )

    await setup_integration(hass, entry)

    runtime = entry.runtime_data
    assert runtime.structure.ms_info.serial_nr == config.serial  # the structure still says 504F94000001
    assert runtime.serial == PROBE_ONLY_SERIAL
    hub = dr.async_get(hass).async_get(runtime.hub_device_id)
    assert isinstance(hub, dr.DeviceEntry)
    assert hub.identifiers == {(DOMAIN, PROBE_ONLY_SERIAL)}
    assert hub.serial_number == PROBE_ONLY_SERIAL
