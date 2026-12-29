"""The duplicate-uuid guard: two Miniservers of one copied project (WP-C.4).

A copied Loxone project repeats every control uuid on the second Miniserver
(R8 §3 guard 1), so both entries plan the *same* ``(domain,
loxone_miniserver, uid)``. The first entry that got there owns the record;
the second skips the entity, names the clash in a repair and logs one
warning. Here both entries serve the same fixture house through two fakes
with different serials - the shape ``two_miniservers`` marks with its one
shared uuid ``…00aa``: that fixture's registry records carry the copied
identity directly, while a live house reproduces it by serving one document
to two Miniservers, which is what these tests do.
"""

from __future__ import annotations

import json
from http import HTTPStatus
from typing import TYPE_CHECKING, Any

import pytest
from custom_components.loxone_miniserver.const import DOMAIN
from custom_components.loxone_miniserver.duplicate_ids import async_prepare_ids, duplicate_issue_id
from homeassistant.components.repairs import repairs_flow_manager
from homeassistant.config_entries import ConfigEntry, ConfigEntryDisabler, ConfigEntryState
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry
from tests.conftest import EntryFactory, FakeConfigFactory, HarnessFactory, SetupIntegration
from tests.takeover.test_steps import flush_registry_cleanup

if TYPE_CHECKING:
    from aioloxone.testing import MiniserverHarness
    from pytest_homeassistant.typing import ClientSessionGenerator

#: The second house is the first one copied: the same document, its own serial.
#: The fixture house's living-room dimmer (the one light both fakes carry).
LIVING_DIMMER: str = "00000000-0000-0000-0000000000002001"

SECOND_SERIAL = "504F94000002"


async def _copied_entry(
    hass: HomeAssistant,
    harness_factory: HarnessFactory,
    config_factory: FakeConfigFactory,
    entry_factory: EntryFactory,
) -> MockConfigEntry:
    """Return a second entry on its own fake: same document, different serial (the copied project)."""
    harness: MiniserverHarness = await harness_factory(config_factory(serial=SECOND_SERIAL))
    return entry_factory(harness)


