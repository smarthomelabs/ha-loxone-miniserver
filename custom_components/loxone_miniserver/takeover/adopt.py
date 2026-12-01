"""The adoption engine: moves the legacy entry's registry records here (WP-C.3).

Called by ``entry.py`` after ``session.connect()`` and **before** the platforms
are forwarded (R8 §2.3 "Adoption", ``foundation.md`` §3 setup order), and again
after forwarding for the "not continued" report. The step order is fixed
(AGENTS.md takeover contract and the takeover-migration skill, entity-first
since main 714f9a7 — owner decision of 2026-11-20 on decision
``C.3-adoption-order-and-conflicts.md`` §1): guard → snapshot → entities →
devices → areas → YAML scan → persist; platforms; not-continued report →
phase done.

Rules this module owns, each with its witness:

* **Unique ids verbatim** (owner decision D16, R8 §3 decision A):
  :func:`map_unique_id` is the identity for every stored format — Loxone uuids
  belong to the project, the serial to the hardware, so a serial prefix would
  orphan every entity on a hardware swap. The move passes ``new_unique_id``
  only when it actually differs, which under decision A is never.
* **Entities before devices** - the order R8 §2.2 first wrote as "devices
  first", reversed on evidence (report WP-C.3, deviation 1, decision
  ``C.3-adoption-order-and-conflicts.md`` §1; AGENTS.md, the skill and R8
  carry the owner's entity-first decision since main 714f9a7): Home Assistant's
  own device-update
  handler removes every entity that still carries the device's **old** config
  entry when the device moves
  [D core, ``entity_registry.py``, ``async_device_modified``: "Remove entities
  which belong to the config entry the device no longer belongs to", the
  ``"config_entry_id" in changes`` branch, 2026.11.0 ``:1907-1917``]. Moving
  devices first therefore *deletes* the very records the takeover exists to
  keep - entity_id, history, customisations. Moving the entities first leaves
  none under the old entry, so the device move deletes nothing. The
  re-derivation R8 wanted still happens: ``disabled_by=CONFIG_ENTRY`` is
  derived in value from the entry's live state and rewritten into the storage
  fragment whenever that state changes [D core, ``entity_registry.py``,
  ``_derived_disabled_by`` 158-169 and the resync at 2847-2866] - which is
  exactly why :mod:`.store` normalises it out of the snapshot; a record
  stored enabled behaves enabled the moment it rides the enabled new entry.
* **The legacy record wins a collision** (K-12 devices, K-50 entities,
  ``storage-layout.md`` §4) — the opposite of core's Marketplace adoption,
  which keeps its own. The legacy record carries the history, the entity_id
  and the owner's customisations; the fresh duplicate was created by someone
  who added the new integration before taking over, typically as ``…_2``.
  A unique id held by a **third** config entry (a second Miniserver on a
  copied project) is a blocking conflict: verbatim ids cannot serve both,
  and core would hand the record to whichever entry starts last, so the
  whole adoption stops and names the id (step 1b, decision C.3 §5).
* **No collision check under the new platform** [D core,
  ``entity_registry.py:2147-2155`` (2026.11.0)]: Home Assistant validates a
  platform move against the *old* platform only, so every move is pre-checked
  with ``async_get_entity_id(domain, DOMAIN, uid)`` first.
* **A device with child devices cannot be moved** [D core,
  ``device_registry.py:3508, 3577``]. It is named in ``takeover_review``, not
  moved, and the refusal is not an adoption failure — a re-run after a partial
  adoption hits the same core guard, which is normal (card step 3).
* **Parts become child devices only where identifiers stay identical**
  (owner decision I-D1, ruled 2026-11-05, ``foundation.md`` §1.2,
  ``storage-layout.md`` §4): no Loxone part is in that case today, so this
  engine never creates a device for a part — the part's entity is moved like
  any other and keeps riding the device it rode.

The engine is idempotent: every step is a function of the current registry
state, so a crash between steps is repaired by the next setup (R8 §2.3
"Idempotency"); the snapshot of :mod:`.store` is what makes a partial run
recoverable without losing the pre-takeover shape.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import yaml
from custom_components.loxone_miniserver.const import DOMAIN
from custom_components.loxone_miniserver.devices import async_seed_room_areas
from custom_components.loxone_miniserver.exceptions import TakeoverBlockedError
from custom_components.loxone_miniserver.issues import ISSUE_DATA_ENTRY_ID
from homeassistant.const import ATTR_ENTITY_ID, Platform
from homeassistant.const import __version__ as ha_version
from homeassistant.exceptions import ConfigEntryError, HomeAssistantError
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.entity import entity_sources
from homeassistant.helpers.typing import UNDEFINED
from homeassistant.util import dt as dt_util

from . import (
    DROPPED_OPTION_KEYS,
    GATE_CLOSED_PHASES,
    ISSUE_KEY_REVIEW,
    NONE_TEXT,
    TAKEOVER_DATA_KEY,
    TAKEOVER_KEY_ADOPTED_AT,
    TAKEOVER_KEY_COLLISIONS,
    TAKEOVER_KEY_DROPPED_GROUPS,
    TAKEOVER_KEY_DROPPED_OPTIONS,
    TAKEOVER_KEY_HA_VERSION,
    TAKEOVER_KEY_LEGACY_ENTRY_ID,
    TAKEOVER_KEY_MOOD_LISTS_JUDGED,
    TAKEOVER_KEY_NOT_CONTINUED,
    TAKEOVER_KEY_NOT_MOVED,
    TAKEOVER_KEY_PHASE,
    TAKEOVER_KEY_REVIEW_CLOSED,
    TAKEOVER_PHASE_ADOPTED,
    TAKEOVER_PHASE_DONE,
    TAKEOVER_PHASE_ROLLBACK,
)
from .legacy import LEGACY_DOMAIN
from .scanner import async_render_dropped_groups, async_render_findings, async_schedule_review
from .store import async_load_snapshot, async_write_snapshot_once, collect_records

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping

    from custom_components.loxone_miniserver.platform_setup import EntryPlan
    from custom_components.loxone_miniserver.runtime import LoxoneConfigEntry
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

#: The repair keys of ``services-and-events.md`` §4 this module raises. Each is
#: entry-scoped and carries the entry id in the issue id (§4: several
#: Miniservers can raise the same key), always against the **new** entry:
#: Home Assistant deletes the issue with it, and an issue bound to the disabled
#: legacy entry would be hidden from Repairs.
ISSUE_KEY_BLOCKED: Final = "takeover_blocked"
ISSUE_KEY_CONFLICT: Final = "takeover_conflict"
#: ``takeover_review`` is C.5's issue; the key lives in the package so the
#: scanner and this module can both name it without importing each other's
#: constants (the scanner owns the issue from C.5 on, and C.3 calls into it).
ISSUE_KEY_FINISH: Final = "takeover_finish"
ISSUE_KEY_YAML: Final = "yaml_config_present"

#: The one legacy-domain repair adoption clears, cleared **by that name**
#: (``services-and-events.md`` §4: the dropped ``auth_failed`` goes away at
#: adoption like every other legacy issue). Adoption never sweeps the legacy
#: domain's issue list — those issues belong to another integration's namespace.
LEGACY_AUTH_FAILED_ISSUE: Final = "auth_failed"

#: The "not continued" reasons. Each maps to a row of the ``storage-layout.md``
#: §3a takeover table, the integration's declared-exceptions list (owned by
#: B.30/C.7); a finding with no row there is a bug, not a finding.
#: ``domain_change``: reachable only when the plan claims the *same unique id*
#: under another domain - §3a's intercom-output row cannot produce it, because
#: the new button is keyed on the sub-control's own id, so that record arrives
#: as ``no_plan_row``. ``text_sensor_duplicate``: §3a's "Not continued" bullet
#: (the ``TextInput`` sensor duplicate). ``no_plan_row``: a moved
#: record no §3a row explains - on a real house this names a gap in the plan or
#: the §3a table and must be reported as such, never dressed up as one of the
#: named reasons. §3a's "registers whose stream can never arrive" row has no
#: separate reason: the adoption reads the **store**, where such a record
#: looks like any other unclaimed one. Whether a state can never arrive is
#: answerable from the structure, so this equivalence is a choice of input,
#: not a law - raised as an owner question for a §3a row in report WP-C.3.
#: ``option_disabled``: the entry's options switched the row off (an absent
#: option key reads as off, ``storage-layout.md`` §1), so the record survived
#: the sweep only because the takeover review was open - the owner has to
#: decide between the option and the record. §3a has **no row** for this
#: reason: raised as an owner question in report WP-C.3 "Owner requests",
#: never dressed up as ``no_plan_row``.
NOT_CONTINUED_DOMAIN_CHANGE: Final = "domain_change"
NOT_CONTINUED_TEXT_DUPLICATE: Final = "text_sensor_duplicate"
NOT_CONTINUED_NO_PLAN_ROW: Final = "no_plan_row"
NOT_CONTINUED_OPTION_DISABLED: Final = "option_disabled"


class DeviceMoveError(Exception):
    """One device could not be moved; the adoption reports it and continues."""


class EntityMoveError(Exception):
    """One entity could not be moved; the adoption reports it and continues."""


@dataclass(slots=True)
class AdoptionResult:
    """What one adoption run did or refused to do — counts and registry ids only."""

    #: ``"skipped"`` (no takeover record, or the takeover is done/finished),
    #: ``"blocked"`` (the legacy entry is enabled), ``"adopted"`` or
    #: ``"finished"`` (nothing left to move - the legacy entry is gone; the
    #: "not continued" report and the phase close run after the platforms).
    outcome: str = "skipped"
    devices_moved: int = 0
    entities_moved: int = 0
    #: Legacy devices left under the legacy entry, each ``"<device id>: <reason>"``.
    devices_not_moved: list[str] = field(default_factory=list)
    #: Legacy entities left under the legacy entry, each ``"<entity id>: <reason>"``.
    entities_not_moved: list[str] = field(default_factory=list)
    #: K-50/K-12 collisions settled in favour of the moved record, each naming
    #: the record that was removed (``storage-layout.md`` §4: a collision is a
    #: ``takeover_review`` finding, never a silent event).
    collisions: list[str] = field(default_factory=list)
    #: The "not continued" records (step 7), each ``"<entity id>: <reason key>"``.
    not_continued: list[str] = field(default_factory=list)


def map_unique_id(variant: str, uid: str) -> str:  # noqa: ARG001 - the variant is part of the mapping's signature (R8 §3)
    """Return the new-domain unique id for a stored legacy *uid*: verbatim, for every variant.

    R8 §3 decision A (owner decision D16): all stored formats — ``<uuidAction>``,
    the sub-control form, ``<state uuid>``, the frozen suffixes, the contact
    ids, ``<uuid>-<moodId>``, ``<serial>-loxone_…`` — are kept byte for byte,
    separators included; no variant rewrites an id, and the serial is not a
    prefix (Loxone uuids belong to the project, the serial to the hardware).
    An empty id is refused: it would silently detach the entity
    (``foundation.md`` §1.1).
    """
    if not uid:
        msg = "a frozen unique id must not be empty"
        raise ValueError(msg)
    return uid


def _issue_id(key: str, entry_id: str) -> str:
    """Return the entry-scoped issue id of *key* (``services-and-events.md`` §4)."""
    return f"{key}_{entry_id}"


def _takeover_record(entry: LoxoneConfigEntry) -> Mapping[str, Any] | None:
    """Return the entry's ``data.takeover`` record, or ``None`` on a plain entry."""
    record = entry.data.get(TAKEOVER_DATA_KEY)
    return record if isinstance(record, dict) else None


