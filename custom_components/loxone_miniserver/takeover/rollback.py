"""The rollback: restore the exact pre-takeover registries from the snapshot (WP-C.4).

Held separate from the repair fix flow for testability (card deliverable 2).
The six steps are R8 §2.5; the order inside the move is **entities before
devices**, the same correction the adoption runs under (owner decision
2026-11-20, skill ``takeover-migration`` hard rule 4, decision
``C.3-adoption-order-and-conflicts.md`` §1): core's device-update handler
removes every entity that still carries the device's **old** config entry
when a device moves [D core, ``helpers/entity_registry.py``,
``async_device_modified``, the ``"config_entry_id" in changes`` branch,
2026.11.0 ``:1904-1913``] — a device-first rollback would therefore delete
the very records it is restoring. R8 §2.5 predates that finding; the
non-vacuity run in the WP-C.4 report flips the two loops and names the tests
that fail.

1. Release the compatibility surface (C.6's service aliases and legacy event
   bridge) **before** anything else, and **again right before step 5**: the
   legacy integration registers its own services behind an
   ``if not hass.services.has_service(...)`` guard (R8 §2.5 step 1), so a
   lingering alias of ours would keep the old integration from ever
   registering its real handlers. Step 2's unload re-runs C.6's alias
   reassessment, and while another taken-over entry still wants the compat
   surface that reassessment **re-registers** what step 1 removed — so step 1
   alone is not enough once a second entry exists (WP-C.4 review r2, finding
   H2, probe P10). Both names belong to :mod:`.shims` (WP-C.6 owns that
   module); this module imports and calls them, never owns them.
2. ``async_set_disabled_by(new_id, USER)``: unloads the new entry; its
   records leave ``entity_sources``. Before it, the new entry's phase becomes
   the exact string ``"rollback"`` (:data:`.TAKEOVER_PHASE_ROLLBACK`) — the
   rollback's **first** write. The C.8 bridge only needs it before step 5
   (release 1.2.0 refuses to set up a legacy entry a taken-over
   ``loxone_miniserver`` entry points at unless that entry says ``rollback``,
   R8 §2.6 row 3 — keep the spelling, WP-C.8 matches it); writing it before
   step 2 also marks every stop after it: the fix flow accepts ``rollback``
   for a retry, and a setup of this entry in phase ``rollback`` (the owner
   re-enabled it after a power cut) re-adopts forward instead of stranding
   the records under the legacy entry — ``async_adopt_if_needed`` runs for
   every phase outside ``GATE_CLOSED_PHASES``, and R8 §2.3 "Idempotency"
   makes that forward re-adoption a no-op for whatever never moved
   (WP-C.4 review r2, finding M3). With the legacy entry enabled **and** the
   snapshot vouching every record back under it, that same setup finishes
   step 6 instead of pushing the takeover forward
   (:func:`async_finish_interrupted_rollback`, WP-C.4 review r2, finding N2).
   WP-C.4b review r1, finding H1 put a gate in front of that finish: the
   enabled old entry alone is **not** proof step 5 ran — after a cut at steps
   2 to 4 both entries stand disabled with no card, and enabling the old one
   first is the owner's natural move. Only
   :func:`async_rollback_moves_back_complete` vouches the moves ran to the end.
3. Entities back: each live record is resolved by the snapshot's registry
   ``id`` (fallback ``(domain, DOMAIN, unique_id)``), never by its
   ``entity_id`` — the owner may have renamed it since; the record moves with
   ``async_update_entity_platform(current_eid, "loxone",
   new_config_entry_id=old_id, new_unique_id=<snapshot uid> if it
   differs)`` (decision A keeps ids verbatim, so it never differs today),
   and a renamed record gets its snapshot entity id back (WP-C.4 review r2,
   finding H1).
4. Devices back: ``new_identifiers`` is the **snapshot's full identifier set
   restored verbatim** — every identifier including foreign ones, not just
   the re-``loxone``-namespaced value (``storage-layout.md`` §4) — plus the
   changed device and entity fields (area, ``name_by_user``, labels, …)
   restored from the snapshot, so the registries really are what they were.
5. ``async_set_disabled_by(old_id, None)``, awaited: the legacy entry loads
   and re-derives ``disabled_by``. When the takeover record names a
   ``legacy_disabled_by`` (the owner had disabled the legacy entry before the
   takeover — Q4/L6) that disabler is restored instead: the rollback gives
   back the pre-takeover state, including a deliberately switched-off entry,
   and "completed" then means *loaded, or disabled exactly as it was*. Before
   this call the **new** entry's phase
   becomes the exact string ``"rollback"`` (:data:`.TAKEOVER_PHASE_ROLLBACK`):
   the bridge release 1.2.0 refuses to set up a legacy entry a taken-over
   ``loxone_miniserver`` entry points at unless that entry says ``rollback``
   (R8 §2.6 row 3) — keep the spelling, WP-C.8 matches it.
6. ``async_remove(new_id)``: removes only what is new since the takeover.
   A **merged** takeover (record key ``merged_entry``: the record was written
   onto an entry the owner had set up *before* the takeover) does not remove
   that entry (owner decision Q4): the rollback has just moved the records
   back under the legacy entry, and the entry itself predates the takeover
   and stays. Its takeover record — the anchor it no longer needs — is
   cleared, it is re-enabled (step 2 disabled it) and
   :func:`.issues.async_refresh_takeover_issues` retires both cards, which
   no entry removal would do for an entry that stays.

Idempotent on retry (R8 §2.3 "Idempotency" applies to every step here): each
step is a function of the current registry and entry state — an already
released alias, an already disabled entry, an already moved-back record and
an already removed entry are all no-ops.

After the legacy entry has been removed there is no rollback: the HA backup
is the documented way back (R6 §6.5, R8 §2.5).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, cast

from custom_components.loxone_miniserver.const import DOMAIN
from custom_components.loxone_miniserver.exceptions import RollbackFinishingError
from homeassistant.config_entries import ConfigEntryDisabler
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.typing import UNDEFINED

if TYPE_CHECKING:
    from custom_components.loxone_miniserver.runtime import LoxoneConfigEntry

from . import (
    ISSUE_KEY_REVIEW,
    TAKEOVER_DATA_KEY,
    TAKEOVER_KEY_LEGACY_DISABLED_BY,
    TAKEOVER_KEY_LEGACY_ENTRY_ID,
    TAKEOVER_KEY_MERGED_ENTRY,
    TAKEOVER_KEY_PHASE,
    TAKEOVER_PHASE_ROLLBACK,
)
from .adopt import _issue_id, _set_phase, _takeover_record
from .issues import async_refresh_takeover_issues
from .legacy import LEGACY_DOMAIN
from .shims import async_remove_legacy_aliases, async_remove_legacy_event_bridge
from .store import SNAPSHOT_KEY_DEVICES, SNAPSHOT_KEY_ENTITIES, _fragment, async_load_snapshot

if TYPE_CHECKING:
    from collections.abc import Mapping

    from homeassistant.core import HomeAssistant

    from .store import Snapshot

_LOGGER = logging.getLogger(__name__)

#: Storage writes each device identifier as a ``[domain, value]`` pair.
_IDENTIFIER_PAIR_LEN = 2

#: Entity fields the rollback restores from the snapshot when the live record
#: differs: everything the move itself preserves (core ``attr.evolve``s the
#: record, [D core ``entity_registry`` ``async_update_entity_platform``) that
#: an owner or a platform re-registration could have changed since. Field
#: names are the registries' storage keys, which are also the update kwargs.
#:
#: Deliberately absent: ``object_id_base``, the entity-id stem core re-derives
#: every time a platform re-registers an existing record [D core,
#: ``entity_registry.py``, ``async_get_or_create`` passing ``object_id_base``
#: into ``_async_update_entity``, 2026.11.0 ``:1651`` and ``:1726``]. Once our
#: platform has set it during the takeover it belongs to core's derivation
#: again, the public ``async_update_entity`` (2026.11.0 ``:2246``) exposes no
#: way to clear it, and whichever platform registers next sets it from its
#: own registration - the snapshot's ``None`` is only what pre-1.20 storage
#: carried. Restoring it would mean the private ``_async_update_entity``, and
#: a custom integration does not reach into private core APIs.
_ENTITY_FIELDS: frozenset[str] = frozenset(
    {
        "aliases",
        "area_id",
        "capabilities",
        "categories",
        "device_class",
        "disabled_by",
        "entity_category",
        "has_entity_name",
        "hidden_by",
        "icon",
        "labels",
        "name",
        "original_device_class",
        "original_icon",
        "original_name",
        "supported_features",
        "translation_key",
        "unit_of_measurement",
    }
)

#: Device fields the rollback restores from the snapshot, same rule. The
#: legacy integration re-asserts ``name``/``manufacturer``/``model`` from its
#: own ``DeviceInfo`` when it loads; until it does, the snapshot's values are
#: what the owner sees, and the registry must equal the pre-takeover state.
_DEVICE_FIELDS: frozenset[str] = frozenset(
    {
        "area_id",
        "configuration_url",
        "connections",
        "disabled_by",
        "entry_type",
        "hw_version",
        "labels",
        "manufacturer",
        "model",
        "model_id",
        "name",
        "name_by_user",
        "serial_number",
        "sw_version",
        "via_device_id",
    }
)


class RollbackError(Exception):
    """The rollback stopped before it finished; the owner keeps both entries and may retry."""


def _pairs(value: Any) -> set[tuple[str, str]]:
    """Normalise a connections value (storage pair-list, live frozenset, or None) to a pair set."""
    if isinstance(value, (list, set, frozenset, tuple)):
        return {(str(pair[0]), str(pair[1])) for pair in value}
    return set()


def _diff(live: Mapping[str, Any], stored: Mapping[str, Any], fields: frozenset[str]) -> dict[str, Any] | None:
    """Return the fields from *fields* whose live value no longer matches *stored*, as update kwargs."""
    changes: dict[str, Any] = {}
    for field in fields:
        if field not in stored:
            continue
        wanted = stored[field]
        current = live.get(field)
        if field == "labels":  # the fragment lists what the live record holds as a set
            wanted = set(wanted) if isinstance(wanted, list) else wanted
            current = set(current) if isinstance(current, (list, set, frozenset)) else current
        if field == "connections":  # storage writes [[key, value], …]; update takes a set of pairs
            wanted = _pairs(wanted)
            current = _pairs(current)
        if wanted != current:
            changes[field] = wanted
    return changes or None


def _release_legacy_surface(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Remove C.6's aliases and this entry's legacy event bridge (steps 1 and 4a).

    The removal functions belong to :mod:`.shims` (WP-C.6 owns that file);
    this module only calls them. They are idempotent: names this module no
    longer holds (already released, or taken back by the legacy integration)
    stay where they are (R8 §2.5 step 1, WP-C.4 review §Merge: import them
    statically - a silent importlib fallback would hide a renamed API).
    """
    async_remove_legacy_event_bridge(hass, entry)
    async_remove_legacy_aliases(hass)


