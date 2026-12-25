"""Test reauthentication after setup and session failures and verify credential updates."""

from typing import Any
from unittest.mock import Mock, PropertyMock, patch

import probatio
import pytest
from aioloxone import ConnectionState, TokenData
from aioloxone.testing import FakeClient, Fault
from aioloxone.testing.device import FAKE_PASSWORD
from homeassistant.components.loxone_miniserver.const import (
    CONF_TOKEN,
    CONF_TOKEN_HASH_ALG,
    CONF_TOKEN_UNSECURE_PASSWORD,
    CONF_TOKEN_VALID_UNTIL,
    TOKEN_DATA_KEYS,
)
from homeassistant.components.loxone_miniserver.runtime import auth_failure_ledger
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry

from .conftest import (
    MINISERVER_SERIAL,
    FakeDevice,
    SessionSeam,
    marker,
    reauth_flows,
    setup_entry,
    submit,
    synthetic_entry,
    wait_until,
)

STALE_TOKEN: dict[str, Any] = {
    CONF_TOKEN: "stale-token-value",
    CONF_TOKEN_VALID_UNTIL: 1,
    CONF_TOKEN_HASH_ALG: "SHA256",
    CONF_TOKEN_UNSECURE_PASSWORD: False,
}

#: The token the successful login answers with (the fake issues none).
SYNTHETIC_TOKEN = "synthetic-token"  # noqa: S105 - an invented value, not a secret


def _stale_entry(**overrides: Any) -> MockConfigEntry:
    """Create an entry with stale credentials and a stored token."""
    return synthetic_entry(**{CONF_PASSWORD: "outdated", **STALE_TOKEN, **overrides})


def _issued_token() -> Any:
    """Patch the fake client's token so the login reads back *SYNTHETIC_TOKEN*."""
    return patch.object(
        FakeClient,
        "token",
        new_callable=PropertyMock,
        return_value=TokenData(token=SYNTHETIC_TOKEN, valid_until=1, hash_alg="SHA256"),
    )


async def test_user_blocked_at_runtime_starts_reauth_without_a_reconnect_storm(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """Start reauthentication after a fatal session refusal and stop reconnecting."""
    entry = synthetic_entry()
    await setup_entry(hass, entry)
    runtime = entry.runtime_data
    fake_session.fake.inject(Fault.CLOSE_4003)
    await wait_until(lambda: runtime.session.state is ConnectionState.AUTH_REQUIRED)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert runtime.connected is False
    assert len(reauth_flows(hass, entry)) == 1
    assert runtime.session.stats.reconnects == 0  # stopped on the fatal row, no second pass


@pytest.mark.parametrize(
    ("fault", "params", "key"),
    [
        pytest.param(Fault.HTTP_STATUS, {"code": 401}, "invalid_auth", id="http-401"),
        pytest.param(Fault.CLOSE_4003, {}, "user_blocked", id="close-4003"),
        pytest.param(Fault.CLOSE_4006, {}, "user_disabled", id="close-4006"),
    ],
)
async def test_setup_auth_failure_starts_reauth(
    hass: HomeAssistant,
    fake_session: SessionSeam,
    fault: Fault,
    params: dict[str, Any],
    key: str,
) -> None:
    """Start reauthentication when setup fails on authentication."""
    client = FakeClient(serial=MINISERVER_SERIAL)
    client.inject(fault, **params)
    fake_session.add(client)
    entry = synthetic_entry()

    await setup_entry(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == key
    assert len(reauth_flows(hass, entry)) == 1


@pytest.mark.usefixtures("mock_setup_entry")
async def test_reauth_replaces_password_and_token_and_reloads(
    hass: HomeAssistant, miniserver: FakeDevice, mock_setup_entry: Mock
) -> None:
    """Recover from a wrong password, replace the credentials, and reload the entry."""
    entry = _stale_entry(serial=MINISERVER_SERIAL.lower())
    entry.add_to_hass(hass)

    result = dict(await entry.start_reauth_flow(hass))
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"
    assert [str(key) for key in result["data_schema"].schema] == [CONF_PASSWORD]
    assert marker(result, CONF_PASSWORD).description is None
    assert isinstance(marker(result, CONF_PASSWORD).default, probatio.Undefined)
    assert result["description_placeholders"][CONF_USERNAME] == entry.data[CONF_USERNAME]

    result = await submit(hass, result["flow_id"], {CONF_PASSWORD: "still-wrong"})
    assert result["errors"] == {"base": "invalid_auth"}
    assert marker(result, CONF_PASSWORD).description is None
    assert isinstance(marker(result, CONF_PASSWORD).default, probatio.Undefined)

    with _issued_token():
        result = await submit(hass, result["flow_id"], {CONF_PASSWORD: FAKE_PASSWORD})
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.unique_id == MINISERVER_SERIAL.lower()
    assert entry.data[CONF_PASSWORD] == FAKE_PASSWORD
    assert entry.data[CONF_TOKEN] == SYNTHETIC_TOKEN
    assert entry.data[CONF_TOKEN_VALID_UNTIL] == 1
    assert set(STALE_TOKEN) <= TOKEN_DATA_KEYS
    assert mock_setup_entry.await_count == 1


@pytest.mark.usefixtures("mock_setup_entry")
async def test_reauth_recovers_from_a_blocked_user(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """Complete reauthentication after a blocked user becomes available."""
    entry = _stale_entry()
    entry.add_to_hass(hass)
    result = dict(await entry.start_reauth_flow(hass))

    miniserver.inject(Fault.CLOSE_4003)
    result = await submit(hass, result["flow_id"], {CONF_PASSWORD: FAKE_PASSWORD})
    assert result["errors"] == {"base": "user_blocked"}

    miniserver.clear_faults()
    with _issued_token():
        result = await submit(hass, result["flow_id"], {CONF_PASSWORD: FAKE_PASSWORD})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.unique_id == MINISERVER_SERIAL


@pytest.mark.usefixtures("mock_setup_entry")
async def test_reauth_against_another_miniserver_aborts(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """Abort reauthentication when a different Miniserver answers."""
    entry = _stale_entry(serial="504F94000002")  # a different device on the same address
    entry.add_to_hass(hass)
    result = dict(await entry.start_reauth_flow(hass))

    result = await submit(hass, result["flow_id"], {CONF_PASSWORD: FAKE_PASSWORD})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "unique_id_mismatch"
    assert entry.data[CONF_PASSWORD] == "outdated"
    assert entry.data[CONF_TOKEN] == STALE_TOKEN[CONF_TOKEN]
    assert miniserver.logins == []  # identified before any login: no orphan token


@pytest.mark.usefixtures("mock_setup_entry")
async def test_reauth_login_uses_the_entry_401_ledger(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """Reuse the entry's authentication failure ledger during reauthentication."""
    entry = _stale_entry()
    entry.add_to_hass(hass)
    ledger = auth_failure_ledger(hass, entry.entry_id)
    ledger.record(0.0)
    result = dict(await entry.start_reauth_flow(hass))

    with _issued_token():
        result = await submit(hass, result["flow_id"], {CONF_PASSWORD: FAKE_PASSWORD})

    assert result["reason"] == "reauth_successful"
    assert miniserver.ledger is ledger
