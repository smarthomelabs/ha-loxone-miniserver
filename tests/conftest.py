"""The integration's test harness (WP-B.3) on the fake-Miniserver plugin wiring (WP-G.1).

Policy (AGENTS.md, skill ha-testing): the real ``hass`` fixture from
``pytest-homeassistant`` (Home Assistant's own test plugin), real service calls
with ``blocking=True``, and the fake Miniserver from ``aioloxone.testing`` -
never a mocked Home Assistant API. ``docs/development.md`` "Test harness"
documents every fixture below with an example; later WPs add fixtures only in
their own ``tests/<area>/conftest.py``.

**The harness is the library's (owner decision N2).** ``loxone_harness`` is
``aioloxone.testing.run_harness`` bound to ``tests/fixtures/LoxAPP3.json``;
this file defines no harness, fake or fault helper of its own. Steering is
``harness.push``/``harness.push_text``, assertions read ``harness.sent``,
faults go through ``harness.inject(Fault.…)``. No kit fixture name
(``miniserver_harness``, ``fake_miniserver``, ``fake_miniserver_config``,
``fake_miniserver_factory``) is redefined here: that would replace the plugin
fixture and its teardown (library ``docs/spec/testing.md`` §8.4).

``pytest_plugins`` (finding J-2): ``aioloxone.testing.pytest_plugin`` is also a
``pytest11`` entry point, so an *installed* aioloxone (the uv venv) would
register it a second time under a different name and pytest would abort with
"Plugin already registered under a different name". The addopts in
``pyproject.toml`` carry ``-p no:aioloxone`` to switch that auto-load off, so
this line is the single registration on both toolchains - and the only one that
works on the PYTHONPATH floor runner, where nothing is installed and there is
therefore no entry point to load.

Socket policy (finding J-1): the plugin blocks ``socket.socket`` for every test; the
library's fake serves a real HTTP + websocket server on an ephemeral
127.0.0.1 port, so a test that asks for the fake needs pytest-socket's
``socket_enabled`` set up first. See
:func:`pytest_collection_modifyitems` for why that does not reopen the network.

All names, serials, credentials and uuids here are synthetic (AGENTS.md rule 2).
"""

from __future__ import annotations

import copy
import json
from contextlib import AsyncExitStack, ExitStack
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, Protocol
from unittest.mock import AsyncMock, patch

