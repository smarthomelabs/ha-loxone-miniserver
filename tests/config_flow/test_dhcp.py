"""DHCP discovery (WP-B.4): the ``504F94*`` matcher, the probe, the host update rules.

Addresses are RFC 5737 documentation addresses; the probe runs against the
fake Miniserver on loopback, with the probe port moved to the fake's port.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any, Final
from unittest.mock import patch

import pytest
from aioloxone import ApiKeyInfo, LoxoneConnectionError
from aioloxone.testing import Fault
from aioloxone.testing.device import FAKE_FIRMWARE_VERSION
from aioloxone.transport import HttpApi
from custom_components.loxone_miniserver._core import config_flow
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.config_entries import SOURCE_DHCP, SOURCE_IGNORE
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_SSL, CONF_USERNAME
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from pytest_homeassistant.common import MockConfigEntry
from tests.config_flow.conftest import address, marker, submit
from tests.probe import probe_reply

if TYPE_CHECKING:
    from collections.abc import Iterator

    from aioloxone.testing import MiniserverHarness
    from homeassistant.core import HomeAssistant

pytestmark = pytest.mark.usefixtures("mock_setup_entry")

#: The fixture serial, as a DHCP advertisement spells it.
DHCP_MAC = "504f94000001"

#: A second synthetic serial, deliberately unlike the advertisement's MAC: it can
#: only come from the probe answer.
OTHER_SERIAL: Final = "504F94000002"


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
    assert marker(result, CONF_USERNAME).description == {"suggested_value": config.username}
    assert marker(result, CONF_PASSWORD).description is None
    result = await submit(hass, result["flow_id"], {"username": config.username, "password": config.credential})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == config.serial
    assert {key: result["data"][key] for key in (CONF_HOST, CONF_PORT, CONF_SSL)} == {
        CONF_HOST: host,
        CONF_PORT: probe_port,
        CONF_SSL: False,
    }


async def test_the_probe_answer_names_the_serial_the_discovery_claims(
    hass: HomeAssistant, loxone_harness: MiniserverHarness, probe_port: int
) -> None:
    """The card's serial is the library's probe answer, not the advertisement's MAC.

    A MAC is the serial in another spelling and other Loxone devices share the
    OUI, so the two values are deliberately different here: only
    ``GET /jdev/cfg/apiKey`` says which box answered, and the card must carry
    that. The local holding the answer is called ``info`` and not ``probe`` for
    the same reason as the ``probe()`` sites — defensively: this step keeps
    ``HttpApi(..., tries=1)`` and calls no ``probe()``, so no defect at this
    site can be written as ``probe = await probe(...)`` and no mutation of this
    test fails on the name. The shadowing trap bites where ``probe()`` is
    called (``test_user.py``, ``test_replaced.py``); what this test proves is
    that the serial on the card comes from the probe answer at all.
    """
    loxone_harness.fake.config.serial = OTHER_SERIAL
    host = address(loxone_harness).host

    result = await _discover(hass, host)

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "discovery_confirm"
    flow = hass.config_entries.flow.async_get(result["flow_id"])
    assert flow["context"]["title_placeholders"] == {"host": host, "serial": OTHER_SERIAL}


@pytest.mark.usefixtures("socket_enabled")  # a loopback listener of its own, no fake
async def test_the_dhcp_probe_dials_the_host_once(hass: HomeAssistant) -> None:
    """A host that hangs up is not retried: the discovery step spends one attempt.

    The library's standalone ``probe()`` carries the §3.3 three-try budget with
    back-off, so a host that does not answer would be dialled three times before
    ``not_loxone_miniserver`` — and an advertisement is cheap and repeated, so
    this step keeps one attempt (P.8 review minor 3, accepted knowingly).

    The listener is a plain TCP server that reads the request and hangs up, a
    transport-level failure — the class the library's budget retries. It counts
    the connections it accepts rather than reading the library's log line (the
    wording ``bootstrap GET try n of m`` is the library's to reword, the number
    of dials is the behaviour): one attempt costs two connections with this
    aiohttp, which redials the connection it sees dropped, so the budget reads 2
    here and 6 under ``probe()``'s three tries.
    """
    connections: list[None] = []

    async def hang_up(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        connections.append(None)
        await reader.read(1024)
        writer.close()

    server = await asyncio.start_server(hang_up, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    try:
        with patch.object(config_flow, "DHCP_PROBE_PORT", port):
            result = await _discover(hass, "127.0.0.1")
    finally:
        server.close()
        await server.wait_closed()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_loxone_miniserver"
    assert len(connections) in {1, 2}
    assert len(hass.config_entries.flow.async_progress()) == 0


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

    with probe_reply(DHCP_MAC):
        result = await _discover(hass, "192.0.2.20")

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data[CONF_HOST] == "192.0.2.20"
    assert entry.unique_id == stored


async def test_a_registered_miniserver_outside_the_prefix_is_followed_to_its_new_address(
    hass: HomeAssistant,
) -> None:
    """D-2 (P.15), the flow half: a known serial outside ``504F94*`` reaching the flow updates the entry.

    This test starts the flow by hand, so it proves only what the flow does once
    core has forwarded the advertisement: the host moves, nothing else does and
    no second entry appears. Whether core forwards it at all (the manifest's
    ``registered_devices`` matcher plus the hub device's MAC connection) is
    ``tests/config_flow/test_dhcp_matching.py`` (audit P.2 M-3).
    """
    foreign_serial = "ac87a8112233"
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=foreign_serial.upper(),
        data={CONF_HOST: "192.0.2.10", CONF_PORT: 80},
        version=1,
    )
    entry.add_to_hass(hass)

    with probe_reply(foreign_serial):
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


@pytest.mark.parametrize("answer", [None, OTHER_SERIAL], ids=["unreachable", "wrong-serial"])
async def test_advertisement_cannot_redirect_login(hass: HomeAssistant, answer: str | None) -> None:
    """A matching advertisement cannot replace an IP without a matching probe."""
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=DHCP_MAC, data={CONF_HOST: "192.0.2.10", CONF_PORT: 443, CONF_SSL: True}
    )
    entry.add_to_hass(hass)
    candidate = "192.0.2.20"

    async def probe(api: HttpApi) -> tuple[ApiKeyInfo, str]:
        assert api.target.tls
        assert api.target.port == entry.data[CONF_PORT]
        if answer is None:
            message = "offline"
            raise LoxoneConnectionError(message)
        return ApiKeyInfo(serial=answer, version=FAKE_FIRMWARE_VERSION), f"https://{candidate}"

    with patch.object(HttpApi, "probe_api_key", probe):
        result = await _discover(hass, candidate)
    assert entry.data[CONF_HOST] != candidate
    assert result["type"] is FlowResultType.ABORT