def _move_entity_back(
    ent_reg: er.EntityRegistry, stored: Mapping[str, object], entry: LoxoneConfigEntry, old_id: str
) -> None:
    """Move one snapshot entity record back under the legacy entry and restore its fields (steps 3+4).

    The live record is resolved by the snapshot's registry ``id`` — never by
    its ``entity_id``, which the owner can rename after the takeover (WP-C.4
    review r2, finding H1: an ``entity_id`` lookup misses a renamed record and
    step 6 then deletes it, history link and all), with a fallback to
    ``(domain, DOMAIN, unique_id)`` for the one record whose registry id
    changed (impossible through a move, cheap to cover). A record already
    under *old_id* (never moved, or an earlier retry did it) or gone (removed
    after the snapshot) is skipped. The unique id returns to the snapshot's
    value only when the live record differs — under decision A it never does
    (R8 §3, verbatim ids) — and the entity id returns from the snapshot when
    the owner renamed it: same registry record, same history, the id it had
    before the takeover. A snapshot id some other record took by now refuses
    the whole rollback rather than delete or ``_2``-duplicate either record.
    """
    registry_id = stored.get("id")
    current: er.RegistryEntry | None = None
    if isinstance(registry_id, str):
        current = next(
            (item for item in er.async_entries_for_config_entry(ent_reg, entry.entry_id) if item.id == registry_id),
            None,
        )
    snapshot_uid = stored.get("unique_id")
    uid = snapshot_uid if isinstance(snapshot_uid, str) else None
    snapshot_eid = stored.get("entity_id")
    if current is None and uid is not None and isinstance(snapshot_eid, str) and "." in snapshot_eid:
        holder_id = ent_reg.async_get_entity_id(snapshot_eid.split(".", 1)[0], DOMAIN, uid)
        holder = ent_reg.async_get(holder_id) if holder_id is not None else None
        current = holder if holder is not None and holder.config_entry_id == entry.entry_id else None
    if current is None:
        return
    if uid is not None and uid != current.unique_id:
        # core checks a platform move against the old platform only [D core,
        # entity_registry.py:2147-2155], so the free slot is pre-checked here.
        held = ent_reg.async_get_entity_id(current.domain, LEGACY_DOMAIN, uid)
        if held is not None and held != current.entity_id:
            msg = f"the legacy id {uid} is already held by {held}"
            raise RollbackError(msg)
    wanted_eid = snapshot_eid if isinstance(snapshot_eid, str) else None
    restored_eid: str | None = None
    if wanted_eid is not None and wanted_eid != current.entity_id:
        # The owner renamed the record: the snapshot's entity id must come
        # back, and it must be free (narrowed to str in this branch).
        blocker = ent_reg.async_get(wanted_eid)
        if blocker is not None:
            msg = (
                f"the entity id {wanted_eid} is taken by a record of this integration, "
                "so the entity cannot go back under its old id"
            )
            raise RollbackError(msg)
        restored_eid = wanted_eid
    new_unique_id = UNDEFINED if uid is None or uid == current.unique_id else uid
    ent_reg.async_update_entity_platform(
        current.entity_id, LEGACY_DOMAIN, new_config_entry_id=old_id, new_unique_id=new_unique_id
    )
    changes = _diff(_fragment(current), stored, _ENTITY_FIELDS) or {}
    if restored_eid is not None:
        changes["new_entity_id"] = restored_eid
    if changes:
        ent_reg.async_update_entity(current.entity_id, **changes)
    _restore_options(
        ent_reg, restored_eid if restored_eid is not None else current.entity_id, stored, _fragment(current)
    )


