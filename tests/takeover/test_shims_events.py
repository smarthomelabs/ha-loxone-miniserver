"""The legacy events and inbound bus events (WP-C.6, spec §2, R8 §4.2).

``loxone_event`` per pushed value, ``loxone_nfc_auth`` per ``historyDate`` edge,
the inbound ``loxone_send``/``loxone_send_secured`` honouring, the credential
drop and the K-49 deprecation issue. Every test drives the real bus and the
fake Miniserver; assertions read the fired payloads, the writes the device got
and the issue registry. Waits follow ``tests/platforms/test_event.py``: socket
traffic settles with ``wait_until``, silence is proven by a wall-clock pause.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

import pytest
from aioloxone.controls.security import nfc_timestamp
from custom_components.loxone_miniserver.compat.takeover import (
    CONF_LEGACY_COMPAT,
    TAKEOVER_DATA_KEY,
    TAKEOVER_KEY_ADOPTED_AT,
    TAKEOVER_KEY_HA_VERSION,
    TAKEOVER_KEY_LEGACY_ENTRY_ID,
)
from custom_components.loxone_miniserver.compat.takeover.shims import (
    ATTR_CODE_DATE,
    ATTR_ENTRY_ID_KEY,
    ATTR_NAME,
    ATTR_USER,
    ATTR_UUID,
    LEGACY_EVENT_NFC_AUTH,
    LEGACY_EVENT_SEND,
    LEGACY_EVENT_SEND_SECURED,
    LEGACY_EVENT_STATE,
    MIGRATION_URL,
    _value_streams,
    async_remove_legacy_event_bridge,
    legacy_event_bridge,
)
from custom_components.loxone_miniserver.const import CONF_SHOW_NFC_USER_NAMES, DOMAIN
from homeassistant import const as ha_const
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry
from tests.conftest import initial_states, shift_uuids
from tests.helpers import appender, wait_until
from tests.services.conftest import BLIND, VAULT, writes
from tests.takeover.shims_helpers import (  # noqa: F401 - loxone_fake_config registers the fixture override
    CODE_DATE,
    CREDENTIAL_UUIDS,
    DEVICE_STATE,
    HISTORY_DATE,
    KEYPAD,
    LAST_CODE,
    LAST_USER,
    LEGACY_ID,
    TEST_CODE,
    loxone_fake_config,
    save_compat,
    shim_document,
    taken_over_entry,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from aioloxone.testing import MiniserverHarness
    from homeassistant.config_entries import ConfigEntry
    from tests.conftest import EntryFactory, FakeConfigFactory, HarnessFactory, Loxapp3With, SetupIntegration

#: The reader's ``historyDate`` in milliseconds (``event.md`` §2: ms, unlike the history rows).
TAP_MS = 1_763_299_925_000
TAP_ISO = "2025-11-16T13:32:05+00:00"


async def set_up(  # noqa: PLR0913 - the fixture set plus the two scenario knobs
    hass: HomeAssistant,
    harness: MiniserverHarness,
    entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    *,
    options: dict[str, object] | None = None,
    record_overrides: dict[str, Any] | None = None,
) -> MockConfigEntry:
    """A taken-over entry with compat on (the D11 default); no entity platforms are needed."""
    entry = taken_over_entry(harness, entry_factory, record_overrides=record_overrides)
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, options={CONF_LEGACY_COMPAT: True, **(options or {})})
    await setup_integration(hass, entry, platforms=[])
    return entry


def capture(hass: HomeAssistant, event_type: str) -> list[Event]:
    """Collect every future bus event of ``event_type`` into a list."""
    events: list[Event] = []
    hass.bus.async_listen(event_type, appender(events))
    return events


async def settled(hass: HomeAssistant, ready: Callable[[], bool]) -> None:
    """Let queued tasks and socket traffic arrive, then drain Home Assistant."""
    await wait_until(ready)
    await hass.async_block_till_done()


async def silent(hass: HomeAssistant) -> None:
    """A wall-clock pause: anything that would have arrived, arrived (the green suites' pattern)."""
    await asyncio.sleep(0.2)
    await hass.async_block_till_done()


async def test_loxone_event_payload_is_one_uuid_and_the_legacy_entry_id(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """One pushed value arrives as one event keyed by exactly its own uuid plus ``entry_id`` (§2, E-25)."""
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    events = capture(hass, LEGACY_EVENT_STATE)
    loxone_harness.push(DEVICE_STATE, 3.0)
    await settled(hass, lambda: len(events) == 1)
    assert [dict(event.data) for event in events] == [{DEVICE_STATE: 3.0, ATTR_ENTRY_ID_KEY: LEGACY_ID}]


async def test_no_loxone_event_for_a_fresh_entry(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """A never-taken-over entry never fires the legacy event (§2: taken-over entries only)."""
    entry = loxone_entry_factory(loxone_harness)
    await setup_integration(hass, entry, platforms=[])
    events = capture(hass, LEGACY_EVENT_STATE)
    loxone_harness.push(DEVICE_STATE, 3.0)
    await silent(hass)
    assert events == []


async def test_no_loxone_event_when_the_option_is_off(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """``legacy_compat: false`` on a taken-over entry silences both event kinds (§2, D11)."""
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration, options={CONF_LEGACY_COMPAT: False})
    state_events = capture(hass, LEGACY_EVENT_STATE)
    auth_events = capture(hass, LEGACY_EVENT_NFC_AUTH)
    loxone_harness.push(DEVICE_STATE, 3.0)
    loxone_harness.push(HISTORY_DATE, TAP_MS)
    await silent(hass)
    assert state_events == []
    assert auth_events == []


async def test_credential_states_never_fire_and_never_appear(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The five SR-7.1 credential uuids are dropped **before** any payload; a code never leaves (§2, §10)."""
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    events = capture(hass, LEGACY_EVENT_STATE)
    for uuid in CREDENTIAL_UUIDS:
        loxone_harness.push(uuid, "SYNTHETIC-CREDENTIAL-735921")
    await silent(hass)
    assert events == []
    # a non-credential state right beside them still fires: the filter is the list, not a silence
    loxone_harness.push(DEVICE_STATE, 1.0)
    await settled(hass, lambda: len(events) == 1)
    assert [dict(event.data) for event in events] == [{DEVICE_STATE: 1.0, ATTR_ENTRY_ID_KEY: LEGACY_ID}]


async def test_nfc_auth_does_not_fire_at_connect(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The seeded ``historyDate`` is a baseline, not an authentication (§2: baseline no-fire)."""
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    events = capture(hass, LEGACY_EVENT_NFC_AUTH)
    loxone_harness.push(HISTORY_DATE, 0.0)  # same as the seeded baseline
    await silent(hass)
    assert events == []


async def test_nfc_auth_fires_on_the_history_date_edge(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """One ``historyDate`` change is one auth event with §2's frozen payload; a repeat fires nothing."""
    entry = await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    events = capture(hass, LEGACY_EVENT_NFC_AUTH)
    loxone_harness.push(HISTORY_DATE, TAP_MS)
    await settled(hass, lambda: len(events) == 1)
    control = entry.runtime_data.structure.all_controls[KEYPAD]
    assert dict(events[0].data) == {
        ATTR_UUID: control.uuid_action,
        ATTR_NAME: control.name,
        ATTR_USER: None,  # no lastuser text has arrived yet
        ATTR_CODE_DATE: TAP_ISO,
        ATTR_ENTRY_ID_KEY: LEGACY_ID,
    }
    stamp = nfc_timestamp(TAP_MS)
    assert stamp is not None
    assert stamp.isoformat() == events[0].data[ATTR_CODE_DATE]
    loxone_harness.push(HISTORY_DATE, TAP_MS)  # same value again: no edge
    await silent(hass)
    assert len(events) == 1


async def test_code_date_moves_fire_nothing(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """A ``codeDate`` change marks edited codes: no auth event (F#21, settled by WP-B.16)."""
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    auth_events = capture(hass, LEGACY_EVENT_NFC_AUTH)
    loxone_harness.push(CODE_DATE, TAP_MS)
    await silent(hass)
    assert auth_events == []


async def test_nfc_auth_carries_the_latest_user_and_falls_back_to_the_raw_stamp(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """``user`` is the latest ``lastuser`` text; an unparseable stamp rides on as its raw string (§2)."""
    await set_up(
        hass, loxone_harness, loxone_entry_factory, setup_integration, options={CONF_SHOW_NFC_USER_NAMES: True}
    )
    events = capture(hass, LEGACY_EVENT_NFC_AUTH)
    loxone_harness.push(LAST_USER, "Alice")
    loxone_harness.push(HISTORY_DATE, TAP_MS)
    await settled(hass, lambda: len(events) == 1)
    assert events[0].data[ATTR_USER] == "Alice"
    assert events[0].data[ATTR_CODE_DATE] == TAP_ISO
    loxone_harness.push(HISTORY_DATE, "not-a-stamp-at-all")
    await settled(hass, lambda: len(events) == 2)
    assert events[1].data[ATTR_CODE_DATE] == "not-a-stamp-at-all"


async def test_the_first_value_after_a_connection_loss_is_a_baseline(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """Reconnect semantics (\u00a72): the signal arms and disarms; after a loss the first value rebaselines."""
    from custom_components.loxone_miniserver.runtime import signal_connection
    from homeassistant.helpers.dispatcher import async_dispatcher_send

    entry = await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    events = capture(hass, LEGACY_EVENT_NFC_AUTH)
    connected, lost = True, False  # the dispatcher's positional payload (shims._on_connection)
    async_dispatcher_send(hass, signal_connection(entry.entry_id), connected)  # a connect changes nothing
    async_dispatcher_send(hass, signal_connection(entry.entry_id), lost)  # a loss unarms every reader
    await hass.async_block_till_done()
    loxone_harness.push(HISTORY_DATE, TAP_MS)  # first value after the loss: the new baseline
    await silent(hass)
    assert events == []
    loxone_harness.push(HISTORY_DATE, TAP_MS + 1000)  # the next edge is an authentication
    await settled(hass, lambda: len(events) == 1)


async def test_loxone_send_without_uuid_or_value_is_ignored(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A payload without the strings the event names sends nothing and says so (\u00a72)."""
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    hass.bus.async_fire(LEGACY_EVENT_SEND, {"value": "on"})
    await silent(hass)
    assert writes(loxone_harness) == []
    assert "no usable uuid/value" in caplog.text


async def test_loxone_send_secured_with_a_wrong_code_sends_nothing_and_reaches_the_log_without_the_code(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The awaited refusal raises out of the handler (logged, \u00a72) \u2014 and the code is in no line."""
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    hass.bus.async_fire(LEGACY_EVENT_SEND_SECURED, {"uuid": VAULT, "value": "arm", "code": "wrong-code-ab13"})
    await silent(hass)
    assert writes(loxone_harness) == []
    assert all(sent.secured is False or TEST_CODE not in sent.command for sent in loxone_harness.sent)
    assert "loxone_send_secured command for uuid" in caplog.text
    assert "rejected the visualisation password" in caplog.text  # translated, and no credential
    assert "wrong-code-ab13" not in caplog.text


async def test_an_upper_case_credential_uuid_is_dropped_before_subscription(  # noqa: PLR0913 - the fixture set of one custom-document test
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxapp3_with: Loxapp3With,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The SR-7.1 index is lower-cased by the library; a structure file may not be (review L2, probe P9).

    The drop-before-subscription guarantee must not rest on the structure
    file's spelling: the credential uuid is excluded whatever case it
    arrives in, exactly as ``sensor.py`` compares it.
    """
    document = shim_document(loxapp3_with)
    document["controls"][KEYPAD]["states"]["lastcode"] = LAST_CODE.upper()
    config = loxone_fake_config_factory(document, states=initial_states(document), visu_code=TEST_CODE)
    harness = await loxone_harness_factory(config)
    entry = await set_up(hass, harness, loxone_entry_factory, setup_integration)
    streams = _value_streams(entry.runtime_data.structure)
    assert LAST_CODE.upper() not in streams  # P9: the shim subscribed the upper-case state
    assert LAST_CODE.lower() not in streams
    events = capture(hass, LEGACY_EVENT_STATE)
    harness.push(LAST_CODE.upper(), "0123456789abcdef")
    await silent(hass)
    assert events == []  # nothing on the bus in any case either (rule 2)


async def test_a_send_to_another_entries_uuid_is_routed_quietly_not_warned(  # noqa: PLR0913 - the fixture set of one two-device test
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxapp3_with: Loxapp3With,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Two taken-over entries: a send aimed at entry A must not make entry B warn (review L3)."""
    shifted = shift_uuids(shim_document(loxapp3_with), 1)  # a house with its own uuids
    second_config = loxone_fake_config_factory(
        shifted, serial="504F94000002", states=initial_states(shifted), visu_code=TEST_CODE
    )
    second = await loxone_harness_factory(second_config)
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    await set_up(
        hass,
        second,
        loxone_entry_factory,
        setup_integration,
        record_overrides={TAKEOVER_KEY_LEGACY_ENTRY_ID: "legacy02"},
    )
    hass.bus.async_fire(LEGACY_EVENT_SEND, {"uuid": BLIND, "value": "on"})  # BLIND lives in the first house only
    await settled(hass, lambda: writes(loxone_harness) == [f"{BLIND}/on"])
    assert writes(second) == []
    loud = [r.getMessage() for r in caplog.records if "does not have" in r.getMessage()]
    assert loud == []  # L3: the second entry logged every routed send as a refusal


async def test_the_compat_events_stay_silent_while_a_legacy_entry_is_loaded(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """docs/integration.md: "While the old loxone integration is still installed and loaded, it
    keeps its own name space: ... the compat events stay silent" (review M4, probe P3).
    """
    legacy = MockConfigEntry(domain="loxone", entry_id="legacy-live", title="PyLoxone")
    legacy.add_to_hass(hass)
    legacy.mock_state(hass, ConfigEntryState.LOADED)
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    states = capture(hass, LEGACY_EVENT_STATE)
    auths = capture(hass, LEGACY_EVENT_NFC_AUTH)
    loxone_harness.push(DEVICE_STATE, 3.0)
    loxone_harness.push(HISTORY_DATE, TAP_MS)
    loxone_harness.push(HISTORY_DATE, TAP_MS + 1000)  # an edge: would be an authentication
    await silent(hass)
    assert states == []  # P3: one loxone_event fired with the legacy entry loaded
    assert auths == []
    legacy.mock_state(hass, ConfigEntryState.NOT_LOADED)  # the legacy integration stops: ours resumes
    loxone_harness.push(DEVICE_STATE, 4.0)
    await settled(hass, lambda: len(states) == 1)
    loxone_harness.push(HISTORY_DATE, TAP_MS + 2000)  # first value after the silence: the new baseline
    await silent(hass)
    assert auths == []
    loxone_harness.push(HISTORY_DATE, TAP_MS + 3000)  # the next edge is an authentication again
    await settled(hass, lambda: len(auths) == 1)


async def test_a_malformed_send_value_is_refused_with_the_translated_error(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Spec §2: the value is validated "exactly as §1's raw-command actions are" — the library's
    refusal (``LoxoneArgumentError``) lands as a warning, never as an unretrieved task exception
    (review M1).
    """
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    hass.bus.async_fire(LEGACY_EVENT_SEND, {"uuid": BLIND, "value": "../x"})
    await silent(hass)
    assert writes(loxone_harness) == []
    assert "was refused" in caplog.text
    assert "not a well-formed action segment" in caplog.text  # the library's refusal reason (0.2.0)
    assert "Error doing job" not in caplog.text  # the outcome ac7b56c exists to prevent


async def test_loxone_send_commands_a_known_uuid(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """A user-fired ``loxone_send`` reaches the fake as the plain write (§2's inbound events)."""
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    hass.bus.async_fire(LEGACY_EVENT_SEND, {"uuid": BLIND, "value": "on"})
    await settled(hass, lambda: writes(loxone_harness) == [f"{BLIND}/on"])


async def test_loxone_send_secured_is_sent_secured_and_the_code_stays_off_every_channel(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``loxone_send_secured`` rides the secured route; the code is in no write and no log line (§1)."""
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    hass.bus.async_fire(LEGACY_EVENT_SEND_SECURED, {"uuid": VAULT, "value": "arm", "code": TEST_CODE})
    await settled(hass, lambda: any(f"/{VAULT}/arm" in sent.command for sent in loxone_harness.sent))
    assert writes(loxone_harness) == []  # never a plain io write
    assert TEST_CODE not in caplog.text


async def test_loxone_send_secured_without_a_code_is_ignored(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A ``loxone_send_secured`` without a string code sends nothing and names the reason (§2)."""
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    hass.bus.async_fire(LEGACY_EVENT_SEND_SECURED, {"uuid": VAULT, "value": "arm"})
    await silent(hass)
    assert writes(loxone_harness) == []
    assert "no string code" in caplog.text


async def test_loxone_send_with_an_unknown_uuid_is_refused_and_logged(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """An unknown uuid sends nothing (the K-48 rule, same as the action) and says so (§2)."""
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    hass.bus.async_fire(LEGACY_EVENT_SEND, {"uuid": "00000000-0000-0000-000000000000ffff", "value": "on"})
    await silent(hass)
    assert writes(loxone_harness) == []
    assert "does not have" in caplog.text


async def test_loxone_send_is_ignored_while_a_legacy_entry_is_loaded(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The live legacy integration listens to these itself: the bridge steps aside (§2)."""
    legacy = MockConfigEntry(domain="loxone", entry_id="legacy-live", title="PyLoxone")
    legacy.add_to_hass(hass)
    legacy.mock_state(hass, ConfigEntryState.LOADED)
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    hass.bus.async_fire(LEGACY_EVENT_SEND, {"uuid": BLIND, "value": "on"})
    await silent(hass)
    assert writes(loxone_harness) == []


async def test_loxone_send_to_an_ambiguous_uuid_is_refused_for_both(  # noqa: PLR0913 - the fixture set of one two-device test
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxapp3_with: Loxapp3With,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The same uuid on two loaded Miniservers: sent to neither, logged loudly (K-13)."""
    document = shim_document(loxapp3_with)  # same uuids, second synthetic serial
    second_config = loxone_fake_config_factory(
        document, serial="504F94000002", states=initial_states(document), visu_code=TEST_CODE
    )
    second = await loxone_harness_factory(second_config)
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    await set_up(
        hass,
        second,
        loxone_entry_factory,
        setup_integration,
        record_overrides={TAKEOVER_KEY_LEGACY_ENTRY_ID: "legacy02"},
    )
    hass.bus.async_fire(LEGACY_EVENT_SEND, {"uuid": BLIND, "value": "on"})
    await silent(hass)
    assert writes(loxone_harness) == []
    assert writes(second) == []
    assert "more than one Miniserver" in caplog.text


async def test_removal_leaves_no_listener_behind(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The removal API unsubscribes every stream and bus listener (R8 §2.5 step 1)."""
    entry = await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    # audit M5 / WP-P.20: per loaded entry under a typed hass.data key, never a
    # module global and never a field of the core-bound runtime.
    assert legacy_event_bridge(hass, entry.entry_id) is not None
    assert not hasattr(entry.runtime_data, "legacy_bridge")
    send_listeners = hass.bus.async_listeners().get(LEGACY_EVENT_SEND, 0)
    assert send_listeners >= 1
    async_remove_legacy_event_bridge(hass, entry)
    assert legacy_event_bridge(hass, entry.entry_id) is None
    assert hass.bus.async_listeners().get(LEGACY_EVENT_SEND, 0) == send_listeners - 1
    events = capture(hass, LEGACY_EVENT_STATE)
    loxone_harness.push(DEVICE_STATE, 5.0)
    hass.bus.async_fire(LEGACY_EVENT_SEND, {"uuid": BLIND, "value": "on"})
    await silent(hass)
    assert events == []
    assert writes(loxone_harness) == []


# ------------------------------------------------------------------- the K-49 deprecation


def issues_for(hass: HomeAssistant, entry: ConfigEntry) -> list[ir.IssueEntry]:
    """The open deprecation issue of one config entry, if any."""
    key = (DOMAIN, f"takeover_shims_deprecated_{entry.entry_id}")
    issue = ir.async_get(hass).issues.get(key)
    return [issue] if issue is not None else []


async def test_the_record_keeps_the_running_version_and_no_issue_is_raised_yet(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """A record without ``ha_version`` gets the running version written into it — and no issue (§2).

    The adoption writes the key since review L4; this backfill is what covers
    records adopted by an older build (report §deviations).
    """
    entry = await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    record = entry.data[TAKEOVER_DATA_KEY]
    assert record[TAKEOVER_KEY_HA_VERSION] == ha_const.__version__
    assert issues_for(hass, entry) == []


async def test_no_issue_while_the_running_minor_is_the_recorded_one(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Same minor as the takeover (patch bumps and any number of days aside): the shim is still in its window."""
    monkeypatch.setattr("custom_components.loxone_miniserver.compat.takeover.shims.ha_version", "2026.11.3")
    entry = await set_up(
        hass,
        loxone_harness,
        loxone_entry_factory,
        setup_integration,
        record_overrides={
            TAKEOVER_KEY_HA_VERSION: "2026.11.0",
            TAKEOVER_KEY_ADOPTED_AT: "2026-01-04T12:00:00+00:00",  # months ago: no day count exists
        },
    )
    assert issues_for(hass, entry) == []


@pytest.mark.parametrize("running", ["2026.12.0", "2027.2.0"])  # the next minor, and far past it (review P4)
async def test_the_issue_appears_past_the_recorded_release_and_promises_no_break(  # noqa: PLR0913 - fixtures plus the parametrised running version
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    monkeypatch: pytest.MonkeyPatch,
    running: str,
) -> None:
    """Owner decision (review M3): past the recorded minor the issue is raised — and it names no
    HA version as the break, because the integration itself never stops the shims.
    """
    monkeypatch.setattr("custom_components.loxone_miniserver.compat.takeover.shims.ha_version", running)
    entry = await set_up(
        hass,
        loxone_harness,
        loxone_entry_factory,
        setup_integration,
        record_overrides={TAKEOVER_KEY_HA_VERSION: "2026.11.0"},
    )
    issues = issues_for(hass, entry)
    assert len(issues) == 1
    assert issues[0].breaks_in_ha_version is None  # P4: 2026.12 shown as a future break while 2027.2 ran
    assert issues[0].translation_key == "takeover_shims_deprecated"
    placeholders = issues[0].translation_placeholders or {}
    assert "breaks_in_ha_version" not in placeholders
    assert placeholders["migration_url"] == MIGRATION_URL
    assert issues[0].config_entry_id == entry.entry_id


async def test_a_december_record_rolls_the_year(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``2026.12`` is past at ``2027.1`` — Home Assistant's calendar, not a decimal counter."""
    monkeypatch.setattr("custom_components.loxone_miniserver.compat.takeover.shims.ha_version", "2027.1.0")
    entry = await set_up(
        hass,
        loxone_harness,
        loxone_entry_factory,
        setup_integration,
        record_overrides={TAKEOVER_KEY_HA_VERSION: "2026.12.0"},
    )
    issues = issues_for(hass, entry)
    assert len(issues) == 1
    assert issues[0].breaks_in_ha_version is None


async def test_switching_compat_off_removes_the_deprecation_issue(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Owner decision (review M3): the issue is the owner's to close — compat off (real options
    flow, reload) deletes it.
    """
    monkeypatch.setattr("custom_components.loxone_miniserver.compat.takeover.shims.ha_version", "2026.12.0")
    entry = await set_up(
        hass,
        loxone_harness,
        loxone_entry_factory,
        setup_integration,
        record_overrides={TAKEOVER_KEY_HA_VERSION: "2026.11.0"},
    )
    assert len(issues_for(hass, entry)) == 1
    await save_compat(hass, entry, value=False)
    assert issues_for(hass, entry) == []  # P4: the issue survived the switch-off and the reload


@pytest.mark.parametrize("recorded", ["dev-build", "2026.1x.0"])  # no second part, and a non-numeric one
async def test_a_version_that_cannot_be_read_raises_no_issue(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    recorded: str,
) -> None:
    """An unreadable recorded version: no issue — the owner is never told of a window that may have passed."""
    entry = await set_up(
        hass,
        loxone_harness,
        loxone_entry_factory,
        setup_integration,
        record_overrides={TAKEOVER_KEY_HA_VERSION: recorded},
    )
    assert issues_for(hass, entry) == []
