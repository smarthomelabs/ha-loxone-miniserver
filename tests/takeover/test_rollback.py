"""Rollback: the exact pre-takeover registries come back from the snapshot (WP-C.4).

Every test here boots the frozen ``legacy_v5`` house, runs the real takeover
to ``done`` (``test_adopt`` helpers, fake Miniserver serving the fixture
uuids), and then drives the **real** ``takeover_rollback`` repair fix flow
over the test client. The legacy domain is the stub of
``tests/fixtures/legacy_stub`` - re-enabling the legacy entry loads it, and
core refuses to do that without an integration behind the domain, so the
stub is what proves the last step really runs.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from aioloxone.testing import FakeMiniserverConfig
from custom_components.loxone_miniserver.compat.takeover import (
    ISSUE_KEY_REVIEW,
    TAKEOVER_DATA_KEY,
    TAKEOVER_KEY_LEGACY_DISABLED_BY,
    TAKEOVER_KEY_LEGACY_ENTRY_ID,
    TAKEOVER_KEY_MERGED_ENTRY,
    TAKEOVER_KEY_PHASE,
    TAKEOVER_PHASE_DONE,
    TAKEOVER_PHASE_ROLLBACK,
)
from custom_components.loxone_miniserver.compat.takeover.gate import takeover_review_open
from custom_components.loxone_miniserver.compat.takeover.issues import (
    ISSUE_KEY_FINISH,
    ISSUE_KEY_ROLLBACK,
    async_refresh_takeover_issues,
    issue_id,
)
from custom_components.loxone_miniserver.compat.takeover.legacy import LEGACY_DOMAIN
from custom_components.loxone_miniserver.compat.takeover.rollback import (
    RollbackError,
    _move_device_back,
    _move_entity_back,
    async_rollback,
)
from custom_components.loxone_miniserver.compat.takeover.shims import LEGACY_ALIASES
from custom_components.loxone_miniserver.compat.takeover.store import (
    SNAPSHOT_KEY_DEVICES,
    SNAPSHOT_KEY_ENTITIES,
    SNAPSHOT_VERSION,
    async_load_snapshot,
    snapshot_key,
)
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store
from homeassistant.loader import IntegrationNotFound
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.components.repairs import process_repair_fix_flow, start_repair_fix_flow
from tests.conftest import EntryFactory, FakeConfigFactory, Loxapp3With, SetupIntegration
from tests.takeover.test_adopt import NOTIFICATIONS_UID, _confirm_takeover, _fragment, _load, _takeover_data
from tests.takeover.test_steps import configure, flush_registry_cleanup, retarget, to_select

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aioloxone.testing import MiniserverHarness
    from custom_components.loxone_miniserver.compat.takeover.store import Snapshot
    from homeassistant.config_entries import ConfigEntry

pytestmark = pytest.mark.parametrize("load_registries", [False])

LEGACY_ID = "legacy-v5"

#: The English string fragments (the review texts are pinned straight from the
#: source fragments, as ``tests/test_docs.py`` pins the docs against them).
REPO_STRINGS = Path(__file__).resolve().parents[2] / "custom" / "strings" / "en"

#: Fields the rollback itself rewrites or core derives at load: every other
#: field of a restored record must be byte for byte the snapshot's. Measured
#: on both ``legacy_v5`` shapes (WP-C.4 review r2, finding L2, probes P2/P6/P9:
#: the full round trip on each), these are the only ones that ever differ - so
#: ``disabled_by`` and ``primary_config_entry`` are **not** excluded: a broken
#: restore of either must fail the test.
#: ``object_id_base`` is core-owned: a platform re-registration re-derives it
#: (``entity_registry.py`` ``async_get_or_create``, 2026.11.0 ``:1651``), the
#: public ``async_update_entity`` has no way to clear it again, and the next
#: platform that registers the record sets it from its own registration -
#: see the note on ``rollback._ENTITY_FIELDS``.
RESTORED_ENTITY_FIELDS: frozenset[str] = frozenset({"modified_at", "object_id_base"})
RESTORED_DEVICE_FIELDS: frozenset[str] = frozenset({"modified_at"})


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The takeover house (the ``C.3`` overlay plus the notifications state)."""
    document = loxapp3_with("C.3")
    document.setdefault("globalStates", {})["notifications"] = NOTIFICATIONS_UID
    return loxone_fake_config_factory(document)


async def _takeover_done(
    hass: HomeAssistant,
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    storage: dict[str, Any],
    harness: MiniserverHarness,
) -> tuple[ConfigEntry, Snapshot]:
    """Boot the fixture house and run the takeover to ``done``; return the entry and its snapshot."""
    await boot(storage)
    entry = await _confirm_takeover(hass, harness, LEGACY_ID)
    await _load(hass, entry)
    snapshot = await async_load_snapshot(hass, LEGACY_ID)
    assert snapshot is not None
    return entry, snapshot


async def _close_review(hass: HomeAssistant, hass_client: Any, entry: ConfigEntry) -> None:
    """Submit the review fix flow: accept the notices, close the review, let C.4 offer finish (Q2).

    The review of the fixture house is open (its ``not_continued`` notices);
    owner decision Q2 offers ``takeover_finish`` only once it is closed, and
    the Submit re-runs the C.4 refresh, so this is the real path every
    finish test takes first.
    """
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    result = await start_repair_fix_flow(client, DOMAIN, f"takeover_review_{entry.entry_id}")
    assert result["type"] == "form"
    final = await process_repair_fix_flow(client, result["flow_id"], {})
    assert final["type"] == "create_entry"
    assert (DOMAIN, f"takeover_review_{entry.entry_id}") not in ir.async_get(hass).issues


async def _drive_rollback(hass: HomeAssistant, hass_client: Any, entry: ConfigEntry) -> dict[str, Any]:
    """Open the rollback repair and submit its only step; return the final flow result."""
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    result = await start_repair_fix_flow(client, DOMAIN, issue_id(ISSUE_KEY_ROLLBACK, entry.entry_id))
    assert result["type"] == "form"
    assert result["step_id"] == "confirm"
    return dict(await process_repair_fix_flow(client, result["flow_id"], {}))


def _json(value: Any) -> Any:
    """Fold a live registry value into the JSON shape the snapshot round-trip stored.

    Registry records keep sets, frozensets and tuples (identifiers, labels);
    the snapshot is a ``Store`` document, so the same content arrives back as
    lists. That difference is the serialiser's, not the rollback's, and must
    not read as a changed field.
    """
    if isinstance(value, (set, frozenset)):
        return sorted(_json(item) for item in value)
    if isinstance(value, (list, tuple)):
        return [_json(item) for item in value]
    if isinstance(value, dict):
        return {key: _json(item) for key, item in value.items()}
    return value


def _diff(live: dict[str, Any], expected: dict[str, Any]) -> dict[str, tuple[Any, Any]]:
    """The fields that disagree, with the live and the snapshot value for each."""
    return {
        key: (live.get(key, _MISSING), expected.get(key, _MISSING))
        for key in set(live) | set(expected)
        if _json(live.get(key, _MISSING)) != _json(expected.get(key, _MISSING))
    }


_MISSING = object()


