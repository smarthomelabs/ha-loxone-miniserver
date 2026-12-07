"""The option sweep against an open takeover review (review 1).

``entry.py`` runs :func:`platform_setup.async_remove_unplanned` between the
adoption and the platform forward. For a taken-over entry that sweep must
wait: a moved record whose row the entry's options switched off - the owner's
light sub-circuits with ``generate_lightcontroller_subcontrols`` off, the mood
scenes once B.7 lands - must survive the boot that adopted it and reach the
``takeover_review`` list, where the owner decides. Only after C.5 closes the
review does the normal sweep apply.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest
from aioloxone.testing import FakeMiniserverConfig
from custom_components.loxone_miniserver.compat.takeover import (
    TAKEOVER_DATA_KEY,
    TAKEOVER_KEY_NOT_CONTINUED,
    TAKEOVER_KEY_PHASE,
    TAKEOVER_PHASE_ADOPTED,
    TAKEOVER_PHASE_DONE,
)
from custom_components.loxone_miniserver.compat.takeover.legacy import LEGACY_DOMAIN
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from tests.conftest import FakeConfigFactory, Loxapp3With
from tests.takeover.test_adopt import NOTIFICATIONS_UID, _confirm_takeover, _load, _takeover_data
from tests.takeover.test_steps import flush_registry_cleanup

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aioloxone.testing import MiniserverHarness

pytestmark = pytest.mark.parametrize("load_registries", [False])

#: The B.6 lighting controller whose circuits the option switches off.
UUID_HALL = "00000000-0000-0000-000000000000c101"
CIRCUIT_UID = f"{UUID_HALL}/AI1"
CIRCUIT_ENTITY_ID = "light.hall_spots"
CIRCUIT2_UID = f"{UUID_HALL}/AI2"
CIRCUIT2_ENTITY_ID = "light.hall_wall"


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The takeover house plus the B.6 lighting controllers: option-off rows exist here."""
    document = loxapp3_with("C.3", "B.6")
    document.setdefault("globalStates", {})["notifications"] = NOTIFICATIONS_UID
    return loxone_fake_config_factory(document)


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_record_of_an_option_disabled_row_survives_until_the_review_closes(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The owner's renamed circuit record outlives the adopting boot; the closed review sweeps it.

    This is the owner's 41 ``/AI*`` records with the carried option off:
    before the gate, ``async_remove_unplanned`` deleted the record on the
    first boot, silently, while the review still said nothing was removed.
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    registry = er.async_get(hass)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    # what v5 stored for the owner's renamed circuit: (light, loxone, <uuid>/AI1)
    circuit = registry.async_get_or_create(
        Platform.LIGHT, LEGACY_DOMAIN, CIRCUIT_UID, config_entry=legacy, suggested_object_id="hall_spots"
    )
    registry.async_update_entity(circuit.entity_id, name="My Hall Spots")
    assert circuit.entity_id == CIRCUIT_ENTITY_ID

    await _load(hass, entry)  # the adopting boot: adopt → plan → sweep → platforms → report

    survivor = registry.async_get(CIRCUIT_ENTITY_ID)
    assert survivor is not None  # the sweep waited for the review
    assert survivor.platform == DOMAIN
    assert survivor.config_entry_id == entry.entry_id
    assert survivor.name == "My Hall Spots"  # and kept what the owner made of it
    assert f"{CIRCUIT_ENTITY_ID}: option_disabled" in _takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED]

    # C.5's job is closing the review; simulate it, then the next boot sweeps as usual.
    ir.async_delete_issue(hass, DOMAIN, f"takeover_review_{entry.entry_id}")
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state.name == "LOADED"
    assert registry.async_get(CIRCUIT_ENTITY_ID) is None  # the owner had the say; now it goes
    await flush_registry_cleanup(hass)


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_an_owner_disabled_record_of_an_option_off_row_is_listed(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Finding 3 (WP-C.3 review r2): a disabled record of an option-off row is listed, not swept in silence.

    The standing opt-out that excuses silence is a ``no_plan_row`` record -
    nothing deletes those. An ``option_disabled`` record goes when the review
    closes, disabled or not, so the review must name it: the owner had the
    record switched off, which is exactly why the deletion would go unseen.
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    registry = er.async_get(hass)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    # v5 stored the second circuit too; the owner had switched it off
    circuit = registry.async_get_or_create(
        Platform.LIGHT,
        LEGACY_DOMAIN,
        CIRCUIT2_UID,
        config_entry=legacy,
        suggested_object_id="hall_wall",
    )
    registry.async_update_entity(circuit.entity_id, disabled_by=er.RegistryEntryDisabler.USER)

    await _load(hass, entry)

    survivor = registry.async_get(CIRCUIT2_ENTITY_ID)
    assert survivor is not None  # the sweep waits for the review
    assert survivor.disabled_by is er.RegistryEntryDisabler.USER  # and the move keeps the owner's switch
    assert f"{CIRCUIT2_ENTITY_ID}: option_disabled" in _takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED]
    review = ir.async_get(hass).issues[(DOMAIN, f"takeover_review_{entry.entry_id}")]
    assert CIRCUIT2_ENTITY_ID in (review.translation_placeholders or {})["not_continued"]


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_restarted_adoption_without_the_legacy_entry_still_reports_and_lists(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Finding 2 (WP-C.3 review r2): crash mid-move + owner removes the legacy entry -> no silent sweep.

    A boot that ends with phase ``adopted`` never ran the "not continued"
    report; when the legacy entry is gone by the next boot, the guard closes
    the phase only through :func:`async_finish_after_platforms` - the report
    runs from the snapshot, the review opens with the option-off record on
    it, and the sweep keeps its hands off until the owner has read it. The
    old code set ``done`` straight away and deleted the record unlisted.
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    registry = er.async_get(hass)
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    registry.async_get_or_create(
        Platform.LIGHT, LEGACY_DOMAIN, CIRCUIT_UID, config_entry=legacy, suggested_object_id="hall_spots"
    )
    await _load(hass, entry)
    assert registry.async_get(CIRCUIT_ENTITY_ID) is not None

    # rewind to the crashed boot: the moves are committed but the phase is
    # ``adopted``, the report never ran (no lines, no review issue); then the
    # owner removes the (now empty) legacy entry by hand.
    record = {
        **_takeover_data(entry),
        TAKEOVER_KEY_PHASE: TAKEOVER_PHASE_ADOPTED,
        TAKEOVER_KEY_NOT_CONTINUED: [],
    }
    hass.config_entries.async_update_entry(entry, data={**entry.data, TAKEOVER_DATA_KEY: record})
    ir.async_delete_issue(hass, DOMAIN, f"takeover_review_{entry.entry_id}")
    await hass.config_entries.async_remove("legacy-v5")
    await flush_registry_cleanup(hass)

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state.name == "LOADED"
    survivor = registry.async_get(CIRCUIT_ENTITY_ID)
    assert survivor is not None  # the sweep waited: the report ran first
    assert f"{CIRCUIT_ENTITY_ID}: option_disabled" in _takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED]
    assert _takeover_data(entry)[TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_DONE  # closed, but only through the report
    review = ir.async_get(hass).issues[(DOMAIN, f"takeover_review_{entry.entry_id}")]
    assert CIRCUIT_ENTITY_ID in (review.translation_placeholders or {})["not_continued"]
