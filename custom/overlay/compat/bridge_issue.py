"""The bridge notice for entries running with ``legacy_compat`` on (WP-P.20b, core plan §1.4 item 4).

The custom "bridge" release line is what carries the takeover and the
``loxone.*`` compatibility; the core integration knows none of it (D-1). While
one entry keeps the switch on it therefore gets **one** repair issue —
informational, severity warning, no fix flow — that says what ends the moment
the custom folder is removed and the core integration takes the entries over:
the ``loxone.*`` actions, the ``loxone.*`` events and the five static
attributes (D-4). Its learn-more link is the migration guide the deprecation
issue already links (:data:`~.takeover.shims.MIGRATION_URL`), not a new URL.

The lifecycle mirrors the K-49 deprecation card next door (``shims.py``):
raised on every entry setup while :func:`~.takeover.legacy.legacy_compat_enabled`
holds, and deleted by the same setup pass once the owner turns the switch
off. That pass runs twice per setup — at its very start, from the saved
options and before ``connect()``, and again in the ``after_start`` hook — so
a reload that lands in retry still honours a saved Off (P.20b review item
1). It is never raised for an entry without ``legacy_compat`` (a fresh entry
is never compat-enabled, so it only ever meets the delete branch). Entry
removal retires it on its own: the issue is bound to the config entry and
non-persistent, and Home Assistant clears those with the entry
(``helpers/issue_registry.py``,
:meth:`IssueRegistry.async_clear_config_entry`).

One card per **entry**, entry-suffixed id like every other entry-scoped key
here (two Miniservers, two cards). The id lives outside every module's refresh
pattern (:data:`.takeover.issues.ISSUE_ID_PATTERN`, ``issues.ISSUE_ID_PATTERN``),
so no re-check pass can retire it, and it retires none.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.helpers import issue_registry as ir

from .takeover.legacy import legacy_compat_enabled
from .takeover.shims import MIGRATION_URL

if TYPE_CHECKING:
    from custom_components.loxone_miniserver.runtime import LoxoneConfigEntry
    from homeassistant.core import HomeAssistant

#: The issue key: the switch's own name, so the card and the option read as one thing.
ISSUE_KEY_COMPAT_ENDS: Final = "legacy_compat_ends"


def issue_id(entry: LoxoneConfigEntry) -> str:
    """Return the entry-scoped id of *entry*'s bridge card (one per entry, §1.4 item 4)."""
    return f"{ISSUE_KEY_COMPAT_ENDS}_{entry.entry_id}"


def async_refresh_bridge_issue(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Raise the bridge card for a compat entry, retire it for every other one.

    Called twice per setup from the overlay: before the connection is
    attempted (from the saved options, so a setup that lands in
    ``ConfigEntryNotReady`` cannot keep a stale card) and again in the
    ``after_start`` hook. The raise is unconditional on a compat entry
    (``async_create_issue`` is idempotent), and the delete covers both
    closings — the owner turned the switch off (the options flow reloads, so
    setup runs again) and a fresh entry that must never carry the card.
    """
    if legacy_compat_enabled(entry):
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id(entry),
            config_entry_id=entry.entry_id,
            is_fixable=False,  # informational (core plan §1.4 item 4): no flow fixes "the bridge ends"
            is_persistent=False,  # it leaves with the entry, like the deprecation card
            issue_domain=DOMAIN,
            learn_more_url=MIGRATION_URL,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_KEY_COMPAT_ENDS,
        )
        return
    ir.async_delete_issue(hass, DOMAIN, issue_id(entry))


__all__ = ["ISSUE_KEY_COMPAT_ENDS", "async_refresh_bridge_issue", "issue_id"]
