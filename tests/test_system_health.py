"""System health output per entry, redacted like diagnostics (WP-B.29, card goal 2).

Real ``hass`` with one loaded entry and one never-loaded one; the rendered
rows go through the 2026.11 platform protocol (``async_register(hass,
register)``). The download rule is the diagnostics rule (R7 ``diagnostics``):
never a serial, project name or URL in the clear — the rows are keyed by
``entry_id``, Home Assistant's own non-personal handle.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, cast

import pytest
from custom_components.loxone_miniserver import health, system_health
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from tests.conftest import FAKE_SERIAL
from tests.helpers import wait_until

if TYPE_CHECKING:
    from homeassistant.components.system_health import SystemHealthRegistration
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import EntryFactory, FakeConfigFactory, HarnessFactory, SetupIntegration


class _RecordingRegistration:
    """Stand-in for ``SystemHealthRegistration``: records the info callback it is given."""

    def __init__(self) -> None:
        self.infos: list[object] = []

    def async_register_info(self, info_callback: object) -> None:
        """Take the protocol's one argument."""
        self.infos.append(info_callback)


async def test_the_rows_are_keyed_by_entry_id_and_carry_the_health_facts(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """A loaded entry renders reachable/connected/firmware; nothing personal rides along."""
    await setup_integration(hass, mock_config_entry)
    await wait_until(
        lambda: (
            (state := health.health_state(mock_config_entry.entry_id)) is not None
            and state.last_connected_at is not None
        )
    )

    info = await system_health.async_get_info(hass)

    row = info[mock_config_entry.entry_id]
    assert row["reachable"] is True
    assert row["connected"] is True
    assert row["reconnects"] == 0
    assert row["firmware"] is not None
    rendered = json.dumps(info)
    assert FAKE_SERIAL not in rendered  # the serial stays inside the ids, out of the rows
    assert "Test Miniserver" not in rendered  # the device name is personal (PERSONAL_FIELDS)
    assert "Test Project" not in rendered
    assert "127.0.0.1" not in rendered  # no address or URL either


async def test_an_unloaded_entry_is_reported_unreachable_only(
    hass: HomeAssistant,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_harness_factory: HarnessFactory,
    loxone_entry_factory: EntryFactory,
) -> None:
    """A configured-but-not-loaded entry says only what a scan can say: not reachable."""
    harness = await loxone_harness_factory(loxone_fake_config_factory())
    entry = loxone_entry_factory(harness)
    entry.add_to_hass(hass)
    assert entry.state is not ConfigEntryState.LOADED

    info = await system_health.async_get_info(hass)

    assert info[entry.entry_id] == {"reachable": False}
    assert set(info) == {entry.entry_id}


async def test_rows_degrade_when_the_pass_or_the_moment_is_missing(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without the pass facts the row shrinks honestly — it never guesses them in."""
    await setup_integration(hass, mock_config_entry)
    await wait_until(lambda: health.health_state(mock_config_entry.entry_id) is not None)
    state = health.health_state(mock_config_entry.entry_id)
    assert state is not None
    state.last_connected_at = None  # a row of a session that has not reached CONNECTED in this run

    row = (await system_health.async_get_info(hass))[mock_config_entry.entry_id]
    assert "connected_since" not in row
    assert row["connected"] is True

    monkeypatch.setattr(system_health, "health_state", lambda _entry_id: None)
    row = (await system_health.async_get_info(hass))[mock_config_entry.entry_id]
    assert "connected_since" not in row
    assert "reconnects" not in row
    assert row["reachable"] is True


async def test_the_platform_registers_through_the_2026_11_protocol(
    hass: HomeAssistant,
) -> None:
    """``async_register(hass, register)`` wires ``async_get_info`` (the module-level hook is deprecated)."""
    registration = _RecordingRegistration()

    system_health.async_register(hass, cast("SystemHealthRegistration", registration))

    assert registration.infos == [system_health.async_get_info]
