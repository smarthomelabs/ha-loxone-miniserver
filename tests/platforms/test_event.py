"""The event platform on the fake Miniserver (WP-B.16, ``docs/spec/entities/event.md``).

Real ``hass``, the library's fake: the fixture house plus
``tests/fixtures/controls/B.16.json`` (every value synthetic):

* "Garden Intercom" (``IntercomV2`` with ``bell``/``deviceState``/``muted``) and
  "Cellar Intercom" (a plain ``Intercom``: a bell, no device state);
* "Garage Keypad": an ``NfcCodeTouch`` whose ``historyDate`` triggers one
  ``history`` request; its five credential states are added in ``_document`` so
  no fixture file pairs a credential name with a value;
* "Utility Button" and "Birthday Scene" (a type-511 pushbutton: no press event),
  "Delivery Log" (``Tracker``) and "Shed Alarm" (``Alarm`` with ``level``);
* the global ``notifications`` state and the hub-device notification event.

Edges, not levels (``event.md`` §2): a start, a reconnect or a structure reload
baselines and fires nothing. Credential states never reach any channel; the
credential uuids are in the structure here exactly so a push of one is what a
real reader does, and the secret plus the transport's redaction marker from
``aioloxone.structure`` prove nothing leaks.
"""

from __future__ import annotations

import asyncio
import json
import logging
import pathlib
from typing import TYPE_CHECKING, Any, Final

import pytest
from aioloxone import ConnectionState
from aioloxone.structure import REDACTION
from aioloxone.testing import Fault
from custom_components.loxone_miniserver import event
from custom_components.loxone_miniserver.const import CONF_SHOW_NFC_USER_NAMES, DOMAIN
from homeassistant.components.event import ATTR_EVENT_TYPE
from homeassistant.const import (
    EVENT_STATE_CHANGED,
    MATCH_ALL,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    Platform,
)
from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import snapshot_platform
from tests.conftest import FAKE_SERIAL, initial_states
from tests.helpers import appender, wait_for_connection, wait_until

if TYPE_CHECKING:
    from collections.abc import Callable

    from aioloxone.testing import FakeMiniserver, FakeMiniserverConfig, MiniserverHarness
    from homeassistant.core import Event, HomeAssistant, State
    from pytest_homeassistant.common import MockConfigEntry
    from syrupy.assertion import SnapshotAssertion
    from tests.conftest import FakeConfigFactory, Loxapp3With, SetupIntegration

P: Final = "00000000-0000-0000-000000000000"
GARDEN, BELL, DEVICE_STATE, MUTED = P + "e001", P + "e002", P + "e003", P + "e004"
CELLAR, CELLAR_BELL = P + "e101", P + "e102"
KEYPAD, HISTORY_DATE, CODE_DATE = P + "e201", P + "e202", P + "e203"
LAST_USER, LAST_CODE, LAST_TAG, EVENTS, LAST_ID = P + "e205", P + "e211", P + "e212", P + "e213", P + "e214"
LEARN_RESULT = P + "e215"
BUTTON, BUTTON_ACTIVE = P + "e301", P + "e302"
SCENE, SCENE_ACTIVE = P + "e311", P + "e312"
LOG, LOG_ENTRIES = P + "e401", P + "e402"
SHED, LEVEL = P + "e501", P + "e502"
NOTIFICATIONS = P + "e601"
HALL_BUTTON: Final = P + "5001"  # the fixture house's own pushbutton
MODIFICATIONS: Final = P + "0303"

#: The fake's answer to ``history`` on the keypad (library ``nfc_access_events`` row shape).
HISTORY_ROUTE: Final = f"jdev/sps/io/{KEYPAD}/history"

#: This module's snapshot artifact, read by the credential test as the snapshot channel.
_SNAPSHOT_ARTIFACT: Final = pathlib.Path(__file__).parent / "snapshots" / "test_event.ambr"

#: Synthetic credentials: none of these may reach any user-facing channel (``event.md`` §3).
SECRET_CODE: Final = "735921"  # noqa: S105 - synthetic, the point of the test
SECRET_TAG: Final = "04A1B2C3D4E5F6"  # noqa: S105 - synthetic
SECRET_ID: Final = "TAGID98765"  # noqa: S105 - synthetic
SECRET_LEARN: Final = "SYNTHETIC-LEARN-0000"  # noqa: S105 - synthetic, the code learn mode would carry
#: A real reader fills a history row's ``description`` with installer text that may echo a
#: code; the library drops the field on purpose (PS-27), so it appears nowhere but the reply.
SECRET_DESCRIPTION: Final = "SYNTHETIC-CODE-0000"  # noqa: S105 - synthetic

#: Event uids are the ids of ``storage-layout.md`` §3 (frozen ``/bell``, New-id rows).
DOORBELL_UID: Final = f"{GARDEN}/bell"
CELLAR_DOORBELL_UID: Final = f"{CELLAR}/bell"
ACCESS_UID: Final = f"{KEYPAD}/access"
PRESS_UID: Final = f"{BUTTON}/press"
HALL_PRESS_UID: Final = f"{HALL_BUTTON}/press"
SCENE_PRESS_UID: Final = f"{SCENE}/press"
ENTRIES_UID: Final = f"{LOG}/entries"
LEVEL_UID: Final = f"{SHED}/level"
NOTIFICATIONS_UID: Final = f"{FAKE_SERIAL}-loxone_notifications"


def _row(user: str, output: int, type_id: int, stamp: float | str) -> dict[str, Any]:
    """One history row in the library's documented shape (users renamed, all synthetic).

    *stamp* is the documented Unix seconds (``event.md`` §3 [D p. 91]); the ISO text
    several tests use is the library's documented fallback shape. The ``description``
    carries an obviously synthetic code: a real reader fills it with installer text
    that may echo a credential, and it must reach no channel (§3).
    """
    return {
        "user": user,
        "output": output,
        "type": type_id,
        "ts": stamp,
        "description": f"code {SECRET_DESCRIPTION}",
    }


