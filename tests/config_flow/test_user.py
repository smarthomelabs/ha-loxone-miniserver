"""The user step (WP-B.4): test-before-configure, errors that recover, identity, prefill, TLS.

Against the library's fake Miniserver; errors the fake cannot produce (an
unexpected exception) are raised by patching the library client where the
flow uses it, never Home Assistant.
"""

from __future__ import annotations

import logging
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import probatio
import pytest
from aioloxone import ApiKeyInfo, MiniserverClient, probe
from aioloxone.testing import Fault
from custom_components.loxone_miniserver import config_flow
from custom_components.loxone_miniserver._core import config_flow as core_config_flow
from custom_components.loxone_miniserver.const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_SSL,
    CONF_TOKEN,
    CONF_USERNAME,
    CONF_VERIFY_SSL,
    DOMAIN,
    TOKEN_DATA_KEYS,
)
from homeassistant.config_entries import SOURCE_DHCP
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from pytest_homeassistant.common import MockConfigEntry
from tests.config_flow.conftest import address, marker, start_user, submit, user_input

if TYPE_CHECKING:
    from collections.abc import Callable

    from aioloxone.testing import MiniserverHarness
    from homeassistant.core import HomeAssistant

pytestmark = pytest.mark.usefixtures("mock_setup_entry")


async def test_user_step_creates_the_entry_after_a_login(
    hass: HomeAssistant, loxone_harness: MiniserverHarness
) -> None:
    """Success: the entry carries the connection, the credentials and the token the login earned."""
    result = await start_user(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await submit(hass, result["flow_id"], user_input(loxone_harness))

    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]
    config = loxone_harness.fake.config
    where = address(loxone_harness)
    assert entry.unique_id == config.serial
    assert entry.title == config.device_name
    assert {key: entry.data[key] for key in (CONF_HOST, CONF_PORT, CONF_SSL, CONF_USERNAME, CONF_PASSWORD)} == {
        CONF_HOST: where.host,
        CONF_PORT: where.port,
        CONF_SSL: False,
        CONF_USERNAME: config.username,
        CONF_PASSWORD: config.credential,
    }
    assert entry.data[CONF_TOKEN]  # the validation token, so setup does not log in a second time
    assert set(entry.data) - {CONF_HOST, CONF_PORT, CONF_SSL, CONF_USERNAME, CONF_PASSWORD} <= TOKEN_DATA_KEYS


@dataclass(frozen=True, slots=True)
class Breaker:
    """One way to make the first submission fail."""

    error: str
    overrides: dict[str, Any]
    arm: Callable[[MiniserverHarness], AbstractContextManager[Any]]
    logged: bool = False


def _inject(fault: Fault, **params: Any) -> Callable[[MiniserverHarness], AbstractContextManager[Any]]:
    def arm(harness: MiniserverHarness) -> AbstractContextManager[Any]:
        harness.inject(fault, **params)
        return nullcontext()

    return arm


def _old_firmware(harness: MiniserverHarness) -> AbstractContextManager[Any]:
    harness.fake.config.firmware_version = "10.1.0.0"
    return nullcontext()


def _unexpected(_harness: MiniserverHarness) -> AbstractContextManager[Any]:
    return patch.object(MiniserverClient, "connect", side_effect=RuntimeError("synthetic"))


def _nothing(_harness: MiniserverHarness) -> AbstractContextManager[Any]:
    return nullcontext()


@pytest.mark.parametrize(
    "breaker",
    [
        pytest.param(Breaker("invalid_auth", {CONF_PASSWORD: "wrong"}, _nothing), id="invalid_auth"),
        pytest.param(Breaker("user_blocked", {}, _inject(Fault.CLOSE_4003)), id="user_blocked"),
        pytest.param(Breaker("user_disabled", {}, _inject(Fault.CLOSE_4006)), id="user_disabled"),
        pytest.param(
            Breaker("cannot_connect", {}, _inject(Fault.HTTP_STATUS, code=500, path="/jdev/cfg/apiKey")),
            id="cannot_connect",
        ),
        pytest.param(Breaker("invalid_host", {CONF_HOST: "bad host"}, _nothing), id="invalid_host"),
        pytest.param(Breaker("firmware_unsupported", {}, _old_firmware), id="firmware_unsupported"),
        pytest.param(Breaker("unknown", {}, _unexpected, logged=True), id="unknown"),
    ],
)
async def test_each_error_shows_and_then_recovers(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    caplog: pytest.LogCaptureFixture,
    breaker: Breaker,
) -> None:
    """Every error key is shown on the form, only ``unknown`` logs, and the next try creates the entry."""
    result = await start_user(hass)
    caplog.set_level(logging.DEBUG, logger="custom_components.loxone_miniserver")
    with breaker.arm(loxone_harness):
        result = await submit(hass, result["flow_id"], user_input(loxone_harness, **breaker.overrides))
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": breaker.error}
    ours = [r for r in caplog.records if r.name.startswith("custom_components.loxone_miniserver")]
    assert any(r.levelno >= logging.ERROR for r in ours) is breaker.logged

    loxone_harness.fake.clear_faults()
    loxone_harness.fake.config.firmware_version = "17.0.0.0"
    result = await submit(hass, result["flow_id"], user_input(loxone_harness))
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == loxone_harness.fake.config.serial