def _legacy_entry_id(entry: LoxoneConfigEntry) -> str | None:
    """Return the legacy entry id the takeover record names, or ``None`` when absent."""
    record = _takeover_record(entry)
    value = record.get(TAKEOVER_KEY_LEGACY_ENTRY_ID) if record else None
    return str(value) if value else None


def _set_phase(hass: HomeAssistant, entry: LoxoneConfigEntry, changes: Mapping[str, Any]) -> None:
    """Merge *changes* into the entry's ``data.takeover`` record.

    ``hass.config_entries.async_update_entry`` (the method is on the manager,
    not the entry); no update listener exists, so this writes and does not
    reload — the same channel the token write uses (``entry.py`` ).
    """
    record: dict[str, Any] = dict(_takeover_record(entry) or {})
    record.update(changes)
    hass.config_entries.async_update_entry(entry, data={**entry.data, TAKEOVER_DATA_KEY: record})


def _dropped_options(legacy: ConfigEntry | None) -> str:
    """Return the dropped stored options the review names (``storage-layout.md`` §1).

    ``generate_groups`` names the affected group names as the scanner's job
    (C.5): the initial content lists the option itself, the group objects are
    not in any registry (R8 §2.4).
    """
    if legacy is None:
        return NONE_TEXT
    dropped = [key for key in DROPPED_OPTION_KEYS if key in legacy.options]
    return ", ".join(dropped) or NONE_TEXT


def _dropped_groups_snapshot(hass: HomeAssistant) -> dict[str, list[str]]:
    """Snapshot the ``group.loxone_*`` states this boot still serves, with their members (review R2-L5).

    Service-built groups are states only: core keeps them in no registry and
    persists none (report WP-C.5), so the adoption boot is the last moment
    the full set can be seen. The member ids are the frozen taken-over ones
    (the takeover keeps entity ids), which lets the review still derive each
    group's replacing area from the members' devices after a restart has
    dissolved the states (review R2-L8, ``services-and-events.md`` §5).
    """
    snapshot: dict[str, list[str]] = {}
    for entity_id in hass.states.async_entity_ids("group"):
        if not entity_id.partition(".")[2].startswith(f"{LEGACY_DOMAIN}_"):
            continue
        state = hass.states.get(entity_id)
        raw = state.attributes.get(ATTR_ENTITY_ID) if state is not None else None
        members = [raw] if isinstance(raw, str) else raw if isinstance(raw, list) else []
        snapshot[entity_id] = [member for member in members if isinstance(member, str)]
    return snapshot


