"""Translated exceptions for the Loxone Miniserver integration.

Every user-visible error is a Home Assistant exception carrying a
``translation_domain`` and ``translation_key`` and no message text
(pylint ``exception-not-translated``); the text lives in
``strings.json`` under ``exceptions``.
"""

from __future__ import annotations

from homeassistant.exceptions import ConfigEntryNotReady

from .const import DOMAIN


class NotImplementedYet(ConfigEntryNotReady):
    """Setup is not wired yet; ask Home Assistant to retry later.

    Raised by the WP-B.1 skeleton so the entry parks in "retry" instead of
    "error" until WP-B.3 replaces the setup.
    """

    def __init__(self) -> None:
        """Point at the translated exception text."""
        super().__init__(translation_domain=DOMAIN, translation_key="not_implemented")
