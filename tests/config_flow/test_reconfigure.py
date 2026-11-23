"""Reconfigure (WP-B.4): host, port and TLS of an entry; a changed serial opens the replace path (WP-C.4)."""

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
    DOMAIN,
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
async def test_reconfigure_offers_replacement_for_another_miniserver(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
) -> None:
    """Another serial at the new address shows the replace step first — and earned no token yet.

    The replacement is never silent (``storage-layout.md`` §4: replace, never
    re-key): identity is checked on the probe, **before** any login, so
    declining costs nothing.
    """
    other = await loxone_harness_factory(loxone_fake_config_factory(serial="504F94000002"))
    entry = loxone_entry_factory(loxone_harness)
    entry.add_to_hass(hass)
    result = dict(await entry.start_reconfigure_flow(hass))

    result = await submit(hass, result["flow_id"], _connection(other))

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "replaced_confirm"
    assert result["description_placeholders"]["new_serial"] == "504F94000002"
    assert result["description_placeholders"]["old_serial"] == "504F94000001"
    assert entry.data[CONF_PORT] == address(loxone_harness).port  # nothing moved yet
    assert other.fake.issued_tokens == ()  # identified before any login: no orphan token


@pytest.mark.usefixtures("mock_setup_entry")
async def test_reconfigure_replacement_creates_a_new_entry_and_removes_the_old(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
) -> None:
    """Confirming replaces the entry: the new serial keys it, title and options carry, no takeover record.

    The new entry is a fresh start (new serial, new project, new token); the
    old entry is removed once the new one exists — exactly what a manual
    remove-and-add would do, in one confirmed step.
    """
    other = await loxone_harness_factory(loxone_fake_config_factory(serial="504F94000002"))
    entry = loxone_entry_factory(loxone_harness)
    entry.add_to_hass(hass)
    # any owner-set options must carry to the replacement
    hass.config_entries.async_update_entry(entry, options={"enable_value_links": True})
    old_id = entry.entry_id
    title = entry.title
    result = dict(await entry.start_reconfigure_flow(hass))
    result = await submit(hass, result["flow_id"], _connection(other))
    assert result["step_id"] == "replaced_confirm"

    result = await submit(hass, result["flow_id"], {})
    await hass.async_block_till_done()

    # the reconfigure flow itself can only abort (core forbids creating an
    # entry there): the create ran as the nested replace flow it started
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "replaced"
    entries = hass.config_entries.async_entries(DOMAIN)
    assert len(entries) == 1
    new = entries[0]
    assert new.entry_id != old_id
    assert new.unique_id == "504F94000002"  # keyed by the answering serial, never re-keyed in place
    assert new.title == title  # the owner knows it by its name, not its serial
    assert new.data[CONF_HOST] == address(other).host
    assert new.data[CONF_PORT] == address(other).port
    assert new.data[CONF_TOKEN] in other.fake.issued_tokens  # exactly one fresh token
    assert "takeover" not in new.data  # a new Miniserver is not a taken-over one
    assert dict(new.options) == {"enable_value_links": True}
    assert hass.config_entries.async_get_entry(old_id) is None  # the old serial's entry is gone


@pytest.mark.usefixtures("mock_setup_entry")
async def test_reconfigure_replacement_aborts_when_the_new_serial_is_taken(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
) -> None:
    """The confirming re-check: a third Miniserver already owns that serial — ``already_configured``, nothing moves."""
    other_fake = loxone_fake_config_factory(serial="504F94000002")
    other = await loxone_harness_factory(other_fake)
    competing = loxone_entry_factory(await loxone_harness_factory(other_fake))
    entry = loxone_entry_factory(loxone_harness)
    entry.add_to_hass(hass)
    competing.add_to_hass(hass)
    result = dict(await entry.start_reconfigure_flow(hass))
    result = await submit(hass, result["flow_id"], _connection(other))
    assert result["step_id"] == "replaced_confirm"

    result = await submit(hass, result["flow_id"], {})
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert hass.config_entries.async_get_entry(entry.entry_id) is entry  # both entries untouched
    assert hass.config_entries.async_get_entry(competing.entry_id) is competing


@pytest.mark.usefixtures("mock_setup_entry")
async def test_reconfigure_replacement_shows_the_form_again_when_the_answer_is_stale(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
) -> None:
    """The confirm re-probes: a refusal shows this form again and reaches nothing.

    The page can sit open while the owner walks to the distribution board, so
    the confirm never trusts the earlier probe — and a failed re-probe ends
    nowhere near the registry: the old entry still stands at the old address,
    and the device that refused the login earned no token.
    """
    other = await loxone_harness_factory(loxone_fake_config_factory(serial="504F94000002"))
    entry = loxone_entry_factory(loxone_harness)
    entry.add_to_hass(hass)
    old_port = address(loxone_harness).port
    result = dict(await entry.start_reconfigure_flow(hass))
    result = await submit(hass, result["flow_id"], _connection(other))
    assert result["step_id"] == "replaced_confirm"

    other.inject(Fault.HTTP_STATUS, code=500, path="/jdev/cfg/apiKey")
    result = await submit(hass, result["flow_id"], {})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "replaced_confirm"
    assert result["errors"] == {"base": "cannot_connect"}
    assert entry.data[CONF_PORT] == old_port  # nothing moved on a refusal

    other.clear_faults()
    result = await submit(hass, result["flow_id"], {})
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "replaced"
    assert hass.config_entries.async_get_entry(entry.entry_id) is None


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
