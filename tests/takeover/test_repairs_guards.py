"""The fix flows' refusal guards and the rollback's record guards (WP-B.30).

``test_finish.py`` and ``test_rollback.py`` drive the happy paths of the two
takeover repair flows end to end; the branches here are the refusals the
owner meets when the world under the dialog changed — and the record guards
of the rollback itself. Same houses, same real flows: boot the frozen
``legacy_v5`` storage, run the real takeover to ``done``, then break the
precondition and open or submit the dialog. Nothing of Home Assistant is
mocked; only the Miniserver is fake and it is served the fixture uuids.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

import pytest
from custom_components.loxone_miniserver.compat.takeover import (
    TAKEOVER_DATA_KEY,
    TAKEOVER_KEY_LEGACY_ENTRY_ID,
    TAKEOVER_KEY_PHASE,
    TAKEOVER_PHASE_ADOPTED,
    TAKEOVER_PHASE_DONE,
    TAKEOVER_PHASE_FINISHED,
)
from custom_components.loxone_miniserver.compat.takeover.adopt import _replace_review_issue
from custom_components.loxone_miniserver.compat.takeover.issues import (
    ISSUE_KEY_FINISH,
    ISSUE_KEY_ROLLBACK,
    async_refresh_takeover_issues,
    issue_id,
)
from custom_components.loxone_miniserver.compat.takeover.legacy import LEGACY_DOMAIN
from custom_components.loxone_miniserver.compat.takeover.repairs import TakeoverFinishFlow, TakeoverRollbackFlow
from custom_components.loxone_miniserver.compat.takeover.rollback import (
    RollbackError,
    _diff,
    _move_device_back,
    _move_entity_back,
)
from custom_components.loxone_miniserver.compat.takeover.store import SNAPSHOT_VERSION, snapshot_key
from custom_components.loxone_miniserver.const import DOMAIN
from custom_components.loxone_miniserver.issues import ISSUE_DATA_ENTRY_ID
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.components.repairs import process_repair_fix_flow, start_repair_fix_flow
from tests.conftest import FakeConfigFactory, Loxapp3With
from tests.takeover.test_rollback import (  # the rollback house harness: boot, takeover-to-done, review close
    LEGACY_ID,
    _close_review,
    _takeover_done,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aioloxone.testing import MiniserverHarness
    from custom_components.loxone_miniserver.runtime import LoxoneConfigEntry
    from homeassistant.config_entries import ConfigEntry

pytestmark = pytest.mark.parametrize("load_registries", [False])


@pytest.fixture
def loxone_fake_config(loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With) -> Any:
    """The takeover house (the ``C.3`` overlay plus the notifications state), as the rollback tests run it."""
    document = loxapp3_with("C.3")
    document.setdefault("globalStates", {})["notifications"] = "00000000-0000-0000-0000000000000304"
    return loxone_fake_config_factory(document)


def _retakeover(hass: HomeAssistant, entry: ConfigEntry, *, phase: str | None = None, legacy_id: object = ...) -> None:
    """Rewrite the entry's takeover record the way a changed world would leave it."""
    record = dict(entry.data[TAKEOVER_DATA_KEY])
    if phase is not None:
        record[TAKEOVER_KEY_PHASE] = phase
    if legacy_id is not ...:
        record[TAKEOVER_KEY_LEGACY_ENTRY_ID] = legacy_id
    hass.config_entries.async_update_entry(entry, data={**entry.data, TAKEOVER_DATA_KEY: record})


