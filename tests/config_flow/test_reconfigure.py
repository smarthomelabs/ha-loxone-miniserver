"""Reconfigure (WP-B.4, D-3): host, port and TLS of an entry; another serial answering aborts.

Owner decision D-3 (audit M1, core plan P.16): reconfigure never replaces an
entry. When a *different* Miniserver answers at the typed address, the flow
aborts ``unique_id_mismatch`` — identity before login, so the abort issues no
token — and the hardware swap is handled by the fixable ``miniserver_replaced``
repair on the entry that then fails to load (:mod:`replaced.py`; tested in
``tests/repairs/test_replaced.py``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest
from aioloxone.testing import Fault
from custom_components.loxone_miniserver.const import CONF_TOKEN, DOMAIN
from custom_components.loxone_miniserver.runtime import auth_failure_ledger
from homeassistant.const import CONF_HOST, CONF_PORT, CONF_SSL, CONF_VERIFY_SSL
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry
from tests.config_flow.conftest import STALE_TOKEN, address, marker, submit
from tests.conftest import FakeConfigFactory, HarnessFactory

if TYPE_CHECKING:
    from unittest.mock import AsyncMock

    from aioloxone.testing import MiniserverHarness
    from homeassistant.core import HomeAssistant
    from tests.conftest import EntryFactory


def _connection(harness: MiniserverHarness) -> dict[str, Any]:
    where = address(harness)
    return {CONF_HOST: where.host, CONF_PORT: where.port, CONF_SSL: False}


async def test_reconfigure_suggests_stored_then_submitted_connection_settings(hass: HomeAssistant) -> None:
    """Use stored connection settings on open and submitted settings after an error."""
    stored = {CONF_HOST: "192.0.2.10", CONF_PORT: 443, CONF_SSL: True, CONF_VERIFY_SSL: False}
    entry = MockConfigEntry(domain=DOMAIN, data=stored)
    entry.add_to_hass(hass)
    result = dict(await entry.start_reconfigure_flow(hass))
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"
    assert {key.schema: key.description["suggested_value"] for key in result["data_schema"].schema} == stored

    submitted = {CONF_HOST: "bad host", CONF_PORT: 80, CONF_SSL: False}
    result = await submit(hass, result["flow_id"], submitted)
    assert result["errors"] == {"base": "invalid_host"}
    assert {
        key.schema: key.description["suggested_value"] for key in result["data_schema"].schema if key.description
    } == submitted
    assert marker(result, CONF_VERIFY_SSL).visible == {"field": CONF_SSL, "value": True}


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
async def test_another_miniserver_answering_aborts_before_any_login(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
) -> None:
    """D-3: a foreign serial at the typed address aborts ``unique_id_mismatch`` and earns no token.

    The check is the probe's, before the login: the new box was never logged
    into, its entry data stays exactly as it was, and no nested flow, entry
    removal or private source runs (audit M1 — the deleted replace path).
    """
    box = await loxone_harness_factory(loxone_fake_config_factory(serial="504F94000002"))
    entry = loxone_entry_factory(loxone_harness)
    entry.add_to_hass(hass)
    before = dict(entry.data)
    tokens_before = box.fake.issued_tokens

    result = dict(await entry.start_reconfigure_flow(hass))
    result = await submit(hass, result["flow_id"], _connection(box))

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "unique_id_mismatch"
    assert box.fake.issued_tokens == tokens_before  # identity before login: the box never saw credentials
    assert dict(entry.data) == before
    assert hass.config_entries.async_get_entry(entry.entry_id) is entry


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
