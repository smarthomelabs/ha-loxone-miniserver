"""Reauthentication (WP-B.4): password-only form, token replaced, serial checked, reload."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest
from aioloxone.testing import Fault
from custom_components.loxone_miniserver.const import CONF_TOKEN, TOKEN_DATA_KEYS
from custom_components.loxone_miniserver.runtime import auth_failure_ledger
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.data_entry_flow import FlowResultType
from tests.config_flow.conftest import STALE_TOKEN, submit

if TYPE_CHECKING:
    from unittest.mock import AsyncMock

    from aioloxone.testing import MiniserverHarness
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import EntryFactory


def _stale_entry(factory: EntryFactory, harness: MiniserverHarness, **data: Any) -> MockConfigEntry:
    """An entry for *harness*'s fake with an outdated password and a stored token."""
    return factory(harness, **{CONF_PASSWORD: "outdated", **STALE_TOKEN, **data})


async def test_reauth_replaces_password_and_token_and_reloads(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    mock_setup_entry: AsyncMock,
) -> None:
    """Wrong password shows ``invalid_auth``; the right one replaces password and token, then reloads."""
    entry = _stale_entry(loxone_entry_factory, loxone_harness)
    entry.add_to_hass(hass)

    result = dict(await entry.start_reauth_flow(hass))
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"
    assert [str(key) for key in result["data_schema"].schema] == [CONF_PASSWORD]
    assert result["description_placeholders"][CONF_USERNAME] == loxone_harness.fake.config.username

    result = await submit(hass, result["flow_id"], {CONF_PASSWORD: "still-wrong"})
    assert result["errors"] == {"base": "invalid_auth"}

    result = await submit(hass, result["flow_id"], {CONF_PASSWORD: loxone_harness.fake.config.credential})
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_PASSWORD] == loxone_harness.fake.config.credential
    assert entry.data[CONF_TOKEN] != STALE_TOKEN[CONF_TOKEN]  # the stale token did not survive …
    assert entry.data[CONF_TOKEN] in loxone_harness.fake.issued_tokens  # … the login's fresh one replaced it
    assert set(STALE_TOKEN) <= TOKEN_DATA_KEYS
    assert mock_setup_entry.await_count == 1  # the reload


@pytest.mark.usefixtures("mock_setup_entry")
async def test_reauth_recovers_from_a_blocked_user(
    hass: HomeAssistant, loxone_harness: MiniserverHarness, loxone_entry_factory: EntryFactory
) -> None:
    """``user_blocked`` shows on the form; once the block is gone the next try succeeds."""
    entry = _stale_entry(loxone_entry_factory, loxone_harness)
    entry.add_to_hass(hass)
    result = dict(await entry.start_reauth_flow(hass))

    loxone_harness.inject(Fault.CLOSE_4003)
    result = await submit(hass, result["flow_id"], {CONF_PASSWORD: loxone_harness.fake.config.credential})
    assert result["errors"] == {"base": "user_blocked"}

    loxone_harness.fake.clear_faults()
    result = await submit(hass, result["flow_id"], {CONF_PASSWORD: loxone_harness.fake.config.credential})
    assert result["reason"] == "reauth_successful"


@pytest.mark.usefixtures("mock_setup_entry")
async def test_reauth_against_another_miniserver_aborts(
    hass: HomeAssistant, loxone_harness: MiniserverHarness, loxone_entry_factory: EntryFactory
) -> None:
    """Another serial at the entry's address aborts with the standard ``unique_id_mismatch``."""
    entry = _stale_entry(loxone_entry_factory, loxone_harness)
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, unique_id="504F94000002")
    result = dict(await entry.start_reauth_flow(hass))

    result = await submit(hass, result["flow_id"], {CONF_PASSWORD: loxone_harness.fake.config.credential})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "unique_id_mismatch"
    assert entry.data[CONF_PASSWORD] == "outdated"
    assert entry.data[CONF_TOKEN] == STALE_TOKEN[CONF_TOKEN]
    assert loxone_harness.fake.issued_tokens == ()  # identified before any login: no orphan token


@pytest.mark.usefixtures("mock_setup_entry")
async def test_reauth_login_uses_the_entry_401_ledger(
    hass: HomeAssistant, loxone_harness: MiniserverHarness, loxone_entry_factory: EntryFactory
) -> None:
    """The flow's login shares the entry's ledger: its success empties the transient-401 window."""
    entry = _stale_entry(loxone_entry_factory, loxone_harness)
    entry.add_to_hass(hass)
    ledger = auth_failure_ledger(hass, entry.entry_id)
    ledger.record(0.0)
    result = dict(await entry.start_reauth_flow(hass))

    await submit(hass, result["flow_id"], {CONF_PASSWORD: loxone_harness.fake.config.credential})

    assert ledger.failures == 0
