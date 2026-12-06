"""Translated exceptions for the Loxone Miniserver integration.

Every user-visible error is a Home Assistant exception carrying a
``translation_domain`` and ``translation_key`` and no message text
(pylint ``exception-not-translated``); the text lives in
``strings/<lang>/exceptions.json``.

The entry setup raises these instead of the bare ``ConfigEntry*`` classes, so
the key travels with the class and no call site can forget it; an exception
whose text names dynamic data is raised with the translated arguments at the
raise site, and its class here only names the failure for a catcher that wants
to catch it alone. None of them is logged before it is raised: Home Assistant
logs a setup failure itself (R7 ``test-before-setup``).
"""

from __future__ import annotations

from typing import Literal

from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady

from .const import DOMAIN

#: The translation keys an authentication failure can carry, one per contract
#: error class (aioloxone ``docs/contract.md`` §Errors).
type AuthFailureKey = Literal["invalid_auth", "user_blocked", "user_disabled"]


class CannotConnectError(ConfigEntryNotReady):
    """The Miniserver could not be reached or the pass failed; Home Assistant retries."""

    def __init__(self) -> None:
        """Point at the translated exception text."""
        super().__init__(translation_domain=DOMAIN, translation_key="cannot_connect")


class FirmwareUnsupportedError(ConfigEntryError):
    """The Miniserver runs firmware below the library's floor; a retry cannot help."""

    def __init__(self) -> None:
        """Point at the translated exception text."""
        super().__init__(translation_domain=DOMAIN, translation_key="firmware_unsupported")


class MiniserverReplacedError(ConfigEntryError):
    """A different Miniserver answered at the entry's address; the replaced repair re-keys it."""

    def __init__(self) -> None:
        """Point at the translated exception text."""
        super().__init__(translation_domain=DOMAIN, translation_key="miniserver_replaced")


class UnknownEntryVersionError(ConfigEntryError):
    """The entry was written by a newer major version of this integration.

    The raise site carries the translated key and the version it found; the
    class lets a catcher single out this failure (``tests/test_entry.py``).
    """


class TakeoverBlockedError(ConfigEntryError):
    """The legacy entry is still enabled; the takeover refuses to run beside it."""

    def __init__(self) -> None:
        """Point at the translated exception text."""
        super().__init__(translation_domain=DOMAIN, translation_key="takeover_blocked")


class RollbackFinishingError(ConfigEntryNotReady):
    """A stopped rollback finishes in this setup; the entry leaves with its removal.

    Raised to unwind a setup that must not forward platforms (the legacy entry
    serves the Miniserver again); the removal runs as a background task the
    moment the setup lock is free (``takeover/rollback.py``, WP-C.4 review r2,
    finding N2), so retrying is exactly the right thing to do for a moment.
    """

    def __init__(self) -> None:
        """Point at the translated exception text."""
        super().__init__(translation_domain=DOMAIN, translation_key="rollback_finishing")
