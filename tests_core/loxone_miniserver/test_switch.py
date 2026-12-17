"""Test switch discovery, reported state, availability, subscriptions, and commands."""

import itertools
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any, Final
from unittest.mock import patch

import pytest
from aioloxone import (
    Command,
    CommandResult,
    LoxoneArgumentError,
    LoxoneConnectionError,
    LoxoneError,
    LoxoneLockedError,
    Snapshot,
    StateValue,
)
from aioloxone.structure import parse_structure
from aioloxone.testing import SWITCH_ACTION_UUID, FakeClient, Fault
from homeassistant.components.loxone_miniserver import switch
from homeassistant.components.loxone_miniserver.const import DOMAIN
from homeassistant.const import (
    EVENT_STATE_CHANGED,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .conftest import MINISERVER_SERIAL, SessionSeam, setup_entry, synthetic_entry

if TYPE_CHECKING:
    from homeassistant.core import State

    from .conftest import Loaded

P: Final = "00000000-0000-0000-000000000000"
HALL, HALL_ACTIVE = P + "e001", P + "e002"
PORCH, PORCH_ACTIVE, PORCH_LOCK = P + "e011", P + "e012", P + "e019"
GARAGE, GARAGE_ACTIVE = P + "e021", P + "e022"

#: The fixture contains two writable switches and one marked read-only by restrictions bit 1.
SWITCH_HOUSE: Final[dict[str, Any]] = {
    "lastModified": "2026-01-01 00:00:00",
    "msInfo": {"serialNr": "000000000000", "msName": "Synthetic Miniserver", "projectName": "Synthetic House"},
    "rooms": {P + "a001": {"uuid": P + "a001", "name": "Synthetic Room", "defaultRating": 0}},
    "cats": {P + "a002": {"uuid": P + "a002", "name": "Synthetic Category", "defaultRating": 0}},
    "controls": {
        HALL: {
            "name": "Hall Light",
            "type": "Switch",
            "uuidAction": HALL,
            "room": P + "a001",
            "cat": P + "a002",
            "defaultRating": 0,
            "isSecured": False,
            "details": {},
            "states": {"active": HALL_ACTIVE},
        },
        PORCH: {
            "name": "Porch Switch",
            "type": "Switch",
            "uuidAction": PORCH,
            "room": P + "a001",
            "cat": P + "a002",
            "defaultRating": 0,
            "isSecured": False,
            "details": {"jLockable": True},
            "states": {"active": PORCH_ACTIVE, "jLocked": PORCH_LOCK},
        },
        GARAGE: {
            "name": "Garage Socket",
            "type": "Switch",
            "uuidAction": GARAGE,
            "room": P + "a001",
            "cat": P + "a002",
            "defaultRating": 0,
            "isSecured": False,
            "details": {},
            "states": {"active": GARAGE_ACTIVE},
            "restrictions": 2,
        },
    },
}


def _entity_id(entity_registry: er.EntityRegistry, uid: str) -> str:
    entity_id = entity_registry.async_get_entity_id("switch", DOMAIN, uid)
    assert entity_id is not None, uid
    return entity_id


def _state(hass: HomeAssistant, entity_id: str) -> State:
    state = hass.states.get(entity_id)
    assert state is not None, entity_id
    return state


def _writes(client: FakeClient) -> list[str]:
    """Return accepted control commands as action UUID and command pairs."""
    return [f"{cmd.args[0]}/{cmd.args[1]}" for cmd in client.sent if cmd.route == "jdev/sps/io"]


async def _call(hass: HomeAssistant, service: str, entity_id: str) -> None:
    await hass.services.async_call("switch", service, {"entity_id": entity_id}, blocking=True)


async def _push(hass: HomeAssistant, client: FakeClient, entity_id: str, uuid: str, value: float | str) -> State:
    """Push one value and wait until the subscribed entity has written it."""
    client.push(uuid, value)
    await hass.async_block_till_done()
    return _state(hass, entity_id)


async def test_the_switch_inventory(
    entity_registry: er.EntityRegistry,
    fake_miniserver: Callable[..., Awaitable[Loaded]],
) -> None:
    """Create the writable switches with device names and omit the read-only switch."""
    loaded: Loaded = await fake_miniserver(structure=SWITCH_HOUSE, states={})
    entries = er.async_entries_for_config_entry(entity_registry, loaded.entry.entry_id)
    built = {entry.unique_id: entry for entry in entries if entry.domain == "switch"}

    assert set(built) == {HALL, PORCH}
    assert GARAGE not in built  # read-only (restrictions bit 1)
    for uid in (HALL, PORCH):
        assert built[uid].original_name is None  # the main entity, named by its device
        assert built[uid].entity_category is None


async def test_a_nested_switch_is_not_registered(
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    fake_miniserver: Callable[..., Awaitable[Loaded]],
) -> None:
    """Keep the parent switch and omit its nested switch and the nested device."""
    child = f"{HALL}/0"
    controls = {
        **SWITCH_HOUSE["controls"],
        child: {**SWITCH_HOUSE["controls"][HALL], "uuidAction": child, "name": "Nested Switch"},
    }
    loaded: Loaded = await fake_miniserver(structure={**SWITCH_HOUSE, "controls": controls}, states={})
    entries = er.async_entries_for_config_entry(entity_registry, loaded.entry.entry_id)

    parent = device_registry.async_get_device_by_identifier((DOMAIN, HALL), loaded.entry.entry_id)
    assert parent is not None
    assert {(entry.unique_id, entry.device_id) for entry in entries if entry.device_id == parent.id} == {
        (HALL, parent.id)
    }
    assert entity_registry.async_get_entity_id("switch", DOMAIN, child) is None
    assert device_registry.async_get_device_by_identifier((DOMAIN, child), loaded.entry.entry_id) is None


async def test_a_switch_reads_back_and_never_assumes(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    fake_miniserver: Callable[..., Awaitable[Loaded]],
) -> None:
    """Send switch commands while updating state only on Miniserver reports."""
    loaded: Loaded = await fake_miniserver(structure=SWITCH_HOUSE, states={})
    entity_id = _entity_id(entity_registry, HALL)
    assert _state(hass, entity_id).state == STATE_UNKNOWN

    assert (await _push(hass, loaded.client, entity_id, HALL_ACTIVE, 0.0)).state == STATE_OFF
    await _call(hass, "turn_on", entity_id)
    await hass.async_block_till_done()
    assert _writes(loaded.client) == [f"{HALL}/on"]
    assert _state(hass, entity_id).state == STATE_OFF  # the reply proves nothing; the Miniserver did not report

    assert (await _push(hass, loaded.client, entity_id, HALL_ACTIVE, 1.0)).state == STATE_ON
    await _call(hass, "turn_off", entity_id)
    await hass.async_block_till_done()
    assert _writes(loaded.client) == [f"{HALL}/on", f"{HALL}/off"]
    assert _state(hass, entity_id).state == STATE_ON


async def test_a_locked_switch_refuses_and_sends_nothing(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    fake_miniserver: Callable[..., Awaitable[Loaded]],
) -> None:
    """Reject a locked switch command before sending it."""
    loaded: Loaded = await fake_miniserver(structure=SWITCH_HOUSE, states={})
    loaded.client.push(PORCH_LOCK, '{"locked":1,"reason":"x"}')
    await hass.async_block_till_done()

    entity_id = _entity_id(entity_registry, PORCH)
    for service in ("turn_on", "turn_off"):
        with pytest.raises(ServiceValidationError) as raised:
            await _call(hass, service, entity_id)
        assert raised.value.translation_key == "control_locked_by_visualisation"
    assert _writes(loaded.client) == []


async def test_a_rejected_command_raises_command_failed(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    fake_miniserver: Callable[..., Awaitable[Loaded]],
) -> None:
    """Translate a rejected write into a command failure."""
    loaded: Loaded = await fake_miniserver(structure=SWITCH_HOUSE, states={})
    loaded.client.inject(Fault.LL_CODE_477, route=f"jdev/sps/io/{HALL}")

    with pytest.raises(HomeAssistantError) as raised:
        await _call(hass, "turn_on", _entity_id(entity_registry, HALL))

    assert type(raised.value) is HomeAssistantError
    assert raised.value.translation_key == "command_failed"


async def test_a_switch_goes_unavailable_and_back(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    fake_miniserver: Callable[..., Awaitable[Loaded]],
) -> None:
    """Track availability and restore the reported state when the Miniserver reconnects."""
    loaded: Loaded = await fake_miniserver(structure=SWITCH_HOUSE, states={})
    entity_id = _entity_id(entity_registry, HALL)
    assert (await _push(hass, loaded.client, entity_id, HALL_ACTIVE, 1.0)).state == STATE_ON
    written: list[str] = []

    @callback
    def record(event: Event[Any]) -> None:
        if event.data["entity_id"] == entity_id:
            written.append("-" if event.data["new_state"] is None else event.data["new_state"].state)

    hass.bus.async_listen(EVENT_STATE_CHANGED, record)
    loaded.client.inject(Fault.DROP_TCP)
    await hass.async_block_till_done()

    assert written == [STATE_UNAVAILABLE, STATE_ON]  # the loss and the return, both written
    assert _state(hass, entity_id).state == STATE_ON  # the reported value survived the pass


async def test_removal_releases_the_value_subscription(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    fake_miniserver: Callable[..., Awaitable[Loaded]],
) -> None:
    """Release the switch's state subscription on removal."""
    real = FakeClient.subscribe
    open_streams: dict[int, str] = {}
    released: list[str] = []
    counter = itertools.count()

    def counting_subscribe(self: FakeClient, uuid: str, cb: Any) -> Any:
        unsub = real(self, uuid, cb)
        token = next(counter)
        open_streams[token] = uuid

        def release() -> None:
            released.append(open_streams.pop(token))
            unsub()

        return release

    with patch.object(FakeClient, "subscribe", counting_subscribe):
        loaded: Loaded = await fake_miniserver(structure=SWITCH_HOUSE, states={})
        entity_id = _entity_id(entity_registry, HALL)
        assert (await _push(hass, loaded.client, entity_id, HALL_ACTIVE, 1.0)).state == STATE_ON
        assert sorted(open_streams.values()) == [HALL_ACTIVE, PORCH_ACTIVE, PORCH_LOCK]

        entity_registry.async_remove(entity_id)
        await hass.async_block_till_done()
        assert hass.states.get(entity_id) is None
        assert released == [HALL_ACTIVE]  # with the unsubscribe skipped, Hall's stream stays open

        loaded.client.push(HALL_ACTIVE, 0.0)  # a push on the dead stream finds no listener, raises nothing
        await hass.async_block_till_done()
        assert hass.states.get(entity_id) is None

    assert set(open_streams.values()) == {PORCH_ACTIVE, PORCH_LOCK}  # nothing else was touched


async def test_every_writable_row_ships_a_command_builder(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    fake_miniserver: Callable[..., Awaitable[Loaded]],
) -> None:
    """Check that each writable switch description provides command builders."""
    loaded: Loaded = await fake_miniserver(structure=SWITCH_HOUSE, states={})
    for uid in (HALL, PORCH):  # Garage is read-only and never built
        entity_id = _entity_id(entity_registry, uid)
        await _call(hass, "turn_on", entity_id)
        await _call(hass, "turn_off", entity_id)
    assert _writes(loaded.client) == [f"{HALL}/on", f"{HALL}/off", f"{PORCH}/on", f"{PORCH}/off"]


def test_an_incomplete_switch_description_refuses_to_write() -> None:
    """Keep state unknown and reject writes when the description omits its builders."""
    control = parse_structure(SWITCH_HOUSE).all_controls[HALL]
    description = switch.LoxoneSwitchDescription(key="incomplete")

    assert description.is_on_fn(control, {}) is None
    with pytest.raises(NotImplementedError):
        description.turn_on_cmd(control)


STAIR, STAIR_DELAY, STAIR_TOTAL = P + "e031", P + "e032", P + "e033"
COMFORT, COMFORT_DELAY, COMFORT_TOTAL = P + "e041", P + "e042", P + "e043"
MYSTERY, MYSTERY_DELAY = P + "e051", P + "e052"

#: Exercise both TimedSwitch kinds and a control that omits its kind.
TIMED_HOUSE: Final[dict[str, Any]] = {
    "lastModified": "2026-01-01 00:00:00",
    "msInfo": {"serialNr": "000000000000", "msName": "Synthetic Miniserver", "projectName": "Synthetic House"},
    "rooms": {P + "a001": {"uuid": P + "a001", "name": "Synthetic Room", "defaultRating": 0}},
    "cats": {P + "a002": {"uuid": P + "a002", "name": "Synthetic Category", "defaultRating": 0}},
    "controls": {
        STAIR: {
            "name": "Stairwell Light",
            "type": "TimedSwitch",
            "uuidAction": STAIR,
            "room": P + "a001",
            "cat": P + "a002",
            "defaultRating": 0,
            "isSecured": False,
            "details": {"isStairwayLs": True},
            "states": {"deactivationDelay": STAIR_DELAY, "deactivationDelayTotal": STAIR_TOTAL},
        },
        COMFORT: {
            "name": "Comfort Light",
            "type": "TimedSwitch",
            "uuidAction": COMFORT,
            "room": P + "a001",
            "cat": P + "a002",
            "defaultRating": 0,
            "isSecured": False,
            "details": {"isStairwayLs": False},
            "states": {"deactivationDelay": COMFORT_DELAY, "deactivationDelayTotal": COMFORT_TOTAL},
        },
        MYSTERY: {
            "name": "Mystery Light",
            "type": "TimedSwitch",
            "uuidAction": MYSTERY,
            "room": P + "a001",
            "cat": P + "a002",
            "defaultRating": 0,
            "isSecured": False,
            "details": {},
            "states": {"deactivationDelay": MYSTERY_DELAY},
        },
    },
}


async def test_a_timed_switch_reads_the_countdown_alone(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    fake_miniserver: Callable[..., Awaitable[Loaded]],
) -> None:
    """Derive TimedSwitch state from the reported countdown alone."""
    loaded: Loaded = await fake_miniserver(structure=TIMED_HOUSE, states={})
    entity_id = _entity_id(entity_registry, STAIR)
    assert _state(hass, entity_id).state == STATE_UNKNOWN

    assert (await _push(hass, loaded.client, entity_id, STAIR_DELAY, 0.0)).state == STATE_OFF
    assert (await _push(hass, loaded.client, entity_id, STAIR_DELAY, 12.0)).state == STATE_ON
    assert (await _push(hass, loaded.client, entity_id, STAIR_DELAY, -1.0)).state == STATE_ON


async def test_a_timed_switch_turns_on_per_its_published_kind(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    fake_miniserver: Callable[..., Awaitable[Loaded]],
) -> None:
    """Choose the TimedSwitch turn-on command for the reported kind."""
    loaded: Loaded = await fake_miniserver(structure=TIMED_HOUSE, states={})
    stair = _entity_id(entity_registry, STAIR)
    comfort = _entity_id(entity_registry, COMFORT)
    await _call(hass, "turn_on", stair)
    await _call(hass, "turn_off", stair)
    await _call(hass, "turn_on", comfort)
    await _call(hass, "turn_off", comfort)
    assert _writes(loaded.client) == [
        f"{STAIR}/pulse",
        f"{STAIR}/off",
        f"{COMFORT}/on",
        f"{COMFORT}/off",
    ]


async def test_a_timed_switch_of_unknown_kind_refuses_turn_on(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    fake_miniserver: Callable[..., Awaitable[Loaded]],
) -> None:
    """Refuse to turn on a TimedSwitch with an unknown kind."""
    loaded: Loaded = await fake_miniserver(structure=TIMED_HOUSE, states={})
    entity_id = _entity_id(entity_registry, MYSTERY)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, "turn_on", entity_id)

    assert raised.value.translation_key == "timed_switch_kind_unknown"
    assert raised.value.translation_placeholders == {"detail": "isStairwayLs"}
    assert _writes(loaded.client) == []

    await _call(hass, "turn_off", entity_id)
    assert _writes(loaded.client) == [f"{MYSTERY}/off"]