async def test_the_second_entry_skips_a_uuid_the_first_entry_owns(  # noqa: PLR0913 - the fixture set of one two-device test
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Guard 1 of R8 §3: the clash is skipped by the late entry, never stolen from the first.

    Registering the id anyway would not create a second entity - core's
    ``async_get_or_create`` reuses the existing ``(domain, platform, unique
    id)`` record and re-points it at the requesting entry [D core,
    ``entity_registry.py:1640-1656`` (2026.11.0)] - so the guard has to
    answer *before* the entity is built, which is where ``plan_entry`` asks
    it (the device is not created either). The first entry keeps serving its
    entity untouched; the second gets one repair naming the control and the
    other entry, and exactly one warning line in the log.
    """
    entry_a = loxone_entry_factory(loxone_harness)
    await setup_integration(hass, entry_a, platforms=[Platform.LIGHT])

    entry_b = await _copied_entry(hass, loxone_harness_factory, loxone_fake_config_factory, loxone_entry_factory)
    await setup_integration(hass, entry_b, platforms=[Platform.LIGHT])

    registry = er.async_get(hass)
    held = registry.async_get_entity_id(Platform.LIGHT, DOMAIN, LIVING_DIMMER)
    assert held is not None
    record = registry.async_get(held)
    assert record is not None
    assert record.config_entry_id == entry_a.entry_id  # the first entry still owns it
    assert hass.states.get(held) is not None  # and still serves it
    # the second entry built no light at all: the only one the document
    # carries is the shared uuid, and it is skipped before any record or
    # device is created.
    assert list(er.async_entries_for_config_entry(registry, entry_b.entry_id)) == []

    issue = ir.async_get(hass).issues[(DOMAIN, duplicate_issue_id(hass, entry_b.entry_id, LIVING_DIMMER))]
    assert issue.config_entry_id == entry_b.entry_id  # the card hangs on the entry that must skip
    assert issue.is_fixable  # the names are in the administrator's form (SI-2 round 2)
    assert issue.translation_placeholders == {"unique_id": LIVING_DIMMER}

    warnings = [rec for rec in caplog.records if "already served by" in rec.message and LIVING_DIMMER in rec.message]
    assert len(warnings) == 1  # once per pair, at warning, not per plan pass


async def test_the_card_retires_when_the_clash_goes_away(  # noqa: PLR0913 - the fixture set of one two-device test
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """Idempotent both ways: the first entry leaves, the second re-plans, builds its entity and drops the card.

    The plan runs on every setup, so the same guard that skips must also
    stand the card down once the id stops being held elsewhere - without a
    re-plan the owner would keep a stale repair forever.
    """
    entry_a = loxone_entry_factory(loxone_harness)
    await setup_integration(hass, entry_a, platforms=[Platform.LIGHT])
    entry_b = await _copied_entry(hass, loxone_harness_factory, loxone_fake_config_factory, loxone_entry_factory)
    await setup_integration(hass, entry_b, platforms=[Platform.LIGHT])
    assert (DOMAIN, duplicate_issue_id(hass, entry_b.entry_id, LIVING_DIMMER)) in ir.async_get(hass).issues

    await hass.config_entries.async_remove(entry_a.entry_id)  # the first Miniserver leaves the house

    await hass.config_entries.async_reload(entry_b.entry_id)
    await hass.async_block_till_done()

    registry = er.async_get(hass)
    mine = registry.async_get_entity_id(Platform.LIGHT, DOMAIN, LIVING_DIMMER)
    assert mine is not None
    record = registry.async_get(mine)
    assert record is not None
    assert record.config_entry_id == entry_b.entry_id  # the id is free now and this entry claims it
    assert (DOMAIN, duplicate_issue_id(hass, entry_b.entry_id, LIVING_DIMMER)) not in ir.async_get(hass).issues
    await flush_registry_cleanup(hass)  # removing entry A arms the device-registry cleanup debouncer


#: The address of the Miniserver the copied project was created on (synthetic), as a real uuid carries it.
ORIGIN_MAC = "504f94abcdef"
HARDWARE_DIMMER = f"1b2c3d4e-0001-0002-ffff{ORIGIN_MAC}"
GONE_CONTROL = f"1b2c3d4e-0001-0009-ffff{ORIGIN_MAC}"


def _old_issue_id(entry_id: str, uid: str) -> str:
    """The id release 0.3.0 gave the card: the whole uuid, hardware address included."""
    return f"duplicate_uuid_across_miniservers_{entry_id}_{uid}"


async def _download(client: Any, path: str) -> str:
    """The whole body of one diagnostics download, exactly as the owner saves it."""
    response = await client.get(f"/api/diagnostics/{path}")
    assert response.status == HTTPStatus.OK
    return str(await response.text())


def _seed_old_card(hass: HomeAssistant, entry_id: str, uid: str, *, ignored: bool = False) -> None:
    """Put a card of release 0.3.0 in the issue registry."""
    ir.async_create_issue(
        hass,
        DOMAIN,
        _old_issue_id(entry_id, uid),
        config_entry_id=entry_id,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="duplicate_uuid_across_miniservers",
    )
    if ignored:
        ir.async_ignore_issue(hass, DOMAIN, _old_issue_id(entry_id, uid), ignore=True)


def _with_hardware_dimmer(document: dict[str, Any]) -> dict[str, Any]:
    """The fixture house with its living-room dimmer under a uuid that ends in a hardware address."""
    changed: dict[str, Any] = json.loads(json.dumps(document).replace(LIVING_DIMMER, HARDWARE_DIMMER))
    return changed


@pytest.mark.parametrize("second", ["disabled", "failing"])
async def test_old_ids_of_an_entry_that_never_loads_are_in_no_download_and_stay_ignored(  # noqa: PLR0913 - the fixture set of one two-device test
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    hass_storage: dict[str, Any],
    loxapp3: dict[str, Any],
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    second: str,
) -> None:
    """SI-2: Home Assistant puts every issue id of the domain in both downloads, whichever entry they are of.

    The second entry holds the cards 0.3.0 left: one the owner ignored, one for
    a control that is gone since. It is disabled, or its Miniserver does not
    answer, so only the domain's own setup can retire them. The owner's choice
    comes back once the entry loads.
    """
    document = _with_hardware_dimmer(loxapp3)
    entry_a = loxone_entry_factory(await loxone_harness_factory(loxone_fake_config_factory(document)))
    entry_a.add_to_hass(hass)
    harness_b = await loxone_harness_factory(loxone_fake_config_factory(document, serial=SECOND_SERIAL))
    entry_b = loxone_entry_factory(harness_b)
    good_data = dict(entry_b.data)
    if second == "disabled":
        entry_b = _disabled(entry_b)
    entry_b.add_to_hass(hass)
    if second == "failing":
        hass.config_entries.async_update_entry(entry_b, data={**good_data, "port": 1})
    _seed_old_card(hass, entry_b.entry_id, HARDWARE_DIMMER, ignored=True)
    _seed_old_card(hass, entry_b.entry_id, GONE_CONTROL)

    await setup_integration(hass, entry_a, platforms=[Platform.LIGHT])

    assert _state(entry_b) is (ConfigEntryState.NOT_LOADED if second == "disabled" else ConfigEntryState.SETUP_RETRY)
    assert await async_setup_component(hass, "diagnostics", {})
    client = await hass_client()
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, HARDWARE_DIMMER), entry_a.entry_id)
    assert device is not None
    for body in (
        await _download(client, f"config_entry/{entry_a.entry_id}"),
        await _download(client, f"config_entry/{entry_a.entry_id}/device/{device.id}"),
    ):
        assert '"issues"' in body
        assert ORIGIN_MAC not in body.lower()
    # what waits for the entry on disk names no address either
    assert ORIGIN_MAC not in json.dumps(hass_storage[f"{DOMAIN}.duplicate_ids"]).lower()

    if second == "disabled":
        await hass.config_entries.async_set_disabled_by(entry_b.entry_id, None)
    else:
        hass.config_entries.async_update_entry(entry_b, data=good_data)
        await hass.config_entries.async_reload(entry_b.entry_id)
    await hass.async_block_till_done()

    assert _state(entry_b) is ConfigEntryState.LOADED
    issues = ir.async_get(hass).issues
    card_key = (DOMAIN, duplicate_issue_id(hass, entry_b.entry_id, HARDWARE_DIMMER))
    assert issues[card_key].dismissed_version is not None  # ignored before, ignored still
    assert [key for key in issues if ORIGIN_MAC in key[1]] == []

    # carried over once: a card the owner shows again is not hidden by the next load
    ir.async_ignore_issue(hass, DOMAIN, card_key[1], ignore=False)
    await hass.config_entries.async_reload(entry_b.entry_id)
    await hass.async_block_till_done()
    assert issues[card_key].dismissed_version is None
    await hass.config_entries.async_unload(entry_b.entry_id)


def _state(entry: ConfigEntry) -> ConfigEntryState:
    """The entry's state read through a call, so a second check after a reload is not narrowed away."""
    return entry.state


def _disabled(entry: MockConfigEntry) -> MockConfigEntry:
    """The same entry as the owner left it before the start: disabled, so nothing sets it up."""
    return MockConfigEntry(
        domain=DOMAIN,
        title=entry.title,
        data=dict(entry.data),
        unique_id=entry.unique_id,
        version=entry.version,
        minor_version=entry.minor_version,
        disabled_by=ConfigEntryDisabler.USER,
    )


async def test_removing_an_entry_forgets_the_choice_that_waited_for_it(  # noqa: PLR0913 - the fixture set of one two-device test
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The ignored cards waiting for a disabled entry leave the disk with that entry."""
    entry_b = _disabled(
        await _copied_entry(hass, loxone_harness_factory, loxone_fake_config_factory, loxone_entry_factory)
    )
    entry_b.add_to_hass(hass)
    _seed_old_card(hass, entry_b.entry_id, HARDWARE_DIMMER, ignored=True)
    await setup_integration(hass, loxone_entry_factory(loxone_harness), platforms=[Platform.LIGHT])
    stored = hass_storage[f"{DOMAIN}.duplicate_ids"]["data"]
    assert stored["ignored"] == [duplicate_issue_id(hass, entry_b.entry_id, HARDWARE_DIMMER)]

    await hass.config_entries.async_remove(entry_b.entry_id)

    assert hass_storage[f"{DOMAIN}.duplicate_ids"]["data"] == {**stored, "ignored": []}
    await flush_registry_cleanup(hass)


async def test_removing_an_entry_of_a_domain_that_never_started_works(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
) -> None:
    """With every entry disabled the domain is never set up, and Home Assistant still calls the removal hook."""
    entry = _disabled(loxone_entry_factory(loxone_harness))
    entry.add_to_hass(hass)
    _seed_old_card(hass, entry.entry_id, HARDWARE_DIMMER, ignored=True)

    await hass.config_entries.async_remove(entry.entry_id)

    assert "Error calling entry remove callback" not in caplog.text
    assert [key for key in ir.async_get(hass).issues if ORIGIN_MAC in key[1]] == []
    assert hass_storage[f"{DOMAIN}.duplicate_ids"]["data"]["ignored"] == []


#: The same control uuid but for the hardware address: what a second origin box makes of it.
TWIN_DIMMER = HARDWARE_DIMMER.replace(ORIGIN_MAC, "504f94fedcba")


@pytest.mark.parametrize("taken_first", [True, False], ids=["taken-then-free", "free-then-taken"])
async def test_two_uuids_that_differ_in_the_address_alone_have_their_own_cards(  # noqa: PLR0913 - the fixture set of one two-device test
    hass: HomeAssistant,
    loxapp3: dict[str, Any],
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    taken_first: bool,  # noqa: FBT001 - a parametrised case
) -> None:
    """The control the entry may build never clears the card of the one it must skip, in either plan order."""
    twin = json.loads(json.dumps(loxapp3["controls"][LIVING_DIMMER]).replace(LIVING_DIMMER, TWIN_DIMMER))
    taken = json.loads(json.dumps(loxapp3["controls"][LIVING_DIMMER]).replace(LIVING_DIMMER, HARDWARE_DIMMER))
    pair = [(HARDWARE_DIMMER, taken), (TWIN_DIMMER, twin)]
    others = {uuid: control for uuid, control in loxapp3["controls"].items() if uuid != LIVING_DIMMER}
    first = {**loxapp3, "controls": {HARDWARE_DIMMER: taken, **others}}
    both = {**loxapp3, "controls": {**dict(pair if taken_first else pair[::-1]), **others}}
    entry_a = loxone_entry_factory(await loxone_harness_factory(loxone_fake_config_factory(first)))
    await setup_integration(hass, entry_a, platforms=[Platform.LIGHT])
    entry_b = loxone_entry_factory(await loxone_harness_factory(loxone_fake_config_factory(both, serial=SECOND_SERIAL)))
    await setup_integration(hass, entry_b, platforms=[Platform.LIGHT])

    record = er.async_get(hass).async_get(
        er.async_get(hass).async_get_entity_id(Platform.LIGHT, DOMAIN, TWIN_DIMMER) or ""
    )
    assert record is not None
    assert record.config_entry_id == entry_b.entry_id
    issues = ir.async_get(hass).issues
    assert (DOMAIN, duplicate_issue_id(hass, entry_b.entry_id, HARDWARE_DIMMER)) in issues
    assert (DOMAIN, duplicate_issue_id(hass, entry_b.entry_id, TWIN_DIMMER)) not in issues


async def test_two_clashes_are_ignored_and_cleared_one_by_one(  # noqa: PLR0913 - the fixture set of one two-device test
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    loxapp3: dict[str, Any],
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """Ignoring one card leaves its twin alone, and so does the end of one clash; the ids survive a restart."""
    controls = dict(loxapp3["controls"])
    dimmer = json.dumps(controls.pop(LIVING_DIMMER))
    for uid in (HARDWARE_DIMMER, TWIN_DIMMER):
        controls[uid] = json.loads(dimmer.replace(LIVING_DIMMER, uid))
    document = {**loxapp3, "controls": controls}
    entry_a = loxone_entry_factory(await loxone_harness_factory(loxone_fake_config_factory(document)))
    await setup_integration(hass, entry_a, platforms=[Platform.LIGHT])
    entry_b = loxone_entry_factory(
        await loxone_harness_factory(loxone_fake_config_factory(document, serial=SECOND_SERIAL))
    )
    await setup_integration(hass, entry_b, platforms=[Platform.LIGHT])
    ignored = (DOMAIN, duplicate_issue_id(hass, entry_b.entry_id, HARDWARE_DIMMER))
    shown = (DOMAIN, duplicate_issue_id(hass, entry_b.entry_id, TWIN_DIMMER))
    issues = ir.async_get(hass).issues
    assert ignored != shown

    assert await async_setup_component(hass, "repairs", {})
    manager = repairs_flow_manager(hass)
    assert manager is not None
    first_form = await manager.async_init(DOMAIN, context={"issue_id": ignored[1]})
    second_form = await manager.async_init(DOMAIN, context={"issue_id": shown[1]})
    assert first_form["type"] is FlowResultType.MENU
    assert second_form["type"] is FlowResultType.MENU
    ignored_result = await manager.async_configure(first_form["flow_id"], {"next_step_id": "ignore"})
    assert ignored_result["type"] is FlowResultType.ABORT
    assert ignored_result["reason"] == "issue_ignored"
    assert issues[shown].dismissed_version is None

    registry = er.async_get(hass)
    freed = registry.async_get_entity_id(Platform.LIGHT, DOMAIN, TWIN_DIMMER)
    assert freed is not None
    registry.async_remove(freed)
    await hass.config_entries.async_reload(entry_b.entry_id)
    await hass.async_block_till_done()
    assert shown not in issues
    assert issues[ignored].dismissed_version is not None

    gone = await manager.async_configure(second_form["flow_id"], {"next_step_id": "ignore"})
    assert gone["type"] is FlowResultType.ABORT
    assert gone["reason"] == "clash_gone"
    assert issues[ignored].dismissed_version is not None

    # a restart reads the same private key back, so the same uuid gets the same id
    await async_prepare_ids(hass)
    assert duplicate_issue_id(hass, entry_b.entry_id, HARDWARE_DIMMER) == ignored[1]
    # and without that key the id is no search target for the few unknown digits of a serial
    hass_storage.pop(f"{DOMAIN}.duplicate_ids")
    await async_prepare_ids(hass)
    assert duplicate_issue_id(hass, entry_b.entry_id, HARDWARE_DIMMER) != ignored[1]


@pytest.mark.parametrize("stored", ["not a record", {"key": 7, "ignored": "x"}])
async def test_an_unusable_id_store_starts_over(
    hass: HomeAssistant, hass_storage: dict[str, Any], stored: object
) -> None:
    """A damaged store costs the ignored state of the cards, never the setup of the integration."""
    key = f"{DOMAIN}.duplicate_ids"
    hass_storage[key] = {"version": 1, "minor_version": 1, "key": key, "data": stored}

    await async_prepare_ids(hass)

    assert hass_storage[key]["data"]["ignored"] == []
    assert len(bytes.fromhex(hass_storage[key]["data"]["key"])) == 32


async def test_a_store_of_a_newer_release_starts_over(hass: HomeAssistant, hass_storage: dict[str, Any]) -> None:
    """After a downgrade the store cannot be read; the integration still sets up."""
    key = f"{DOMAIN}.duplicate_ids"
    hass_storage[key] = {"version": 99, "minor_version": 1, "key": key, "data": {}}

    await async_prepare_ids(hass)

    assert hass_storage[key]["version"] == 1


async def test_the_names_are_in_the_admin_form_and_never_in_the_listing(  # noqa: PLR0913 - two users, one card
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    loxapp3: dict[str, Any],
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """Any signed-in user can list repairs; an entry without a Miniserver name is even titled with its host."""
    document = _with_hardware_dimmer(loxapp3)
    entry_a = loxone_entry_factory(await loxone_harness_factory(loxone_fake_config_factory(document)))
    await setup_integration(hass, entry_a, platforms=[Platform.LIGHT])
    host = str(entry_a.data[CONF_HOST])
    hass.config_entries.async_update_entry(entry_a, title=host)
    entry_b = loxone_entry_factory(
        await loxone_harness_factory(loxone_fake_config_factory(document, serial=SECOND_SERIAL))
    )
    await setup_integration(hass, entry_b, platforms=[Platform.LIGHT])
    issue_id = duplicate_issue_id(hass, entry_b.entry_id, HARDWARE_DIMMER)
    held = er.async_get(hass).async_get_entity_id(Platform.LIGHT, DOMAIN, HARDWARE_DIMMER)
    assert held is not None
    er.async_get(hass).async_update_entity(held, name="Zqx Bedroom Anna")
    await hass.config_entries.async_reload(entry_b.entry_id)  # raises the card again, with the name now set
    await hass.async_block_till_done()

    issues = ir.async_get(hass).issues
    card = issues[(DOMAIN, issue_id)]
    assert (card.translation_placeholders or {})["unique_id"] == "1b2c3d4e-0001-0002-ffff…"
    assert [key for key in issues if ORIGIN_MAC in key[1]] == []

    assert await async_setup_component(hass, "repairs", {})
    assert await async_setup_component(hass, "diagnostics", {})
    client = await hass_client()
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, HARDWARE_DIMMER), entry_a.entry_id)
    assert device is not None
    reader = await hass_ws_client(hass, hass_read_only_access_token)
    await reader.send_json_auto_id({"type": "repairs/list_issues"})
    listing = await reader.receive_json()
    await reader.send_json_auto_id({"type": "repairs/get_issue_data", "domain": DOMAIN, "issue_id": issue_id})
    data = await reader.receive_json()
    assert listing["success"]
    assert data["success"]
    assert issue_id in [issue["issue_id"] for issue in listing["result"]["issues"]]
    for secret in (
        "Zqx Bedroom Anna",
        held,
        host,
        entry_a.entry_id,
        HARDWARE_DIMMER,
        ORIGIN_MAC,
    ):
        assert secret not in json.dumps([listing, data])

    for body in (
        await _download(client, f"config_entry/{entry_b.entry_id}"),
        await _download(client, f"config_entry/{entry_a.entry_id}/device/{device.id}"),
    ):
        assert issue_id in body  # the active issue really is part of both downloads
        assert ORIGIN_MAC not in body.lower()

    manager = repairs_flow_manager(hass)
    assert manager is not None
    form = await manager.async_init(DOMAIN, context={"issue_id": issue_id})
    assert form["type"] is FlowResultType.MENU
    assert form["description_placeholders"] == {
        "control": "Zqx Bedroom Anna",
        "unique_id": "1b2c3d4e-0001-0002-ffff…",
        "other_entry": host,
    }

    done = await manager.async_configure(form["flow_id"], {"next_step_id": "ignore"})
    assert done["type"] is FlowResultType.ABORT
    assert done["reason"] == "issue_ignored"
    assert ir.async_get(hass).issues[(DOMAIN, issue_id)].dismissed_version is not None

    er.async_get(hass).async_remove(held)  # the first entry lets go; this entry has not been reloaded yet
    gone = await manager.async_init(DOMAIN, context={"issue_id": issue_id})
    assert gone["type"] is FlowResultType.ABORT
    assert gone["reason"] == "clash_gone"
