"""Takeover from the legacy ``loxone`` domain (WP-C.*); WP-B.3 ships the setup hook only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from custom_components.loxone_miniserver.runtime import LoxoneConfigEntry
    from homeassistant.core import HomeAssistant

#: The key of the takeover record written into the new entry's ``data``
#: (R8 §2.3): ``{legacy_entry_id, variant, phase}``. C.2 writes it with
#: :data:`TAKEOVER_PHASE_PENDING`; C.3 advances ``phase`` at adoption.
TAKEOVER_DATA_KEY: Final = "takeover"
#: The stored id of the legacy entry this entry was taken over from.
TAKEOVER_KEY_LEGACY_ENTRY_ID: Final = "legacy_entry_id"
#: The :class:`~.legacy.Variant` value that wrote the legacy entry.
TAKEOVER_KEY_VARIANT: Final = "variant"
#: How far the adoption has come.
TAKEOVER_KEY_PHASE: Final = "phase"
#: Written by the flow (WP-C.2); read by the adoption engine (WP-C.3).
TAKEOVER_PHASE_PENDING: Final = "pending"


async def async_adopt_if_needed(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:  # noqa: ARG001
    """Adopt a legacy entry's devices and entities before the platforms set up.

    Filled by WP-C.3. Called once per setup, after ``session.connect()`` and
    before the hub device is registered (``foundation.md`` §3 setup order), so an
    adoption can rewrite the legacy identifiers before anything claims them.
    """
    return
