"""The library's fake Miniserver runs under the real ``hass`` fixture (WP-G.1).

The findings of WP-G.1, one assertion group each, no mocks:

* **J-1** — the plugin blocks ``socket.socket`` for every test, so the fake (a
  real 127.0.0.1 HTTP + websocket server) cannot start inside a test that also
  asks for ``hass``. ``tests/conftest.py`` puts pytest-socket's
  ``socket_enabled`` in front of the fake fixtures; the first test is the proof
  that the pair now works through **Home Assistant's own** aiohttp session.
* **J-1, the other side** — enabling sockets for the fake must not open the
  network: one test shows the plugin's default is untouched for tests without
  the fake, another shows a non-loopback ``connect`` is still refused while
  the fake is running (its ``socket_allow_hosts(["127.0.0.1"])`` guard lives
  on the socket class and ``enable_socket()`` does not lift it).
* **J-1 again** — the splice covers ``fake_miniserver_factory`` too, not only
  ``fake_miniserver`` (the second test).
* **J-2** — the fixtures arrive through ``tests/conftest.py``'s
  ``pytest_plugins`` with ``-p no:aioloxone`` in the addopts; without that pair
  collection fails ("Plugin already registered") in the uv venv or the fixture
  is unknown on the PYTHONPATH floor runner. The fact that any of these tests
  *collects* is that proof; the non-vacuity runs are in the commit bodies.

Addresses and names here are synthetic (loopback, TEST-NET-1).
"""

from __future__ import annotations

import socket
from typing import TYPE_CHECKING

import pytest
import pytest_socket
from aioloxone.testing import FakeMiniserverConfig, FakeMiniserverFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from pytest_homeassistant.plugins import HASocketBlockedError

if TYPE_CHECKING:
    from aioloxone.testing import FakeMiniserver

# TEST-NET-1 (RFC 5737): documentation space, never routed, so a refusal here
# proves pytest-socket said no and not that the packet went somewhere.
_UNROUTABLE = ("192.0.2.1", 80)


async def test_hass_session_drives_the_fake_over_http_and_websocket(
    hass: HomeAssistant, fake_miniserver: FakeMiniserver
) -> None:
    """HA's own session reaches the fake: a real GET and a real websocket."""
    session = async_get_clientsession(hass)

    response = await session.get(f"{fake_miniserver.url}/jdev/cfg/apiKey")
    try:
        assert response.status == 200
        body = await response.text()
    finally:
        response.release()
    assert "key" in body  # the fake's synthetic apiKey payload, not an error page

    websocket = await session.ws_connect(fake_miniserver.ws_url)
    try:
        assert not websocket.closed
    finally:
        await websocket.close()
    assert websocket.closed


async def test_the_factory_fixture_gets_the_same_wiring(fake_miniserver_factory: FakeMiniserverFactory) -> None:
    """``fake_miniserver_factory`` is spliced in too, not only ``fake_miniserver``."""
    extra = await fake_miniserver_factory.create(FakeMiniserverConfig())
    try:
        assert extra.url.startswith("http://127.0.0.1:")
    finally:
        await fake_miniserver_factory.stop(extra)


def test_sockets_stay_blocked_without_a_fake() -> None:
    """No fake fixture requested: the plugin's socket block is still in force (J-1).

    ``socket_enabled`` is only spliced in for tests that request a fake, so
    creating a socket here still raises the plugin's own blocked-socket error.
    The error is counted by the plugin and asserted away in ``verify_cleanup``,
    so the deliberate probe is cleared again before this test's teardown check
    runs.
    """
    with pytest.raises(pytest_socket.SocketBlockedError):
        socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    HASocketBlockedError.instances.clear()


async def test_the_running_fake_still_reaches_nothing_but_loopback(
    fake_miniserver: FakeMiniserver,
) -> None:
    """Sockets on for the fake, network still off: ``connect`` to TEST-NET-1 is refused.

    ``socket_enabled`` calls pytest-socket's ``enable_socket()``, which restores
    ``socket.socket`` but not the ``connect`` guard the plugin installed with
    ``socket_allow_hosts(["127.0.0.1"])`` — verified here rather than assumed
    (WP-G.1 deliverable 2), because the whole harness rests on it: the fake
    listens on loopback and the integration talks to nothing else.
    """
    assert fake_miniserver.url.startswith("http://127.0.0.1:")
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        with pytest.raises(pytest_socket.SocketConnectBlockedError):
            probe.connect(_UNROUTABLE)
    finally:
        probe.close()