GRANTED: Final = [_row("Alice", 1, 0, "2026-11-16 14:32:05.000")]
DENIED: Final = [_row("Bob", -1, 0, "2026-11-16 14:33:00.000")]
FIRST_FACTOR: Final = [_row("Alice", 0, 1, "2026-11-16 14:34:00.000")]
NEUTRAL: Final = [_row("Guest", 5, 99, "2026-11-16 14:35:00.000")]
TWO_NEW: Final = [
    _row("Bob", -1, 0, "2026-11-16 14:36:02.000"),  # payload order: newest first on purpose
    _row("Alice", 1, 0, "2026-11-16 14:36:01.000"),
]

#: A reader that already holds history when Home Assistant starts: the first reply after
#: the start answers with its whole list — three entries at or before the seeded
#: ``historyDate`` and the one tap newer than it. Entry ``ts`` is Unix **seconds**
#: (``event.md`` §3 [D p. 91]); ``historyDate`` is milliseconds (§2 [D p. 90]).
START_HISTORY_DATE_MS: Final = 1_763_299_900_000
TAP_HISTORY_DATE_MS: Final = 1_763_299_925_000
STARTUP_HISTORY: Final = [
    _row("Bob", -1, 0, 1_763_299_840),  # older rows the start baseline already covers
    _row("Alice", 1, 0, 1_763_299_860),
    _row("Guest", 5, 99, 1_763_299_880),
    _row("Alice", 1, 0, 1_763_299_925),  # the tap: the only entry newer than the baseline
]

#: A ``Tracker`` payload: two entries, one containing the 0x14 newline marker.
TRACKER_TWO: Final = "DHL delivered|Post\x14arrived"
TRACKER_ONE: Final = "Hermes left"


def _document(loxapp3_with: Loxapp3With) -> dict[str, Any]:
    document = loxapp3_with("B.16")
    document["globalStates"]["notifications"] = NOTIFICATIONS
    # the reader's credential states, added here so no fixture file pairs a credential name with a value
    document["controls"][KEYPAD]["states"].update(
        {
            "lastcode": LAST_CODE,
            "lasttag": LAST_TAG,
            "events": EVENTS,
            "lastid": LAST_ID,
            "nfcLearnResult": LEARN_RESULT,
        }
    )
    return document


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The fixture house plus the WP-B.16 overlay, every state seeded at a neutral value."""
    document = _document(loxapp3_with)
    states = initial_states(document) | {LOG_ENTRIES: ""}  # ``entries`` is a text stream: seed it empty
    return loxone_fake_config_factory(document, states=states)


async def _set_up(hass: HomeAssistant, entry: MockConfigEntry, setup_integration: SetupIntegration) -> None:
    await setup_integration(hass, entry, platforms=[Platform.EVENT])


def _entity_id(hass: HomeAssistant, uid: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id("event", DOMAIN, uid)
    assert entity_id is not None, uid
    return entity_id


def _state(hass: HomeAssistant, uid: str) -> State:
    state = hass.states.get(_entity_id(hass, uid))
    assert state is not None, uid
    return state


def _event_types(hass: HomeAssistant, uid: str) -> list[str]:
    entity = hass.data["event"].get_entity(_entity_id(hass, uid))
    assert entity is not None, uid
    return list(entity.event_types)


async def _enable(hass: HomeAssistant, entry: MockConfigEntry, *uids: str) -> None:
    """Enable a disabled-by-default event entity and reload so it is added."""
    registry = er.async_get(hass)
    for uid in uids:
        registry.async_update_entity(_entity_id(hass, uid), disabled_by=None)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()


class _Fires:
    """Count the events one entity fires: every state change to a *new* fired timestamp."""

    def __init__(self, hass: HomeAssistant, entity_id: str) -> None:
        self.types: list[str] = []
        self.attributes: list[dict[str, Any]] = []
        self._entity_id = entity_id
        current = hass.states.get(entity_id)
        self._last = current.state if current is not None else None
        self._unsub = hass.bus.async_listen(EVENT_STATE_CHANGED, self._on)

    @callback
    def _on(self, bus_event: Event[Any]) -> None:
        if bus_event.data["entity_id"] != self._entity_id:
            return
        new = bus_event.data.get("new_state")
        if new is None or new.state in (STATE_UNKNOWN, STATE_UNAVAILABLE) or new.state == self._last:
            return
        self._last = new.state
        self.types.append(new.attributes[ATTR_EVENT_TYPE])
        self.attributes.append(dict(new.attributes))

    def close(self) -> None:
        self._unsub()


async def _answered(hass: HomeAssistant, handler_ready: Callable[[], bool], within: float = 5.0) -> None:
    """Let queued tasks and socket traffic settle, then assert the predicate holds."""
    await wait_until(handler_ready, within=within)
    await hass.async_block_till_done()


# ------------------------------------------------------------------- §1 inventory


async def test_every_documented_event_entity_exists(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """Every row of ``event.md`` §1; press and entries disabled; a scene's Active fires no press."""
    await _set_up(hass, mock_config_entry, setup_integration)
    registry = er.async_get(hass)

    for uid in (DOORBELL_UID, CELLAR_DOORBELL_UID, ACCESS_UID, LEVEL_UID, NOTIFICATIONS_UID):
        assert registry.async_get_entity_id("event", DOMAIN, uid) is not None, uid
    for uid in (PRESS_UID, HALL_PRESS_UID, ENTRIES_UID):  # chatty: off until the owner asks (§5)
        entry = registry.async_get(_entity_id(hass, uid))
        assert entry is not None, uid
        assert entry.disabled_by is er.RegistryEntryDisabler.INTEGRATION, uid

    assert registry.async_get_entity_id("event", DOMAIN, SCENE_PRESS_UID) is None  # type-511: a scene (§1)

    assert _state(hass, DOORBELL_UID).attributes["device_class"] == "doorbell"
    assert _event_types(hass, DOORBELL_UID) == ["ring"]  # the HA standard word (§1); no release type (LC-B.16-2)
    assert _event_types(hass, ACCESS_UID) == ["access_granted", "access_denied", "access_first_factor", "access"]
    assert _event_types(hass, LEVEL_UID) == ["alarm", "cleared"]
    assert _event_types(hass, NOTIFICATIONS_UID) == ["notification"]

    # the hub event sits on the hub device, the control events on their control's device
    device_registry = dr.async_get(hass)
    hub = device_registry.async_get_device_by_identifier((DOMAIN, FAKE_SERIAL), mock_config_entry.entry_id)
    notification = registry.async_get(_entity_id(hass, NOTIFICATIONS_UID))
    assert hub is not None
    assert notification is not None
    assert notification.device_id == hub.id
    intercom = device_registry.async_get_device_by_identifier((DOMAIN, GARDEN), mock_config_entry.entry_id)
    doorbell = registry.async_get(_entity_id(hass, DOORBELL_UID))
    assert intercom is not None
    assert doorbell is not None
    assert doorbell.device_id == intercom.id