async def _open(client: Any, key: str, entry: ConfigEntry) -> dict[str, Any]:
    """Open the fix dialog of *key*, whatever card now stands."""
    return dict(await start_repair_fix_flow(client, DOMAIN, issue_id(key, entry.entry_id)))


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_finish_flow_refuses_a_record_that_is_no_longer_done(  # noqa: PLR0913
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
) -> None:
    """An open takeover has no finish card; opening the flow anyway aborts, it never shows a form."""
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    await _close_review(hass, hass_client, entry)
    _retakeover(hass, entry, phase=TAKEOVER_PHASE_ADOPTED)  # pretend a re-adoption started
    client = await hass_client()

    flow = await _open(client, ISSUE_KEY_FINISH, entry)
    assert flow["type"] == "abort"
    assert flow["reason"] == "not_available"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_finish_flow_refuses_a_vanished_legacy_entry(  # noqa: PLR0913
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
) -> None:
    """A legacy entry removed outside the flow makes the confirm step abort before it deletes anything."""
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    await _close_review(hass, hass_client, entry)
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    flow = dict(await start_repair_fix_flow(client, DOMAIN, issue_id(ISSUE_KEY_FINISH, entry.entry_id)))
    assert flow["type"] == "form"
    assert flow["step_id"] == "confirm"

    _retakeover(hass, entry, legacy_id="legacy-long-gone")  # the world changed under the open dialog
    final = dict(await process_repair_fix_flow(client, flow["flow_id"], {}))
    assert final["type"] == "abort"
    assert final["reason"] == "legacy_not_found"
    assert hass.config_entries.async_get_entry(entry.entry_id) is not None  # the new entry is untouched


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_rollback_flow_refuses_its_missing_pieces(  # noqa: PLR0913
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
) -> None:
    """Mid-takeover, a vanished legacy entry and a deleted snapshot each refuse the dialog by name."""
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    assert await async_setup_component(hass, "repairs", {})
    await async_refresh_takeover_issues(hass, entry)  # the rollback card stands while the takeover is open
    client = await hass_client()

    _retakeover(hass, entry, phase=TAKEOVER_PHASE_ADOPTED)
    flow = await _open(client, ISSUE_KEY_ROLLBACK, entry)
    assert flow["type"] == "abort"
    assert flow["reason"] == "not_available"

    _retakeover(hass, entry, phase=TAKEOVER_PHASE_DONE, legacy_id="legacy-long-gone")
    flow = await _open(client, ISSUE_KEY_ROLLBACK, entry)
    assert flow["type"] == "abort"
    assert flow["reason"] == "legacy_not_found"

    _retakeover(hass, entry, phase=TAKEOVER_PHASE_DONE, legacy_id=LEGACY_ID)
    await Store(hass, SNAPSHOT_VERSION, snapshot_key(LEGACY_ID)).async_remove()
    await hass.async_block_till_done()
    flow = await _open(client, ISSUE_KEY_ROLLBACK, entry)
    assert flow["type"] == "abort"
    assert flow["reason"] == "snapshot_missing"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_record_guards_answer_a_foreign_or_unkeyed_record(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
) -> None:
    """A foreign record and an id-less device record are skipped; a healthy device record moves back."""
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    ent_reg = er.async_get(hass)
    dev_reg = dr.async_get(hass)
    foreign = MockConfigEntry(domain="demo", entry_id="foreign-entry", title="Foreign")
    foreign.add_to_hass(hass)
    taken = ent_reg.async_get_or_create(
        domain="switch", platform=DOMAIN, config_entry=foreign, unique_id="taken-uid", suggested_object_id="taken"
    )

    _move_entity_back(ent_reg, {"id": taken.id, "entity_id": taken.entity_id}, entry, LEGACY_ID)
    foreign_now = ent_reg.async_get(taken.entity_id)
    assert foreign_now is not None
    assert foreign_now.config_entry_id == foreign.entry_id  # a foreign entry's record is never touched

    device = dev_reg.async_get_or_create(config_entry_id=entry.entry_id, identifiers={(DOMAIN, "guard-device")})
    _move_device_back(dev_reg, {}, entry, LEGACY_ID)  # no id in the stored record: nothing to move
    still_ours = dev_reg.async_get(device.id)
    assert still_ours is not None
    assert still_ours.config_entry_id == entry.entry_id

    _move_device_back(dev_reg, {"id": device.id, "identifiers": [["loxone", "guard-device"]]}, entry, LEGACY_ID)
    moved_back = dev_reg.async_get(device.id)
    assert moved_back is not None
    assert moved_back.config_entry_id == LEGACY_ID
    assert moved_back.identifiers == {("loxone", "guard-device")}  # verbatim, foreign domain and all


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_device_that_cannot_move_back_refuses_the_whole_rollback(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
) -> None:
    """Core's own move guard (no identifiers left) surfaces as a :class:`RollbackError`, not a crash."""
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    dev_reg = dr.async_get(hass)
    device = dev_reg.async_get_or_create(config_entry_id=entry.entry_id, identifiers={(DOMAIN, "guard-device")})

    with pytest.raises(RollbackError, match="could not move back"):
        _move_device_back(dev_reg, {"id": device.id, "identifiers": []}, entry, LEGACY_ID)


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_legacy_id_held_by_another_record_refuses_the_entity_back(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
) -> None:
    """The rollback never steals a unique id another of our records holds: it refuses the whole rollback."""
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    ent_reg = er.async_get(hass)
    ours = next(iter(er.async_entries_for_config_entry(ent_reg, entry.entry_id)))
    assert ours.unique_id is not None

    # The guard at the platform-move check: the stored (legacy) unique id is
    # held by a *different* record: the stored id was claimed by a new record
    # and must not be stolen back by force. A legacy entry left over from an
    # earlier takeover (its record refused or excluded) holds that slot.
    rival = MockConfigEntry(domain=LEGACY_DOMAIN, entry_id="legacy-rival", title="Older Loxone", data={})
    rival.add_to_hass(hass)
    legacy_entry = hass.config_entries.async_get_entry(LEGACY_ID)
    assert legacy_entry is not None
    hass.config_entries.async_update_entry(
        legacy_entry, data={**legacy_entry.data, TAKEOVER_KEY_LEGACY_ENTRY_ID: rival.entry_id}
    )
    ent_reg.async_get_or_create(
        domain=ours.domain,
        platform=LEGACY_DOMAIN,  # the legacy slot: exactly where the guard looks
        config_entry=rival,
        unique_id="00000000-0000-0000-0000000000000fff",
        suggested_object_id="rival",
    )
    stored = {
        "id": ours.id,  # found first; the id fallback would only serve a record whose registry id changed
        "entity_id": ours.entity_id,
        "unique_id": "00000000-0000-0000-0000000000000fff",  # held by the rival: refuse, never steal
    }
    with pytest.raises(RollbackError, match="already held by"):
        _move_entity_back(ent_reg, stored, entry, rival.entry_id)
    moved = ent_reg.async_get(ours.entity_id)
    assert moved is not None
    assert moved.platform == DOMAIN  # the refusal came before any write: still ours


