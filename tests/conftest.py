"""Shared test fixtures (WP-B.1).

Policy (AGENTS.md, skill ha-testing): the real ``hass`` fixture from
pytest-homeassistant-custom-component, real service calls with
``blocking=True``, and the fake Miniserver from ``aioloxone.testing`` -
never a mocked Home Assistant API. WP-B.3 replaces this thin conftest with
the real harness (fake-Miniserver connection, structure overlay, entry
factory).
"""

from __future__ import annotations

import pytest
from custom_components.loxone_miniserver.const import DOMAIN
from pytest_homeassistant_custom_component.common import MockConfigEntry


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load integrations from ``custom_components/`` in every test.

    ``enable_custom_integrations`` is phcc's switch fixture; requesting it
    from an autouse fixture keeps every test file free of boilerplate.
    """


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """A config entry with placeholder (never real) data; WP-B.3 owns the shape."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Fake Miniserver",
        data={"host": "127.0.0.1", "password": "test-password-placeholder"},
        version=1,
        minor_version=1,
        unique_id="00000000",
    )