async def test_a_confirmed_state_seeds_the_entity_at_add(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    fake_session: SessionSeam,
) -> None:
    """Seed the new entity from a snapshot with no initial stream event."""

    class SnapshotClient(FakeClient):
        def snapshot(self) -> Snapshot:
            """Return a confirmed value already cached by the session."""
            value = StateValue(value=1.0, ts=dt_util.utcnow(), confirmed=True)
            return Snapshot(structure=self.structure, states={HALL_ACTIVE: value})

    fake_session.add(SnapshotClient(structure=SWITCH_HOUSE, states={}, serial=MINISERVER_SERIAL))
    entry = synthetic_entry()
    assert await setup_entry(hass, entry)
    await hass.async_block_till_done()
    assert _state(hass, _entity_id(entity_registry, HALL)).state == STATE_ON
    assert _state(hass, _entity_id(entity_registry, PORCH)).state == STATE_UNKNOWN
    assert await hass.config_entries.async_unload(entry.entry_id)


def _failing_device(error: Exception) -> FakeClient:
    """Return a fake device that raises the given error for every command."""

    class Failing(FakeClient):
        async def command(self, cmd: Command) -> CommandResult:
            """Refuse every command with the stored error."""
            raise error

    return Failing(serial=MINISERVER_SERIAL)


