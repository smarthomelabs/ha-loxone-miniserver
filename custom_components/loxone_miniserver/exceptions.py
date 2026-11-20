"""Translated exceptions for the Loxone Miniserver integration.

Every user-visible error is a Home Assistant exception carrying a
``translation_domain`` and ``translation_key`` and no message text
(pylint ``exception-not-translated``); the text lives in
``strings/<lang>/exceptions.json``.

The entry setup raises these instead of the bare ``ConfigEntry*`` classes, so
the key travels with the class and no call site can forget it. None of them is
logged before it is raised: Home Assistant logs a setup failure itself (R7
``test-before-setup``).
"""

from __future__ import annotations

from typing import Literal

from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryError, ConfigEntryNotReady

from .const import DOMAIN

#: The translation keys an authentication failure can carry, one per contract
#: error class (aioloxone ``docs/contract.md`` §Errors).
type AuthFailureKey = Literal["invalid_auth", "user_blocked", "user_disabled"]


class CannotConnectError(ConfigEntryNotReady):
    """The Miniserver could not be reached or the pass failed; Home Assistant retries."""

    def __init__(self) -> None:
        """Point at the translated exception text."""
        super().__init__(translation_domain=DOMAIN, translation_key="cannot_connect")


class AuthFailedError(ConfigEntryAuthFailed):
    """The Miniserver refused the stored credentials; Home Assistant starts a reauth flow."""

    def __init__(self, key: AuthFailureKey) -> None:
        """Point at the translated text for this kind of refusal."""
        super().__init__(translation_domain=DOMAIN, translation_key=key)


class FirmwareUnsupportedError(ConfigEntryError):
    """The Miniserver runs firmware below the library's floor; a retry cannot help."""

    def __init__(self) -> None:
        """Point at the translated exception text."""
        super().__init__(translation_domain=DOMAIN, translation_key="firmware_unsupported")


class UnknownEntryVersionError(ConfigEntryError):
    """The entry was written by a newer major version of this integration."""

    def __init__(self, version: int) -> None:
        """Point at the translated text, naming the version found."""
        super().__init__(
            translation_domain=DOMAIN,
            translation_key="unknown_entry_version",
            translation_placeholders={"version": str(version)},
        )


class TakeoverBlockedError(ConfigEntryError):
    """The legacy entry is still enabled; the takeover refuses to run beside it."""

    def __init__(self) -> None:
        """Point at the translated exception text."""
        super().__init__(translation_domain=DOMAIN, translation_key="takeover_blocked")


class TakeoverConflictError(ConfigEntryError):
    """Another config entry already owns a unique id the takeover must move."""

    def __init__(self, unique_id: str) -> None:
        """Point at the translated exception text, naming the conflicting id."""
        super().__init__(
            translation_domain=DOMAIN,
            translation_key="takeover_conflict",
            translation_placeholders={"unique_id": unique_id},
        )
