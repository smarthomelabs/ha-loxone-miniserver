"""The reauth tests, exported with core PR 3 (WP-P.22c, fix round P.22c2).

The step these tests need — the reauth flow Home Assistant opens when setup
raises ``ConfigEntryAuthFailed``, and the one ``entry.async_start_reauth``
opens after close 4003 — needs ``async_step_reauth`` in ``config_flow.py``,
which PR 1's export cuts (``docs/core/export-map.yaml``, the row that ships
reauthentication), so the tests live in their own file, listed on that row:
against the PR 1 export the flow cannot start and Home Assistant surfaces
``UnknownStep`` at teardown. They came from ``tests/test_entry.py`` with
``test_dhcp.py``'s placement rule (the P.22a review blocker-1 lesson): the
runtime close-4003 test, and the setup-time reauth assertions the source's
``test_wrong_password_fails_setup_and_starts_reauth`` and
``test_fatal_auth_answers_at_setup_start_reauth`` make (P.22c2, review M1).
"""

from __future__ import annotations

from typing import Any

import pytest
from aioloxone import ConnectionState
from aioloxone.testing import FakeClient, Fault
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from .conftest import MINISERVER_SERIAL, SessionSeam, reauth_flows, setup_entry, synthetic_entry, wait_until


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


@pytest.mark.parametrize(
    ("fault", "params", "key"),
    [
        pytest.param(Fault.HTTP_STATUS, {"code": 401}, "invalid_auth", id="http-401"),
        pytest.param(Fault.CLOSE_4003, {}, "user_blocked", id="close-4003"),
        pytest.param(Fault.CLOSE_4006, {}, "user_disabled", id="close-4006"),
    ],
)
async def test_setup_auth_failure_starts_reauth(
    hass: HomeAssistant,
    fake_session: SessionSeam,
    fault: Fault,
    params: dict[str, Any],
    key: str,
) -> None:
    """Setup refused on auth -> ``SETUP_ERROR`` with its key, and one reauth flow in progress.

    The setup-time half of the source's reauth assertions (P.22c review M1):
    a ``ConfigEntryAuthFailed`` from setup must open the reauth card, not
    merely fail the entry. The faults are the ones the ported
    ``test_init.py`` uses: the in-memory fake answers the login with the same
    401 the device sends for a wrong password, and closes with the codes the
    wire answers for a blocked or disabled user.
    """
    client = FakeClient(serial=MINISERVER_SERIAL)
    client.inject(fault, **params)
    fake_session.add(client)
    entry = synthetic_entry()

    await setup_entry(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == key
    assert len(reauth_flows(hass, entry)) == 1