def _restore_options(
    ent_reg: er.EntityRegistry,
    entity_id: str,
    stored: Mapping[str, object],
    live: Mapping[str, object],
) -> None:
    """Bring the entity's options namespaces back to the snapshot's, one namespace at a time.

    ``async_update_entity`` takes no ``options`` kwarg; core owns options per
    namespace through ``async_update_entity_options`` [D core,
    ``entity_registry.py``, 2026.11.0]. The namespace of a platform that was
    re-registered during the takeover carries that platform's ``suggested_*``
    proposals: the snapshot's value replaces them wholesale, and a namespace
    the snapshot does not hold is dropped with ``None``.
    """
    raw_wanted = stored.get("options")
    raw_current = live.get("options")
    wanted = dict(raw_wanted) if isinstance(raw_wanted, dict) else {}
    current = dict(raw_current) if isinstance(raw_current, dict) else {}
    for namespace in set(wanted) | set(current):
        if wanted.get(namespace) != current.get(namespace):
            ent_reg.async_update_entity_options(entity_id, namespace, wanted.get(namespace))


def _move_device_back(
    dev_reg: dr.DeviceRegistry, stored: Mapping[str, object], entry: LoxoneConfigEntry, old_id: str
) -> None:
    """Move one snapshot device record back under the legacy entry and restore its fields (steps 3+4).

    ``new_identifiers`` is the snapshot's full set **verbatim** — including
    every foreign identifier (``storage-layout.md`` §4), not a rebuilt
    ``{(loxone, x)}``-only set, which would drop them.
    """
    device_id = stored.get("id")
    if not isinstance(device_id, str):
        return
    device = dev_reg.async_get(device_id)
    if device is None or device.config_entry_id != entry.entry_id:
        return
    identifiers = stored.get("identifiers")
    new_identifiers: set[tuple[str, str]] | None = None
    if isinstance(identifiers, list):
        # storage writes each identifier as a two-element [domain, value] pair
        new_identifiers = {
            (str(pair[0]), str(pair[1]))
            for pair in identifiers
            if isinstance(pair, (list, tuple)) and len(pair) == _IDENTIFIER_PAIR_LEN
        }
    changes = _diff(_fragment(cast("dr.DeviceEntry", device)), stored, _DEVICE_FIELDS) or {}
    if new_identifiers is not None:
        changes["new_identifiers"] = new_identifiers
    if "connections" in changes:  # the registry kwarg is new_connections (it replaces the set)
        changes["new_connections"] = changes.pop("connections")
    try:
        dev_reg.async_update_device(device_id, new_config_entry_id=old_id, **changes)
    except Exception as err:
        msg = f"device {device_id} could not move back: {err}"
        raise RollbackError(msg) from err


