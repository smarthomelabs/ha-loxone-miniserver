"""The shared attributes stay out of the recorder, on the compat path too (``foundation.md`` §8).

Real recorder (``recorder_mock``, in-memory SQLite) and the real history API.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from homeassistant.components.recorder.history import get_significant_states
from homeassistant.core import State
from homeassistant.util import dt as dt_util
from pytest_homeassistant.components.recorder.common import async_wait_recording_done
from tests.registry.conftest import state_of
from tests.registry.dummy import DUMMY_PLATFORMS

if TYPE_CHECKING:
    from homeassistant.components.recorder import Recorder
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import SetupIntegration

pytestmark = pytest.mark.usefixtures("dummy_registry")


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(recorder_mock: Recorder, enable_custom_integrations: None) -> None:
    """The suite's autouse switch, with the recorder set up before ``hass`` (the plugin requires that order)."""


SWITCH = "switch.hallway_hall_light"
SHARED = {"uuid", "device_type", "state_uuid", "room", "category", "locked"}


async def test_shared_attributes_are_not_recorded(
    recorder_mock: Recorder,
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """A plain state carries only ``locked``; none of the §8 names reaches history (D-4, review M7)."""
    start = dt_util.utcnow()
    await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)
    assert set(state_of(hass, SWITCH).attributes) & SHARED == {"locked"}
    await async_wait_recording_done(hass)

    history = await recorder_mock.async_add_executor_job(get_significant_states, hass, start, None, [SWITCH])

    recorded = [state for state in history[SWITCH] if isinstance(state, State)]
    assert recorded
    for state in recorded:
        assert not SHARED & set(state.attributes)


async def test_compat_attributes_are_not_recorded(
    recorder_mock: Recorder,
    hass: HomeAssistant,
    legacy_compat_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """The taken-over compat state carries all eight, and the recorder still excludes every one of them."""
    start = dt_util.utcnow()
    await setup_integration(hass, legacy_compat_entry, platforms=DUMMY_PLATFORMS)
    assert set(state_of(hass, SWITCH).attributes) >= SHARED
    await async_wait_recording_done(hass)

    history = await recorder_mock.async_add_executor_job(get_significant_states, hass, start, None, [SWITCH])

    recorded = [state for state in history[SWITCH] if isinstance(state, State)]
    assert recorded
    for state in recorded:
        assert not SHARED & set(state.attributes)
