"""Reconfigure (WP-B.4): host, port and TLS of an entry; a changed serial opens the replace path (WP-C.4)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Final

import pytest
from aioloxone.testing import Fault
from custom_components.loxone_miniserver import config_flow
from custom_components.loxone_miniserver.const import (
    CONF_HOST,
    CONF_PORT,
    CONF_SSL,
    CONF_TOKEN,
    CONF_VERIFY_SSL,
    DOMAIN,
)
from custom_components.loxone_miniserver.devices import AREA_STORE_VERSION, area_store_key
from custom_components.loxone_miniserver.runtime import auth_failure_ledger
from custom_components.loxone_miniserver.value_links import (
    CONF_MIN_INTERVAL,
    CONF_SOURCE_ENTITY,
    CONF_TARGET_UUID,
    DEFAULT_MIN_INTERVAL,
    SUBENTRY_TYPE,
)
from homeassistant.config_entries import SOURCE_DHCP, ConfigEntryState, ConfigSubentry
from homeassistant.const import Platform
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from homeassistant.helpers.storage import Store
from tests.config_flow.conftest import STALE_TOKEN, address, submit
from tests.conftest import FAKE_SERIAL, FakeConfigFactory, HarnessFactory, SetupIntegration
from tests.takeover.customise import UUID_DIMMER1
from tests.takeover.test_steps import flush_registry_cleanup

if TYPE_CHECKING:
    from unittest.mock import AsyncMock

    from aioloxone.testing import MiniserverHarness
    from homeassistant.core import HomeAssistant
    from tests.conftest import EntryFactory


#: The English string fragments (the review texts are pinned straight from the
#: source fragments, as ``tests/test_docs.py`` pins the docs against them).
REPO_STRINGS = Path(__file__).resolve().parents[2] / "strings" / "en"

#: The fixture house's "Hall Light": a ``Switch`` virtual input, so a link may
#: target it (:func:`value_links.eligible_targets`) and its uuidAction is its uuid.
UUID_HALL_SWITCH: Final = "00000000-0000-0000-0000000000001001"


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


async def test_reconfigure_replacement_aborts_when_the_serial_is_claimed_during_the_confirm_login(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
) -> None:
    """L5's other half: claimed *after* the pre-check but before the create - the backstop catches it.

    The competing entry lands while the confirm's own login is in flight, so
    the pre-login check (finding L5) cannot see it. :meth:`async_step_replace`
    claims the serial before the create and aborts ``already_configured``, and
    the confirm step passes that reason on instead of claiming a replacement
    that never happened - the create's claim stays the backstop.
    """
    box = await loxone_harness_factory(loxone_fake_config_factory(serial="504F94000002"))
    entry = loxone_entry_factory(loxone_harness)
    entry.add_to_hass(hass)
    result = dict(await entry.start_reconfigure_flow(hass))
    result = await submit(hass, result["flow_id"], _connection(box))
    assert result["step_id"] == "replaced_confirm"

    competing = loxone_entry_factory(box)  # the box gets its own entry mid-login
    tokens_before = len(box.fake.issued_tokens)

    async def _claim_during_login() -> None:
        # One loop iteration: the confirm step is already past its pre-login check and
        # parked in the login's socket I/O, which takes several iterations - so the
        # entry lands exactly inside the window the pre-check cannot see, and the
        # create's claim is the only gate left.
        await asyncio.sleep(0)
        competing.add_to_hass(hass)

    result, _ = await asyncio.gather(submit(hass, result["flow_id"], {}), _claim_during_login())
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"  # relayed from the create's claim, not invented here
    assert len(box.fake.issued_tokens) == tokens_before + 1  # exactly the confirm's one login
    assert hass.config_entries.async_get_entry(entry.entry_id) is entry  # the old entry stays
    assert hass.config_entries.async_get_entry(competing.entry_id) is competing
    assert sum(e.unique_id == "504F94000002" for e in hass.config_entries.async_entries(DOMAIN)) == 1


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


def test_the_replacement_confirm_says_what_becomes_of_a_carried_value_link() -> None:
    """N4 (owner decision, WP-C.4b round 2): the links carry over; the confirm names the dead-target rule.

    The plan carries title, options, area record **and** the subentries with
    their ids; ``value_links`` skips a link whose target the new box does not
    report, and the confirm text is the one place the owner learns this before
    clicking, so it is pinned here.
    """
    confirm = json.loads((REPO_STRINGS / "config_reconfigure.json").read_text())["config"]["step"]["replaced_confirm"]
    assert "value links carry over" in confirm["description"]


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
    """A third Miniserver already owns that serial — ``already_configured``, and the box earned no token.

    The serial is checked **before** the confirm screen (WP-C.4 review r2,
    finding N5b, probe P16b): the old shape showed the confirm and only
    aborted after its login, leaving a token valid for weeks on a box the
    owner did not adopt.
    """
    other_fake = loxone_fake_config_factory(serial="504F94000002")
    other = await loxone_harness_factory(other_fake)
    competing = loxone_entry_factory(await loxone_harness_factory(other_fake))
    entry = loxone_entry_factory(loxone_harness)
    entry.add_to_hass(hass)
    competing.add_to_hass(hass)
    result = dict(await entry.start_reconfigure_flow(hass))

    result = await submit(hass, result["flow_id"], _connection(other))

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert other.fake.issued_tokens == ()  # the check runs before any login: no orphan token
    assert hass.config_entries.async_get_entry(entry.entry_id) is entry  # both entries untouched
    assert hass.config_entries.async_get_entry(competing.entry_id) is competing


@pytest.mark.usefixtures("mock_setup_entry")
async def test_reconfigure_replacement_wins_over_the_new_boxes_discovery_card(  # noqa: PLR0913 - the fixture set plus monkeypatch
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """N5a (probe P16a): the replace wins over the new box's own pending DHCP card, and the card ends.

    This is the usual situation right after a hardware swap: the new box
    advertised itself and its ``discovery_confirm`` card stands. The
    confirmed replacement is the owner's deliberate act for exactly that
    box, so it does not die on ``already_in_progress`` - the create ends
    the card, as with a manual add.
    """
    other = await loxone_harness_factory(loxone_fake_config_factory(serial="504F94000002"))
    monkeypatch.setattr(config_flow, "DHCP_PROBE_PORT", address(other).port)
    entry = loxone_entry_factory(loxone_harness)
    entry.add_to_hass(hass)
    discovered = dict(
        await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": SOURCE_DHCP},
            data=DhcpServiceInfo(ip=address(other).host, hostname="loxone-test", macaddress="504f94000002"),
        )
    )
    assert discovered["type"] is FlowResultType.FORM  # the new box's card stands
    assert discovered["step_id"] == "discovery_confirm"

    result = dict(await entry.start_reconfigure_flow(hass))
    result = await submit(hass, result["flow_id"], _connection(other))
    assert result["step_id"] == "replaced_confirm"

    result = await submit(hass, result["flow_id"], {})
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "replaced"  # not already_in_progress: the replace wins
    entries = hass.config_entries.async_entries(DOMAIN)
    assert len(entries) == 1
    assert entries[0].entry_id != entry.entry_id
    assert entries[0].unique_id == "504F94000002"
    assert entries[0].data[CONF_TOKEN] in other.fake.issued_tokens  # the one token, kept by the entry (D7)
    assert hass.config_entries.flow.async_progress() == []  # creating the entry ended the card


@pytest.mark.usefixtures("mock_setup_entry")
async def test_reconfigure_replacement_aborts_when_the_serial_is_claimed_while_the_confirm_stands(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
) -> None:
    """L5: a serial free at the first check, claimed while the page stands, aborts before login.

    The page sits open while the owner walks to the distribution board - and
    meanwhile the new box can be added through its own discovery card. The
    confirm re-checks the probed serial **before** its login (WP-C.4b review
    r1, finding L5): the replacement ends ``already_configured``, both entries
    as they were, and the box the owner did not adopt earned no token - the
    create's claim backstop never gets to run.
    """
    other = await loxone_harness_factory(loxone_fake_config_factory(serial="504F94000002"))
    entry = loxone_entry_factory(loxone_harness)
    entry.add_to_hass(hass)
    result = dict(await entry.start_reconfigure_flow(hass))
    result = await submit(hass, result["flow_id"], _connection(other))
    assert result["step_id"] == "replaced_confirm"

    competing = loxone_entry_factory(other)  # the new box gets its own entry while the page stands
    competing.add_to_hass(hass)
    result = await submit(hass, result["flow_id"], {})
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert other.fake.issued_tokens == ()  # the abort precedes the confirm's login: no token left behind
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


async def test_reconfigure_replacement_of_a_copied_project_continues_the_entity_ids(  # noqa: PLR0913 - the fixture set of one two-device real-setup test
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """Owner decision Q5: the old entry goes *before* the create, so a copied project keeps its entity ids.

    The second fake serves the same structure file under a new serial — what a
    replaced Miniserver on a copied Loxone project answers with: every uuid
    repeats. Were the new entry to plan while the old one still held every
    record, the duplicate guard would skip every control and post a card
    naming an entry about to be gone (review r2, finding M1, probe P7).
    Removed first, each record is orphaned for a moment, the guard lets the
    claim through, and core reuses the record under the new entry: same entity
    id, same registry id, history continues without a reload.
    """
    same_project = await loxone_harness_factory(loxone_fake_config_factory(serial="504F94000002"))
    entry = loxone_entry_factory(loxone_harness)
    await setup_integration(hass, entry)

    registry = er.async_get(hass)
    before = {
        record.entity_id: (record.id, record.unique_id or "")
        for record in registry.entities.values()
        if record.config_entry_id == entry.entry_id
    }
    assert before  # the fixture house really served entities on the old entry

    result = dict(await entry.start_reconfigure_flow(hass))
    result = await submit(hass, result["flow_id"], _connection(same_project))
    assert result["step_id"] == "replaced_confirm"

    result = await submit(hass, result["flow_id"], {})
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "replaced"
    new = hass.config_entries.async_entries(DOMAIN)[0]
    assert new.entry_id != entry.entry_id
    assert new.state is ConfigEntryState.LOADED  # the create set it up on the new fake: no reload needed

    issues = ir.async_get(hass).issues
    clashes = [
        issue for (issue_domain, issue) in issues if issue_domain == DOMAIN and issue.startswith("duplicate_uuid")
    ]
    assert clashes == []  # not one control was skipped on the way in (finding M1, probe P7)

    moved = {
        record.entity_id: record for record in registry.entities.values() if record.config_entry_id == new.entry_id
    }
    assert set(moved) == set(before)  # the same entity ids come back, none are new
    # the four hub diagnostics key their id on the serial — "ids belong to the
    # project, the serial to the hardware" (unique_ids.py §3) — so the new
    # Miniserver legitimately starts its own rows; every *control* record is
    # reused as it stands: same registry id, so the recorder's history follows.
    controls = {entity_id: rid for entity_id, (rid, uid) in before.items() if not uid.startswith(f"{FAKE_SERIAL}-")}
    assert controls
    assert all(moved[entity_id].id == rid for entity_id, rid in controls.items())  # records reused, not recreated
    # entities that never sit in the state machine (the event domain) and ones
    # disabled by default cannot show a state on either entry; everything else
    # serves from the new fake right away: no reload was needed.
    served = [e for e, record in moved.items() if record.disabled_by is None and not e.startswith("event.")]
    assert served
    assert all(hass.states.get(entity_id) is not None for entity_id in served)

    await flush_registry_cleanup(hass)  # drain the removed entry's debounced registry cleanup
    still = {record.entity_id for record in registry.entities.values() if record.config_entry_id == new.entry_id}
    assert still == set(before)  # the cleanup re-points at nothing of the old entry: every record moved


async def test_reconfigure_replacement_carries_the_area_bookkeeping(  # noqa: PLR0913 - the fixture set of one real-setup test
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """N3 (probe P15): the §1.4 area record follows the project, not the entry id.

    The record is keyed by device id, and the same project's devices come
    back with the ids core's orphan grace preserved, so it stays valid;
    without the copy the new entry starts with an empty record, every
    restored area reads as owner-placed, and Loxone room changes stop moving
    the devices in Home Assistant.
    """
    same_project = await loxone_harness_factory(loxone_fake_config_factory(serial="504F94000002"))
    entry = loxone_entry_factory(loxone_harness)
    await setup_integration(hass, entry)
    dev_reg = dr.async_get(hass)
    device = dev_reg.async_get_device_by_identifier((DOMAIN, UUID_DIMMER1), config_entry_id=entry.entry_id)
    assert device is not None
    area_id = device.area_id  # the room rule's own placement, if the fixture house has one
    if area_id is None:
        area_id = ar.async_get(hass).async_create("Area carry fixture").id
        dev_reg.async_update_device(device.id, area_id=area_id)
    record = {"applied": {device.id: area_id}}
    await Store[dict[str, Any]](hass, AREA_STORE_VERSION, area_store_key(entry.entry_id)).async_save(record)

    result = dict(await entry.start_reconfigure_flow(hass))
    result = await submit(hass, result["flow_id"], _connection(same_project))
    assert result["step_id"] == "replaced_confirm"
    result = await submit(hass, result["flow_id"], {})
    await hass.async_block_till_done()
    assert result["reason"] == "replaced"
    new = hass.config_entries.async_entries(DOMAIN)[0]

    moved = dev_reg.async_get(device.id)
    assert moved is not None  # device id survived the replacement: the record's keys stay valid
    assert moved.config_entry_id == new.entry_id
    assert await Store[dict[str, Any]](hass, AREA_STORE_VERSION, area_store_key(new.entry_id)).async_load() == record
    old_store = Store[dict[str, Any]](hass, AREA_STORE_VERSION, area_store_key(entry.entry_id))
    assert await old_store.async_load() is None  # the record moved, it is not left on the removed entry
    await flush_registry_cleanup(hass)


async def test_reconfigure_replacement_applies_a_pending_room_change_on_the_next_reload(  # noqa: PLR0913 - the fixture set of one real-setup test
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """L2 (probe P19): the carry is a state snapshot, not an applied move - the pending change lands on reload.

    The record says the device is machine-placed in "Old Room" while the
    Loxone room is somewhere else. Right after the replacement the carried
    placement still stands (the new setup's first area pass found no record
    and moved nothing - devices came back carrying an area, which reads as
    owner-placed with an empty record); the reload lets §1.4 run with the
    carried record and the room wins again.
    """
    same_project = await loxone_harness_factory(loxone_fake_config_factory(serial="504F94000002"))
    entry = loxone_entry_factory(loxone_harness)
    await setup_integration(hass, entry)
    dev_reg = dr.async_get(hass)
    device = dev_reg.async_get_device_by_identifier((DOMAIN, UUID_DIMMER1), config_entry_id=entry.entry_id)
    assert device is not None
    old_room = ar.async_get(hass).async_create("Old Room").id
    dev_reg.async_update_device(device.id, area_id=old_room)
    record = {"applied": {device.id: old_room}}
    await Store[dict[str, Any]](hass, AREA_STORE_VERSION, area_store_key(entry.entry_id)).async_save(record)

    result = dict(await entry.start_reconfigure_flow(hass))
    result = await submit(hass, result["flow_id"], _connection(same_project))
    assert result["step_id"] == "replaced_confirm"
    result = await submit(hass, result["flow_id"], {})
    await hass.async_block_till_done()
    assert result["reason"] == "replaced"
    new = hass.config_entries.async_entries(DOMAIN)[0]

    carried = dev_reg.async_get(device.id)
    assert carried is not None
    assert carried.area_id == old_room  # the pending change has NOT applied yet
    stored = await Store[dict[str, Any]](hass, AREA_STORE_VERSION, area_store_key(new.entry_id)).async_load()
    assert stored is not None  # the record rode over unchanged
    assert stored["applied"][device.id] == old_room

    await hass.config_entries.async_reload(new.entry_id)  # the next pass runs with the carried record
    after = dev_reg.async_get(device.id)
    assert after is not None
    assert after.area_id is not None
    assert after.area_id != old_room  # the Loxone room is the truth again
    updated = await Store[dict[str, Any]](hass, AREA_STORE_VERSION, area_store_key(new.entry_id)).async_load()
    assert updated is not None
    assert updated["applied"][device.id] == after.area_id  # and is booked as applied
    await flush_registry_cleanup(hass)


async def test_reconfigure_replacement_carries_the_value_links(  # noqa: PLR0913 - the fixture set of one real-setup test
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """N4 (owner decision): the links ride over with their ids; their sensors keep their entity ids.

    A value link is the owner's own configuration, not the Miniserver's: its
    sensor's unique id is ``<uuidAction>-link_<subentry-id>``, so keeping the
    ``subentry_id`` across the replacement (core keeps a passed one) keeps the
    sensor identity, its history and its link. The same project answers on the
    new box, so the link keeps running.
    """
    same_project = await loxone_harness_factory(loxone_fake_config_factory(serial="504F94000002"))
    entry = loxone_entry_factory(loxone_harness)
    await setup_integration(hass, entry)
    link = ConfigSubentry(
        data=MappingProxyType(
            {
                CONF_SOURCE_ENTITY: "input_boolean.link_source",
                CONF_TARGET_UUID: UUID_HALL_SWITCH,
                CONF_MIN_INTERVAL: DEFAULT_MIN_INTERVAL,
            }
        ),
        subentry_type=SUBENTRY_TYPE,
        title="Hall link",
        unique_id=None,
    )
    hass.config_entries.async_add_subentry(entry, link)
    await hass.async_block_till_done()  # the link watcher reloads the entry: link and sensor come up
    assert entry.state is ConfigEntryState.LOADED
    registry = er.async_get(hass)
    sensor_unique = f"{UUID_HALL_SWITCH}-link_{link.subentry_id}"
    sensor_id = registry.async_get_entity_id(Platform.SENSOR, DOMAIN, sensor_unique)
    assert sensor_id is not None  # premise: the link's diagnostic sensor stands on the old entry

    result = dict(await entry.start_reconfigure_flow(hass))
    result = await submit(hass, result["flow_id"], _connection(same_project))
    assert result["step_id"] == "replaced_confirm"
    result = await submit(hass, result["flow_id"], {})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "replaced"
    new = hass.config_entries.async_entries(DOMAIN)[0]
    assert new.entry_id != entry.entry_id
    assert new.state is ConfigEntryState.LOADED

    links = list(new.get_subentries_of_type(SUBENTRY_TYPE))
    assert len(links) == 1  # the link exists under the new entry...
    assert links[0].subentry_id == link.subentry_id  # ...with the same id core kept for the passed one
    assert dict(links[0].data) == dict(link.data)  # and the owner's settings verbatim
    kept = registry.async_get(sensor_id)
    assert kept is not None  # restored, not recreated: no ``_2``, history follows
    assert kept.unique_id == sensor_unique
    assert kept.config_entry_id == new.entry_id
    assert kept.config_subentry_id == link.subentry_id
    await flush_registry_cleanup(hass)  # drain the removed entry's debounced registry cleanup
    assert registry.async_get(sensor_id) is not None  # the cleanup re-points at nothing of it
