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
from custom_components.loxone_miniserver.devices import duplicate_issue_id
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from tests.conftest import EntryFactory, FakeConfigFactory, HarnessFactory, SetupIntegration
from tests.takeover.test_steps import flush_registry_cleanup

if TYPE_CHECKING:
    from aioloxone.testing import MiniserverHarness
    from pytest_homeassistant.common import MockConfigEntry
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

    issue = ir.async_get(hass).issues[(DOMAIN, duplicate_issue_id(entry_b.entry_id, LIVING_DIMMER))]
    assert issue.config_entry_id == entry_b.entry_id  # the card hangs on the entry that must skip
    assert issue.is_fixable is False
    placeholders = issue.translation_placeholders or {}
    assert placeholders["unique_id"] == LIVING_DIMMER
    assert placeholders["other_entry"] == entry_a.title
    assert placeholders["control"]  # the control's own name, not a bare id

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
    assert (DOMAIN, duplicate_issue_id(entry_b.entry_id, LIVING_DIMMER)) in ir.async_get(hass).issues

    await hass.config_entries.async_remove(entry_a.entry_id)  # the first Miniserver leaves the house

    await hass.config_entries.async_reload(entry_b.entry_id)
    await hass.async_block_till_done()

    registry = er.async_get(hass)
    mine = registry.async_get_entity_id(Platform.LIGHT, DOMAIN, LIVING_DIMMER)
    assert mine is not None
    record = registry.async_get(mine)
    assert record is not None
    assert record.config_entry_id == entry_b.entry_id  # the id is free now and this entry claims it
    assert (DOMAIN, duplicate_issue_id(entry_b.entry_id, LIVING_DIMMER)) not in ir.async_get(hass).issues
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


async def test_the_card_never_carries_a_hardware_address_and_retires_the_ids_that_did(  # noqa: PLR0913 - the fixture set of one two-device test
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    loxapp3: dict[str, Any],
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """SI-2: Home Assistant puts every issue id of the domain in both downloads, of either entry.

    The second entry starts with the cards 0.3.0 left in the issue registry:
    one the owner ignored, and one for a control that is gone since. Both
    leave, and the new card keeps the owner's choice.
    """
    document = json.loads(json.dumps(loxapp3).replace(LIVING_DIMMER, HARDWARE_DIMMER))
    entry_a = loxone_entry_factory(await loxone_harness_factory(loxone_fake_config_factory(document)))
    await setup_integration(hass, entry_a, platforms=[Platform.LIGHT])
    entry_b = loxone_entry_factory(
        await loxone_harness_factory(loxone_fake_config_factory(document, serial=SECOND_SERIAL))
    )
    entry_b.add_to_hass(hass)
    for uid in (HARDWARE_DIMMER, GONE_CONTROL):
        ir.async_create_issue(
            hass,
            DOMAIN,
            _old_issue_id(entry_b.entry_id, uid),
            config_entry_id=entry_b.entry_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="duplicate_uuid_across_miniservers",
        )
    ir.async_ignore_issue(hass, DOMAIN, _old_issue_id(entry_b.entry_id, HARDWARE_DIMMER), ignore=True)

    await setup_integration(hass, entry_b, platforms=[Platform.LIGHT])

    issues = ir.async_get(hass).issues
    card = issues[(DOMAIN, duplicate_issue_id(entry_b.entry_id, HARDWARE_DIMMER))]
    assert card.dismissed_version is not None  # ignored before, ignored still
    assert (card.translation_placeholders or {})["unique_id"] == "1b2c3d4e-0001-0002-ffff…"
    assert [key for key in issues if ORIGIN_MAC in key[1]] == []

    assert await async_setup_component(hass, "diagnostics", {})
    client = await hass_client()
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, HARDWARE_DIMMER), entry_a.entry_id)
    assert device is not None
    for body in (
        await _download(client, f"config_entry/{entry_b.entry_id}"),
        await _download(client, f"config_entry/{entry_a.entry_id}/device/{device.id}"),
    ):
        assert card.issue_id in body  # the issues really are part of the download
        assert ORIGIN_MAC not in body.lower()


def test_two_uuids_of_one_project_never_share_a_card() -> None:
    """The id hides the address, not the object; and it does not depend on the address (no search target)."""
    ids = {duplicate_issue_id("entry", uid) for uid in (HARDWARE_DIMMER, GONE_CONTROL, LIVING_DIMMER)}
    assert len(ids) == 3
    other_box = HARDWARE_DIMMER.replace(ORIGIN_MAC, "504f94fedcba")
    assert duplicate_issue_id("entry", other_box) == duplicate_issue_id("entry", HARDWARE_DIMMER)
