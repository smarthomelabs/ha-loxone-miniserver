"""The adopted mood-scene record in the "not continued" report (WP-C.3 review r3, finding r2-1).

C.3's report runs once, after the platform forward and therefore before the
first state push; B.7 builds a mood scene only when the first mood list
arrives. The fake here serves ``moodList`` without a value, so at report time
an adopted ``<uuidAction>-777`` record has no plan row and no added entity:
without the scene platform's answer (:func:`.scene.is_mood_scene_served`) the
report lists it as ``no_plan_row`` although it continues, and as
``no_plan_row`` instead of ``option_disabled`` when the option is off. The
fake house is the takeover one plus the B.7 kitchen
(``tests/fixtures/controls/B.7.json``), whose controller uuid the adopted
record carries.
"""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING, Any, Final

import pytest
from aioloxone.testing import FakeMiniserverConfig
from custom_components.loxone_miniserver.compat.takeover import (
    TAKEOVER_KEY_MOOD_LISTS_JUDGED,
    TAKEOVER_KEY_NOT_CONTINUED,
    TAKEOVER_KEY_PHASE,
    TAKEOVER_KEY_REVIEW_CLOSED,
    TAKEOVER_PHASE_FINISHED,
)
from custom_components.loxone_miniserver.compat.takeover.legacy import LEGACY_DOMAIN
from custom_components.loxone_miniserver.const import CONF_EXCLUDED, CONF_GENERATE_SCENES, DOMAIN
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.entity import entity_sources
from homeassistant.setup import async_setup_component
from pytest_homeassistant.components.repairs import process_repair_fix_flow, start_repair_fix_flow
from tests.conftest import FakeConfigFactory, Loxapp3With
from tests.helpers import wait_until
from tests.takeover.test_adopt import (
    INTERCOM_MUTE_ENTITY,
    NOTIFICATIONS_UID,
    V5_NOT_CONTINUED,
    _confirm_takeover,
    _load,
    _takeover_data,
)
from tests.takeover.test_finish import _drive_finish
from tests.takeover.test_steps import flush_registry_cleanup

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aioloxone.testing import MiniserverHarness

pytestmark = pytest.mark.parametrize("load_registries", [False])

#: The B.7 kitchen controller and its mood-list stream; the adopted record is mood ``777``.
P: Final = "00000000-0000-0000-000000000000"
KITCHEN: Final = P + "e701"
KITCHEN_MOOD_LIST: Final = P + "e703"
#: The B.7 house's other scene-shape owners: read-only, without a ``moodList``, not a light controller.
CELLAR: Final = P + "e721"
ATTIC: Final = P + "e711"
MOVIE_BUTTON: Final = P + "e731"
SCENE_UID: Final = f"{KITCHEN}-777"
SCENE_ENTITY_ID: Final = "scene.kitchen_bright"

