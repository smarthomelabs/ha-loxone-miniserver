"""Config-flow handler of the legacy stub: the version contract and nothing else.

``ConfigEntry.async_migrate`` ends the setup with ``Flow handler not found``
when the domain has no registered handler [D core, ``config_entries.py``,
2026.11.0 ``:1295-1300``], so the stub registers one carrying the exact
version the frozen takeover fixtures were written with (5/1): major and minor
both match and no migration runs (``:1308-1311``). No flow step is reachable
from the tests.
"""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DOMAIN


class LegacyStubFlow(ConfigFlow, domain=DOMAIN):
    """The legacy ``loxone`` flow handler, present for the version check only."""

    VERSION = 5
    MINOR_VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Refuse to set anything up: this stub is loaded by the takeover tests, never configured."""
        return self.async_abort(reason="not_available")
