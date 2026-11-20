"""The read-only automation and script scanner (WP-C.5 implements this module).

The takeover confirm step (WP-C.2) shows a dry-run count of the references the
scanner finds in automations and scripts (R8 §2.3 "Warn about …", R8 §4.3).
C.5 owns the scan and the ``takeover_review`` issue it fills; until it lands,
:func:`async_count_findings` answers ``None`` and the flow renders "unknown"
(WP-C.2 deliverable: the stub, never a guessed count). The scanner stays
read-only: it never writes to ``automations.yaml``, ``scripts.yaml`` or any
user configuration (skill takeover-migration, hard rule 6).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


async def async_count_findings(hass: HomeAssistant) -> int | None:  # noqa: ARG001 - C.5 reads the registries from hass
    """Return how many automation and script references a takeover would strand.

    ``None`` means "no answer yet" and the flow shows "unknown" instead of a
    number. WP-C.5 replaces this stub with the real scan; the flow keeps
    calling it unchanged.
    """
    return None
