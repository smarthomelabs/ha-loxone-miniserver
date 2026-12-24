"""Fixtures of the WP-B.4 flow suites.

The flows run against the library's fake Miniserver (``loxone_harness`` from
``tests/conftest.py``) with Home Assistant's real flow manager. Flow tests that
only need the entry *created* patch the integration's own
``async_setup_entry``/``async_unload_entry`` (2026.11 style, ``return_value=None``,
R2 §3) so no session outlives the test; the options reload test runs the real
setup instead.

Every name, serial, address and credential here is synthetic (AGENTS.md rule 2):
addresses come from the documentation ranges (RFC 5737), serials from the
fixture family ``504F9400000x``.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, patch

import pytest
from custom_components.loxone_miniserver.const import (
    CONF_TOKEN,
    CONF_TOKEN_HASH_ALG,
    CONF_TOKEN_UNSECURE_PASSWORD,
    CONF_TOKEN_VALID_UNTIL,
    DOMAIN,
)
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_SSL, CONF_USERNAME
from yarl import URL

if TYPE_CHECKING:
    from aioloxone.testing import MiniserverHarness
    from homeassistant.core import HomeAssistant

#: A stored token that must not survive a reauth or reconfigure (synthetic).
STALE_TOKEN: dict[str, Any] = {
    CONF_TOKEN: "stale-token-value",
    CONF_TOKEN_VALID_UNTIL: 1,
    CONF_TOKEN_HASH_ALG: "SHA256",
    CONF_TOKEN_UNSECURE_PASSWORD: False,
}


@dataclass(frozen=True, slots=True)
class Address:
    """Where a fake listens."""

    host: str
    port: int


def address(harness: MiniserverHarness) -> Address:
    """Return the host and port of *harness*'s fake."""
    url = URL(harness.fake.url)
    return Address(host=str(url.host), port=int(url.port or 0))


def user_input(harness: MiniserverHarness, **overrides: Any) -> dict[str, Any]:
    """Return a complete, correct user-step submission for *harness*'s fake (plain HTTP)."""
    where = address(harness)
    config = harness.fake.config
    return {
        CONF_HOST: where.host,
        CONF_PORT: where.port,
        CONF_SSL: False,
        CONF_USERNAME: config.username,
        CONF_PASSWORD: config.credential,
        **overrides,
    }


@pytest.fixture
def mock_setup_entry() -> Iterator[AsyncMock]:
    """Replace the entry setup and unload with no-ops; the mock counts the setups."""
    with (
        patch("custom_components.loxone_miniserver.async_setup_entry", return_value=None) as setup,
        patch("custom_components.loxone_miniserver.async_unload_entry", return_value=None),
    ):
        yield setup


async def start_user(hass: HomeAssistant) -> dict[str, Any]:
    """Start a user flow and return its first result."""
    return dict(await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER}))


async def submit(hass: HomeAssistant, flow_id: str, data: dict[str, Any]) -> dict[str, Any]:
    """Submit *data* to the flow's current step and return the result."""
    return dict(await hass.config_entries.flow.async_configure(flow_id, data))


async def submit_options(hass: HomeAssistant, flow_id: str, data: dict[str, Any]) -> dict[str, Any]:
    """Submit *data* to the options flow's current step and return the result."""
    return dict(await hass.config_entries.options.async_configure(flow_id, data))


def marker(result: dict[str, Any], name: str) -> Any:
    """Return the schema marker of field *name* in a form result."""
    return next(key for key in result["data_schema"].schema if key.schema == name)
