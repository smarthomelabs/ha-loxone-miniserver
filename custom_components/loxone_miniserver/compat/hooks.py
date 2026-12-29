"""The custom build's answers to the core seams (:mod:`custom_components.loxone_miniserver.extension`).

The overlay ``__init__.py`` registers :data:`COMPAT_EXTENSION` when Home
Assistant imports the package, before any platform or flow module runs, so
the core-bound modules read the takeover's judgements without importing this
package (WP-P.20a fix round 2, ``tests/test_core_standalone.py``):

* ``cleanup_held`` - the takeover review gate (:func:`.takeover.gate.takeover_review_open`);
* ``judge_first_mood_list`` and ``report_unbacked_mood_row`` - a controller's
  first mood list after a takeover is reported, never deleted (WP-C.5 review
  R2-H1), as ``no_plan_row`` lines of the takeover report;
* ``legacy_state_attributes`` - the five static attributes of a taken-over
  entry with ``legacy_compat`` on (:func:`.legacy_attributes.legacy_attributes_wanted`).
* ``after_platforms`` / ``after_start`` - the two setup steps the core
  ``async_setup_entry`` runs inside its error mapping (WP P.23a2, review M1):
  the takeover's "not continued" report before the first push update, and the
  compat start (scanner, takeover issues, alias re-check, legacy event
  bridge, bridge card) after it;
* ``diagnostics`` - how far the takeover got, with the number of records on
  each of its lists (the lists themselves name entity ids and stay home).

The two steps live here, not in the overlay ``__init__.py``, because this
module is what registers them; importing the takeover siblings at the top is
safe - the overlay ``__init__.py`` imports ``compat.takeover`` and
``compat.bridge_issue`` before it imports this module.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from custom_components.loxone_miniserver.extension import Extension

from .bridge_issue import async_refresh_bridge_issue
from .legacy_attributes import legacy_attributes_wanted
from .takeover import (
    CONF_LEGACY_COMPAT,
    TAKEOVER_DATA_KEY,
    TAKEOVER_KEY_COLLISIONS,
    TAKEOVER_KEY_DROPPED_GROUPS,
    TAKEOVER_KEY_NOT_CONTINUED,
    TAKEOVER_KEY_NOT_MOVED,
    TAKEOVER_KEY_PHASE,
    TAKEOVER_KEY_REVIEW_CLOSED,
    TAKEOVER_KEY_VARIANT,
    adopt,
)
from .takeover import issues as takeover_issues
from .takeover import scanner as takeover_scanner
from .takeover.gate import takeover_review_open
from .takeover.shims import async_note_legacy_entry, async_setup_legacy_event_bridge

if TYPE_CHECKING:
    from collections.abc import Mapping

    from custom_components.loxone_miniserver.runtime import LoxoneConfigEntry
    from homeassistant.core import HomeAssistant


def _report_unbacked_mood_row(
    hass: HomeAssistant, entry: LoxoneConfigEntry, entity_id: str, *, first_list: bool
) -> None:
    """One adopted scene row the first list does not back: a ``no_plan_row`` line of the report."""
    adopt.report_late_not_continued(hass, entry, entity_id, adopt.NOT_CONTINUED_NO_PLAN_ROW, first_list=first_list)


async def _after_platforms(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """After the platform forward: the takeover's "not continued" report and the phase close (WP-C.3)."""
    await adopt.async_finish_after_platforms(hass, entry, entry.runtime_data.plan)


async def _after_start(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """After the core start: scanner, takeover issues, bridge card, alias re-check, legacy event bridge."""
    # WP-C.5: the takeover scan (no-op on a plain entry); its first pass
    # waits for Home Assistant to be started, so no config is read yet.
    await takeover_scanner.async_setup_scanner(hass, entry)
    # WP-C.4: the finish/rollback cards, re-checked on every setup inside
    # their own issue refresh - the refresh wraps the check, never the
    # platform forward (services-and-events.md §4). No-op on a plain entry.
    await takeover_issues.async_refresh_takeover_issues(hass, entry)
    # WP-C.6 compat shims last (nothing after them may fail the setup): the
    # alias re-check covers a foreign `loxone` entry that unloaded since the
    # last check, and the bridge starts the legacy events / inbound
    # listeners for a taken-over entry whose option is on.
    async_note_legacy_entry(hass, entry.entry_id)
    await async_setup_legacy_event_bridge(hass, entry)
    # WP-P.20b (core plan §1.4 item 4): the bridge card for a compat entry —
    # what ends when the custom folder goes; retired by the same pass when
    # the switch is off. Raising an issue cannot fail the setup.
    async_refresh_bridge_issue(hass, entry)


def _diagnostics(entry: LoxoneConfigEntry) -> Mapping[str, Any]:
    """Return the takeover's phase, variant, compatibility switch and list sizes, if the entry took anything over."""
    record = entry.data.get(TAKEOVER_DATA_KEY)
    if not isinstance(record, dict):
        return {}
    return {
        "takeover": {
            "phase": record.get(TAKEOVER_KEY_PHASE),
            "variant": record.get(TAKEOVER_KEY_VARIANT),
            "review_closed": record.get(TAKEOVER_KEY_REVIEW_CLOSED) is True,
            "legacy_compat": bool(entry.options.get(CONF_LEGACY_COMPAT, True)),
            "counts": {
                key: len(record.get(key) or ())
                for key in (
                    TAKEOVER_KEY_COLLISIONS,
                    TAKEOVER_KEY_DROPPED_GROUPS,
                    TAKEOVER_KEY_NOT_CONTINUED,
                    TAKEOVER_KEY_NOT_MOVED,
                )
            },
        }
    }


#: What the overlay ``__init__.py`` registers (module docstring).
COMPAT_EXTENSION: Final = Extension(
    cleanup_held=takeover_review_open,
    judge_first_mood_list=adopt.judge_first_mood_list,
    report_unbacked_mood_row=_report_unbacked_mood_row,
    legacy_state_attributes=legacy_attributes_wanted,
    after_platforms=_after_platforms,
    after_start=_after_start,
    diagnostics=_diagnostics,
)
