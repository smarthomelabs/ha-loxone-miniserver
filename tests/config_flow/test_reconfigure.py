"""Reconfigure (WP-B.4): host, port and TLS of an entry; the serial must stay the same."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest
from aioloxone.testing import Fault
from custom_components.loxone_miniserver.const import (
    CONF_HOST,
    CONF_PORT,
    CONF_SSL,
    CONF_TOKEN,
    CONF_VERIFY_SSL,
)
from custom_components.loxone_miniserver.runtime import auth_failure_ledger
from homeassistant.data_entry_flow import FlowResultType
from tests.config_flow.conftest import STALE_TOKEN, address, submit

if TYPE_CHECKING:
    from unittest.mock import AsyncMock

    from aioloxone.testing import MiniserverHarness
    from homeassistant.core import HomeAssistant
    from tests.conftest import EntryFactory, FakeConfigFactory, HarnessFactory


def _connection(harness: MiniserverHarness) -> dict[str, Any]:
    where = address(harness)
    return {CONF_HOST: where.host, CONF_PORT: where.port, CONF_SSL: False}


async def test_reconfigure_moves_the_entry_to_the_new_address(  # noqa: PLR0913 - fixture-heavy: two fakes and an entry
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    mock_setup_entry: AsyncMock,
) -> None:
    """The same Miniserver at another port: a failed try shows ``cannot_connect``, the next one moves the entry.

    The old TLS-only key and the old token do not survive: a hidden field is not
    saved, and the token keys are replaced as a set.
    """
    moved = await loxone_harness_factory(loxone_fake_config_factory())  # same serial, another port
    entry = loxone_entry_factory(loxone_harness, **{CONF_VERIFY_SSL: True, **STALE_TOKEN})
    entry.add_to_hass(hass)
    result = dict(await entry.start_reconfigure_flow(hass))
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"

    moved.inject(Fault.HTTP_STATUS, code=500, path="/jdev/cfg/apiKey")
    result = await submit(hass, result["flow_id"], _connection(moved))
    assert result["errors"] == {"base": "cannot_connect"}

    result = await submit(hass, result["flow_id"], _connection(moved))
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_PORT] == address(moved).port
    assert CONF_VERIFY_SSL not in entry.data
    assert entry.data[CONF_TOKEN] in moved.fake.issued_tokens
    assert mock_setup_entry.await_count == 1


@pytest.mark.usefixtures("mock_setup_entry")
async def test_reconfigure_to_another_miniserver_aborts(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
) -> None:
    """Another serial at the new address aborts with the standard ``unique_id_mismatch``; nothing moves."""
    other = await loxone_harness_factory(loxone_fake_config_factory(serial="504F94000002"))
    entry = loxone_entry_factory(loxone_harness)
    entry.add_to_hass(hass)
    result = dict(await entry.start_reconfigure_flow(hass))

    result = await submit(hass, result["flow_id"], _connection(other))

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "unique_id_mismatch"
    assert entry.data[CONF_PORT] == address(loxone_harness).port
    assert other.fake.issued_tokens == ()  # identified before any login: no orphan token


@pytest.mark.usefixtures("mock_setup_entry")
async def test_reconfigure_login_uses_the_entry_401_ledger(
    hass: HomeAssistant, loxone_harness: MiniserverHarness, loxone_entry_factory: EntryFactory
) -> None:
    """The flow's login shares the entry's ledger: its success empties the transient-401 window."""
    entry = loxone_entry_factory(loxone_harness)
    entry.add_to_hass(hass)
    ledger = auth_failure_ledger(hass, entry.entry_id)
    ledger.record(0.0)
    result = dict(await entry.start_reconfigure_flow(hass))

    result = await submit(hass, result["flow_id"], _connection(loxone_harness))

    assert result["reason"] == "reconfigure_successful"
    assert ledger.failures == 0
