"""The stale sweep and the manual device-removal gate (WP-B.25, ``foundation.md`` §1.3).

The plain house plus the dummy rows give a pinned judged population: three
entities and two control devices (the hub device carries a serial, never a
uuid, and is never judged). Orphans built before the entry loads stand in for
registry rows restored from an old ``.storage``. The share guard is strictly
*above* half: three full orphans make 6/11 (guarded), two plus a lone device
make exactly 5/10 (removed).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

import pytest
from custom_components.loxone_miniserver import async_remove_config_entry_device
from custom_components.loxone_miniserver.const import DOMAIN
from custom_components.loxone_miniserver.stale import (
    STALE_REMOVAL_MAX_SHARE,
    async_remove_stale,
    structure_uuids,
)
from freezegun.api import FrozenDateTimeFactory
from homeassistant import bootstrap
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry
from tests.dynamic.conftest import DIMMER, HALL, add_orphan, device_for, require_device, settle
from tests.registry import dummy

if TYPE_CHECKING:
    from tests.conftest import Loxapp3With, SetupIntegration
    from tests.dynamic.conftest import Deployer

P = "00000000-0000-0000-"
GONE_A = P + "000000000000f001"
GONE_B = P + "000000000000f002"
GONE_C = P + "000000000000f003"
GONE_D = P + "000000000000f004"
#: The id of a device two config entries shared before Home Assistant split it (synthetic).
SHARED_DEVICE = "0123456789abcdef0123456789abcdef"

pytestmark = pytest.mark.usefixtures("dummy_registry")


async def _load(hass: HomeAssistant, entry: MockConfigEntry, setup_integration: SetupIntegration) -> None:
    """Load the entry with the dummy platforms (the orphans must already be on the registries)."""
    await setup_integration(hass, entry, platforms=dummy.DUMMY_PLATFORMS)


def _present(hass: HomeAssistant, entry: MockConfigEntry, entity_registry: er.EntityRegistry, uid: str) -> bool:
    """Whether the registry still holds the device and the switch row of ``uid``."""
    return (
        device_for(hass, entry, uid) is not None
        and entity_registry.async_get_entity_id(Platform.SWITCH, DOMAIN, uid) is not None
    )


def _warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    """The sweep's mid-upload warnings in the log."""
    return [record.getMessage() for record in caplog.records if "mid-upload" in record.getMessage()]


async def test_the_setup_sweep_removes_objects_of_unknown_uuids(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    entity_registry: er.EntityRegistry,
) -> None:
    """§1.3: rows keyed on a uuid the whole file does not mention cannot come back — removed at setup."""
    add_orphan(hass, mock_config_entry, GONE_A)
    add_orphan(hass, mock_config_entry, GONE_B)

    await _load(hass, mock_config_entry, setup_integration)

    assert not _present(hass, mock_config_entry, entity_registry, GONE_A)
    assert not _present(hass, mock_config_entry, entity_registry, GONE_B)
    assert device_for(hass, mock_config_entry, HALL) is not None  # the house itself is untouched
    assert entity_registry.async_get_entity_id(Platform.SWITCH, DOMAIN, HALL) is not None


