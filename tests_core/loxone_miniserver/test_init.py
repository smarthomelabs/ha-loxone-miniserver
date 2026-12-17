"""Test config entry setup, retries, device registration, unload, removal, and migration."""

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import replace
from typing import Any

import homeassistant.components.loxone_miniserver as integration
import pytest
from aioloxone import (
    ConnectionState,
    LoxoneConnectionError,
    LoxoneError,
    LoxoneUnsupportedError,
    SessionEvent,
    StructureChanged,
    TokenChanged,
    TokenData,
    Unsubscribe,
)
from aioloxone.structure import parse_structure
from aioloxone.testing import SWITCH_ACTION_UUID, FakeClient, Fault, default_states, default_structure
from homeassistant.components.loxone_miniserver import switch, unique_ids
from homeassistant.components.loxone_miniserver.const import (
    CONF_PASSWORD,
    CONF_TOKEN,
    CONF_TOKEN_HASH_ALG,
    CONF_TOKEN_VALID_UNTIL,
    DOMAIN,
)
from homeassistant.components.loxone_miniserver.devices import device_control
from homeassistant.components.loxone_miniserver.entity import strip_device_prefix
from homeassistant.components.loxone_miniserver.platform_setup import PlannedEntity, plan_entities, plan_entry
from homeassistant.components.loxone_miniserver.registry import ControlSchema, is_unmatched
from homeassistant.components.loxone_miniserver.runtime import AUTH_FAILURES, LoxoneRuntime, signal_connection
from homeassistant.components.loxone_miniserver.serial import same_serial
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_RESTORED, EVENT_STATE_CHANGED, STATE_UNAVAILABLE, Platform
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from pytest_homeassistant.common import MockConfigEntry

from .conftest import (
    FIRMWARE_BELOW_FLOOR,
    MINISERVER_SERIAL,
    SessionSeam,
    reauth_flows,
    setup_entry,
    synthetic_entry,
    wait_until,
)

_SYNTHETIC_TOKEN = "synthetic-token"  # noqa: S105 - a synthetic value, not a secret
_OUR_LOGGERS = (integration.__name__, "aioloxone")

SECOND_SERIAL = "504F94000002"

#: Use different UUID prefixes to keep the two synthetic structures disjoint.
_UUID_FAMILY = "0f1e5a17"


def _ours(caplog: pytest.LogCaptureFixture, level: int) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name.startswith(_OUR_LOGGERS) and r.levelno >= level]


def _shifted(document: dict[str, Any]) -> dict[str, Any]:
    """Return *document* with every family uuid moved to another prefix."""
    shifted: dict[str, Any] = json.loads(json.dumps(document).replace(_UUID_FAMILY, "0f1e5b17"))
    return shifted


class _RefusesStreamArming(FakeClient):
    """Refuse to start a Miniserver's state stream."""

    async def start_updates(self) -> None:
        """Fail the pass after the platforms were forwarded, like a refused arming command."""
        message = "the fake refused to arm the push stream"
        raise LoxoneConnectionError(message, reason="network")


