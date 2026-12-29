"""Identity changes at the library boundary, using the in-memory Miniserver."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, override
from unittest.mock import patch

import pytest
from aioloxone import ApiKeyInfo, TokenChanged, TokenData
from aioloxone.protocol.timebase import loxone_time_to_2009_epoch
from aioloxone.testing import FakeClient, Fault
from aioloxone.testing.device import FAKE_FIRMWARE_VERSION
from aioloxone.testing.device import FAKE_SERIAL as OTHER
from aioloxone.transport import HttpApi
from custom_components.loxone_miniserver import entry as sessions
from custom_components.loxone_miniserver import issues, replaced
from custom_components.loxone_miniserver._core import config_flow
from custom_components.loxone_miniserver.compat.takeover import TAKEOVER_DATA_KEY
from custom_components.loxone_miniserver.const import CONF_TOKEN, DOMAIN
from custom_components.loxone_miniserver.structure_cache import StructureFileStore
from homeassistant.components.repairs import repairs_flow_manager
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_SSL,
    CONF_USERNAME,
    STATE_UNAVAILABLE,
    Platform,
)
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry
from tests.config_flow.conftest import STALE_TOKEN, submit
from tests.conftest import FAKE_PASSWORD, FAKE_SERIAL, FAKE_USERNAME
from tests.helpers import wait_until
from tests.probe import DATA, HOST, probe_reply
from yarl import URL

if TYPE_CHECKING:
    from collections.abc import Iterator

    from aioloxone import StructureStore
    from homeassistant.core import HomeAssistant
    from tests.conftest import SetupIntegration


def active_token() -> TokenData:
    """An unexpired synthetic token."""
    return replace(
        TokenData.from_mapping(STALE_TOKEN),
        valid_until=loxone_time_to_2009_epoch(datetime.now(UTC) + timedelta(days=1)),
    )


class Device(FakeClient):
    """The kit has no token store or serial swap knob. Model both here."""

    reported = FAKE_SERIAL
    final = URL.build(scheme="http", host=HOST)
    revoked = False
    issued = active_token()

    @property
    @override
    def probe(self) -> ApiKeyInfo | None:
        return replace(info, serial=self.reported) if (info := super().probe) else None

    async def preflight(self) -> tuple[ApiKeyInfo, str]:
        return ApiKeyInfo(serial=self.reported, version=FAKE_FIRMWARE_VERSION), str(self.final)

    @property
    @override
    def token(self) -> TokenData:
        return self.issued

    @override
    async def kill_token(self) -> bool:
        self.revoked = True
        return True


@pytest.fixture
def device() -> Iterator[Device]:
    """Run the same fake behind the probe and session APIs."""
    fake = Device()
    with (
        patch.object(HttpApi, "probe_api_key", side_effect=fake.preflight),
        patch.object(sessions, "MiniserverClient", return_value=fake),
        patch.object(config_flow, "MiniserverClient", return_value=fake),
        patch.object(replaced, "MiniserverClient", return_value=fake),
    ):
        yield fake


async def test_setup_refuses_before_login(hass: HomeAssistant, device: Device) -> None:
    """A stale address must yield a repair without opening even one session."""
    device.reported = OTHER
    entry = MockConfigEntry(domain=DOMAIN, unique_id=FAKE_SERIAL, data=DATA)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert device.probe is None
    assert entry.data == DATA


async def test_removal_checks_identity(hass: HomeAssistant, device: Device) -> None:
    """Entry deletion must never sign in to a replacement to revoke an old token."""
    assert await async_setup_component(hass, DOMAIN, {})
    device.reported = OTHER
    entry = MockConfigEntry(domain=DOMAIN, unique_id=FAKE_SERIAL, data={**DATA, **active_token().to_mapping()})
    entry.add_to_hass(hass)
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert device.probe is None
    assert not device.revoked


async def test_wrong_reconnect_stays_unavailable(
    hass: HomeAssistant, device: Device, setup_integration: SetupIntegration
) -> None:
    """A replacement answering a supervised retry cannot bring the switch back online."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id=FAKE_SERIAL, data=DATA)
    await setup_integration(hass, entry, platforms=[Platform.SWITCH])
    (switch,) = hass.states.async_all(Platform.SWITCH)
    assert switch.state != STATE_UNAVAILABLE
    device.reported = OTHER
    device.inject(Fault.CLOSE_1011)
    await wait_until(lambda: device.stats.reconnects == 1)
    await hass.async_block_till_done()
    state = hass.states.get(switch.entity_id)
    assert state is not None
    assert state.state == STATE_UNAVAILABLE
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"{issues.ISSUE_KEY_REPLACED}_{entry.entry_id}")


