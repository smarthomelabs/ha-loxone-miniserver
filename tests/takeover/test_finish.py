"""Finish: the fix flow that removes the legacy entry and ends the takeover (WP-C.4).

The ``takeover_finish`` card appears once the adoption is ``done``, nothing
is linked to the legacy entry any more and the takeover review is closed
(owner decision Q2: finishing removes the rollback anchor, so it waits for
the owner to have read the list); its fix flow removes that
entry (nothing user-visible rides on it: the move left it empty, and core
deletes everything still linked [D core, ``config_entries.py``
``_async_clean_up``, 2026.11.0 ``:2421-2437``] - the last guard is why the
flow re-checks before removing), asks the **second** confirmation about the
snapshot with keep as the default, and closes with the "uninstall the old
integration" message. The snapshot is only deleted when the owner ticks the
box: it is the rollback anchor and the audit trail
(``storage-layout.md`` §4, R8 §2.5).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest
from custom_components.loxone_miniserver.compat.takeover import (
    TAKEOVER_DATA_KEY,
    TAKEOVER_KEY_PHASE,
    TAKEOVER_PHASE_FINISHED,
)
from custom_components.loxone_miniserver.compat.takeover.issues import (
    ISSUE_KEY_FINISH,
    ISSUE_KEY_ROLLBACK,
    issue_id,
)
from custom_components.loxone_miniserver.compat.takeover.legacy import LEGACY_DOMAIN
from custom_components.loxone_miniserver.compat.takeover.store import async_load_snapshot
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from pytest_homeassistant.components.repairs import process_repair_fix_flow, start_repair_fix_flow
from tests.conftest import FakeConfigFactory, Loxapp3With
from tests.takeover.test_adopt import NOTIFICATIONS_UID, _fragment, _takeover_data
from tests.takeover.test_rollback import LEGACY_ID, _close_review, _takeover_done
from tests.takeover.test_steps import flush_registry_cleanup

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aioloxone.testing import MiniserverHarness
    from homeassistant.config_entries import ConfigEntry

pytestmark = pytest.mark.parametrize("load_registries", [False])

LEGACY_TITLE = "PyLoxone"  # the frozen fixtures' title for the legacy entry


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> Any:  # the takeover house, as the rollback tests run it (same notifications state)
    """The takeover house (the ``C.3`` overlay plus the notifications state)."""
    document = loxapp3_with("C.3")
    document.setdefault("globalStates", {})["notifications"] = NOTIFICATIONS_UID
    return loxone_fake_config_factory(document)


async def _drive_finish(hass: HomeAssistant, hass_client: Any, entry: ConfigEntry, *, delete_snapshot: bool) -> None:
    """Run the whole fix flow to the end; ``delete_snapshot`` answers the second confirmation."""
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    result = await start_repair_fix_flow(client, DOMAIN, issue_id(ISSUE_KEY_FINISH, entry.entry_id))
    assert result["type"] == "form"
    assert result["step_id"] == "confirm"
    result = await process_repair_fix_flow(client, result["flow_id"], {})
    assert result["type"] == "form"
    assert result["step_id"] == "delete_snapshot"
    result = await process_repair_fix_flow(client, result["flow_id"], {"delete_snapshot": delete_snapshot})
    assert result["type"] == "form"
    assert result["step_id"] == "uninstall"
    final = await process_repair_fix_flow(client, result["flow_id"], {})
    assert final["type"] == "create_entry"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_finish_removes_the_legacy_entry_and_everything_moved_survives(  # noqa: PLR0913 - the fixture set of one booted-house test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
) -> None:
    """Removing the empty legacy entry is safe: ids, devices and the snapshot all stay.

    Every moved record is captured before the flow and compared field for
    field afterwards - removing a config entry deletes what is still linked
    to it, and after a finished adoption nothing is, so the registries must
    be untouched. The default answer to the second confirmation is keep.
    """
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    await _close_review(hass, hass_client, entry)  # Q2: finish is offered only after the review closes
    registry = er.async_get(hass)
    before = {item.entity_id: _fragment(item) for item in er.async_entries_for_config_entry(registry, entry.entry_id)}
    dev_reg = dr.async_get(hass)
    devices_before = {item.id: _fragment(item) for item in dr.async_entries_for_config_entry(dev_reg, entry.entry_id)}

    await _drive_finish(hass, hass_client, entry, delete_snapshot=False)
    await hass.async_block_till_done()

    assert hass.config_entries.async_get_entry(LEGACY_ID) is None  # the legacy entry is gone
    assert entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_FINISHED
    for entity_id, frozen in before.items():
        moved = registry.async_get(entity_id)
        assert moved is not None, entity_id
        assert _fragment(moved) == frozen, entity_id  # nothing re-keyed, nothing re-touched
    for device_id, frozen in devices_before.items():
        assert _fragment(dev_reg.async_get(device_id)) == frozen, device_id
    assert await async_load_snapshot(hass, LEGACY_ID) is not None  # default keep
    issues = ir.async_get(hass).issues
    assert (DOMAIN, issue_id(ISSUE_KEY_FINISH, entry.entry_id)) not in issues  # retired by the fix flow
    assert (DOMAIN, issue_id(ISSUE_KEY_ROLLBACK, entry.entry_id)) not in issues  # retired by the refresh
    assert hass.config_entries.async_get_entry(entry.entry_id) is not None  # the new entry stays
    await flush_registry_cleanup(hass)  # the finish removed the legacy entry: drain its cleanup debounce


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_confirming_the_finish_already_retires_both_cards(  # noqa: PLR0913 - the fixture set of one booted-house test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
) -> None:
    """Finding L5: an owner who closes the dialog at the second confirmation keeps no dead cards.

    The legacy entry leaves with the first submit, so from that moment both
    cards' conditions are false. The refresh runs right there - not only at
    the flow's last step - so the abandoned dialog leaves neither the finish
    card over its own dead precondition nor the rollback card over a legacy
    entry that no longer exists.
    """
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    await _close_review(hass, hass_client, entry)  # Q2
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    result = await start_repair_fix_flow(client, DOMAIN, issue_id(ISSUE_KEY_FINISH, entry.entry_id))
    assert result["step_id"] == "confirm"

    shown = await process_repair_fix_flow(client, result["flow_id"], {})  # first confirm: the legacy entry goes

    assert shown["step_id"] == "delete_snapshot"
    issues = ir.async_get(hass).issues
    assert hass.config_entries.async_get_entry(LEGACY_ID) is None
    assert (DOMAIN, issue_id(ISSUE_KEY_FINISH, entry.entry_id)) not in issues  # retired at this step, not at restart
    assert (DOMAIN, issue_id(ISSUE_KEY_ROLLBACK, entry.entry_id)) not in issues
    assert entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_FINISHED
    await flush_registry_cleanup(hass)


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_finish_deletes_the_snapshot_only_when_the_owner_ticks_the_box(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The second confirmation is real: a ticked box is the only way the snapshot goes."""
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    await _close_review(hass, hass_client, entry)  # Q2

    await _drive_finish(hass, hass_client, entry, delete_snapshot=True)
    await hass.async_block_till_done()

    assert await async_load_snapshot(hass, LEGACY_ID) is None
    await flush_registry_cleanup(hass)  # the finish removed the legacy entry: drain its cleanup debounce


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_finish_refuses_while_a_record_still_lives_under_the_legacy_entry(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The flow's own re-check: a record added after the last report would be deleted by the removal, so it refuses.

    The card's condition excludes this case at creation time, but the owner
    can add a record (here: a registry entry under the legacy id) between
    the card and the click. Removing the entry then deletes it
    [D core ``_async_clean_up``], so the submit re-checks and aborts
    ``still_linked`` - the record and the legacy entry both stay.
    """
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    await _close_review(hass, hass_client, entry)  # Q2
    rider = er.async_get(hass).async_get_or_create(
        "sensor",
        LEGACY_DOMAIN,
        "504F94000001-rider-after-the-report",
        config_entry=hass.config_entries.async_get_entry(LEGACY_ID),
        suggested_object_id="rider_after_the_report",
    )

    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    result = await start_repair_fix_flow(client, DOMAIN, issue_id(ISSUE_KEY_FINISH, entry.entry_id))
    assert result["type"] == "form"
    final = await process_repair_fix_flow(client, result["flow_id"], {})

    assert final["type"] == "abort"
    assert final["reason"] == "still_linked"
    assert hass.config_entries.async_get_entry(LEGACY_ID) is not None  # nothing removed
    assert entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_PHASE] != TAKEOVER_PHASE_FINISHED  # phase untouched
    rider_record = er.async_get(hass).async_get(rider.entity_id)
    assert rider_record is not None  # the record the removal would have deleted is still there
    assert rider_record.config_entry_id == LEGACY_ID


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_finish_is_not_offered_on_a_disabled_or_missing_legacy_entry_by_hand(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The owner removed the legacy entry themselves: the standing card refuses, the refresh retires it.

    ``_takeover_data`` is imported here as the one helper that reads the
    record without duplicating its shape; the flow must not act on a
    vanished entry and a rerun of the refresh deletes the card - the only
    delete C.4 performs is through the refresh, never by hand.
    """
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    await _close_review(hass, hass_client, entry)  # Q2: the card only stands once the review is closed
    await hass.config_entries.async_remove(LEGACY_ID)

    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    result = await start_repair_fix_flow(client, DOMAIN, issue_id(ISSUE_KEY_FINISH, entry.entry_id))

    assert result["type"] == "abort"
    assert result["reason"] == "legacy_not_found"
    assert _takeover_data(entry)[TAKEOVER_KEY_PHASE] != TAKEOVER_PHASE_FINISHED  # nothing "finished" itself

    await hass.config_entries.async_reload(entry.entry_id)  # the refresh at setup retires the card
    await hass.async_block_till_done()
    assert (DOMAIN, issue_id(ISSUE_KEY_FINISH, entry.entry_id)) not in ir.async_get(hass).issues
    await flush_registry_cleanup(hass)  # removing the legacy entry arms the device-registry cleanup debouncer
