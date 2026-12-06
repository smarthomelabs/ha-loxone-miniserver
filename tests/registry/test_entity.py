"""The generic entity on the fake Miniserver: unknown, changed-only, availability, locks, attributes (WP-B.5).

Real ``hass``, real service calls, the library's fake; the dummy rows of
``tests/registry/dummy.py`` stand in for the platform packages.
"""

from __future__ import annotations

import dataclasses
import json
from typing import TYPE_CHECKING, Any

import pytest
from aioloxone import ConnectionState
from aioloxone.testing import Fault
from custom_components.loxone_miniserver import unique_ids
from custom_components.loxone_miniserver.const import DOMAIN
from custom_components.loxone_miniserver.entity import LoxoneEntity
from homeassistant.const import (
    EVENT_STATE_CHANGED,
    EVENT_STATE_REPORTED,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    Platform,
)
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from tests.helpers import wait_for_connection, wait_until
from tests.registry.conftest import (
    ATTIC,
    DOWNLIGHT_POSITION,
    GARAGE,
    HALL,
    HALL_ACTIVE,
    HALL_LOCK,
    KITCHEN,
    KITCHEN_CIRCUIT_POSITION,
    MODIFICATIONS,
    registered,
    state_of,
)
from tests.registry.conftest import (
    DOWNLIGHT as DOWNLIGHT_UUID,
)
from tests.registry.dummy import DUMMY_PLATFORMS, DummyReading, DummyReadingDescription, is_on_from

if TYPE_CHECKING:
    from collections.abc import Mapping

    from aioloxone.testing import MiniserverHarness
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import SetupIntegration

pytestmark = pytest.mark.usefixtures("dummy_registry")

# Home Assistant 2026.11 composes a new entity id from area, device and entity name;
# the area pass (``foundation.md`` §1.4) has placed each device before its entities.
SWITCH = "switch.hallway_hall_light"
DOWNLIGHT = "light.living_room_kitchen_downlight"
KITCHEN_CIRCUIT = "light.living_room_kitchen_kitchen"
SPOT = "light.living_room_kitchen_spot_over_the_kitchen"
GARAGE_READING = "binary_sensor.hallway_garage_light_reading"


async def _load(hass: HomeAssistant, entry: MockConfigEntry, setup_integration: SetupIntegration) -> None:
    await setup_integration(hass, entry, platforms=DUMMY_PLATFORMS)


