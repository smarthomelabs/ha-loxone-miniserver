"""DHCP discovery (WP-B.4): the ``504F94*`` matcher, the probe, the host update rules.

Addresses are RFC 5737 documentation addresses; the probe runs against the
fake Miniserver on loopback, with the probe port moved to the fake's port.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import pytest
from aioloxone.testing import Fault
from custom_components.loxone_miniserver import config_flow
from custom_components.loxone_miniserver.const import CONF_HOST, CONF_PORT, CONF_SSL, DOMAIN
from homeassistant.config_entries import SOURCE_DHCP, SOURCE_IGNORE
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from pytest_homeassistant.common import MockConfigEntry
from tests.config_flow.conftest import address, submit

if TYPE_CHECKING:
    from collections.abc import Iterator

    from aioloxone.testing import MiniserverHarness
    from homeassistant.core import HomeAssistant

pytestmark = pytest.mark.usefixtures("mock_setup_entry")

#: The fixture serial, as a DHCP advertisement spells it.
DHCP_MAC = "504f94000001"


@pytest.fixture
def probe_port(loxone_harness: MiniserverHarness) -> Iterator[int]:
    """Point the DHCP probe (and the discovered entry) at the fake's port."""
    port = address(loxone_harness).port
    with patch.object(config_flow, "DHCP_PROBE_PORT", port):
        yield port


async def _discover(hass: HomeAssistant, ip: str, mac: str = DHCP_MAC) -> dict[str, Any]:
    info = DhcpServiceInfo(ip=ip, hostname="loxone-test", macaddress=mac)
    return dict(await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_DHCP}, data=info))


async def test_new_miniserver_is_confirmed_with_credentials_only(
    hass: HomeAssistant, loxone_harness: MiniserverHarness, probe_port: int
) -> None:
    """A new Miniserver: probe, ``discovery_confirm`` asking for credentials, then the entry."""
    host = address(loxone_harness).host
    result = await _discover(hass, host)

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "discovery_confirm"
    assert [str(key) for key in result["data_schema"].schema] == ["username", "password"]
    flow = hass.config_entries.flow.async_get(result["flow_id"])
    assert flow["context"]["title_placeholders"] == {"host": host, "serial": loxone_harness.fake.config.serial}

    config = loxone_harness.fake.config
    result = await submit(hass, result["flow_id"], {"username": config.username, "password": "wrong"})
    assert result["errors"] == {"base": "invalid_auth"}
    result = await submit(hass, result["flow_id"], {"username": config.username, "password": config.credential})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == config.serial
    assert {key: result["data"][key] for key in (CONF_HOST, CONF_PORT, CONF_SSL)} == {
        CONF_HOST: host,
        CONF_PORT: probe_port,
        CONF_SSL: False,
    }


@pytest.mark.usefixtures("probe_port")
async def test_a_second_advertisement_while_a_card_stands_aborts(
    hass: HomeAssistant, loxone_harness: MiniserverHarness
) -> None:
    """A second DHCP advertisement while a card stands aborts already_in_progress (review r2-5).

    Only ``user`` and ``integration_discovery`` win over a standing card
    (R8 §2.6); ``dhcp`` does not: it raises the progress, so a repeated
    advertisement never opens a second card for the same Miniserver. The
    watcher always spells the MAC lowercase, and the claim compares the
    probe's serial through the shared normaliser.
    """
    host = address(loxone_harness).host
    first = await _discover(hass, host)
    assert first["type"] is FlowResultType.FORM
    assert first["step_id"] == "discovery_confirm"

    second = await _discover(hass, host)

    assert second["type"] is FlowResultType.ABORT
    assert second["reason"] == "already_in_progress"
    assert len(hass.config_entries.flow.async_progress()) == 1


@pytest.mark.parametrize(
    "stored",
    [
        pytest.param("504F94000001", id="probe-spelling"),
        pytest.param("50:4F:94:00:00:01", id="colon-spelling"),
        pytest.param("50:4f:94:00:00:01", id="lowercase-colons"),
    ],
)
async def test_known_serial_with_a_new_ip_updates_the_host(hass: HomeAssistant, stored: str) -> None:
    """A configured serial at a new IP aborts ``already_configured`` and moves the entry's host.

    Home Assistant hands the MAC over lowercase without separators (its DHCP
    watcher's format, which the test plugin enforces); it matches the stored
    serial through the one normaliser whatever spelling the entry carries, and
    the stored unique id keeps that spelling.
    """
    entry = MockConfigEntry(domain=DOMAIN, unique_id=stored, data={CONF_HOST: "192.0.2.10", CONF_PORT: 80})
    entry.add_to_hass(hass)

    result = await _discover(hass, "192.0.2.20")

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data[CONF_HOST] == "192.0.2.20"
    assert entry.unique_id == stored