async def test_the_probe_answer_identifies_the_box_before_the_login(
    hass: HomeAssistant, loxone_harness: MiniserverHarness
) -> None:
    """The identity probe runs first, so a refused login leaves no entry and no token.

    This is the user-step site of the P.8 review's Major 1: the local holding the
    library's ``probe()`` answer is not named ``probe``, or ``probe = await
    probe(...)`` raises ``UnboundLocalError`` and the form can never be recovered
    from. The step's order is the point — the serial is read and claimed before
    ``connect()`` spends a token (D7).
    """
    result = await start_user(hass)

    result = await submit(hass, result["flow_id"], user_input(loxone_harness, **{CONF_PASSWORD: "wrong"}))

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "invalid_auth"}
    assert hass.config_entries.async_entries(DOMAIN) == []
    assert loxone_harness.fake.issued_tokens == ()


@pytest.mark.parametrize(
    "stored",
    [pytest.param("504F94000001", id="verbatim"), pytest.param("50:4f:94:00:00:01", id="other-spelling")],
)
async def test_a_configured_serial_aborts(hass: HomeAssistant, loxone_harness: MiniserverHarness, stored: str) -> None:
    """The same Miniserver twice aborts ``already_configured``, in any serial spelling (one normaliser)."""
    MockConfigEntry(domain=DOMAIN, unique_id=stored, data={CONF_HOST: "192.0.2.10"}).add_to_hass(hass)
    result = await start_user(hass)

    result = await submit(hass, result["flow_id"], user_input(loxone_harness))

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1
    assert loxone_harness.fake.issued_tokens == ()  # identified before any login: no orphan token


async def test_a_device_without_serial_aborts(hass: HomeAssistant, loxone_harness: MiniserverHarness) -> None:
    """A probe answer with no ``snr`` aborts ``no_serial``: the flow decides identity up front."""
    loxone_harness.fake.add_handler("jdev/cfg/apiKey", lambda *_: "{'version': '17.0.0.0'}")
    result = await start_user(hass)

    result = await submit(hass, result["flow_id"], user_input(loxone_harness))

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_serial"
    assert hass.config_entries.async_entries(DOMAIN) == []


async def test_the_user_form_opens_empty(hass: HomeAssistant) -> None:
    """No prefill (audit P.2 M-4: the LoxLIVE seam is gone): host unset, port 80."""
    result = await start_user(hass)

    assert isinstance(marker(result, CONF_HOST).default, probatio.Undefined)
    assert marker(result, CONF_PORT).default() == 80


def test_the_package_runs_no_threaded_udp_discovery() -> None:
    """Audit P.2 M-4 / plan row P.12: nothing imports the library's LoxLIVE probe.

    ``aioloxone.discovery.discover`` runs blocking sockets in a worker thread,
    which ``async-dependency`` does not allow; the prefill comes back only once
    the library probes on the event loop (``create_datagram_endpoint``).
    """
    package = Path(config_flow.__file__).parent
    offenders = [
        str(path.relative_to(package))
        for path in package.rglob("*.py")
        if "aioloxone.discovery" in path.read_text(encoding="utf-8")
    ]
    assert offenders == []


async def test_verify_ssl_is_a_conditional_field(hass: HomeAssistant) -> None:
    """The rendered schema shows ``verify_ssl`` only while ``ssl`` is on (2026.11 ``visible=``)."""
    result = await start_user(hass)

    assert marker(result, CONF_VERIFY_SSL).visible == {"field": CONF_SSL, "value": True}
    assert getattr(marker(result, CONF_HOST), "visible", None) is None


