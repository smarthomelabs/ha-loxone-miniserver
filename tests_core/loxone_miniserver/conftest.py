"""Fixtures and helpers for the core-layout tests (config flow, switch platform).

The Miniserver is faked with :class:`aioloxone.testing.FakeClient` patched
into the flow's own seams (``config_flow.probe`` and
``config_flow.MiniserverClient``), never with sockets. ``FakeClient.token`` is
always ``None`` — the library fake issues no token — so the ported tests keep
every observable the wire-fake suite shows and replace the issued-token
assertions with the login attempts the seam records; the WP-P.22a report lists
the divergences.
"""

from __future__ import annotations

import asyncio
import contextlib
import importlib
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from types import ModuleType
from typing import Any, NamedTuple, cast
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

#: Synthetic serial in the OUI spelling the source tests store (rule 2: invented).
MINISERVER_SERIAL = "504F94000001"

_REFUSAL = "synthetic refusal"  # the fake's credential check, rule 2: invented

#: The refusal reason of the library's firmware-floor check (``aioloxone``
#: transport §3.6, raised by ``check_firmware_floor`` inside ``probe()``). The
#: seam repeats it with the library's public ``meets_minimum_firmware`` instead
#: of importing that private helper (P.22a review minor 6).
FIRMWARE_BELOW_FLOOR = "firmware-below-floor"


def flow_module() -> ModuleType:
    """Return the config-flow module to patch, resolved when called, not at import.

    Home Assistant's loader re-imports the integration while other suites run,
    and a re-import rebinds the package attribute to the custom build's
    takeover wrapper, which holds none of the flow's patched globals. The
    ``sys.modules`` entry that ``tests_core/conftest.py`` aliased is what the
    flow code really runs in, and ``importlib.import_module`` reads exactly
    that (P.22a review minor 1: the combined ``tests`` + ``tests_core`` run was
    order-dependent on the import-time binding). In a core checkout this is
    just the exported module.
    """
    return importlib.import_module("homeassistant.components.loxone_miniserver.config_flow")


def init_module() -> ModuleType:
    """Return the module whose ``async_setup_entry`` reads ``_build_session``, resolved when called.

    In a core checkout that is the flat component package: its ``__init__.py``
    imports ``_build_session`` from ``entry.py`` and calls it through its own
    globals. The custom build runs the same code from ``_core/``; its outer
    package re-exports the hooks but never binds the factory, so the probe
    falls back to the ``_core`` attribute the outer ``__init__`` sets — the
    same rule as :func:`flow_module`: patch the binding where it is read.
    """
    package = importlib.import_module("homeassistant.components.loxone_miniserver")
    return cast("ModuleType", getattr(package, "_core", package))


class Loaded(NamedTuple):
    """A set-up entry and the fake session running behind it."""

    entry: MockConfigEntry
    client: FakeClient


