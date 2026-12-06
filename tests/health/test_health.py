"""The health pass: ``/jdev/sys/info`` sensors, the poll timer, the tracked facts (WP-B.29).

Real ``hass``, the library's fake. The fake's ``sys_info_text`` knob answers
``/jdev/sys/info`` with one synthetic reply reporting four known children
(``WatchdogWarnings``, ``AuthErrors``, ``RebootReason``, ``SDerrors``,
``MaxHeap``) and one unknown child (``QuantumFlux``, ``LC-A.12-6``: diagnostics
content, never an entity). The frozen keys of ``health.py`` decide the entity
ids, so ``SDerrors`` grows ``<serial>-health_sd_errors``, not
``…-health_sderrors`` (``sensor.md`` §8.1).
"""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import TYPE_CHECKING, Final

import pytest
from aioloxone.testing import Fault
from custom_components.loxone_miniserver import health
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed
from tests.conftest import FAKE_SERIAL
from tests.helpers import wait_until

if TYPE_CHECKING:
    from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import FakeConfigFactory, SetupIntegration

#: One synthetic reply: known children with counters and one child the pinned
#: library has never heard of. The name and IP are synthetic; no house data.
SYS_INFO: Final = (
    '\ufeff<?xml version="1.0" encoding="utf-8"?>'
    '<MiniserverInfo Version="14.0.0.0" ContentVersion="1" Boot="0" Load="0"'
    ' IP="127.0.0.1" Name="Synthetic Box">'
    '<WatchdogWarnings n="2"/><AuthErrors n="0"/><RebootReason n="7"/>'
    '<SDerrors n="3"/><MaxHeap n="1024"/><QuantumFlux n="1"/>'
    "</MiniserverInfo>"
)


@pytest.fixture
def loxone_fake_config(loxone_fake_config_factory: FakeConfigFactory) -> FakeMiniserverConfig:
    """The suite's fake serving the synthetic health reply above."""
    return loxone_fake_config_factory(sys_info_text=SYS_INFO)


def _reads(harness: MiniserverHarness) -> int:
    """How many ``/jdev/sys/info`` requests reached the fake."""
    return sum(1 for sent in harness.sent if sent.route == "jdev/sys/info")


def _entity_id(hass: HomeAssistant, key: str) -> str | None:
    """The sensor whose unique id carries the frozen key ``key``."""
    return er.async_get(hass).async_get_entity_id(Platform.SENSOR.value, DOMAIN, f"{FAKE_SERIAL}-health_{key}")


def _sensor_id(hass: HomeAssistant, key: str) -> str:
    """The same lookup for a key the test has proven present; raises instead of typing ``None`` away."""
    entity_id = _entity_id(hass, key)
    assert entity_id is not None
    return entity_id


async def test_reported_children_grow_frozen_key_sensors(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """A reported known child grows its frozen-key entity; an unreported or unknown one grows none."""
    await setup_integration(hass, mock_config_entry)
    await wait_until(lambda: _reads(loxone_harness) >= 1)
    # the reply is a device read (library L.1): its arrival on the socket is not
    # implied by the request count, so wait for the children it must have grown.
    await wait_until(
        lambda: all(_entity_id(hass, key) is not None for key in ("reboot_reason", "watchdog_warnings", "sd_errors"))
    )
    await hass.async_block_till_done()
    registry = er.async_get(hass)

    reboot = _entity_id(hass, "reboot_reason")
    watchdog = _entity_id(hass, "watchdog_warnings")
    assert reboot is not None
    assert watchdog is not None
    reboot_row = registry.async_get(reboot)
    watchdog_row = registry.async_get(watchdog)
    assert reboot_row is not None
    assert watchdog_row is not None
    # the tag "SDerrors" lands on the frozen module name, not the live tag
    assert _entity_id(hass, "sd_errors") is not None
    assert _entity_id(hass, "sd_locks") is None  # a key the box did not answer for: no entity
    assert _entity_id(hass, "quantum_flux") is None  # unknown child: never an entity (LC-A.12-6)

    assert reboot_row.disabled_by is None  # reboot reason is the one enabled sensor
    assert watchdog_row.disabled_by is er.RegistryEntryDisabler.INTEGRATION

    reboot_state = hass.states.get(reboot)
    assert reboot_state is not None
    assert reboot_state.state == "7"  # a counter is the value (sensor.md §8.1)
    state = health.health_state(mock_config_entry)
    assert state is not None
    assert state.unknown_children == ("QuantumFlux",)
    assert state.sys_info is not None
    assert state.sys_info.version == "14.0.0.0"


async def test_the_pass_polls_at_the_frozen_interval_only(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """One read at the connect pass, none before the interval, one once it has passed (D20)."""
    await setup_integration(hass, mock_config_entry)
    await wait_until(lambda: _reads(loxone_harness) == 1)

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=14))
    await hass.async_block_till_done()
    assert _reads(loxone_harness) == 1  # a 30-second poll would have read several times by now

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=15, seconds=30))
    await wait_until(lambda: _reads(loxone_harness) == 2)


