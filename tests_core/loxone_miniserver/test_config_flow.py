"""Test Miniserver setup, identity checks, connection settings, and error recovery."""

import importlib
import logging
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest.mock import PropertyMock, patch

import probatio
import pytest
from aioloxone import ApiKeyInfo, LoxoneConnectionError, TokenData
from aioloxone.testing import FakeClient, Fault
from aioloxone.testing.device import FAKE_DEVICE_NAME, FAKE_FIRMWARE_VERSION, FAKE_PASSWORD, FAKE_USER
from homeassistant.components.loxone_miniserver.const import (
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
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.aiohttp_client import async_get_clientsession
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

#: The fake does not issue a token during login.
SYNTHETIC_TOKEN = "synthetic-token"  # noqa: S105 - an invented value, not a secret

#: Use the library's literal refusal reason to catch a mismatch with the flow.
PROBE_UNPARSABLE_REASON = "probe-reply-unparsable"


async def test_user_step_creates_the_entry_after_a_login(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """Verify that a successful login creates the entry with the submitted settings."""
    result = await start_user(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    issued = TokenData(token=SYNTHETIC_TOKEN, valid_until=1, hash_alg="SHA256")
    with patch.object(FakeClient, "token", new_callable=PropertyMock, return_value=issued):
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
    assert entry.data[CONF_TOKEN] == SYNTHETIC_TOKEN  # setup must not log in a second time
    assert set(entry.data) - {CONF_HOST, CONF_PORT, CONF_SSL, CONF_USERNAME, CONF_PASSWORD} <= TOKEN_DATA_KEYS


@dataclass(frozen=True, slots=True)
class Breaker:
    """Describe an error to inject on the first form submission."""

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
    """Check the expected form error and complete the flow on retry."""
    result = await start_user(hass)
    flow = importlib.import_module("homeassistant.components.loxone_miniserver.config_flow")
    with breaker.arm(miniserver):
        result = await submit(hass, result["flow_id"], user_input(miniserver, **breaker.overrides))
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": breaker.error}
    ours = [r for r in caplog.records if r.name.startswith(flow.__name__.rsplit(".", 1)[0])]
    assert any(r.levelno >= logging.ERROR for r in ours) is breaker.logged

    miniserver.clear_faults()
    miniserver.version = FAKE_FIRMWARE_VERSION
    result = await submit(hass, result["flow_id"], user_input(miniserver))
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == miniserver.serial


async def test_the_probe_answer_identifies_the_box_before_the_login(
    hass: HomeAssistant, miniserver: FakeDevice
) -> None:
    """Claim the probe serial before attempting a login that fails."""
    result = await start_user(hass)

    result = await submit(hass, result["flow_id"], user_input(miniserver, **{CONF_PASSWORD: "wrong"}))

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "invalid_auth"}
    assert hass.config_entries.async_entries(DOMAIN) == []
    assert miniserver.logins == [(FAKE_USER, "wrong")]

    result = await submit(hass, result["flow_id"], user_input(miniserver))
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == miniserver.serial


@pytest.mark.parametrize(
    "stored",
    [pytest.param(MINISERVER_SERIAL, id="verbatim"), pytest.param("50:4f:94:00:00:01", id="other-spelling")],
)
async def test_a_configured_serial_aborts(hass: HomeAssistant, miniserver: FakeDevice, stored: str) -> None:
    """Reject a second entry for the same serial in a different spelling."""
    MockConfigEntry(domain=DOMAIN, unique_id=stored, data={CONF_HOST: "192.0.2.10"}).add_to_hass(hass)
    result = await start_user(hass)

    result = await submit(hass, result["flow_id"], user_input(miniserver))

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1
    assert miniserver.logins == []  # identified before any login: no orphan token


async def test_a_device_without_serial_aborts(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """Abort when the identity probe yields no serial."""

    async def no_serial_probe(http: Any, url: str, **kwargs: Any) -> ApiKeyInfo:
        message = "the API-key probe answer cannot be read"
        raise LoxoneConnectionError(message, reason=PROBE_UNPARSABLE_REASON)

    with patch("homeassistant.components.loxone_miniserver.config_flow.probe", side_effect=no_serial_probe):
        result = await start_user(hass)
        result = await submit(hass, result["flow_id"], user_input(miniserver))

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_serial"
    assert hass.config_entries.async_entries(DOMAIN) == []


async def test_the_user_form_opens_empty(hass: HomeAssistant) -> None:
    """Check that the initial form has no host and defaults to port 80."""
    result = await start_user(hass)

    assert isinstance(marker(result, CONF_HOST).default, probatio.Undefined)
    assert marker(result, CONF_PORT).default() == 80


def test_the_package_runs_no_threaded_udp_discovery() -> None:
    """Check that the integration does not import the threaded UDP discovery probe."""
    flow_file = importlib.import_module("homeassistant.components.loxone_miniserver.config_flow").__file__
    assert flow_file is not None  # an imported module here always has a source file
    package = Path(flow_file).parent
    offenders = [
        str(path.relative_to(package))
        for path in package.rglob("*.py")
        if "aioloxone.discovery" in path.read_text(encoding="utf-8")
    ]
    assert offenders == []


async def test_verify_ssl_is_a_conditional_field(hass: HomeAssistant) -> None:
    """Show the certificate verification field only when TLS is enabled."""
    result = await start_user(hass)

    assert marker(result, CONF_VERIFY_SSL).visible == {"field": CONF_SSL, "value": True}
    assert getattr(marker(result, CONF_HOST), "visible", None) is None


async def test_plain_entry_stores_no_tls_only_key(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """Discard the certificate verification setting when TLS is disabled."""
    result = await start_user(hass)
    submitted = user_input(miniserver)
    assert CONF_VERIFY_SSL not in submitted

    result = await submit(hass, result["flow_id"], {**submitted, CONF_VERIFY_SSL: False})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert CONF_VERIFY_SSL not in result["result"].data
    assert result["result"].unique_id == miniserver.serial


async def test_tls_entry_stores_verify_ssl_and_dials_https(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """Store the certificate verification setting and connect over HTTPS."""
    seen: list[tuple[Any, str, Any]] = []
    probed: list[tuple[str, Any]] = []

    def build(http: Any, url: str, **kwargs: Any) -> FakeClient:
        seen.append((http, url, kwargs["ssl"]))
        return miniserver.client

    async def one_probe(http: Any, host: str, **kwargs: Any) -> ApiKeyInfo:
        probed.append((host, kwargs["ssl"]))
        return _probe_answer(miniserver)

    result = await start_user(hass)
    flow = importlib.import_module("homeassistant.components.loxone_miniserver.config_flow")
    with (
        patch.object(flow, "MiniserverClient", side_effect=build),
        patch.object(flow, "probe", side_effect=one_probe),
    ):
        result = await submit(
            hass, result["flow_id"], user_input(miniserver, **{CONF_SSL: True, CONF_VERIFY_SSL: False})
        )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].data[CONF_SSL] is True
    assert result["result"].data[CONF_VERIFY_SSL] is False
    assert result["result"].unique_id == miniserver.serial
    http, url, ssl = seen[0]
    assert url.startswith("https://")
    assert ssl is None
    assert http is async_get_clientsession(hass, verify_ssl=False)
    # The identity probe dials the https URL and leaves the context to the scheme.
    assert len(probed) == 1
    assert probed[0][0].startswith("https://")
    assert probed[0][1] is None


async def test_host_is_stored_without_surrounding_spaces(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """Trim surrounding spaces from the host before connecting and storing it."""
    result = await start_user(hass)
    host = address(miniserver).host

    result = await submit(hass, result["flow_id"], user_input(miniserver, **{CONF_HOST: f"  {host} "}))

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].data[CONF_HOST] == host
    assert result["result"].unique_id == miniserver.serial


async def test_a_different_serial_at_login_is_checked_again(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """Abort when a configured Miniserver answers during login instead of the probed one."""
    stored = "504F94000002"
    MockConfigEntry(domain=DOMAIN, unique_id=stored, data={CONF_HOST: "192.0.2.10"}).add_to_hass(hass)
    # The identity probe and the authenticated session report different serials.
    identity = ApiKeyInfo(
        serial=MINISERVER_SERIAL,
        version=FAKE_FIRMWARE_VERSION,
        https_status=None,
        local=None,
        is_in_trust=None,
    )

    async def identity_probe(http: Any, url: str, **kwargs: Any) -> ApiKeyInfo:
        return identity

    miniserver.serial = stored  # the login's session answers with this serial
    with patch("homeassistant.components.loxone_miniserver.config_flow.probe", side_effect=identity_probe):
        result = await start_user(hass)
        result = await submit(hass, result["flow_id"], user_input(miniserver))

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
