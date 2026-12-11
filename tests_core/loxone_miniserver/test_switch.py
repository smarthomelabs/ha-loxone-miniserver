"""The plain ``Switch`` rows on the core-layout fake (ported from ``tests/platforms/test_switch.py``).

Same states, same service outcomes, same errors as the source suite; the
Miniserver is ``aioloxone.testing.FakeClient`` patched at
``entry.MiniserverClient`` (the I.7 seam), never a socket. The house below is the plain-``Switch`` cast of
the source fixture: "Hall Light", the lockable "Porch Switch" and the
read-only "Garage Socket" (``restrictions`` bit 1, never built). No read state
is served, so every switch starts unknown and a command never moves a state —
the state is what the Miniserver reports (``switch.md`` §2). Every value is
synthetic (rule 2).

Ported (brief P.22b, core PR 1 = "switch (Switch rows)"): the inventory
restricted to these rows, the round-trip row ``switch``, the lock refusal, the
refused write and the entity snapshot. Not ported: the other rows' parameters
and tests (``TimedSwitch``, ``IntercomV2``, ``IRoomControllerV2``,
``LightControllerV2``, ``AudioZoneV2`` — core PR 9+), the takeover-compat
``device_type`` test (custom build only, owner decision D-4) and the two
helper unit tests that build platform internals directly (a core test drives
the public entry and service API only). The refused write is steered through
"Hall Light" instead of the intercom's mute switch: same fault, same error, a
row this pull request ships.
"""

from __future__ import annotations

import itertools
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any, Final
from unittest.mock import patch

import pytest
from aioloxone.testing import FakeClient, Fault
from homeassistant.components.loxone_miniserver.const import DOMAIN
from homeassistant.const import (
    EVENT_STATE_CHANGED,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    Platform,
)
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import snapshot_platform

if TYPE_CHECKING:
    from homeassistant.core import State
    from syrupy.assertion import SnapshotAssertion

    from .conftest import Loaded

#: Synthetic control uuids (rule 2: invented), the source suite's spelling.
P: Final = "00000000-0000-0000-000000000000"
HALL, HALL_ACTIVE = P + "e001", P + "e002"
PORCH, PORCH_ACTIVE, PORCH_LOCK = P + "e011", P + "e012", P + "e019"
GARAGE, GARAGE_ACTIVE = P + "e021", P + "e022"

#: The plain-``Switch`` house: room, category and the three controls, Garage
#: read-only (``restrictions`` bit 1, ``switch.md`` §1: it is never built).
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