def test_a_missing_stored_field_never_hides_the_current_one() -> None:
    """An older snapshot record without a field is read as absent, not as a difference."""
    stored = {"entity_id": "switch.a", "name": "A"}
    live = {"entity_id": "switch.a", "name": "Renamed", "icon": "mdi:light"}
    assert _diff(live, stored, frozenset({"name", "icon"})) == {"name": "A"}  # icon: not stored, not asked for
    assert _diff(live, stored, frozenset({"icon"})) is None  # a field the record never held cannot differ


@pytest.mark.parametrize("flow_cls", [TakeoverFinishFlow, TakeoverRollbackFlow])
async def test_a_card_that_lost_the_entry_it_belongs_to_refuses(
    hass: HomeAssistant, flow_cls: type[TakeoverFinishFlow | TakeoverRollbackFlow]
) -> None:
    """Fix data without a usable entry id, a gone entry or an entry that was never taken over: refuse."""
    foreign = MockConfigEntry(domain=DOMAIN, entry_id="no-takeover-record", title="Not taken over", data={})
    foreign.add_to_hass(hass)
    flow = flow_cls()
    flow.hass = hass
    flows_data: tuple[dict[str, Any], ...] = (
        {},
        {ISSUE_DATA_ENTRY_ID: ["not-a-string"]},  # unhashable: only the isinstance guard keeps this a refusal
        {ISSUE_DATA_ENTRY_ID: "entry-long-gone"},
        {ISSUE_DATA_ENTRY_ID: foreign.entry_id},
    )
    for data in flows_data:
        flow.data = data
        result = dict(await flow.async_step_init(None))
        assert result["type"] == "abort"
        assert result["reason"] == "not_available"  # the flow never guesses an entry


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_finish_confirm_refuses_when_the_phase_moved_under_it(  # noqa: PLR0913
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
) -> None:
    """A finish dialog submitted after the takeover moved on aborts: it does not remove the legacy entry again."""
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    await _close_review(hass, hass_client, entry)
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    flow = await _open(client, ISSUE_KEY_FINISH, entry)
    assert flow["type"] == "form"

    _retakeover(hass, entry, phase=TAKEOVER_PHASE_FINISHED)  # another path finished while the dialog was open
    final = dict(await process_repair_fix_flow(client, flow["flow_id"], {}))
    assert final["type"] == "abort"
    assert final["reason"] == "not_available"
    assert hass.config_entries.async_get_entry(LEGACY_ID) is not None  # the refusal removed nothing


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_rollback_confirm_refuses_a_changed_world_before_it_moves(  # noqa: PLR0913
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
) -> None:
    """The rollback re-checks phase, legacy entry and snapshot at submit, not only when the dialog opens."""
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    assert await async_setup_component(hass, "repairs", {})
    await async_refresh_takeover_issues(hass, entry)
    client = await hass_client()

    flow = await _open(client, ISSUE_KEY_ROLLBACK, entry)
    assert flow["type"] == "form"
    _retakeover(hass, entry, phase=TAKEOVER_PHASE_FINISHED)
    final = dict(await process_repair_fix_flow(client, flow["flow_id"], {}))
    assert final["reason"] == "not_available"
    assert hass.config_entries.async_get_entry(entry.entry_id) is not None  # nothing was unrolled

    _retakeover(hass, entry, phase=TAKEOVER_PHASE_DONE, legacy_id=LEGACY_ID)
    flow = await _open(client, ISSUE_KEY_ROLLBACK, entry)
    assert flow["type"] == "form"
    _retakeover(hass, entry, legacy_id="legacy-long-gone")
    final = dict(await process_repair_fix_flow(client, flow["flow_id"], {}))
    assert final["reason"] == "legacy_not_found"
    ours_after = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    assert ours_after  # the records did not start moving

    _retakeover(hass, entry, legacy_id=LEGACY_ID)
    flow = await _open(client, ISSUE_KEY_ROLLBACK, entry)
    assert flow["type"] == "form"
    await Store(hass, SNAPSHOT_VERSION, snapshot_key(LEGACY_ID)).async_remove()
    await hass.async_block_till_done()
    final = dict(await process_repair_fix_flow(client, flow["flow_id"], {}))
    assert final["reason"] == "snapshot_missing"
    assert hass.config_entries.async_get_entry(entry.entry_id) is not None


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_record_without_a_usable_legacy_id_reads_and_deletes_nothing(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
) -> None:
    """A record whose legacy id is not a string reads no snapshot - not even one stored under ``str(None)``."""
    entry, snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    poison_key = f"{DOMAIN}.takeover.{None}"  # the key an unguarded f-string would build
    poison: Store[dict[str, Any]] = Store(hass, SNAPSHOT_VERSION, poison_key)
    await poison.async_save(dict(snapshot))
    _retakeover(hass, entry, legacy_id=None)
    flow = TakeoverRollbackFlow()
    flow.hass = hass
    assert await flow._snapshot(entry) is None  # noqa: SLF001 - the private guard is the unit under test

    # and the finish's last step over an entry it can no longer resolve just closes the dialog
    finish = TakeoverFinishFlow()
    finish.hass = hass
    finish.data = {}
    final = dict(await finish.async_step_uninstall(None))
    assert final["type"] == "create_entry"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_finish_flow_waits_for_the_review_and_works_after_it_closes(  # noqa: PLR0913
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
) -> None:
    """Q2 at the flow: an unread review aborts the finish; the same dialog proceeds once Submit closed it.

    WP-CI.3 review M1: a ``LoxoneError`` between phase ``done`` and the
    end-of-setup refresh could leave a working Finish button while the review
    still stood (the adoption used to create that card itself). Whatever put
    the card here, the flow itself now holds the removal back: opening it over
    the open review aborts with ``review_open`` and removes nothing; after the
    review's own fix flow closed (which is what offers the card for real), the
    identical dialog shows its form and its submit removes the legacy entry.
    """
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    assert (DOMAIN, f"takeover_review_{entry.entry_id}") in ir.async_get(hass).issues  # unread
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()

    # The crash window, in real state: the card the old adoption creator left
    # while its review stood (the C.4 refresh never ran - a LoxoneError hit
    # first), created exactly as a creator standing inside this entry would.
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id(ISSUE_KEY_FINISH, entry.entry_id),
        config_entry_id=entry.entry_id,
        is_fixable=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_KEY_FINISH,
        translation_placeholders={"legacy_domain": LEGACY_DOMAIN},
        data={ISSUE_DATA_ENTRY_ID: entry.entry_id},
    )
    flow = await _open(client, ISSUE_KEY_FINISH, entry)
    assert flow["type"] == "abort"
    assert flow["reason"] == "review_open"
    assert hass.config_entries.async_get_entry(LEGACY_ID) is not None  # the refusal removed nothing

    await _close_review(hass, hass_client, entry)  # the real path: Submit closes and re-refreshes
    flow = await _open(client, ISSUE_KEY_FINISH, entry)
    assert flow["type"] == "form"
    assert flow["step_id"] == "confirm"
    final = dict(await process_repair_fix_flow(client, flow["flow_id"], {}))
    assert final["type"] == "form"
    assert final["step_id"] == "delete_snapshot"
    assert hass.config_entries.async_get_entry(LEGACY_ID) is None  # the finish works after the review
    assert entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_FINISHED


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_finish_confirm_refuses_when_the_review_reopened_under_it(  # noqa: PLR0913
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
) -> None:
    """A review reopened while the finish dialog stood open aborts the submit: C.5 can do exactly that.

    The scan regaining a stranded record recreates ``takeover_review`` over a
    standing finish card (WP-C.5); the confirm step re-checks the gate the
    same way it re-checks the phase and the legacy entry, and the rollback
    anchor survives.
    """
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    await _close_review(hass, hass_client, entry)
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    flow = await _open(client, ISSUE_KEY_FINISH, entry)
    assert flow["type"] == "form"

    # the review's real creator stands the report up again while the dialog is open
    _replace_review_issue(
        hass,
        cast("LoxoneConfigEntry", entry),
        {
            "findings": "x",
            "dropped_options": "none",
            "dropped_groups": "none",
            "not_continued": "none",
            "not_moved": "none",
        },
    )
    final = dict(await process_repair_fix_flow(client, flow["flow_id"], {}))
    assert final["type"] == "abort"
    assert final["reason"] == "review_open"
    assert hass.config_entries.async_get_entry(LEGACY_ID) is not None  # nothing was removed
    assert entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_DONE
