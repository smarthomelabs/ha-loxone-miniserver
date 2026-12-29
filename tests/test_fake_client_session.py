"""WP-I.7: ``aioloxone.testing.FakeClient`` stands in for the session in a real setup.

Every other test in this repository runs the integration against the *wire*
fake: ``run_harness`` binds a real ``MiniserverClient`` to a local HTTP +
websocket server. ``FakeClient`` implements the same surface in memory — the
protocol ``MiniserverSession`` plus the six client-only members
(``client_uuid``, ``kill_token``, ``probe``, ``run``, ``token``,
``wait_ended``) — so a test can patch ``build_session`` and exercise the real
Home Assistant setup path (identity check, platform forward, per-UUID
subscriptions, the connection signal) without a socket.

Nothing here dials: ``FakeClient`` never opens a connection, so the test needs
no ``socket_enabled`` and no harness fixture.
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import patch

from aioloxone.testing import SWITCH_ACTION_UUID, SWITCH_STATE_UUID, FakeClient
from aioloxone.testing.device import FAKE_SERIAL
from custom_components.loxone_miniserver.const import CONFIG_ENTRY_MINOR_VERSION, CONFIG_ENTRY_VERSION, DOMAIN
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_SSL, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry
from tests.probe import probe_reply

if TYPE_CHECKING:
    from tests.conftest import SetupIntegration


async def test_fake_client_carries_setup_and_push(
    hass: HomeAssistant,
    setup_integration: SetupIntegration,
) -> None:
    """A ``FakeClient`` behind ``build_session`` carries a real setup end to end.

    The oracle is the push at the end: the entity only changes state if the
    integration subscribed to the fake's stream and the fake's value reached a
    real entity — no wire, no harness, no mocked Home Assistant API.
    """
    fake = FakeClient()
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Synthetic Miniserver",
        data={
            CONF_HOST: "127.0.0.1",
            CONF_PORT: 80,
            CONF_USERNAME: "fake",
            CONF_PASSWORD: "fake",
            CONF_SSL: False,
        },
        version=CONFIG_ENTRY_VERSION,
        minor_version=CONFIG_ENTRY_MINOR_VERSION,
        unique_id=FAKE_SERIAL,
    )

    # The setup path reaches ``build_session`` through the ``_core``
    # namespace: ``_core/__init__.py`` binds the symbol at import time, so
    # that is the attribute to patch, not the ``entry`` module's binding.
    with probe_reply(FAKE_SERIAL), patch("custom_components.loxone_miniserver._core.build_session", return_value=fake):
        await setup_integration(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.session is fake

    entity_id = next(
        entity.entity_id
        for entity in er.async_get(hass).entities.values()
        if entity.config_entry_id == entry.entry_id and entity.unique_id == SWITCH_ACTION_UUID
    )
    state = hass.states.get(entity_id)
    assert state is not None
    assert state.state == "off"

    # The push travels the fake's event stream into the subscribed entity:
    # this is the part a vacuous stand-in (no delivery) cannot pass.
    fake.push(SWITCH_STATE_UUID, 1.0)
    await hass.async_block_till_done()
    state = hass.states.get(entity_id)
    assert state is not None
    assert state.state == "on"