async def test_plain_entry_stores_no_tls_only_key(hass: HomeAssistant, loxone_harness: MiniserverHarness) -> None:
    """TLS off: the schema validates without ``verify_ssl`` and the entry never stores one, even if sent."""
    result = await start_user(hass)
    submitted = user_input(loxone_harness)
    assert CONF_VERIFY_SSL not in submitted

    result = await submit(hass, result["flow_id"], {**submitted, CONF_VERIFY_SSL: False})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert CONF_VERIFY_SSL not in result["result"].data


async def test_tls_entry_stores_verify_ssl_and_dials_https(
    hass: HomeAssistant, loxone_harness: MiniserverHarness
) -> None:
    """TLS on: ``verify_ssl`` is shown and saved; the session dials ``https`` on the matching websession.

    The fake has no TLS listener, so the library callables are wrapped where the
    flow uses them (the identity probe and the session): their arguments are
    recorded, then they are called on the plain fake. The wrapper is not called
    ``probe`` — a local of that name shadows the imported ``probe()`` for the
    whole function body (P.8 review Major 1).
    """
    seen: list[tuple[Any, str, Any]] = []
    probed: list[tuple[str, Any]] = []
    where = address(loxone_harness)
    plain = f"http://{where.host}:{where.port}"

    def build(http: Any, url: str, **kwargs: Any) -> MiniserverClient:
        seen.append((http, url, kwargs["ssl"]))
        return MiniserverClient(http, plain, **{**kwargs, "ssl": False})

    async def one_probe(http: Any, host: str, **kwargs: Any) -> ApiKeyInfo:
        probed.append((host, kwargs["ssl"]))
        return await probe(http, plain, ssl=False)

    result = await start_user(hass)
    with (
        patch.object(core_config_flow, "MiniserverClient", side_effect=build),
        patch.object(core_config_flow, "probe", side_effect=one_probe),
    ):
        result = await submit(
            hass, result["flow_id"], user_input(loxone_harness, **{CONF_SSL: True, CONF_VERIFY_SSL: False})
        )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].data[CONF_SSL] is True
    assert result["result"].data[CONF_VERIFY_SSL] is False
    http, url, ssl = seen[0]
    assert url.startswith("https://")
    assert ssl is None
    assert http is async_get_clientsession(hass, verify_ssl=False)
    # The identity probe dials the https URL and leaves the context to the scheme.
    assert len(probed) == 1
    assert probed[0][0].startswith("https://")
    assert probed[0][1] is None


async def test_host_is_stored_without_surrounding_spaces(
    hass: HomeAssistant, loxone_harness: MiniserverHarness
) -> None:
    """A host pasted with spaces around it is stored (and dialled) trimmed."""
    result = await start_user(hass)
    host = address(loxone_harness).host

    result = await submit(hass, result["flow_id"], user_input(loxone_harness, **{CONF_HOST: f"  {host} "}))

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].data[CONF_HOST] == host


async def test_a_pending_discovery_does_not_end_a_manual_add(
    hass: HomeAssistant, loxone_harness: MiniserverHarness
) -> None:
    """A DHCP card for the same Miniserver is pending: the manual add still creates the entry, and the card goes."""
    where = address(loxone_harness)
    with patch.object(core_config_flow, "DHCP_PROBE_PORT", where.port):
        card = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": SOURCE_DHCP},
            data=DhcpServiceInfo(ip=where.host, hostname="loxone-test", macaddress="504f94000001"),
        )
    assert card["step_id"] == "discovery_confirm"
    result = await start_user(hass)

    result = await submit(hass, result["flow_id"], user_input(loxone_harness))

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert hass.config_entries.flow.async_progress_by_handler(DOMAIN) == []


async def test_a_different_serial_at_login_is_checked_again(
    hass: HomeAssistant, loxone_harness: MiniserverHarness
) -> None:
    """The login's own probe serial is checked too: another, configured device answering in between aborts."""
    MockConfigEntry(domain=DOMAIN, unique_id="504F94000002", data={CONF_HOST: "192.0.2.10"}).add_to_hass(hass)
    answers = iter(["504F94000009", "504F94000002"])  # identity probe, then the login's probe

    def probe(*_: Any) -> str:
        return "{'snr': '" + next(answers) + "', 'version': '17.0.0.0'}"

    loxone_harness.fake.add_handler("jdev/cfg/apiKey", probe)
    result = await start_user(hass)

    result = await submit(hass, result["flow_id"], user_input(loxone_harness))

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
