"""The structure-change pass: added, removed and changed controls (WP-B.25, ``foundation.md`` §1.2/§1.3).

Every test deploys through the suite's ``Deployer`` and lets the debounce
expire with the frozen clock; the registries are then read the way the owner's
UI reads them. The dummy rows of ``tests/registry/dummy.py`` stand in for the
platform packages, so all three dummy platforms are exercised on every add.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

import pytest
from custom_components.loxone_miniserver import devices, dynamic
from custom_components.loxone_miniserver.const import DOMAIN
from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNKNOWN, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from tests.dynamic.conftest import (
    ANNEX,
    ANNEX_ACTIVE,
    ANNEX_CONTROL,
    DIMMER,
    HALL,
    HALL_ACTIVE,
    HALLWAY,
    device_for,
    fire_time,
    require_device,
    settle,
    state_of,
    watch,
)
from tests.helpers import wait_until

if TYPE_CHECKING:
    from aioloxone.testing import MiniserverHarness
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import SetupIntegration
    from tests.dynamic.conftest import Deployer

pytestmark = pytest.mark.usefixtures("dummy_registry")

#: The fixture house's room key of the Hall Light (the room named ``Hallway``).
HALL_ROOM = "00000000-0000-0000-0000000000000102"


def _uid_entities(entity_registry: er.EntityRegistry, uid: str) -> list[str]:
    """Every registered entity id whose unique id is exactly ``uid`` (duplicates would show here)."""
    return [registered.entity_id for registered in entity_registry.entities.values() if registered.unique_id == uid]


def _switch(entity_registry: er.EntityRegistry, uid: str) -> str:
    """The switch entity of the control ``uid``; the premise is that it exists."""
    entity_id = entity_registry.async_get_entity_id(Platform.SWITCH, DOMAIN, uid)
    assert entity_id is not None, uid
    return entity_id


def _area(areas: ar.AreaRegistry, name: str) -> ar.AreaEntry:
    """The area called ``name``; the premise is that it exists."""
    area = areas.async_get_area_by_name(name)
    assert area is not None, name
    return area


async def test_a_new_control_gets_a_device_and_its_entities(  # noqa: PLR0913 - the fixture set of one add test
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
    entity_registry: er.EntityRegistry,
    loxone_harness: MiniserverHarness,
) -> None:
    """§1.2/§3 order: the added switch gets its device, then one entity per dummy row that plans it."""
    assert device_for(hass, loaded, ANNEX) is None

    deploy.deploy(lambda doc: doc["controls"].update(ANNEX_CONTROL))
    await settle(hass, loaded)

    device = require_device(hass, loaded, ANNEX)
    assert device.name == "Annex Light"
    assert device.model == "Switch"
    assert device.via_device_id == loaded.runtime_data.hub_device_id
    assert device.area_id == _area(ar.async_get(hass), HALLWAY).id
    for platform in (Platform.SWITCH, Platform.BINARY_SENSOR):
        assert entity_registry.async_get_entity_id(platform, DOMAIN, ANNEX) is not None
    # rule 7: the fake has never reported the annex, so the new entity is unknown, not assumed off
    # (wait_until: under full-suite load a momentary connection flicker can write ``unavailable`` first)
    switch_id = _switch(entity_registry, ANNEX)
    await wait_until(lambda: state_of(hass, switch_id).state == STATE_UNKNOWN)
    loxone_harness.fake.push(ANNEX_ACTIVE, 1.0)
    await wait_until(lambda: state_of(hass, switch_id).state == STATE_ON)


async def test_a_removed_control_loses_its_entities_and_device(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
    entity_registry: er.EntityRegistry,
) -> None:
    """§1.3 with the review-1 guard: a removal the share permits goes, entities first, then the device.

    A control that stays is untouched. The dummy house is judged as five
    objects and ``HALL`` carries three of them (3/5 > 1/2 would trip the
    guard by itself), so an Annex arrives first: with seven judged objects
    the removal is 3/7 and may land.
    """
    switch_id = _switch(entity_registry, HALL)
    assert device_for(hass, loaded, HALL) is not None

    deploy.deploy(lambda doc: doc["controls"].update(ANNEX_CONTROL))
    await settle(hass, loaded)
    await wait_until(lambda: entity_registry.async_get_entity_id(Platform.SWITCH, DOMAIN, ANNEX) is not None)

    deploy.deploy(lambda doc: doc["controls"].pop(HALL))
    await settle(hass, loaded)
    await hass.async_block_till_done()

    assert entity_registry.async_get_entity_id(Platform.SWITCH, DOMAIN, HALL) is None
    assert entity_registry.async_get_entity_id(Platform.BINARY_SENSOR, DOMAIN, HALL) is None
    assert device_for(hass, loaded, HALL) is None
    assert hass.states.get(switch_id) is None
    assert device_for(hass, loaded, DIMMER) is not None
    assert entity_registry.async_get_entity_id(Platform.LIGHT, DOMAIN, DIMMER) is not None


def _guard_warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    """The share-guard warnings of the sweep (``foundation.md`` §1.3, review 1)."""
    return [record.getMessage() for record in caplog.records if "mid-upload" in record.getMessage()]


async def test_a_live_structure_without_any_control_removes_nothing(  # noqa: PLR0913 - caplog joins the standard set
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
    entity_registry: er.EntityRegistry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Review 1: a settled structure answering no control is the mid-upload case — the live path keeps the house."""
    with caplog.at_level(logging.WARNING, logger="custom_components.loxone_miniserver.stale"):
        deploy.deploy(lambda doc: doc.__setitem__("controls", {}))
        await settle(hass, loaded)

    assert entity_registry.async_get_entity_id(Platform.SWITCH, DOMAIN, HALL) is not None
    assert entity_registry.async_get_entity_id(Platform.BINARY_SENSOR, DOMAIN, HALL) is not None
    assert entity_registry.async_get_entity_id(Platform.LIGHT, DOMAIN, DIMMER) is not None
    assert device_for(hass, loaded, HALL) is not None
    assert device_for(hass, loaded, DIMMER) is not None
    assert len(_guard_warnings(caplog)) == 1


