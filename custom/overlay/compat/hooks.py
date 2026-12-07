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
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from custom_components.loxone_miniserver.extension import Extension

from .legacy_attributes import legacy_attributes_wanted
from .takeover import adopt
from .takeover.gate import takeover_review_open

if TYPE_CHECKING:
    from custom_components.loxone_miniserver.runtime import LoxoneConfigEntry
    from homeassistant.core import HomeAssistant


def _report_unbacked_mood_row(
    hass: HomeAssistant, entry: LoxoneConfigEntry, entity_id: str, *, first_list: bool
) -> None:
    """One adopted scene row the first list does not back: a ``no_plan_row`` line of the report."""
    adopt.report_late_not_continued(hass, entry, entity_id, adopt.NOT_CONTINUED_NO_PLAN_ROW, first_list=first_list)


#: What the overlay ``__init__.py`` registers (module docstring).
COMPAT_EXTENSION: Final = Extension(
    cleanup_held=takeover_review_open,
    judge_first_mood_list=adopt.judge_first_mood_list,
    report_unbacked_mood_row=_report_unbacked_mood_row,
    legacy_state_attributes=legacy_attributes_wanted,
)
