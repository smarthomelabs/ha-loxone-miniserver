"""Takeover from the legacy ``loxone`` domain (WP-C.*).

WP-B.3 shipped the setup hooks, WP-C.1 the reader (:mod:`.legacy`) and fixtures,
WP-C.2 the config-flow steps (:mod:`.flow`); WP-C.3 fills :mod:`.adopt` (the
adoption engine, :func:`async_adopt_if_needed` and
:func:`async_finish_after_platforms`) and :mod:`.store` (the pre-takeover
snapshot). WP-C.4 owns the finish and rollback flows, WP-C.5 the scanner
content, WP-C.6 the shims.
"""

from __future__ import annotations

from typing import Final

#: The key of the takeover record written into the new entry's ``data``
#: (R8 §2.3): ``{legacy_entry_id, variant, phase}``. C.2 writes it with
#: :data:`TAKEOVER_PHASE_PENDING`; C.3 advances ``phase`` at adoption.
TAKEOVER_DATA_KEY: Final = "takeover"
#: The option of a taken-over entry that keeps the legacy events, the ``loxone.*``
#: aliases and the five static state attributes (WP-C.6, D11: default on). Moved
#: here from the core-bound ``const.py`` in WP-P.20; the stored key is unchanged.
CONF_LEGACY_COMPAT: Final = "legacy_compat"
#: The stored id of the legacy entry this entry was taken over from.
TAKEOVER_KEY_LEGACY_ENTRY_ID: Final = "legacy_entry_id"
#: The :class:`~.legacy.Variant` value that wrote the legacy entry.
TAKEOVER_KEY_VARIANT: Final = "variant"
#: How far the adoption has come.
TAKEOVER_KEY_PHASE: Final = "phase"
#: The UTC moment adoption completed, written by C.3; C.6's deprecation timing
#: reads it (card step 7).
TAKEOVER_KEY_ADOPTED_AT: Final = "adopted_at"
#: The "not continued" records of a finished adoption (step 7), each
#: ``"<entity id>: <reason key>"``; also listed in ``takeover_review``.
TAKEOVER_KEY_NOT_CONTINUED: Final = "not_continued"
#: Records the adoption refused to move (guards, foreign owners), each
#: ``"<record id>: <reason>"``; a ``done`` takeover never retries them —
#: the next boot returns at the phase guard, so this list is what the last
#: adoption decided and it never shrinks by itself (WP-C.3 review r2 finding 4).
TAKEOVER_KEY_NOT_MOVED: Final = "not_moved"
#: K-50/K-12 collisions settled in favour of the taken-over record, each
#: naming the removed fresh record; history - the removal stands even after
#: the boot that resolved it (``storage-layout.md`` §4: a review finding).
TAKEOVER_KEY_COLLISIONS: Final = "collisions"
#: Written by C.5's review fix flow when the owner accepted the "not
#: continued" notices; those records then no longer hold the review open
#: (scan findings and unmoved records still do).
TAKEOVER_KEY_REVIEW_CLOSED: Final = "review_closed"
#: The stored options the takeover did not carry over (``storage-layout.md``
#: §1), written once by the adoption while the legacy entry still exists so
#: the review can still name them after the finish removed it and a restart
#: cleared the issue's placeholders (WP-C.5 review M4; the late-line record
#: of WP-B.7 review r5 is the same pattern).
TAKEOVER_KEY_DROPPED_OPTIONS: Final = "dropped_options"
#: The lower-cased ``uuidAction`` of every lighting controller whose **first
#: mood list after the takeover** the scene platform has judged (WP-C.5 review
#: R2-H1, owner decision option a): until a controller is in here the first
#: list reports its unbacked adopted rows to the review instead of deleting
#: them, whatever the review's shape; written by ``scene`` through
#: :func:`.adopt.judge_first_mood_list` and read from ``data.takeover``,
#: so it survives restarts.
TAKEOVER_KEY_MOOD_LISTS_JUDGED: Final = "mood_lists_judged"
#: The Home Assistant release the adoption ran on, written by the adoption
#: beside ``adopted_at`` (WP-C.6 review L4, owner call on report §7.1): the
#: K-49 compatibility window counts minor releases from the takeover, so the
#: clock starts whether or not ``legacy_compat`` was ever on. C.6's compat
#: boot still fills it in for records adopted by older builds, and a record
#: without it gets no deprecation issue.
TAKEOVER_KEY_HA_VERSION: Final = "ha_version"
#: The ``group.loxone_*`` states the adoption found live when it ran
#: (``services-and-events.md`` §5, D8), written once next to
#: :data:`TAKEOVER_KEY_DROPPED_OPTIONS` (WP-C.5 review R2-L5): service-built
#: groups live in no registry and persist no state, so without this snapshot
#: their lines die with the boot the legacy integration last served them.
TAKEOVER_KEY_DROPPED_GROUPS: Final = "dropped_groups"
#: ``"true"`` when the record was written onto an entry that existed **before**
#: the takeover (the merge path): the rollback moves the legacy records back
#: but keeps that entry — it was the owner's own before any takeover existed
#: (WP-C.4 review r2, owner decision Q4). Absent = the entry is the takeover's
#: own and the rollback removes it (step 6).
TAKEOVER_KEY_MERGED_ENTRY: Final = "merged_entry"
#: The legacy entry's ``disabled_by`` as the takeover flow found it, spelled
#: like the config-entry disablers (``"user"``); only written when the entry
#: was already disabled. The rollback restores it instead of switching the
#: owner's old entry back on against their choice (WP-C.4 review r2, finding
#: L6, owner decision Q4). Absent = the legacy entry was enabled and the
#: rollback enables it again as before.
TAKEOVER_KEY_LEGACY_DISABLED_BY: Final = "legacy_disabled_by"
#: Written by the flow (WP-C.2); read by the adoption engine (WP-C.3).
TAKEOVER_PHASE_PENDING: Final = "pending"
#: Written by the adoption (WP-C.3) before the platforms set up; the "not
#: continued" report of :func:`async_finish_after_platforms` is the only step
#: that may still be missing at this point, which is what makes a crash between
#: the two steps recoverable (R8 §2.3 "Idempotency").
TAKEOVER_PHASE_ADOPTED: Final = "adopted"
#: Written by :func:`async_finish_after_platforms` (WP-C.3); the guard of both
#: entry points returns on it, so a second boot changes nothing (R8 §2.3).
TAKEOVER_PHASE_DONE: Final = "done"
#: Written by the finish fix flow (WP-C.4) after it removed the legacy entry.
#: Terminal like ``done`` for every gate: the sweeps and the scanner treat it
#: exactly like ``done`` — the takeover ran, the owner finished it (R8 §2.5).
TAKEOVER_PHASE_FINISHED: Final = "finished"
#: Written by the rollback (WP-C.4) on the **new** entry just before it
#: re-enables the legacy entry. The exact string is a frozen interface: the
#: bridge release 1.2.0 (WP-C.8) refuses to set up a legacy entry a taken-over
#: ``loxone_miniserver`` entry points at unless that entry's phase is
#: ``"rollback"`` (R8 §2.6 row 3); keep this spelling.
TAKEOVER_PHASE_ROLLBACK: Final = "rollback"