@pytest.fixture
async def fake_miniserver(hass: HomeAssistant) -> AsyncIterator[Callable[..., Awaitable[Loaded]]]:
    """Put a ``FakeClient`` behind ``_build_session`` and set up an entry on it.

    ``loaded = await fake_miniserver(structure=..., states=...)`` builds the
    fake (never a socket, never the wire harness), patches the factory seam for
    the rest of the test — the session setup builds is the one the entities
    command through — and loads a config entry with the fake's credentials.
    Entries this fixture loaded are unloaded on teardown, before the patch
    goes away.
    """
    entries: list[MockConfigEntry] = []
    with contextlib.ExitStack() as patches:

        async def start(*, structure: Any = None, states: Any = None, platforms: Any = None) -> Loaded:
            client = FakeClient(structure=structure, states=states)
            patches.enter_context(patch.object(init_module(), "_build_session", return_value=client))
            if platforms is not None:
                # As the source suite's `setup_integration(platforms=...)`: the platform
                # list an entry forwards, patched for the rest of the test.
                entry_helpers = init_module().entry_helpers
                patches.enter_context(patch.object(entry_helpers, "PLATFORMS", list(platforms)))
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
    """Return the identity probe's answer for *device*, firmware floor included.

    The real ``probe()`` refuses a firmware below the library's floor before
    the socket opens; the seam answers with the same refusal so the fake
    behaves like the real call.
    """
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
    """Patch the flow's seams so nothing is ever dialled; yield the device."""
    device = FakeDevice()

    async def _probe(http: Any, url: str, **kwargs: Any) -> ApiKeyInfo:
        return _probe_answer(device)

    def _factory(http: Any, url: str, **kwargs: Any) -> FakeClient:
        device.logins.append((str(kwargs["user"]), str(kwargs["password"])))
        if str(kwargs["password"]) != FAKE_PASSWORD:
            raise LoxoneInvalidCredentialsError(_REFUSAL)
        return device.build_client()

    flow = flow_module()
    with (
        patch.object(flow, "probe", side_effect=_probe),
        patch.object(flow, "MiniserverClient", side_effect=_factory),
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


# ------------------------------------------------------------------ entry setup seam


def runtime_module() -> ModuleType:
    """Return the module whose ``_build_session`` a test must patch, when called.

    In a core checkout the exported ``__init__.py`` calls ``_build_session``
    from its own namespace, so the package module is the seam. The local alias
    run executes the custom build: its takeover wrapper delegates to
    ``_core/__init__.py``, whose globals hold the binding the running hook
    reads (the I.7 lesson: patch the binding the running code reads). Keyed
    off ``package.__name__`` so the import returns the one module object that
    is already running, never a second copy under the alias key. Resolved by
    ``importlib`` like :func:`flow_module`, never at import.
    """
    package = importlib.import_module("homeassistant.components.loxone_miniserver")
    if hasattr(package, "_build_session"):
        return package
    return importlib.import_module(f"{package.__name__}._core")


class SessionSeam:
    """The integration's ``_build_session`` replaced by the library's in-memory fake.

    Every call gets the next queued ``FakeClient``; an empty queue answers the
    synthetic default device with ``MINISERVER_SERIAL``. Nothing is ever
    dialled; a test that needs "nothing was contacted" asserts :attr:`calls`.
    """

    def __init__(self) -> None:
        self.queued: list[FakeClient] = []
        self.built: list[FakeClient] = []
        self.entries: list[Any] = []

    def add(self, *fakes: FakeClient) -> None:
        """Queue fakes for the next build calls, in order."""
        self.queued.extend(fakes)

    @property
    def calls(self) -> int:
        """How many sessions the integration has asked for."""
        return len(self.built)

    @property
    def fake(self) -> FakeClient:
        """The fake of the most recent build."""
        return self.built[-1]

    def build(self, hass: Any, entry: Any, *, structure_cache: bool = True) -> FakeClient:
        """Return the next queued fake for one ``_build_session`` call."""
        self.entries.append(entry)
        fake = self.queued.pop(0) if self.queued else FakeClient(serial=MINISERVER_SERIAL)
        self.built.append(fake)
        return fake


@pytest.fixture
def fake_session() -> Iterator[SessionSeam]:
    """Stand the in-memory fake in for the integration's session factory."""
    seam = SessionSeam()
    with patch.object(runtime_module(), "_build_session", side_effect=seam.build):
        yield seam


def synthetic_entry(
    *,
    serial: str = MINISERVER_SERIAL,
    version: int = CONFIG_ENTRY_VERSION,
    minor_version: int = CONFIG_ENTRY_MINOR_VERSION,
    **data_overrides: Any,
) -> MockConfigEntry:
    """Return an entry for the synthetic device; the seam ignores host and credentials.

    Only the identity (``unique_id`` = serial) and the entry version are read
    by the setup path; the data keys are the ones a finished user flow stores.
    """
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
    """Add and set up *entry* the way Home Assistant does, without asserting the outcome."""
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
    """Wait for *predicate*, the way the source suite's ``wait_until`` does."""
    async with asyncio.timeout(within):
        while not predicate():  # noqa: ASYNC110 - the value arrives from the fake's dispatcher, not an event we own
            await asyncio.sleep(0.01)
