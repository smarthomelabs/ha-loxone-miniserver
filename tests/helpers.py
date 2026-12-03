"""Test helpers shared by the WP-B.3 suites - Home Assistant side only.

Nothing here fakes, steers or breaks the Miniserver: that is the library kit's
job (``aioloxone.testing``, owner decision N2), reached through
``loxone_harness``. These helpers wait for what the integration's own session
reports, and register a probe platform that records what a platform sees when
Home Assistant sets it up.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from aioloxone import ConnectionChanged, ConnectionState, StateValue
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant import loader
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from pytest_homeassistant.common import MockPlatform, mock_platform

if TYPE_CHECKING:
    from collections.abc import Callable

    from aioloxone.testing import MiniserverHarness
    from aioloxone.transport import MiniserverClient
    from custom_components.loxone_miniserver.runtime import LoxoneConfigEntry
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback


@dataclass
class ProbeRecord:
    """What the probe platform saw when Home Assistant set it up, and what reached it later."""

    state_at_setup: ConnectionState | None = None
    snapshot_at_setup: object = "not set up"
    enable_sent_at_setup: bool | None = None
    setups: int = 0
    values: list[StateValue] = field(default_factory=list)


async def install_probe_platform(hass: HomeAssistant, harness: MiniserverHarness, uuid: str) -> ProbeRecord:
    """Register ``loxone_miniserver.sensor`` as a probe that subscribes to *uuid* on setup."""
    record = ProbeRecord()

    async def async_setup_entry(
        hass: HomeAssistant,
        entry: LoxoneConfigEntry,
        async_add_entities: AddConfigEntryEntitiesCallback,
    ) -> None:
        runtime = entry.runtime_data
        record.setups += 1
        record.state_at_setup = runtime.session.state
        record.snapshot_at_setup = runtime.session.snapshot()
        record.enable_sent_at_setup = any("enablebinstatusupdate" in sent.command for sent in harness.sent)
        runtime.add_entities[Platform.SENSOR] = async_add_entities
        runtime.unsubs.append(runtime.session.subscribe(uuid, record.values.append))

    await loader.async_get_integration(hass, DOMAIN)  # the real integration, so only the platform is added
    mock_platform(hass, f"{DOMAIN}.sensor", MockPlatform(async_setup_entry=async_setup_entry))
    return record


async def wait_for_connection(session: MiniserverClient, state: ConnectionState, within: float = 15.0) -> None:
    """Wait until the session reports *state* (real time: the library's back-off runs on its own clock)."""
    reached = asyncio.Event()

    @callback
    def on_change(event: ConnectionChanged) -> None:
        if event.state is state:
            reached.set()

    unsubscribe = session.subscribe_connection(on_change)
    try:
        if session.state is not state:
            async with asyncio.timeout(within):
                await reached.wait()
    finally:
        unsubscribe()


async def wait_until(predicate: Callable[[], bool], within: float = 5.0) -> None:
    """Poll *predicate* on the loop until it holds (for values that arrive over the socket)."""
    async with asyncio.timeout(within):
        while not predicate():  # noqa: ASYNC110 - the value arrives over a socket, not via an event we own
            await asyncio.sleep(0.01)


def appender[T](sink: list[T]) -> Callable[[T], None]:
    """Return a Home Assistant callback that appends what it receives to *sink*.

    A bare ``sink.append`` (or any listener without ``@callback``) runs as an
    executor job: two bus events or dispatcher signals can then land in the
    list out of order, or after the test already asserted on it.
    """

    @callback
    def append(item: T) -> None:
        sink.append(item)

    return append