async def test_unreachable_miniserver_retries_quietly(
    hass: HomeAssistant,
    fake_session: SessionSeam,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Retry an unreachable Miniserver without logging a warning."""
    refused = FakeClient(serial=MINISERVER_SERIAL)
    refused.inject(Fault.REFUSE_CONNECTIONS)  # every connection attempt is refused
    fake_session.add(refused)
    entry = synthetic_entry()

    await setup_entry(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.error_reason_translation_key == "cannot_connect"
    assert _ours(caplog, logging.WARNING) == []
    assert reauth_flows(hass, entry) == []
    await hass.config_entries.async_unload(entry.entry_id)


async def test_wrong_password_fails_setup(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """Fail setup with a translated authentication error when the password is rejected."""
    refusing = FakeClient(serial=MINISERVER_SERIAL)
    refusing.inject(Fault.HTTP_STATUS, code=401)
    fake_session.add(refusing)
    overrides: dict[str, Any] = {CONF_PASSWORD: "not-the-password"}
    entry = synthetic_entry(**overrides)

    await setup_entry(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == "invalid_auth"
    assert refusing.state is not ConnectionState.CONNECTED  # the failed pass left nothing open


@pytest.mark.parametrize(
    ("fault", "key"),
    [
        pytest.param(Fault.CLOSE_4003, "user_blocked", id="close-4003"),
        pytest.param(Fault.CLOSE_4006, "user_disabled", id="close-4006"),
    ],
)
async def test_fatal_auth_answers_at_setup(
    hass: HomeAssistant,
    fake_session: SessionSeam,
    fault: Fault,
    key: str,
) -> None:
    """Fail setup with the appropriate error when the user is blocked or disabled."""
    fatal = FakeClient(serial=MINISERVER_SERIAL)
    fatal.inject(fault)
    fake_session.add(fatal)
    entry = synthetic_entry()

    await setup_entry(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == key


async def test_start_updates_failure_unloads_the_platforms_and_retries(
    hass: HomeAssistant,
    fake_session: SessionSeam,
    caplog: pytest.LogCaptureFixture,
    entity_registry: er.EntityRegistry,
) -> None:
    """Unload the forwarded platforms before retrying a failed stream start."""
    fake_session.add(_RefusesStreamArming(serial=MINISERVER_SERIAL), FakeClient(serial=MINISERVER_SERIAL))
    entry = synthetic_entry()

    await setup_entry(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.error_reason_translation_key == "cannot_connect"
    orphaned = hass.states.get(_switch_entity(entity_registry, entry))
    # Home Assistant can retain a restored state after the live entity is unloaded.
    assert orphaned is not None
    assert orphaned.state == STATE_UNAVAILABLE
    assert orphaned.attributes.get(ATTR_RESTORED)

    caplog.clear()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    reloaded = hass.config_entries.async_get_entry(entry.entry_id)
    assert reloaded is not None
    assert reloaded.state is ConfigEntryState.LOADED
    state = hass.states.get(_switch_entity(entity_registry, entry))
    assert state is not None
    assert state.state == "off"
    assert [r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR] == []
    assert await hass.config_entries.async_unload(entry.entry_id)


def _switch_entity(entity_registry: er.EntityRegistry, entry: MockConfigEntry) -> str:
    """Return the entity id of the fake's switch for *entry*."""
    return next(
        entity.entity_id
        for entity in er.async_entries_for_config_entry(entity_registry, entry.entry_id)
        if entity.unique_id == SWITCH_ACTION_UUID
    )


async def test_unload_closes_the_session_and_keeps_the_token(
    hass: HomeAssistant,
    fake_session: SessionSeam,
    caplog: pytest.LogCaptureFixture,
    entity_registry: er.EntityRegistry,
) -> None:
    """Close the session and release the platform at unload while keeping the token."""
    event_unsubscribes: list[int] = []

    class TrackedSession(FakeClient):
        close_calls = 0

        async def close(self) -> None:
            """Record each requested close, including redundant ones."""
            self.close_calls += 1
            await super().close()

        def subscribe_events(self, cb: Callable[[SessionEvent], Awaitable[None] | None]) -> Unsubscribe:
            """Record each call to the returned event unsubscribe."""
            unsubscribe = super().subscribe_events(cb)
            subscription = len(event_unsubscribes)
            event_unsubscribes.append(0)

            def tracked_unsubscribe() -> None:
                event_unsubscribes[subscription] += 1
                unsubscribe()

            return tracked_unsubscribe

    session = TrackedSession(serial=MINISERVER_SERIAL)
    fake_session.add(session)
    entry = synthetic_entry()
    await setup_entry(hass, entry)
    data_before = dict(entry.data)
    caplog.set_level(logging.INFO)

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.NOT_LOADED
    assert session.state is ConnectionState.CLOSED
    assert session.close_calls == 1
    assert event_unsubscribes
    assert event_unsubscribes == [1] * len(event_unsubscribes)
    orphaned = hass.states.get(_switch_entity(entity_registry, entry))
    # Home Assistant can retain a restored state after the live entity is unloaded.
    assert orphaned is not None
    assert orphaned.attributes.get(ATTR_RESTORED)
    assert not any("killtoken" in sent.command for sent in session.sent)
    assert dict(entry.data) == data_before
    leftover = [
        task.get_name()
        for task in asyncio.all_tasks()
        if task.get_name().startswith(("aioloxone-", f"{DOMAIN} session")) and not task.done()
    ]
    assert leftover == []
    assert _ours(caplog, logging.INFO) == []


async def test_two_entries_are_isolated(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """Keep one Miniserver connected when another entry unloads."""
    first = FakeClient(serial=MINISERVER_SERIAL)
    second = FakeClient(
        serial=SECOND_SERIAL,
        structure=_shifted(default_structure()),
        states=_shifted(dict(default_states())),
    )
    fake_session.add(first, second)
    entry_one = synthetic_entry()
    entry_two = synthetic_entry(serial=SECOND_SERIAL)
    await setup_entry(hass, entry_one)
    await setup_entry(hass, entry_two)
    assert entry_one.runtime_data.hub_device_id != entry_two.runtime_data.hub_device_id
    assert entry_one.runtime_data.session is first
    assert entry_two.runtime_data.session is second
    assert set(entry_one.runtime_data.structure.controls).isdisjoint(entry_two.runtime_data.structure.controls)

    assert await hass.config_entries.async_unload(entry_one.entry_id)
    await hass.async_block_till_done()

    assert entry_one.state is ConfigEntryState.NOT_LOADED
    assert entry_two.state is ConfigEntryState.LOADED
    assert entry_two.runtime_data.connected is True
    assert entry_two.runtime_data.session.state is ConnectionState.CONNECTED


async def test_the_hub_device_is_registered_in_full(
    hass: HomeAssistant,
    fake_session: SessionSeam,
    device_registry: dr.DeviceRegistry,
    area_registry: ar.AreaRegistry,
) -> None:
    """Check the hub's registry identity and metadata and the control's suggested area."""
    entry = synthetic_entry()
    await setup_entry(hass, entry)

    by_id = device_registry.async_get(entry.runtime_data.hub_device_id)
    hub = device_registry.async_get_device_by_identifier((DOMAIN, MINISERVER_SERIAL), entry.entry_id)

    assert by_id is not None
    assert hub is by_id
    assert hub.identifiers == {(DOMAIN, MINISERVER_SERIAL)}
    assert hub.connections == {(CONNECTION_NETWORK_MAC, "50:4f:94:00:00:01")}
    assert hub.manufacturer == "Loxone"
    assert hub.model == "Miniserver (Gen 1)"
    assert hub.name == "Synthetic Miniserver"
    assert hub.serial_number == MINISERVER_SERIAL
    assert hub.sw_version == "17.0.0.0"
    assert hub.configuration_url == "http://127.0.0.1"
    assert hub.via_device_id is None
    assert hub.area_id is None

    control = device_registry.async_get_device_by_identifier((DOMAIN, SWITCH_ACTION_UUID), entry.entry_id)
    assert control is not None
    assert control.area_id is not None
    room = area_registry.async_get_area(control.area_id)
    assert room is not None
    assert room.name == "Synthetic Room"


async def test_two_hubs_keep_distinct_devices(
    hass: HomeAssistant,
    fake_session: SessionSeam,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Register separate hub devices for two Miniservers."""
    first = FakeClient(serial=MINISERVER_SERIAL)
    second = FakeClient(
        serial=SECOND_SERIAL,
        structure=_shifted(default_structure()),
        states=_shifted(dict(default_states())),
    )
    fake_session.add(first, second)
    entry_one = synthetic_entry()
    entry_two = synthetic_entry(serial=SECOND_SERIAL)
    await setup_entry(hass, entry_one)
    await setup_entry(hass, entry_two)

    hub_one = device_registry.async_get_device_by_identifier((DOMAIN, MINISERVER_SERIAL), entry_one.entry_id)
    hub_two = device_registry.async_get_device_by_identifier((DOMAIN, SECOND_SERIAL), entry_two.entry_id)

    assert hub_one is not None
    assert hub_two is not None
    assert hub_one.id == entry_one.runtime_data.hub_device_id
    assert hub_two.id == entry_two.runtime_data.hub_device_id
    assert hub_two.identifiers == {(DOMAIN, SECOND_SERIAL)}
    assert hub_one.identifiers.isdisjoint(hub_two.identifiers)


async def test_connection_loss_and_recovery_log_once_each_at_info(
    hass: HomeAssistant,
    fake_session: SessionSeam,
    caplog: pytest.LogCaptureFixture,
    entity_registry: er.EntityRegistry,
) -> None:
    """Log connection loss and recovery once each and update entity availability."""
    entry = synthetic_entry()
    await setup_entry(hass, entry)
    session = entry.runtime_data.session
    flips: list[bool] = []
    written: list[str] = []
    entity_id = _switch_entity(entity_registry, entry)
    observed = asyncio.Event()

    @callback
    def record_connection(connected: bool) -> None:  # noqa: FBT001 - dispatcher payload
        flips.append(connected)
        observed.set()

    @callback
    def record(event: Event[Any]) -> None:
        if event.data["entity_id"] == entity_id:
            written.append("-" if event.data["new_state"] is None else event.data["new_state"].state)
            observed.set()

    async def drop_and_wait_for_transitions(count: int) -> None:
        session.inject(Fault.DROP_TCP)
        async with asyncio.timeout(5):
            while min(len(flips), len(written)) < count:
                await observed.wait()
                observed.clear()
        await hass.async_block_till_done()

    unsubscribe_connection = async_dispatcher_connect(hass, signal_connection(entry.entry_id), record_connection)
    unsubscribe_state = hass.bus.async_listen(EVENT_STATE_CHANGED, record)
    caplog.set_level(logging.INFO)
    caplog.clear()

    try:
        await drop_and_wait_for_transitions(2)
        assert session.stats.reconnects == 1
        assert entry.runtime_data.connected is True
        assert session.state is ConnectionState.CONNECTED

        await drop_and_wait_for_transitions(4)
        assert session.stats.reconnects == 2
    finally:
        unsubscribe_connection()
        unsubscribe_state()
    assert flips == [False, True, False, True]
    assert written == [STATE_UNAVAILABLE, "off"] * 2
    ours = _ours(caplog, logging.INFO)
    assert [r.levelno for r in ours] == [logging.INFO] * 4
    assert [r.getMessage().split(";")[0] for r in ours] == [
        f"Lost the connection to the Miniserver (entry {entry.entry_id})",
        f"The connection to the Miniserver (entry {entry.entry_id}) is back",
    ] * 2


async def test_newer_major_version_is_a_migration_error(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """Reject an entry from a newer major version before connecting."""
    entry = synthetic_entry(version=2, minor_version=1)

    await setup_entry(hass, entry)

    assert entry.state is ConfigEntryState.MIGRATION_ERROR
    assert fake_session.calls == 0


async def test_home_assistant_stop_ends_the_session(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """Stop the entry's session when Home Assistant shuts down."""
    entry = synthetic_entry()
    await setup_entry(hass, entry)
    name = f"{DOMAIN} session {entry.entry_id}"
    assert [t for t in asyncio.all_tasks() if t.get_name() == name and not t.done()]

    await hass.async_stop(force=True)

    assert [t for t in asyncio.all_tasks() if t.get_name() == name and not t.done()] == []


class _FirmwareBelowFloor(FakeClient):
    """Refuse the probe when the firmware is below the supported version."""

    async def connect(self) -> None:
        """Refuse the pass with the library's firmware-floor reason."""
        feature = "miniserver firmware"
        message = "firmware 9.0.0.0 is below the supported floor"
        raise LoxoneUnsupportedError(feature, message, reason=FIRMWARE_BELOW_FLOOR)


async def test_a_replaced_miniserver_fails_setup_under_its_own_key(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """Reject a different Miniserver at the stored address with a specific setup error."""
    fake_session.add(FakeClient(serial=SECOND_SERIAL))
    entry = synthetic_entry()  # the entry claims MINISERVER_SERIAL

    await setup_entry(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == "miniserver_replaced"


async def test_firmware_below_the_floor_is_a_friendly_error(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """Report the minimum supported firmware in the setup error."""
    fake_session.add(_FirmwareBelowFloor())
    entry = synthetic_entry()

    await setup_entry(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == "firmware_unsupported"
    assert entry.error_reason_translation_placeholders == {"minimum_firmware": "10.2.0"}


def _ledger(hass: HomeAssistant) -> dict[str, Any]:
    """Return the integration's authentication failure ledger."""
    ledgers: dict[str, Any] = hass.data.get(AUTH_FAILURES, {})
    return ledgers


async def test_removal_without_a_token_builds_no_session(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """Remove an entry without connecting when it has no stored token."""
    entry = synthetic_entry()  # a finished user flow without a token in data
    await setup_entry(hass, entry)
    assert entry.entry_id in _ledger(hass)
    assert fake_session.calls == 1

    await hass.config_entries.async_remove(entry.entry_id)

    assert fake_session.calls == 1
    assert entry.entry_id not in _ledger(hass)


async def test_removal_revokes_the_stored_token(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """Connect briefly to revoke the stored token once on removal."""
    stored: dict[str, Any] = {
        CONF_TOKEN: _SYNTHETIC_TOKEN,
        CONF_TOKEN_VALID_UNTIL: 1,
        CONF_TOKEN_HASH_ALG: "SHA256",
    }
    entry = synthetic_entry(**stored)
    await setup_entry(hass, entry)
    fake_session.add(FakeClient(serial=MINISERVER_SERIAL))

    await hass.config_entries.async_remove(entry.entry_id)

    assert fake_session.calls == 2  # the kill-token session was built
    assert entry.entry_id not in _ledger(hass)


async def test_removal_proceeds_when_the_token_cannot_be_revoked(
    hass: HomeAssistant,
    fake_session: SessionSeam,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Remove the entry even when token revocation fails."""
    stored: dict[str, Any] = {
        CONF_TOKEN: _SYNTHETIC_TOKEN,
        CONF_TOKEN_VALID_UNTIL: 1,
        CONF_TOKEN_HASH_ALG: "SHA256",
    }
    entry = synthetic_entry(**stored)
    await setup_entry(hass, entry)
    unreachable = FakeClient(serial=MINISERVER_SERIAL)
    unreachable.inject(Fault.REFUSE_CONNECTIONS)
    fake_session.add(unreachable)

    await hass.config_entries.async_remove(entry.entry_id)

    assert any("could not be revoked" in r.getMessage() for r in _ours(caplog, logging.DEBUG))
    assert entry.entry_id not in _ledger(hass)


class _Posting(FakeClient):
    """Expose event posting on the fake client."""

    def post(self, event: TokenChanged | StructureChanged) -> None:
        """Queue one session event for the entry's subscriber."""
        self._post_event(event)


async def test_an_unreadable_stored_token_falls_back_to_the_password(
    hass: HomeAssistant,
    fake_session: SessionSeam,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Log in with the stored password when the token is unreadable."""
    unreadable: dict[str, Any] = {
        CONF_TOKEN: "stale",
        CONF_TOKEN_VALID_UNTIL: "not-a-number",
        CONF_TOKEN_HASH_ALG: "SHA256",
    }
    entry = synthetic_entry(**unreadable)

    assert await setup_entry(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    assert any("unreadable" in r.getMessage() for r in _ours(caplog, logging.DEBUG))


async def test_a_new_token_is_written_to_the_entry_now(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """Persist a refreshed token without reloading the entry or logging the token."""
    poster = _Posting(serial=MINISERVER_SERIAL)
    fake_session.add(poster)
    entry = synthetic_entry()
    await setup_entry(hass, entry)

    renewed = TokenData(token=_SYNTHETIC_TOKEN, valid_until=123, hash_alg="SHA256")
    poster.post(TokenChanged(token=renewed))
    await wait_until(lambda: entry.data.get(CONF_TOKEN) == _SYNTHETIC_TOKEN)
    assert entry.data[CONF_TOKEN_VALID_UNTIL] == 123
    assert entry.data[CONF_TOKEN_HASH_ALG] == "SHA256"


async def test_a_changed_structure_is_adopted_without_a_reload(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """Update the runtime structure from the session event without reloading."""
    poster = _Posting(serial=MINISERVER_SERIAL)
    fake_session.add(poster)
    entry = synthetic_entry()
    await setup_entry(hass, entry)
    stamp = "2026-02-02 00:00:00"

    poster.set_last_modified(stamp)  # re-parses, applies and posts StructureChanged

    await wait_until(lambda: entry.runtime_data.structure.last_modified == stamp)


class _Ends(FakeClient):
    """End the session with a final library error."""

    async def run(self) -> None:
        """End the session for good."""
        message = "ended"
        raise LoxoneError(message)


async def test_a_session_that_ends_is_logged_quietly(
    hass: HomeAssistant,
    fake_session: SessionSeam,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Log a final session error at debug level while keeping the entry loaded."""
    fake_session.add(_Ends(serial=MINISERVER_SERIAL))
    entry = synthetic_entry()

    assert await setup_entry(hass, entry)

    await wait_until(lambda: any("session ended" in r.getMessage() for r in _ours(caplog, logging.DEBUG)))
    assert entry.state is ConfigEntryState.LOADED


def _default_control() -> Any:
    """Return the plain switch from the fake Miniserver's default structure."""
    structure = parse_structure(default_structure())
    return next(c for c in structure.all_controls.values() if c.uuid_action == SWITCH_ACTION_UUID)


def test_primary_refuses_an_empty_uuid_action() -> None:
    """Reject an empty action UUID as a unique ID."""
    control = replace(_default_control(), uuid_action="")
    with pytest.raises(ValueError, match="must not be empty"):
        unique_ids.primary(control)


def test_a_planned_entity_carries_its_frozen_identity() -> None:
    """Use the row's unique ID builder and platform for the registry key."""
    control = _default_control()
    row = switch.SCHEMAS[0]
    planned = PlannedEntity(control=control, schema=row, device_control=control)
    assert planned.unique_id == control.uuid_action
    assert planned.registry_key == (str(Platform.SWITCH), control.uuid_action)


def test_plan_entities_answers_the_pure_plan_both_ways() -> None:
    """Plan entities in structure order with and without a platform filter."""
    structure = parse_structure(default_structure())
    row = switch.SCHEMAS[0]
    assert [item.control.uuid_action for item in plan_entities(structure, schemas=(row,))]
    filtered = plan_entities(structure, platform=Platform.SWITCH, schemas=(row,))
    assert [item.control.uuid_action for item in filtered]


async def test_the_plan_hands_out_the_device_controls(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """List each device-owning control once in plan order."""
    entry = synthetic_entry()
    await setup_entry(hass, entry)

    plan = plan_entry(hass, entry, entry.runtime_data.structure)

    assert plan.entities
    owners = plan.device_controls()
    assert owners
    assert len(owners) == len({owner.uuid for owner in owners})


def test_a_schema_gate_decides_by_its_own_callable() -> None:
    """Exercise the schema gates with and without their optional predicates."""
    control = _default_control()
    row = switch.SCHEMAS[0]
    silent = ControlSchema(
        control_types=row.control_types,
        platform=row.platform,
        description=row.description,
        entity_cls=row.entity_cls,
        predicate=lambda control_: False,
    )
    assert not silent.matches(control)
    assert row.wanted_by(control, None, {})
    assert not row.excludes(control, None)
    assert not row.refused_by(control)
    gated = ControlSchema(
        control_types=row.control_types,
        platform=row.platform,
        description=row.description,
        entity_cls=row.entity_cls,
        wanted=lambda *_: False,
        exclude=lambda *_: True,
        refused=lambda *_: True,
    )
    assert not gated.wanted_by(control, None, {})
    assert gated.excludes(control, None)
    assert gated.refused_by(control)


def test_is_unmatched_follows_the_applying_rows() -> None:
    """Mark a visible control as unmatched when no row applies to it."""
    control = _default_control()
    assert is_unmatched(control, [])
    assert not is_unmatched(control, [switch.SCHEMAS[0]])


def test_a_row_refuses_a_sub_control_it_does_not_own_and_the_child_rides_its_parent() -> None:
    """Skip a sub-control in a top-level row and use its parent's device."""
    document = json.loads(json.dumps(default_structure()))
    key = next(k for k, v in document["controls"].items() if v.get("uuidAction") == SWITCH_ACTION_UUID)
    document["controls"][f"{key}/0"] = {
        **document["controls"][key],
        "uuidAction": f"{SWITCH_ACTION_UUID}/0",
        "name": "Circuit 1",
    }
    structure = parse_structure(document)
    parent = next(c for c in structure.all_controls.values() if c.uuid_action == SWITCH_ACTION_UUID)
    child = next(c for c in structure.all_controls.values() if c.uuid_action == f"{SWITCH_ACTION_UUID}/0")

    assert child.parent == parent.uuid
    assert not switch.SCHEMAS[0].matches(child, parent)  # sub_controls=False
    assert device_control(child, structure) is parent
    assert device_control(parent, structure) is parent


def test_the_device_prefix_is_stripped_once() -> None:
    """Strip only a leading device name that leaves a distinct entity name."""
    assert strip_device_prefix("Kitchen Downlight", "Kitchen") == "Downlight"
    assert strip_device_prefix("Kitchen", "Kitchen") == "Kitchen"
    assert strip_device_prefix("Kitchen ", "Kitchen") == "Kitchen "
    assert strip_device_prefix("My Kitchen Light", "Kitchen") == "My Kitchen Light"


def test_same_serial_matches_nothing_when_a_side_is_absent() -> None:
    """Compare normalized serials and reject comparisons with a missing serial."""
    assert not same_serial("", None)
    assert not same_serial(MINISERVER_SERIAL, None)
    assert same_serial(MINISERVER_SERIAL, MINISERVER_SERIAL.lower())


def test_a_runtime_without_a_plan_reads_the_empty_plan() -> None:
    """Return an empty entity plan before entry setup builds one."""
    runtime = LoxoneRuntime(session=None, structure=None, hub_device_id="x", serial="000000000000")
    assert runtime.plan.entities == ()