def _entity_id(hass: HomeAssistant, uid: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id("switch", DOMAIN, uid)
    assert entity_id is not None, uid
    return entity_id


def _state(hass: HomeAssistant, uid: str) -> State:
    state = hass.states.get(_entity_id(hass, uid))
    assert state is not None, uid
    return state


def _writes(client: FakeClient) -> list[str]:
    """Every ``jdev/sps/io`` command the fake accepted, as ``<uuid>/<action>``."""
    return [f"{cmd.args[0]}/{cmd.args[1]}" for cmd in client.sent if cmd.route == "jdev/sps/io"]


async def _call(hass: HomeAssistant, service: str, uid: str) -> None:
    await hass.services.async_call("switch", service, {"entity_id": _entity_id(hass, uid)}, blocking=True)


async def _push(hass: HomeAssistant, client: FakeClient, uid: str, uuid: str, value: float | str) -> State:
    """Push one value and wait until the subscribed entity has written it."""
    client.push(uuid, value)
    await hass.async_block_till_done()
    return _state(hass, uid)


async def test_the_switch_inventory(
    hass: HomeAssistant,
    fake_miniserver: Callable[..., Awaitable[Loaded]],
) -> None:
    """``switch.md`` §1 (plain rows only): the two writable controls are built main-named; the read-only one is absent.

    The source test's cross-row assertions (presence and override entities on
    their control's device) belong to control types of later pull requests.
    """
    loaded: Loaded = await fake_miniserver(structure=SWITCH_HOUSE, states={})
    entries = er.async_entries_for_config_entry(er.async_get(hass), loaded.entry.entry_id)
    built = {entry.unique_id: entry for entry in entries if entry.domain == "switch"}

    assert set(built) == {HALL, PORCH}
    assert GARAGE not in built  # read-only (restrictions bit 1)
    for uid in (HALL, PORCH):
        assert built[uid].original_name is None  # the main entity, named by its device
        assert built[uid].entity_category is None


async def test_a_switch_reads_back_and_never_assumes(
    hass: HomeAssistant,
    fake_miniserver: Callable[..., Awaitable[Loaded]],
) -> None:
    """Unknown until reported; pushed values decide; each command is the exact lowercase wire word and moves nothing.

    The source parameter row ``switch`` (the plain ``Switch``); the other rows
    belong to control types of later pull requests.
    """
    loaded: Loaded = await fake_miniserver(structure=SWITCH_HOUSE, states={})
    assert _state(hass, HALL).state == STATE_UNKNOWN

    assert (await _push(hass, loaded.client, HALL, HALL_ACTIVE, 0.0)).state == STATE_OFF
    await _call(hass, "turn_on", HALL)
    await hass.async_block_till_done()
    assert _writes(loaded.client) == [f"{HALL}/on"]
    assert _state(hass, HALL).state == STATE_OFF  # the reply proves nothing; the Miniserver did not report

    assert (await _push(hass, loaded.client, HALL, HALL_ACTIVE, 1.0)).state == STATE_ON
    await _call(hass, "turn_off", HALL)
    await hass.async_block_till_done()
    assert _writes(loaded.client) == [f"{HALL}/on", f"{HALL}/off"]
    assert _state(hass, HALL).state == STATE_ON


async def test_a_locked_switch_refuses_and_sends_nothing(
    hass: HomeAssistant,
    fake_miniserver: Callable[..., Awaitable[Loaded]],
) -> None:
    """``jLocked.locked = 1`` → the translated ``ServiceValidationError``, nothing sent (``foundation.md`` §5)."""
    loaded: Loaded = await fake_miniserver(structure=SWITCH_HOUSE, states={})
    loaded.client.push(PORCH_LOCK, '{"locked":1,"reason":"x"}')
    await hass.async_block_till_done()
    assert _state(hass, PORCH).attributes["locked"] is True

    for service in ("turn_on", "turn_off"):
        with pytest.raises(ServiceValidationError) as raised:
            await _call(hass, service, PORCH)
        assert raised.value.translation_key == "control_locked_by_visualisation"
    assert _writes(loaded.client) == []


async def test_a_rejected_command_raises_command_failed(
    hass: HomeAssistant,
    fake_miniserver: Callable[..., Awaitable[Loaded]],
) -> None:
    """A write the Miniserver refuses reaches the caller as the translated ``HomeAssistantError``.

    Steered through "Hall Light" (the source row is the intercom's mute, a
    control type of a later pull request): same fault, same route shape, same
    error.
    """
    loaded: Loaded = await fake_miniserver(structure=SWITCH_HOUSE, states={})
    loaded.client.inject(Fault.LL_CODE_477, route=f"jdev/sps/io/{HALL}")

    with pytest.raises(HomeAssistantError) as raised:
        await _call(hass, "turn_on", HALL)

    assert type(raised.value) is HomeAssistantError
    assert raised.value.translation_key == "command_failed"


async def test_a_switch_goes_unavailable_and_back(
    hass: HomeAssistant,
    fake_miniserver: Callable[..., Awaitable[Loaded]],
) -> None:
    """``Fault.DROP_TCP`` writes ``unavailable``; the reconnect brings the reported state back.

    Ported from ``tests/registry/test_entity.py`` (P.22b review major 1), same
    fault and recovery on the plain ``Switch`` row this pull request ships. The
    in-memory fake ends the pass and comes back in one tick (§4.2, no back-off
    to wait out), so the ``unavailable`` write is read off the event bus: it is
    written and undone inside the tick the drop is handled in.
    """
    loaded: Loaded = await fake_miniserver(structure=SWITCH_HOUSE, states={})
    assert (await _push(hass, loaded.client, HALL, HALL_ACTIVE, 1.0)).state == STATE_ON

    entity_id = _entity_id(hass, HALL)
    written: list[str] = []

    @callback
    def record(event: Event[Any]) -> None:
        if event.data["entity_id"] == entity_id:
            written.append("-" if event.data["new_state"] is None else event.data["new_state"].state)

    hass.bus.async_listen(EVENT_STATE_CHANGED, record)
    loaded.client.inject(Fault.DROP_TCP)  # the open pass dies; the fake comes back at once (§4.2)
    await hass.async_block_till_done()

    assert written == [STATE_UNAVAILABLE, STATE_ON]  # the loss and the return, both written
    assert _state(hass, HALL).state == STATE_ON  # the reported value survived the pass


async def test_removal_releases_the_value_subscription(
    hass: HomeAssistant,
    fake_miniserver: Callable[..., Awaitable[Loaded]],
) -> None:
    """The removal half of ``entity-event-setup``: the streams leave with the entity.

    Core silently drops a write from a removed entity and unload closes the
    fake (whose push after ``close`` delivers nothing, ``client.py`` §5.2), so
    neither the state machine nor a late push can show a leaked stream — the
    streams the entities hold on the fake's public ``subscribe`` are counted
    instead: removing "Hall Light" must release its one stream, Porch's two
    stay open (``entity.py`` §3; P.22b review minor 2).
    """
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
        loaded: Loaded = await fake_miniserver(structure=SWITCH_HOUSE, states={}, platforms=[Platform.SWITCH])
        entity_id = _entity_id(hass, HALL)
        assert (await _push(hass, loaded.client, HALL, HALL_ACTIVE, 1.0)).state == STATE_ON
        assert sorted(open_streams.values()) == [HALL_ACTIVE, PORCH_ACTIVE, PORCH_LOCK]

        er.async_get(hass).async_remove(entity_id)
        await hass.async_block_till_done()
        assert hass.states.get(entity_id) is None
        assert released == [HALL_ACTIVE]  # with the unsubscribe skipped, Hall's stream stays open

        loaded.client.push(HALL_ACTIVE, 0.0)  # a push on the dead stream finds no listener, raises nothing
        await hass.async_block_till_done()
        assert hass.states.get(entity_id) is None

    assert set(open_streams.values()) == {PORCH_ACTIVE, PORCH_LOCK}  # nothing else was touched


async def test_every_switch_entity(
    hass: HomeAssistant,
    fake_miniserver: Callable[..., Awaitable[Loaded]],
    snapshot: SnapshotAssertion,
) -> None:
    """Registry entry and state of every switch the plain rows build, one of them reported."""
    loaded: Loaded = await fake_miniserver(structure=SWITCH_HOUSE, states={}, platforms=[Platform.SWITCH])
    await _push(hass, loaded.client, HALL, HALL_ACTIVE, 1.0)

    await snapshot_platform(hass, er.async_get(hass), snapshot, loaded.entry.entry_id)


async def test_every_writable_row_ships_a_command_builder(
    hass: HomeAssistant,
    fake_miniserver: Callable[..., Awaitable[Loaded]],
) -> None:
    """Review P.23a Minor 3: the sentinel invariant through behaviour, not the private name.

    Turning every writable row of this pull request on and off sends both wire
    commands; the ``_no_command`` sentinel behind a writable row would raise
    instead of sending. The table-identity twin (which also covers the rows of
    later pull requests) stays in ``tests/platforms/test_switch.py``, where
    reading the private sentinel is not exported to core.
    """
    loaded: Loaded = await fake_miniserver(structure=SWITCH_HOUSE, states={})
    for uid in (HALL, PORCH):  # Garage is read-only and never built
        await _call(hass, "turn_on", uid)
        await _call(hass, "turn_off", uid)
    assert _writes(loaded.client) == [f"{HALL}/on", f"{HALL}/off", f"{PORCH}/on", f"{PORCH}/off"]
