"""Provide Miniserver fakes and fixtures for integration tests."""

import asyncio
import contextlib
import importlib
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from typing import Any, NamedTuple
from unittest.mock import Mock, patch

import pytest
from aioloxone import ApiKeyInfo, LoxoneInvalidCredentialsError, LoxoneUnsupportedError
from aioloxone.structure import meets_minimum_firmware
from aioloxone.testing import FakeClient, Fault
from aioloxone.testing.device import FAKE_FIRMWARE_VERSION, FAKE_PASSWORD, FAKE_SERIAL, FAKE_USER
from homeassistant.components.loxone_miniserver.const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_SSL,
    CONF_USERNAME,
    CONFIG_ENTRY_MINOR_VERSION,
    CONFIG_ENTRY_VERSION,
    DOMAIN,
)
from homeassistant.config_entries import SOURCE_REAUTH, SOURCE_USER, ConfigEntryState
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

MINISERVER_SERIAL = "504F94000001"

_REFUSAL = "synthetic refusal"

#: Match the refusal reason used by the library's firmware check.
FIRMWARE_BELOW_FLOOR = "firmware-below-floor"


class Loaded(NamedTuple):
    """Pair a loaded config entry with its fake session."""

    entry: MockConfigEntry
    client: FakeClient


@pytest.fixture
async def fake_miniserver(hass: HomeAssistant) -> AsyncIterator[Callable[..., Awaitable[Loaded]]]:
    """Load an entry using a fake Miniserver client."""
    entries: list[MockConfigEntry] = []
    with contextlib.ExitStack() as patches:

        async def start(*, structure: Any = None, states: Any = None, platforms: Any = None) -> Loaded:
            client = FakeClient(structure=structure, states=states)
            patches.enter_context(
                patch("homeassistant.components.loxone_miniserver.entry.MiniserverClient", return_value=client)
            )
            if platforms is not None:
                # The setup hook reads entry.PLATFORMS when forwarding platforms.
                patches.enter_context(
                    patch("homeassistant.components.loxone_miniserver.entry.PLATFORMS", list(platforms))
                )
            entry = MockConfigEntry(
                domain=DOMAIN,
                title="Synthetic Miniserver",
                data={
                    CONF_HOST: "127.0.0.1",
                    CONF_PORT: 80,
                    CONF_USERNAME: FAKE_USER,
                    CONF_PASSWORD: FAKE_PASSWORD,
                    CONF_SSL: False,
                },
                version=CONFIG_ENTRY_VERSION,
                minor_version=CONFIG_ENTRY_MINOR_VERSION,
                unique_id=FAKE_SERIAL,
            )
            entry.add_to_hass(hass)
            entries.append(entry)
            await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done()
            assert entry.state is ConfigEntryState.LOADED
            return Loaded(entry=entry, client=client)

        yield start
        for entry in entries:
            if entry.state is ConfigEntryState.LOADED:
                await hass.config_entries.async_unload(entry.entry_id)


class FakeDevice:
    """Provide scripted identity and login responses for a synthetic Miniserver."""

    def __init__(self) -> None:
        """Initialize a synthetic Miniserver with no injected faults."""
        self.client = FakeClient(serial=MINISERVER_SERIAL)
        self.serial = MINISERVER_SERIAL
        self.version = FAKE_FIRMWARE_VERSION
        #: Every ``(user, password)`` the flow's session factory was handed.
        self.logins: list[tuple[str, str]] = []
        #: The ``auth_failures`` ledger the flow passed to the client (None if not passed).
        self.ledger: Any = None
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
    """Return a synthetic identity probe answer after checking the firmware floor."""
    info = ApiKeyInfo(
        serial=device.serial,
        version=device.version,
        https_status=None,
        local=None,
        is_in_trust=None,
    )
    if not meets_minimum_firmware(info.version):
        raise LoxoneUnsupportedError(FIRMWARE_BELOW_FLOOR, f"firmware {info.version} is below the supported floor")
    return info