async def async_rollback(hass: HomeAssistant, entry: LoxoneConfigEntry, snapshot: Snapshot) -> None:
    """Run the six R8 §2.5 steps for *entry* from *snapshot*; raise :class:`RollbackError` when a step cannot complete.

    On a raise the registries are left wherever the steps got to — every
    step reads current state, so the owner (or the next attempt) simply runs
    the flow again. Completing means the legacy entry is back in the state
    the takeover found it in (loaded, or still disabled by its owner) and
    *entry* is gone — except for a merged takeover, where the entry existed
    before the takeover, keeps existing, and continues as a plain
    (record-less) entry (owner decision Q4).
    """
    record = _takeover_record(entry)
    old_id = str(record.get(TAKEOVER_KEY_LEGACY_ENTRY_ID, "")) if record else ""
    legacy = hass.config_entries.async_get_entry(old_id)
    if legacy is None:
        msg = "the legacy entry does not exist any more; the rollback is only available while it does"
        raise RollbackError(msg)
    #: The legacy entry's own ``disabled_by`` from before the takeover, if the
    #: owner had disabled it (Q4/L6); ``None`` means "enabled, enable it back".
    recorded_disabler = record.get(TAKEOVER_KEY_LEGACY_DISABLED_BY) if record else None
    legacy_disabler = ConfigEntryDisabler(recorded_disabler) if isinstance(recorded_disabler, str) else None
    #: Whether the record was written onto the owner's pre-existing entry
    #: (the merge path): step 6 keeps that entry instead of removing it.
    merged_entry = record is not None and record.get(TAKEOVER_KEY_MERGED_ENTRY) == "true"

    _set_phase(hass, entry, {TAKEOVER_KEY_PHASE: TAKEOVER_PHASE_ROLLBACK})  # before step 2, well before step 5
    _release_legacy_surface(hass, entry)  # step 1

    await hass.config_entries.async_set_disabled_by(entry.entry_id, ConfigEntryDisabler.USER)  # step 2

    ent_reg = er.async_get(hass)
    dev_reg = dr.async_get(hass)
    for stored in snapshot.get(SNAPSHOT_KEY_ENTITIES, ()):  # step 3 (before devices - module docstring)
        _move_entity_back(ent_reg, stored, entry, old_id)
    for stored in snapshot.get(SNAPSHOT_KEY_DEVICES, ()):  # step 4
        _move_device_back(dev_reg, stored, entry, old_id)

    # Step 4a (WP-C.4 review r2, finding H2): step 2's unload re-ran C.6's
    # alias reassessment, and a second taken-over entry with the compat
    # option on makes it **re-register** what step 1 released. Hand the
    # namespace back again right here, so the legacy entry's own setup finds
    # its names free and its has_service guard registers its real handlers.
    _release_legacy_surface(hass, entry)
    await hass.config_entries.async_set_disabled_by(
        old_id, legacy_disabler
    )  # step 5, awaited: legacy loads (or stays off)

    if merged_entry:
        # Owner decision Q4: the entry was the owner's own before the takeover
        # and stays theirs. The takeover record has no anchor left to carry
        # (its records are back under the legacy entry): clear it, re-enable
        # what step 2 disabled, and retire both cards through the refresh —
        # nothing here removes an entry, so no card would leave with one.
        hass.config_entries.async_update_entry(
            entry, data={key: value for key, value in entry.data.items() if key != TAKEOVER_DATA_KEY}
        )
        # C.5's review card belongs to the takeover record just cleared: left
        # behind it would hold K-17's cleanup gate shut on this entry for good
        # (non-persistent issues come back inactive after a restart, and its
        # fix flow aborts entry_not_found). WP-C.4 review r2, finding N1.
        ir.async_delete_issue(hass, DOMAIN, _issue_id(ISSUE_KEY_REVIEW, entry.entry_id))
        await hass.config_entries.async_set_disabled_by(entry.entry_id, None)
        await async_refresh_takeover_issues(hass, entry)
        _LOGGER.info(
            "Rolled back the merged takeover of legacy entry %s: its registries are back under it and the"
            " pre-existing %s entry continues without its takeover record",
            old_id,
            DOMAIN,
        )
        return
    if hass.config_entries.async_get_entry(entry.entry_id) is not None:
        await hass.config_entries.async_remove(entry.entry_id)  # step 6
    _LOGGER.info(
        "Rolled back the takeover of legacy entry %s: its registries are back under it and the %s entry is removed",
        old_id,
        DOMAIN,
    )


