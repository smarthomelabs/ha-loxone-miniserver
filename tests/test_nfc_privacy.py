"""NFC names on new and upgraded entries, including the takeover event bridge."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

from custom_components.loxone_miniserver._core import async_migrate_entry
from custom_components.loxone_miniserver.compat.takeover.shims import (
    ATTR_USER,
    LEGACY_EVENT_NFC_AUTH,
    LEGACY_EVENT_SEND_SECURED,
    LEGACY_EVENT_STATE,
)
from custom_components.loxone_miniserver.const import (
    CONF_GENERATE_SCENES,
    CONF_SHOW_NFC_USER_NAMES,
    CONFIG_ENTRY_MINOR_VERSION,
    DOMAIN,
)
from homeassistant.components.event import ATTR_EVENT_TYPE
from homeassistant.const import STATE_UNKNOWN, Platform
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry
from tests.helpers import appender, wait_until
from tests.services.conftest import VAULT
from tests.takeover.shims_helpers import (  # noqa: F401 - loxone_fake_config registers the fixture override
    HISTORY_DATE,
    KEYPAD,
    LAST_USER,
    TEST_CODE,
    loxone_fake_config,
    taken_over_entry,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from aioloxone.testing import MiniserverHarness
    from homeassistant.core import Event, HomeAssistant, State
    from tests.conftest import EntryFactory, SetupIntegration

TAP = 1_763_299_925_000


def _reader(harness: MiniserverHarness) -> None:
    """Seed the reader and answer its history request on the loopback fake."""
    harness.feed(HISTORY_DATE, 0.0)
    harness.feed(LAST_USER, "Seed")
    history = [{"user": "Visitor", "output": 1, "type": 0, "ts": TAP // 1000}]

    async def reply(_command: str, _args: tuple[str, ...], _fake: Any) -> str:
        return json.dumps(history)

    harness.fake.add_handler(f"jdev/sps/io/{KEYPAD}/history", reply)


def _entry(
    harness: MiniserverHarness,
    entry_factory: EntryFactory,
    *,
    minor: int = CONFIG_ENTRY_MINOR_VERSION,
    takeover: bool = False,
) -> MockConfigEntry:
    base = taken_over_entry(harness, entry_factory) if takeover else entry_factory(harness)
    return MockConfigEntry(
        domain=DOMAIN,
        title=base.title,
        data=base.data,
        options={CONF_GENERATE_SCENES: False},
        version=base.version,
        minor_version=minor,
        unique_id=base.unique_id,
    )


def _state(hass: HomeAssistant, platform: Platform, uid: str) -> State:
    entity_id = er.async_get(hass).async_get_entity_id(platform, DOMAIN, uid)
    assert entity_id is not None
    state = hass.states.get(entity_id)
    assert state is not None
    return state


async def _settle(hass: HomeAssistant, ready: Callable[[], bool]) -> None:
    """Wait for loopback traffic to arrive, then drain Home Assistant."""
    await wait_until(ready)
    await hass.async_block_till_done()


async def _save_names(hass: HomeAssistant, entry: MockConfigEntry, *, enabled: bool) -> None:
    flow = hass.config_entries.options
    menu = await flow.async_init(entry.entry_id)
    form = await flow.async_configure(menu["flow_id"], {"next_step_id": "entities"})
    await flow.async_configure(form["flow_id"], {CONF_SHOW_NFC_USER_NAMES: enabled})
    await hass.async_block_till_done()


async def test_new_reader_keeps_anonymous_access(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The main sensor stays unknown on seed and push, while the history still classifies the tap."""
    _reader(loxone_harness)
    entry = _entry(loxone_harness, loxone_entry_factory)
    await setup_integration(hass, entry, platforms=[Platform.SENSOR, Platform.EVENT])
    assert _state(hass, Platform.SENSOR, KEYPAD).state == STATE_UNKNOWN
    loxone_harness.push_text(LAST_USER, "Visitor")
    loxone_harness.push(HISTORY_DATE, TAP)
    await _settle(
        hass,
        lambda: _state(hass, Platform.EVENT, f"{KEYPAD}/access").attributes.get(ATTR_EVENT_TYPE) == "access_granted",
    )
    assert _state(hass, Platform.SENSOR, KEYPAD).state == STATE_UNKNOWN
    access = _state(hass, Platform.EVENT, f"{KEYPAD}/access")
    assert access.attributes[ATTR_EVENT_TYPE] == "access_granted"
    assert ATTR_USER not in access.attributes


