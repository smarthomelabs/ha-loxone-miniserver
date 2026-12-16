"""Reauthentication (WP-P.22c2 runtime half; flow half ported by WP P.23b B3).

PR 1 ships the reauth steps (owner decision, review P.23 B3): setup and the
runtime close-4003 path start the flow, so PR 1 must answer it. The runtime
half came from ``tests/test_entry.py`` with ``test_dhcp.py``'s placement rule
(the P.22a review blocker-1 lesson); the flow half is
``tests/config_flow/test_reauth.py`` on this layout's seams — the ``miniserver``
fixture for the flow's probe and client, and the library fake's token answered
by the same ``PropertyMock`` pattern ``test_config_flow.py`` uses (the fake
issues no token; rule 2: invented values only).
"""

from __future__ import annotations

from typing import Any
from unittest.mock import Mock, PropertyMock, patch

import pytest
from aioloxone import ConnectionState, TokenData
from aioloxone.testing import FakeClient, Fault
from aioloxone.testing.device import FAKE_PASSWORD
from homeassistant.components.loxone_miniserver.const import (
    CONF_PASSWORD,
    CONF_TOKEN,
    CONF_TOKEN_HASH_ALG,
    CONF_TOKEN_UNSECURE_PASSWORD,
    CONF_TOKEN_VALID_UNTIL,
    CONF_USERNAME,
    TOKEN_DATA_KEYS,
)
from homeassistant.components.loxone_miniserver.runtime import auth_failure_ledger
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry

from .conftest import (
    MINISERVER_SERIAL,
    FakeDevice,
    SessionSeam,
    reauth_flows,
    setup_entry,
    submit,
    synthetic_entry,
    wait_until,
)

#: The token keys of an entry whose credentials went stale (rule 2: invented).
STALE_TOKEN: dict[str, Any] = {
    CONF_TOKEN: "stale-token-value",
    CONF_TOKEN_VALID_UNTIL: 1,
    CONF_TOKEN_HASH_ALG: "SHA256",
    CONF_TOKEN_UNSECURE_PASSWORD: False,
}

#: The token the successful login answers with (the fake issues none).
SYNTHETIC_TOKEN = "synthetic-token"  # noqa: S105 - an invented value, not a secret


def _stale_entry(**overrides: Any) -> MockConfigEntry:
    """An entry with an outdated password and a stored token, for the flow tests."""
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
    """Close 4003 after setup: reauth from the callback, the entry stays loaded, unavailable, no retry.

    The callback starts the flow (``entry.async_start_reauth``); a setup
    exception raised there would do nothing (``services-and-events.md`` §4).
    The source additionally watched the dispatcher signal and the task ending;
    the in-memory fake keeps ``run()`` alive after a fatal row until the entry
    unloads, so the storm is read off the fake's own reconnect counter here.
    """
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
    """Setup refused on auth -> ``SETUP_ERROR`` with its key, and one reauth flow in progress.

    The setup-time half of the source's reauth assertions (P.22c review M1):
    a ``ConfigEntryAuthFailed`` from setup must open the reauth card, not
    merely fail the entry. The faults are the ones the ported
    ``test_init.py`` uses: the in-memory fake answers the login with the same
    401 the device sends for a wrong password, and closes with the codes the
    wire answers for a blocked or disabled user.
    """
    client = FakeClient(serial=MINISERVER_SERIAL)
    client.inject(fault, **params)
    fake_session.add(client)
    entry = synthetic_entry()

    await setup_entry(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == key
    assert len(reauth_flows(hass, entry)) == 1


# ---------------------------------------------------------------------- flow half


@pytest.mark.usefixtures("mock_setup_entry")
async def test_reauth_replaces_password_and_token_and_reloads(
    hass: HomeAssistant, miniserver: FakeDevice, mock_setup_entry: Mock
) -> None:
    """Wrong password shows ``invalid_auth``; the right one replaces password and token, then reloads."""
    entry = _stale_entry(serial=MINISERVER_SERIAL.lower())
    entry.add_to_hass(hass)

    result = dict(await entry.start_reauth_flow(hass))
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"
    assert [str(key) for key in result["data_schema"].schema] == [CONF_PASSWORD]
    assert result["description_placeholders"][CONF_USERNAME] == entry.data[CONF_USERNAME]

    result = await submit(hass, result["flow_id"], {CONF_PASSWORD: "still-wrong"})
    assert result["errors"] == {"base": "invalid_auth"}

    with _issued_token():
        result = await submit(hass, result["flow_id"], {CONF_PASSWORD: FAKE_PASSWORD})
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.unique_id == MINISERVER_SERIAL.lower()
    assert entry.data[CONF_PASSWORD] == FAKE_PASSWORD
    assert entry.data[CONF_TOKEN] == SYNTHETIC_TOKEN  # the stale token did not survive …
    assert entry.data[CONF_TOKEN_VALID_UNTIL] == 1  # … the login's fresh one replaced it, as a set
    assert set(STALE_TOKEN) <= TOKEN_DATA_KEYS
    assert mock_setup_entry.await_count == 1  # the reload


@pytest.mark.usefixtures("mock_setup_entry")
async def test_reauth_recovers_from_a_blocked_user(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """``user_blocked`` shows on the form; once the block is gone the next try succeeds."""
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
    """Another serial at the entry's address aborts with the standard ``unique_id_mismatch``."""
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
    """The flow's login is handed the entry's 401 ledger: a success ends the window with it.

    The source asserted ``ledger.failures == 0`` after the flow's success; the
    clear is the real client's job (``aioloxone`` session), which the
    ``miniserver`` seam replaces, so what the seam can prove is the wiring:
    the ``auth_failures`` the flow passes is the same ledger object
    ``entry.py`` would build a session with.
    """
    entry = _stale_entry()
    entry.add_to_hass(hass)
    ledger = auth_failure_ledger(hass, entry.entry_id)
    ledger.record(0.0)
    result = dict(await entry.start_reauth_flow(hass))

    with _issued_token():
        result = await submit(hass, result["flow_id"], {CONF_PASSWORD: FAKE_PASSWORD})

    assert result["reason"] == "reauth_successful"
    assert miniserver.ledger is ledger