#: The list the Miniserver pushes after the report has already been written.
MOODS: Final = '[{"id":0,"name":"Off"},{"id":3,"name":"Cosy"},{"id":777,"name":"Bright"},{"id":778,"name":"All off"}]'


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The takeover house plus the B.7 kitchen; the mood list is still empty at connect.

    No mood list is served for ``moodList`` (a text state reads as the empty
    string), so the scene platform builds nothing until the test pushes: the
    report is written before the first mood list, exactly as on the owner's
    house.
    """
    document = loxapp3_with("C.3", "B.7")
    document.setdefault("globalStates", {})["notifications"] = NOTIFICATIONS_UID
    return loxone_fake_config_factory(document)


def _adopt_scene_record(
    hass: HomeAssistant, legacy_entry_id: str, mood_id: str = "777", object_id: str = "kitchen_bright"
) -> str:
    """The legacy integration's mood-scene record for one kitchen mood.

    What ``.storage`` restores and the adoption moves: ``(scene, loxone,
    <uuidAction>-<token>)`` under the legacy entry, entity id included - the
    record :class:`tests.takeover.test_adopt_sweep` creates for the owner's
    renamed circuit, in the scene shape.
    """
    legacy = hass.config_entries.async_get_entry(legacy_entry_id)
    assert legacy is not None
    record = er.async_get(hass).async_get_or_create(
        Platform.SCENE,
        LEGACY_DOMAIN,
        f"{KITCHEN}-{mood_id}",
        config_entry=legacy,
        suggested_object_id=object_id,
    )
    assert record.entity_id == f"scene.{object_id}"
    return record.entity_id


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_an_adopted_mood_scene_continues_and_the_first_list_makes_it_live(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Option on: the report asks the scene platform, so ``-777`` is not listed; the list brings it.

    Before the fix the record was listed ``no_plan_row`` at report time,
    although the first mood list adds exactly this scene - under the moved
    record's own ``entity_id``, the frozen identity (``map_unique_id``,
    decision A). The wait is on ``entity_sources``, not on the state: the
    moved record's state is *restored* (unavailable) from boot, so a state
    check would hold before the pushed list was ever applied.
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    _adopt_scene_record(hass, "legacy-v5")

    await _load(hass, entry)

    assert set(_takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED]) == V5_NOT_CONTINUED
    registry = er.async_get(hass)
    assert registry.async_get(SCENE_ENTITY_ID) is not None  # moved here, not yet served
    assert SCENE_ENTITY_ID not in entity_sources(hass)

    loxone_harness.push_text(KITCHEN_MOOD_LIST, MOODS)
    await wait_until(lambda: SCENE_ENTITY_ID in entity_sources(hass))
    await flush_registry_cleanup(hass)  # the four scene records arm the 10 s registry-cleanup debounce
    assert registry.async_get_entity_id(str(Platform.SCENE), DOMAIN, SCENE_UID) == SCENE_ENTITY_ID
    # the list backed this record, so the late report (finding 1) has nothing to add
    assert set(_takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED]) == V5_NOT_CONTINUED


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_an_adopted_mood_scene_of_the_disabled_option_reports_option_disabled(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Option off: the record survived through the review gate and says so, and stays while it is open.

    Before the fix this read ``no_plan_row``, hiding the owner's real choice -
    the "Generate scenes" option versus the record. The retire pass of
    ``scene.py`` waits for the review (K-17), so the record is still here when
    the report is written and no entity serves it.
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    _adopt_scene_record(hass, "legacy-v5")
    hass.config_entries.async_update_entry(entry, options={CONF_GENERATE_SCENES: False})

    await _load(hass, entry)

    assert set(_takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED]) == V5_NOT_CONTINUED | {
        f"{SCENE_ENTITY_ID}: option_disabled"
    }
    registry = er.async_get(hass)
    moved = registry.async_get(SCENE_ENTITY_ID)
    assert moved is not None  # survived the adopting boot
    assert moved.platform == DOMAIN
    assert SCENE_ENTITY_ID not in entity_sources(hass)  # and no entity serves it while the option is off


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_an_adopted_mood_row_the_first_list_does_not_carry_joins_the_open_review(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """A mood the installer deleted: the first list reports the adopted row to the open review.

    The report skipped ``<KITCHEN>-5`` as continued (the predicate cannot
    know a list that has not arrived), the list then does not back it, and
    K-17 keeps the sweep from deleting it — without the late report it would
    sit unnamed while the review is open and be deleted silently after it
    (WP-B.7 review r4, finding 1). The backed ``-777`` in the same boot shows
    the other side: it never enters the list. The reload at the end covers the
    dedup: a reload re-arms the first-list sweep, and the same line must be
    listed once (finding C).
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    gone_id = _adopt_scene_record(hass, "legacy-v5", "5", "kitchen_loft")
    _adopt_scene_record(hass, "legacy-v5")

    await _load(hass, entry)

    # at report time both read continued: the predicate only sees the option.
    assert set(_takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED]) == V5_NOT_CONTINUED

    loxone_harness.push_text(KITCHEN_MOOD_LIST, MOODS)  # 0, 3, 777, 778 - no 5
    await wait_until(lambda: SCENE_ENTITY_ID in entity_sources(hass))
    await flush_registry_cleanup(hass)

    late = f"{gone_id}: no_plan_row"
    assert set(_takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED]) == V5_NOT_CONTINUED | {late}
    review = ir.async_get(hass).issues[(DOMAIN, f"takeover_review_{entry.entry_id}")]
    placeholders = review.translation_placeholders or {}
    assert set(placeholders["not_continued"].split(", ")) == V5_NOT_CONTINUED | {late}
    moved = er.async_get(hass).async_get(gone_id)
    assert moved is not None  # the row waits for the review like every other adopted surprise
    assert moved.platform == DOMAIN
    assert gone_id not in entity_sources(hass)  # and no entity serves it

    # A reload re-arms the first-list sweep, so the same line is reported a
    # second time - the dedup of ``report_late_not_continued`` keeps it listed
    # exactly once in the record and in the issue (WP-B.7 review r4, finding C;
    # without the dedup both counts below come back as 2).
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    loxone_harness.push_text(KITCHEN_MOOD_LIST, MOODS)
    await wait_until(lambda: SCENE_ENTITY_ID in entity_sources(hass))
    await flush_registry_cleanup(hass)
    assert _takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED].count(late) == 1
    rebuilt = ir.async_get(hass).issues[(DOMAIN, f"takeover_review_{entry.entry_id}")]
    assert (rebuilt.translation_placeholders or {})["not_continued"].split(", ").count(late) == 1


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_late_row_the_owner_disabled_stays_out_of_the_review(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The late path honours C.3's standing opt-out: a disabled record is never named (finding D).

    ``_async_finish`` skips a moved record the owner switched off - "an
    unserved disabled record is a standing opt-out, not a silent removal" -
    so the first-list report must not list one either. The list does not
    carry ``-5``, the owner has disabled it, and the review stays as the
    finish wrote it; the record itself is untouched while the review is open.
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    gone_id = _adopt_scene_record(hass, "legacy-v5", "5", "kitchen_loft")
    _adopt_scene_record(hass, "legacy-v5")

    await _load(hass, entry)
    er.async_get(hass).async_update_entity(gone_id, disabled_by=er.RegistryEntryDisabler.USER)

    loxone_harness.push_text(KITCHEN_MOOD_LIST, MOODS)
    await wait_until(lambda: SCENE_ENTITY_ID in entity_sources(hass))
    await flush_registry_cleanup(hass)

    assert set(_takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED]) == V5_NOT_CONTINUED
    review = ir.async_get(hass).issues[(DOMAIN, f"takeover_review_{entry.entry_id}")]
    assert gone_id not in (review.translation_placeholders or {}).get("not_continued", "")
    moved = er.async_get(hass).async_get(gone_id)
    assert moved is not None  # the owner's row waits like every other adopted surprise
    assert moved.disabled_by is er.RegistryEntryDisabler.USER


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_late_review_line_after_a_restart_rebuilds_the_whole_issue(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The review survives restarts; the late line then rebuilds every placeholder (r4 review, finding A).

    ``takeover_review`` is not persistent, so core restores it after a
    restart inactive and with ``translation_placeholders=None``
    (``issue_registry.py:527-543``). Merging the new line into what the
    registry then holds would re-create the repair with ``not_continued``
    alone - ``findings``, ``dropped_options``, ``dropped_groups`` and
    ``not_moved`` gone, the text rendering with holes. The late line
    therefore rebuilds all five from the takeover record and the legacy
    entry, the sources the finish itself wrote, and the review stays as
    readable as before the restart.
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    gone_id = _adopt_scene_record(hass, "legacy-v5", "5", "kitchen_loft")

    await _load(hass, entry)

    issue_key = (DOMAIN, f"takeover_review_{entry.entry_id}")
    fresh = ir.async_get(hass).issues[issue_key]
    assert fresh.translation_placeholders is not None  # the finish wrote all four
    # a restart has come and gone: core's restored form, verbatim in shape
    ir.async_get(hass).issues[issue_key] = dataclasses.replace(fresh, active=False, translation_placeholders=None)

    loxone_harness.push_text(KITCHEN_MOOD_LIST, MOODS)
    late = f"{gone_id}: no_plan_row"
    await wait_until(lambda: late in _takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED])
    await flush_registry_cleanup(hass)

    rebuilt = ir.async_get(hass).issues[issue_key]
    placeholders = rebuilt.translation_placeholders
    assert placeholders is not None
    assert set(placeholders) == {"findings", "dropped_options", "dropped_groups", "not_continued", "not_moved"}
    # the four the owner must not lose, unchanged from before the restart
    for key in ("findings", "dropped_options", "dropped_groups", "not_moved"):
        assert placeholders[key] == fresh.translation_placeholders[key]
    assert set(placeholders["not_continued"].split(", ")) == V5_NOT_CONTINUED | {late}


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_first_mood_list_after_a_submit_reports_its_row_and_reopens_the_review(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    hass_client: Any,
) -> None:
    """Owner decision (WP-C.5 review R2-H1, option a): Submit cannot beat the first list into a silent delete.

    The late-line decision ("a late line after Submit reopens the review")
    must hold on the **real** path, not only when the writer is called
    directly: the owner resolves the review before the Miniserver has pushed
    this controller's first mood list (unreachable on the takeover boot, or a
    quick Submit), the list then arrives without the adopted ``-5`` mood, and
    the row is reported anyway - the ``mood_lists_judged`` marker is read
    before the K-17 gate, so nothing an adopted row is deleted over goes
    unseen. After the line is accepted afresh the marker stands and the plain
    rule applies again: the next (re)subscribe's sweep retires the row like
    any mood scene its list stopped backing, and the line is listed once.
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    gone_id = _adopt_scene_record(hass, "legacy-v5", "5", "kitchen_loft")
    _adopt_scene_record(hass, "legacy-v5")
    await _load(hass, entry)

    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    result = await start_repair_fix_flow(client, DOMAIN, f"takeover_review_{entry.entry_id}")
    result = await process_repair_fix_flow(client, result["flow_id"], {})  # Submit, no list yet
    assert result["type"] == "create_entry"
    key = (DOMAIN, f"takeover_review_{entry.entry_id}")
    assert key not in ir.async_get(hass).issues

    loxone_harness.push_text(KITCHEN_MOOD_LIST, MOODS)  # the first list, after the Submit, without 5
    await wait_until(lambda: SCENE_ENTITY_ID in entity_sources(hass))
    await flush_registry_cleanup(hass)

    late = f"{gone_id}: no_plan_row"
    assert set(_takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED]) == V5_NOT_CONTINUED | {late}
    assert key in ir.async_get(hass).issues  # the review reopened with the line
    assert _takeover_data(entry)[TAKEOVER_KEY_REVIEW_CLOSED] is not True
    moved = er.async_get(hass).async_get(gone_id)
    assert moved is not None  # the row waits for its owner: unseen rows are never deleted
    assert _takeover_data(entry)[TAKEOVER_KEY_MOOD_LISTS_JUDGED] == [KITCHEN]  # survives restarts: data.takeover

    # Once judged, the normal behaviour stands: accept the line, then a
    # (re)subscribe sweeps by the plain rule - open review reports, resolved
    # review retires - so the accepted row dies in the open, not unseen.
    result = await start_repair_fix_flow(client, DOMAIN, f"takeover_review_{entry.entry_id}")
    result = await process_repair_fix_flow(client, result["flow_id"], {})  # Submit again
    assert result["type"] == "create_entry"
    await hass.config_entries.async_reload(entry.entry_id)  # re-arms the first-list sweep
    await hass.async_block_till_done()
    loxone_harness.push_text(KITCHEN_MOOD_LIST, MOODS)
    await wait_until(lambda: SCENE_ENTITY_ID in entity_sources(hass))
    await flush_registry_cleanup(hass)

    assert er.async_get(hass).async_get(gone_id) is None  # retired now that the owner has seen the line
    assert _takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED].count(late) == 1  # and still listed exactly once
    assert key not in ir.async_get(hass).issues


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_clean_takeover_whose_review_closed_by_itself_still_reports_the_first_list(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Owner decision R2-H1 (a), review R3-H1: the first list is reported whatever became of the review.

    A clean takeover (nothing "not continued", no findings) loses its review at
    the first scan without any Submit, so no accept marker exists. The first
    mood list that then arrives without the adopted ``-5`` mood must still
    report the row and reopen the review - never delete it unseen.
    """
    await boot(legacy_storage)
    er.async_get(hass).async_remove(INTERCOM_MUTE_ENTITY)  # a clean house: nothing "not continued"
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    gone_id = _adopt_scene_record(hass, "legacy-v5", "5", "kitchen_loft")
    _adopt_scene_record(hass, "legacy-v5")
    await _load(hass, entry)
    key = (DOMAIN, f"takeover_review_{entry.entry_id}")
    assert key not in ir.async_get(hass).issues  # resolved by itself, no Submit
    assert _takeover_data(entry).get(TAKEOVER_KEY_REVIEW_CLOSED) is not True

    loxone_harness.push_text(KITCHEN_MOOD_LIST, MOODS)  # the first list, without 5
    await wait_until(lambda: SCENE_ENTITY_ID in entity_sources(hass))
    await flush_registry_cleanup(hass)
    await hass.async_block_till_done()

    assert f"{gone_id}: no_plan_row" in _takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED]
    assert key in ir.async_get(hass).issues  # the review reopened with the line
    assert er.async_get(hass).async_get(gone_id) is not None  # nothing deleted unseen


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_first_mood_list_after_a_finish_is_still_judged_and_listed(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    hass_client: Any,
) -> None:
    """A finished takeover still judges its first mood list - the row never dies unseen (finding M4).

    Four phase gates were switched to ``GATE_CLOSED_PHASES`` (``done`` **and**
    ``finished``); the B.7 pair - :func:`.adopt.judge_first_mood_list` and
    :func:`.adopt.report_late_not_continued` - still read ``== done``, so a
    controller whose first list arrives after the owner finished (the Miniserver
    was unreachable on the takeover boot) judged nothing and listed nothing: the
    scene platform keeps the row while the gate is open, yet no line ever
    reached the review, and the next list would delete it unseen (review r2,
    finding M4, probe P8: ``done → true/true, finished → false/false``). Q2 made
    this the remaining path: finish only runs over a closed review, so the
    finished phase is exactly where a late first list now lands.
    """
    await boot(legacy_storage)
    er.async_get(hass).async_remove(INTERCOM_MUTE_ENTITY)  # a clean house: the review closes by itself
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    gone_id = _adopt_scene_record(hass, "legacy-v5", "5", "kitchen_loft")
    _adopt_scene_record(hass, "legacy-v5")
    await _load(hass, entry)
    await _drive_finish(hass, hass_client, entry, delete_snapshot=False)  # the real finish: legacy entry gone
    assert _takeover_data(entry)[TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_FINISHED
    await flush_registry_cleanup(hass)

    loxone_harness.push_text(KITCHEN_MOOD_LIST, MOODS)  # the first list, after the finish, without 5
    await wait_until(lambda: SCENE_ENTITY_ID in entity_sources(hass))
    await flush_registry_cleanup(hass)

    assert f"{gone_id}: no_plan_row" in _takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED]
    assert (DOMAIN, f"takeover_review_{entry.entry_id}") in ir.async_get(hass).issues  # the review reopened
    assert er.async_get(hass).async_get(gone_id) is not None  # the row waits for its owner, unseen never