async def async_rollback_moves_back_complete(hass: HomeAssistant, entry: LoxoneConfigEntry) -> bool:
    """Return whether every snapshot record has left *entry*: the rollback's move steps ran to the end.

    The gate WP-C.4b review r1 (finding H1, probes P17/P18) puts in front of
    :func:`async_finish_interrupted_rollback`, for the plain removal and the
    merged record clear alike. "The legacy entry answers enabled" is **not**
    proof that step 5 ran: after a cut at steps 2 to 4 both entries stand
    disabled with no card, and an owner rolling back to the old integration
    enables the old one first. Step 6 or the record clear then would take
    this entry with every snapshot record still under it - history and
    links, unrecoverably - or strand a merged rollback without its anchor.
    The snapshot is the authority: its records are exactly what steps 3 and 4
    move back, resolved the way :func:`_move_entity_back` resolves them (by
    registry id, unique id **within the snapshot's domain** as the fallback).
    No snapshot, or any record still under this entry, answers *False* and
    setup blocks instead of touching anything. Records this entry gained
    **after** the takeover are not the snapshot's and never block: step 6
    removes them on purpose.
    """
    record = _takeover_record(entry)
    old_id = str(record.get(TAKEOVER_KEY_LEGACY_ENTRY_ID, "")) if record else ""
    snapshot = await async_load_snapshot(hass, old_id) if old_id else None
    if snapshot is None:
        return False
    stored_entities = snapshot.get(SNAPSHOT_KEY_ENTITIES, ())
    entity_ids = {stored.get("id") for stored in stored_entities}
    # (domain, unique id), exactly the key _move_entity_back falls back to:
    # a record of another domain that merely shares a legacy unique id - the
    # domain-change row of storage-layout.md §3a is exactly that shape - is
    # not a snapshot record and must not hold the gate shut for ever
    # (WP-C.4b review r2, finding L3).
    unique_keys: set[tuple[str, str]] = set()
    for stored in stored_entities:
        uid = stored.get("unique_id")
        snapshot_eid = stored.get("entity_id")
        if isinstance(uid, str) and isinstance(snapshot_eid, str) and "." in snapshot_eid:
            unique_keys.add((snapshot_eid.split(".", 1)[0], uid))
    ent_reg = er.async_get(hass)
    if any(
        item.id in entity_ids or (item.unique_id is not None and (item.domain, item.unique_id) in unique_keys)
        for item in er.async_entries_for_config_entry(ent_reg, entry.entry_id)
    ):
        return False
    device_ids = {stored.get("id") for stored in snapshot.get(SNAPSHOT_KEY_DEVICES, ())}
    dev_reg = dr.async_get(hass)
    return not any(device.id in device_ids for device in dr.async_entries_for_config_entry(dev_reg, entry.entry_id))