async def _assert_restored(hass: HomeAssistant, snapshot: Snapshot, *, legacy_disabled: bool = False) -> None:
    """Every snapshot record answers under the legacy entry with its snapshot fields."""
    registry = er.async_get(hass)
    for stored in snapshot["entities"]:
        entity_id = str(stored["entity_id"])
        live = registry.async_get(entity_id)
        assert live is not None, entity_id
        assert live.platform == LEGACY_DOMAIN, entity_id
        assert live.config_entry_id == LEGACY_ID, entity_id
        fields = {key: value for key, value in _fragment(live).items() if key not in RESTORED_ENTITY_FIELDS}
        expected = {key: value for key, value in dict(stored).items() if key not in RESTORED_ENTITY_FIELDS}
        if legacy_disabled:  # core's entry-off marking may sit where the owner's value was
            fields.pop("disabled_by", None)
            expected.pop("disabled_by", None)
        assert not _diff(fields, expected), f"entity {entity_id}: {_diff(fields, expected)}"
    dev_reg = dr.async_get(hass)
    for stored in snapshot["devices"]:
        device_id = str(stored["id"])
        device = dev_reg.async_get(device_id)
        assert device is not None, device_id
        assert device.config_entry_id == LEGACY_ID, device_id  # config_entries is deprecated 2027.10
        fields = {key: value for key, value in _fragment(device).items() if key not in RESTORED_DEVICE_FIELDS}
        expected = {key: value for key, value in dict(stored).items() if key not in RESTORED_DEVICE_FIELDS}
        if legacy_disabled:  # core's entry-off marking may sit where the owner's value was
            fields.pop("disabled_by", None)
            expected.pop("disabled_by", None)
        assert not _diff(fields, expected), f"device {device_id}: {_diff(fields, expected)}"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5", ("legacy_v5", True)], indirect=True)