async def test_a_registered_miniserver_outside_the_prefix_is_followed_to_its_new_address(
    hass: HomeAssistant,
) -> None:
    """D-2 (P.15): a ``registered_devices`` advertisement with a MAC outside ``504F94*`` updates the entry.

    Home Assistant forwards such an advertisement because the hub device carries
    ``connections={(CONNECTION_NETWORK_MAC, format_mac(serial))}`` (asserted in
    ``tests/test_runtime.py::test_hub_device_fields``); the flow then treats it like
    any known serial: the host moves, nothing else does and no second entry appears.
    Here the serial itself is outside the prefix, which is exactly the case the
    matcher alone would miss.
    """
    foreign_serial = "ac87a8112233"
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=foreign_serial.upper(),
        data={CONF_HOST: "192.0.2.10", CONF_PORT: 80},
        version=1,
    )
    entry.add_to_hass(hass)

    result = await _discover(hass, "192.0.2.20", mac=foreign_serial)

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data[CONF_HOST] == "192.0.2.20"
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1


async def test_dyndns_host_of_a_tls_entry_survives(hass: HomeAssistant) -> None:
    """The advertised IP never replaces a host name (the dynamic-DNS name a TLS certificate needs)."""
    name = "192-0-2-10.504f94000001.dyndns.example.com"
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id="504F94000001", data={CONF_HOST: name, CONF_PORT: 443, CONF_SSL: True}
    )
    entry.add_to_hass(hass)

    result = await _discover(hass, "192.0.2.20")

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data[CONF_HOST] == name


@pytest.mark.usefixtures("probe_port")
async def test_serial_known_from_the_probe_updates_the_host(
    hass: HomeAssistant, loxone_harness: MiniserverHarness
) -> None:
    """A MAC that is not the serial still lands on the entry the probe's ``snr`` names."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id="50:4F:94:00:00:01", data={CONF_HOST: "192.0.2.10"})
    entry.add_to_hass(hass)
    host = address(loxone_harness).host

    result = await _discover(hass, host, mac="504f94aaaaaa")

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data[CONF_HOST] == host


@pytest.mark.usefixtures("probe_port")
async def test_probe_failure_is_not_a_miniserver(hass: HomeAssistant, loxone_harness: MiniserverHarness) -> None:
    """A device that does not answer ``/jdev/cfg/apiKey`` aborts ``not_loxone_miniserver`` (LC-I.B4-1)."""
    loxone_harness.inject(Fault.HTTP_STATUS, code=404, path="/jdev/cfg/apiKey")

    result = await _discover(hass, address(loxone_harness).host)

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_loxone_miniserver"
    assert hass.config_entries.async_entries(DOMAIN) == []


@pytest.mark.usefixtures("probe_port")
async def test_confirm_for_a_meanwhile_configured_serial_leaves_no_token(
    hass: HomeAssistant, loxone_harness: MiniserverHarness
) -> None:
    """The serial got configured while the card waited: the confirm aborts before any login (no orphan token)."""
    result = await _discover(hass, address(loxone_harness).host)
    MockConfigEntry(domain=DOMAIN, unique_id="504F94000001", data={CONF_HOST: "192.0.2.10"}).add_to_hass(hass)
    config = loxone_harness.fake.config

    result = await submit(hass, result["flow_id"], {"username": config.username, "password": config.credential})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert loxone_harness.fake.issued_tokens == ()


async def test_an_ignored_miniserver_stays_ignored(hass: HomeAssistant) -> None:
    """An ignored entry is matched by MAC too: no new card, ``already_configured``."""
    MockConfigEntry(domain=DOMAIN, unique_id="504F94000001", source=SOURCE_IGNORE, data={}).add_to_hass(hass)

    result = await _discover(hass, "192.0.2.20")

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