@pytest.fixture
def miniserver() -> Iterator[FakeDevice]:
    """Provide a fake identity probe and login client for the config flow."""
    device = FakeDevice()

    async def _probe(http: Any, url: str, **kwargs: Any) -> ApiKeyInfo:
        return _probe_answer(device)

    def _factory(http: Any, url: str, **kwargs: Any) -> FakeClient:
        device.logins.append((str(kwargs["user"]), str(kwargs["password"])))
        device.ledger = kwargs.get("auth_failures")
        if str(kwargs["password"]) != FAKE_PASSWORD:
            raise LoxoneInvalidCredentialsError(_REFUSAL)
        return device.build_client()

    flow = importlib.import_module("homeassistant.components.loxone_miniserver.config_flow")
    with (
        patch.object(flow, "probe", side_effect=_probe),
        patch.object(flow, "MiniserverClient", side_effect=_factory),
    ):
        yield device


@pytest.fixture
def mock_setup_entry() -> Iterator[Mock]:
    """Stub entry setup for tests that exercise the config flow alone."""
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


class SessionSeam:
    """Supply queued fake clients and record each session construction."""

    def __init__(self) -> None:
        """Initialize empty queues for pending and constructed clients."""
        self.queued: list[FakeClient] = []
        self.built: list[FakeClient] = []

    def add(self, *fakes: FakeClient) -> None:
        """Queue fakes for the next build calls, in order."""
        self.queued.extend(fakes)

    @property
    def calls(self) -> int:
        """Return the number of sessions constructed."""
        return len(self.built)

    @property
    def fake(self) -> FakeClient:
        """Return the most recently constructed fake client."""
        return self.built[-1]

    def build(self, *args: Any, **kwargs: Any) -> FakeClient:
        """Return the next queued fake client or a default client."""
        fake = self.queued.pop(0) if self.queued else FakeClient(serial=MINISERVER_SERIAL)
        self.built.append(fake)
        return fake


@pytest.fixture
def fake_session() -> Iterator[SessionSeam]:
    """Provide fake clients to the integration's session factory."""
    seam = SessionSeam()
    with patch(
        "homeassistant.components.loxone_miniserver.entry.MiniserverClient",
        side_effect=seam.build,
    ):
        yield seam


def synthetic_entry(
    *,
    serial: str = MINISERVER_SERIAL,
    version: int = CONFIG_ENTRY_VERSION,
    minor_version: int = CONFIG_ENTRY_MINOR_VERSION,
    **data_overrides: Any,
) -> MockConfigEntry:
    """Build a config entry for the synthetic Miniserver."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Synthetic Miniserver",
        data={
            CONF_HOST: "127.0.0.1",
            CONF_PORT: 80,
            CONF_USERNAME: FAKE_USER,
            CONF_PASSWORD: FAKE_PASSWORD,
            CONF_SSL: False,
            **data_overrides,
        },
        version=version,
        minor_version=minor_version,
        unique_id=serial,
    )


async def setup_entry(hass: HomeAssistant, entry: MockConfigEntry) -> bool:
    """Add the config entry and run setup through Home Assistant."""
    entry.add_to_hass(hass)
    loaded = await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return bool(loaded)


def reauth_flows(hass: HomeAssistant, entry: MockConfigEntry) -> list[Any]:
    """Return the in-progress reauth flows for *entry*."""
    return [
        flow
        for flow in hass.config_entries.flow.async_progress()
        if flow["context"]["source"] == SOURCE_REAUTH and flow["context"].get("entry_id") == entry.entry_id
    ]


async def wait_until(predicate: Callable[[], bool], *, within: float = 5.0) -> None:
    """Wait for the predicate while processing scheduled work."""
    async with asyncio.timeout(within):
        while not predicate():  # noqa: ASYNC110 - the value arrives from the fake's dispatcher, not an event we own
            await asyncio.sleep(0.01)
