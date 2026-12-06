"""The takeover's own setup errors (moved out of the core-bound ``exceptions.py`` in WP-P.20).

Both are raised by the takeover only — :class:`TakeoverBlockedError` by the
adoption guard (:mod:`.adopt`), :class:`RollbackFinishingError` by a stopped
rollback (:mod:`.rollback`) — so they live with it in the custom overlay.
"""

from __future__ import annotations

from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady


class TakeoverBlockedError(ConfigEntryError):
    """The legacy entry is still enabled; the takeover refuses to run beside it."""

    def __init__(self) -> None:
        """Point at the translated exception text."""
        super().__init__(translation_domain=DOMAIN, translation_key="takeover_blocked")


class RollbackFinishingError(ConfigEntryNotReady):
    """A stopped rollback finishes in this setup; the entry leaves with its removal.

    Raised to unwind a setup that must not forward platforms (the legacy entry
    serves the Miniserver again); the removal runs as a background task the
    moment the setup lock is free (``compat/takeover/rollback.py``, WP-C.4
    review r2, finding N2), so retrying is exactly the right thing to do for a
    moment.
    """

    def __init__(self) -> None:
        """Point at the translated exception text."""
        super().__init__(translation_domain=DOMAIN, translation_key="rollback_finishing")