async def test_rollback_flow_restores_the_pre_takeover_registries_exactly(  # noqa: PLR0913 - the fixture set of one boot test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
) -> None:
    """The whole circle: confirm the repair, and the house is exactly what it was before the takeover.

    Every snapshot record answers under the legacy entry with its snapshot
    fields, the legacy entry is loaded again, the new entry is gone with its
    token revoked, and the rollback keeps the snapshot it restored from.
    """
    entry, snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    issues = ir.async_get(hass).issues
    assert (DOMAIN, issue_id(ISSUE_KEY_ROLLBACK, entry.entry_id)) in issues  # the card offers the way back
    # Finding L2: the owner switches one served record off after the takeover.
    # ``disabled_by`` is no longer in the excluded set, so a rollback that
    # failed to restore the snapshot's value fails this test.
    er.async_get(hass).async_update_entity("light.dimmer_1", disabled_by=er.RegistryEntryDisabler.USER)

    result = await _drive_rollback(hass, hass_client, entry)

    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    legacy = hass.config_entries.async_get_entry(LEGACY_ID)
    assert legacy is not None
    assert legacy.state is ConfigEntryState.LOADED  # the awaited enable really loaded the old domain
    assert legacy.disabled_by is None
    assert hass.config_entries.async_get_entry(entry.entry_id) is None  # only what the takeover added goes
    await _assert_restored(hass, snapshot)
    # the takeover's own cards are gone with the entry they were bound to
    issues = ir.async_get(hass).issues
    assert (DOMAIN, issue_id(ISSUE_KEY_ROLLBACK, entry.entry_id)) not in issues
    assert (DOMAIN, issue_id(ISSUE_KEY_FINISH, entry.entry_id)) not in issues
    # the snapshot survives its use: it is the audit trail, not scratch state
    assert await async_load_snapshot(hass, LEGACY_ID) is not None
    await flush_registry_cleanup(hass)


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_new_entry_says_rollback_before_the_legacy_entry_loads(  # noqa: PLR0913 - the fixture set of one boot test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The C.8 bridge contract: the exact string ``rollback`` stands in the entry data when the legacy entry is enabled.

    The release-1.2.0 bridge refuses to set up a legacy entry a taken-over
    ``loxone_miniserver`` entry points at unless that entry says ``rollback``
    (R8 §2.6 row 3); WP-C.8 matches this spelling. The spy only observes:
    ``async_remove`` runs exactly what it would run anyway.
    """
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    seen: list[tuple[object, object]] = []
    real_remove = hass.config_entries.async_remove

    async def spy_remove(entry_id: str) -> None:
        gone = hass.config_entries.async_get_known_entry(entry_id)
        record = gone.data.get(TAKEOVER_DATA_KEY)
        legacy = hass.config_entries.async_get_entry(LEGACY_ID)
        phase = record.get(TAKEOVER_KEY_PHASE) if isinstance(record, dict) else None
        seen.append((phase, legacy.state if legacy is not None else None))
        await real_remove(entry_id)

    monkeypatch.setattr(hass.config_entries, "async_remove", spy_remove)

    await _drive_rollback(hass, hass_client, entry)
    await hass.async_block_till_done()

    # The frozen C.8 string (R8 §2.6 row 3): the bridge release 1.2.0 matches the
    # literal, so the test pins the literal, never the constant (finding L1).
    assert seen == [("rollback", ConfigEntryState.LOADED)]
    await flush_registry_cleanup(hass)  # step 6 arms the device-registry cleanup debouncer


#: The one service ``tests/fixtures/legacy_stub`` registers behind the legacy
#: integration's ``has_service`` guard - the same name C.6's aliases cover.
LEGACY_EVENT_COMMAND = "event_websocket_command"


def _alias_is_ours(hass: HomeAssistant) -> bool:
    """Whether the registered ``loxone.event_websocket_command`` is still our tracked forwarder."""
    service = hass.services.async_services_for_domain(LEGACY_DOMAIN).get(LEGACY_EVENT_COMMAND)
    tracked: dict[str, Any] = hass.data.get(LEGACY_ALIASES, {})
    return service is not None and service.job.target is tracked.get(LEGACY_EVENT_COMMAND)


@pytest.mark.parametrize("second", [False, True])
@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_rollback_hands_the_legacy_namespace_back_before_the_legacy_entry_loads(  # noqa: PLR0913 - the fixture set of one boot test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
    monkeypatch: pytest.MonkeyPatch,
    *,
    second: bool,
) -> None:
    """R8 §2.5 step 1 against the real takeover/shims.py: after the rollback the legacy stub serves its own name.

    C.4's first round could only watch calls through a stand-in module; C.6
    has merged, so this drives the real aliases (WP-C.4 review r2, finding
    H2, probe P10). Step 1 alone is not enough when a **second taken-over
    entry** still wants the compat surface: step 2's unload re-runs C.6's
    alias reassessment and that re-registers what step 1 released, and the
    legacy integration's ``has_service`` guard then keeps its own handlers
    from ever registering. The rollback therefore releases again right
    before step 5. The stub registers ``loxone.event_websocket_command``
    behind exactly that guard, so the handler identity answers who serves
    the name: at the moment step 5 enables the legacy entry no alias of
    ours may stand, and after the rollback the service is the stub's own.
    """
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    assert _alias_is_ours(hass)  # C.6's reassessment at the end of setup registered the aliases
    if second:  # a second house, taken over the same way, still loaded with compat on
        legacy_two = MockConfigEntry(
            domain=LEGACY_DOMAIN,
            title="second",
            data={},
            unique_id="504F94000009",
            disabled_by=ConfigEntryDisabler.USER,
        )
        legacy_two.add_to_hass(hass)
        entry_two = MockConfigEntry(
            domain=DOMAIN,
            title="second miniserver",
            unique_id="504F94000009",
            data={
                "host": "second.invalid",
                TAKEOVER_DATA_KEY: {
                    TAKEOVER_KEY_PHASE: TAKEOVER_PHASE_DONE,
                    TAKEOVER_KEY_LEGACY_ENTRY_ID: legacy_two.entry_id,
                },
            },
            state=ConfigEntryState.LOADED,
        )
        entry_two.add_to_hass(hass)

    real_set_disabled_by = hass.config_entries.async_set_disabled_by
    ours_at_enable: list[bool] = []

    async def spy_set_disabled_by(entry_id: str, disabled_by: ConfigEntryDisabler | None) -> bool:
        if entry_id == LEGACY_ID and disabled_by is None:
            ours_at_enable.append(_alias_is_ours(hass))
        return await real_set_disabled_by(entry_id, disabled_by)

    monkeypatch.setattr(hass.config_entries, "async_set_disabled_by", spy_set_disabled_by)

    result = await _drive_rollback(hass, hass_client, entry)
    await hass.async_block_till_done()

    assert result["type"] == "create_entry"
    assert ours_at_enable == [False]  # released immediately before the legacy integration could register
    service = hass.services.async_services_for_domain(LEGACY_DOMAIN).get(LEGACY_EVENT_COMMAND)
    assert service is not None  # the stub's setup registered its own handler...
    assert service.job.target is not hass.data.get(LEGACY_ALIASES, {}).get(LEGACY_EVENT_COMMAND)  # ...not our forwarder
    await flush_registry_cleanup(hass)  # step 6 arms the device-registry cleanup debouncer


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_rollback_resumes_after_a_stop_halfway(  # noqa: PLR0913 - the fixture set of one boot test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
) -> None:
    """Every step reads current state: a stop between the moves and the enable resumes, it does not double-act.

    The stop is simulated the way an owner would meet it: the entry is
    already disabled and the records already back under the legacy entry -
    the state a power cut after step 4 leaves - produced with the rollback
    module's own per-record steps.
    """
    entry, snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    await hass.config_entries.async_set_disabled_by(entry.entry_id, ConfigEntryDisabler.USER)
    ent_reg = er.async_get(hass)
    dev_reg = dr.async_get(hass)
    for stored in snapshot["entities"]:
        _move_entity_back(ent_reg, stored, entry, LEGACY_ID)
    for stored in snapshot["devices"]:
        _move_device_back(dev_reg, stored, entry, LEGACY_ID)

    await _drive_rollback(hass, hass_client, entry)
    await hass.async_block_till_done()

    legacy = hass.config_entries.async_get_entry(LEGACY_ID)
    assert legacy is not None
    assert legacy.state is ConfigEntryState.LOADED
    assert hass.config_entries.async_get_entry(entry.entry_id) is None
    await _assert_restored(hass, snapshot)
    await flush_registry_cleanup(hass)


def _renamed_target(snapshot: Snapshot, registry: er.EntityRegistry, entry_id: str) -> str:
    """The first snapshot entity the takeover really moved, or ``""`` when the snapshot moved none."""
    for stored in snapshot["entities"]:
        entity_id = str(stored["entity_id"])
        live = registry.async_get(entity_id)
        if live is not None and live.config_entry_id == entry_id:
            return entity_id
    return ""


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_rollback_finds_a_renamed_record_and_restores_its_snapshot_entity_id(  # noqa: PLR0913 - the fixture set of one boot test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
) -> None:
    """The owner renames a moved entity after the takeover: the rollback still finds it and gives the old id back.

    Renaming entity ids after a takeover is normal owner behaviour, and the
    review even invites edits. A lookup by the snapshot's ``entity_id`` would
    miss the renamed record and step 6 would then delete it together with the
    entry - registry id, customisations and the entity id the history hangs on
    all gone (WP-C.4 review r2, finding H1). The rollback resolves the live
    record by the snapshot's registry ``id`` (fallback: the unique id under
    this domain), moves it back and restores the snapshot's entity id, so the
    same registry record answers under the legacy entry with the id it had
    before the takeover.
    """
    entry, snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    registry = er.async_get(hass)
    snapshot_eid = _renamed_target(snapshot, registry, entry.entry_id)
    assert snapshot_eid  # the fixture house moved at least one entity
    renamed = f"{snapshot_eid.split('.', 1)[0]}.owner_renamed_after_takeover"
    registry.async_update_entity(snapshot_eid, new_entity_id=renamed)
    renamed_record = er.async_get(hass).async_get(renamed)
    assert renamed_record is not None
    registry_id = renamed_record.id

    result = await _drive_rollback(hass, hass_client, entry)
    await hass.async_block_till_done()

    assert result["type"] == "create_entry"
    restored = er.async_get(hass).async_get(snapshot_eid)
    assert restored is not None, f"the renamed record was deleted instead of moved back: {renamed}"
    assert restored.id == registry_id  # the same registry record: history and customisations survive
    assert restored.platform == LEGACY_DOMAIN
    assert restored.config_entry_id == LEGACY_ID
    assert er.async_get(hass).async_get(renamed) is None  # the id the owner picked gave way to the snapshot's
    await _assert_restored(hass, snapshot)
    await flush_registry_cleanup(hass)


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_rollback_refuses_when_the_snapshot_entity_id_is_taken_by_now(  # noqa: PLR0913 - the fixture set of one boot test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
) -> None:
    """A renamed record whose snapshot id is taken by now: the rollback refuses instead of deleting or doubling.

    Restoring the snapshot's entity id collides with whatever stands there
    (here: a fresh record of this integration that took the freed id). The
    rollback raises :class:`RollbackError` naming the id and stops - the
    record keeps its renamed id under this entry, and step 6 never runs, so
    nothing is deleted and nothing is silently ``_2``-duplicated (WP-C.4
    review r2, finding H1: *"If the old id is taken, raise ``RollbackError``
    naming it. Do not fall through to step 6."*).
    """
    entry, snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    registry = er.async_get(hass)
    snapshot_eid = _renamed_target(snapshot, registry, entry.entry_id)
    assert snapshot_eid
    renamed = f"{snapshot_eid.split('.', 1)[0]}.owner_renamed_after_takeover"
    registry.async_update_entity(snapshot_eid, new_entity_id=renamed)
    taken = er.async_get(hass).async_get_or_create(
        snapshot_eid.split(".", 1)[0],
        DOMAIN,
        "504F94000001-id-taken-by-a-fresh-record",
        config_entry=entry,
        suggested_object_id=snapshot_eid.split(".", 1)[1],
    )
    assert taken.entity_id == snapshot_eid  # the fresh record holds the id the snapshot wants back

    result = await _drive_rollback(hass, hass_client, entry)
    await hass.async_block_till_done()

    assert result["type"] == "abort"
    assert result["reason"] == "rollback_failed"
    assert hass.config_entries.async_get_entry(entry.entry_id) is not None  # step 6 never ran
    legacy = hass.config_entries.async_get_entry(LEGACY_ID)
    assert legacy is not None
    assert legacy.disabled_by is not None  # step 5 never ran either
    assert er.async_get(hass).async_get(renamed) is not None  # the renamed record was not deleted
    await flush_registry_cleanup(hass)


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_rollback_that_stopped_part_way_is_retried_through_the_card(  # noqa: PLR0913 - the fixture set of one boot test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """M2: a rollback that fails after the phase write is retried, not refused (finding M2).

    The phase ``rollback`` is the rollback's first write, so any stop after it
    leaves the entry marked; the fix flow accepts that phase - the standing
    card opens again, Submit again finishes the remaining steps, and every
    step reads current state, so the records already back are not doubled.
    """
    entry, snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    real_set_disabled_by = hass.config_entries.async_set_disabled_by
    failures = {"n": 0}

    _refused = "the legacy entry refused to load once"  # what a power cut at step 5 looks like

    async def flaky(entry_id: str, disabled_by: ConfigEntryDisabler | None) -> bool:
        if entry_id == LEGACY_ID and disabled_by is None and failures["n"] == 0:
            failures["n"] += 1
            raise RuntimeError(_refused)
        return await real_set_disabled_by(entry_id, disabled_by)

    monkeypatch.setattr(hass.config_entries, "async_set_disabled_by", flaky)
    with pytest.raises(RuntimeError, match=_refused):
        await async_rollback(hass, entry, snapshot)
    await hass.async_block_till_done()
    monkeypatch.undo()

    assert entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_ROLLBACK  # marked before step 2
    assert (DOMAIN, issue_id(ISSUE_KEY_ROLLBACK, entry.entry_id)) in ir.async_get(hass).issues  # card stands

    result = await _drive_rollback(hass, hass_client, entry)  # the card opens again: rollback phase is accepted
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    legacy = hass.config_entries.async_get_entry(LEGACY_ID)
    assert legacy is not None
    assert legacy.state is ConfigEntryState.LOADED
    assert hass.config_entries.async_get_entry(entry.entry_id) is None
    await _assert_restored(hass, snapshot)  # the records already back were picked up, not doubled
    await flush_registry_cleanup(hass)


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_stopped_rollback_continues_forward_when_the_owner_re_enables_the_entry(  # noqa: PLR0913 - the fixture set of one boot test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """M3: power cut mid-rollback, owner re-enables the new entry: no stranded records, no ``_2`` duplicates.

    The stop lands after the entities moved back and before the devices did.
    Because the phase was written before step 2, the setup of a re-enabled
    entry re-adopts forward (R8 §2.3 "Idempotency": each step reads the
    current registry) instead of letting the platforms build fresh ``_2``
    records beside the ones under the legacy entry (finding M3, probe P5:
    11 stranded, 9 ``_2``). The takeover ends ``done`` again and the rollback
    card - reachable through the setup refresh - still offers the way back.
    """
    entry, snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    before = {item.entity_id for item in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)}

    _cut = "power cut between the entity moves and the device moves"

    def _boom(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError(_cut)

    monkeypatch.setattr("custom_components.loxone_miniserver.compat.takeover.rollback._move_device_back", _boom)
    with pytest.raises(RuntimeError, match=_cut):
        await async_rollback(hass, entry, snapshot)
    await hass.async_block_till_done()
    monkeypatch.undo()

    assert entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_ROLLBACK
    assert hass.config_entries.async_get_entry(LEGACY_ID) is not None  # the stop never touched its disabled state

    await hass.config_entries.async_set_disabled_by(entry.entry_id, None)  # the owner re-enables it
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED  # setup ran and re-adopted forward
    registry = er.async_get(hass)
    under_new = {item.entity_id for item in er.async_entries_for_config_entry(registry, entry.entry_id)}
    assert (
        under_new == before
    )  # nothing stranded under the legacy entry, and no fresh ids either: the set is byte for byte what it was
    assert not list(er.async_entries_for_config_entry(registry, LEGACY_ID))
    assert entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_DONE  # done again, through the report
    assert (DOMAIN, issue_id(ISSUE_KEY_ROLLBACK, entry.entry_id)) in ir.async_get(hass).issues  # card rewritten
    await flush_registry_cleanup(hass)


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_merged_takeover_rollback_keeps_the_entry_that_predates_it(  # noqa: PLR0913 - the fixture set of one two-entry boot test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """Owner decision Q4: a takeover merged onto the owner's own entry leaves that entry standing after the rollback.

    The entry existed before the takeover - the merge only wrote its record -
    so removing it in step 6 would delete something the takeover never
    created. The rollback moves the records back under the legacy entry,
    clears the now anchorless takeover record, re-enables the entry (step 2
    had disabled it) and retires both cards through the refresh; the legacy
    entry loads again with its snapshot records.
    """
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry(LEGACY_ID)
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    own = loxone_entry_factory(loxone_harness)  # the owner's own entry on the same Miniserver
    await setup_integration(hass, own)

    result = await to_select(hass, LEGACY_ID)
    assert result["step_id"] == "takeover_merge"
    result = await configure(hass, result["flow_id"], {})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "takeover_merged"
    await hass.async_block_till_done()
    assert _takeover_data(own)[TAKEOVER_KEY_MERGED_ENTRY] == "true"  # the record knows the entry predates it
    # Q2 consequence on the merged house: its review lists the merge collisions as long as the legacy entry
    # stands, so it never closes and the finish card never stands either - the rollback works regardless.
    snapshot = await async_load_snapshot(hass, LEGACY_ID)
    assert (DOMAIN, issue_id(ISSUE_KEY_FINISH, own.entry_id)) not in ir.async_get(hass).issues
    assert snapshot is not None

    final = await _drive_rollback(hass, hass_client, own)

    assert final["type"] == "create_entry"
    await hass.async_block_till_done()
    kept = hass.config_entries.async_get_entry(own.entry_id)
    assert kept is not None  # the entry that predates the takeover stays
    assert TAKEOVER_DATA_KEY not in kept.data  # with no anchor left on it
    assert kept.state is ConfigEntryState.LOADED  # re-enabled: it was enabled before the takeover
    legacy_after = hass.config_entries.async_get_entry(LEGACY_ID)
    assert legacy_after is not None
    assert legacy_after.state is ConfigEntryState.LOADED  # the legacy domain serves its records again
    await _assert_restored(hass, snapshot)
    issues = ir.async_get(hass).issues
    assert (DOMAIN, issue_id(ISSUE_KEY_ROLLBACK, own.entry_id)) not in issues
    assert (DOMAIN, issue_id(ISSUE_KEY_FINISH, own.entry_id)) not in issues  # the refresh, not an entry removal
    assert (DOMAIN, issue_id(ISSUE_KEY_REVIEW, own.entry_id)) not in issues  # review r2 N1: C.5's card goes too
    assert not takeover_review_open(hass, kept)  # so K-17's cleanup gate is open on the entry that stays
    assert await async_load_snapshot(hass, LEGACY_ID) is not None  # the snapshot survives: audit trail
    await flush_registry_cleanup(hass)


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_re_enabling_the_entry_after_a_stop_at_step_five_finishes_the_rollback(  # noqa: PLR0913 - the fixture set of one boot test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """N2 (probe P12, cut c5): the restart landed between step 5 and the removal, and the owner enables the entry.

    The legacy entry is loaded and serves everything; the takeover's own
    entry sits disabled with no card - the rollback card is non-persistent
    and a disabled entry never sets up. Enabling it used to raise
    ``takeover_blocked`` and push the takeover forward past a serving old
    entry; it now finishes step 6, because step 5 is the only thing that
    leaves the legacy entry enabled.
    """
    entry, snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    real_remove = hass.config_entries.async_remove

    async def cut(entry_id: str) -> dict[str, Any]:
        if entry_id == entry.entry_id:
            return {"require_restart": False}  # the power cut eats step 6
        return await real_remove(entry_id)

    monkeypatch.setattr(hass.config_entries, "async_remove", cut)
    await async_rollback(hass, entry, snapshot)
    monkeypatch.undo()
    await hass.async_block_till_done()

    assert hass.config_entries.async_get_entry(entry.entry_id) is not None  # the entry survived the cut
    assert entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_ROLLBACK
    legacy = hass.config_entries.async_get_entry(LEGACY_ID)
    assert legacy is not None
    assert legacy.state is ConfigEntryState.LOADED  # step 5 ran: the old entry serves again

    await hass.config_entries.async_set_disabled_by(entry.entry_id, None)  # the owner's only way back
    await hass.async_block_till_done()

    assert hass.config_entries.async_get_entry(entry.entry_id) is None  # step 6 finished
    assert (DOMAIN, f"takeover_blocked_{entry.entry_id}") not in ir.async_get(hass).issues
    assert legacy.state is ConfigEntryState.LOADED  # and it keeps serving
    await _assert_restored(hass, snapshot)
    # finding N2's text half: the rollback wordings name this recovery (pinned
    # straight from the fragment, like the review texts are pinned elsewhere)
    rollback_failed = json.loads((REPO_STRINGS / "c4_finish.json").read_text())["issues"]["takeover_rollback"][
        "fix_flow"
    ]["abort"]["rollback_failed"]
    assert "restarted during the rollback, enable this entry again" in rollback_failed
    await flush_registry_cleanup(hass)
    await flush_registry_cleanup(hass)  # the recovery removal arms the cleanup debouncer after the cut's


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_re_enabling_the_entry_without_the_snapshot_stays_blocked(  # noqa: PLR0913 - the fixture set of one boot test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """H1's no-snapshot arm (review r2, finding L1): a missing snapshot vouches for nothing.

    The N2 cut above, except the pre-takeover snapshot document no longer
    answers when the owner enables the entry. Only the snapshot can vouch
    that the moves back ran to the end, so the gate must answer *False*
    without it: the entry keeps its ``takeover_blocked`` and its rollback
    anchor instead of having step 6 finished on an unvouched entry.
    """
    entry, snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    real_remove = hass.config_entries.async_remove

    async def cut(entry_id: str) -> dict[str, Any]:
        if entry_id == entry.entry_id:
            return {"require_restart": False}  # the power cut eats step 6
        return await real_remove(entry_id)

    monkeypatch.setattr(hass.config_entries, "async_remove", cut)
    await async_rollback(hass, entry, snapshot)
    monkeypatch.undo()
    await hass.async_block_till_done()
    assert entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_ROLLBACK

    await Store(hass=hass, version=SNAPSHOT_VERSION, key=snapshot_key(LEGACY_ID)).async_remove()
    assert await async_load_snapshot(hass, LEGACY_ID) is None  # the premise: nothing vouches the moves

    await hass.config_entries.async_set_disabled_by(entry.entry_id, None)  # the owner enables it
    await hass.async_block_till_done()

    assert hass.config_entries.async_get_entry(entry.entry_id) is not None  # nothing removed
    assert entry.state is ConfigEntryState.SETUP_ERROR  # takeover_blocked: no snapshot, no vouch
    assert (DOMAIN, f"takeover_blocked_{entry.entry_id}") in ir.async_get(hass).issues
    assert entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_ROLLBACK  # the anchor stands
    legacy = hass.config_entries.async_get_entry(LEGACY_ID)
    assert legacy is not None
    assert legacy.state is ConfigEntryState.LOADED  # the old entry keeps serving
    await _assert_restored(hass, snapshot)  # nothing was deleted on the unvouched way through
    await flush_registry_cleanup(hass)


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_foreign_domain_record_sharing_a_snapshot_unique_id_does_not_hold_the_gate(  # noqa: PLR0913 - the fixture set of one two-entry boot test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """H1's gate compares the domain too (review r2, finding L3).

    A merged rollback stopped before its step-6 record clear, plus one
    record the kept entry legitimately keeps: another domain carrying a
    legacy unique id - the domain-change shape of ``storage-layout.md``
    §3a, e.g. the ``text`` an old ``TextInput`` sensor is served as. It is
    not a snapshot record, so it must not hold the gate shut for ever:
    enabling the kept entry ends the rollback cleanup. On the domain-blind
    match the predicate stays False and the entry blocks instead.
    """
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry(LEGACY_ID)
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    own = loxone_entry_factory(loxone_harness)  # the owner's own entry on the same Miniserver
    await setup_integration(hass, own)
    result = await to_select(hass, LEGACY_ID)
    result = await configure(hass, result["flow_id"], {})
    assert result["reason"] == "takeover_merged"
    await hass.async_block_till_done()
    snapshot = await async_load_snapshot(hass, LEGACY_ID)
    assert snapshot is not None

    real_update = hass.config_entries.async_update_entry
    ate = {"n": 0}
    _cut_reason = "the power cut ate step 6"

    def cut(*args: Any, **kwargs: Any) -> bool:
        data = kwargs.get("data")
        if isinstance(data, dict) and TAKEOVER_DATA_KEY not in data and ate["n"] == 0:
            # only the merged branch's record clear - _set_phase's writes carry the record
            ate["n"] += 1
            raise RuntimeError(_cut_reason)
        return real_update(*args, **kwargs)

    monkeypatch.setattr(hass.config_entries, "async_update_entry", cut)
    with pytest.raises(RuntimeError, match=_cut_reason):
        await async_rollback(hass, own, snapshot)
    monkeypatch.undo()
    await hass.async_block_till_done()

    foreign = next(
        stored
        for stored in snapshot[SNAPSHOT_KEY_ENTITIES]
        if isinstance(stored.get("unique_id"), str) and str(stored.get("entity_id", "")).split(".", 1)[0] != "text"
    )
    er.async_get(hass).async_get_or_create(
        "text",
        DOMAIN,
        str(foreign["unique_id"]),
        config_entry=own,
        suggested_object_id="probe foreign record",
    )  # the §3a domain-change shape: this entry's record, the snapshot's unique id

    await hass.config_entries.async_set_disabled_by(own.entry_id, None)  # the owner's only way back
    await hass.async_block_till_done()

    kept = hass.config_entries.async_get_entry(own.entry_id)
    assert kept is not None
    assert kept.state is ConfigEntryState.LOADED  # the gate did not hold: the cleanup ran
    assert TAKEOVER_DATA_KEY not in kept.data  # the record cleared despite the foreign-domain match
    assert (DOMAIN, f"takeover_blocked_{own.entry_id}") not in ir.async_get(hass).issues
    legacy_after = hass.config_entries.async_get_entry(LEGACY_ID)
    assert legacy_after is not None
    assert legacy_after.state is ConfigEntryState.LOADED
    await _assert_restored(hass, snapshot)
    await flush_registry_cleanup(hass)


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_re_enabling_a_merged_entry_after_a_stop_finishes_its_rollback_cleanup(  # noqa: PLR0913 - the fixture set of one two-entry boot test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """N2 on the merged house (Q4): re-enabling the kept entry finishes its step 6 instead of blocking.

    The stop lands before the merged branch cleared the record. Enabling the
    entry again must end the rollback - record cleared, review card gone,
    entry continues plain - not answer ``takeover_blocked`` while the legacy
    entry serves the Miniserver.
    """
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry(LEGACY_ID)
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    own = loxone_entry_factory(loxone_harness)  # the owner's own entry on the same Miniserver
    await setup_integration(hass, own)
    result = await to_select(hass, LEGACY_ID)
    assert result["step_id"] == "takeover_merge"
    result = await configure(hass, result["flow_id"], {})
    assert result["reason"] == "takeover_merged"
    await hass.async_block_till_done()
    snapshot = await async_load_snapshot(hass, LEGACY_ID)
    assert snapshot is not None

    real_update = hass.config_entries.async_update_entry
    ate = {"n": 0}
    _cut_reason = "the power cut ate step 6"

    def cut(*args: Any, **kwargs: Any) -> bool:
        data = kwargs.get("data")
        if isinstance(data, dict) and TAKEOVER_DATA_KEY not in data and ate["n"] == 0:
            # only the merged branch's record clear - _set_phase's writes carry the record
            ate["n"] += 1
            raise RuntimeError(_cut_reason)
        return real_update(*args, **kwargs)

    monkeypatch.setattr(hass.config_entries, "async_update_entry", cut)
    with pytest.raises(RuntimeError, match=_cut_reason):
        await async_rollback(hass, own, snapshot)
    monkeypatch.undo()
    await hass.async_block_till_done()

    kept = hass.config_entries.async_get_entry(own.entry_id)
    assert kept is not None
    assert kept.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_ROLLBACK  # nothing cleared yet
    assert kept.disabled_by is ConfigEntryDisabler.USER

    await hass.config_entries.async_set_disabled_by(own.entry_id, None)  # the owner's only way back
    await hass.async_block_till_done()

    kept = hass.config_entries.async_get_entry(own.entry_id)
    assert kept is not None
    assert kept.state is ConfigEntryState.LOADED  # continues as a plain entry, as a finished merged rollback leaves it
    assert TAKEOVER_DATA_KEY not in kept.data  # step 6's cleanup finished
    issues = ir.async_get(hass).issues
    assert (DOMAIN, issue_id(ISSUE_KEY_REVIEW, own.entry_id)) not in issues  # the review card goes with the record
    assert (DOMAIN, f"takeover_blocked_{own.entry_id}") not in issues
    legacy_after = hass.config_entries.async_get_entry(LEGACY_ID)
    assert legacy_after is not None
    assert legacy_after.state is ConfigEntryState.LOADED  # the old entry keeps serving
    await _assert_restored(hass, snapshot)
    await flush_registry_cleanup(hass)


#: P17's cut points: the rollback stopped **before** the moves ran to the end,
#: so records still sit under the takeover's own entry when the owner finds
#: two disabled entries and no card - and enables the old one first (WP-C.4b
#: review r1, finding H1).
P17_CUTS = ("after_step_two", "mid_entities", "after_entities")


@pytest.mark.parametrize("cut", P17_CUTS)
@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_cut_rollback_never_deletes_the_records_still_under_the_entry(  # noqa: PLR0913 - the fixture set of one boot test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
    monkeypatch: pytest.MonkeyPatch,
    cut: str,
) -> None:
    """H1 (probe P17): legacy enabled by hand, then this one: nothing is deleted, the entry stays.

    An enabled legacy entry does **not** prove step 5 ran - that is the false
    inference this test kills. On the defect the recovery removed the entry
    with every snapshot record still under it (11/11 deleted at the step-2
    cut, the hub device gone after the entity moves); here setup answers
    ``takeover_blocked`` and touches nothing, and the owner's way through is
    to disable the old entry and enable this one again.
    """
    entry, snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    cut_reason = f"power cut {cut}"

    def _boom(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError(cut_reason)

    moved = {"n": 0}

    def _half(_ent_reg: Any, stored: Any, *_args: Any, **_kwargs: Any) -> None:
        if moved["n"] >= 3:
            raise RuntimeError(cut_reason)
        moved["n"] += 1
        _move_entity_back(_ent_reg, stored, *_args, **_kwargs)

    target, handler = {
        "after_step_two": ("_move_entity_back", _boom),
        "mid_entities": ("_move_entity_back", _half),
        "after_entities": ("_move_device_back", _boom),
    }[cut]
    monkeypatch.setattr(f"custom_components.loxone_miniserver.compat.takeover.rollback.{target}", handler)
    with pytest.raises(RuntimeError, match=cut_reason):
        await async_rollback(hass, entry, snapshot)
    monkeypatch.undo()
    await hass.async_block_till_done()

    legacy = hass.config_entries.async_get_entry(LEGACY_ID)
    assert legacy is not None
    assert legacy.disabled_by is not None  # step 5 never ran; the enable below is the owner's hand

    # the owner's natural move back to the old integration, then the entry that was rolling back
    await hass.config_entries.async_set_disabled_by(LEGACY_ID, None)
    await hass.async_block_till_done()
    await hass.config_entries.async_set_disabled_by(entry.entry_id, None)
    await hass.async_block_till_done()

    assert hass.config_entries.async_get_entry(entry.entry_id) is not None  # nothing removed
    assert entry.state is ConfigEntryState.SETUP_ERROR  # takeover_blocked, as on main
    assert (DOMAIN, f"takeover_blocked_{entry.entry_id}") in ir.async_get(hass).issues
    # every snapshot record is alive: none deleted, none parked in core's deleted list
    registry = er.async_get(hass)
    alive = {item.entity_id for item in registry.entities.values()}
    deleted = {item.entity_id for item in registry.deleted_entities.values()}
    for stored in snapshot[SNAPSHOT_KEY_ENTITIES]:
        entity_id = stored["entity_id"]
        assert isinstance(entity_id, str)
        assert entity_id in alive, entity_id
        assert entity_id not in deleted, entity_id
    dev_reg = dr.async_get(hass)
    for stored in snapshot[SNAPSHOT_KEY_DEVICES]:
        device_id = stored["id"]
        assert isinstance(device_id, str)
        assert dev_reg.async_get(device_id) is not None, device_id
    # the rollback keeps its anchor: phase rollback, resumable once the old entry is off again
    assert entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_ROLLBACK

    # the documented way through: old entry off, this one on -> forward recovery (finding M3)
    await hass.config_entries.async_set_disabled_by(LEGACY_ID, ConfigEntryDisabler.USER)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_reload(entry.entry_id)  # the Retry the blocked card points to
    await hass.async_block_till_done()
    recovered = hass.config_entries.async_get_entry(entry.entry_id)
    assert recovered is not None
    assert recovered.state is ConfigEntryState.LOADED  # forward, nothing lost
    assert (DOMAIN, issue_id(ISSUE_KEY_ROLLBACK, entry.entry_id)) in ir.async_get(hass).issues
    await flush_registry_cleanup(hass)


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_cut_merged_rollback_keeps_its_record_while_records_stay_under_the_entry(  # noqa: PLR0913 - the fixture set of one two-entry boot test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """H1 merged twin (probe P18): the record clear is gated the same way as the plain removal.

    Cut in step 3, the owner enables the legacy entry and then the kept one.
    On the defect the merged branch cleared the takeover record while every
    record still sat under the entry - the rollback anchor, review card and
    snapshot reference gone, both integrations serving one Miniserver, the
    rollback no longer retryable. Here setup blocks instead and the anchor
    stands.
    """
    await boot(legacy_storage)
    legacy = hass.config_entries.async_get_entry(LEGACY_ID)
    assert legacy is not None
    retarget(hass, legacy, loxone_harness)
    own = loxone_entry_factory(loxone_harness)  # the owner's own entry on the same Miniserver
    await setup_integration(hass, own)
    result = await to_select(hass, LEGACY_ID)
    result = await configure(hass, result["flow_id"], {})
    assert result["reason"] == "takeover_merged"
    await hass.async_block_till_done()
    snapshot = await async_load_snapshot(hass, LEGACY_ID)
    assert snapshot is not None

    cut_reason = "power cut before the merged clear"

    def _boom(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError(cut_reason)

    monkeypatch.setattr("custom_components.loxone_miniserver.compat.takeover.rollback._move_entity_back", _boom)
    with pytest.raises(RuntimeError, match=cut_reason):
        await async_rollback(hass, own, snapshot)
    monkeypatch.undo()
    await hass.async_block_till_done()

    await hass.config_entries.async_set_disabled_by(LEGACY_ID, None)
    await hass.async_block_till_done()
    await hass.config_entries.async_set_disabled_by(own.entry_id, None)
    await hass.async_block_till_done()

    kept = hass.config_entries.async_get_entry(own.entry_id)
    assert kept is not None
    assert kept.state is ConfigEntryState.SETUP_ERROR  # blocked, not "finished"
    assert (DOMAIN, f"takeover_blocked_{own.entry_id}") in ir.async_get(hass).issues
    record = kept.data[TAKEOVER_DATA_KEY]  # the anchor survives: without it the rollback is unretryable
    assert record[TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_ROLLBACK
    assert record.get(TAKEOVER_KEY_MERGED_ENTRY) == "true"
    registry = er.async_get(hass)
    assert any(
        item.id in {stored["id"] for stored in snapshot[SNAPSHOT_KEY_ENTITIES]}
        for item in er.async_entries_for_config_entry(registry, own.entry_id)
    )  # the snapshot records the rollback had not moved yet are still under the kept entry
    # C.5's review card survives too: no finish deleted it for a rollback that did not finish
    assert (DOMAIN, issue_id(ISSUE_KEY_REVIEW, own.entry_id)) in ir.async_get(hass).issues
    await flush_registry_cleanup(hass)


def test_the_rollback_abort_sends_the_owner_to_this_entry_not_the_old_one() -> None:
    """H1's wording half: the restart hint may never invite enabling the old entry (pinned from source)."""
    abort = json.loads((REPO_STRINGS / "c4_finish.json").read_text())["issues"]["takeover_rollback"]["fix_flow"][
        "abort"
    ]["rollback_failed"]
    assert "enable this entry again, not the old one" in abort


def test_the_rollback_card_itself_carries_the_restart_recovery() -> None:
    """M1: the restart recovery must sit in the text read before the rollback runs.

    An owner whose rollback died in a restart reaches the flow's aborts
    never; the body they read before choosing Submit carries the recovery
    (WP-C.4b review r1, finding M1). WP-CI.3 removed the issue's top-level
    ``description`` - the hassfest issues schema excludes it beside
    ``fix_flow``, and the repairs frontend shows the fix-flow step body for
    a fixable issue anyway - and that whole sentence moved verbatim into the
    confirm step's ``description``, the text of that body in every language.
    Pinned straight from the source fragment, one exact fragment per language.
    """
    tree = json.loads((REPO_STRINGS / "c4_finish.json").read_text())
    confirm = tree["issues"]["takeover_rollback"]["fix_flow"]["step"]["confirm"]["description"]
    assert "enable this entry again, never the old one" in confirm
    for lang, needle in (
        ("de", "aktiviere diesen Eintrag erneut"),
        ("nl", "schakel dit item opnieuw in"),
        ("cs", "povolte znovu tuto položku"),
    ):
        other = json.loads((REPO_STRINGS.parent / lang / "c4_finish.json").read_text())
        assert needle in other["issues"]["takeover_rollback"]["fix_flow"]["step"]["confirm"]["description"]


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_rollback_leaves_a_pre_disabled_legacy_entry_disabled(  # noqa: PLR0913 - the fixture set of one boot test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
) -> None:
    """Q4/L6: the takeover records how disabled the legacy entry was, and the rollback restores exactly that.

    An owner who had switched their old entry off themselves gets it back
    switched off - the rollback returns the pre-takeover state, it does not
    override the owner's choice - while everything else (records, entry
    removal) behaves as in the ordinary rollback.
    """
    await boot(legacy_storage)
    await hass.config_entries.async_set_disabled_by(LEGACY_ID, ConfigEntryDisabler.USER)
    entry = await _confirm_takeover(hass, loxone_harness, LEGACY_ID)
    assert _takeover_data(entry)[TAKEOVER_KEY_LEGACY_DISABLED_BY] == "user"  # what the flow found, recorded
    await _load(hass, entry)
    snapshot = await async_load_snapshot(hass, LEGACY_ID)
    assert snapshot is not None

    final = await _drive_rollback(hass, hass_client, entry)

    assert final["type"] == "create_entry"
    await hass.async_block_till_done()
    legacy = hass.config_entries.async_get_entry(LEGACY_ID)
    assert legacy is not None
    assert legacy.disabled_by is ConfigEntryDisabler.USER  # not switched on against the owner's choice
    assert legacy.state is ConfigEntryState.NOT_LOADED
    assert hass.config_entries.async_get_entry(entry.entry_id) is None  # the takeover's own entry still goes
    await _assert_restored(hass, snapshot, legacy_disabled=True)
    await flush_registry_cleanup(hass)


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_rollback_flow_refuses_when_the_snapshot_is_gone(  # noqa: PLR0913 - the fixture set of one boot test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
) -> None:
    """No snapshot, no rollback: the flow refuses before it touches a single record.

    The refusal is at the flow's *start*: the ``confirm`` step lists the
    counts the snapshot restores, and without the snapshot there are no
    counts to show, so the card aborts with ``snapshot_missing`` instead of
    offering a blind confirm.
    """
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    await Store(hass=hass, version=SNAPSHOT_VERSION, key=snapshot_key(LEGACY_ID)).async_remove()

    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    result = await start_repair_fix_flow(client, DOMAIN, issue_id(ISSUE_KEY_ROLLBACK, entry.entry_id))

    assert result["type"] == "abort"
    assert result["reason"] == "snapshot_missing"
    assert hass.config_entries.async_get_entry(entry.entry_id) is not None  # nothing moved
    legacy = hass.config_entries.async_get_entry(LEGACY_ID)
    assert legacy is not None
    assert legacy.disabled_by is not None  # still disabled: nothing moved


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_rollback_raises_when_the_legacy_entry_is_gone(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
) -> None:
    """After the legacy entry is removed there is no rollback - the HA backup is the way back (R6 §6.5)."""
    entry, snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    await hass.config_entries.async_remove(LEGACY_ID)
    await flush_registry_cleanup(hass)

    with pytest.raises(RollbackError, match="only available while it does"):
        await async_rollback(hass, entry, snapshot)

    assert hass.config_entries.async_get_entry(entry.entry_id) is not None  # refused, nothing touched


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_no_rollback_card_without_the_legacy_code(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The probe decides: no installed ``loxone`` code means no card, because a rollback would strand the registries.

    No ``legacy_code`` fixture here - the domain has no integration at all,
    which is exactly the uninstall-already case the finish flow addresses.
    """
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    await _close_review(hass, hass_client, entry)  # Q2: the finish card stands once the review is closed

    issues = ir.async_get(hass).issues
    assert (DOMAIN, issue_id(ISSUE_KEY_ROLLBACK, entry.entry_id)) not in issues
    assert (DOMAIN, issue_id(ISSUE_KEY_FINISH, entry.entry_id)) in issues  # finish is available regardless


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_rollback_by_hand_is_refused_once_the_legacy_code_is_gone(  # noqa: PLR0913 - the fixture set of one booted-house test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Card written, code uninstalled since: the flow refuses, it does not trust its own card.

    Deleting the card is the refresh's job; the owner can still race it —
    repair open in one tab, uninstall in the other — and a rollback run now
    would strand the registries under a domain nothing serves.
    """
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    assert (DOMAIN, issue_id(ISSUE_KEY_ROLLBACK, entry.entry_id)) in ir.async_get(hass).issues
    assert await async_setup_component(hass, "repairs", {})  # before the patch: setting things up needs the loader
    client = await hass_client()

    async def _gone(*_args: Any, **_kwargs: Any) -> None:
        raise IntegrationNotFound(LEGACY_DOMAIN)

    monkeypatch.setattr("homeassistant.loader.async_get_integration", _gone)
    result = await start_repair_fix_flow(client, DOMAIN, issue_id(ISSUE_KEY_ROLLBACK, entry.entry_id))

    assert result["type"] == "abort"
    assert result["reason"] == "legacy_code_missing"
    assert entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_DONE  # nothing moved


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_an_unanswerable_probe_keeps_the_standing_card(  # noqa: PLR0913 - the fixture set of one boot test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A probe that cannot answer is "unknown", not "not installed": the card stays rather than flicker away.

    A custom install the loader chokes on (a broken manifest, not the clean
    ``IntegrationNotFound``) must not delete the owner's way back.
    """
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    assert (DOMAIN, issue_id(ISSUE_KEY_ROLLBACK, entry.entry_id)) in ir.async_get(hass).issues

    _break = "loader choked on a manifest"

    async def _boom(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError(_break)

    monkeypatch.setattr("custom_components.loxone_miniserver.compat.takeover.issues.async_get_integration", _boom)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert (DOMAIN, issue_id(ISSUE_KEY_ROLLBACK, entry.entry_id)) in ir.async_get(hass).issues


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_clean_probe_answer_deletes_the_standing_card(  # noqa: PLR0913 - the fixture set of one boot test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The other probe answer: the code is verifiably gone (``IntegrationNotFound``), so the refresh deletes the card.

    The card stands before the refresh because the installed code answers;
    it is deleted, not recreated, when the very next refresh can name the
    absence - no delete loop anywhere (``services-and-events.md`` §4).
    """
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    await _close_review(hass, hass_client, entry)  # Q2: finish stands next to the rollback card from here
    await async_refresh_takeover_issues(hass, entry)  # control: the card stands while the code answers
    assert (DOMAIN, issue_id(ISSUE_KEY_ROLLBACK, entry.entry_id)) in ir.async_get(hass).issues

    async def _not_found(_hass: HomeAssistant, domain: str) -> None:
        raise IntegrationNotFound(domain)

    monkeypatch.setattr("custom_components.loxone_miniserver.compat.takeover.issues.async_get_integration", _not_found)
    await async_refresh_takeover_issues(hass, entry)

    assert (DOMAIN, issue_id(ISSUE_KEY_ROLLBACK, entry.entry_id)) not in ir.async_get(hass).issues
    assert (DOMAIN, issue_id(ISSUE_KEY_FINISH, entry.entry_id)) in ir.async_get(hass).issues  # the other stays


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_cards_of_two_entries_are_independent(  # noqa: PLR0913 - the fixture set of one boot test
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_client: Any,
    legacy_storage: dict[str, Any],
    legacy_code: None,
    loxone_harness: MiniserverHarness,
) -> None:
    """Entry-scoped ids and ``config_entry_id=`` binding (``services-and-events.md`` §4): two houses, two sets of cards.

    The second entry is assembled as a ``done`` takeover record against a
    second disabled legacy entry; the refresh of one entry can never delete
    the other entry's cards, and removing the second legacy entry retires
    only the second set.
    """
    entry, _snapshot = await _takeover_done(hass, boot, legacy_storage, loxone_harness)
    await _close_review(hass, hass_client, entry)  # Q2: the first entry's finish card only stands after its review
    legacy_two = MockConfigEntry(
        domain=LEGACY_DOMAIN,
        title="second",
        data={},
        unique_id="504F94000002",
        disabled_by=ConfigEntryDisabler.USER,
    )
    legacy_two.add_to_hass(hass)
    entry_two = MockConfigEntry(
        domain=DOMAIN,
        title="second miniserver",
        data={
            "host": "second.invalid",
            TAKEOVER_DATA_KEY: {
                TAKEOVER_KEY_PHASE: TAKEOVER_PHASE_DONE,
                TAKEOVER_KEY_LEGACY_ENTRY_ID: legacy_two.entry_id,
            },
        },
        unique_id="504F94000002",
    )
    entry_two.add_to_hass(hass)

    await async_refresh_takeover_issues(hass, entry_two)  # what setup calls for this entry

    issues = ir.async_get(hass).issues
    assert (DOMAIN, issue_id(ISSUE_KEY_FINISH, entry_two.entry_id)) in issues
    assert (DOMAIN, issue_id(ISSUE_KEY_ROLLBACK, entry_two.entry_id)) in issues
    first = {
        (DOMAIN, issue_id(ISSUE_KEY_FINISH, entry.entry_id)),
        (DOMAIN, issue_id(ISSUE_KEY_ROLLBACK, entry.entry_id)),
    }
    assert first <= set(issues)  # the first entry's cards are untouched

    await hass.config_entries.async_remove(legacy_two.entry_id)
    await flush_registry_cleanup(hass)
    await async_refresh_takeover_issues(hass, entry_two)

    issues = ir.async_get(hass).issues
    assert (DOMAIN, issue_id(ISSUE_KEY_FINISH, entry_two.entry_id)) not in issues
    assert (DOMAIN, issue_id(ISSUE_KEY_ROLLBACK, entry_two.entry_id)) not in issues
    assert first <= set(issues)  # the first entry keeps its own cards
