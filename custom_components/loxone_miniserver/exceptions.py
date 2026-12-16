"""Define translated setup and migration errors."""

from __future__ import annotations

from typing import Literal

from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady

from .const import DOMAIN

type AuthFailureKey = Literal["invalid_auth", "user_blocked", "user_disabled"]


class CannotConnectError(ConfigEntryNotReady):
    """Request a setup retry when the Miniserver connection fails."""

    def __init__(self) -> None:
        """Point at the translated exception text."""
        super().__init__(translation_domain=DOMAIN, translation_key="cannot_connect")


class FirmwareUnsupportedError(ConfigEntryError):
    """Reject firmware below the library's supported version."""

    def __init__(self, minimum_firmware: str) -> None:
        """Point at the translated exception text; the raise site carries the library's floor."""
        super().__init__(
            translation_domain=DOMAIN,
            translation_key="firmware_unsupported",
            translation_placeholders={"minimum_firmware": minimum_firmware},
        )


class MiniserverReplacedError(ConfigEntryError):
    """Reject a Miniserver whose serial differs from the configured serial."""

    def __init__(self) -> None:
        """Point at the translated exception text."""
        super().__init__(translation_domain=DOMAIN, translation_key="miniserver_replaced")


class UnknownEntryVersionError(ConfigEntryError):
    """Reject entries from a newer major version."""