import pytest
from aioloxone import ConnectionState
from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness, run_harness
from custom_components.loxone_miniserver.const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_SSL,
    CONF_USERNAME,
    CONFIG_ENTRY_MINOR_VERSION,
    CONFIG_ENTRY_VERSION,
    DOMAIN,
    PLATFORMS,
)
from custom_components.loxone_miniserver.takeover import (
    TAKEOVER_DATA_KEY,
    TAKEOVER_KEY_LEGACY_ENTRY_ID,
    TAKEOVER_KEY_PHASE,
    TAKEOVER_PHASE_DONE,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import Platform
from pytest_homeassistant.common import MockConfigEntry
from tests.snapshot_compat import CapabilityNeutralSnapshotExtension
from yarl import URL

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator

    import aiohttp
    from homeassistant.core import HomeAssistant
    from syrupy.assertion import SnapshotAssertion

#: The fixtures that open a real listening socket and therefore need
#: ``socket_enabled`` first: the library's kit fixtures (``aioloxone.testing.pytest_plugin``)
#: and this suite's ``loxone_harness``, which starts a fake through ``run_harness``.
_FAKE_SERVER_FIXTURES = frozenset(
    {"fake_miniserver", "fake_miniserver_factory", "miniserver_harness", "loxone_harness", "loxone_harness_factory"}
)

pytest_plugins = ["aioloxone.testing.pytest_plugin"]

FIXTURES = Path(__file__).parent / "fixtures"

#: The synthetic serial of the fixture house (WP-B.3 prompt; never a real device).
FAKE_SERIAL = "504F94000001"
#: The synthetic credentials the fake accepts.
FAKE_USERNAME = "test"
FAKE_PASSWORD = "test"  # noqa: S105 - synthetic fixture credential

#: The uuid family of ``storage-layout.md`` §5, in the Loxone 8-4-4-16 printable
#: shape the protocol decoder produces; :func:`shift_uuids` swaps this prefix.
UUID_FAMILY_PREFIX = "00000000-0000-0000-"

#: Text-table states of the fixture's control types (library ``controls/inputs.md``):
#: the fake serves a ``str`` on the text table and a number on the value table.
_TEXT_STATES = frozenset({"textAndIcon", "text"})


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Ask for pytest-socket's ``socket_enabled`` before any fake Miniserver.

    The plugin's ``pytest_runtest_setup`` runs ``socket_allow_hosts(["127.0.0.1"])``
    and then ``disable_socket(allow_unix_socket=True)`` for every test, so the
    fake's ``asyncio.start_server`` dies on ``socket.socket`` with
    ``HASocketBlockedError`` (finding J-1). ``socket_enabled`` calls
    pytest-socket's ``enable_socket()``, which restores ``socket.socket`` *only*
    - the ``connect`` guard ``socket_allow_hosts`` installed on the class stays,
    as does the plugin's own ``getaddrinfo``/``gethostbyname`` patch (it is not
    pytest-socket's guarded version any more). So the test may bind and reach
    ``127.0.0.1`` and nothing else: a ``connect`` to any other host still raises
    ``SocketConnectBlockedError`` immediately and DNS for non-literals stays
    off. That is what ``tests/test_harness_wiring.py`` asserts, rather than
    trusting it.

    ``socket_enabled`` is spliced in *before* the first fake fixture in the
    test's fixture closure (fixture setup follows this list), and only for tests
    that request one of the fake fixtures, directly or through another fixture
    (``mock_config_entry`` requests ``loxone_harness``): every other test keeps
    the plugin's default, where creating a socket at all is an error.
    """
    for item in items:
        fixturenames: list[str] = getattr(item, "fixturenames", [])
        requested = _FAKE_SERVER_FIXTURES.intersection(fixturenames)
        if not requested or "socket_enabled" in fixturenames:
            continue
        position = min(fixturenames.index(name) for name in requested)
        fixturenames.insert(position, "socket_enabled")


#: File suffixes syrupy must not scan for during snapshot discovery.
#: ``scripts/gen_entity_names.py`` writes the takeover oracle
#: ``tests/snapshots/entity_names.json`` into the same directory syrupy
#: discovers collections for the ``tests/`` modules, and syrupy 7 (pinned by
#: every ``pytest-homeassistant`` 2026.12.0b) scans each discovery directory
#: and counts every unclaimed file as an unused ``unknown snapshot
#: collection`` - failing the beta session over a file that is not a snapshot
#: at all (WP-CI.5; syrupy 6.1.1 on min/latest scans only the directories of
#: asserting modules, where the oracle never sits, which is why the row was
#: red on beta alone). Setting the option here rather than as a
#: ``pyproject.toml`` addopt keeps one line for all three CI rows: the option
#: ``--snapshot-ignore-file-extensions`` exists with identical semantics in
#: syrupy 6.1.1 and 7.0.2, and both read it from ``config.option`` after this
#: hook. Only non-snapshot suffixes may be listed: an unused ``.ambr`` entry
#: must stay discoverable and keep failing the session on every row, and no
#: snapshot file of this suite has any suffix but ``.ambr``. As a side effect
#: a ``--snapshot-update`` run can no longer delete the oracle as an "unused
#: collection".
SNAPSHOT_DISCOVERY_IGNORED_SUFFIXES: Final = frozenset({"json"})


def pytest_configure(config: pytest.Config) -> None:
    """Keep the takeover oracle out of syrupy's snapshot discovery (WP-CI.5)."""
    declared: list[str] = list(getattr(config.option, "ignore_file_extensions", None) or [])
    config.option.ignore_file_extensions = sorted(set(declared) | SNAPSHOT_DISCOVERY_IGNORED_SUFFIXES)


#: Platforms whose Home Assistant component cannot be imported in this test venv.
#: Empty since the camera test dependencies (numpy, PyTurboJPEG) landed (owner
#: decision 2026-11-11); kept as the one place to list such a platform again.
UNIMPORTABLE_PLATFORMS: frozenset[Platform] = frozenset()


@pytest.fixture(autouse=True)
def forward_importable_platforms() -> Iterator[list[Platform]]:
    """Forward every platform but the unimportable ones in every test (``setup_integration`` may narrow it)."""
    platforms = [platform for platform in PLATFORMS if platform not in UNIMPORTABLE_PLATFORMS]
    with patch("custom_components.loxone_miniserver.entry.PLATFORMS", platforms):
        yield platforms


@pytest.fixture(autouse=True)
def no_loxlive_broadcast() -> Iterator[AsyncMock]:
    """Answer every user-step LoxLIVE discovery with nothing, without touching the network (audit M9).

    Since M9 ``loxlive.async_discover`` runs the library's real probe; flows
    open the user form with no input in many tests, and each would otherwise
    broadcast a UDP packet and wait the timeout out. Tests that want an answer
    patch this fixture's mock (or the seam itself) — a fixture-level patch is
    the outer one, so a test's own ``patch`` wins inside its ``with``.
    """
    with patch("custom_components.loxone_miniserver.loxlive.discover", AsyncMock(return_value=None)) as probe:
        yield probe


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load integrations from ``custom_components/`` in every test.

    ``enable_custom_integrations`` is the plugin's switch fixture; requesting it
    from an autouse fixture keeps every test file free of boilerplate.
    """


# ------------------------------------------------------------------ the structure file


def shift_uuids(document: dict[str, Any], shift: int) -> dict[str, Any]:
    """Return a copy of *document* whose fixture-family uuids carry another prefix.

    ``shift=1`` turns ``00000000-0000-0000-…`` into ``00000001-0000-0000-…``, so
    two fake Miniservers serve disjoint structures (no uuid in common).
    """
    text = json.dumps(document).replace(UUID_FAMILY_PREFIX, f"{shift:08x}-0000-0000-")
    shifted: dict[str, Any] = json.loads(text)
    return shifted


def _deep_merge(target: dict[str, Any], overlay: dict[str, Any]) -> None:
    """Merge *overlay* into *target* in place; nested objects merge, everything else replaces."""
    for key, value in overlay.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            _deep_merge(target[key], value)
        else:
            target[key] = copy.deepcopy(value)


def initial_states(document: dict[str, Any]) -> dict[str, float | str]:
    """Return the fake's initial state store for *document*: every global and control state, a neutral value.

    Numbers are ``0.0`` and the text states (``textAndIcon``, ``text``) the empty
    text - synthetic values, never a reading from a real house. A test that needs
    another value pushes it (``harness.push``) or builds the config with
    ``states=`` itself.
    """
    states: dict[str, float | str] = dict.fromkeys(document.get("globalStates", {}).values(), 0.0)
    controls: dict[str, Any] = document.get("controls", {})
    for control in controls.values():
        for name, uuid in control.get("states", {}).items():
            states[uuid] = "" if name in _TEXT_STATES else 0.0
    return states


class Loxapp3With(Protocol):
    """``loxapp3_with(*overlays, uuid_shift=0)``: the fixture house plus control overlays."""

    def __call__(self, *overlays: str | dict[str, Any], uuid_shift: int = 0) -> dict[str, Any]:
        """Return a fresh document with each overlay merged into ``controls``."""


class FakeConfigFactory(Protocol):
    """``loxone_fake_config_factory(document=None, **knobs)``: a kit config for a structure."""

    def __call__(self, document: dict[str, Any] | None = None, **knobs: Any) -> FakeMiniserverConfig:
        """Return the fake's config serving *document* (the fixture house by default)."""


class HarnessFactory(Protocol):
    """``await loxone_harness_factory(config)``: one more running fake, torn down with the test."""

    async def __call__(self, config: FakeMiniserverConfig) -> MiniserverHarness:
        """Start a fake from *config* (``loxone_fake_config_factory(...)``) and return its harness."""


class EntryFactory(Protocol):
    """``loxone_entry_factory(harness, **data)``: a config entry pointing at *harness*'s fake."""

    def __call__(self, harness: MiniserverHarness, **data: Any) -> MockConfigEntry:
        """Return an entry (not yet added to ``hass``) for the harness's device."""


class SetupIntegration(Protocol):
    """``setup_integration(hass, entry, *, platforms=None)``: load an entry and wait for CONNECTED."""

    async def __call__(
        self, hass: HomeAssistant, entry: MockConfigEntry, *, platforms: list[Platform] | None = None
    ) -> None:
        """Add *entry* if needed, set it up, assert it loaded and its session is ``CONNECTED``."""


@pytest.fixture(scope="session")
def loxapp3_source() -> dict[str, Any]:
    """The parsed ``tests/fixtures/LoxAPP3.json``, read once per session; never mutate it."""
    loaded: dict[str, Any] = json.loads((FIXTURES / "LoxAPP3.json").read_text(encoding="utf-8"))
    return loaded


@pytest.fixture
def loxapp3(loxapp3_source: dict[str, Any]) -> dict[str, Any]:
    """The fixture house (``tests/fixtures/LoxAPP3.json``), a deep copy this test may edit."""
    return copy.deepcopy(loxapp3_source)


@pytest.fixture
def loxapp3_with(loxapp3_source: dict[str, Any]) -> Loxapp3With:
    """Build the fixture house plus controls, without touching the frozen shared file.

    Each overlay is the name of ``tests/fixtures/controls/<name>.json`` (a
    ``{control key: control}`` object) or such a dict; it is deep-merged into
    ``controls``. ``uuid_shift`` then moves every family uuid (:func:`shift_uuids`)
    for a second, disjoint Miniserver.
    """

    def build(*overlays: str | dict[str, Any], uuid_shift: int = 0) -> dict[str, Any]:
        document = copy.deepcopy(loxapp3_source)
        for overlay in overlays:
            controls: dict[str, Any] = (
                json.loads((FIXTURES / "controls" / f"{overlay}.json").read_text(encoding="utf-8"))
                if isinstance(overlay, str)
                else overlay
            )
            _deep_merge(document["controls"], controls)
        return shift_uuids(document, uuid_shift) if uuid_shift else document

    return build


# ------------------------------------------------------------------- the fake device


@pytest.fixture
def loxone_fake_config_factory(loxapp3: dict[str, Any]) -> FakeConfigFactory:
    """Build the kit's ``FakeMiniserverConfig`` for a structure, with the suite's synthetic identity.

    The fake serves *document* (the ``loxapp3`` fixture by default) with
    :func:`initial_states`, the credentials ``test``/``test``, the serial
    ``504F94000001`` and the document's own ``msInfo.msName``; any other
    ``FakeMiniserverConfig`` field (``firmware_version``, ``token_ttl``,
    ``ll_code_401`` …) goes in ``knobs`` and wins.
    """

    def build(document: dict[str, Any] | None = None, **knobs: Any) -> FakeMiniserverConfig:
        structure = loxapp3 if document is None else document
        options: dict[str, Any] = {
            "structure": structure,
            "states": initial_states(structure),
            "username": FAKE_USERNAME,
            "credential": FAKE_PASSWORD,
            "serial": FAKE_SERIAL,
            "device_name": structure["msInfo"]["msName"],
            **knobs,
        }
        return FakeMiniserverConfig(**options)

    return build


@pytest.fixture
def loxone_fake_config(loxone_fake_config_factory: FakeConfigFactory) -> FakeMiniserverConfig:
    """The config ``loxone_harness`` starts its fake with; override it in a test module to steer one device."""
    return loxone_fake_config_factory()


@pytest.fixture
async def loxone_harness(
    hass: HomeAssistant,
    client_session: aiohttp.ClientSession,
    loxone_fake_config: FakeMiniserverConfig,
) -> AsyncIterator[MiniserverHarness]:
    """The kit's harness bound to ``tests/fixtures/LoxAPP3.json`` (library ``testing.md`` §8.4).

    A running fake on 127.0.0.1 (``harness.fake``) built from
    ``loxone_fake_config``; the kit tears it down. The harness is *not* set up:
    the integration builds and connects its own session on Home Assistant's
    aiohttp session (``entry.runtime_data.session``), which is the client under
    test. ``harness.session`` is the kit's own client; it stays unconnected.
    """
    async with run_harness(client_session=client_session, config=loxone_fake_config) as harness:
        yield harness


@pytest.fixture
async def loxone_harness_factory(
    hass: HomeAssistant,
    client_session: aiohttp.ClientSession,
) -> AsyncIterator[HarnessFactory]:
    """More harnesses for one test - a second Miniserver, or a device with other knobs.

    Each call is the kit's ``run_harness(config=…)``; every harness is torn down
    by the kit when the test ends. Request it **before** ``setup_integration`` so
    the entries are unloaded before their fakes stop.
    """
    async with AsyncExitStack() as harnesses:

        async def create(config: FakeMiniserverConfig) -> MiniserverHarness:
            return await harnesses.enter_async_context(run_harness(client_session=client_session, config=config))

        yield create


# ------------------------------------------------------------------- the config entry


@pytest.fixture
def loxone_entry_factory() -> EntryFactory:
    """Build a ``MockConfigEntry`` whose ``data`` points at a harness's fake."""

    def build(harness: MiniserverHarness, **data: Any) -> MockConfigEntry:
        url = URL(harness.fake.url)
        config = harness.fake.config
        return MockConfigEntry(
            domain=DOMAIN,
            title=config.device_name,
            data={
                CONF_HOST: url.host,
                CONF_PORT: url.port,
                CONF_USERNAME: config.username,
                CONF_PASSWORD: config.credential,
                CONF_SSL: False,
                **data,
            },
            version=CONFIG_ENTRY_VERSION,
            minor_version=CONFIG_ENTRY_MINOR_VERSION,
            unique_id=config.serial,
        )

    return build


@pytest.fixture
def legacy_compat_entry(loxone_entry_factory: EntryFactory, loxone_harness: MiniserverHarness) -> MockConfigEntry:
    """A taken-over entry that keeps ``legacy_compat`` on: its states keep the frozen §8 static set (D-4).

    The record names a legacy entry and the phase is ``done``, so the adoption
    gate is closed and setup builds the normal plan on the fake; the compat
    predicate in :mod:`takeover.legacy` reads exactly this shape.
    """
    base = loxone_entry_factory(loxone_harness)
    return MockConfigEntry(
        domain=DOMAIN,
        title=base.title,
        data={
            **base.data,
            TAKEOVER_DATA_KEY: {
                TAKEOVER_KEY_PHASE: TAKEOVER_PHASE_DONE,
                TAKEOVER_KEY_LEGACY_ENTRY_ID: "legacy-loxone-entry",
            },
        },
        version=CONFIG_ENTRY_VERSION,
        minor_version=CONFIG_ENTRY_MINOR_VERSION,
        unique_id=base.unique_id,
    )


@pytest.fixture
def mock_config_entry(loxone_harness: MiniserverHarness, loxone_entry_factory: EntryFactory) -> MockConfigEntry:
    """The entry for ``loxone_harness``'s fake: its host and port, ``test``/``test``, unique id = serial."""
    return loxone_entry_factory(loxone_harness)


@pytest.fixture
async def setup_integration(hass: HomeAssistant) -> AsyncIterator[SetupIntegration]:
    """Load an entry the way Home Assistant does and wait for ``CONNECTED``.

    ``platforms=[Platform.X]`` patches the integration's ``PLATFORMS`` to that
    list for the rest of the test (R2 §3, the bosch_alarm pattern), so the
    unload forwards the same list. On teardown every entry this fixture loaded
    and that is still loaded is unloaded, before the fake goes away.
    """
    entries: list[MockConfigEntry] = []
    with ExitStack() as patches:

        async def setup(
            hass: HomeAssistant, entry: MockConfigEntry, *, platforms: list[Platform] | None = None
        ) -> None:
            if platforms is not None:
                patches.enter_context(patch("custom_components.loxone_miniserver.entry.PLATFORMS", platforms))
            if hass.config_entries.async_get_entry(entry.entry_id) is None:
                entry.add_to_hass(hass)
            entries.append(entry)
            await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done()
            assert entry.state is ConfigEntryState.LOADED
            assert entry.runtime_data.session.state is ConnectionState.CONNECTED

        yield setup
        for entry in entries:
            if entry.state is ConfigEntryState.LOADED:
                await hass.config_entries.async_unload(entry.entry_id)


@pytest.fixture
def snapshot(snapshot: SnapshotAssertion) -> SnapshotAssertion:
    """The plugin's snapshot fixture with the version-neutral serializer (``snapshot_compat``).

    Same pattern as the plugin's own override of syrupy's fixture: request the
    lower-priority ``snapshot`` (the plugin's, with the Home Assistant
    extension) and rebind the extension to the capability-neutral one, so a
    registry snapshot means the same thing on 2026.11 and 2026.12.
    """
    return snapshot.use_extension(CapabilityNeutralSnapshotExtension)