async def _refusal_on_hall(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    fake_session: SessionSeam,
    error: Exception,
) -> HomeAssistantError:
    """Load the fake's default house on a device failing every command with *error*; return the raised error."""
    fake_session.add(_failing_device(error))
    entry = synthetic_entry()
    assert await setup_entry(hass, entry)
    with pytest.raises(HomeAssistantError) as raised:
        await _call(hass, "turn_on", _entity_id(entity_registry, SWITCH_ACTION_UUID))
    return raised.value


async def test_a_locked_command_from_the_device_is_named(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    fake_session: SessionSeam,
) -> None:
    """Translate a lock refusal before the switch has reported a lock."""
    err = await _refusal_on_hall(hass, entity_registry, fake_session, LoxoneLockedError("jLocked"))
    assert err.translation_key == "control_locked"


async def test_a_read_only_command_is_refused_as_read_only(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    fake_session: SessionSeam,
) -> None:
    """Translate a read-only command refusal."""
    err = await _refusal_on_hall(hass, entity_registry, fake_session, LoxoneLockedError("readonly"))
    assert err.translation_key == "control_read_only"


async def test_a_refused_argument_raises_command_argument_invalid(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    fake_session: SessionSeam,
) -> None:
    """Translate a rejected argument into a service validation error."""
    err = await _refusal_on_hall(hass, entity_registry, fake_session, LoxoneArgumentError("refused", reason="arg"))
    assert err.translation_key == "command_argument_invalid"


