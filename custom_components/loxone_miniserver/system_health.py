"""System health for the Miniserver entries, redacted (WP-B.29, card goal 2).

The System Health page is downloadable like diagnostics, so the same rule
applies (``services-and-events.md`` §4's redaction row, R7 ``diagnostics``):
**never a serial, project name or URL in the clear**. Entries are therefore
keyed by the ``entry_id`` — Home Assistant's own non-personal handle — and
the values are only what a reachable/connected/firmware question needs.
``event slots in use`` stays absent: the probe and the public session
expose no in-use count, and nothing here guesses one (the repair for a full
slot table comes from the library's ``SlotsExhausted`` event, card goal 3).

The Home Assistant 2026.11 platform shape: ``async_register(hass, register)``
(the ``async_register_info`` module function is deprecated, breaks in 2027.1
[D — ``homeassistant/components/system_health/__init__.py``]).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .health import health_state

if TYPE_CHECKING:
    from homeassistant.components.system_health import SystemHealthRegistration
    from homeassistant.core import HomeAssistant


def async_register(hass: HomeAssistant, register: SystemHealthRegistration) -> None:  # noqa: ARG001 - the platform protocol's signature
    """Register this integration's system-health info (2026.11 platform protocol)."""
    register.async_register_info(async_get_info)


async def async_get_info(hass: HomeAssistant) -> dict[str, Any]:
    """Return one redacted row per configured Miniserver entry."""
    info: dict[str, Any] = {}
    for entry in hass.config_entries.async_entries(DOMAIN):
        row: dict[str, Any] = {"reachable": entry.state is ConfigEntryState.LOADED}
        if entry.state is ConfigEntryState.LOADED:
            runtime = entry.runtime_data
            row["connected"] = runtime.connected
            probe = runtime.session.probe
            row["firmware"] = None if probe is None else probe.version
            state = health_state(entry.entry_id)
            if state is not None:
                row["reconnects"] = runtime.session.stats.reconnects
                if state.last_connected_at is not None:
                    row["connected_since"] = dt_util.as_utc(state.last_connected_at).isoformat()
        info[entry.entry_id] = row
    return info
