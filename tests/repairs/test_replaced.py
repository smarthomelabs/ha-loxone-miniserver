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

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final
from unittest.mock import patch

import pytest
from aioloxone import LoxoneConnectionError
from aioloxone.testing import Fault, LlCode401
from custom_components.loxone_miniserver import config_flow, issues, replaced
from custom_components.loxone_miniserver import repairs as integration_repairs
from custom_components.loxone_miniserver._core import config_flow as core_config_flow
from custom_components.loxone_miniserver.const import CONF_TOKEN, DOMAIN
from custom_components.loxone_miniserver.issues import ISSUE_DATA_ENTRY_ID, ISSUE_KEY_REPLACED
from homeassistant.components.repairs import repairs_flow_manager
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.components.repairs import process_repair_fix_flow, start_repair_fix_flow
from tests.conftest import FAKE_PASSWORD, FAKE_SERIAL, FAKE_USERNAME

if TYPE_CHECKING:
    from aioloxone.testing import MiniserverHarness
    from tests.conftest import EntryFactory, SetupIntegration

#: The English strings Home Assistant renders.
STRINGS: Final = Path(config_flow.__file__).parent / "strings.json"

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
    adoption, the hub and the platforms (D-3).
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
    assert issue.data == {ISSUE_DATA_ENTRY_ID: entry.entry_id}
    registry = dr.async_get(hass)
    assert dr.async_entries_for_config_entry(registry, entry.entry_id) == []
    assert registry.async_get_device_by_identifier((DOMAIN, FAKE_SERIAL), entry.entry_id) is None


async def test_the_serials_show_in_the_admin_form_and_never_in_the_listing(  # noqa: PLR0913 - two users, one card
    hass: HomeAssistant,
    hass_client: Any,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
) -> None:
    """SI-14: every signed-in user can list repairs and read an issue's data; only an admin opens the form."""
    entry = loxone_entry_factory(loxone_harness)
    entry.add_to_hass(hass)
    loxone_harness.fake.config.serial = NEW_SERIAL  # another box answers at the stored address
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    _client, form = await _open_fix_flow(hass, hass_client, entry.entry_id)
    reader = await hass_ws_client(hass, hass_read_only_access_token)

    await reader.send_json_auto_id({"type": "repairs/list_issues"})
    listing = await reader.receive_json()
    await reader.send_json_auto_id(
        {"type": "repairs/get_issue_data", "domain": DOMAIN, "issue_id": _issue_id(entry.entry_id)}
    )
    data = await reader.receive_json()

    assert _issue_id(entry.entry_id) in json.dumps(listing)  # the card is listed for them
    assert data["result"]["issue_data"] == {ISSUE_DATA_ENTRY_ID: entry.entry_id}
    for serial in (FAKE_SERIAL, NEW_SERIAL):
        assert serial not in json.dumps([listing, data])
    assert form["description_placeholders"]["old_serial"] == FAKE_SERIAL
    assert form["description_placeholders"]["new_serial"] == NEW_SERIAL


async def test_removing_the_entry_forgets_the_serial_that_answered(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
) -> None:
    """The other box's serial is kept in memory for the form only: no entry, no form, no serial."""
    entry = loxone_entry_factory(loxone_harness)
    entry.add_to_hass(hass)
    loxone_harness.fake.config.serial = NEW_SERIAL
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert _card_stands(hass, entry.entry_id)
    assert issues.async_replaced_serial(hass, entry) == NEW_SERIAL

    await hass.config_entries.async_remove(entry.entry_id)

    assert not _card_stands(hass, entry.entry_id)
    assert issues.async_replaced_serial(hass, entry) == ""


def _entry_state(entry: ConfigEntry) -> ConfigEntryState:
    """The entry's state read through a call, so a second check after a reload is not narrowed away."""
    return entry.state


def _card_stands(hass: HomeAssistant, entry_id: str) -> bool:
    """Whether the replaced card of *entry_id* is in the issue registry."""
    return (DOMAIN, _issue_id(entry_id)) in ir.async_get(hass).issues