async def test_a_dead_connection_raises_not_connected(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    fake_session: SessionSeam,
) -> None:
    """Translate a dropped connection into a connection error."""
    err = await _refusal_on_hall(hass, entity_registry, fake_session, LoxoneConnectionError("gone", reason="network"))
    assert err.translation_key == "not_connected"


async def test_an_unclassified_failure_raises_command_failed(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    fake_session: SessionSeam,
) -> None:
    """Translate an unclassified error into a generic command failure."""
    err = await _refusal_on_hall(hass, entity_registry, fake_session, LoxoneError("failed"))
    assert err.translation_key == "command_failed"


async def test_a_command_without_a_reply_raises_command_timeout(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    fake_session: SessionSeam,
) -> None:
    """Translate a missing command reply into a timeout without changing state."""
    quick = FakeClient(serial=MINISERVER_SERIAL, command_timeout=0.1)
    fake_session.add(quick)
    entry = synthetic_entry()
    assert await setup_entry(hass, entry)
    quick.inject(Fault.NO_REPLIES)  # from here on the device answers nothing

    entity_id = _entity_id(entity_registry, SWITCH_ACTION_UUID)
    with pytest.raises(HomeAssistantError) as raised:
        await _call(hass, "turn_on", entity_id)

    assert raised.value.translation_key == "command_timeout"
    assert _state(hass, entity_id).state != STATE_ON  # no reply proves nothing; the countdown never moved
