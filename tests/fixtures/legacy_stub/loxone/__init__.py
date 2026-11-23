"""Minimal stand-in for the legacy ``loxone`` integration (takeover tests only).

The real PyLoxone is not installable from the test suite and would contact a
Miniserver on setup. Rollback re-enables the legacy entry and core loads the
domain behind it [D core, ``config_entries.async_set_disabled_by`` awaits the
(entry re-)setup, 2026.11.0], so the tests install this stub instead: it
declares the entry version the frozen fixtures carry (``VERSION``/
``MINOR_VERSION`` of the config-flow handler: 5/1, so no migration runs),
loads entries without touching a network, and registers one legacy service
behind the same ``has_service`` guard the real integration uses - the guard
is why a rollback must release our compatibility aliases first (R8 §2.5
step 1), and a later test drives exactly that ordering.

Nothing here is shipped: the package lives under ``tests/fixtures`` and is
copied into a test run's temporary ``custom_components`` directory.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.core import ServiceCall

from .const import DOMAIN

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine
    from typing import Any

    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

#: The legacy command service, registered under the legacy domain only while
#: nothing else (e.g. our expiring compatibility alias) already owns the name.
SERVICE_EVENT_COMMAND = "event_websocket_command"


async def async_setup(hass: HomeAssistant, config: dict[str, object]) -> bool:
    """Set the domain up; the stub serves nothing global."""
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Load *entry* without contacting a Miniserver; register the legacy service if free."""
    if not hass.services.has_service(DOMAIN, SERVICE_EVENT_COMMAND):
        hass.services.async_register(DOMAIN, SERVICE_EVENT_COMMAND, _make_noop_handler())
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload *entry*; the service stays, as the legacy integration leaves it too."""
    return True


def _make_noop_handler() -> Callable[[ServiceCall], Coroutine[Any, Any, None]]:
    """Return a service handler that only records the call happened (never reached in these tests)."""

    async def _handle(call: ServiceCall) -> None:
        """Do nothing: a call proves the legacy domain answered."""

    return _handle