async def _set_up_again(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Run the next setup attempt of *entry* now (a reload: what a fix or the retry timer does)."""
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()


async def test_the_card_goes_once_the_entrys_own_serial_answers_again(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
) -> None:
    """Wrong box → card; the own box answers again (address fixed, DHCP update) → loaded, card gone.

    Audit P.2 M-1 (E2): the card is fixable and asks for a password, so it must
    not outlive the problem on a healthy entry.
    """
    entry = loxone_entry_factory(loxone_harness)
    entry.add_to_hass(hass)
    loxone_harness.fake.config.serial = NEW_SERIAL  # another box answers at the stored address
    with patch("custom_components.loxone_miniserver._core.PLATFORMS", (Platform.SENSOR,)):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.SETUP_ERROR
        assert _card_stands(hass, entry.entry_id)

        loxone_harness.fake.config.serial = FAKE_SERIAL  # the entry's own box is back
        await _set_up_again(hass, entry)

        assert _entry_state(entry) is ConfigEntryState.LOADED
        assert not _card_stands(hass, entry.entry_id)
        assert entry.unique_id == FAKE_SERIAL
        assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("login", ["token", "password"])
async def test_a_swapped_box_refusing_the_login_still_raises_the_card(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    login: str,
) -> None:
    """A new box that refuses the stored token and password is recognised by its probe serial (M-2).

    The library sets the probe before any login, so the failed pass still
    knows which Miniserver answered: the entry fails with the replaced error
    and the card, never a retry loop or a reauth that would only abort
    ``unique_id_mismatch``.
    """
    entry = loxone_entry_factory(loxone_harness)
    await setup_integration(hass, entry, platforms=[Platform.SENSOR])
    assert await hass.config_entries.async_unload(entry.entry_id)
    if login == "token":
        assert CONF_TOKEN in entry.data
    else:
        hass.config_entries.async_update_entry(
            entry, data={key: value for key, value in entry.data.items() if key != CONF_TOKEN}
        )
    loxone_harness.fake.config.serial = NEW_SERIAL
    loxone_harness.fake.config.ll_code_401 = LlCode401(count=10_000)  # every token and password login refused

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == ISSUE_KEY_REPLACED
    issue = ir.async_get(hass).issues.get((DOMAIN, _issue_id(entry.entry_id)))
    assert issue is not None
    assert issue.data == {ISSUE_DATA_ENTRY_ID: entry.entry_id}
    assert hass.config_entries.flow.async_progress_by_handler(DOMAIN) == []  # no reauth


async def test_the_whole_circle_setup_fails_card_fix_loaded(
    hass: HomeAssistant,
    hass_client: Any,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """Swap → setup fails and raises the card → fix flow → loaded; entity ids survive (audit 7a, E5).

    The card here is raised by setup itself, not by hand: the hub and the
    serial-keyed rows built on the old box carry over to the new serial.
    """
    entry = loxone_entry_factory(loxone_harness)
    await setup_integration(hass, entry, platforms=[Platform.SENSOR])
    registry = er.async_get(hass)
    entity_ids = {record.entity_id for record in er.async_entries_for_config_entry(registry, entry.entry_id)}
    serial_records = _serial_records(hass, entry.entry_id, FAKE_SERIAL)
    assert serial_records

    loxone_harness.fake.config.serial = NEW_SERIAL  # the hardware swap
    await _set_up_again(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert _card_stands(hass, entry.entry_id)

    client, result = await _open_fix_flow(hass, hass_client, entry.entry_id)
    final = dict(await process_repair_fix_flow(client, result["flow_id"], {CONF_PASSWORD: "test"}))
    await hass.async_block_till_done()

    assert final["type"] == "create_entry"
    assert _entry_state(entry) is ConfigEntryState.LOADED
    assert entry.unique_id == NEW_SERIAL
    assert not _card_stands(hass, entry.entry_id)
    after = {record.entity_id for record in er.async_entries_for_config_entry(registry, entry.entry_id)}
    assert after == entity_ids
    assert set(_serial_records(hass, entry.entry_id, NEW_SERIAL)) == set(serial_records)
    assert _serial_records(hass, entry.entry_id, FAKE_SERIAL) == {}


async def test_the_card_is_fixable_without_the_entry_being_loaded(hass: HomeAssistant) -> None:
    """The fix flow is registered for the card's prefix even before the integration set up anything."""
    assert await async_setup_component(hass, "repairs", {})
    flow = await integration_repairs.async_create_fix_flow(hass, _issue_id("nowhere"), None)
    assert type(flow).__name__ == "MiniserverReplacedFixFlow"


async def test_the_fix_flow_reads_the_new_serial_from_the_probe_answer(
    hass: HomeAssistant,
    hass_client: Any,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The fix flow's identity comes from the library's ``probe()`` answer, before any login.

    This is the ``replaced.py`` site of the P.8 review's Major 1: the local that
    holds the answer is not named ``probe``, or ``probe = await probe(...)``
    raises ``UnboundLocalError`` and the repair can never complete. The entry is
    not set up again here — the fix flow is the only thing driven — so the
    assertion is the re-key's one visible effect: the entry's unique id.
    """
    entry = loxone_entry_factory(loxone_harness)
    await setup_integration(hass, entry, platforms=[Platform.SENSOR])
    loxone_harness.fake.config.serial = NEW_SERIAL  # the hardware swap
    issues.async_raise_miniserver_replaced(hass, entry, new_serial=NEW_SERIAL)
    client, result = await _open_fix_flow(hass, hass_client, entry.entry_id)

    final = dict(await process_repair_fix_flow(client, result["flow_id"], {CONF_PASSWORD: "test"}))
    await hass.async_block_till_done()

    assert final["type"] == "create_entry"
    assert entry.unique_id == NEW_SERIAL
    assert _serial_records(hass, entry.entry_id, FAKE_SERIAL) == {}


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
    # the abort text names the claimed serial (audit P.2 minor 3: it rendered a raw {new_serial})
    assert final["description_placeholders"] == {"new_serial": FAKE_SERIAL}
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
    assert set(refused["description_placeholders"]) >= {"username", "old_serial", "new_serial", "minimum_firmware"}
    assert entry.unique_id == FAKE_SERIAL
    assert _serial_records(hass, entry.entry_id, FAKE_SERIAL) == serial_records
    assert (DOMAIN, _issue_id(entry.entry_id)) in ir.async_get(hass).issues


async def test_an_unexpected_probe_error_leaves_the_repair_open(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """Log the exception and let the user retry without changing the entry or dismissing the issue."""
    assert await async_setup_component(hass, DOMAIN, {})
    data = {CONF_HOST: "192.0.2.10", CONF_PORT: 80, CONF_USERNAME: FAKE_USERNAME, CONF_PASSWORD: FAKE_PASSWORD}
    entry = MockConfigEntry(domain=DOMAIN, unique_id=FAKE_SERIAL, data=data)
    entry.add_to_hass(hass)
    issues.async_raise_miniserver_replaced(hass, entry, new_serial=NEW_SERIAL)
    assert await async_setup_component(hass, "repairs", {})
    repairs = repairs_flow_manager(hass)
    assert repairs is not None
    issue_id = _issue_id(entry.entry_id)
    form = await repairs.async_init(DOMAIN, context={"issue_id": issue_id})
    assert form["step_id"] == "confirm"
    failure = RuntimeError("Synthetic Miniserver probe failure")

    with patch.object(replaced, "probe", side_effect=failure):
        retry = await repairs.async_configure(form["flow_id"], {CONF_PASSWORD: "replacement-password"})

    assert retry["type"] is FlowResultType.FORM
    assert retry["step_id"] == "confirm"
    assert retry["errors"] == {"base": "unknown"}
    assert entry.unique_id == FAKE_SERIAL
    assert entry.data == data
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
    assert any(record.exc_info and record.exc_info[1] is failure for record in caplog.records)


async def test_a_probe_without_serial_leaves_the_repair_open(hass: HomeAssistant) -> None:
    """An incomplete identity response lets the user retry the same repair."""
    assert await async_setup_component(hass, DOMAIN, {})
    data = {CONF_HOST: "192.0.2.10", CONF_PORT: 80, CONF_USERNAME: FAKE_USERNAME, CONF_PASSWORD: FAKE_PASSWORD}
    entry = MockConfigEntry(domain=DOMAIN, unique_id=FAKE_SERIAL, data=data)
    entry.add_to_hass(hass)
    issues.async_raise_miniserver_replaced(hass, entry, new_serial=NEW_SERIAL)
    assert await async_setup_component(hass, "repairs", {})
    repairs = repairs_flow_manager(hass)
    assert repairs is not None
    issue_id = _issue_id(entry.entry_id)
    form = await repairs.async_init(DOMAIN, context={"issue_id": issue_id})
    failure = LoxoneConnectionError("Synthetic probe response has no serial", reason="probe-reply-unparsable")

    with patch.object(replaced, "probe", side_effect=failure):
        retry = await repairs.async_configure(form["flow_id"], {CONF_PASSWORD: "replacement-password"})

    assert retry["type"] is FlowResultType.FORM
    assert retry["step_id"] == "confirm"
    assert retry["flow_id"] == form["flow_id"]
    assert retry["errors"] == {"base": "cannot_connect"}
    assert entry.unique_id == FAKE_SERIAL
    assert entry.data == data
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None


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


def test_every_error_the_fix_flow_can_show_has_a_text() -> None:
    """Audit P.2 minor 3: each key ``_flow_error`` can return is under ``fix_flow.error``.

    Home Assistant reads a repair form's errors from ``issues.<key>.fix_flow.error``
    (not from the step), so a key missing there shows its raw name. The set is
    built from the flow's own table plus the three fixed keys it returns.
    """
    strings = json.loads(STRINGS.read_text(encoding="utf-8"))
    fix_flow = strings["issues"][ISSUE_KEY_REPLACED]["fix_flow"]
    possible = {key for _kind, key in core_config_flow._AUTH_ERROR_KEYS} | {  # noqa: SLF001 - the flow's own table is the oracle
        "cannot_connect",
        "firmware_unsupported",
        "unknown",
    }
    assert possible <= set(fix_flow["error"])
    assert "error" not in fix_flow["step"]["confirm"]  # a step-level block is never read
    placeholders = {"{" + name + "}" for name in ("minimum_firmware",)}
    assert all(name in fix_flow["error"]["firmware_unsupported"] for name in placeholders)