def _create_review_issue(  # noqa: PLR0913 - the review's content fields travel together
    hass: HomeAssistant,
    entry: LoxoneConfigEntry,
    *,
    findings: str,
    dropped_options: str,
    dropped_groups: str,
    not_continued: Iterable[str],
    not_moved: Iterable[str] = (),
) -> None:
    """Create or replace ``takeover_review`` bound to the **new** entry.

    C.5 owns the finding list and the fix flow; every writer of the body
    passes the scanner's rendered text (``async_render_findings`` and
    ``async_render_dropped_groups`` - review M5, the paragraph shows a list,
    never a count) alongside the placeholders C.3 answers itself: the
    dropped options (``storage-layout.md`` §1), the dropped groups (the
    adoption snapshot, §5, review R2-L5), the not-continued records (step 7)
    and what the adoption refused or had to remove to finish (K-50/K-12
    collisions and the devices/entities that stayed behind - §4: never a
    silent event).
    """
    _replace_review_issue(
        hass,
        entry,
        {
            "findings": findings,
            "dropped_options": dropped_options,
            "dropped_groups": dropped_groups,
            "not_continued": ", ".join(not_continued) or NONE_TEXT,
            "not_moved": ", ".join(not_moved) or NONE_TEXT,
        },
    )


def _replace_review_issue(hass: HomeAssistant, entry: LoxoneConfigEntry, placeholders: dict[str, str]) -> None:
    """(Re)create ``takeover_review`` with these exact placeholders - one call site, no copy.

    Fixable, with the entry id in ``data``, exactly like the review's owner
    (:meth:`scanner._async_apply_review`) creates it: the review always has
    its fix flow, and the flow reads the entry from ``data`` (WP-CI.3).
    """
    ir.async_create_issue(
        hass,
        DOMAIN,
        _issue_id(ISSUE_KEY_REVIEW, entry.entry_id),
        config_entry_id=entry.entry_id,
        is_fixable=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_KEY_REVIEW,
        translation_placeholders=placeholders,
        data={ISSUE_DATA_ENTRY_ID: entry.entry_id},
    )


def _device_label(device: dr.DeviceEntry) -> str:
    """Return a person-free label for one device in the result list: its uuid-bearing identifier.

    The legacy identifier for a taken-over device, the new-domain one for a
    fresh colliding device - a raw registry id names nothing for the owner.
    """
    values = {domain: value for domain, value in device.identifiers if domain in (LEGACY_DOMAIN, DOMAIN)}
    return values.get(LEGACY_DOMAIN) or values.get(DOMAIN) or device.id


def _new_identifiers(device: dr.DeviceEntry) -> set[tuple[str, str]]:
    """``new_ids`` of R8 §2.3 step 3: the legacy values under the new domain, foreign ones kept."""
    return {(DOMAIN, value) if domain == LEGACY_DOMAIN else (domain, value) for domain, value in device.identifiers}


def _device_refusal_reason(dev_reg: dr.DeviceRegistry, device: dr.DeviceEntry, entry: LoxoneConfigEntry) -> str | None:
    """Why this legacy device cannot move under *entry* (``None``: it can).

    The **entity pass asks the same question before moving anything**
    (review 3): an entity moved off a device that stays behind is re-homed
    by the platforms onto a fresh device, orphaning the area, ``name_by_user``,
    labels and device automations of the device the owner placed. Guards:

    * a device with child devices cannot move [D core,
      ``device_registry.py:3508, 3577`` - "Can't move device …: it has child
      devices"]. No Loxone part is a child today (foundation.md §1.2, card
      step 3b); the refusal is reported, not fought - a re-run after a
      partial adoption hits the same core guard, which is normal.
    * a target identifier held by a child device of the new entry blocks the
      rewrite - a child is found by identifier only through
      ``async_get_child_device_by_identifier`` (``device_registry.py:2252``),
      where core's main-device move would raise ``DeviceIdentifierCollisionError``
      mid-setup.
    * a fresh colliding device with children is not removed: core would take
      its children, and their entities, down with it (``device_registry.py:4399``).
    """
    if dr.async_entries_for_parent_device(dev_reg, device.id):
        return "device has child devices"
    new_ids = _new_identifiers(device)
    for identifier in new_ids:
        if dev_reg.async_get_child_device_by_identifier(identifier, entry.entry_id) is not None:
            return f"identifier {identifier[1]} is held by a child device of the new entry"
    claimed = [
        existing
        for identifier in new_ids
        if (existing := dev_reg.async_get_device_by_identifier(identifier, config_entry_id=entry.entry_id)) is not None
    ]
    for fresh in {c.id: c for c in claimed}.values():  # DeviceEntry is unhashable (a set field)
        if dr.async_entries_for_parent_device(dev_reg, fresh.id):
            return "the colliding fresh device has child devices"
    return None


def _adopt_device(
    dev_reg: dr.DeviceRegistry,
    ent_reg: er.EntityRegistry,
    device: dr.DeviceEntry,
    entry: LoxoneConfigEntry,
    collisions: list[str],
) -> None:
    """Move one legacy device under *entry* (card step 4); raise :class:`DeviceMoveError` if it cannot.

    Its entities are already under *entry* (they move first - module docstring)
    and none was refused behind it (the entity pass consulted
    :func:`_device_refusal_reason` first), so core's device-move cleanup finds
    nothing left under the legacy entry to delete; the collision branch is the
    **legacy device wins** rule (K-12): the fresh device's entities are
    re-pointed onto the legacy device, the fresh device is removed, and only
    then is the legacy record rewritten - removing the legacy device instead
    would drop its device id, area, ``name_by_user``, labels and device
    automations (``storage-layout.md`` §4). The removal is named: a collision
    is a ``takeover_review`` finding, never a silent event.
    """
    reason = _device_refusal_reason(dev_reg, device, entry)
    if reason is not None:
        raise DeviceMoveError(reason)
    new_ids = _new_identifiers(device)
    claimed = [
        existing
        for identifier in new_ids
        if (existing := dev_reg.async_get_device_by_identifier(identifier, config_entry_id=entry.entry_id)) is not None
    ]
    for fresh in {c.id: c for c in claimed}.values():  # one fresh device claiming several ids is handled once
        for entity in er.async_entries_for_device(ent_reg, fresh.id, include_disabled_entities=True):
            ent_reg.async_update_entity(entity.entity_id, device_id=device.id)
        collisions.append(f"{_device_label(fresh)}: fresh device removed, the taken-over device continued in its place")
        dev_reg.async_remove_device(fresh.id)
    try:
        dev_reg.async_update_device(device.id, new_config_entry_id=entry.entry_id, new_identifiers=new_ids)
    except HomeAssistantError as err:  # core's move guards (collisions, move refusals)
        msg = str(err)
        raise DeviceMoveError(msg) from err


def _adopt_entity(
    ent_reg: er.EntityRegistry,
    entity: er.RegistryEntry,
    entry: LoxoneConfigEntry,
    collisions: list[str],
) -> None:
    """Move one legacy entity under *entry* (card step 4, K-50); raise :class:`EntityMoveError` if it cannot.

    Home Assistant checks a platform move against the **old** platform only
    [D core, entity_registry.py:2147-2155], so the collision under the new
    platform is pre-checked here; on a hit the legacy record wins and the
    fresh registration is removed first — and that removal is named, per
    ``storage-layout.md`` §4 ("the collision is a takeover_review finding").
    A record held by **another** config entry is never touched: the step 1b
    pre-scan blocks the whole adoption before a move starts (see
    :func:`_conflicting_unique_ids`); the per-record refusal here is defence
    in depth against a record that appeared between scan and move.
    The unique id moves verbatim, so ``new_unique_id`` stays ``UNDEFINED``
    (R8 §3 decision A).
    """
    uid = entity.unique_id
    if uid is None:  # a record without an id cannot be keyed, but it still belongs to the entry
        ent_reg.async_update_entity_platform(
            entity.entity_id, DOMAIN, new_config_entry_id=entry.entry_id, new_unique_id=UNDEFINED
        )
        return
    uid_new = map_unique_id("", uid)
    if (fresh := ent_reg.async_get_entity_id(entity.domain, DOMAIN, uid_new)) is not None:
        holder = ent_reg.async_get(fresh)
        owner = holder.config_entry_id if holder is not None else None
        if owner is not None and owner != entry.entry_id:
            msg = "unique id is held by another config entry"
            raise EntityMoveError(msg)
        collisions.append(f"{fresh}: removed, the taken-over record continued in its place")
        ent_reg.async_remove(fresh)
    ent_reg.async_update_entity_platform(
        entity.entity_id,
        DOMAIN,
        new_config_entry_id=entry.entry_id,
        new_unique_id=UNDEFINED if uid_new == uid else uid_new,
    )