def _adopt_record(hass: HomeAssistant, legacy_entry_id: str, domain: Platform, unique_id: str, object_id: str) -> str:
    """One legacy registry record the adoption will move: *domain*, unique id, entity id."""
    legacy = hass.config_entries.async_get_entry(legacy_entry_id)
    assert legacy is not None
    record = er.async_get(hass).async_get_or_create(
        domain, LEGACY_DOMAIN, unique_id, config_entry=legacy, suggested_object_id=object_id
    )
    assert record.entity_id == f"{domain}.{object_id}"
    return record.entity_id


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
@pytest.mark.parametrize(
    ("domain", "unique_id", "object_id"),
    [
        pytest.param(Platform.SCENE, f"{CELLAR}-777", "cellar_bright", id="read-only-controller"),
        pytest.param(Platform.SCENE, f"{ATTIC}-777", "attic_bright", id="no-mood-list-controller"),
        pytest.param(Platform.SCENE, f"{MOVIE_BUTTON}-777", "movie_bright", id="non-light-controller-uuid"),
        pytest.param(Platform.SCENE, f"{KITCHEN}-scene", "kitchen_registered", id="registered-scene-id"),
        pytest.param(Platform.SWITCH, SCENE_UID, "kitchen_mood", id="other-domain-asks-nothing"),
    ],
)
async def test_a_mood_shaped_adopted_record_the_predicate_does_not_serve_reads_no_plan_row(  # noqa: PLR0913 - the parametrised case travels as three fields
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    domain: Platform,
    unique_id: str,
    object_id: str,
) -> None:
    """Every guard of the predicate and the domain gate keeps C.3's own reason (WP-B.7 review r4, finding 3).

    The predicate serves mood scenes only: of a ``LightControllerV2`` that
    carries a ``moodList``, the entry may write and does not exclude, never
    the registered ``-scene`` id - and only scene-domain records ask it at
    all (``adopt._report_reason``). Everything else keeps ``no_plan_row``: a
    guard removed or the domain gate opened hides the record from the review
    instead, and each parametrised case names exactly one of them (the
    non-light-controller uuid is caught by two guards at once - no realistic
    non-light controller carries a ``moodList`` - see the report).
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    entity_id = _adopt_record(hass, "legacy-v5", domain, unique_id, object_id)

    await _load(hass, entry)

    assert set(_takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED]) == V5_NOT_CONTINUED | {f"{entity_id}: no_plan_row"}
    moved = er.async_get(hass).async_get(entity_id)
    assert moved is not None  # reported, not deleted: the review decides
    assert moved.platform == DOMAIN


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_an_adopted_mood_scene_of_an_excluded_controller_reads_no_plan_row(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """B.26's import step lets the owner deselect this very kitchen: its mood row is not a served shape.

    Option on and controller excluded: the predicate must not claim the
    record (nothing is ever built for an excluded controller), so C.3's
    ``no_plan_row`` stands (WP-B.7 review r4, finding 3 - the guard whose
    loss matters on the owner's house).
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    _adopt_scene_record(hass, "legacy-v5")
    hass.config_entries.async_update_entry(
        entry, options={CONF_EXCLUDED: {"rooms": [], "types": [], "controls": [KITCHEN]}}
    )

    await _load(hass, entry)

    assert set(_takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED]) == V5_NOT_CONTINUED | {
        f"{SCENE_ENTITY_ID}: no_plan_row"
    }


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
@pytest.mark.parametrize(
    ("unique_id", "object_id", "options"),
    [
        pytest.param(
            SCENE_UID,
            "kitchen_bright",
            {CONF_EXCLUDED: {"rooms": [], "types": [], "controls": [KITCHEN]}},
            id="excluded-kitchen",
        ),
        pytest.param(f"{CELLAR}-777", "cellar_bright", {}, id="read-only-cellar"),
    ],
)
async def test_a_mood_shaped_adopted_row_with_the_option_off_reads_option_disabled_whatever_the_selection(  # noqa: PLR0913 - the parametrised case travels as three fields
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    unique_id: str,
    object_id: str,
    options: dict[str, Any],
) -> None:
    """Report and retire pass judge a row's fate by the same rule (WP-B.7 review r4, finding 4).

    Excluded or read-only does not save a mood row from the flipped option:
    the retire pass ends it on the option alone once the review closes, so
    the review names it ``option_disabled`` - the owner's real fate - instead
    of the generic ``no_plan_row``. With the option on, the same records read
    ``no_plan_row`` (the parametrised guard test above): selection still
    decides the served/not-served question, the option decides the fate.
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    entity_id = _adopt_record(hass, "legacy-v5", Platform.SCENE, unique_id, object_id)
    hass.config_entries.async_update_entry(entry, options={CONF_GENERATE_SCENES: False, **options})

    await _load(hass, entry)

    assert set(_takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED]) == V5_NOT_CONTINUED | {
        f"{entity_id}: option_disabled"
    }


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_mood_shaped_adopted_row_of_a_non_light_controller_with_the_option_off_still_reads_no_plan_row(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The type check is the only guard once the option is off, and it must hold (WP-B.7 review r4, finding B).

    ``wants_scenes`` answers for any prefixed id, so without the controller
    type check a ``<pushbutton>-777`` would read ``option_disabled`` under a
    flipped option - a fate that never happens: the retire pass filters by
    the same type and would never end this row. The option labels fates the
    retire pass can actually carry out; a non-light controller's row is not
    one of them, and the type check is what says so. Without the check this
    case reads ``option_disabled`` (the review's probe, and the proof run here).
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    entity_id = _adopt_record(hass, "legacy-v5", Platform.SCENE, f"{MOVIE_BUTTON}-777", "movie_bright")
    hass.config_entries.async_update_entry(entry, options={CONF_GENERATE_SCENES: False})

    await _load(hass, entry)

    assert set(_takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED]) == V5_NOT_CONTINUED | {f"{entity_id}: no_plan_row"}
