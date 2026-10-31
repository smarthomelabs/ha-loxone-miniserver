# Test harness (`tests/conftest.py`)

Illustrative; keep the shape, check names against the code and the pinned phcc. The aim: every test
goes through the real `hass`, and the only stand-in is the FakeMiniserver speaking the real wire
protocol.

```python
from collections.abc import AsyncGenerator, Awaitable, Callable

import pytest
from aioloxone.testing import FakeMiniserver
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant

from custom_components.loxone_miniserver.const import DOMAIN

FAKE_SERIAL = "504F94000000"  # synthetic, never a real device


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Let HA load custom_components/ from this repo."""


@pytest.fixture
async def fake_miniserver(aiohttp_server) -> AsyncGenerator[FakeMiniserver]:
    """A wire-level Miniserver replaying a redacted capture."""
    fake = FakeMiniserver.from_capture("tests/fixtures/recorded/basic-gen1-fw17")
    server = await aiohttp_server(fake.app)
    fake.bind(server)
    yield fake
    await fake.close()


@pytest.fixture
def mock_config_entry(fake_miniserver: FakeMiniserver) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="Miniserver",
        unique_id=FAKE_SERIAL,
        data={
            CONF_HOST: fake_miniserver.host,
            CONF_PORT: fake_miniserver.port,
            CONF_USERNAME: "test-user",
            CONF_PASSWORD: "test-password",
            CONF_VERIFY_SSL: False,
        },
    )


@pytest.fixture
def setup_integration(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> Callable[[], Awaitable[MockConfigEntry]]:
    async def _setup() -> MockConfigEntry:
        mock_config_entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()
        return mock_config_entry

    return _setup


@pytest.fixture
def push(hass: HomeAssistant, fake_miniserver: FakeMiniserver) -> Callable[[str, float], Awaitable[None]]:
    """Send one value-table event for a state uuid and let HA process it."""

    async def _push(state_uuid: str, value: float) -> None:
        await fake_miniserver.send_value(state_uuid, value)
        await hass.async_block_till_done()

    return _push
```

Notes:

- `aiohttp_server` comes from phcc's aiohttp plugin; if the pinned phcc does not expose it, start the
  fake through `aiohttp.test_utils.TestServer` in the fixture. Never bind to a non-loopback address.
- `FakeMiniserver` performs the real key exchange and token auth, frames binary headers and records
  every command it receives (`fake.received_commands`). Assert on those, plus HA state.
- To exercise errors: `fake.reply_code(command_prefix, 500)`, `fake.drop()`, `fake.close_with(4007)`
  (names illustrative; use the library's documented API). Patch `aioloxone` only for what the fake
  cannot do.

## Patterns

Service call, then read state back (never assume from the command):

```python
async def test_switch_turn_on(
    hass: HomeAssistant, setup_integration: Callable[[], Awaitable[MockConfigEntry]],
    fake_miniserver: FakeMiniserver, push: Callable[[str, float], Awaitable[None]],
) -> None:
    await setup_integration()
    await hass.services.async_call(
        Platform.SWITCH, SERVICE_TURN_ON, {ATTR_ENTITY_ID: "switch.hall"}, blocking=True
    )
    assert fake_miniserver.received_commands[-1].endswith("/on")
    assert hass.states.get("switch.hall").state == STATE_OFF  # unknown/off until confirmed
    await push(HALL_ACTIVE_UUID, 1.0)
    assert hass.states.get("switch.hall").state == STATE_ON
```

Command failure surfaces as a translated error:

```python
    fake_miniserver.reply_code("jdev/sps/io/", 500)
    with pytest.raises(HomeAssistantError) as exc:
        await hass.services.async_call(Platform.SWITCH, SERVICE_TURN_ON, {ATTR_ENTITY_ID: "switch.hall"}, blocking=True)
    assert exc.value.translation_key == "command_failed"
```

Setup failures (no log before raise):

```python
@pytest.mark.parametrize(
    ("failure", "state"),
    [
        pytest.param("connection", ConfigEntryState.SETUP_RETRY, id="not_ready"),
        pytest.param("auth", ConfigEntryState.SETUP_ERROR, id="auth_failed"),
    ],
)
async def test_setup_failure(...)
```

For `auth_failed` also assert a reauth flow started: `hass.config_entries.flow.async_progress()` has
one flow with `context["source"] == SOURCE_REAUTH`.

Config-flow error recovery in one test:

```python
@pytest.mark.parametrize(("side_effect", "error"), [
    pytest.param(LoxoneConnectionError, "cannot_connect", id="cannot_connect"),
    pytest.param(LoxoneAuthError, "invalid_auth", id="invalid_auth"),
    pytest.param(RuntimeError, "unknown", id="unknown"),
])
async def test_user_flow_recovers(hass: HomeAssistant, side_effect: type[Exception], error: str) -> None:
    ...  # first submit -> errors == {"base": error}; second submit -> FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == FAKE_SERIAL
```

Time-based behaviour:

```python
async def test_token_refresh(hass: HomeAssistant, freezer: FrozenDateTimeFactory, ...) -> None:
    freezer.tick(timedelta(hours=5))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
```