async def test_a_live_removal_of_more_than_half_the_judged_objects_removes_nothing(  # noqa: PLR0913 - caplog joins the standard set
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
    entity_registry: er.EntityRegistry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Review 1: the >half guard caps live removals too — here 3 of the 5 judged objects would go."""
    with caplog.at_level(logging.WARNING, logger="custom_components.loxone_miniserver.stale"):
        deploy.deploy(lambda doc: doc["controls"].pop(HALL))
        await settle(hass, loaded)

    assert entity_registry.async_get_entity_id(Platform.SWITCH, DOMAIN, HALL) is not None
    assert device_for(hass, loaded, HALL) is not None
    assert device_for(hass, loaded, DIMMER) is not None
    assert len(_guard_warnings(caplog)) == 1


async def test_an_open_takeover_review_blocks_live_removal(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
    entity_registry: er.EntityRegistry,
) -> None:
    """Review 1: adopt → review → cleanup — while the review is open a live removal removes nothing.

    Resolving the issue lets the next settled pass land it.
    """
    issue_id = f"takeover_review_{loaded.entry_id}"
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="takeover_review",
        config_entry_id=loaded.entry_id,
    )

    deploy.deploy(lambda doc: doc["controls"].pop(DIMMER))  # 2 of 5 judged: under the share, the gate must hold
    await settle(hass, loaded)
    assert entity_registry.async_get_entity_id(Platform.LIGHT, DOMAIN, DIMMER) is not None
    assert device_for(hass, loaded, DIMMER) is not None

    ir.async_delete_issue(hass, DOMAIN, issue_id)
    deploy.deploy(lambda doc: doc["controls"][HALL].__setitem__("name", "Corridor Lamp"))
    await settle(hass, loaded)
    assert entity_registry.async_get_entity_id(Platform.LIGHT, DOMAIN, DIMMER) is None
    assert device_for(hass, loaded, DIMMER) is None
    assert device_for(hass, loaded, HALL) is not None  # the house still stands


async def test_a_renamed_control_renames_its_device(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
) -> None:
    """§1.2: the registry name follows the structure name while no user rename covers it."""
    hall = require_device(hass, loaded, HALL)

    def rename(doc: dict[str, Any]) -> None:
        doc["controls"][HALL]["name"] = "Corridor Lamp"

    deploy.deploy(rename)
    await settle(hass, loaded)

    after = dr.async_get(hass).async_get(hall.id)
    assert after is not None
    assert after.name == "Corridor Lamp"


async def test_a_user_rename_of_the_device_survives_a_structure_rename(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
) -> None:
    """``name_by_user`` outranks the structure: the pass never writes over the owner's word."""
    registry = dr.async_get(hass)
    hall = require_device(hass, loaded, HALL)
    registry.async_update_device(hall.id, name_by_user="My light")

    def rename(doc: dict[str, Any]) -> None:
        doc["controls"][HALL]["name"] = "Corridor Lamp"

    deploy.deploy(rename)
    await settle(hass, loaded)

    after = registry.async_get(hall.id)
    assert after is not None
    assert after.name_by_user == "My light"
    assert after.name == "Hall Light"  # not even refreshed while the user name covers it


async def test_a_machine_placed_device_follows_its_room(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
) -> None:
    """§1.4: for a machine-placed device the room is the truth — a renamed room moves it."""
    areas = ar.async_get(hass)
    hall = require_device(hass, loaded, HALL)
    assert hall.area_id == _area(areas, HALLWAY).id

    def rename_room(doc: dict[str, Any]) -> None:
        doc["rooms"][HALL_ROOM]["name"] = "Gallery"

    deploy.deploy(rename_room)
    await settle(hass, loaded)

    gallery = _area(areas, "Gallery")  # create_areas defaults on
    after = dr.async_get(hass).async_get(hall.id)
    assert after is not None
    assert after.area_id == gallery.id


async def test_an_owner_placed_device_keeps_its_area(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
) -> None:
    """§1.4: an area the integration did not apply is the owner's; a room change leaves it alone."""
    areas = ar.async_get(hass)
    garden = areas.async_create("Garden")
    registry = dr.async_get(hass)
    hall = require_device(hass, loaded, HALL)
    registry.async_update_device(hall.id, area_id=garden.id)

    def rename_room(doc: dict[str, Any]) -> None:
        doc["rooms"][HALL_ROOM]["name"] = "Gallery"

    deploy.deploy(rename_room)
    await settle(hass, loaded)

    after = registry.async_get(hall.id)
    assert after is not None
    assert after.area_id == garden.id


async def test_a_seeded_device_follows_its_room(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
) -> None:
    """``async_seed_room_areas`` (the WP-C.3 API): a seeded taken-over device is machine-placed again."""
    areas = ar.async_get(hass)
    old = areas.async_create("Old Room")
    registry = dr.async_get(hass)
    hall = require_device(hass, loaded, HALL)
    registry.async_update_device(hall.id, area_id=old.id)
    await devices.async_seed_room_areas(hass, loaded, {hall.id: old.id})

    def rename_room(doc: dict[str, Any]) -> None:
        doc["rooms"][HALL_ROOM]["name"] = "Gallery"

    deploy.deploy(rename_room)
    await settle(hass, loaded)

    gallery = _area(areas, "Gallery")
    after = registry.async_get(hall.id)
    assert after is not None
    assert after.area_id == gallery.id


async def test_an_entity_follows_a_moved_state_uuid(  # noqa: PLR0913 - the fixture set of one push test
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
    entity_registry: er.EntityRegistry,
    loxone_harness: MiniserverHarness,
) -> None:
    """§3: a replaced ``active`` stream is re-subscribed — new values arrive, old ones no longer land."""
    switch_id = _switch(entity_registry, HALL)
    assert state_of(hass, switch_id).state == STATE_OFF

    def move_state(doc: dict[str, Any]) -> None:
        doc["controls"][HALL]["states"]["active"] = ANNEX_ACTIVE

    deploy.deploy(move_state)
    await settle(hass, loaded)

    loxone_harness.fake.push(ANNEX_ACTIVE, 1.0)
    await wait_until(lambda: state_of(hass, switch_id).state == STATE_ON)
    loxone_harness.fake.push(ANNEX_ACTIVE, 0.0)
    await wait_until(lambda: state_of(hass, switch_id).state == STATE_OFF)
    # the stream the control no longer has cannot drive the entity any more
    loxone_harness.fake.push(HALL_ACTIVE, 1.0)
    await hass.async_block_till_done()
    assert state_of(hass, switch_id).state == STATE_OFF


async def test_the_same_structure_redeployed_duplicates_nothing(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
    entity_registry: er.EntityRegistry,
) -> None:
    """A save without a change is a no-op; the real change after it still lands exactly once."""
    deploy.deploy(lambda doc: None)  # only the marker moves
    await settle(hass, loaded)

    deploy.deploy(lambda doc: doc["controls"].update(ANNEX_CONTROL))
    await settle(hass, loaded)

    assert len(_uid_entities(entity_registry, ANNEX)) == 2  # the two dummy rows, no more
    assert len(_uid_entities(entity_registry, HALL)) == 2
    assert len(_uid_entities(entity_registry, DIMMER)) == 1


async def test_the_change_waits_for_the_quiet_period(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
    entity_registry: er.EntityRegistry,
) -> None:
    """``ha-testing`` rule 9: the debounce is a loop timer the frozen clock advances, never a sleep."""
    deploy.deploy(lambda doc: doc["controls"].update(ANNEX_CONTROL))
    await wait_until(lambda: watch(loaded, hass).timer is not None)

    fire_time(hass, 4.0)  # inside the 5 s window: nothing is built yet
    await hass.async_block_till_done()
    assert entity_registry.async_get_entity_id(Platform.SWITCH, DOMAIN, ANNEX) is None
    assert watch(loaded, hass).timer is not None

    fire_time(hass, 6.0)
    await hass.async_block_till_done()
    assert entity_registry.async_get_entity_id(Platform.SWITCH, DOMAIN, ANNEX) is not None
    assert watch(loaded, hass).timer is None


async def test_a_second_deploy_within_the_window_lands_once_with_the_first(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
    entity_registry: er.EntityRegistry,
) -> None:
    """The re-arm cancels the earlier timer: one settled pass applies both deploys together."""
    deploy.deploy(lambda doc: doc["controls"].update(ANNEX_CONTROL))
    await wait_until(lambda: watch(loaded, hass).timer is not None)

    dimmer = require_device(hass, loaded, DIMMER)
    deploy.deploy(lambda doc: doc["controls"][DIMMER].__setitem__("name", "Living Lamp"))
    # the library applies the second structure before its event re-arms the window: wait for that
    await wait_until(lambda: loaded.runtime_data.structure.last_modified == deploy.last_stamp)

    fire_time(hass, 4.0)  # 4 s after the second event: neither deploy has landed
    await hass.async_block_till_done()
    assert entity_registry.async_get_entity_id(Platform.SWITCH, DOMAIN, ANNEX) is None
    name_after = dr.async_get(hass).async_get(dimmer.id)
    assert name_after is not None
    assert name_after.name == "Living Room Dimmer"

    fire_time(hass, 6.0)
    await hass.async_block_till_done()
    assert entity_registry.async_get_entity_id(Platform.SWITCH, DOMAIN, ANNEX) is not None
    renamed = dr.async_get(hass).async_get(dimmer.id)
    assert renamed is not None
    assert renamed.name == "Living Lamp"


async def test_a_platform_the_entry_did_not_forward_builds_nothing(  # noqa: PLR0913 - the fixture set of one narrow-platform test
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    dummy_registry: None,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
    entity_registry: er.EntityRegistry,
) -> None:
    """Only the forwarded platforms have an add-entities callback: the others plan but build nothing."""
    await setup_integration(hass, mock_config_entry, platforms=[Platform.SWITCH])

    deploy.deploy(lambda doc: doc["controls"].update(ANNEX_CONTROL))
    await settle(hass, mock_config_entry)

    assert entity_registry.async_get_entity_id(Platform.SWITCH, DOMAIN, ANNEX) is not None
    assert entity_registry.async_get_entity_id(Platform.BINARY_SENSOR, DOMAIN, ANNEX) is None


async def test_a_pass_over_an_unchanged_structure_changes_nothing(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The watch's baseline guard: a pass fired while nothing moved returns without re-planning."""
    deploy.deploy(lambda doc: doc["controls"].update(ANNEX_CONTROL))
    await settle(hass, loaded)
    plan_before = loaded.runtime_data.plan

    await dynamic._async_apply_change(hass, loaded)  # noqa: SLF001 - the guard itself is the subject

    assert loaded.runtime_data.plan is plan_before