def _is_room_derived_placement(moved: dr.DeviceEntry, areas: ar.AreaRegistry) -> bool:
    """Return whether *moved*'s area reads as the legacy room-derived placement.

    [I] ``foundation.md`` §1.4 seeds a taken-over device as machine-placed when its
    area "equals the legacy integration's room-derived name". The rooms of the
    legacy install are not on disk; the only signal is the device name — the
    legacy domain named each control device after "the control's name plus its
    room" (``storage-layout.md`` §2) — so an area whose name opens that name is
    taken to be the room. Whether real taken-over houses carry those area names
    is ``LC-I.F7-2``; the prefix rule itself is ``LC-C.3-1``. Everything that
    does not match stays owner-placed and is never touched again (§1.4).
    """
    if moved.area_id is None:
        return False
    name = moved.name_by_user or moved.name
    if not name:
        return False
    area = areas.async_get_area(moved.area_id)
    return area is not None and name.lower().startswith(area.name.lower() + " ")


_SAFE_LOADER: Any = yaml.SafeLoader  # pyyaml is untyped; mypy cannot subclass a typed-Any base


class _HaTagsSafeLoader(_SAFE_LOADER):  # type: ignore[misc]
    """``SafeLoader`` that reads Home Assistant's ``!``-tags as ``None``.

    Fallback for the scan when core's own loader refuses the file (missing
    secret, unreadable include): the scan then still sees a ``platform:
    loxone`` block that sits in ``configuration.yaml`` itself — the tag that
    broke elsewhere reads as no value (review round 2, M2).
    """


_HaTagsSafeLoader.add_multi_constructor("!", lambda *_a: None)


def _yaml_loxone_blocks(document: Any) -> bool:
    """Whether a parsed mapping holds a ``platform: loxone`` entry in any domain block.

    A package under ``homeassistant: packages:`` is a configuration document
    of its own - core merges its domain blocks into the main one - so its
    blocks are scanned the same way (WP-C.7 review round 3, finding R3-L1:
    a block there was never found, in the real takeover or the dry run).
    """
    if any(
        isinstance(blocks, list)
        and any(isinstance(part, dict) and part.get("platform") == LEGACY_DOMAIN for part in blocks)
        for blocks in document.values()
    ):
        return True
    homeassistant = document.get("homeassistant")
    packages = homeassistant.get("packages") if isinstance(homeassistant, dict) else None
    return isinstance(packages, dict) and any(
        isinstance(package, dict) and _yaml_loxone_blocks(package) for package in packages.values()
    )


def _scan_configuration_yaml(path: Path) -> Any:
    """Read and parse ``configuration.yaml`` the way core reads it (off the loop).

    Core's own loader resolves ``!include``, ``!secret`` and ``!include_dir_*``
    exactly as they resolve for the restart the owner is about to do;
    ``yaml.safe_load`` raised on the first tag, which hid ``yaml_config_present``
    from nearly every real install (review round 2, M2, ``services-and-events.md``
    §4). When even core's loader cannot get through the file (a broken include
    elsewhere, an undefined secret), retry with :class:`_HaTagsSafeLoader` so a
    legacy block in the file itself is still found.
    """
    from homeassistant.util.yaml import Secrets, load_yaml  # noqa: PLC0415

    # Any failure reads as "not found": a YAML the owner edited into something
    # core itself would refuse (an include loop -> RecursionError, a file that is
    # not UTF-8 -> UnicodeDecodeError) must never fail the takeover after every
    # record has moved (WP-C.7 review round 3, R3-M2).
    try:
        return load_yaml(str(path), Secrets(path.parent))
    except Exception:  # noqa: BLE001 - see above: the scan is advisory, never fatal
        try:
            with path.open(encoding="utf-8") as handle:
                return yaml.load(handle, Loader=_HaTagsSafeLoader)  # noqa: S506 - only the platform key is ever read
        except Exception:  # noqa: BLE001 - same reason
            return None


async def _yaml_loxone_platform_present(hass: HomeAssistant) -> bool:
    """Whether ``configuration.yaml`` still configures a ``platform: loxone`` entry.

    Adoption is the only party that can see a taken-over install's YAML
    (``services-and-events.md`` §4, ``yaml_config_present`` ). Read-only: the
    scan looks at the file the owner keeps and never rewrites anything (hard
    rule 6). A file that cannot be read or parsed at all reads as "not
    found" — a broken configuration is Home Assistant's own error to show,
    not a repair this integration raises. The read and parse (core's own
    loader, so the owner's tags resolve as they do on a restart) run off the
    event loop; no file I/O happens in the loop.
    """
    path = Path(hass.config.path("configuration.yaml"))
    document = await hass.async_add_executor_job(_scan_configuration_yaml, path)
    if not isinstance(document, dict):
        return False
    return _yaml_loxone_blocks(document)


