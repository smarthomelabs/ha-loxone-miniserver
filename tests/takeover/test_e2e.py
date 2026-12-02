r"""The takeover end-to-end suite (WP-C.7, R8 §6).

C.1-C.6 tested their parts; this file closes the gaps R8 §6 lists and makes
the whole chain the release gate for the migration: every test boots a frozen
fixture with core's own loading code, runs the **real** takeover flow, sets
the entry up against the fake Miniserver and asserts what an owner would
notice — entity ids, history keys, names, areas, statistics ids, disabled
states, repair issues — against the fixture records and the C.1 contract.

Coverage of R8 §6, item by item (item → test; "existing" names a test of
C.1-C.6 that already proves it on this same code — duplicating it here would
only slow the suite down):

=== R8 §6 ==========================  ===================================================
Item                                Where
==================================  ===================================================
1 end-to-end per variant,           ``test_end_to_end_per_variant`` (all six cases; fields
  second boot                         byte-for-byte through test_adopt's
                                      ``_assert_moved_records_match_snapshot``); the second
                                      boot reloads and diffs every registry fragment.
                                      Untouched second entry: existing
                                      ``test_adopt.test_a_second_legacy_entry_is_left_alone``;
                                      storage shapes: existing
                                      ``test_adopt.test_the_storage_shape_variants_adopt_end_to_end``
2 statistics                        ``tests/takeover/test_e2e_statistics.py`` (recorder_mock)
3 idempotency and crash             ``test_a_crash_after_n_moves_completes_on_the_next_boot``
                                      (N in {1, half, all-1}; snapshot line: existing
                                      ``test_adopt.test_a_crash_between_adopt_and_finish_recovers``);
                                      flow twice: ``test_the_takeover_flow_run_twice``
4 collisions                        existing ``test_adopt.test_a_fresh_entity_duplicate_loses_to_the_moved_record``
                                      and ``test_adopt.test_a_fresh_device_duplicate_loses_to_the_moved_device``;
                                      the fresh *entry* first (merge, ``…_2``):
                                      ``test_a_fresh_entry_created_first_loses_its_duplicate_entities``;
                                      area, ``name_by_user``, labels on the winner:
                                      ``test_a_fresh_device_collision_keeps_the_taken_over_device``
5 guards                            ``test_a_loaded_legacy_entry_blocks_the_adoption``;
                                      "code uninstalled": every test here boots without the
                                      legacy code, and existing
                                      ``test_rollback.test_no_rollback_card_without_the_legacy_code``
                                      refuses rollback without it
6 rollback round trip               existing ``test_rollback`` restore-exactly (plain **and**
                                      customised) and hand-back-before-load; "Miniserver
                                      replaced": existing
                                      ``tests/config_flow/test_reconfigure.py`` (both replacement tests)
7 1:1 mapping                       ``tests/takeover/test_mapping.py``
8 scanner                           ``test_the_review_names_the_legacy_yaml_set_after_every_takeover``
                                      (all variants with C.5's YAML set, placeholder text);
                                      the findings list itself: existing
                                      ``test_scanner.test_scan_lists_every_dependency_of_the_loaded_config``
9 shims                             ``test_takeover_rollback_takeover_again_leaves_no_shim_leaks``
                                      (the combined case; behaviour: existing
                                      ``test_shims_aliases.py`` and ``test_shims_events.py``)
9b adoption extras                  notifications keeps its frozen id: existing
                                      ``test_adopt.test_adoption_completes_the_takeover``;
                                      rooms in the area store: existing
                                      ``test_adopt.test_room_derived_areas_are_seeded``;
                                      YAML platform repair: existing
                                      ``test_adopt.test_legacy_yaml_raises_its_repair``
10 matrix                           the suite runs on the HA floor and on CI's min/latest/beta
                                      (``docs/rework/prompts/README.md`` §4.6)
==================================  ===================================================

Everything is synthetic (`AGENTS.md` rule 2); the fixtures are the contract
(WP-R §3: nothing here reads the legacy project).
"""

