"""Fixtures and helpers for the core-layout config-flow tests.

The Miniserver is faked with :class:`aioloxone.testing.FakeClient` patched
into the flow's own seams (``config_flow.probe`` and
``config_flow.MiniserverClient``), never with sockets. ``FakeClient.token`` is
always ``None`` — the library fake issues no token — so the ported tests keep
every observable the wire-fake suite shows and replace the issued-token
assertions with the login attempts the seam records; the WP-P.22a report lists
the divergences.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any
from unittest.mock import Mock, patch

import pytest
from aioloxone import ApiKeyInfo, LoxoneInvalidCredentialsError
from aioloxone.testing import FakeClient, Fault
from aioloxone.testing.device import FAKE_FIRMWARE_VERSION, FAKE_PASSWORD, FAKE_USER
from aioloxone.transport.http import check_firmware_floor
from homeassistant.components.loxone_miniserver import config_flow
from homeassistant.components.loxone_miniserver.const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_SSL,
    CONF_USERNAME,
    DOMAIN,
)
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant

#: Synthetic serial in the OUI spelling the source tests store (rule 2: invented).
MINISERVER_SERIAL = "504F94000001"

_REFUSAL = "synthetic refusal"  # the fake's credential check, rule 2: invented


class FakeDevice:
    """The one synthetic Miniserver the ported tests steer.

    Each login attempt builds a fresh ``FakeClient`` (the wire fake accepted a
    fresh connection per attempt; a client whose connect failed, ended fatally
    or was closed is not reconnectable), re-arming the faults stored here.
    """

    def __init__(self) -> None:
        self.client = FakeClient(serial=MINISERVER_SERIAL)
        self.serial = MINISERVER_SERIAL
        self.version = FAKE_FIRMWARE_VERSION
        #: Every ``(user, password)`` the flow's session factory was handed.
        self.logins: list[tuple[str, str]] = []
        self._faults: list[tuple[Fault, dict[str, Any]]] = []

    def inject(self, fault: Fault, **params: Any) -> None:
        """Arm one fault for the next login attempt."""
        self._faults.append((fault, params))

    def clear_faults(self) -> None:
        """Disarm every fault stored on the fake device."""
        self._faults.clear()

    def build_client(self) -> FakeClient:
        """Return a fresh client for one login attempt, stored faults armed."""
        client = FakeClient(serial=self.serial, version=self.version)
        for fault, params in self._faults:
            client.inject(fault, **params)
        self.client = client
        return client


def _probe_answer(device: FakeDevice) -> ApiKeyInfo:
    """Return the identity probe's answer for *device*, firmware floor included."""
    info = ApiKeyInfo(
        serial=device.serial,
        version=device.version,
        https_status=None,
        local=None,
        is_in_trust=None,
    )
    check_firmware_floor(info)
    return info


@pytest.fixture
def miniserver() -> Iterator[FakeDevice]:
    """Patch the flow's seams so nothing is ever dialled; yield the device."""
    device = FakeDevice()

    async def _probe(http: Any, url: str, **kwargs: Any) -> ApiKeyInfo:
        return _probe_answer(device)

    def _factory(http: Any, url: str, **kwargs: Any) -> FakeClient:
        device.logins.append((str(kwargs["user"]), str(kwargs["password"])))
        if str(kwargs["password"]) != FAKE_PASSWORD:
            raise LoxoneInvalidCredentialsError(_REFUSAL)
        return device.build_client()

    with (
        patch.object(config_flow, "probe", side_effect=_probe),
        patch.object(config_flow, "MiniserverClient", side_effect=_factory),
    ):
        yield device


@pytest.fixture
def mock_setup_entry() -> Iterator[Mock]:
    """Patch the entry setup away, as the custom-layout suite does."""
    with (
        patch("homeassistant.components.loxone_miniserver.async_setup_entry", return_value=None) as setup,
        patch("homeassistant.components.loxone_miniserver.async_unload_entry", return_value=None),
    ):
        yield setup


def address(device: FakeDevice) -> Any:
    """Return the fake device's dial address (host, port)."""
    return device.client.target


def user_input(device: FakeDevice, **overrides: Any) -> dict[str, Any]:
    """Return the user form's data for *device*, with the fake's credentials."""
    where = address(device)
    return {
        CONF_HOST: where.host,
        CONF_PORT: where.port,
        CONF_SSL: False,
        CONF_USERNAME: FAKE_USER,
        CONF_PASSWORD: FAKE_PASSWORD,
        **overrides,
    }


async def start_user(hass: HomeAssistant) -> dict[str, Any]:
    """Open the user step and return its result."""
    return dict(await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER}))


async def submit(hass: HomeAssistant, flow_id: str, data: dict[str, Any]) -> dict[str, Any]:
    """Submit *data* to the flow *flow_id* and return the next result."""
    return dict(await hass.config_entries.flow.async_configure(flow_id, data))


def marker(result: dict[str, Any], name: str) -> Any:
    """Return the rendered schema field named *name*."""
    return next(key for key in result["data_schema"].schema if key.schema == name)