@pytest.mark.usefixtures("mock_setup_entry")
async def test_redirect_is_refused_before_login(hass: HomeAssistant, device: Device) -> None:
    """The right serial at a redirected port cannot authorise a login."""
    device.final = device.final.with_port(8080)
    form = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    retry = await submit(hass, form["flow_id"], DATA)
    assert retry["type"] is FlowResultType.FORM
    assert retry["errors"] == {"base": "cannot_connect"}
    assert device.probe is None
    device.final = device.final.with_port(80)
    result = await submit(hass, form["flow_id"], DATA)
    assert result["result"].unique_id == FAKE_SERIAL


def select_source(hass: HomeAssistant) -> MockConfigEntry:
    """Add a known v5 entry ready to select in the user flow."""
    source = MockConfigEntry(domain="loxone", version=5, unique_id=FAKE_SERIAL, data=DATA)
    source.add_to_hass(hass)
    return source


async def offer(hass: HomeAssistant, source: MockConfigEntry) -> dict[str, Any]:
    """Open the takeover offer."""
    menu = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    pick = await submit(hass, menu["flow_id"], {"next_step_id": "takeover_select"})
    return await submit(hass, pick["flow_id"], {"legacy_entry": source.entry_id})


@pytest.mark.parametrize("existing", [FAKE_SERIAL[::-1], OTHER], ids=["unclaimed", "claimed"])
async def test_wrong_takeover_neither_logs_in_nor_merges(hass: HomeAssistant, device: Device, existing: str) -> None:
    """A known mismatch takes precedence over a responder's existing entry."""
    source = select_source(hass)
    device.reported = OTHER
    MockConfigEntry(domain=DOMAIN, unique_id=existing, data=DATA).add_to_hass(hass)
    result = await offer(hass, source)
    assert result["step_id"] == "takeover_credentials"
    assert result["errors"] == {"base": "different_miniserver"}
    assert device.probe is None
    assert source.disabled_by is None
    device.reported = FAKE_SERIAL
    corrected = await submit(hass, result["flow_id"], {CONF_USERNAME: FAKE_USERNAME})
    assert corrected["step_id"] == "takeover_confirm"


async def test_discarded_validation_token_is_revoked(hass: HomeAssistant, device: Device) -> None:
    """Even cancelling at the preview leaves no unused validation session."""
    result = await offer(hass, select_source(hass))
    assert result["step_id"] == "takeover_confirm"
    assert device.revoked


@pytest.mark.usefixtures("mock_setup_entry")
@pytest.mark.parametrize(
    "changed",
    [
        pytest.param({"unique_id": OTHER}, id="identity"),
        pytest.param({"data": {**DATA, TAKEOVER_DATA_KEY: {"legacy_entry_id": "another"}}}, id="ownership"),
    ],
)
async def test_merge_rechecks_target(hass: HomeAssistant, device: Device, changed: dict[str, Any]) -> None:
    """Abort if the merge target changed while the form was open."""
    source = select_source(hass)
    target = MockConfigEntry(domain=DOMAIN, unique_id=FAKE_SERIAL, data=DATA)
    target.add_to_hass(hass)
    form = await offer(hass, source)
    assert form["step_id"] == "takeover_merge"
    hass.config_entries.async_update_entry(target, **changed)
    before = dict(target.data)
    result = await submit(hass, form["flow_id"], {})
    assert result["reason"] == "already_configured"
    assert source.disabled_by is None
    assert target.data == before
    assert device.probe is None