#: The phases that close every "the takeover is still in flight" gate:
#: ``done`` (the report has run, :func:`async_finish_after_platforms`) and
#: ``finished`` (WP-C.4's finish flow removed the legacy entry). Both live
#: here because the stale sweep, the option sweep and C.5's scanner all read
#: them, and each of those imports this module, not each other.
GATE_CLOSED_PHASES: Final = frozenset({TAKEOVER_PHASE_DONE, TAKEOVER_PHASE_FINISHED})

#: The review issue C.3 opens and C.5 fills and resolves, entry-suffixed by
#: both (``services-and-events.md`` §4: several Miniservers can raise it).
#: Defined here, not in :mod:`.adopt`: :mod:`.scanner` owns the issue from C.5
#: on and :mod:`.adopt` calls into the scanner, so the constant in either
#: module would make the other a circular import.
ISSUE_KEY_REVIEW: Final = "takeover_review"
#: The stored options the takeover drops (``storage-layout.md`` §1 "Dropped
#: keys"); the review names the ones the legacy entry actually stores.
DROPPED_OPTION_KEYS: Final = ("generate_groups", "generate_scenes_delay", "hvac_auto_mode", "verify_ssl")
#: The literal earlier releases stored in the takeover record for "no dropped
#: options". New records store an empty string (language-independent); the
#: review reads this old value as empty and renders the translated
#: ``common.takeover_review_none`` instead. The record itself is never
#: rewritten for it.
LEGACY_NONE_TEXT: Final = "none"

from .adopt import AdoptionResult, async_adopt_if_needed, async_finish_after_platforms  # noqa: E402

__all__ = [
    "DROPPED_OPTION_KEYS",
    "GATE_CLOSED_PHASES",
    "ISSUE_KEY_REVIEW",
    "LEGACY_NONE_TEXT",
    "TAKEOVER_DATA_KEY",
    "TAKEOVER_KEY_ADOPTED_AT",
    "TAKEOVER_KEY_COLLISIONS",
    "TAKEOVER_KEY_DROPPED_GROUPS",
    "TAKEOVER_KEY_DROPPED_OPTIONS",
    "TAKEOVER_KEY_HA_VERSION",
    "TAKEOVER_KEY_LEGACY_DISABLED_BY",
    "TAKEOVER_KEY_LEGACY_ENTRY_ID",
    "TAKEOVER_KEY_MERGED_ENTRY",
    "TAKEOVER_KEY_MOOD_LISTS_JUDGED",
    "TAKEOVER_KEY_NOT_CONTINUED",
    "TAKEOVER_KEY_NOT_MOVED",
    "TAKEOVER_KEY_PHASE",
    "TAKEOVER_KEY_REVIEW_CLOSED",
    "TAKEOVER_KEY_VARIANT",
    "TAKEOVER_PHASE_ADOPTED",
    "TAKEOVER_PHASE_DONE",
    "TAKEOVER_PHASE_FINISHED",
    "TAKEOVER_PHASE_PENDING",
    "TAKEOVER_PHASE_ROLLBACK",
    "AdoptionResult",
    "async_adopt_if_needed",
    "async_finish_after_platforms",
]