async def test_the_pass_refetches_after_a_reconnect(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """A lost connection is remembered with its close code; the next CONNECTED runs one pass (D20)."""
    await setup_integration(hass, mock_config_entry)
    await wait_until(lambda: _reads(loxone_harness) == 1)

    loxone_harness.inject(Fault.CLOSE_CODE, code=1011)
    await wait_until(lambda: _reads(loxone_harness) == 2)

    state = health.health_state(mock_config_entry)
    assert state is not None
    assert state.last_close_code == 1011  # from the public ConnectionChanged.close_code
    assert state.last_connected_at is not None


async def test_a_moving_counter_writes_to_its_sensor(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """A pass that reports a new value updates the sensor; an unchanged one writes nothing new."""
    await setup_integration(hass, mock_config_entry)
    await wait_until(lambda: _reads(loxone_harness) == 1)
    # wait for the first reply to be served, not just for its request (L.1 made
    # ``/jdev/sys/info`` a device read whose answer comes back asynchronously).
    await wait_until(lambda: _entity_id(hass, "reboot_reason") is not None)
    await hass.async_block_till_done()
    reboot = _sensor_id(hass, "reboot_reason")

    def reboot_state() -> str:
        state = hass.states.get(reboot)
        return "" if state is None else state.state

    assert reboot_state() == "7"

    loxone_harness.fake.set_sys_info(SYS_INFO.replace('<RebootReason n="7"/>', '<RebootReason n="9"/>'))
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=15, seconds=30))
    await wait_until(lambda: reboot_state() == "9")

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=15, seconds=30))
    await wait_until(lambda: _reads(loxone_harness) == 3)
    assert reboot_state() == "9"  # unchanged: stored, not rewritten


async def test_a_second_kick_during_a_running_pass_schedules_one_rerun(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Review round 1, finding 8 (LOW): a CONNECTED landing mid-pass must not be swallowed.

    A reconnect during a slow ``/jdev/sys/info`` (HTTP timeout on hardware)
    has to lead to exactly one more pass — the standing
    ``event_slots_exhausted`` issue clears through it, so swallowing the
    kick would let it linger until the 15-minute timer.
    """
    import asyncio

    await setup_integration(hass, mock_config_entry)
    await wait_until(lambda: _reads(loxone_harness) == 1)

    gate = asyncio.Event()
    calls: list[int] = []
    real = mock_config_entry.runtime_data.session.sys_info

    async def slow_sys_info() -> str:
        calls.append(1)
        await gate.wait()
        text: str = await real()
        return text

    monkeypatch.setattr(mock_config_entry.runtime_data.session, "sys_info", slow_sys_info)
    monitor = mock_config_entry.runtime_data.health  # the pass owner, exercised as the events drive it

    monitor.kick()  # a pass now in flight, blocked in the read
    await wait_until(lambda: len(calls) == 1)
    monitor.kick()  # the reconnect lands while it is still running
    gate.set()
    await wait_until(lambda: len(calls) == 2)  # swallowed kick: this never grows
    await hass.async_block_till_done()
    assert len(calls) == 2  # one rerun, not a loop: a kick after a quiet pass adds none


async def test_a_401_on_the_health_read_starts_no_reauth_and_keeps_the_entry(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Review round 1, finding 5: a refused health read is an error row — never a reauth, never an issue.

    The endpoint's token auth is not the login (``LC-L.1-1`` open): a 401
    here must not pull the session's credentials into doubt. The entry
    stays loaded and connected, no ``SOURCE_REAUTH`` flow opens and the
    issue registry stays empty; only ``last_errors`` learns of it.
    """
    from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
    from homeassistant.helpers import issue_registry as ir

    await setup_integration(hass, mock_config_entry)
    await wait_until(lambda: _reads(loxone_harness) == 1)

    loxone_harness.inject(Fault.HTTP_STATUS, code=401, path="/jdev/sys/info")  # exactly the health read, not keepalive

    def kinds() -> list[str]:
        state = health.health_state(mock_config_entry)
        return [] if state is None else [kind for _moment, kind in state.last_errors]

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=15, seconds=30))
    await wait_until(lambda: "LoxoneInvalidCredentialsError" in kinds())  # the row, a class name only
    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert mock_config_entry.runtime_data.connected
    reauth = [
        f
        for f in hass.config_entries.flow.async_progress_by_handler(DOMAIN)
        if f["context"].get("source") == SOURCE_REAUTH
    ]
    assert reauth == []
    assert [i.issue_id for i in ir.async_get(hass).issues.values() if i.domain == DOMAIN] == []


