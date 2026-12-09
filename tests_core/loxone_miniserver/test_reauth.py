"""The runtime reauth test, exported with core PR 3 (WP-P.22c).

The step this test needs — the reauth flow ``entry.async_start_reauth`` opens
after close 4003 — is cut out of PR 1's ``config_flow.py``
(``docs/core/export-map.yaml``, the row that ships reauthentication), so the
test lives in its own file, listed on that row: against the PR 1 export the
flow cannot start and Home Assistant surfaces ``UnknownStep`` at teardown.
It came from ``tests/test_entry.py`` with ``test_dhcp.py``'s placement rule
(the P.22a review blocker-1 lesson).
"""

from __future__ import annotations

from aioloxone import ConnectionState
from aioloxone.testing import Fault
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from .conftest import SessionSeam, reauth_flows, setup_entry, synthetic_entry, wait_until


async def test_user_blocked_at_runtime_starts_reauth_without_a_reconnect_storm(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """Close 4003 after setup: reauth from the callback, the entry stays loaded, unavailable, no retry.

    The callback starts the flow (``entry.async_start_reauth``); a setup
    exception raised there would do nothing (``services-and-events.md`` §4).
    The source additionally watched the dispatcher signal and the task ending;
    the in-memory fake keeps ``run()`` alive after a fatal row until the entry
    unloads, so the storm is read off the fake's own reconnect counter here.
    """
    await setup_entry(hass, synthetic_entry())
    entry = fake_session.entries[-1]
    runtime = entry.runtime_data
    fake_session.fake.inject(Fault.CLOSE_4003)
    await wait_until(lambda: runtime.session.state is ConnectionState.AUTH_REQUIRED)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert runtime.connected is False
    assert len(reauth_flows(hass, entry)) == 1
    assert runtime.session.stats.reconnects == 0  # stopped on the fatal row, no second pass