from __future__ import annotations

import dataclasses
import json
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import pytest
from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
from custom_components.loxone_miniserver.const import DOMAIN
from custom_components.loxone_miniserver.health import HEALTH_KEYS, health_state, health_unique_id
from custom_components.loxone_miniserver.takeover import (
    TAKEOVER_DATA_KEY,
    TAKEOVER_KEY_ADOPTED_AT,
    TAKEOVER_KEY_COLLISIONS,
    TAKEOVER_KEY_LEGACY_ENTRY_ID,
    TAKEOVER_KEY_NOT_CONTINUED,
    TAKEOVER_KEY_NOT_MOVED,
    TAKEOVER_KEY_PHASE,
    TAKEOVER_PHASE_DONE,
    TAKEOVER_PHASE_PENDING,
)
from custom_components.loxone_miniserver.takeover.legacy import LEGACY_DOMAIN
from custom_components.loxone_miniserver.takeover.store import async_load_snapshot
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.json import json_bytes
from pytest_homeassistant.common import MockConfigEntry
from tests.conftest import FakeConfigFactory, Loxapp3With
from tests.helpers import wait_until
from tests.services.conftest import writes
from tests.takeover.customise import DEVICE_AREA_ID, DEVICE_LABELS, DEVICE_NAME_BY_USER, YAML_ENTITY_ID
from tests.takeover.test_adopt import (
    DROPPED_V4_OPTIONS,
    NOTIFICATIONS_UID,
    V5_NOT_CONTINUED,
    _assert_moved_records_match_snapshot,
    _confirm_takeover,
    _device_fragments,
    _entity_fragments,
    _load,
    _takeover_data,
    _without,
)
from tests.takeover.test_rollback import _drive_rollback
from tests.takeover.test_scanner import BIG_AUTOMATIONS_YAML, _setup_automations_and_scripts, _write_config_dir
from tests.takeover.test_steps import configure, flush_registry_cleanup, retarget, to_select

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from custom_components.loxone_miniserver.takeover.store import Snapshot
    from homeassistant.config_entries import ConfigEntry

pytestmark = pytest.mark.parametrize("load_registries", [False])

#: The fixture's temperature state (``controls/C.3.json``): the value stream the
#: re-takeover test pushes through the compat bridge.
UUID_TEMP_STATE = "00000000-0000-0000-000000000000b002"
#: The fixture's first dimmer: a uuid the ``loxone_send`` listener must command
#: exactly once after the round trip.
UUID_DIMMER1 = "00000000-0000-0000-0000000000004001"
#: The one service the legacy stub integration (``tests/fixtures/legacy_stub``)
#: registers for itself when a rollback loads it; a foreign handler the alias
#: sync must never reclaim.
STUB_OWN_SERVICE = "event_websocket_command"