async def test_over_half_stale_removes_nothing_and_warns(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    entity_registry: er.EntityRegistry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """6 of 11 judged: a structure captured mid-upload must not delete half the house — one log line."""
    for uid in (GONE_A, GONE_B, GONE_C):
        add_orphan(hass, mock_config_entry, uid)
    assert STALE_REMOVAL_MAX_SHARE < 6 / 11  # the premise: three full orphans are over the line

    with caplog.at_level(logging.WARNING, logger="custom_components.loxone_miniserver.stale"):
        await _load(hass, mock_config_entry, setup_integration)

    assert _present(hass, mock_config_entry, entity_registry, GONE_A)  # nothing at all went
    assert _present(hass, mock_config_entry, entity_registry, GONE_B)
    assert _present(hass, mock_config_entry, entity_registry, GONE_C)
    assert device_for(hass, mock_config_entry, HALL) is not None
    assert len(_warnings(caplog)) == 1  # one line, and no repair issue: the owner cannot fix this one
    assert not [issue_id for domain, issue_id in ir.async_get(hass).issues if domain == DOMAIN]


async def test_exactly_half_stale_is_removed(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    entity_registry: er.EntityRegistry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The guard is strictly *above* half: at 5/10 the sweep still does its job."""
    add_orphan(hass, mock_config_entry, GONE_A)
    add_orphan(hass, mock_config_entry, GONE_B)
    dr.async_get(hass).async_get_or_create(  # a lone device tips the ratio to exactly 5/10
        config_entry_id=mock_config_entry.entry_id, identifiers={(DOMAIN, GONE_D)}
    )

    with caplog.at_level(logging.WARNING, logger="custom_components.loxone_miniserver.stale"):
        await _load(hass, mock_config_entry, setup_integration)

    assert not _present(hass, mock_config_entry, entity_registry, GONE_A)
    assert not _present(hass, mock_config_entry, entity_registry, GONE_B)
    assert device_for(hass, mock_config_entry, GONE_D) is None
    assert device_for(hass, mock_config_entry, HALL) is not None
    assert _warnings(caplog) == []


async def test_the_sweep_waits_for_the_takeover_review(  # noqa: PLR0913 - the fixture set of one review test
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    entity_registry: er.EntityRegistry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
) -> None:
    """K-17: an entry with an open ``takeover_review`` is skipped; resolving it lets the next pass clean."""
    add_orphan(hass, mock_config_entry, GONE_A)
    add_orphan(hass, mock_config_entry, GONE_B)
    dr.async_get(hass).async_get_or_create(config_entry_id=mock_config_entry.entry_id, identifiers={(DOMAIN, GONE_D)})
    issue_id = f"takeover_review_{mock_config_entry.entry_id}"
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="takeover_review",
        config_entry_id=mock_config_entry.entry_id,
    )

    await _load(hass, mock_config_entry, setup_integration)
    assert _present(hass, mock_config_entry, entity_registry, GONE_A)  # skipped, not judged
    assert device_for(hass, mock_config_entry, GONE_D) is not None

    ir.async_delete_issue(hass, DOMAIN, issue_id)
    deploy.deploy(lambda doc: doc["controls"][DIMMER].__setitem__("name", "Living Lamp"))
    await settle(hass, mock_config_entry)

    assert not _present(hass, mock_config_entry, entity_registry, GONE_A)
    assert not _present(hass, mock_config_entry, entity_registry, GONE_B)
    assert device_for(hass, mock_config_entry, GONE_D) is None
    assert device_for(hass, mock_config_entry, HALL) is not None  # the house still stands


async def test_structure_uuids_lower_case_and_keep_the_ai_tail(
    loxapp3_with: Loxapp3With,
) -> None:
    """The presence set lower-cases tokens and keeps ``<uuid>/AI<n>`` tails — the shape circuit ids take."""
    from aioloxone.structure import parse_structure  # local: only this test parses a structure

    tokens = structure_uuids(parse_structure(loxapp3_with("B.5")))
    assert HALL in tokens
    assert P + "0000000000008001/ai1" in tokens  # a kitchen circuit, spelled the way the file spells it
    assert all(token == token.lower() for token in tokens)


async def test_an_entry_of_only_foreign_ids_has_nothing_to_judge(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
) -> None:
    """Ids without a uuid prefix (serial-bearing or legacy rows) are never judged — and a sweep
    with nothing judged removes nothing, whatever the structure."""
    from pytest_homeassistant.common import MockConfigEntry as Entry

    other = Entry(domain=DOMAIN, title="second", data={}, unique_id="504F94000002")
    other.add_to_hass(hass)
    registry = dr.async_get(hass)
    device = registry.async_get_or_create(
        config_entry_id=other.entry_id, identifiers={(DOMAIN, "504F94000002-loxone_traffic_inbound")}
    )

    async_remove_stale(hass, other, loaded.runtime_data.structure)

    assert registry.async_get(device.id) is not None  # a serial id, never judged, never touched


async def test_the_removal_gate_refuses_present_controls_and_the_hub_allows_leftovers(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
) -> None:
    """§1.3: what the Miniserver still reports is not the user's to delete, and the hub never is."""
    hall = require_device(hass, loaded, HALL)
    hub = dr.async_get(hass).async_get(loaded.runtime_data.hub_device_id)
    assert hub is not None
    assert await async_remove_config_entry_device(hass, loaded, hall) is False
    assert await async_remove_config_entry_device(hass, loaded, hub) is False

    # a device the sweep left (made after setup, so not swept): the owner may delete it by hand
    leftover = dr.async_get(hass).async_get_or_create(config_entry_id=loaded.entry_id, identifiers={(DOMAIN, GONE_C)})
    assert await async_remove_config_entry_device(hass, loaded, leftover) is True


async def test_the_setup_sweep_removes_an_empty_device_of_a_present_control(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    entity_registry: er.EntityRegistry,
) -> None:
    """WP-P.25, the owner's leftovers of 2026-12-25: an earlier build made a device for a control
    that is still in the structure (a tracker's ``<uuid>/sensors``), and today no entity rides it.
    The uuid sweep keeps it because the control is present; the empty-device sweep removes it at
    setup. The control's own device, which carries its entities, stays."""
    mock_config_entry.add_to_hass(hass)
    devices = dr.async_get(hass)
    empty = devices.async_get_or_create(
        config_entry_id=mock_config_entry.entry_id, identifiers={(DOMAIN, f"{HALL}/sensors")}
    )

    await _load(hass, mock_config_entry, setup_integration)

    assert devices.async_get(empty.id) is None, "a device with no entity is not kept"
    assert device_for(hass, mock_config_entry, HALL) is not None
    assert entity_registry.async_get_entity_id(Platform.SWITCH, DOMAIN, HALL) is not None


async def test_the_removal_gate_allows_an_empty_device_of_a_present_control(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    entity_registry: er.EntityRegistry,
) -> None:
    """WP-P.25: Home Assistant answered "rejected by integration" for a device with no entities
    whose control is still in the structure. Such a device is the user's to delete; a device with
    any entity (a disabled one, another integration's) or with a child device of this entry is
    still refused."""
    devices = dr.async_get(hass)
    entry_id = loaded.entry_id
    empty = devices.async_get_or_create(config_entry_id=entry_id, identifiers={(DOMAIN, f"{HALL}/sensors")})
    assert await async_remove_config_entry_device(hass, loaded, empty) is True

    with_disabled = devices.async_get_or_create(config_entry_id=entry_id, identifiers={(DOMAIN, f"{HALL}/disabled")})
    entity_registry.async_get_or_create(
        Platform.SWITCH,
        DOMAIN,
        f"{HALL}/disabled",
        config_entry=loaded,
        device_id=with_disabled.id,
        disabled_by=er.RegistryEntryDisabler.USER,
    )
    assert await async_remove_config_entry_device(hass, loaded, with_disabled) is False

    foreign = devices.async_get_or_create(config_entry_id=entry_id, identifiers={(DOMAIN, f"{HALL}/foreign")})
    entity_registry.async_get_or_create("sensor", "template", "rides-the-leftover", device_id=foreign.id)
    assert await async_remove_config_entry_device(hass, loaded, foreign) is False, "another integration's entity counts"

    parent = devices.async_get_or_create(config_entry_id=entry_id, identifiers={(DOMAIN, f"{HALL}/parent")})
    devices.async_get_or_create(
        config_entry_id=entry_id, identifiers={(DOMAIN, f"{HALL}/child")}, via_device_id=parent.id
    )
    assert await async_remove_config_entry_device(hass, loaded, parent) is False


def _composite_storage(ours: str, theirs: str, ours_id: str = f"{HALL}/sensors") -> dict[str, Any]:
    """A device registry document from before Home Assistant 2026.8: one device of two config entries.

    Core's own migration splits it at load into one device per entry that share the old id as
    ``composite_device_id`` (2026.11 ``device_registry.py``, storage version 3). The values are
    synthetic; the shape is the stored one.
    """
    stamp = "2026-01-01T00:00:00+00:00"
    device = {
        "area_id": None,
        "config_entries": [ours, theirs],
        "config_entries_subentries": {ours: [None], theirs: [None]},
        "configuration_url": None,
        "connections": [],
        "created_at": stamp,
        "disabled_by": None,
        "entry_type": None,
        "hw_version": None,
        "id": SHARED_DEVICE,
        "identifiers": [[DOMAIN, ours_id], ["other_integration", "shared"]],
        "labels": [],
        "manufacturer": None,
        "model": None,
        "model_id": None,
        "modified_at": stamp,
        "name_by_user": None,
        "name": "Shared",
        "primary_config_entry": theirs,
        "serial_number": None,
        "sw_version": None,
        "via_device_id": None,
    }
    return {
        "core.device_registry": {
            "version": 1,
            "minor_version": 12,
            "key": "core.device_registry",
            "data": {"devices": [device], "deleted_devices": []},
        }
    }


@pytest.mark.parametrize("load_registries", [False])
async def test_the_setup_sweep_keeps_this_entrys_split_of_a_shared_device(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """Review P.25 major 4: a device that this entry shared with another config entry was split
    by Home Assistant's registry migration, and this entry's split carries no entity. It is part
    of a device the user sees as one (its old id still resolves to both splits), so the
    empty-device sweep keeps it."""
    other = MockConfigEntry(domain="other_integration")
    hass_storage.update(_composite_storage(mock_config_entry.entry_id, other.entry_id))
    assert await bootstrap.async_load_base_functionality(hass)
    other.add_to_hass(hass)
    devices = dr.async_get(hass)
    splits = {
        split.config_entry_id: split.id for split in devices.async_get_devices_for_composite_device_id(SHARED_DEVICE)
    }
    assert set(splits) == {mock_config_entry.entry_id, other.entry_id}, "core split the shared device"

    await _load(hass, mock_config_entry, setup_integration)

    assert devices.async_get(splits[mock_config_entry.entry_id]) is not None, "the Loxone split stays"
    assert devices.async_get(splits[other.entry_id]) is not None


@pytest.mark.parametrize("load_registries", [False])
async def test_the_removal_gate_refuses_a_shared_split_of_a_control_gone_from_the_structure(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """Review P.25 recheck major: this entry's split of a shared device is refused for manual
    removal even when its uuid is gone from the structure; the shared check comes before any
    approval."""
    other = MockConfigEntry(domain="other_integration")
    hass_storage.update(_composite_storage(mock_config_entry.entry_id, other.entry_id, GONE_A))
    assert await bootstrap.async_load_base_functionality(hass)
    other.add_to_hass(hass)
    devices = dr.async_get(hass)
    splits = {
        split.config_entry_id: split for split in devices.async_get_devices_for_composite_device_id(SHARED_DEVICE)
    }
    assert set(splits) == {mock_config_entry.entry_id, other.entry_id}, "core split the shared device"

    await _load(hass, mock_config_entry, setup_integration)
    ours = devices.async_get(splits[mock_config_entry.entry_id].id)
    assert ours is not None, "the sweep keeps a shared split"

    assert await async_remove_config_entry_device(hass, mock_config_entry, ours) is False


async def test_the_setup_sweep_keeps_an_empty_device_another_entrys_device_names_as_parent(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """Review P.25 major 4: removing a device clears the ``via_device_id`` of every device that
    names it, of any config entry. An empty device of this entry that another entry's device
    names as its parent therefore stays, and that link with it."""
    mock_config_entry.add_to_hass(hass)
    other = MockConfigEntry(domain="other_integration")
    other.add_to_hass(hass)
    devices = dr.async_get(hass)
    parent = devices.async_get_or_create(
        config_entry_id=mock_config_entry.entry_id, identifiers={(DOMAIN, f"{HALL}/parent")}
    )
    child = devices.async_get_or_create(
        config_entry_id=other.entry_id, identifiers={("other_integration", "child")}, via_device_id=parent.id
    )

    await _load(hass, mock_config_entry, setup_integration)

    assert devices.async_get(parent.id) is not None, "a parent of another entry's device stays"
    kept = devices.async_get(child.id)
    assert isinstance(kept, dr.DeviceEntry)
    assert kept.via_device_id == parent.id, "and the other entry's link to it is not cleared"


async def test_a_stale_parent_another_entry_keeps_does_not_count_toward_the_share_guard(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    entity_registry: er.EntityRegistry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Review P.25c recheck major: a stale parent of another entry's device can never go, so it
    is no candidate for removal. With it counted, two orphans and a lone device made 6 of 11 and
    the share guard kept every unrelated leftover; without it they are 5 of 11 and go."""
    mock_config_entry.add_to_hass(hass)
    other = MockConfigEntry(domain="other_integration")
    other.add_to_hass(hass)
    devices = dr.async_get(hass)
    parent = devices.async_get_or_create(config_entry_id=mock_config_entry.entry_id, identifiers={(DOMAIN, GONE_C)})
    devices.async_get_or_create(
        config_entry_id=other.entry_id, identifiers={("other_integration", "child")}, via_device_id=parent.id
    )
    add_orphan(hass, mock_config_entry, GONE_A)
    add_orphan(hass, mock_config_entry, GONE_B)
    devices.async_get_or_create(config_entry_id=mock_config_entry.entry_id, identifiers={(DOMAIN, GONE_D)})
    assert STALE_REMOVAL_MAX_SHARE < 6 / 11  # the premise: counting the parent trips the guard

    with caplog.at_level(logging.WARNING, logger="custom_components.loxone_miniserver.stale"):
        await _load(hass, mock_config_entry, setup_integration)

    assert _warnings(caplog) == []
    assert not _present(hass, mock_config_entry, entity_registry, GONE_A), "unrelated leftovers go"
    assert not _present(hass, mock_config_entry, entity_registry, GONE_B)
    assert device_for(hass, mock_config_entry, GONE_D) is None
    assert devices.async_get(parent.id) is not None, "the parent another entry uses stays"


async def test_the_uuid_sweep_keeps_a_stale_device_that_still_carries_something(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    entity_registry: er.EntityRegistry,
) -> None:
    """Review P.25 recheck major (pre-existing): removing a device clears the link of every
    child and deletes every registry entry on it. A device whose uuid is gone from the structure
    therefore stays while a surviving child of this entry names it as parent, or while a registry
    entry the sweep keeps rides it; a bare stale device still goes."""
    mock_config_entry.add_to_hass(hass)
    devices = dr.async_get(hass)
    entry_id = mock_config_entry.entry_id
    parent = devices.async_get_or_create(config_entry_id=entry_id, identifiers={(DOMAIN, GONE_A)})
    child = devices.async_get_or_create(
        config_entry_id=entry_id, identifiers={(DOMAIN, f"{HALL}/child")}, via_device_id=parent.id
    )
    entity_registry.async_get_or_create("sensor", "template", "rides-the-child", device_id=child.id)
    carrier = devices.async_get_or_create(config_entry_id=entry_id, identifiers={(DOMAIN, GONE_B)})
    rider = entity_registry.async_get_or_create("sensor", "template", "rides-the-carrier", device_id=carrier.id)
    bare = devices.async_get_or_create(config_entry_id=entry_id, identifiers={(DOMAIN, GONE_C)})

    await _load(hass, mock_config_entry, setup_integration)

    assert devices.async_get(parent.id) is not None, "a parent of a surviving child stays"
    kept = devices.async_get(child.id)
    assert isinstance(kept, dr.DeviceEntry)
    assert kept.via_device_id == parent.id, "and the child's link is not cleared"
    assert devices.async_get(carrier.id) is not None, "a device a kept entry rides stays"
    assert entity_registry.async_get(rider.entity_id) is not None, "and that entry with it"
    assert devices.async_get(bare.id) is None, "a bare stale device goes"


async def test_neither_path_removes_a_stale_parent_of_a_child_device(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    entity_registry: er.EntityRegistry,
) -> None:
    """Review P.25c recheck blocker (pre-existing): Home Assistant links a child device to its
    parent through ``parent_device_id``, not ``via_device_id``, and removing the parent removes
    the child and every registry entry on it. A stale parent of a child device therefore stays,
    through the uuid sweep and through manual removal, and the child and its entity with it."""
    mock_config_entry.add_to_hass(hass)
    devices = dr.async_get(hass)
    entry_id = mock_config_entry.entry_id
    parent = devices.async_get_or_create(config_entry_id=entry_id, identifiers={(DOMAIN, GONE_A)})
    child = devices.async_get_or_create_child(
        config_entry_id=entry_id, identifiers={(DOMAIN, f"{HALL}/part")}, parent_device_id=parent.id
    )
    rider = entity_registry.async_get_or_create("sensor", "template", "rides-the-part", device_id=child.id)

    await _load(hass, mock_config_entry, setup_integration)

    assert devices.async_get(parent.id) is not None, "the uuid sweep keeps a parent of a child device"
    assert dr.async_entries_for_parent_device(devices, parent.id) == [devices.async_get(child.id)]
    assert entity_registry.async_get(rider.entity_id) is not None, "and the child's entity with it"
    assert await async_remove_config_entry_device(hass, mock_config_entry, parent) is False


async def test_the_removal_gate_refuses_while_the_cleanup_is_held(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
) -> None:
    """Review P.25 major 5: while a takeover review holds the entry's cleanup, setup keeps an
    empty device, and the manual removal refuses it too instead of approving what the hold keeps."""
    empty = dr.async_get(hass).async_get_or_create(
        config_entry_id=loaded.entry_id, identifiers={(DOMAIN, f"{HALL}/sensors")}
    )
    gone = dr.async_get(hass).async_get_or_create(config_entry_id=loaded.entry_id, identifiers={(DOMAIN, GONE_A)})
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"takeover_review_{loaded.entry_id}",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="takeover_review",
        config_entry_id=loaded.entry_id,
    )

    assert await async_remove_config_entry_device(hass, loaded, empty) is False
    assert await async_remove_config_entry_device(hass, loaded, gone) is False, "the hold comes first"


async def test_the_removal_gate_checks_entities_and_children_before_the_structure(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    entity_registry: er.EntityRegistry,
) -> None:
    """Review P.25 major 5: a device whose uuid the structure no longer has was approved before
    its entities and child devices were looked at. Removing it would take another integration's
    entity along, or clear another device's link; both now refuse, and a bare leftover is still
    the user's to delete."""
    devices = dr.async_get(hass)
    with_entity = devices.async_get_or_create(config_entry_id=loaded.entry_id, identifiers={(DOMAIN, GONE_A)})
    entity_registry.async_get_or_create("sensor", "template", "rides-the-leftover", device_id=with_entity.id)
    assert await async_remove_config_entry_device(hass, loaded, with_entity) is False

    other = MockConfigEntry(domain="other_integration")
    other.add_to_hass(hass)
    parent = devices.async_get_or_create(config_entry_id=loaded.entry_id, identifiers={(DOMAIN, GONE_B)})
    devices.async_get_or_create(
        config_entry_id=other.entry_id, identifiers={("other_integration", "child")}, via_device_id=parent.id
    )
    assert await async_remove_config_entry_device(hass, loaded, parent) is False

    bare = devices.async_get_or_create(config_entry_id=loaded.entry_id, identifiers={(DOMAIN, GONE_C)})
    assert await async_remove_config_entry_device(hass, loaded, bare) is True


async def test_the_removal_gate_refuses_without_complaining_on_an_unloaded_entry(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
) -> None:
    """Review 5: no structure to judge against means refusal — not an AttributeError through the config flow."""
    await hass.config_entries.async_unload(loaded.entry_id)
    assert loaded.state is not ConfigEntryState.LOADED
    hall = require_device(hass, loaded, HALL)  # registry objects survive the unload
    assert await async_remove_config_entry_device(hass, loaded, hall) is False


async def test_the_gate_phase_arm_closes_for_done_and_finished_only(
    hass: HomeAssistant,
) -> None:
    """Finding 2b (WP-C.3 review r2) + WP-C.4: the phase arm gates every pre-report phase and no more.

    ``pending``/``adopted`` gate even without an issue - the report has not
    run and the sweep must wait; ``done`` and ``finished`` do not gate on the
    phase (C.4's finish flow writes ``finished``, and a finished takeover's
    leftovers are exactly what the sweep is for). The issue arm applies to
    every phase, ``finished`` included.
    """
    from custom_components.loxone_miniserver.compat.takeover import (
        TAKEOVER_DATA_KEY,
        TAKEOVER_KEY_PHASE,
        TAKEOVER_PHASE_ADOPTED,
        TAKEOVER_PHASE_DONE,
        TAKEOVER_PHASE_FINISHED,
        TAKEOVER_PHASE_PENDING,
    )
    from custom_components.loxone_miniserver.compat.takeover.gate import takeover_review_open
    from pytest_homeassistant.common import MockConfigEntry as Entry

    gated: list[tuple[str, bool]] = [
        (TAKEOVER_PHASE_PENDING, True),
        (TAKEOVER_PHASE_ADOPTED, True),
        (TAKEOVER_PHASE_DONE, False),
        (TAKEOVER_PHASE_FINISHED, False),
    ]
    for phase, expected in gated:
        entry = Entry(domain=DOMAIN, title=phase, data={TAKEOVER_DATA_KEY: {TAKEOVER_KEY_PHASE: phase}})
        entry.add_to_hass(hass)
        assert takeover_review_open(hass, entry) is expected, phase

    closed = Entry(
        domain=DOMAIN, title="finished with review", data={TAKEOVER_DATA_KEY: {TAKEOVER_KEY_PHASE: "finished"}}
    )
    closed.add_to_hass(hass)
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"takeover_review_{closed.entry_id}",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="takeover_review",
        config_entry_id=closed.entry_id,
    )
    assert takeover_review_open(hass, closed) is True  # the issue arm still applies
