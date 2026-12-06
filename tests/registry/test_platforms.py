"""``PARALLEL_UPDATES`` per platform module (``foundation.md`` §3, owner decision O2).

0 for the read-only platforms, 1 for every platform that sends commands; the
B.22/B.23 prompts carry the same values for camera and weather. Audit M9
dropped ``lock``, ``valve`` and ``image`` (empty tables, nothing forwarded).
"""

from __future__ import annotations

import importlib

import pytest
from custom_components.loxone_miniserver.const import PLATFORMS
from homeassistant.const import Platform

#: The one table: read-only → 0, sends commands → 1.
EXPECTED = {
    Platform.ALARM_CONTROL_PANEL: 1,
    Platform.BINARY_SENSOR: 0,
    Platform.BUTTON: 1,
    Platform.CAMERA: 0,
    Platform.CLIMATE: 1,
    Platform.COVER: 1,
    Platform.EVENT: 0,
    Platform.FAN: 1,
    Platform.LIGHT: 1,
    Platform.MEDIA_PLAYER: 1,
    Platform.NUMBER: 1,
    Platform.SCENE: 1,
    Platform.SELECT: 1,
    Platform.SENSOR: 0,
    Platform.SWITCH: 1,
    Platform.TEXT: 1,
    Platform.WEATHER: 0,
}


def test_the_table_names_every_platform() -> None:
    """No forwarded platform escapes the table."""
    assert set(EXPECTED) == set(PLATFORMS)


@pytest.mark.parametrize("platform", PLATFORMS, ids=lambda platform: platform.value)
def test_parallel_updates(platform: Platform) -> None:
    """Each module's ``PARALLEL_UPDATES`` is the table's value."""
    module = importlib.import_module(f"custom_components.loxone_miniserver.{platform.value}")

    assert EXPECTED[platform] == module.PARALLEL_UPDATES
