"""The takeover review gate (K-17): every registry cleanup of a taken-over entry waits for the review.

Moved out of the core-bound ``stale.py`` in WP-P.20a (fix round 2): core asks
:func:`custom_components.loxone_miniserver.stale.cleanup_held`, which answers
through the registered :mod:`~custom_components.loxone_miniserver.extension`,
and the overlay ``__init__.py`` registers :func:`takeover_review_open` there
(:mod:`..hooks`). The order is adopt → review → cleanup (``foundation.md``
§1.3, ``storage-layout.md`` §4): the first setup after an adoption must not
delete the entities of controls the owner had already removed in Loxone
Config before deciding what to keep.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.helpers import issue_registry as ir

from . import GATE_CLOSED_PHASES, ISSUE_KEY_REVIEW, TAKEOVER_DATA_KEY, TAKEOVER_KEY_PHASE

if TYPE_CHECKING:
    from custom_components.loxone_miniserver.runtime import LoxoneConfigEntry
    from homeassistant.core import HomeAssistant


def takeover_review_open(hass: HomeAssistant, entry: LoxoneConfigEntry) -> bool:
    """Whether the entry's takeover review is unresolved (the K-17 gate).

    Unresolved has two shapes, and both must hold the gate because the review
    **issue** exists from the end of :func:`.adopt.async_adopt_if_needed` on
    (the adoption writes it together with the ``adopted`` phase; the finish
    pass and C.5 only fill it in):

    * the takeover has not reached a report-closing phase - after the confirm
      step the record's phase is ``pending``, after the move it is
      ``adopted``, and the finish pass of a takeover whose legacy entry was
      removed by hand reports at that point too (WP-C.3 review r2 finding 2).
      A record in ``pending`` or ``adopted`` has not been reported at all, so
      the sweep must treat adoption as an open review even before the issue
      exists (review 1: the option sweep of ``platform_setup`` runs exactly
      there, between the adoption and the forward);
    * the ``takeover_review`` issue itself is still there. "Resolved" is its
      absence: C.5 removes it when the review list is empty, and Home
      Assistant removes entry-scoped issues with the entry
      (``services-and-events.md`` §4).

    ``finished`` (WP-C.4's finish flow) closes the phase arm like ``done``:
    the takeover ran, its report exists, and the owner removed the legacy
    entry; the issue arm still applies to it. A fresh (never taken-over)
    entry carries no takeover record and is never gated.
    """
    record = entry.data.get(TAKEOVER_DATA_KEY)
    if isinstance(record, dict) and record.get(TAKEOVER_KEY_PHASE) not in GATE_CLOSED_PHASES:
        return True
    return ir.async_get(hass).async_get_issue(DOMAIN, f"{ISSUE_KEY_REVIEW}_{entry.entry_id}") is not None
