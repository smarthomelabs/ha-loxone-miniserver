"""The lifecycle of the two issues WP-C.4 owns: ``takeover_finish`` and ``takeover_rollback``.

Both are **fixable**, entry-scoped repairs (their ids embed the new entry's
id, so a house with two Miniservers gets two independent cards —
``services-and-events.md`` §4), and both are bound to the **new** entry with
``config_entry_id=``: Home Assistant deletes them with it ("Home Assistant
deletes the issue when the config entry is removed"), so there is **no delete
loop anywhere** — not in ``async_remove_entry``, not in the finish flow, and
not here. The one delete C.4 keeps is C.3's last-resort removal of the
legacy-domain ``auth_failed`` (another integration's namespace, no
``config_entry_id`` reaches it), which lives in :mod:`.adopt`.

Conditions (R8 §2.5, the card):

* ``takeover_finish`` exists while the takeover is ``done``, the legacy entry
  still exists, nothing is linked to it any more — the same "not one
  refused device, not one entity riding it" rule C.3 applies to its
  placeholder (review 5), because removing an entry deletes everything still
  linked to it [D core, ``config_entries.py`` ``_async_clean_up``,
  2026.11.0 ``:2421-2437``] — **and** the takeover review is closed
  (:func:`.stale.takeover_review_open` false, owner decision Q2: finishing
  removes the rollback anchor, so an owner who has not read the review list
  is not offered the way to throw it away; closing the review re-runs this
  refresh and offers the card).
* ``takeover_rollback`` exists while the takeover is ``done``, the legacy
  entry exists, **and** the legacy code is installed:
  ``loader.async_get_integration(hass, "loxone")`` answers (the TrueNAS
  ``async_legacy_code_installed()`` probe, R8 §2.2). A rollback without the
  old code would leave the owner with registries no integration serves.

:func:`async_refresh_takeover_issues` re-checks both on setup **wrapped in
``ir.async_refresh_issues``** with a pattern matching only these two keys
("the refresh wraps the check, not the setup", and it "does not raise when a
platform fails or is retried later", so it never wraps
``async_forward_entry_setups`` — ``services-and-events.md`` §4). An issue
this package could not re-check — the legacy entry is there but the probe
raised something other than ``IntegrationNotFound`` (a broken custom install
the loader chokes on) — is **kept** with
:meth:`~homeassistant.helpers.issue_registry.IssuesRefresh.async_keep`, not
left to the refresh's delete.

The check runs for phases ``done`` and ``finished``; for any earlier phase it
stands back completely (``async_cancel``): C.3 owns the ``takeover_finish``
placeholder until the report has run, and deleting it mid-adoption would
punish a retried setup for a state the adoption itself creates.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from custom_components.loxone_miniserver.const import DOMAIN
from custom_components.loxone_miniserver.issues import ISSUE_DATA_ENTRY_ID
from custom_components.loxone_miniserver.stale import takeover_review_open
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.loader import IntegrationNotFound, async_get_integration

from . import (
    GATE_CLOSED_PHASES,
    TAKEOVER_DATA_KEY,
    TAKEOVER_KEY_LEGACY_ENTRY_ID,
    TAKEOVER_KEY_PHASE,
)
from .legacy import LEGACY_DOMAIN

if TYPE_CHECKING:
    from custom_components.loxone_miniserver.runtime import LoxoneConfigEntry
    from homeassistant.core import HomeAssistant

#: The two fixable keys C.4 owns. The ids embed the entry id (§4: two
#: Miniservers, two finish cards); B.29's prefix registry dispatches both
#: prefixes to the fix flows in :mod:`.repairs`.
ISSUE_KEY_FINISH: Final = "takeover_finish"
ISSUE_KEY_ROLLBACK: Final = "takeover_rollback"

#: The one pattern this module's refresh may reach, so a re-check can never
#: delete another package's keys (``services-and-events.md`` §4): exactly the
#: two keys above, entry-suffixed. It never matches ``takeover_review``,
#: ``takeover_blocked`` or ``takeover_conflict``.
ISSUE_ID_PATTERN: Final = rf"^(?:{ISSUE_KEY_FINISH}|{ISSUE_KEY_ROLLBACK})_"


def issue_id(key: str, entry_id: str) -> str:
    """Return the entry-scoped issue id of *key* (``services-and-events.md`` §4)."""
    return f"{key}_{entry_id}"


def _legacy_holds_anything(hass: HomeAssistant, legacy_entry_id: str) -> bool:
    """Whether any registry record is still linked to the legacy entry (the finish precondition)."""
    return bool(
        er.async_entries_for_config_entry(er.async_get(hass), legacy_entry_id)
        or dr.async_entries_for_config_entry(dr.async_get(hass), legacy_entry_id)
    )


async def _async_legacy_code_answers(hass: HomeAssistant) -> tuple[bool, bool]:
    """Return ``(answered, installed)`` for the legacy code probe (R8 §2.2)."""
    try:
        await async_get_integration(hass, LEGACY_DOMAIN)
    except IntegrationNotFound:
        return True, False
    except Exception:  # noqa: BLE001 - a manifest the loader chokes on is "did not answer", not "not installed"
        return False, False
    return True, True


async def async_refresh_takeover_issues(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Re-check both C.4 issues for one taken-over entry inside one refresh.

    Called at the end of setup (``entry.py``), never around the platform
    forward. On a plain (never taken-over) entry it creates nothing; it does
    still run the refresh, so the cards of a **merged rollback** — whose entry
    stays and loses its takeover record (Q4) — leave with it and not only
    with a restart.
    """
    record = entry.data.get(TAKEOVER_DATA_KEY)
    refresh = ir.async_refresh_issues(hass, DOMAIN, issue_id_pattern=ISSUE_ID_PATTERN, config_entry_id=entry.entry_id)
    with refresh:
        if not isinstance(record, dict):
            return  # plain entry: the refresh deletes any standing card, nothing is re-checked
        if record.get(TAKEOVER_KEY_PHASE) not in GATE_CLOSED_PHASES:
            refresh.async_cancel()  # mid-adoption: C.3 owns its placeholder, nothing to re-check yet
            return
        legacy_id = record.get(TAKEOVER_KEY_LEGACY_ENTRY_ID)
        legacy = hass.config_entries.async_get_entry(legacy_id) if isinstance(legacy_id, str) else None
        if legacy is None:
            return  # both conditions are false: the refresh deletes any standing card
        # Owner decision Q2 (WP-C.4 review r2): no finish card while the
        # review stands - an owner who has not read the review list must not
        # be able to throw away the rollback anchor by finishing. Submit
        # *deletes* the review issue, so the next refresh (the review flow
        # runs one when it closes) is what offers ``takeover_finish``.
        review_open = takeover_review_open(hass, entry)
        if not _legacy_holds_anything(hass, legacy.entry_id) and not review_open:
            ir.async_create_issue(
                hass,
                DOMAIN,
                issue_id(ISSUE_KEY_FINISH, entry.entry_id),
                config_entry_id=entry.entry_id,
                is_fixable=True,
                is_persistent=False,
                issue_domain=DOMAIN,
                severity=ir.IssueSeverity.WARNING,
                translation_key=ISSUE_KEY_FINISH,
                translation_placeholders={"legacy_domain": LEGACY_DOMAIN},
                data={ISSUE_DATA_ENTRY_ID: entry.entry_id},
            )
        answered, installed = await _async_legacy_code_answers(hass)
        if installed:
            ir.async_create_issue(
                hass,
                DOMAIN,
                issue_id(ISSUE_KEY_ROLLBACK, entry.entry_id),
                config_entry_id=entry.entry_id,
                is_fixable=True,
                is_persistent=False,
                issue_domain=DOMAIN,
                severity=ir.IssueSeverity.WARNING,
                translation_key=ISSUE_KEY_ROLLBACK,
                translation_placeholders={"legacy_domain": LEGACY_DOMAIN},
                data={ISSUE_DATA_ENTRY_ID: entry.entry_id},
            )
        elif not answered:
            # async_keep takes an iterable of ids; a bare str would be
            # iterated character by character and silently keep nothing.
            refresh.async_keep([issue_id(ISSUE_KEY_ROLLBACK, entry.entry_id)])


__all__ = [
    "ISSUE_ID_PATTERN",
    "ISSUE_KEY_FINISH",
    "ISSUE_KEY_ROLLBACK",
    "async_refresh_takeover_issues",
    "issue_id",
]