async def test_state_is_unknown_until_the_miniserver_reports_it(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A circuit whose ``position`` was never sent is ``unknown``; the first push sets it (rule 3)."""
    await _load(hass, mock_config_entry, setup_integration)
    assert state_of(hass, DOWNLIGHT).state == STATE_UNKNOWN

    loxone_harness.push(DOWNLIGHT_POSITION, 40.0)
    await wait_until(lambda: state_of(hass, DOWNLIGHT).state == STATE_ON)

    loxone_harness.push(DOWNLIGHT_POSITION, 0.0)
    await wait_until(lambda: state_of(hass, DOWNLIGHT).state == STATE_OFF)


async def test_an_unchanged_value_writes_no_state(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The same value pushed again writes nothing: no ``state_changed`` and no ``state_reported``."""
    await _load(hass, mock_config_entry, setup_integration)
    loxone_harness.push(DOWNLIGHT_POSITION, 40.0)
    await wait_until(lambda: state_of(hass, DOWNLIGHT).state == STATE_ON)
    writes: list[Event] = []

    @callback
    def mine(data: Mapping[str, Any]) -> bool:
        return bool(data["entity_id"] == DOWNLIGHT)

    @callback
    def record(event: Event[Any]) -> None:
        writes.append(event)

    hass.bus.async_listen(EVENT_STATE_CHANGED, record, event_filter=mine)
    hass.bus.async_listen(EVENT_STATE_REPORTED, record, event_filter=mine)

    loxone_harness.push(DOWNLIGHT_POSITION, 40.0)
    loxone_harness.push(KITCHEN_CIRCUIT_POSITION, 10.0)  # a barrier: per-connection order holds
    await wait_until(lambda: state_of(hass, KITCHEN_CIRCUIT).state == STATE_ON)
    await hass.async_block_till_done()

    assert writes == []


async def test_connection_loss_makes_entities_unavailable_until_it_returns(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``Fault.DROP_TCP`` → unavailable; the supervisor's reconnect → available with the re-pushed value."""
    await _load(hass, mock_config_entry, setup_integration)
    session = mock_config_entry.runtime_data.session
    assert state_of(hass, SWITCH).state == STATE_OFF

    loxone_harness.inject(Fault.DROP_TCP)
    await wait_until(lambda: state_of(hass, SWITCH).state == STATE_UNAVAILABLE)
    await wait_for_connection(session, ConnectionState.CONNECTED)
    await wait_until(lambda: state_of(hass, SWITCH).state == STATE_OFF)


async def test_a_control_that_left_the_structure_is_unavailable(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A deploy without "Hall Light": its entity goes unavailable (B.25 removes it later)."""
    await _load(hass, mock_config_entry, setup_integration)
    fake = loxone_harness.fake
    document = fake.config.resolved_structure()
    del document["controls"][HALL]
    document["lastModified"] = "2026-03-03 03:03:03"
    fake.config.structure_text = json.dumps(document)
    fake.set_last_modified("2026-03-03 03:03:03")
    loxone_harness.push(MODIFICATIONS, 1.0)  # the live signal (library transport.md §7.7)

    await wait_until(lambda: state_of(hass, SWITCH).state == STATE_UNAVAILABLE)
    assert state_of(hass, GARAGE_READING).state != STATE_UNAVAILABLE


async def test_a_plain_entry_carries_only_the_lock_attributes(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """Owner decision D-4 (audit M3): the static five left the state; unlocked shows ``locked`` only."""
    await _load(hass, mock_config_entry, setup_integration)

    attributes = state_of(hass, SWITCH).attributes
    for gone in ("uuid", "device_type", "state_uuid", "room", "category"):
        assert gone not in attributes
    assert attributes["locked"] is False
    assert "locked_by" not in attributes
    assert "lock_reason" not in attributes
    assert "platform" not in attributes  # the one legacy attribute not reproduced (B.5-attributes ADR)


async def test_a_taken_over_compat_entry_carries_the_frozen_shared_attributes(
    hass: HomeAssistant,
    legacy_compat_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """A taken-over entry with ``legacy_compat`` on keeps the eight §8 attributes on its states (D-4)."""
    await _load(hass, legacy_compat_entry, setup_integration)

    attributes = state_of(hass, SWITCH).attributes
    assert attributes["uuid"] == HALL
    assert attributes["device_type"] == "Switch"
    assert attributes["state_uuid"] == HALL_ACTIVE
    assert attributes["room"] == "Hallway"
    assert attributes["category"] == "Lighting"
    assert attributes["locked"] is False
    assert "locked_by" not in attributes
    assert "lock_reason" not in attributes


async def test_a_circuit_takes_room_and_category_from_its_controller(
    hass: HomeAssistant,
    legacy_compat_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """A sub-control carries neither field and falls back to its parent (library ``Control.room``)."""
    await _load(hass, legacy_compat_entry, setup_integration)

    attributes = state_of(hass, DOWNLIGHT).attributes
    assert attributes["uuid"] == "00000000-0000-0000-0000000000008001/AI1"
    assert attributes["device_type"] == "Dimmer"
    assert attributes["room"] == "Living Room"
    assert attributes["category"] == "Lighting"


async def test_lock_attributes_and_refused_write(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``jLocked`` 1 → ``locked_by`` visualisation; a write is refused naming the holder, nothing is sent (§5)."""
    await _load(hass, mock_config_entry, setup_integration)

    loxone_harness.push(HALL_LOCK, '{"locked":1,"reason":"x"}')
    await wait_until(lambda: state_of(hass, SWITCH).attributes["locked"] is True)
    attributes = state_of(hass, SWITCH).attributes
    assert attributes["locked_by"] == "visualisation"
    assert attributes["lock_reason"] == "x"
    sent_before = len(loxone_harness.sent)

    with pytest.raises(ServiceValidationError) as raised:
        await hass.services.async_call("switch", "turn_on", {"entity_id": SWITCH}, blocking=True)

    assert raised.value.translation_key == "control_locked_by_visualisation"
    assert raised.value.translation_placeholders == {"reason": "x"}
    assert not [sent for sent in loxone_harness.sent[sent_before:] if HALL in sent.command]

    loxone_harness.push(HALL_LOCK, "")
    await wait_until(lambda: state_of(hass, SWITCH).attributes["locked"] is False)
    assert "locked_by" not in state_of(hass, SWITCH).attributes


async def test_logic_lock_names_logic(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``locked`` 2 is a lock held by logic; the refusal says so in its own sentence (``foundation.md`` §5, F#28)."""
    await _load(hass, mock_config_entry, setup_integration)

    loxone_harness.push(HALL_LOCK, '{"locked":2}')
    await wait_until(lambda: state_of(hass, SWITCH).attributes["locked"] is True)

    assert state_of(hass, SWITCH).attributes["locked_by"] == "logic"
    with pytest.raises(ServiceValidationError) as raised:
        await hass.services.async_call("switch", "turn_on", {"entity_id": SWITCH}, blocking=True)
    assert raised.value.translation_key == "control_locked_by_logic"
    assert raised.value.translation_placeholders == {"reason": "-"}  # no reason given: never an empty quote


async def test_a_read_only_control_gets_no_write_entity(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    entity_registry: er.EntityRegistry,
) -> None:
    """``restrictions`` bit 1: no switch for "Garage Light", but its read-only entity exists (R4 §2.9)."""
    await _load(hass, mock_config_entry, setup_integration)

    assert entity_registry.async_get_entity_id("switch", DOMAIN, GARAGE) is None
    assert entity_registry.async_get_entity_id("binary_sensor", DOMAIN, GARAGE) is not None
    assert entity_registry.async_get_entity_id("switch", DOMAIN, HALL) is not None


async def test_unique_ids_and_names(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    entity_registry: er.EntityRegistry,
) -> None:
    """Main entity: ``name=None`` on its own device; a circuit: its own uuid and stripped name (§2)."""
    await _load(hass, mock_config_entry, setup_integration)

    main = registered(entity_registry, SWITCH)
    assert main.unique_id == HALL
    assert main.has_entity_name is True
    assert main.original_name is None
    circuit = registered(entity_registry, DOWNLIGHT)
    assert circuit.unique_id == "00000000-0000-0000-0000000000008001/AI1"
    assert circuit.original_name == "Downlight"
    assert registered(entity_registry, KITCHEN_CIRCUIT).original_name == "Kitchen"
    assert registered(entity_registry, SPOT).original_name == "Spot over the Kitchen"


async def test_entity_id_change_in_place_keeps_the_subscriptions(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    entity_registry: er.EntityRegistry,
) -> None:
    """2026.11 in-place ``entity_id`` change (``async_entity_id_changed``): values keep arriving."""
    await _load(hass, mock_config_entry, setup_integration)

    entity_registry.async_update_entity(SWITCH, new_entity_id="switch.renamed")
    await hass.async_block_till_done()
    loxone_harness.push(HALL_ACTIVE, 1.0)

    await wait_until(lambda: state_of(hass, "switch.renamed").state == STATE_ON)
    assert hass.states.get(SWITCH) is None  # the old id is gone


async def test_a_late_entity_seeds_from_the_snapshot(
    hass: HomeAssistant,
    legacy_compat_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """An entity added after ``CONNECTED`` (B.25's path) shows the snapshot value without waiting for a push (§3)."""
    await _load(hass, legacy_compat_entry, setup_integration)
    runtime = legacy_compat_entry.runtime_data
    hall = runtime.structure.all_controls[HALL]
    description = DummyReadingDescription(
        key="late",
        name="Late",
        state_keys=("active",),
        unique_id_fn=lambda control: unique_ids.state(control.states["active"]),
        value_fn=is_on_from("active"),
        device_type="digital_sensor",
    )
    assert runtime.session.snapshot() is not None

    runtime.add_entities[Platform.BINARY_SENSOR](
        [DummyReading(legacy_compat_entry, hall, description, device_control=hall)]
    )
    await hass.async_block_till_done()

    state = state_of(hass, "binary_sensor.hallway_hall_light_late")
    assert state.state == STATE_OFF
    assert state.attributes["device_type"] == "digital_sensor"  # foundation.md §9: a platform's frozen label


async def test_an_unplaced_control_on_its_own_address(
    hass: HomeAssistant,
    legacy_compat_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """No room, no category, value on the control address: those three attributes are absent, not empty (§8)."""
    await _load(hass, legacy_compat_entry, setup_integration)

    attributes = state_of(hass, "switch.attic_switch").attributes

    assert attributes["uuid"] == ATTIC
    assert "state_uuid" not in attributes
    assert "room" not in attributes
    assert "category" not in attributes


@pytest.fixture
def callback_spy(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    """Record (entity_id, callback) for every value and structure callback an entity runs."""
    calls: list[tuple[str, str]] = []
    on_value = LoxoneEntity._on_value  # noqa: SLF001 - the callbacks under test
    on_structure = LoxoneEntity._on_structure_changed  # noqa: SLF001

    def spy_value(self: LoxoneEntity, name: str, value: Any) -> None:
        calls.append((self.entity_id, "value"))
        on_value(self, name, value)

    def spy_structure(self: LoxoneEntity, event: Any) -> None:
        calls.append((self.entity_id, "structure"))
        on_structure(self, event)

    monkeypatch.setattr(LoxoneEntity, "_on_value", spy_value)
    monkeypatch.setattr(LoxoneEntity, "_on_structure_changed", spy_structure)
    return calls


async def test_a_removed_entity_releases_its_subscriptions(  # noqa: PLR0913 - fixtures
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    entity_registry: er.EntityRegistry,
    callback_spy: list[tuple[str, str]],
) -> None:
    """Removing one entity while the session stays up stops its value and structure callbacks (B.25's path)."""
    await _load(hass, mock_config_entry, setup_integration)
    entity_registry.async_remove(DOWNLIGHT)
    await hass.async_block_till_done()
    assert hass.states.get(DOWNLIGHT) is None
    callback_spy.clear()

    loxone_harness.push(DOWNLIGHT_POSITION, 40.0)
    loxone_harness.push(KITCHEN_CIRCUIT_POSITION, 10.0)  # a barrier: per-connection order holds
    await wait_until(lambda: state_of(hass, KITCHEN_CIRCUIT).state == STATE_ON)
    _deploy_without(loxone_harness, HALL)
    await wait_until(lambda: state_of(hass, SWITCH).state == STATE_UNAVAILABLE)

    assert (KITCHEN_CIRCUIT, "value") in callback_spy
    assert (KITCHEN_CIRCUIT, "structure") in callback_spy
    assert [call for call in callback_spy if call[0] == DOWNLIGHT] == []


async def test_a_reload_leaves_no_subscription_on_the_old_session(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """After a reload the old session holds no state or structure subscriber of the old entities.

    The library exposes no subscriber count, so this reads its two registries
    (``MiniserverClient._state_subscribers`` / ``_structure_subscribers``).
    """
    await _load(hass, mock_config_entry, setup_integration)
    old = mock_config_entry.runtime_data.session
    assert any(old._state_subscribers.values())  # noqa: SLF001 - no public count
    assert old._structure_subscribers  # noqa: SLF001

    assert await hass.config_entries.async_reload(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert not any(old._state_subscribers.values())  # noqa: SLF001
    assert not old._structure_subscribers  # noqa: SLF001
    assert mock_config_entry.runtime_data.session is not old


def _deploy_without(harness: MiniserverHarness, uuid: str) -> None:
    """Serve a structure without ``uuid`` and announce it (library ``transport.md`` §7.7)."""
    fake = harness.fake
    document = fake.config.resolved_structure()
    del document["controls"][uuid]
    document["lastModified"] = "2026-03-03 03:03:03"
    fake.config.structure_text = json.dumps(document)
    fake.set_last_modified("2026-03-03 03:03:03")
    harness.push(MODIFICATIONS, 1.0)


async def test_late_entities_without_a_snapshot_value_or_a_parent(
    hass: HomeAssistant,
    legacy_compat_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """A stream the snapshot lacks stays unknown; a sub-control whose parent is gone has no room or category."""
    await _load(hass, legacy_compat_entry, setup_integration)
    runtime = legacy_compat_entry.runtime_data
    circuit = runtime.structure.all_controls[DOWNLIGHT_UUID]
    controller = runtime.structure.all_controls[KITCHEN]
    # Still in the structure (same file key), but its parent key names no control.
    orphan = dataclasses.replace(circuit, uuid_action="orphan/AI9", parent="orphan")
    description = DummyReadingDescription(
        key="late",
        name="Late",
        state_keys=("position",),
        unique_id_fn=lambda control: unique_ids.sub_control(control.uuid_action),
        value_fn=is_on_from("position"),
    )
    late = [
        DummyReading(legacy_compat_entry, circuit, description, device_control=controller),
        DummyReading(legacy_compat_entry, orphan, description, device_control=controller),
    ]

    runtime.add_entities[Platform.BINARY_SENSOR](late)
    await hass.async_block_till_done()

    assert late[0].values == {}  # 8011 was never pushed, so the snapshot has no value for it
    assert state_of(hass, late[0].entity_id).state == STATE_UNKNOWN
    orphan_attributes = state_of(hass, late[1].entity_id).attributes
    assert orphan_attributes["uuid"] == "orphan/AI9"  # available: the shared attributes are written
    assert "room" not in orphan_attributes
    assert "category" not in orphan_attributes


async def test_a_platform_cannot_override_a_shared_attribute(
    hass: HomeAssistant,
    legacy_compat_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """``attrs_fn`` adds extras; the shared attributes always win (review M12, compat path: all eight)."""
    await _load(hass, legacy_compat_entry, setup_integration)
    runtime = legacy_compat_entry.runtime_data
    hall = runtime.structure.all_controls[HALL]
    description = DummyReadingDescription(
        key="extras",
        name="Extras",
        state_keys=("active",),
        unique_id_fn=lambda control: unique_ids.state(control.states["active"]),
        attrs_fn=lambda _control, _values: {"uuid": "spoofed", "locked": True, "monitor": "Office"},
    )

    runtime.add_entities[Platform.BINARY_SENSOR](
        [DummyReading(legacy_compat_entry, hall, description, device_control=hall)]
    )
    await hass.async_block_till_done()

    attributes = state_of(hass, "binary_sensor.hallway_hall_light_extras").attributes
    assert attributes["uuid"] == HALL
    assert attributes["locked"] is False
    assert attributes["monitor"] == "Office"