def _legacy_services(hass: HomeAssistant) -> set[str]:
    """Every service name currently answering under the legacy domain."""
    return set(hass.services.async_services().get(LEGACY_DOMAIN, {}))


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The takeover house (the ``C.3`` overlay plus the notifications state), as ``test_adopt`` serves it."""
    document = loxapp3_with("C.3")
    document.setdefault("globalStates", {})["notifications"] = NOTIFICATIONS_UID
    return loxone_fake_config_factory(document)


@dataclasses.dataclass(frozen=True)
class Expectation:
    """What one fixture variant must look like after a completed takeover."""

    variant: str
    customised: bool
    legacy_entry_id: str
    options: dict[str, Any]
    dropped_options: str
    not_continued: frozenset[str]


@dataclasses.dataclass(frozen=True)
class Case:
    """The per-variant constants, split by customisation state (``customise.py``)."""

    legacy_entry_id: str
    options: dict[str, Any]
    dropped_options: str
    not_continued: dict[bool, frozenset[str]]


#: What a finished adoption reports per variant. The customised cases lose the
#: intercom-mute row: ``customise.py`` disables that record by ``user``, and a
#: disabled record with no plan row is a standing opt-out the report does not
#: list (WP-C.3 review r2, finding 2/3). The copied-project record of
#: ``two_miniservers`` rides the shared uuid the fixture house does not serve:
#: it moves and joins the review (§3a, LC-C.3-2).
CASES: dict[str, Case] = {
    "legacy_v5": Case(
        legacy_entry_id="legacy-v5",
        options={
            "generate_lightcontroller_subcontrols": False,
            "generate_scenes": True,
            "alarm_code_format": "text",
        },
        dropped_options="none",
        not_continued={False: frozenset(V5_NOT_CONTINUED), True: frozenset()},
    ),
    "upstream_v4": Case(
        legacy_entry_id="legacy-upstream-v4",
        options={
            "generate_lightcontroller_subcontrols": True,
            "generate_scenes": True,
            "alarm_code_format": "number",
        },
        dropped_options=DROPPED_V4_OPTIONS,
        not_continued={
            False: frozenset(V5_NOT_CONTINUED) | frozenset({"switch.intercom: no_plan_row"}),
            True: frozenset({"switch.intercom: no_plan_row"}),
        },
    ),
    "two_miniservers": Case(
        legacy_entry_id="legacy-v5",
        options={
            "generate_lightcontroller_subcontrols": False,
            "generate_scenes": True,
            "alarm_code_format": "text",
        },
        dropped_options="none",
        not_continued={
            False: frozenset(V5_NOT_CONTINUED) | frozenset({"sensor.copied_project: no_plan_row"}),
            True: frozenset({"sensor.copied_project: no_plan_row"}),
        },
    ),
}

E2E_PARAMS = [
    pytest.param(
        (variant, customised),
        Expectation(
            variant=variant,
            customised=customised,
            legacy_entry_id=case.legacy_entry_id,
            options=case.options,
            dropped_options=case.dropped_options,
            not_continued=case.not_continued[customised],
        ),
        id=f"{variant}-{'customised' if customised else 'plain'}",
    )
    for variant, case in CASES.items()
    for customised in (False, True)
]


@pytest.mark.parametrize(
    ("legacy_storage", "expectation"),
    E2E_PARAMS,
    indirect=["legacy_storage"],
)
async def test_end_to_end_per_variant(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    expectation: Expectation,
) -> None:
    """R8 §6 test 1: boot, flow, setup — every frozen field survives, and a second boot changes nothing."""
    await boot(legacy_storage)
    ir.async_create_issue(  # the legacy repair the takeover must clean up (review L7: seed it, do not count an absence)
        hass,
        LEGACY_DOMAIN,
        "auth_failed",
        translation_key="auth_failed",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
    )
    registry = er.async_get(hass)
    stored = [
        item
        for item in legacy_storage["core.entity_registry"]["data"]["entities"]
        if item["config_entry_id"] == expectation.legacy_entry_id
    ]
    stored_devices = [
        item
        for item in legacy_storage["core.device_registry"]["data"]["devices"]
        if item["config_entry_id"] == expectation.legacy_entry_id
    ]

    entry = await _confirm_takeover(hass, loxone_harness, expectation.legacy_entry_id)

    # the claim disabled the legacy entry, and core re-derived the records that
    # were enabled through it (R8 §2.1, ``config_entries.py`` ``async_set_disabled_by``,
    # 2026.11.0): exactly the records the move must hand back to ``None``
    derived = [registry.async_get(item["entity_id"]) for item in stored if item["disabled_by"] is None]
    assert all(moved is not None for moved in derived)
    assert {moved.disabled_by for moved in derived if moved is not None} == {er.RegistryEntryDisabler.CONFIG_ENTRY}

    await _load(hass, entry)

    record = _takeover_data(entry)
    assert record[TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_DONE
    assert set(record[TAKEOVER_KEY_NOT_CONTINUED]) == expectation.not_continued
    assert record[TAKEOVER_KEY_NOT_MOVED] == []
    assert record[TAKEOVER_KEY_COLLISIONS] == []

    for frozen in stored:
        moved = registry.async_get(frozen["entity_id"])
        assert moved is not None, frozen["entity_id"]
        assert moved.platform == DOMAIN, frozen["entity_id"]
        assert moved.config_entry_id == entry.entry_id, frozen["entity_id"]
        assert moved.unique_id == frozen["unique_id"], frozen["entity_id"]  # verbatim (decision A, D16)
        expected_disabler = er.RegistryEntryDisabler.USER if frozen["disabled_by"] == "user" else None
        assert moved.disabled_by is expected_disabler, frozen["entity_id"]  # user stays, config_entry -> None

    dev_reg = dr.async_get(hass)
    for frozen in stored_devices:
        moved_device = dev_reg.async_get(frozen["id"])  # device ids unchanged
        assert moved_device is not None, frozen["id"]
        assert moved_device.config_entry_id == entry.entry_id, frozen["id"]
        assert moved_device.identifiers == {  # §2: same value, new domain, foreign identifiers kept
            (DOMAIN, value) if domain == LEGACY_DOMAIN else (domain, value) for domain, value in frozen["identifiers"]
        }, frozen["id"]

    legacy = hass.config_entries.async_get_entry(expectation.legacy_entry_id)
    assert legacy is not None
    assert legacy.disabled_by is ConfigEntryDisabler.USER  # disabled, never removed (skill hard rule 5)
    assert legacy.state is ConfigEntryState.NOT_LOADED
    # the seeded loxone/auth_failed issue is gone (services-and-events.md §4; the same drop
    # test_adopt pins in isolation - here it rides the real flow)
    assert [key for key in ir.async_get(hass).issues if key[0] == LEGACY_DOMAIN] == []  # no legacy-domain repair

    assert dict(entry.options) == expectation.options  # exactly the carried-over table (§1)
    review = ir.async_get(hass).issues[(DOMAIN, f"takeover_review_{entry.entry_id}")]
    placeholders = review.translation_placeholders or {}
    assert placeholders["dropped_options"] == expectation.dropped_options  # the dropped keys are named (§1)
    assert placeholders["not_moved"] == "none"

    snapshot = await async_load_snapshot(hass, expectation.legacy_entry_id)
    assert snapshot is not None
    _assert_moved_records_match_snapshot(hass, entry.entry_id, snapshot)  # every field but the move itself

    _assert_nothing_else_was_touched(hass, registry, expectation)

    # --- and a reload plus the storage on disk change nothing (R8 §6 test 1, review L9)
    await _assert_reload_and_saved_storage(hass, entry, record, snapshot)


def _assert_nothing_else_was_touched(
    hass: HomeAssistant, registry: er.EntityRegistry, expectation: Expectation
) -> None:
    """The YAML record and the second Miniserver of a two-server fixture stay exactly as they were."""
    if expectation.customised:
        # the YAML ``platform: loxone`` record belongs to no entry: untouched (R8 §2.4)
        yaml_record = registry.async_get(YAML_ENTITY_ID)
        assert yaml_record is not None
        assert yaml_record.platform == LEGACY_DOMAIN
        assert yaml_record.config_entry_id is None
    if expectation.variant == "two_miniservers":
        # taking one Miniserver of two over never touches the other (R8 §2.3)
        second = hass.config_entries.async_get_entry("legacy-v5-two")
        assert second is not None
        assert second.state is ConfigEntryState.NOT_LOADED
        assert second.disabled_by is None


async def _await_health_sensors(hass: HomeAssistant, entry: ConfigEntry[Any]) -> None:
    """Wait until every health sensor the last ``/jdev/sys/info`` reply grows is in the registry.

    The health pass is a fire-and-forget background task (``health.py``
    ``async_setup_health``): after a connection drop the sensor rows it grows
    for the reported child counters (``_apply_sys_info``) can land during the
    reload below - that raced this test's baseline on CI's latest row (run
    46868983389, ``close code 1006; reconnecting`` in the job log). The wait
    terminates on this fixture: the fake always answers ``/jdev/sys/info``
    with its two counters (``aioloxone/testing/server.py``) and every
    session runs one pass after setup (decision D20), so a settled registry
    is a fact, not a hope. Keys the device does not report stay absent: the
    predicate derives from the reply, never from ``HEALTH_KEYS``' full length.
    """

    def _settled() -> bool:
        state = health_state(entry.entry_id)
        if state is None or state.sys_info is None:
            return False
        registry = er.async_get(hass)
        serial = entry.runtime_data.serial
        return all(
            registry.async_get_entity_id(Platform.SENSOR.value, DOMAIN, health_unique_id(serial, key)) is not None
            for key in HEALTH_KEYS
            if key.tag in state.sys_info.known_children
        )

    await wait_until(_settled, within=15.0)


async def _assert_reload_and_saved_storage(
    hass: HomeAssistant,
    entry: ConfigEntry[Any],
    record: dict[str, Any],
    snapshot: Snapshot,
) -> None:
    """Reload the finished entry, then read what a restart would read: the storage on disk.

    A reload alone only proves the in-memory state — a takeover that never saved
    its result passes it (review L9). After the reload the three stores are
    flushed and compared with memory: the new entry with its `done` record, the
    legacy entry disabled, and every moved entity under the id and unique id the
    registry holds now.
    """
    # WP-CI.5: a health pass can still be in flight after setup (it is a
    # background task, and a reconnect kicks a new one); its sensors must
    # exist in both captures, not only in the second one.
    await _await_health_sensors(hass, entry)
    entities_before = _entity_fragments(hass)
    devices_before = _device_fragments(hass, entry.entry_id)
    adopted_at = record[TAKEOVER_KEY_ADOPTED_AT]
    issues_before = set(ir.async_get(hass).issues)

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert _takeover_data(entry)[TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_DONE
    assert _takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED] == record[TAKEOVER_KEY_NOT_CONTINUED]
    entities_after = _entity_fragments(hass)
    assert set(entities_after) == set(entities_before)
    for entity_id, after in entities_after.items():
        assert _without(after, "modified_at") == _without(entities_before[entity_id], "modified_at"), entity_id
    devices_after = _device_fragments(hass, entry.entry_id)
    assert set(devices_after) == set(devices_before)  # no device appeared, none vanished
    for device_id, after in devices_after.items():
        assert _without(after, "modified_at") == _without(devices_before[device_id], "modified_at"), device_id
    assert entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_ADOPTED_AT] == adopted_at
    assert await async_load_snapshot(hass, str(record[TAKEOVER_KEY_LEGACY_ENTRY_ID])) == snapshot  # never rewritten
    assert set(ir.async_get(hass).issues) == issues_before

    # what a restart would read back (review L9): the stores' serialized payloads, written
    # with core's own writer and parsed again. The test plugin keeps stores read-only, so no
    # file appears in the config dir - writing these exact bytes is core's save_json, and
    # scripts/takeover_dry_run.py plus its test boots a whole Home Assistant from such saved
    # documents, takeover record and all.
    ent_reg = er.async_get(hass)
    # entries travel to the store as pre-serialized orjson fragments: dump the same bytes
    # core dumps and parse them - that is what a restart reads back
    stored_entries: list[dict[str, Any]] = json.loads(
        json_bytes({"entries": hass.config_entries._data_to_save()["entries"]})  # noqa: SLF001 - payload is the point
    )["entries"]
    stored_new = next(item for item in stored_entries if item["entry_id"] == entry.entry_id)
    assert stored_new["domain"] == DOMAIN
    assert stored_new["data"][TAKEOVER_DATA_KEY][TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_DONE
    stored_legacy = next(
        item for item in stored_entries if item["entry_id"] == str(record[TAKEOVER_KEY_LEGACY_ENTRY_ID])
    )
    assert stored_legacy["disabled_by"] == "user"  # disabled, saved disabled (R8 §2.3)
    stored_entities: list[dict[str, Any]] = json.loads(
        json_bytes({"entities": ent_reg._data_to_save()["entities"]})  # noqa: SLF001 - payload is the point
    )["entities"]
    on_disk = {
        str(item["entity_id"]): (str(item["unique_id"]), item["config_entry_id"])
        for item in stored_entities
        if item["config_entry_id"] == entry.entry_id
    }
    in_memory = {
        item.entity_id: (str(item.unique_id), entry.entry_id)
        for item in er.async_entries_for_config_entry(ent_reg, entry.entry_id)
    }
    assert on_disk == in_memory  # nothing was moved only in memory


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_takeover_flow_run_twice_for_one_serial_aborts_already_configured(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """R8 §6 test 3: a completed takeover is never taken over again — the second flow aborts ``already_configured``."""
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    await _load(hass, entry)
    assert _takeover_data(entry)[TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_DONE
    record_before = dict(entry.data[TAKEOVER_DATA_KEY])

    result = await to_select(hass, "legacy-v5")  # the menu still offers the pick: the legacy entry still exists

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1  # still exactly one new entry
    assert dict(entry.data[TAKEOVER_DATA_KEY]) == record_before  # and the finished record is untouched


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
@pytest.mark.parametrize(
    ("crash_after", "moved_after_crash"),
    [
        pytest.param(1, 1, id="after-the-first-move"),
        pytest.param(5, 5, id="after-half"),  # the fixture's 11 records, half of them (R8 §6's "half")
        pytest.param(10, 10, id="after-all-but-one"),
    ],
)
async def test_a_crash_after_n_moves_completes_on_the_next_boot(  # noqa: PLR0913 - fixtures travel together
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    crash_after: int,
    moved_after_crash: int,
) -> None:
    """R8 §6 test 3: die after N moves — the snapshot keeps its shape, the next boot finishes the job."""
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    real_move = er.EntityRegistry.__dict__["async_update_entity_platform"]
    registry = er.async_get(hass)
    calls = 0

    def crash_after_n(entity_id: str, new_platform: str, **kwargs: Any) -> Any:
        # the patch replaces the class attribute, so *self* arrives through the
        # registry the test resolved, not through bound-argument rewriting
        nonlocal calls
        calls += 1
        if calls > crash_after:
            msg = "injected: the process dies mid-adoption"
            raise HomeAssistantError(msg)
        return real_move(registry, entity_id, new_platform, **kwargs)

    with patch.object(er.EntityRegistry, "async_update_entity_platform", side_effect=crash_after_n):
        await entry.async_setup_locked(hass)
        await hass.async_block_till_done()

    registry = er.async_get(hass)
    moved_early = [
        item
        for item in registry.entities.values()
        if item.platform == DOMAIN and item.config_entry_id == entry.entry_id
    ]
    assert len(moved_early) == moved_after_crash
    assert _takeover_data(entry)[TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_PENDING
    snapshot = await async_load_snapshot(hass, "legacy-v5")
    assert snapshot is not None
    assert all(item["platform"] == LEGACY_DOMAIN for item in snapshot["entities"])  # the pre-takeover shape, still

    await entry.async_setup_locked(hass)  # the next boot: no patch, it moves the rest
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert _takeover_data(entry)[TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_DONE
    registry = er.async_get(hass)
    for item in legacy_storage["core.entity_registry"]["data"]["entities"]:
        moved = registry.async_get(item["entity_id"])
        assert moved is not None, item["entity_id"]
        assert moved.platform == DOMAIN, item["entity_id"]
    assert await async_load_snapshot(hass, "legacy-v5") == snapshot  # still never rewritten


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_fresh_entry_created_first_loses_its_duplicate_entities(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    mock_config_entry: MockConfigEntry,
) -> None:
    """R8 §6 test 4 in the real order: new integration added first — its ``…_2`` entities lose (K-50)."""
    await boot(legacy_storage)
    fresh = mock_config_entry  # the same fake and serial as the stored legacy entry
    fresh.add_to_hass(hass)
    await hass.config_entries.async_setup(fresh.entry_id)
    await hass.async_block_till_done()
    assert fresh.state is ConfigEntryState.LOADED
    registry = er.async_get(hass)
    duplicates = [
        item.entity_id
        for item in er.async_entries_for_config_entry(registry, fresh.entry_id)
        if item.entity_id.endswith("_2")
    ]
    assert duplicates  # the ``…_2`` population the card names

    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    result = await to_select(hass, "legacy-v5")
    assert result["step_id"] == "takeover_merge"  # the serial is claimed: the merge path
    result = await configure(hass, result["flow_id"], {})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "takeover_merged"
    await hass.async_block_till_done()

    assert fresh.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_DONE
    moved = registry.async_get("light.dimmer_1")
    assert moved is not None
    assert moved.platform == DOMAIN  # the owner's record moved in under the owner's id
    assert moved.config_entry_id == fresh.entry_id
    for entity_id in duplicates:
        assert registry.async_get(entity_id) is None, entity_id  # the fresh duplicates are gone
    assert hass.states.get("light.dimmer_1") is not None  # the id the owner's automations use answers
    await flush_registry_cleanup(hass)


@pytest.mark.parametrize("legacy_storage", [("legacy_v5", True)], indirect=True)
async def test_a_fresh_device_collision_keeps_the_taken_over_device(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """R8 §6 test 4: identifier claimed — the legacy **device** wins with area, name and labels (K-12)."""
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    dev_reg = dr.async_get(hass)
    fresh = dev_reg.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "00000000-0000-0000-000000000000a611")},
        name="Fresh Window",
    )
    orphan = er.async_get(hass).async_get_or_create(
        Platform.CAMERA,
        DOMAIN,
        "e2e-fresh-orphan",
        config_entry=entry,
        device_id=fresh.id,
        suggested_object_id="orphan_cam",
    )

    await _load(hass, entry)
    await flush_registry_cleanup(hass)

    assert dev_reg.async_get(fresh.id) is None  # the fresh device was removed, never the legacy one (§4, K-12)
    moved = dr.async_get(hass).async_get("dev-contact")
    assert moved is not None
    assert moved.config_entry_id == entry.entry_id
    assert moved.area_id == DEVICE_AREA_ID  # the owner's placement survived
    assert moved.name_by_user == DEVICE_NAME_BY_USER
    assert set(moved.labels) == set(DEVICE_LABELS)
    orphan_record = er.async_get(hass).async_get(orphan.entity_id)
    assert orphan_record is not None
    assert orphan_record.device_id == "dev-contact"  # the fresh entity was re-pointed, not deleted


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
@pytest.mark.usefixtures("legacy_code")
async def test_a_loaded_legacy_entry_blocks_the_adoption(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """R8 §6 test 5 against a really ``LOADED`` legacy entry: no adoption, ``takeover_blocked``, nothing moves."""
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    await hass.config_entries.async_set_disabled_by("legacy-v5", None)  # the owner re-enabled it
    await hass.async_block_till_done()
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    assert legacy.state is ConfigEntryState.LOADED  # the stub loads without a network

    await entry.async_setup_locked(hass)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_ERROR
    blocked = ir.async_get(hass).issues[(DOMAIN, f"takeover_blocked_{entry.entry_id}")]
    assert blocked.config_entry_id == entry.entry_id
    assert _takeover_data(entry)[TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_PENDING
    stuck = er.async_get(hass).async_get("light.dimmer_1")
    assert stuck is not None
    assert stuck.platform == LEGACY_DOMAIN  # no entity left the legacy entry
    stuck_device = dr.async_get(hass).async_get("dev-dimmer")
    assert stuck_device is not None
    assert stuck_device.config_entry_id == "legacy-v5"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
@pytest.mark.usefixtures("legacy_code")
async def test_takeover_rollback_takeover_again_leaves_no_shim_leaks(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    hass_client: Any,
) -> None:
    """R8 §6 test 9: takeover -> rollback -> re-takeover — the aliases answer once, the listeners fire once."""
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    await _load(hass, entry)
    aliases_after_takeover = _legacy_services(hass)  # only the aliases answer in the legacy namespace
    assert aliases_after_takeover  # C.6 registers the aliases for a taken-over entry (D11)

    rollback = await _drive_rollback(hass, hass_client, entry)
    assert rollback["type"] == "create_entry"
    await hass.async_block_till_done()
    # the aliases died with the run, and the stub integration answered under its own name
    assert _legacy_services(hass) == {STUB_OWN_SERVICE}
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    assert legacy is not None
    assert legacy.state is ConfigEntryState.LOADED

    entry2 = await _confirm_takeover(hass, loxone_harness, "legacy-v5")  # the owner takes over again
    await _load(hass, entry2)
    assert _takeover_data(entry2)[TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_DONE
    # the same namespace again, not a doubled or shrunk one: the alias sync fills every
    # free name and never reclaims the one the stub registered for itself (its handler
    # is foreign, ``async_remove_legacy_aliases`` must leave it running; D11)
    assert _legacy_services(hass) == aliases_after_takeover
    assert hass.services.has_service(LEGACY_DOMAIN, STUB_OWN_SERVICE)  # still answered, by the stub

    hass.bus.async_fire("loxone_send", {"uuid": UUID_DIMMER1, "value": "on"})
    await wait_until(lambda: f"{UUID_DIMMER1}/on" in writes(loxone_harness))
    await hass.async_block_till_done()
    # exactly one io command for the uuid: a leaked listener of the first run would have sent it twice
    assert writes(loxone_harness).count(f"{UUID_DIMMER1}/on") == 1
    await flush_registry_cleanup(hass)  # drain the registries' debouncers the rollback armed


# --------------------------------------------------------------------- the scanner, per variant


@pytest.fixture
def config_house(hass: HomeAssistant, tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    """The tmp dir as Home Assistant's config dir, patched before anything boots (``test_scanner``'s pattern)."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))
    return tmp_path


