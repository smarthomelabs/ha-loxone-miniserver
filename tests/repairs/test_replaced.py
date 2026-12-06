"""The D-3 "Miniserver replaced" repair: setup refusal, re-key fix flow, claimed-serial refusal.

Reconfigure only aborts (``tests/config_flow/test_reconfigure.py``); this file
covers the other half of owner decision D-3: entry setup refuses a *different*
serial with ``ConfigEntryError`` plus a fixable card, and the card's fix flow
(:mod:`replaced.py`) re-keys the entry, its hub device and its serial-keyed
entity records onto the new Miniserver — entity ids and history stay. The fake
Miniserver's serial is a live knob: switching it after setup is exactly what a
hardware swap looks like from the integration's side.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from aioloxone.testing import Fault
from custom_components.loxone_miniserver import issues
from custom_components.loxone_miniserver import repairs as integration_repairs
from custom_components.loxone_miniserver.const import CONF_PASSWORD, CONF_TOKEN, DOMAIN
from custom_components.loxone_miniserver.issues import ISSUE_DATA_ENTRY_ID, ISSUE_KEY_REPLACED
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.components.repairs import process_repair_fix_flow, start_repair_fix_flow
from tests.conftest import FAKE_SERIAL

if TYPE_CHECKING:
    from aioloxone.testing import MiniserverHarness
    from tests.conftest import EntryFactory, SetupIntegration

#: A second synthetic serial: what a swapped box reports (same fixture house).
NEW_SERIAL: Final = "504F94000002"


def _issue_id(entry_id: str) -> str:
    """The entry-scoped id of the replaced card."""
    return f"{ISSUE_KEY_REPLACED}_{entry_id}"


def _serial_records(hass: HomeAssistant, entry_id: str, serial: str) -> dict[str, str]:
    """``entity_id -> unique_id`` for this entry's records whose unique id starts with *serial*-."""
    return {
        record.entity_id: record.unique_id
        for record in er.async_entries_for_config_entry(er.async_get(hass), entry_id)
        if record.unique_id.startswith(f"{serial}-")
    }


async def _open_fix_flow(hass: HomeAssistant, hass_client: Any, entry_id: str) -> tuple[Any, dict[str, Any]]:
    """Open the repair UI for the entry's replaced card and return the client with the first result."""
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    result = await start_repair_fix_flow(client, DOMAIN, _issue_id(entry_id))
    return client, dict(result)


async def test_setup_with_a_different_serial_fails_the_entry_and_raises_the_card(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
) -> None:
    """A foreign serial at the stored address: ``SETUP_ERROR``, the fixable card, and no hub device.

    Nothing of the wrong box is registered: the identity check runs before
    adoption, the hub and the platforms (D-3); the card names both serials.
    """
    base = loxone_entry_factory(loxone_harness)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=base.title,
        data=dict(base.data),
        unique_id=NEW_SERIAL,  # the entry belongs to a box that is gone
        version=base.version,
        minor_version=base.minor_version,
    )
    entry.add_to_hass(hass)

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_ERROR
    issue = ir.async_get(hass).issues.get((DOMAIN, _issue_id(entry.entry_id)))
    assert issue is not None
    assert issue.is_fixable
    assert issue.translation_key == ISSUE_KEY_REPLACED
    assert issue.data == {ISSUE_DATA_ENTRY_ID: entry.entry_id, "new_serial": FAKE_SERIAL}
    registry = dr.async_get(hass)
    assert dr.async_entries_for_config_entry(registry, entry.entry_id) == []
    assert registry.async_get_device_by_identifier((DOMAIN, FAKE_SERIAL), entry.entry_id) is None


async def test_the_card_is_fixable_without_the_entry_being_loaded(hass: HomeAssistant) -> None:
    """The fix flow is registered for the card's prefix even before the integration set up anything."""
    assert await async_setup_component(hass, "repairs", {})
    flow = await integration_repairs.async_create_fix_flow(hass, _issue_id("nowhere"), None)
    assert type(flow).__name__ == "MiniserverReplacedFixFlow"