async def test_a_broken_reply_is_recorded_as_an_error_row(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """A reply that refuses to parse leaves the last good facts standing and notes the kind (diagnostics' last N)."""
    await setup_integration(hass, mock_config_entry)
    await wait_until(lambda: _reads(loxone_harness) == 1)
    await hass.async_block_till_done()
    # Do not move the clock before the first reply was served and parsed
    # (review R2-L3): a reply still in flight at the jump takes the read's own
    # timeout and notes LoxoneTimeoutError where this test asserts the
    # protocol kind (observed 3 of 3 with a 50 ms reply delay in the fake).
    await wait_until(
        lambda: (state := health.health_state(mock_config_entry)) is not None and state.sys_info is not None
    )

    loxone_harness.fake.set_sys_info("this is not xml")
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=15, seconds=30))
    await wait_until(lambda: _reads(loxone_harness) == 2)

    state = health.health_state(mock_config_entry)
    # the second reply is parsed when it arrives, not when it was requested
    # (library L.1 made the read asynchronous): wait for the noted refusal.
    await wait_until(lambda: bool((state := health.health_state(mock_config_entry)) and state.last_errors))
    assert state is not None
    assert state.last_errors, "the pass must note the refusal"
    kind = state.last_errors[-1][1]
    assert kind == "LoxoneProtocolError"  # a class name, never an error text
    assert "not xml" not in str(state.last_errors)  # nothing of the reply body rides along
    assert state.sys_info is not None
    assert state.sys_info.version == "14.0.0.0"  # the last good reply stays


# ---------------------------------------------------------------- refusal (WP-H.1, LC-L.1-1)


def _traceback_depth(err: BaseException | None) -> int:
    assert err is not None
    depth, tb = 0, err.__traceback__
    while tb is not None:
        depth, tb = depth + 1, tb.tb_next
    return depth


async def _assert_each_pass_fails_fresh(hass: HomeAssistant, coordinator: DataUpdateCoordinator[object]) -> None:
    """Every later pass of a standing refusal raises a fresh exception.

    A stored exception re-raised would grow its traceback by one pass's frames
    each time, without bound (P.2b re-review M-5).
    """
    first = coordinator.last_exception
    depths = [_traceback_depth(first)]
    for minutes in (31, 46, 61):
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=minutes, seconds=30))
        await hass.async_block_till_done()
        depths.append(_traceback_depth(coordinator.last_exception))
    assert coordinator.last_exception is not first
    assert len(set(depths)) == 1, depths