SCANNER_PARAMS = [
    pytest.param(storage, legacy_id, yaml_record, id=f"{label}")
    for storage, legacy_id, yaml_record, label in [
        ("legacy_v5", "legacy-v5", None, "legacy_v5-plain"),
        ("upstream_v4", "legacy-upstream-v4", None, "upstream_v4-plain"),
        ("two_miniservers", "legacy-v5", None, "two_miniservers-plain"),
        (("legacy_v5", True), "legacy-v5", YAML_ENTITY_ID, "legacy_v5-customised"),
    ]
]


@pytest.mark.parametrize(
    ("legacy_storage", "legacy_entry_id", "yaml_record"),
    SCANNER_PARAMS,
    indirect=["legacy_storage"],
)
async def test_the_review_names_the_legacy_yaml_set_after_every_takeover(  # noqa: PLR0913 - fixtures travel together
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    legacy_entry_id: str,
    yaml_record: str | None,
    config_house: Any,
) -> None:
    """R8 §6 test 8 on every variant: C.5's YAML set lands in the ``takeover_review`` placeholders verbatim."""
    await _write_config_dir(config_house, BIG_AUTOMATIONS_YAML)
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, legacy_entry_id)
    await _setup_automations_and_scripts(hass)
    await _load(hass, entry)
    await hass.services.async_call("automation", "reload", {}, blocking=True)  # one reload triggers the rescan
    await hass.async_block_till_done()

    review = ir.async_get(hass).issues[(DOMAIN, f"takeover_review_{entry.entry_id}")]
    findings = str((review.translation_placeholders or {})["findings"])
    assert "[Old Alarm Watcher](/config/automation/edit/fixed-id-1)" in findings
    assert "[Blueprinted](/config/automation/edit/bp-instance-1)" in findings
    assert "[Old Scene](/config/script/edit/legacy_scene)" in findings
    if yaml_record is None:
        assert YAML_ENTITY_ID not in findings  # the plain fixtures hold no YAML sensor: none is invented
    else:
        assert yaml_record in findings  # the customised YAML platform is named by its entity id