async def test_upgrade_preserves_names_until_opt_out(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """An old entry keeps its options and names. Reloading after opt-out cannot restore the last name."""
    _reader(loxone_harness)
    entry = _entry(loxone_harness, loxone_entry_factory, minor=1)
    await setup_integration(hass, entry, platforms=[Platform.SENSOR, Platform.EVENT])
    assert entry.options == {CONF_GENERATE_SCENES: False, CONF_SHOW_NFC_USER_NAMES: True}
    assert entry.minor_version == 2
    assert _state(hass, Platform.SENSOR, KEYPAD).state == "Seed"
    loxone_harness.push(HISTORY_DATE, TAP)
    await _settle(
        hass,
        lambda: _state(hass, Platform.EVENT, f"{KEYPAD}/access").attributes.get(ATTR_USER) == "Visitor",
    )
    access = _state(hass, Platform.EVENT, f"{KEYPAD}/access")
    assert access.attributes[ATTR_USER] == "Visitor"
    await _save_names(hass, entry, enabled=False)
    assert entry.options[CONF_SHOW_NFC_USER_NAMES] is False
    assert _state(hass, Platform.SENSOR, KEYPAD).state == STATE_UNKNOWN
    restored = _state(hass, Platform.EVENT, f"{KEYPAD}/access")
    assert restored.state == access.state
    assert restored.attributes[ATTR_EVENT_TYPE] == "access_granted"
    assert ATTR_USER not in restored.attributes


async def test_takeover_filters_names_on_both_events(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """Compatibility stays on. Neither the seeded nor the pushed name is public by default."""
    _reader(loxone_harness)
    entry = _entry(loxone_harness, loxone_entry_factory, takeover=True)
    await setup_integration(hass, entry, platforms=[])
    states: list[Event] = []
    auths: list[Event] = []
    hass.bus.async_listen(LEGACY_EVENT_STATE, appender(states))
    hass.bus.async_listen(LEGACY_EVENT_NFC_AUTH, appender(auths))
    loxone_harness.push(HISTORY_DATE, TAP)
    loxone_harness.push_text(LAST_USER, "Visitor")
    loxone_harness.push(HISTORY_DATE, TAP + 1000)
    await _settle(
        hass,
        lambda: len(auths) >= 2 and len([event for event in states if HISTORY_DATE in event.data]) >= 2,
    )
    assert [event.data[ATTR_USER] for event in auths] == [None, None]
    assert [event.data.get(HISTORY_DATE) for event in states] == [TAP, TAP + 1000]
    assert all(LAST_USER not in event.data for event in states)

    await _save_names(hass, entry, enabled=True)
    states.clear()
    loxone_harness.push_text(LAST_USER, "Visitor")
    loxone_harness.push(HISTORY_DATE, TAP)
    await _settle(
        hass,
        lambda: (
            auths[-1].data.get(ATTR_USER) == "Visitor"
            and any(event.data.get(LAST_USER) == "Visitor" for event in states)
        ),
    )
    assert [event.data[LAST_USER] for event in states if LAST_USER in event.data] == ["Visitor"]
    assert auths[-1].data[ATTR_USER] == "Visitor"


async def test_secured_event_warns_until_unload(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The entry's warning is raised on use and carries no event data."""
    _reader(loxone_harness)
    entry = _entry(loxone_harness, loxone_entry_factory, takeover=True)
    await setup_integration(hass, entry, platforms=[])
    issues = ir.async_get(hass).issues
    key = (DOMAIN, f"legacy_send_secured_{entry.entry_id}")
    payload = {"uuid": VAULT, "value": "arm", "code": TEST_CODE}
    await hass.services.async_call(DOMAIN, "send_secured_command", dict(payload), blocking=True)
    assert key not in issues
    hass.bus.async_fire(LEGACY_EVENT_SEND_SECURED, payload)
    await _settle(
        hass,
        lambda: key in issues and len([sent for sent in loxone_harness.sent if f"/{VAULT}/arm" in sent.command]) == 2,
    )
    assert [sent.secured for sent in loxone_harness.sent if f"/{VAULT}/arm" in sent.command] == [True, True]
    issue = issues[key]
    assert issue.translation_key == "legacy_send_secured"
    assert issue.config_entry_id == entry.entry_id
    assert not issue.data
    assert not issue.translation_placeholders
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert key not in issues


async def test_a_later_minor_bump_keeps_names_off(hass: HomeAssistant) -> None:
    """[P] Only entries from before 1.2 get names: a 1.2 entry without the key stays opted out."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id="504F94000001", version=1, minor_version=2, options={})
    entry.add_to_hass(hass)
    with patch("custom_components.loxone_miniserver._core.CONFIG_ENTRY_MINOR_VERSION", 3):
        await async_migrate_entry(hass, entry)
    assert entry.minor_version == 3
    assert CONF_SHOW_NFC_USER_NAMES not in entry.options
