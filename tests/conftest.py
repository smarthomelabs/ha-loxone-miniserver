"""Shared test fixtures (WP-B.1), plus the fake-Miniserver plugin wiring (WP-G.1).

Policy (AGENTS.md, skill ha-testing): the real ``hass`` fixture from
``pytest-homeassistant`` (Home Assistant's own test plugin), real service calls
with ``blocking=True``, and the fake Miniserver from ``aioloxone.testing`` -
never a mocked Home Assistant API. WP-B.3 replaces this thin conftest with
the real harness (fake-Miniserver connection, structure overlay, entry
factory), but keeps the two pieces of wiring below: they are how the
library's fixtures reach this suite at all.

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
"""

from __future__ import annotations

import pytest
from custom_components.loxone_miniserver.const import DOMAIN
from pytest_homeassistant.common import MockConfigEntry

#: The fake-Miniserver fixtures (``aioloxone.testing.pytest_plugin``) that open
#: a real listening socket and therefore need ``socket_enabled`` first.
_FAKE_SERVER_FIXTURES = frozenset({"fake_miniserver", "fake_miniserver_factory"})

pytest_plugins = ["aioloxone.testing.pytest_plugin"]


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

    ``socket_enabled`` is spliced in *before* the fake fixture (fixture setup
    follows this list), and only for tests that request one of the fake
    fixtures: every other test keeps the plugin's default, where creating a
    socket at all is an error.
    """
    for item in items:
        fixturenames: list[str] = getattr(item, "fixturenames", [])
        requested = _FAKE_SERVER_FIXTURES.intersection(fixturenames)
        if not requested or "socket_enabled" in fixturenames:
            continue
        position = min(fixturenames.index(name) for name in requested)
        fixturenames.insert(position, "socket_enabled")


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load integrations from ``custom_components/`` in every test.

    ``enable_custom_integrations`` is the plugin's switch fixture; requesting it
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