async def _yaml_repair(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Raise ``yaml_config_present`` when the scan still finds legacy YAML (card step 6)."""
    if not await _yaml_loxone_platform_present(hass):
        return
    ir.async_create_issue(
        hass,
        DOMAIN,
        _issue_id(ISSUE_KEY_YAML, entry.entry_id),
        config_entry_id=entry.entry_id,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_KEY_YAML,
        translation_placeholders={"legacy_domain": LEGACY_DOMAIN},
    )


def _legacy_auth_failed_gone(hass: HomeAssistant) -> None:
    """Delete the dropped legacy ``auth_failed`` by that name (``services-and-events.md`` §4)."""
    ir.async_delete_issue(hass, LEGACY_DOMAIN, LEGACY_AUTH_FAILED_ISSUE)


def _planned_by_uid(plan: EntryPlan) -> dict[str, frozenset[str]]:
    """Return ``{unique id: the domains this entry builds for it}`` — what claims a moved record."""
    claimed: dict[str, set[str]] = {}
    for entity in plan.entities:
        domain, uid = entity.registry_key
        claimed.setdefault(uid, set()).add(domain)
    return {uid: frozenset(domains) for uid, domains in claimed.items()}


def _not_continued_reason(
    entity: er.RegistryEntry,
    planned: Mapping[str, frozenset[str]],
    option_disabled: Collection[tuple[str, str]] = (),
) -> str:
    """Which ``storage-layout.md`` §3a row explains why this moved record is not continued.

    Falls back to :data:`NOT_CONTINUED_NO_PLAN_ROW`: a record no §3a row
    covers (e.g. a sub-state the plan models only for a newer control
    generation) is named as a gap, never dressed up as the energy-register
    or duplicate row. On a real house ``no_plan_row`` means the plan or the
    §3a table is incomplete — ``LC-C.3-2``.

    *option_disabled* is :meth:`.platform_setup.EntryPlan.option_disabled_keys`:
    a record whose exact (domain, unique id) is among them was kept alive by
    the review gate, not missed by the plan, and says so (review 1).
    """
    uid = entity.unique_id
    if uid is not None:
        if (entity.domain, uid) in option_disabled:
            # The most specific match: the plan knows the row, the option switched it off.
            return NOT_CONTINUED_OPTION_DISABLED
        domains = planned.get(uid, frozenset())
        if entity.domain == Platform.SENSOR and Platform.TEXT in domains:
            # §3a names this record itself; it wins over the generic row.
            return NOT_CONTINUED_TEXT_DUPLICATE
        if any(domain != entity.domain for domain in domains):
            return NOT_CONTINUED_DOMAIN_CHANGE
    return NOT_CONTINUED_NO_PLAN_ROW


def _move_entities(
    ent_reg: er.EntityRegistry,
    entry: LoxoneConfigEntry,
    old_id: str,
    result: AdoptionResult,
    staying: Mapping[str, tuple[str, str]],
) -> set[str]:
    """Move every legacy-platform entity of *old_id* under *entry* (card step 4, entities first).

    Every move is pre-checked against the new platform (core checks a move
    against the old one only); a record another config entry owns is refused
    and reported, never deleted through. An entity whose device stays behind
    (``staying``: device id -> (label, reason), from
    :func:`_device_refusal_reason`) stays with it - a moved entity riding a
    staying device would be re-homed by the platforms onto a fresh device and
    orphan the owner's device customisation (review 3). Returns the device ids
    still carrying a refused record - devices that must not move either way
    (see :func:`_move_devices`).
    """
    refused_device_ids: set[str] = set()
    for entity in er.async_entries_for_config_entry(ent_reg, old_id):
        if entity.platform != LEGACY_DOMAIN:
            continue
        if entity.device_id is not None and entity.device_id in staying:
            label, reason = staying[entity.device_id]
            result.entities_not_moved.append(f"{entity.entity_id}: its device {label} does not move ({reason})")
            continue
        try:
            _adopt_entity(ent_reg, entity, entry, result.collisions)
        except EntityMoveError as err:
            result.entities_not_moved.append(f"{entity.entity_id}: {err}")
            if entity.device_id is not None:
                refused_device_ids.add(entity.device_id)
        else:
            result.entities_moved += 1
    return refused_device_ids


def _move_devices(  # noqa: PLR0913 - both registries and the result travel together
    dev_reg: dr.DeviceRegistry,
    ent_reg: er.EntityRegistry,
    entry: LoxoneConfigEntry,
    old_id: str,
    result: AdoptionResult,
    refused_device_ids: set[str],
    staying: Mapping[str, tuple[str, str]],
) -> None:
    """Move every legacy device under *entry* (card step 4, after the entities).

    With every entity already under *entry*, core's device-move cleanup has
    nothing left to delete - except a *refused* entity: it would ride a moved
    device while staying under the legacy entry, and core's move cleanup
    deletes exactly that (see the module docstring). Such a device stays with
    its record and is reported, the same way a device with children stays.
    """
    for device in dr.async_entries_for_config_entry(dev_reg, old_id):
        if device.id in staying:
            continue  # already reported, with its entities, by the caller's pre-pass
        if device.id in refused_device_ids:
            result.devices_not_moved.append(
                f"{_device_label(device)}: it still carries entity records that could not move"
            )
            continue
        try:
            _adopt_device(dev_reg, ent_reg, device, entry, result.collisions)
        except DeviceMoveError as err:
            result.devices_not_moved.append(f"{_device_label(device)}: {err}")
        else:
            result.devices_moved += 1


def _conflicting_unique_ids(ent_reg: er.EntityRegistry, entry: LoxoneConfigEntry, old_id: str) -> list[str]:
    """Return the legacy unique ids of *old_id* that another config entry already owns here.

    The blocking-conflict scan of step 1b: verbatim ids (R8 §3 decision A)
    mean a second Miniserver on a copied project claims the very same
    (domain, platform, unique id) key, and core's ``async_get_or_create``
    hands such a record to the entry that registers it last
    [D core, ``entity_registry.py:1640-1656`` (2026.11.0)] - so the adoption
    that moved it would only postpone the theft to the first platform start.
    """
    conflicts: list[str] = []
    for entity in er.async_entries_for_config_entry(ent_reg, old_id):
        if entity.platform != LEGACY_DOMAIN or entity.unique_id is None:
            continue
        holder_id = ent_reg.async_get_entity_id(entity.domain, DOMAIN, map_unique_id("", entity.unique_id))
        if holder_id is None:
            continue
        holder = ent_reg.async_get(holder_id)
        owner = holder.config_entry_id if holder is not None else None
        if owner is not None and owner != entry.entry_id:
            conflicts.append(entity.unique_id)
    return conflicts


async def _async_interrupted_rollback_recovery(
    hass: HomeAssistant, entry: LoxoneConfigEntry, record: Mapping[str, Any]
) -> AdoptionResult | None:
    """Finish a restart-interrupted rollback, or return ``None`` when finishing is not safe.

    The owner enabled this entry again in phase ``rollback`` while the legacy
    entry is enabled: a restart stopped a rollback and this is the recovery
    (WP-C.4 review r2, finding N2). Finish step 6 only when the snapshot
    proves the moves back ran to the end: an enabled legacy entry is **not**
    that proof - after a cut at steps 2 to 4 both entries stand disabled with
    no card and an owner rolling back to the old integration enables the old
    one first; finishing then deleted every record still under this entry, or
    cleared a merged takeover's rollback anchor with all its records still
    under the kept entry (WP-C.4b review r1, finding H1, probes P17/P18).
    Re-running steps 3-4 from here was rejected: they belong to the rollback
    the owner confirms by click, not to a setup nobody confirmed. ``None``
    keeps the block in :func:`async_adopt_if_needed` untouched: the card
    names the situation, and disabling the old entry again gives the entry
    its forward recovery (finding M3). Local import: ``rollback`` pulls this
    module in at import time; the ring breaks here, as elsewhere in C.
    """
    # Not a rollback stop: the ordinary enabled-again rule below decides.
    if record.get(TAKEOVER_KEY_PHASE) != TAKEOVER_PHASE_ROLLBACK:
        return None
    from .rollback import (  # noqa: PLC0415 - adopt <-> rollback ring
        async_finish_interrupted_rollback,
        async_rollback_moves_back_complete,
    )

    if not await async_rollback_moves_back_complete(hass, entry):
        return None
    await async_finish_interrupted_rollback(hass, entry)
    return AdoptionResult(outcome="rolled_back")


async def async_adopt_if_needed(hass: HomeAssistant, entry: LoxoneConfigEntry) -> AdoptionResult:
    """Move every registry record of the taken-over legacy entry under *entry* (R8 §2.3).

    Runs before the hub device is created and before the platforms are
    forwarded, so nothing has claimed a new-domain identifier yet except a
    deliberate fresh install, whose collisions the legacy-wins rules settle.
    Core's enumeration covers **main** devices; no Loxone part is a child
    device today (I-D1), so nothing under the legacy entry is missed.
    Idempotent in every direction: each step reads the current registry, so a
    second run finds nothing left to move and changes nothing.
    """
    record = _takeover_record(entry)
    if record is None or record.get(TAKEOVER_KEY_PHASE) in GATE_CLOSED_PHASES:
        return AdoptionResult()
    old_id = str(record.get(TAKEOVER_KEY_LEGACY_ENTRY_ID, ""))
    legacy = hass.config_entries.async_get_entry(old_id)
    if legacy is None:
        # The owner removed the legacy entry by hand: nothing is left to move
        # (core deletes every record still linked when an entry goes,
        # ``config_entries._async_clean_up``). The phase advances to
        # ``adopted``, **not** to ``done``: when the removal followed a crash
        # mid-move the "not continued" report never ran, and setting ``done``
        # here would let the sweeps delete the moved records that no platform
        # serves without the review ever having listed them (WP-C.3 review r2,
        # finding 2). :func:`async_finish_after_platforms` runs the report
        # from the snapshot after the forward, opens the review when it lists
        # anything, and closes the phase (R8 §2.3 guard).
        _set_phase(hass, entry, {TAKEOVER_KEY_PHASE: TAKEOVER_PHASE_ADOPTED})
        return AdoptionResult(outcome="finished")
    if legacy.disabled_by is None:
        recovered = await _async_interrupted_rollback_recovery(hass, entry, record)
        if recovered is not None:
            return recovered
        # Enabled again, loaded or not (review 4): on boot both entries are
        # enabled and Home Assistant's setup order is not ours to control, so
        # a state-based guard would let the adoption race the legacy setup and
        # end with both integrations over one Miniserver. The owner has to
        # decide which of the two runs; setup aborts (card step 2: phase
        # "blocked"). The next retry re-runs this guard, so no separate phase
        # marker is stored.
        ir.async_create_issue(
            hass,
            DOMAIN,
            _issue_id(ISSUE_KEY_BLOCKED, entry.entry_id),
            config_entry_id=entry.entry_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_KEY_BLOCKED,
        )
        raise TakeoverBlockedError

    ent_reg = er.async_get(hass)
    dev_reg = dr.async_get(hass)
    result = AdoptionResult(outcome="adopted")

    # Step 1b: a unique id another Miniserver entry already owns blocks the
    # whole adoption (decision C.3 §5): with verbatim ids (decision A) both
    # entries would claim it, and core hands the record to whoever registers
    # it last [D core, entity_registry.py:1640-1656 - an existing
    # (domain, platform, unique id) record is reused and updated with the
    # requesting config entry], so a partial move would silently steal the
    # other entry's history the moment a platform starts. Stop and name it.
    held = _conflicting_unique_ids(ent_reg, entry, old_id)
    if held:
        named = ", ".join(held)
        ir.async_create_issue(
            hass,
            DOMAIN,
            _issue_id(ISSUE_KEY_CONFLICT, entry.entry_id),
            config_entry_id=entry.entry_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_KEY_CONFLICT,
            translation_placeholders={"unique_id": named},
        )
        raise ConfigEntryError(
            translation_domain=DOMAIN,
            translation_key="takeover_conflict",
            translation_placeholders={"unique_id": named},
        )

    # Step 2: the snapshot, once (storage-layout.md §4: never overwritten).
    await async_write_snapshot_once(hass, old_id, collect_records(ent_reg, dev_reg, old_id))

    # Which legacy devices cannot move at all, decided **before** the entity
    # pass: their entities stay with them (review 3). The predicate is
    # registry-deterministic here, so the later move attempts reach the same
    # verdicts.
    staying = {
        device.id: (_device_label(device), reason)
        for device in dr.async_entries_for_config_entry(dev_reg, old_id)
        if (reason := _device_refusal_reason(dev_reg, device, entry)) is not None
    }
    for device in dr.async_entries_for_config_entry(dev_reg, old_id):
        if device.id in staying:
            label, reason = staying[device.id]
            result.devices_not_moved.append(f"{label}: {reason}")

    # Step 3 before step 4: entities first (module docstring: the device move
    # would delete the records still under the legacy entry). No Loxone part
    # is adopted as a child today, so no child is created here (I-D1 ruling;
    # foundation.md §1.2).
    refused_device_ids = _move_entities(ent_reg, entry, old_id, result, staying)
    _move_devices(dev_reg, ent_reg, entry, old_id, result, refused_device_ids, staying)

    # Step 5: seed the area bookkeeping (foundation.md §1.4, storage-layout.md
    # §4 "seed the area bookkeeping") so the area pass, the stale bookkeeping
    # and the areas option see the rooms this takeover brought in.
    areas = ar.async_get(hass)
    moved = [
        device
        for device in dr.async_entries_for_config_entry(dev_reg, entry.entry_id)
        if _is_room_derived_placement(device, areas)
    ]
    if moved:
        await async_seed_room_areas(hass, entry, {device.id: str(device.area_id) for device in moved})

    # Steps 6 and 7: the YAML scan, the one legacy issue adoption clears, the
    # phase, and the issues the owner acts on. Both are bound to the new
    # entry (services-and-events.md §4); C.4 owns takeover_finish's fix flow
    # and C.5 the review's finding list, so C.3 creates both fixable (their
    # strings have no top-level description - the fix-flow step is the body)
    # and with the placeholders it can answer itself - takeover_finish only when
    # the legacy entry is empty (review 5). Refusals are the **current**
    # state: the adoption runs once, so a boot that ends with phase ``done``
    # never moves them after all (WP-C.3 review r2, finding 4 - the review
    # text says the same). Collisions are history (the removed record is gone
    # even after the boot that resolved it).
    await _yaml_repair(hass, entry)
    _legacy_auth_failed_gone(hass)
    not_moved = [*result.devices_not_moved, *result.entities_not_moved]
    previous = record.get(TAKEOVER_KEY_COLLISIONS, [])
    collisions = sorted({*(previous if isinstance(previous, list) else []), *result.collisions})
    _set_phase(
        hass,
        entry,
        {
            TAKEOVER_KEY_PHASE: TAKEOVER_PHASE_ADOPTED,
            TAKEOVER_KEY_ADOPTED_AT: dt_util.utcnow().isoformat(),
            # the release the takeover itself ran on (review L4): the K-49
            # compatibility window counts minors from here, whether or not
            # legacy_compat was ever switched on.
            TAKEOVER_KEY_HA_VERSION: record.get(TAKEOVER_KEY_HA_VERSION) or ha_version,
            TAKEOVER_KEY_NOT_MOVED: not_moved,
            TAKEOVER_KEY_COLLISIONS: collisions,
            # stored once while the legacy entry is still here: the finish
            # removes it and a restart clears the issue's placeholders, the
            # review still has to name the options (review M4).
            TAKEOVER_KEY_DROPPED_OPTIONS: _dropped_options(legacy),
            # the same for the auto-created groups: service-built states are
            # in no registry and survive no restart, so this boot is the last
            # moment they can all still be seen (review R2-L5); the members
            # are stored so the review can still derive a replacing area
            # after the states are gone (review R2-L8).
            TAKEOVER_KEY_DROPPED_GROUPS: _dropped_groups_snapshot(hass),
        },
    )
    _create_review_issue(
        hass,
        entry,
        findings=await async_render_findings(hass, entry),
        dropped_options=_dropped_options(legacy),
        dropped_groups=await async_render_dropped_groups(hass, entry),
        not_continued=(),
        not_moved=[*not_moved, *collisions],
    )
    # takeover_finish invites the owner to remove the legacy entry, and C.4's
    # removal deletes whatever still hangs under it: it is created only when
    # the legacy entry holds nothing any more - not one refused device, not
    # one entity riding it (review 5). Refusals are listed on the review,
    # which says plainly that those records stay linked to the old entry.
    nothing_left = not er.async_entries_for_config_entry(ent_reg, old_id) and not dr.async_entries_for_config_entry(
        dev_reg, old_id
    )
    if nothing_left:
        ir.async_create_issue(
            hass,
            DOMAIN,
            _issue_id(ISSUE_KEY_FINISH, entry.entry_id),
            config_entry_id=entry.entry_id,
            is_fixable=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_KEY_FINISH,
            translation_placeholders={"legacy_domain": LEGACY_DOMAIN},
            data={ISSUE_DATA_ENTRY_ID: entry.entry_id},
        )
    _LOGGER.info(
        "Took over the legacy %s entry %s: %s devices and %s entities moved, %s device(s) left in place",
        LEGACY_DOMAIN,
        old_id,
        result.devices_moved,
        result.entities_moved,
        len(result.devices_not_moved),
    )
    return result


async def async_finish_after_platforms(
    hass: HomeAssistant, entry: LoxoneConfigEntry, plan: EntryPlan
) -> AdoptionResult:
    """Report the moved records the platforms do not build, and close the phase (R8 §2.3 step 7).

    Called after ``async_forward_entry_setups``: by then the platforms have
    registered everything their plan builds, so a moved record no planned
    entity claims will never be served. Those records are **not** deleted — the
    owner decides through ``takeover_review`` — and the legacy notifications
    sensor is one of them only if the integration truly stopped building it
    (``storage-layout.md`` §3: it continues, under its frozen ``<state uuid>``).

    Best-effort by contract: a reporting failure is logged and retried on the
    next start; it must never cost the owner a booted entry, because core
    leaves the platforms loaded when the setup function raises this late.

    Mood scenes are the one served shape this point cannot see — no plan row,
    added only with the first mood list — so :func:`.scene.is_mood_scene_served`
    answers for them (WP-C.3 review r3, finding r2-1).
    """
    record = _takeover_record(entry)
    if record is None or record.get(TAKEOVER_KEY_PHASE) != TAKEOVER_PHASE_ADOPTED:
        return AdoptionResult()
    try:
        return await _async_finish(hass, entry, plan, record)
    except Exception:
        _LOGGER.exception(
            "the takeover review of %s could not be completed; it will retry on the next start", entry.entry_id
        )
        return AdoptionResult()


def _report_reason(
    entry: LoxoneConfigEntry,
    moved: er.RegistryEntry,
    planned: Mapping[str, frozenset[str]],
    option_disabled: Collection[tuple[str, str]],
) -> str | None:
    """Why this moved record is not continued, or ``None`` when the report must skip it.

    Mood scenes are the one served shape this point cannot see: no plan row,
    added only with the first mood list (WP-B.7), so the scene platform
    (:func:`.scene.is_mood_scene_served`) answers — ``None`` when that first
    list will serve the record (it continues), :data:`NOT_CONTINUED_OPTION_DISABLED`
    when the option is off (WP-C.3 review r3, finding r2-1). Everything else
    keeps :func:`_not_continued_reason`.
    """
    from custom_components.loxone_miniserver import (  # noqa: PLC0415 - the ring stale -> takeover -> adopt -> scene -> platform_setup -> stale
        scene,
    )

    if moved.domain == Platform.SCENE:
        mood_scene = scene.is_mood_scene_served(entry, moved.unique_id)
        if mood_scene is not None:
            return None if mood_scene else NOT_CONTINUED_OPTION_DISABLED
    return _not_continued_reason(moved, planned, option_disabled)


async def _async_finish(  # noqa: C901 - one branch over the limit: the scene platform's skip for mood scenes (finding r2-1)
    hass: HomeAssistant, entry: LoxoneConfigEntry, plan: EntryPlan, record: Mapping[str, Any]
) -> AdoptionResult:
    """Report what :func:`async_finish_after_platforms` deferred: unclaimed records, then close the phase."""
    old_id = str(record.get(TAKEOVER_KEY_LEGACY_ENTRY_ID, ""))
    planned = _planned_by_uid(plan)
    # The rows the entry's options switched off: the sweep skipped this entry
    # (review gate), so a moved record among them survived on purpose and is
    # reported with that reason instead of having been deleted (review 1).
    option_disabled = plan.option_disabled_keys()
    # What the platforms actually serve right now: every record of this entry
    # whose entity is added to a platform (``entity_sources`` is core's own
    # registry of added entities, keyed by entity id). Read here, after the
    # forward, so the custom add-entities paths count exactly like the plan's
    # rows without any integration-side ledger.
    ent_reg = er.async_get(hass)
    sources = entity_sources(hass)
    built = {
        (item.domain, item.unique_id)
        for item in er.async_entries_for_config_entry(ent_reg, entry.entry_id)
        if item.entity_id in sources and item.unique_id is not None
    }
    snapshot = await async_load_snapshot(hass, old_id)
    result = AdoptionResult(outcome="finished")
    if snapshot is not None:
        for stored in snapshot.get("entities", ()):
            entity_id = stored.get("entity_id")
            uid = stored.get("unique_id")
            if not isinstance(uid, str):  # a stored record always carries its id
                continue
            moved = ent_reg.async_get(entity_id) if isinstance(entity_id, str) else None
            if moved is None or moved.platform != DOMAIN:
                continue
            # claimed per (domain, unique id), not per unique id: the
            # ``text_sensor_duplicate`` and ``domain_change`` rows below only
            # make sense for a record whose *domain* nothing built. A moved
            # record keeps its entity_id (the platforms reuse the registry
            # record, never recreate it), so a hit under the old entity_id is
            # exactly the record the platforms served or left.
            if moved.domain in planned.get(uid, frozenset()) or (moved.domain, uid) in built:
                continue
            reason = _report_reason(entry, moved, planned, option_disabled)
            if reason is None:
                continue  # the scene platform's answer: the first mood list serves this record
            if moved.disabled_by is not None and reason == NOT_CONTINUED_NO_PLAN_ROW:
                # The owner (or the legacy integration on the owner's behalf)
                # switched it off, and nothing deletes such a record: an
                # unserved ``no_plan_row`` record is a standing opt-out, not a
                # silent removal - the review lists surprises (WP-C.3 review
                # r2, finding 2/3). The other reasons are **not** skipped when
                # disabled: the sweep deletes an ``option_disabled`` record
                # once the review closes whatever the owner had set on it, and
                # a domain change or duplicate removes the record on its own -
                # an unlisted record that goes later is exactly what the
                # review's "nothing outside these lists was removed" forbids.
                continue
            detail = ""
            if reason == NOT_CONTINUED_DOMAIN_CHANGE:
                # Review 8: the owner gets the entity id that answers from now
                # on, and the truth that history cannot cross domains. The
                # phrasing carries no comma - the review joins entries with
                # ", ".
                serving_domain = next((domain for domain in planned.get(uid, ()) if domain != moved.domain), None)
                serving = (
                    ent_reg.async_get_entity_id(serving_domain, DOMAIN, uid) if serving_domain is not None else None
                )
                detail = (
                    f" (served by {serving} from now on; history and statistics do not continue there)"
                    if serving is not None
                    else " (nothing serves the new domain under this id)"
                )
            result.not_continued.append(f"{entity_id}: {reason}{detail}")
    not_moved = [*record.get(TAKEOVER_KEY_NOT_MOVED, []), *record.get(TAKEOVER_KEY_COLLISIONS, [])]
    _set_phase(
        hass,
        entry,
        {TAKEOVER_KEY_PHASE: TAKEOVER_PHASE_DONE, TAKEOVER_KEY_NOT_CONTINUED: result.not_continued},
    )
    # The blocked and conflict repairs named a state the owner has since
    # fixed; the issue registry never cleans itself, so adoption removes them
    # once the takeover actually ran.
    ir.async_delete_issue(hass, DOMAIN, _issue_id(ISSUE_KEY_BLOCKED, entry.entry_id))
    ir.async_delete_issue(hass, DOMAIN, _issue_id(ISSUE_KEY_CONFLICT, entry.entry_id))
    review_id = _issue_id(ISSUE_KEY_REVIEW, entry.entry_id)
    # Fill the review in when it exists - and open it when this report is the
    # first one (a crash mid-move followed by the owner removing the legacy
    # entry reaches ``done`` through this pass only: without the issue the
    # listed records would be swept unlisted, WP-C.3 review r2 finding 2).
    # From ``done`` on C.5's scanner owns the issue and replaces this shape.
    if (DOMAIN, review_id) in ir.async_get(hass).issues or result.not_continued:
        legacy = hass.config_entries.async_get_entry(old_id)
        _create_review_issue(
            hass,
            entry,
            findings=await async_render_findings(hass, entry),
            dropped_options=_dropped_options(legacy),
            dropped_groups=await async_render_dropped_groups(hass, entry),
            not_continued=result.not_continued,
            not_moved=not_moved,
        )
    if result.not_continued:
        _LOGGER.info("The takeover of %s left %s record(s) for the owner to review", old_id, len(result.not_continued))
    return result


def report_late_not_continued(
    hass: HomeAssistant,
    entry: LoxoneConfigEntry,
    entity_id: str,
    reason: str,
    *,
    first_list: bool = False,
) -> bool:
    """Append one late-found line to the closed report and refresh ``takeover_review``.

    Return whether the line **will be listed** (newly appended, or already
    there): ``False`` answers only the two shapes that own the row elsewhere -
    a takeover that has not finished, and (outside a controller's first list
    after the takeover) a review the owner resolved with a list that was empty
    (no accept marker, no issue), which does not reopen. ``first_list`` is the
    controller's first mood list after the takeover: that one is always
    reported, whatever became of the review (owner decision R2-H1 (a), review
    R3-H1: a clean takeover's review closes at the first scan, before any list).
    WP-B.7 review r4, finding 1: the report above runs before the first state
    push, so a mood scene the first real list does not back (the installer
    deleted the mood) was hidden from it by the scene platform's answer and
    would sit unnamed while the review is open (K-17 keeps the sweep off these
    rows), then be deleted silently once the owner resolves the review. While
    that review is open - and for every controller whose first list after the
    takeover is still unjudged (review R2-H1, :func:`judge_first_mood_list`) -
    the scene platform therefore reports here, and the owner sees the row in
    ``takeover_review`` like every other one.

    Only a report-closing takeover (``done`` or ``finished``) is written to -
    while it has not reported this does nothing and the sweeps keep ownership
    of the row. The issue is
    rebuilt by C.5's scanner (:func:`.scanner.async_schedule_review`), which
    owns ``takeover_review`` from ``done`` on: the real scan list, C.5's
    fixability and ``data`` survive the late line (review H2). An accepted
    review (marker set, issue already gone) reopens for the new line; a review
    the owner resolved with an empty list does not. Idempotent: every
    (re)subscribe re-arms the first-list sweep, and a line is listed once. The
    line format is C.3's own, :func:`_async_finish`'s ``<entity_id>: <reason>``.
    """
    record = _takeover_record(entry)
    if record is None or record.get(TAKEOVER_KEY_PHASE) not in GATE_CLOSED_PHASES:
        # Not reported (never taken over, or mid-adoption): the report above
        # owns everything. Unreachable from the scene path either way — entry.py
        # runs async_finish_after_platforms before session.start_updates(), so
        # no list can be reported here before the phase is done (review r4, D).
        # ``finished`` is included (WP-C.4 review r2, finding M4): Q2 only
        # offers finish over a closed review, so a first list that arrives
        # after the owner finished is exactly what this gate must still list.
        return False
    line = f"{entity_id}: {reason}"
    lines = list(record.get(TAKEOVER_KEY_NOT_CONTINUED, ()))
    if line in lines:
        return True  # listed already: the row is the review's, not the sweep's
    review_id = _issue_id(ISSUE_KEY_REVIEW, entry.entry_id)
    accepted = record.get(TAKEOVER_KEY_REVIEW_CLOSED) is True
    if (DOMAIN, review_id) not in ir.async_get(hass).issues and not accepted and not first_list:
        return False  # the review is resolved for real: the takeover closed and the sweep owns the row again
    lines.append(line)
    # A standing accept covered the list as it stood; this line was not in it,
    # so the accept no longer covers the review and the review reopens with the
    # new line (owner decision, WP-C.5 review round 1, question Q4).
    changes: dict[str, Any] = {TAKEOVER_KEY_NOT_CONTINUED: lines}
    if accepted:
        changes[TAKEOVER_KEY_REVIEW_CLOSED] = False
    _set_phase(hass, entry, changes)
    # C.5 owns the issue from ``done`` on: ask the scanner to rebuild it - the
    # real findings, C.5's fixability and data, never C.3's placeholder shape
    # (review H2: findings "unknown" and a lost Submit button must not survive).
    async_schedule_review(hass, entry)
    return True


def judge_first_mood_list(hass: HomeAssistant, entry: LoxoneConfigEntry, uuid_action: str) -> bool:
    """Whether this controller's first mood list after the takeover is judged now - and remember it.

    WP-C.5 review R2-H1, owner decision (a): the decision "a late line after
    Submit reopens the review" must not depend on the review still existing
    when the **first** list arrives - Submit can simply beat the list (the
    Miniserver unreachable on the takeover boot, the owner opening the repair
    quickly). Until a controller's marker is in ``data.takeover`` the scene
    platform therefore reports its unbacked adopted rows to
    :func:`report_late_not_continued` whatever the gate says - nothing an
    adopted row is deleted over goes unseen. Once the marker is set the
    normal rules stand again (open review: report; resolved: retire the row),
    so a list after a reload neither re-reports nor hides. A report-closing
    phase (``done`` **or** ``finished``, :data:`.GATE_CLOSED_PHASES`) is what
    this answers for (WP-C.4 review r2, finding M4: the gate read ``== done``,
    so the first list after a finish judged nothing and its row died unseen);
    before it the sweeps of the adoption own the rows and the marker is not
    consumed (the phase guard of :func:`report_late_not_continued` is the
    same line).
    """
    record = _takeover_record(entry)
    if record is None or record.get(TAKEOVER_KEY_PHASE) not in GATE_CLOSED_PHASES:
        return False  # plain entry, or the takeover has not reported: nothing to judge
    stored = record.get(TAKEOVER_KEY_MOOD_LISTS_JUDGED)
    judged = [item for item in stored if isinstance(item, str)] if isinstance(stored, list) else []
    token = uuid_action.lower()
    if token in judged:
        return False
    _set_phase(hass, entry, {TAKEOVER_KEY_MOOD_LISTS_JUDGED: [*judged, token]})
    return True