@pytest.mark.usefixtures("mock_setup_entry")
async def test_repair_redisplays_changed_candidate(hass: HomeAssistant, device: Device) -> None:
    """A changed responder requires fresh confirmation before login."""
    assert await async_setup_component(hass, DOMAIN, {})
    entry = MockConfigEntry(domain=DOMAIN, unique_id=FAKE_SERIAL, data=DATA)
    entry.add_to_hass(hass)
    issues.async_raise_miniserver_replaced(hass, entry, new_serial=FAKE_SERIAL[::-1])
    assert await async_setup_component(hass, "repairs", {})
    manager = repairs_flow_manager(hass)
    assert manager
    form = await manager.async_init(DOMAIN, context={"issue_id": f"{issues.ISSUE_KEY_REPLACED}_{entry.entry_id}"})
    device.reported = OTHER
    retry = await manager.async_configure(form["flow_id"], {CONF_PASSWORD: FAKE_PASSWORD})
    assert retry["type"] is FlowResultType.FORM
    assert retry["description_placeholders"]
    assert retry["description_placeholders"]["new_serial"] == OTHER
    assert device.probe is None
    assert entry.unique_id == FAKE_SERIAL
    done = await manager.async_configure(retry["flow_id"], {CONF_PASSWORD: FAKE_PASSWORD})
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert entry.unique_id == OTHER


@pytest.mark.usefixtures("mock_setup_entry")
@pytest.mark.parametrize(
    ("flow", "changes"),
    [
        pytest.param("reauth", {CONF_PASSWORD: FAKE_PASSWORD}, id="reauth"),
        pytest.param("reconfigure", {CONF_HOST: HOST, CONF_PORT: 80, CONF_SSL: False}, id="reconfigure"),
    ],
)
async def test_superseded_token_is_revoked(
    hass: HomeAssistant, device: Device, flow: str, changes: dict[str, Any]
) -> None:
    """Revoke the previous session without revoking the new one."""
    old = Device()
    previous = old.issued = replace(old.token, token=old.token.token[::-1])
    entry = MockConfigEntry(domain=DOMAIN, unique_id=FAKE_SERIAL, data={**DATA, **previous.to_mapping()})
    entry.add_to_hass(hass)
    start = {"reauth": entry.start_reauth_flow, "reconfigure": entry.start_reconfigure_flow}
    form = await start[flow](hass)
    with patch.object(sessions, "MiniserverClient", return_value=old):
        result = await submit(hass, form["flow_id"], changes)
        await hass.async_block_till_done()
    assert result["reason"] == f"{flow}_successful"
    assert old.revoked
    assert not device.revoked


@pytest.mark.usefixtures("mock_setup_entry")
async def test_repair_rechecks_login_identity(hass: HomeAssistant, device: Device) -> None:
    """A swap after confirmation must leave the registry and credentials untouched."""
    assert await async_setup_component(hass, DOMAIN, {})
    entry = MockConfigEntry(domain=DOMAIN, unique_id=FAKE_SERIAL, data=DATA)
    entry.add_to_hass(hass)
    issues.async_raise_miniserver_replaced(hass, entry, new_serial=OTHER)
    assert await async_setup_component(hass, "repairs", {})
    manager = repairs_flow_manager(hass)
    assert manager
    form = await manager.async_init(DOMAIN, context={"issue_id": f"{issues.ISSUE_KEY_REPLACED}_{entry.entry_id}"})
    device.reported = FAKE_SERIAL[::-1]
    with probe_reply(OTHER):
        retry = await manager.async_configure(form["flow_id"], {CONF_PASSWORD: FAKE_PASSWORD})
    assert retry["type"] is FlowResultType.FORM
    assert retry["errors"] == {"base": "cannot_connect"}
    assert entry.unique_id == FAKE_SERIAL
    assert entry.data == DATA
    assert device.revoked


async def test_swap_during_login_cannot_persist_project_or_token(hass: HomeAssistant) -> None:
    """The login pass can differ from the first probe and publish before connect returns."""

    class SwappedDevice(Device):
        reported = OTHER

        def __init__(self, *args: Any, structure_store: StructureStore, **kwargs: Any) -> None:
            super().__init__()
            self.cache = structure_store

        @override
        def subscribe_events(self, cb: Any) -> Any:
            self.deliver = cb
            return super().subscribe_events(cb)

        @override
        async def connect(self) -> None:
            await super().connect()
            self.deliver(TokenChanged(token=self.token))
            await self.cache.save(b"{}", "new project")

    entry = MockConfigEntry(domain=DOMAIN, unique_id=FAKE_SERIAL, data=DATA)
    entry.add_to_hass(hass)
    with probe_reply(FAKE_SERIAL), patch.object(sessions, "MiniserverClient", SwappedDevice):
        await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    cache = StructureFileStore(hass, entry.entry_id)
    assert await cache.load() is None
    assert CONF_TOKEN not in entry.data
