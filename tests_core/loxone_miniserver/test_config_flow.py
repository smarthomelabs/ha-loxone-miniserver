"""The user config-flow tests, ported to the core layout (WP-P.22a).

Same outcomes as ``tests/config_flow/test_user.py``: the success path, every
error key on the form, the aborts, the conditional ``verify_ssl`` field and
the DHCP race. The Miniserver is the in-memory ``FakeClient`` behind the
flow's own seams (see ``.conftest``); the two issued-token assertions of the
source suite become login-attempt counts, because the library fake issues no
token.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest.mock import patch

import probatio
import pytest
from aioloxone import ApiKeyInfo, LoxoneConnectionError
from aioloxone.testing import FakeClient, Fault
from aioloxone.testing.device import FAKE_DEVICE_NAME, FAKE_FIRMWARE_VERSION, FAKE_PASSWORD, FAKE_USER
from aioloxone.transport.http import check_firmware_floor
from homeassistant.components.loxone_miniserver import config_flow
from homeassistant.components.loxone_miniserver.const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_SSL,
    CONF_USERNAME,
    CONF_VERIFY_SSL,
    DOMAIN,
    TOKEN_DATA_KEYS,
)
from homeassistant.config_entries import SOURCE_DHCP
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from pytest_homeassistant.common import MockConfigEntry

from .conftest import (
    MINISERVER_SERIAL,
    FakeDevice,
    _probe_answer,
    address,
    marker,
    start_user,
    submit,
    user_input,
)

pytestmark = pytest.mark.usefixtures("mock_setup_entry")


async def test_user_step_creates_the_entry_after_a_login(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """Success: the entry carries the connection and the credentials the login verified."""
    result = await start_user(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await submit(hass, result["flow_id"], user_input(miniserver))

    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]
    where = address(miniserver)
    assert entry.unique_id == miniserver.serial
    assert entry.title == FAKE_DEVICE_NAME
    assert {key: entry.data[key] for key in (CONF_HOST, CONF_PORT, CONF_SSL, CONF_USERNAME, CONF_PASSWORD)} == {
        CONF_HOST: where.host,
        CONF_PORT: where.port,
        CONF_SSL: False,
        CONF_USERNAME: FAKE_USER,
        CONF_PASSWORD: FAKE_PASSWORD,
    }
    # ``FakeClient`` issues no token, so the entry carries no token key; the
    # wire-fake suite (tests/) keeps the token-presence assertion.
    assert set(entry.data) - {CONF_HOST, CONF_PORT, CONF_SSL, CONF_USERNAME, CONF_PASSWORD} <= TOKEN_DATA_KEYS


@dataclass(frozen=True, slots=True)
class Breaker:
    """One way to make the first submission fail."""

    error: str
    overrides: dict[str, Any]
    arm: Callable[[FakeDevice], AbstractContextManager[Any]]
    logged: bool = False


def _inject(fault: Fault, **params: Any) -> Callable[[FakeDevice], AbstractContextManager[Any]]:
    def arm(device: FakeDevice) -> AbstractContextManager[Any]:
        device.inject(fault, **params)
        return nullcontext()

    return arm


def _old_firmware(device: FakeDevice) -> AbstractContextManager[Any]:
    device.version = "10.1.0.0"
    return nullcontext()


def _unexpected(device: FakeDevice) -> AbstractContextManager[Any]:
    return patch.object(FakeClient, "connect", side_effect=RuntimeError("synthetic"))


def _nothing(device: FakeDevice) -> AbstractContextManager[Any]:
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
    miniserver: FakeDevice,
    caplog: pytest.LogCaptureFixture,
    breaker: Breaker,
) -> None:
    """Every error key is shown on the form, only ``unknown`` logs, and the next try creates the entry."""
    result = await start_user(hass)
    caplog.set_level(logging.DEBUG, logger=config_flow.__name__)
    with breaker.arm(miniserver):
        result = await submit(hass, result["flow_id"], user_input(miniserver, **breaker.overrides))
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": breaker.error}
    ours = [r for r in caplog.records if r.name.startswith(config_flow.__name__.rsplit(".", 1)[0])]
    assert any(r.levelno >= logging.ERROR for r in ours) is breaker.logged

    miniserver.clear_faults()
    miniserver.version = FAKE_FIRMWARE_VERSION
    result = await submit(hass, result["flow_id"], user_input(miniserver))
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == miniserver.serial


async def test_the_probe_answer_identifies_the_box_before_the_login(
    hass: HomeAssistant, miniserver: FakeDevice
) -> None:
    """The identity probe runs first, so a refused login leaves no entry.

    This is the user-step site of the P.8 review's Major 1: the serial is read
    and claimed before ``connect()`` spends a token (D7). The wire fake counted
    issued tokens; the in-memory one records the login attempts the seam saw.
    """
    result = await start_user(hass)

    result = await submit(hass, result["flow_id"], user_input(miniserver, **{CONF_PASSWORD: "wrong"}))

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "invalid_auth"}
    assert hass.config_entries.async_entries(DOMAIN) == []
    assert miniserver.logins == [(FAKE_USER, "wrong")]


@pytest.mark.parametrize(
    "stored",
    [pytest.param(MINISERVER_SERIAL, id="verbatim"), pytest.param("50:4f:94:00:00:01", id="other-spelling")],
)
async def test_a_configured_serial_aborts(hass: HomeAssistant, miniserver: FakeDevice, stored: str) -> None:
    """The same Miniserver twice aborts ``already_configured``, in any serial spelling (one normaliser)."""
    MockConfigEntry(domain=DOMAIN, unique_id=stored, data={CONF_HOST: "192.0.2.10"}).add_to_hass(hass)
    result = await start_user(hass)

    result = await submit(hass, result["flow_id"], user_input(miniserver))

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1
    assert miniserver.logins == []  # identified before any login: no orphan token


async def test_a_device_without_serial_aborts(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """A probe answer with no ``snr`` aborts ``no_serial``: the flow decides identity up front."""
    unparsable = "the probe answer carries no serial"

    async def no_serial_probe(http: Any, url: str, **kwargs: Any) -> ApiKeyInfo:
        raise LoxoneConnectionError(unparsable, reason=config_flow.PROBE_UNPARSABLE)

    with patch.object(config_flow, "probe", side_effect=no_serial_probe):
        result = await start_user(hass)
        result = await submit(hass, result["flow_id"], user_input(miniserver))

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


async def test_plain_entry_stores_no_tls_only_key(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """TLS off: the schema validates without ``verify_ssl`` and the entry never stores one, even if sent."""
    result = await start_user(hass)
    submitted = user_input(miniserver)
    assert CONF_VERIFY_SSL not in submitted

    result = await submit(hass, result["flow_id"], {**submitted, CONF_VERIFY_SSL: False})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert CONF_VERIFY_SSL not in result["result"].data


async def test_tls_entry_stores_verify_ssl_and_dials_https(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """TLS on: ``verify_ssl`` is shown and saved; the session dials ``https`` on the matching websession.

    The fake has no TLS listener, so the library callables are wrapped where
    the flow uses them (the identity probe and the session): their arguments
    are recorded, then the fake answers in their place. The wrapper is not
    called ``probe`` — a local of that name shadows the imported ``probe()``
    for the whole function body (P.8 review Major 1).
    """
    seen: list[tuple[Any, str, Any]] = []
    probed: list[tuple[str, Any]] = []

    def build(http: Any, url: str, **kwargs: Any) -> FakeClient:
        seen.append((http, url, kwargs["ssl"]))
        return miniserver.client

    async def one_probe(http: Any, host: str, **kwargs: Any) -> ApiKeyInfo:
        probed.append((host, kwargs["ssl"]))
        return _probe_answer(miniserver)

    result = await start_user(hass)
    with (
        patch.object(config_flow, "MiniserverClient", side_effect=build),
        patch.object(config_flow, "probe", side_effect=one_probe),
    ):
        result = await submit(
            hass, result["flow_id"], user_input(miniserver, **{CONF_SSL: True, CONF_VERIFY_SSL: False})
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


async def test_host_is_stored_without_surrounding_spaces(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """A host pasted with spaces around it is stored (and dialled) trimmed."""
    result = await start_user(hass)
    host = address(miniserver).host

    result = await submit(hass, result["flow_id"], user_input(miniserver, **{CONF_HOST: f"  {host} "}))

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].data[CONF_HOST] == host


async def test_a_pending_discovery_does_not_end_a_manual_add(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """A DHCP card for the same Miniserver is pending: the manual add still creates the entry, and the card goes."""
    where = address(miniserver)

    class ProbeApi:
        """The in-memory stand-in for the library's one-shot probe client."""

        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        async def probe_api_key(self) -> tuple[ApiKeyInfo, str]:
            return _probe_answer(miniserver), ""

    # The source suite pointed the flow's one-shot probe at the wire fake's
    # port; the in-memory fake listens nowhere, so the probe client itself is
    # the seam.
    with patch.object(config_flow, "HttpApi", ProbeApi):
        card = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": SOURCE_DHCP},
            data=DhcpServiceInfo(ip=where.host, hostname="loxone-test", macaddress="504f94000001"),
        )
    assert card["step_id"] == "discovery_confirm"
    result = await start_user(hass)

    result = await submit(hass, result["flow_id"], user_input(miniserver))

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert hass.config_entries.flow.async_progress_by_handler(DOMAIN) == []


async def test_a_different_serial_at_login_is_checked_again(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """The login's own probe serial is checked too: another, configured device answering in between aborts."""
    stored = "504F94000002"
    MockConfigEntry(domain=DOMAIN, unique_id=stored, data={CONF_HOST: "192.0.2.10"}).add_to_hass(hass)
    answers = iter([MINISERVER_SERIAL, stored])  # identity probe, then the login's probe

    async def probe_answer(http: Any, url: str, **kwargs: Any) -> ApiKeyInfo:
        info = ApiKeyInfo(
            serial=next(answers),
            version=FAKE_FIRMWARE_VERSION,
            https_status=None,
            local=None,
            is_in_trust=None,
        )
        check_firmware_floor(info)
        return info

    miniserver.serial = stored  # the login's session answers with this serial
    with patch.object(config_flow, "probe", side_effect=probe_answer):
        result = await start_user(hass)
        result = await submit(hass, result["flow_id"], user_input(miniserver))

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