async def test_a_replaced_miniserver_is_repaired_onto_the_new_serial(
    hass: HomeAssistant,
    hass_client: Any,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The whole circle on one entry: new serial answers, the fix flow re-keys, the entry reloads.

    Hub identifier, ``serial_number``, MAC connection, every ``<serial>-…``
    entity unique id (the four hub diagnostics and the health rows) and the
    entry's ``unique_id`` all move to the new serial; the **entity ids** they
    carry do not — that is the point of D-3 — and the token in the data is the
    login this flow just earned.
    """
    entry = loxone_entry_factory(loxone_harness)
    await setup_integration(hass, entry, platforms=[Platform.SENSOR])
    serial_records = _serial_records(hass, entry.entry_id, FAKE_SERIAL)
    assert len(serial_records) >= 6  # four hub diagnostics + the health rows at least
    hub = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, FAKE_SERIAL), entry.entry_id)
    assert hub is not None

    loxone_harness.fake.config.serial = NEW_SERIAL  # the hardware swap
    issues.async_raise_miniserver_replaced(hass, entry, new_serial=NEW_SERIAL)
    client, result = await _open_fix_flow(hass, hass_client, entry.entry_id)
    assert result["type"] == "form"
    assert result["step_id"] == "confirm"

    final = dict(await process_repair_fix_flow(client, result["flow_id"], {CONF_PASSWORD: "test"}))
    await hass.async_block_till_done()

    assert final["type"] == "create_entry"
    assert (DOMAIN, _issue_id(entry.entry_id)) not in ir.async_get(hass).issues
    assert entry.unique_id == NEW_SERIAL
    assert entry.state is ConfigEntryState.LOADED
    assert entry.data[CONF_TOKEN] in loxone_harness.fake.issued_tokens

    registry = dr.async_get(hass)
    moved = registry.async_get(hub.id)
    assert moved is not None
    assert isinstance(moved, dr.DeviceEntry)  # a main device, never a child (I-D1)
    assert moved.identifiers == {(DOMAIN, NEW_SERIAL)}
    assert moved.serial_number == NEW_SERIAL
    assert moved.connections == {("mac", "50:4f:94:00:00:02")}
    assert registry.async_get_device_by_identifier((DOMAIN, FAKE_SERIAL), entry.entry_id) is None

    after = _serial_records(hass, entry.entry_id, NEW_SERIAL)
    assert set(after) == set(serial_records)  # same entity ids, new spelling
    assert all(unique_id.startswith(f"{NEW_SERIAL}-") for unique_id in after.values())
    assert _serial_records(hass, entry.entry_id, FAKE_SERIAL) == {}


async def test_a_box_that_does_not_answer_shows_cannot_connect(
    hass: HomeAssistant,
    hass_client: Any,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """No login, no change while the box is unreachable; the card stays up for a later try."""
    # the domain is set up on the responding box; the card sits on the entry whose re-login keeps failing
    await setup_integration(hass, loxone_entry_factory(loxone_harness), platforms=[Platform.SENSOR])
    base = loxone_entry_factory(loxone_harness)
    entry = MockConfigEntry(
        domain=DOMAIN,
        entry_id="replaced-offline",
        title="Test Miniserver",
        unique_id=NEW_SERIAL,
        data={**base.data, CONF_TOKEN: "stale-token"},
    )
    entry.add_to_hass(hass)
    issues.async_raise_miniserver_replaced(hass, entry, new_serial="504F94009999")
    await async_setup_component(hass, "repairs", {})
    loxone_harness.inject(Fault.HTTP_STATUS, code=500, path="/jdev/cfg/apiKey")
    tokens_before = loxone_harness.fake.issued_tokens
    view = await hass_client()
    started = await start_repair_fix_flow(view, DOMAIN, _issue_id(entry.entry_id))
    flow_id = started["flow_id"]
    final = await process_repair_fix_flow(view, flow_id, {"password": "test"})
    assert final["step_id"] == "confirm"
    assert final["errors"] == {"base": "cannot_connect"}
    assert loxone_harness.fake.issued_tokens == tokens_before
    assert entry.unique_id == NEW_SERIAL
    assert (DOMAIN, _issue_id(entry.entry_id)) in ir.async_get(hass).issues


async def test_a_fix_for_an_entry_that_is_gone_aborts(
    hass: HomeAssistant,
    hass_client: Any,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """An issue outliving its entry: the flow aborts ``entry_not_found`` rather than crash."""
    entry = loxone_entry_factory(loxone_harness)
    await setup_integration(hass, entry, platforms=[Platform.SENSOR])
    await hass.config_entries.async_remove(entry.entry_id)
    await async_setup_component(hass, "repairs", {})
    ir.async_create_issue(
        hass,
        DOMAIN,
        "miniserver_replaced_gone",
        is_fixable=True,
        is_persistent=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key="miniserver_replaced",
        translation_placeholders={"old_serial": NEW_SERIAL, "new_serial": "504F94009999"},
        data={ISSUE_DATA_ENTRY_ID: entry.entry_id},
    )
    view = await hass_client()
    started = await start_repair_fix_flow(view, DOMAIN, "miniserver_replaced_gone")
    assert started["type"] == "abort"
    assert started["reason"] == "entry_not_found"


async def test_the_same_miniserver_answering_reauthenticates_without_moving_anything(
    hass: HomeAssistant,
    hass_client: Any,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The box came back (or the address was fixed): the fix just re-logins and the card closes.

    No re-keying happens — the unique id keeps its spelling, the data keeps its
    host — and the flow still ends with a fresh token and the card gone.
    """
    entry = loxone_entry_factory(loxone_harness, **{CONF_TOKEN: "old-token-not-on-the-box"})
    await setup_integration(hass, entry, platforms=[Platform.SENSOR])
    serial_records = _serial_records(hass, entry.entry_id, FAKE_SERIAL)
    issues.async_raise_miniserver_replaced(hass, entry, new_serial="504F94000099")
    client, result = await _open_fix_flow(hass, hass_client, entry.entry_id)

    final = dict(await process_repair_fix_flow(client, result["flow_id"], {CONF_PASSWORD: "test"}))
    await hass.async_block_till_done()

    assert final["type"] == "create_entry"
    assert entry.unique_id == FAKE_SERIAL
    assert _serial_records(hass, entry.entry_id, FAKE_SERIAL) == serial_records  # nothing moved
    assert entry.data[CONF_TOKEN] in loxone_harness.fake.issued_tokens
    assert (DOMAIN, _issue_id(entry.entry_id)) not in ir.async_get(hass).issues


async def test_a_serial_claimed_by_another_entry_aborts_the_fix_and_changes_nothing(
    hass: HomeAssistant,
    hass_client: Any,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The new box already has its own entry: abort ``already_configured``, no login, no change.

    Identity before login as in the config flow: the claim check runs on the
    probe's answer, so the already-configured box never sees the credentials.
    """
    base = loxone_entry_factory(loxone_harness)  # the entry points at the box that now answers there
    entry = MockConfigEntry(  # the entry whose box is gone: it owns the old serial
        domain=DOMAIN,
        title=base.title,
        data=dict(base.data),
        unique_id=NEW_SERIAL,
        version=base.version,
        minor_version=base.minor_version,
    )
    entry.add_to_hass(hass)
    other = loxone_entry_factory(loxone_harness)  # the answering box already has its own entry
    await setup_integration(hass, other, platforms=[Platform.SENSOR])
    issues.async_raise_miniserver_replaced(hass, entry, new_serial=FAKE_SERIAL)
    client, result = await _open_fix_flow(hass, hass_client, entry.entry_id)
    tokens_before = len(loxone_harness.fake.issued_tokens)

    final = dict(await process_repair_fix_flow(client, result["flow_id"], {CONF_PASSWORD: "test"}))
    await hass.async_block_till_done()

    assert final["type"] == "abort"
    assert final["reason"] == "already_configured"
    assert entry.unique_id == NEW_SERIAL  # nothing moved
    assert len(loxone_harness.fake.issued_tokens) == tokens_before  # the box was never logged into
    assert (DOMAIN, _issue_id(entry.entry_id)) in ir.async_get(hass).issues  # the card keeps standing


async def test_a_wrong_password_shows_the_form_again_and_changes_nothing(
    hass: HomeAssistant,
    hass_client: Any,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """A refused password: the form stands with ``invalid_auth``, no re-keying, the card stays."""
    entry = loxone_entry_factory(loxone_harness)
    await setup_integration(hass, entry, platforms=[Platform.SENSOR])
    serial_records = _serial_records(hass, entry.entry_id, FAKE_SERIAL)
    loxone_harness.fake.config.serial = NEW_SERIAL
    issues.async_raise_miniserver_replaced(hass, entry, new_serial=NEW_SERIAL)
    client, result = await _open_fix_flow(hass, hass_client, entry.entry_id)

    refused = dict(await process_repair_fix_flow(client, result["flow_id"], {CONF_PASSWORD: "wrong"}))

    assert refused["type"] == "form"
    assert refused["errors"] == {"base": "invalid_auth"}
    assert entry.unique_id == FAKE_SERIAL
    assert _serial_records(hass, entry.entry_id, FAKE_SERIAL) == serial_records
    assert (DOMAIN, _issue_id(entry.entry_id)) in ir.async_get(hass).issues


async def test_a_card_naming_no_usable_entry_aborts_before_any_form(
    hass: HomeAssistant,
    hass_client: Any,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """Foreign issue data: no string entry id in it, so there is nothing to fix and no form shows."""
    await setup_integration(hass, loxone_entry_factory(loxone_harness), platforms=[Platform.SENSOR])
    await async_setup_component(hass, "repairs", {})
    ir.async_create_issue(
        hass,
        DOMAIN,
        "miniserver_replaced_noid",
        is_fixable=True,
        is_persistent=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key="miniserver_replaced",
        translation_placeholders={"old_serial": NEW_SERIAL, "new_serial": "504F94009999"},
        data={ISSUE_DATA_ENTRY_ID: 7},
    )
    view = await hass_client()
    started = await start_repair_fix_flow(view, DOMAIN, "miniserver_replaced_noid")
    assert started["type"] == "abort"
    assert started["reason"] == "entry_not_found"


async def test_an_entry_removed_between_form_and_submit_aborts(
    hass: HomeAssistant,
    hass_client: Any,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The owner removes the entry while the form is open: the submit aborts, it does not crash."""
    entry = loxone_entry_factory(loxone_harness)
    await setup_integration(hass, entry, platforms=[Platform.SENSOR])
    issues.async_raise_miniserver_replaced(hass, entry, new_serial=NEW_SERIAL)
    await async_setup_component(hass, "repairs", {})
    view = await hass_client()
    started = await start_repair_fix_flow(view, DOMAIN, _issue_id(entry.entry_id))
    assert started["step_id"] == "confirm"
    await hass.config_entries.async_remove(entry.entry_id)
    final = await process_repair_fix_flow(view, started["flow_id"], {"password": "test"})
    assert final["type"] == "abort"
    assert final["reason"] == "entry_not_found"