async def test_a_refused_health_read_degrades_the_sensors_and_raises_one_repair(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Owner decision (WP-H.1, from LC-L.1-1 [O]): a refused read degrades cleanly.

    On the owner's Gen 1 (fw 17.3.11.10) the app token is refused
    ``/jdev/sys/info`` with LL Code 403; the fake answers that way through
    ``set_read_refusal`` (WP-L.3). The health sensors go **unavailable** (not
    unknown), the refusal is logged once at warning without a stack trace, one
    repair issue names it, no reauth starts, and the first read that succeeds
    after a reconnect clears both again.
    """
    caplog.set_level(logging.WARNING, logger="custom_components.loxone_miniserver.health")
    await setup_integration(hass, mock_config_entry)
    await wait_until(lambda: _entity_id(hass, "reboot_reason") is not None)
    await hass.async_block_till_done()
    reboot = _sensor_id(hass, "reboot_reason")

    def reboot_state() -> str:
        state = hass.states.get(reboot)
        return "" if state is None else state.state

    assert reboot_state() == "7"

    loxone_harness.fake.set_read_refusal(403)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=15, seconds=30))
    await wait_until(lambda: (state := health.health_state(mock_config_entry)) is not None and state.sys_info_refused)

    assert reboot_state() == STATE_UNAVAILABLE  # unavailable, not unknown, not an error
    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert mock_config_entry.runtime_data.connected
    assert hass.config_entries.flow.async_progress_by_handler(DOMAIN) == []  # never a reauth for this
    key = f"sys_info_refused_{mock_config_entry.entry_id}"
    live = {issue.issue_id: issue for issue in ir.async_get(hass).issues.values() if issue.domain == DOMAIN}
    assert key in live
    assert live[key].translation_key == "sys_info_refused"
    assert live[key].config_entry_id == mock_config_entry.entry_id
    refusal_lines = [record for record in caplog.records if "/jdev/sys/info" in record.getMessage()]
    assert len(refusal_lines) == 1  # once, not every pass
    assert refusal_lines[0].levelno == logging.WARNING
    assert "Traceback" not in caplog.text
    # the refusal is the coordinator's honest failure signal (audit M6:
    # ``UpdateFailed``); its first pass is parked so the base's generic error
    # line never doubles the episode's one warning
    health_coordinator = mock_config_entry.runtime_data.health
    assert health_coordinator is not None
    assert health_coordinator.last_update_success is False
    # the episode owns its one line: the coordinator adds no generic
    # "Error fetching ... data" line on top of the refusal warning
    assert not [r for r in caplog.records if "Error fetching" in r.getMessage()]

    caplog.set_level(logging.DEBUG, logger="custom_components.loxone_miniserver.coordinator")
    passes = len([r for r in caplog.records if "Finished fetching" in r.getMessage()])
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=15, seconds=30))
    await hass.async_block_till_done()  # a later pass repeats neither the log nor the issue
    assert len([record for record in caplog.records if "/jdev/sys/info" in record.getMessage()]) == 1
    assert key in {i.issue_id for i in ir.async_get(hass).issues.values() if i.domain == DOMAIN}
    # audit P.2 minor 1: the later pass still fails while the refusal stands, so
    # the base logs no false "data recovered" line and no generic error either
    assert health_coordinator.last_update_success is False
    assert not [r for r in caplog.records if "recovered" in r.getMessage()]
    assert not [r for r in caplog.records if "Error fetching" in r.getMessage()]
    assert len([r for r in caplog.records if "Finished fetching" in r.getMessage()]) > passes  # a pass ran

    await _assert_each_pass_fails_fresh(hass, health_coordinator)

    loxone_harness.fake.set_read_refusal(None)
    loxone_harness.inject(Fault.CLOSE_CODE, code=1011)  # the reconnect re-reads
    await wait_until(lambda: reboot_state() == "7")
    assert health_coordinator.last_update_success is True  # the failure is cleared
    await wait_until(lambda: key not in {i.issue_id for i in ir.async_get(hass).issues.values() if i.domain == DOMAIN})


async def test_a_read_refused_from_the_start_grows_no_sensor_and_backs_off(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The refusal is read once and then backed off until a reconnect; the rest of the pass keeps running.
    The refusal rides the token's rights (LC-L.1-1 [O]: the same user under
    basic auth serves the XML), so the timer re-asking every 15 minutes would
    only spam a device that cannot answer it differently. The structure
    download rides the authenticated socket, not the refused token form, so
    the entry loads and only the health read degrades.
    """
    loxone_harness.fake.set_read_refusal(403)
    await setup_integration(hass, mock_config_entry)
    await wait_until(lambda: (state := health.health_state(mock_config_entry)) is not None and state.sys_info_refused)

    assert _entity_id(hass, "reboot_reason") is None  # a key no pass ever reported grows no entity
    state = health.health_state(mock_config_entry)
    assert state is not None
    assert state.sys_info is None
    assert [kind for _moment, kind in state.last_errors] == ["LoxoneCommandRejected"]  # a class name, noted once
    assert state.message_entries_checked is True  # the mirror and the issue checks still ran
    assert _reads(loxone_harness) == 1

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=15, seconds=30))
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=31))
    await hass.async_block_till_done()
    assert _reads(loxone_harness) == 1  # backed off: the interval does not re-read a standing refusal

    loxone_harness.inject(Fault.CLOSE_CODE, code=1011)
    await wait_until(lambda: _reads(loxone_harness) == 2)  # the reconnect is the retry point