async def async_finish_interrupted_rollback(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Finish step 6 of a rollback that a restart stopped between step 5 and the removal (WP-C.4 review r2, N2).

    Reached from :func:`.adopt.async_adopt_if_needed` when the owner
    re-enabled this entry in phase ``rollback``, the legacy entry answers
    **enabled** and :func:`async_rollback_moves_back_complete` has vouched
    that every snapshot record is back under it - only then are steps 1 to 5
    done and only step 6 left. It cannot run here in Home Assistant's ordinary way:
    this setup holds the entry's setup lock and core's ``async_remove`` waits
    for exactly that lock [D core, ``config_entries.py``, ``async_setup_locked``
    2026.11.0 ``:1085-1102`` and ``_async_remove`` ``:2405-2419``]. So:

    * plain entry: :class:`~.exceptions.RollbackFinishingError` unwinds this
      setup (nothing was forwarded yet) and the removal runs as a Home
      Assistant background task the moment the lock is free - a retry can
      never race it, because ``async_unload`` cancels the scheduled retry
      before ``async_remove`` clears the entry [D core, 2026.11.0
      ``:1129-1139``];
    * merged entry (owner decision Q4): nothing is removed - the takeover
      record loses its last anchor, ``takeover_review`` goes with it (finding
      N1) and the setup continues as a plain entry, exactly what a completed
      merged rollback leaves behind (its end-of-setup refresh retires the
      cards).
    """
    record = _takeover_record(entry)
    old_id = str(record.get(TAKEOVER_KEY_LEGACY_ENTRY_ID, "")) if record else ""
    if record is not None and record.get(TAKEOVER_KEY_MERGED_ENTRY) == "true":
        hass.config_entries.async_update_entry(
            entry, data={key: value for key, value in entry.data.items() if key != TAKEOVER_DATA_KEY}
        )
        ir.async_delete_issue(hass, DOMAIN, _issue_id(ISSUE_KEY_REVIEW, entry.entry_id))
        await async_refresh_takeover_issues(hass, entry)
        _LOGGER.info(
            "Finished the interrupted rollback of legacy entry %s: the pre-existing %s entry continues"
            " without its takeover record",
            old_id,
            DOMAIN,
        )
        return  # merged: setup continues, as it does after a completed merged rollback
    _LOGGER.info(
        "Finished the interrupted rollback of legacy entry %s: removing the %s entry",
        old_id,
        DOMAIN,
    )
    hass.async_create_background_task(
        hass.config_entries.async_remove(entry.entry_id),
        f"{DOMAIN} finish interrupted rollback {entry.entry_id}",
    )
    raise RollbackFinishingError  # unwinds this setup so the scheduled removal gets the setup lock


__all__ = ["RollbackError", "async_finish_interrupted_rollback", "async_rollback", "async_rollback_moves_back_complete"]