# ------------------------------------------------------------------- §2 doorbell


async def test_doorbell_rings_on_the_rising_edge_only(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """``bell`` 0 → 1 fires ``ring`` with the intercom's ``deviceState``; 1 → 0 and a repeat fire nothing."""
    await _set_up(hass, mock_config_entry, setup_integration)
    entity_id = _entity_id(hass, DOORBELL_UID)

    watcher = _Fires(hass, entity_id)
    try:
        loxone_harness.push(DEVICE_STATE, 1.0)
        loxone_harness.push(BELL, 1.0)  # the first ring
        await _answered(hass, lambda: len(watcher.types) == 1)
        assert watcher.attributes[0]["device_state"] == "ok"

        loxone_harness.push(BELL, 1.0)  # already ringing: fires nothing
        await asyncio.sleep(0.2)
        assert len(watcher.types) == 1

        loxone_harness.push(BELL, 0.0)  # falling edge: fires nothing
        await asyncio.sleep(0.2)
        assert len(watcher.types) == 1

        loxone_harness.push(BELL, 1.0)
        await _answered(hass, lambda: len(watcher.types) == 2)
        assert watcher.types == ["ring", "ring"]
        assert watcher.attributes[1]["device_state"] == "ok"
    finally:
        watcher.close()


async def test_a_plain_intercom_bell_has_no_device_state(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """``Intercom`` carries no ``deviceState`` stream: its ring fires without the attribute (§4)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    entity_id = _entity_id(hass, CELLAR_DOORBELL_UID)

    watcher = _Fires(hass, entity_id)
    try:
        loxone_harness.push(CELLAR_BELL, 1.0)
        await _answered(hass, lambda: len(watcher.types) == 1)
        assert watcher.types == ["ring"]
        assert "device_state" not in watcher.attributes[0]
    finally:
        watcher.close()


async def test_start_reconnect_and_structure_reload_baseline_and_fire_nothing(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Edges are per-connection beliefs (§2): what happened while offline or while the structure
    changed is never announced as if it had just happened."""
    await _set_up(hass, mock_config_entry, setup_integration)
    runtime = mock_config_entry.runtime_data
    entity_id = _entity_id(hass, DOORBELL_UID)
    assert _state(hass, DOORBELL_UID).state == STATE_UNKNOWN  # the seeded 0 is a baseline, not a ring

    watcher = _Fires(hass, entity_id)
    try:
        # ring while the connection is down: the replay after the reconnect is the new baseline
        loxone_harness.inject(Fault.DROP_TCP)
        await wait_for_connection(runtime.session, ConnectionState.RECONNECTING)
        loxone_harness.push(BELL, 1.0)
        await wait_for_connection(runtime.session, ConnectionState.CONNECTED)
        await wait_until(lambda: loxone_harness.fake.connections_opened == 2)
        await asyncio.sleep(0.2)
        assert watcher.types == []

        # from here on the bell is tracked again: 1 → 0 fires nothing, 0 → 1 rings
        loxone_harness.push(BELL, 0.0)
        loxone_harness.push(BELL, 1.0)
        await _answered(hass, lambda: len(watcher.types) == 1)

        # a structure reload establishes the current value as the baseline and fires
        # nothing (§2): the library re-checks the structure on the same socket without
        # replaying the state tables, so the bell the entity holds is the current one
        # and the next real edge must still fire.
        loxone_harness.push(BELL, 0.0)  # the bell falls idle again before the reload
        await asyncio.sleep(0.2)
        assert watcher.types == ["ring"]
        fake = loxone_harness.fake
        document = fake.config.resolved_structure()
        document["lastModified"] = "2026-11-16 10:00:00"
        fake.config.structure_text = json.dumps(document)
        fake.set_last_modified("2026-11-16 10:00:00")

        reloaded = asyncio.Event()
        unsubscribe = runtime.session.subscribe_structure_changed(lambda _event: reloaded.set())
        try:
            loxone_harness.push(MODIFICATIONS, 1.0)
            async with asyncio.timeout(10):
                await reloaded.wait()
        finally:
            unsubscribe()
        await hass.async_block_till_done()
        assert watcher.types == ["ring"]  # the reload itself fires nothing (§2)

        loxone_harness.push(BELL, 1.0)  # 0 → 1 after the reload: one ring, not a swallowed edge
        await _answered(hass, lambda: len(watcher.types) == 2)
        assert watcher.types == ["ring", "ring"]
    finally:
        watcher.close()


async def test_a_structure_reload_without_a_usable_held_value_baselines_the_next_value(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The reload re-seeds only from a value that decodes. With an unusable held value the
    entity unarms and the first value seen after the reload becomes the baseline (§2): a
    value it never understood must not become an edge partner."""
    await _set_up(hass, mock_config_entry, setup_integration)
    runtime = mock_config_entry.runtime_data
    loxone_harness.push_text(BELL, "not a number")  # no information: the tracked stream holds junk
    await hass.async_block_till_done()

    fake = loxone_harness.fake
    document = fake.config.resolved_structure()
    document["lastModified"] = "2026-11-16 11:00:00"
    fake.config.structure_text = json.dumps(document)
    fake.set_last_modified("2026-11-16 11:00:00")
    reloaded = asyncio.Event()
    unsubscribe = runtime.session.subscribe_structure_changed(lambda _event: reloaded.set())
    try:
        loxone_harness.push(MODIFICATIONS, 1.0)
        async with asyncio.timeout(10):
            await reloaded.wait()
    finally:
        unsubscribe()
    await hass.async_block_till_done()

    watcher = _Fires(hass, _entity_id(hass, DOORBELL_UID))
    try:
        loxone_harness.push(BELL, 1.0)  # the first usable value after the unarm: a baseline, not a ring
        await asyncio.sleep(0.2)
        assert watcher.types == []
        loxone_harness.push(BELL, 0.0)
        loxone_harness.push(BELL, 1.0)  # and the entity tracks edges again
        await _answered(hass, lambda: len(watcher.types) == 1)
        assert watcher.types == ["ring"]
    finally:
        watcher.close()


# ------------------------------------------------------------------- §3 NFC access


def _history_handler(fake: FakeMiniserver, reply: Any) -> Callable[[], int]:
    """Answer the keypad's ``history`` with *reply*; return a counter of the requests seen."""
    seen: list[str] = []

    async def handler(command: str, _args: tuple[str, ...], _fake: Any) -> str:
        seen.append(command)
        return reply if isinstance(reply, str) else json.dumps(reply)

    fake.add_handler(HISTORY_ROUTE, handler)
    return lambda: len(seen)


async def test_history_date_triggers_exactly_one_request_and_the_code_date_does_not(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """One ``history`` request per ``historyDate`` change, none at connect; a repeat or a
    ``codeDate`` move neither fetch nor fires (§3: the trigger is ``historyDate`` alone)."""
    requests = _history_handler(loxone_harness.fake, GRANTED)
    await _set_up(hass, mock_config_entry, setup_integration)
    watcher = _Fires(hass, _entity_id(hass, ACCESS_UID))
    try:
        assert requests() == 0  # connect: the seeded value is a baseline, nothing is fetched

        loxone_harness.push(HISTORY_DATE, 100.0)
        await _answered(hass, lambda: len(watcher.types) == 1)
        assert requests() == 1

        loxone_harness.push(HISTORY_DATE, 100.0)  # same value: neither request nor event
        loxone_harness.push(CODE_DATE, 999.0)  # not the trigger
        await asyncio.sleep(0.2)
        assert requests() == 1
        assert len(watcher.types) == 1
    finally:
        watcher.close()


@pytest.mark.parametrize(
    ("reply", "event_type", "user"),
    [
        (GRANTED, "access_granted", "Alice"),
        (DENIED, "access_denied", "Bob"),
        (FIRST_FACTOR, "access_first_factor", "Alice"),
        (NEUTRAL, "access", "Guest"),  # type id 99 is not granted, whatever the output says
    ],
)
async def test_a_new_history_entry_fires_its_documented_type(  # noqa: PLR0913 - the reply under test and its result
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    reply: list[dict[str, Any]],
    event_type: str,
    user: str,
) -> None:
    """Output 1 → granted, -1 → denied, 0 → the first factor, an unnamed type → neutral (§3)."""
    _history_handler(loxone_harness.fake, reply)
    mock_config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(mock_config_entry, options={CONF_SHOW_NFC_USER_NAMES: True})
    await _set_up(hass, mock_config_entry, setup_integration)
    watcher = _Fires(hass, _entity_id(hass, ACCESS_UID))
    try:
        loxone_harness.push(HISTORY_DATE, 100.0)
        await _answered(hass, lambda: len(watcher.types) == 1)
        assert watcher.types == [event_type]
        assert watcher.attributes[0]["user"] == user
    finally:
        watcher.close()


async def test_two_new_entries_fire_oldest_first(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Two unseen entries in one reply fire as two events, oldest first: the denial, then the
    first factor behind it - payload order is not relied on (``F#17`` tracker row, ``LC-A.10-5``)."""
    _history_handler(loxone_harness.fake, TWO_NEW)
    mock_config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(mock_config_entry, options={CONF_SHOW_NFC_USER_NAMES: True})
    await _set_up(hass, mock_config_entry, setup_integration)
    watcher = _Fires(hass, _entity_id(hass, ACCESS_UID))
    try:
        loxone_harness.push(HISTORY_DATE, 100.0)
        await _answered(hass, lambda: len(watcher.types) == 2)
        assert watcher.types == ["access_granted", "access_denied"]  # 14:36:01 before 14:36:02
        assert [attrs["user"] for attrs in watcher.attributes] == ["Alice", "Bob"]
    finally:
        watcher.close()


async def test_the_first_reply_after_a_start_fires_only_the_new_entry(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """A real reader answers ``history`` with its whole list: the first reply after a
    start seeds the seen set with the entries the baseline ``historyDate`` already
    covers and fires nothing for them — one tap is exactly one event, never a burst
    of the old history (§2 baseline rule, §3)."""
    loxone_harness.push(HISTORY_DATE, START_HISTORY_DATE_MS)  # the reader already holds history
    requests = _history_handler(loxone_harness.fake, STARTUP_HISTORY)
    mock_config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(mock_config_entry, options={CONF_SHOW_NFC_USER_NAMES: True})
    await _set_up(hass, mock_config_entry, setup_integration)
    watcher = _Fires(hass, _entity_id(hass, ACCESS_UID))
    try:
        assert requests() == 0  # connect: the seeded historyDate is a baseline, nothing fetched

        loxone_harness.push(HISTORY_DATE, TAP_HISTORY_DATE_MS)  # one tap
        await _answered(hass, lambda: requests() == 1)
        await asyncio.sleep(0.2)  # the whole reply has been processed by now
        assert requests() == 1  # one change: one request
        assert watcher.types == ["access_granted"]  # the four-row reply: only the new row fires
        assert watcher.attributes[0]["user"] == "Alice"
    finally:
        watcher.close()


async def test_unreadable_stamps_in_the_first_reply_are_seeded_not_fired(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Old rows whose ``ts`` the library cannot read are seeded with the first reply:
    an unread stamp format must never turn one tap into a burst of the history (§2)."""
    loxone_harness.push(HISTORY_DATE, START_HISTORY_DATE_MS)
    history = [_row("Bob", -1, 0, "not a stamp"), _row("Guest", 5, 99, "not a stamp"), STARTUP_HISTORY[-1]]
    requests = _history_handler(loxone_harness.fake, history)
    await _set_up(hass, mock_config_entry, setup_integration)
    watcher = _Fires(hass, _entity_id(hass, ACCESS_UID))
    try:
        loxone_harness.push(HISTORY_DATE, TAP_HISTORY_DATE_MS)
        await _answered(hass, lambda: requests() == 1)
        await asyncio.sleep(0.2)
        assert watcher.types == ["access_granted"]
    finally:
        watcher.close()


async def test_entries_already_seen_are_silent(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """A ``historyDate`` move that re-answers with the same list fires nothing (dedup set)."""
    _history_handler(loxone_harness.fake, GRANTED)
    await _set_up(hass, mock_config_entry, setup_integration)
    watcher = _Fires(hass, _entity_id(hass, ACCESS_UID))
    try:
        loxone_harness.push(HISTORY_DATE, 100.0)
        await _answered(hass, lambda: len(watcher.types) == 1)
        loxone_harness.push(HISTORY_DATE, 200.0)
        await asyncio.sleep(0.2)
        await hass.async_block_till_done()
        assert watcher.types == ["access_granted"]  # the same entry, not a second event
    finally:
        watcher.close()


async def test_a_superseded_reply_is_dropped_and_only_the_newest_fires(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """Two changes with one request in flight: moves coalesce, the first (stale) reply is dropped
    without firing, and exactly one follow-up request answers the newest value (§3)."""
    gates: list[asyncio.Event] = []
    replies: list[Any] = []

    async def handler(command: str, _args: tuple[str, ...], _fake: Any) -> str:
        release = asyncio.Event()
        gates.append(release)
        await release.wait()
        reply = replies[len(gates) - 1]
        return reply if isinstance(reply, str) else json.dumps(reply)

    loxone_harness.fake.add_handler(HISTORY_ROUTE, handler)
    await _set_up(hass, mock_config_entry, setup_integration)
    watcher = _Fires(hass, _entity_id(hass, ACCESS_UID))
    try:
        replies.append(DENIED)
        loxone_harness.push(HISTORY_DATE, 100.0)
        await wait_until(lambda: len(gates) == 1)
        loxone_harness.push(HISTORY_DATE, 200.0)  # while the first request is in flight
        await asyncio.sleep(0.2)
        assert len(gates) == 1  # coalesced: no second request while one is running

        replies.append(GRANTED)
        gates[0].set()  # the stale reply arrives: dropped, the newest value is fetched
        await wait_until(lambda: len(gates) == 2)
        assert watcher.types == []  # nothing of the superseded reply ever fired

        gates[1].set()
        await _answered(hass, lambda: len(watcher.types) == 1)
        assert watcher.types == ["access_granted"]
        assert len(gates) == 2
    finally:
        watcher.close()


async def test_a_refused_history_fires_one_neutral_event(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``history`` refused: one ``access`` event without a user - someone authenticated, the
    details unknown - and the reason is logged, not invented (§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.inject(Fault.LL_CODE_477, route=HISTORY_ROUTE)
    caplog.set_level(logging.DEBUG, logger="custom_components.loxone_miniserver.event")
    watcher = _Fires(hass, _entity_id(hass, ACCESS_UID))
    try:
        loxone_harness.push(HISTORY_DATE, 100.0)
        await _answered(hass, lambda: len(watcher.types) == 1)
        assert watcher.types == ["access"]
        assert "user" not in watcher.attributes[0]
        assert any("NFC history request failed" in record.getMessage() for record in caplog.records)

        loxone_harness.push(HISTORY_DATE, 100.0)  # same value: not a new event
        await asyncio.sleep(0.2)
        assert watcher.types == ["access"]
    finally:
        watcher.close()


async def test_a_reply_that_is_no_history_list_fires_one_neutral_event(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """A firmware that answers ``history`` with e.g. the plain text "0": one event, no user (§3)."""
    _history_handler(loxone_harness.fake, "0")
    await _set_up(hass, mock_config_entry, setup_integration)
    watcher = _Fires(hass, _entity_id(hass, ACCESS_UID))
    try:
        loxone_harness.push(HISTORY_DATE, 100.0)
        await _answered(hass, lambda: len(watcher.types) == 1)
        assert watcher.types == ["access"]
        assert "user" not in watcher.attributes[0]
    finally:
        watcher.close()


async def test_an_empty_history_reply_fires_nothing(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """An empty but valid history reply (``[]``) is a real answer holding nothing: it fires
    nothing (§2; ``historyDate`` is ``0`` when there is no history). A reply that is no
    history list at all still degrades to the one neutral ``access`` (§3)."""
    replies: list[str] = ["[]", "not a list"]
    seen: list[str] = []

    async def handler(command: str, _args: tuple[str, ...], _fake: Any) -> str:
        seen.append(command)
        return replies[len(seen) - 1]

    loxone_harness.fake.add_handler(HISTORY_ROUTE, handler)
    await _set_up(hass, mock_config_entry, setup_integration)
    watcher = _Fires(hass, _entity_id(hass, ACCESS_UID))
    try:
        loxone_harness.push(HISTORY_DATE, 100.0)  # a cleared or empty history
        await _answered(hass, lambda: len(seen) == 1)
        await asyncio.sleep(0.2)
        assert watcher.types == []  # a valid empty list is *no access*, not a fake one

        loxone_harness.push(HISTORY_DATE, 200.0)  # the next answer is junk: §3 degradation stands
        await _answered(hass, lambda: len(watcher.types) == 1)
        assert watcher.types == ["access"]
        assert "user" not in watcher.attributes[0]
    finally:
        watcher.close()


async def test_nfc_credentials_reach_no_channel(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The card's hard requirement: codes, tags and ids are in no state, attribute, bus
    event or log line — including the code inside a history row's ``description`` and
    the one learn mode would carry in ``nfcLearnResult``.

    The snapshot channel is pinned two ways: ``test_snapshot`` compares every entity's
    registry entry, state and attributes against the checked-in ``.ambr``, so a value
    reaching a state or attribute breaks it, and the guard below re-checks the
    artifact itself: no run with a leak can survive ``--snapshot-update``.
    """
    caplog.set_level(logging.DEBUG)
    bus_events: list[Event] = []
    hass.bus.async_listen(MATCH_ALL, appender(bus_events))
    _history_handler(loxone_harness.fake, GRANTED)
    await _set_up(hass, mock_config_entry, setup_integration)

    loxone_harness.push_text(LAST_CODE, SECRET_CODE)
    loxone_harness.push_text(LAST_TAG, SECRET_TAG)
    loxone_harness.push_text(EVENTS, f"Door opened with code {SECRET_CODE}")
    loxone_harness.push_text(LAST_ID, SECRET_ID)
    loxone_harness.push_text(LEARN_RESULT, SECRET_LEARN)
    loxone_harness.push(HISTORY_DATE, 100.0)
    await _answered(hass, lambda: len(hass.states.async_all("event")) > 0)
    fired = lambda: _state(hass, ACCESS_UID).state != STATE_UNKNOWN  # noqa: E731 - a one-line settle check
    await wait_until(fired, within=5)
    await hass.async_block_till_done()

    seen = [
        json.dumps({"state": state.state, "attributes": dict(state.attributes)}, default=str)
        for state in hass.states.async_all()
    ]
    seen += [json.dumps(bus_event.data, default=str) for bus_event in bus_events]
    seen += [record.getMessage() for record in caplog.records]
    seen += [_SNAPSHOT_ARTIFACT.read_text(encoding="utf-8")]
    for secret in (SECRET_CODE, SECRET_TAG, SECRET_ID, SECRET_LEARN, SECRET_DESCRIPTION, REDACTION):
        assert not [text for text in seen if secret in text], secret
    key_names = ('"lastcode"', '"lasttag"', '"lastid"', '"nfcLearnResult"')
    assert not [text for text in seen if any(name in text for name in key_names)]


# ------------------------------------------------------------------- §1 press


async def test_press_fires_on_the_rising_edge_only(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """``active`` 0 → 1 fires ``press`` once; a held or repeated 1 fires nothing; ``release``
    stays off without hardware proof (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _enable(hass, mock_config_entry, PRESS_UID)
    watcher = _Fires(hass, _entity_id(hass, PRESS_UID))
    try:
        loxone_harness.push(BUTTON_ACTIVE, 1.0)
        await _answered(hass, lambda: len(watcher.types) == 1)
        assert watcher.types == ["press"]

        loxone_harness.push(BUTTON_ACTIVE, 1.0)  # repeat while held
        await asyncio.sleep(0.2)
        assert watcher.types == ["press"]

        loxone_harness.push(BUTTON_ACTIVE, 0.0)  # release: no release type exists (LC-B.16-2)
        await asyncio.sleep(0.2)
        assert watcher.types == ["press"]

        loxone_harness.push(BUTTON_ACTIVE, 1.0)  # a second, real press
        await _answered(hass, lambda: len(watcher.types) == 2)
        assert watcher.types == ["press", "press"]
    finally:
        watcher.close()


async def test_press_baselines_a_button_held_when_home_assistant_starts(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The baseline rule per entity (§2): the first value after setup fires nothing, a
    repeated value fires nothing — and the next real edge still fires."""
    loxone_harness.push(BUTTON_ACTIVE, 1.0)  # the button is already held when the integration starts
    await _set_up(hass, mock_config_entry, setup_integration)
    await _enable(hass, mock_config_entry, PRESS_UID)
    watcher = _Fires(hass, _entity_id(hass, PRESS_UID))
    try:
        assert _state(hass, PRESS_UID).state == STATE_UNKNOWN  # the held value is the baseline, not a press
        loxone_harness.push(BUTTON_ACTIVE, 1.0)  # a repeated value: nothing
        await asyncio.sleep(0.2)
        assert watcher.types == []
        loxone_harness.push(BUTTON_ACTIVE, 0.0)
        loxone_harness.push(BUTTON_ACTIVE, 1.0)  # the next real edge fires
        await _answered(hass, lambda: len(watcher.types) == 1)
        assert watcher.types == ["press"]
    finally:
        watcher.close()


# ------------------------------------------------------------------- §1/§2 tracker


async def test_tracker_entries_fire_per_new_line_and_deduplicate(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """One event per line that was not there before, in payload order; a re-sent list fires
    nothing; an unusable payload keeps the previous list (§2, ``F#17`` tracker row)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _enable(hass, mock_config_entry, ENTRIES_UID)
    watcher = _Fires(hass, _entity_id(hass, ENTRIES_UID))
    try:
        loxone_harness.push_text(LOG_ENTRIES, TRACKER_TWO)
        await _answered(hass, lambda: len(watcher.types) == 2)
        assert watcher.types == ["entry", "entry"]  # two new lines: two events
        assert [attrs["entry"] for attrs in watcher.attributes] == ["DHL delivered", "Post\narrived"]

        loxone_harness.push_text(LOG_ENTRIES, TRACKER_TWO)  # the same list: nothing
        await asyncio.sleep(0.2)
        assert len(watcher.types) == 2

        loxone_harness.push(LOG_ENTRIES, 1.5)  # unusable payload: the list is kept, nothing fires
        await asyncio.sleep(0.2)
        assert len(watcher.types) == 2

        loxone_harness.push_text(LOG_ENTRIES, TRACKER_TWO)  # still deduplicated against the kept list
        await asyncio.sleep(0.2)
        assert len(watcher.types) == 2

        loxone_harness.push_text(LOG_ENTRIES, TRACKER_ONE)
        await _answered(hass, lambda: len(watcher.types) == 3)
        assert watcher.attributes[-1]["entry"] == "Hermes left"
    finally:
        watcher.close()


async def test_tracker_baselines_the_list_it_already_holds(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The baseline rule per entity (§2): a tracker list the payload already holds at setup
    fires nothing, a repeated payload fires nothing — the next new line still does."""
    loxone_harness.push_text(LOG_ENTRIES, TRACKER_ONE)  # the list the tracker already holds at start
    await _set_up(hass, mock_config_entry, setup_integration)
    await _enable(hass, mock_config_entry, ENTRIES_UID)
    watcher = _Fires(hass, _entity_id(hass, ENTRIES_UID))
    try:
        assert _state(hass, ENTRIES_UID).state == STATE_UNKNOWN  # the held list is the baseline, not an entry
        loxone_harness.push_text(LOG_ENTRIES, TRACKER_ONE)  # the same list again: nothing
        await asyncio.sleep(0.2)
        assert watcher.types == []
        loxone_harness.push_text(LOG_ENTRIES, f"{TRACKER_ONE}|TNT arrived")  # one genuinely new line
        await _answered(hass, lambda: len(watcher.types) == 1)
        assert watcher.attributes[0]["entry"] == "TNT arrived"
    finally:
        watcher.close()


# ------------------------------------------------------------------- §1/§2 alarm


async def test_alarm_level_fires_number_and_cleared_on_transitions(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """0 → 2 is one ``alarm`` event carrying the level; an intermediate change fires nothing;
    back to 0 is ``cleared`` (``LC-B.16-1`` confirms the stream on real hardware)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    watcher = _Fires(hass, _entity_id(hass, LEVEL_UID))
    try:
        loxone_harness.push(LEVEL, 2.0)
        await _answered(hass, lambda: len(watcher.types) == 1)
        assert watcher.types == ["alarm"]
        assert watcher.attributes[0]["level"] == 2

        loxone_harness.push(LEVEL, 5.0)  # acoustic → external (the documented ids [D p. 28]): still one intrusion
        await asyncio.sleep(0.2)
        assert len(watcher.types) == 1

        loxone_harness.push_text(LEVEL, "armed")  # no information: the baseline stands
        await asyncio.sleep(0.2)
        assert len(watcher.types) == 1

        loxone_harness.push(LEVEL, 0.0)
        await _answered(hass, lambda: len(watcher.types) == 2)
        assert watcher.types == ["alarm", "cleared"]

        loxone_harness.push(LEVEL, 0.0)  # already clear
        await asyncio.sleep(0.2)
        assert len(watcher.types) == 2
    finally:
        watcher.close()


async def test_alarm_baselines_a_level_already_raised_at_start(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The baseline rule per entity (§2): a level the alarm already holds at setup fires
    nothing, a repeated level fires nothing — and the witness is the edge *from* the
    seeded baseline: back down to ``0`` is the ``cleared`` event."""
    loxone_harness.push(LEVEL, 2.0)  # acoustic (level 2 [D p. 28]) already going off when the integration starts
    await _set_up(hass, mock_config_entry, setup_integration)
    watcher = _Fires(hass, _entity_id(hass, LEVEL_UID))
    try:
        assert _state(hass, LEVEL_UID).state == STATE_UNKNOWN  # the held level is the baseline, not an alarm
        loxone_harness.push(LEVEL, 2.0)  # a repeated level: nothing
        await asyncio.sleep(0.2)
        assert watcher.types == []
        loxone_harness.push(LEVEL, 0.0)  # down from the seeded baseline: that is the cleared edge
        await _answered(hass, lambda: len(watcher.types) == 1)
        assert watcher.types == ["cleared"]
    finally:
        watcher.close()


# ------------------------------------------------------------------- §1/§2 notifications


async def test_one_notification_event_per_new_uid(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The documented object fires with its attributes; a re-push, plain text and a
    uid-less object fire nothing (§2, ``sensor.md`` §7)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    watcher = _Fires(hass, _entity_id(hass, NOTIFICATIONS_UID))
    note = {"uid": "u1", "ts": 1763299925, "type": 10, "title": "Heating", "message": "Boiler lost", "data": {"lvl": 3}}
    try:
        loxone_harness.push_text(NOTIFICATIONS, json.dumps(note))
        await _answered(hass, lambda: len(watcher.types) == 1)
        assert watcher.types == ["notification"]
        attrs = watcher.attributes[0]
        assert (attrs["title"], attrs["message"], attrs["level"]) == ("Heating", "Boiler lost", 3)
        assert "uuid" not in attrs

        loxone_harness.push_text(NOTIFICATIONS, json.dumps(note))  # same uid: nothing
        loxone_harness.push_text(NOTIFICATIONS, "Plain words")  # a text push is no notification
        loxone_harness.push_text(NOTIFICATIONS, json.dumps({"ts": 1, "title": "no uid"}))
        await asyncio.sleep(0.2)
        assert len(watcher.types) == 1

        second = {"uid": "u2", "ts": 1763300000, "type": 10, "title": "Door", "message": "Ring", "data": {"lvl": 1}}
        loxone_harness.push_text(NOTIFICATIONS, json.dumps(second))
        await _answered(hass, lambda: len(watcher.types) == 2)
        assert watcher.attributes[1]["level"] == 1
    finally:
        watcher.close()


async def test_a_first_notification_after_a_reconnect_is_the_baseline(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """What reaches the entity first after a reconnect is the baseline (§2): a
    notification that landed while the socket was down is never announced as if
    it had just arrived — the uid dedup alone would not catch that, so the new
    uid is pushed while disconnected and its arrival after the reconnect must
    stay silent."""
    await _set_up(hass, mock_config_entry, setup_integration)
    runtime = mock_config_entry.runtime_data
    watcher = _Fires(hass, _entity_id(hass, NOTIFICATIONS_UID))
    note = {"uid": "u1", "ts": 1763299925, "type": 10, "title": "Heating", "message": "Boiler lost", "data": {"lvl": 3}}
    try:
        loxone_harness.push_text(NOTIFICATIONS, json.dumps(note))
        await _answered(hass, lambda: len(watcher.types) == 1)

        loxone_harness.inject(Fault.DROP_TCP)
        await wait_for_connection(runtime.session, ConnectionState.RECONNECTING)
        newer = {"uid": "u2", "ts": 1763300000, "type": 10, "title": "Door", "message": "Ring", "data": {"lvl": 1}}
        loxone_harness.push_text(NOTIFICATIONS, json.dumps(newer))  # lands while the socket is down
        await wait_for_connection(runtime.session, ConnectionState.CONNECTED)
        await wait_until(lambda: loxone_harness.fake.connections_opened == 2)
        await asyncio.sleep(0.2)
        assert len(watcher.types) == 1  # what arrives first after the reconnect is the baseline

        third = {"uid": "u3", "ts": 1763300050, "type": 10, "title": "Boot", "message": "Back", "data": {"lvl": 1}}
        loxone_harness.push_text(NOTIFICATIONS, json.dumps(third))  # a genuinely new one does fire
        await _answered(hass, lambda: len(watcher.types) == 2)
    finally:
        watcher.close()


async def test_no_notifications_state_means_no_event_entity(  # noqa: PLR0913 - a second fake and its entry
    hass: HomeAssistant,
    loxone_harness_factory: Any,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: Any,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """A structure without the ``notifications`` global state adds no event entity at all (§1)."""
    document = loxapp3_with("B.16")  # deliberately no document["globalStates"]["notifications"]
    harness = await loxone_harness_factory(loxone_fake_config_factory(document))
    entry = loxone_entry_factory(harness)
    await setup_integration(hass, entry, platforms=[Platform.EVENT])

    assert er.async_get(hass).async_get_entity_id("event", DOMAIN, NOTIFICATIONS_UID) is None


# ------------------------------------------------------------------- snapshot


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_snapshot(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    snapshot: SnapshotAssertion,
) -> None:
    """Registry entry and state of every event entity of the fixture house plus the WP-B.16 overlay."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await snapshot_platform(hass, er.async_get(hass), snapshot, mock_config_entry.entry_id)


# ------------------------------------------------------------------- pure helpers


def test_edge_rules_are_edges() -> None:
    """The §2 rules in isolation: only the described transition fires."""
    assert event.ring_edge(previous=False, current=True) == [(event.LoxoneEventType.RING, {})]
    assert event.ring_edge(previous=True, current=True) == []
    assert event.ring_edge(previous=True, current=False) == []
    assert event.press_edge(previous=False, current=True) == [(event.LoxoneEventType.PRESS, {})]
    assert event.press_edge(previous=True, current=True) == []
    assert event.alarm_level_edges(0.0, 2.0) == [(event.LoxoneEventType.ALARM, {"level": 2})]
    assert event.alarm_level_edges(2.0, 5.0) == []
    assert event.alarm_level_edges(5.0, 0.0) == [(event.LoxoneEventType.CLEARED, {})]
    assert event.alarm_level_edges(0.0, 0.0) == []
    assert event.tracker_edges(("a",), ("a", "b")) == [(event.LoxoneEventType.ENTRY, {"entry": "b"})]
    assert event.tracker_edges(("a", "b"), ("a", "b")) == []


def test_a_row_without_an_edge_rule_is_a_defect() -> None:
    """The default ``edge_fn`` never listens silently (``event.md`` §2)."""
    with pytest.raises(NotImplementedError):
        event._no_edges(0, 1)  # noqa: SLF001


@pytest.mark.parametrize(
    ("row", "event_type"),
    [
        (GRANTED[0], event.LoxoneEventType.ACCESS_GRANTED),
        (DENIED[0], event.LoxoneEventType.ACCESS_DENIED),
        (FIRST_FACTOR[0], event.LoxoneEventType.ACCESS_FIRST_FACTOR),
        (NEUTRAL[0], event.LoxoneEventType.ACCESS),
    ],
)
def test_nfc_access_event_type_matrix(row: dict[str, Any], event_type: event.LoxoneEventType) -> None:
    """The §3 mapping on a library-parsed record (never a local parser)."""
    from aioloxone.controls.security import nfc_access_events

    (parsed,) = nfc_access_events([row])
    assert event.nfc_access_event_type(parsed) is event_type
    from datetime import UTC, datetime

    expected = datetime.strptime(row["ts"][:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)
    assert event._oldest_first(parsed) == expected.timestamp()  # noqa: SLF001
