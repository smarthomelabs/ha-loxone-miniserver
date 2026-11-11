"""Control devices, riding circuits, the area rule and name stripping (WP-B.5, ``foundation.md`` §1.2/§1.4/§2).

Owner decision I-D1 (ruled 2026-11-05): a lighting-controller circuit has no
device of its own - its entity rides the controller's device, which is named
after the controller. No device carries ``suggested_area``; the area comes only
from the §1.4 pass, which remembers what it applied.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import pytest
from custom_components.loxone_miniserver.const import CONF_CREATE_AREAS, DOMAIN, MANUFACTURER
from custom_components.loxone_miniserver.devices import (
    area_store_key,
    contact_device_info,
    control_device_info,
)
from custom_components.loxone_miniserver.entity import strip_device_prefix
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import UNDEFINED
from tests.registry.conftest import (
    DIMMER,
    DOWNLIGHT,
    HALL,
    HALLWAY,
    KITCHEN,
    KITCHEN_CIRCUIT,
    LIVING_ROOM,
    SPOT,
    registered,
)
from tests.registry.dummy import DUMMY_PLATFORMS, DummyLight


@dataclass(frozen=True)
class Contact:
    """A window-monitor contact as B.13 will hand it over (``devices.NamedPart``)."""

    uuid: str
    name: str


if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import SetupIntegration

pytestmark = pytest.mark.usefixtures("dummy_registry")


def _device(hass: HomeAssistant, entry: MockConfigEntry, uuid: str) -> dr.DeviceEntry:
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, uuid), entry.entry_id)
    assert device is not None, uuid
    return device


async def test_a_control_device_links_to_the_hub(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """One device per control: its uuidAction, its own name, its type as model, Loxone, via the hub."""
    await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)
    runtime = mock_config_entry.runtime_data

    device = _device(hass, mock_config_entry, HALL)

    assert device.identifiers == {(DOMAIN, HALL)}
    assert device.name == "Hall Light"
    assert device.model == "Switch"
    assert device.manufacturer == MANUFACTURER
    assert device.via_device_id == runtime.hub_device_id
    assert device.config_entry_id == mock_config_entry.entry_id
    assert device.serial_number is None
    assert device.connections == set()


async def test_a_circuit_rides_the_controller_device(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    entity_registry: er.EntityRegistry,
) -> None:
    """I-D1: every circuit's entity sits on the controller's device; no device exists for a circuit."""
    await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)
    registry = dr.async_get(hass)
    controller = _device(hass, mock_config_entry, KITCHEN)

    for uid in (DOWNLIGHT, KITCHEN_CIRCUIT, SPOT):
        entity_id = entity_registry.async_get_entity_id("light", DOMAIN, uid)
        assert entity_id is not None
        assert registered(entity_registry, entity_id).device_id == controller.id
        assert registry.async_get_device_by_identifier((DOMAIN, uid), mock_config_entry.entry_id) is None
    assert controller.name == "Kitchen"
    assert controller.model == "LightControllerV2"
    assert controller.via_device_id == mock_config_entry.runtime_data.hub_device_id
    assert registry.async_get_child_device_by_identifier((DOMAIN, DOWNLIGHT), mock_config_entry.entry_id) is None
    entry_devices = dr.async_entries_for_config_entry(registry, mock_config_entry.entry_id)
    assert sorted(device.name or "" for device in entry_devices) == [
        "Attic Switch",
        "Garage Light",
        "Hall Light",
        "House Status",  # the fixture house's sensors (WP-B.11) ride devices of their own
        "Kitchen",
        "Living Room Dimmer",
        "Outdoor Temperature",
        "Test Miniserver",
        "Vault Switch",
    ]


async def test_a_riding_entity_names_its_device_by_identifier_only(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """The entity's ``DeviceInfo`` sets the identifier and nothing else: every other field ``is UNDEFINED``."""
    await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)
    lights = hass.data["light"].entities
    circuit = next(entity for entity in lights if isinstance(entity, DummyLight) and entity.unique_id == DOWNLIGHT)

    info = circuit.device_info
    assert isinstance(info, DeviceInfo)
    assert info.identifiers == {(DOMAIN, KITCHEN)}
    assert info.name is UNDEFINED
    assert info.model is UNDEFINED
    assert info.manufacturer is UNDEFINED
    assert info.via_device_id is UNDEFINED
    assert info.suggested_area is UNDEFINED
    assert info.as_dict() == {"identifiers": {(DOMAIN, KITCHEN)}}


async def test_device_infos_set_no_suggested_area(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """``foundation.md`` §1.2: ``suggested_area`` is never used, so the ``create_areas`` option is not bypassed."""
    await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)
    runtime = mock_config_entry.runtime_data
    controls = runtime.structure.all_controls

    info = control_device_info(controls[KITCHEN], runtime)

    assert info.suggested_area is UNDEFINED
    assert info.serial_number is UNDEFINED
    assert info.connections is UNDEFINED
    assert info.via_device_id == runtime.hub_device_id


async def test_a_contact_gets_its_own_device_unless_it_is_a_control(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """``binary_sensor.md`` §4: one device per contact, keyed and named by it; a control's uuid uses that device."""
    await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)
    runtime = mock_config_entry.runtime_data
    monitor = runtime.structure.all_controls[HALL]  # any control stands in as the reporting monitor here

    own = contact_device_info(Contact("00000000-0000-0000-00000000000000c1", "Office Window"), runtime, monitor=monitor)
    shared = contact_device_info(Contact(DIMMER, "Dimmer as contact"), runtime, monitor=monitor)

    assert own.identifiers == {(DOMAIN, "00000000-0000-0000-00000000000000c1")}
    assert own.name == "Office Window"
    assert own.model == "Switch"
    assert own.via_device_id == runtime.hub_device_id
    assert own.suggested_area is UNDEFINED
    assert shared.identifiers == {(DOMAIN, DIMMER)}
    assert shared.name == "Living Room Dimmer"


async def test_the_area_pass_places_devices_and_remembers_it(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    area_registry: ar.AreaRegistry,
) -> None:
    """§1.4: a device without an area gets its room's area (created: the option defaults on), recorded."""
    await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)
    living = area_registry.async_get_area_by_name(LIVING_ROOM)
    hallway = area_registry.async_get_area_by_name(HALLWAY)
    assert living is not None
    assert hallway is not None

    kitchen = _device(hass, mock_config_entry, KITCHEN)
    hall = _device(hass, mock_config_entry, HALL)
    assert kitchen.area_id == living.id
    assert hall.area_id == hallway.id
    hub = dr.async_get(hass).async_get(mock_config_entry.runtime_data.hub_device_id)
    assert hub is not None
    assert hub.area_id is None
    record = await Store[dict[str, dict[str, str]]](hass, 1, area_store_key(mock_config_entry.entry_id)).async_load()
    assert record is not None
    assert record["applied"][kitchen.id] == living.id
    assert record["applied"][hall.id] == hallway.id


async def test_no_area_is_created_when_the_option_is_off(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    area_registry: ar.AreaRegistry,
) -> None:
    """``areas`` off: a missing area is not created; an existing area of the room's name is still applied."""
    hallway = area_registry.async_create(HALLWAY)
    mock_config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(mock_config_entry, options={CONF_CREATE_AREAS: False})

    await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)

    assert area_registry.async_get_area_by_name(LIVING_ROOM) is None
    assert _device(hass, mock_config_entry, KITCHEN).area_id is None
    assert _device(hass, mock_config_entry, HALL).area_id == hallway.id


async def test_an_owner_placed_device_is_never_moved_back(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    area_registry: ar.AreaRegistry,
) -> None:
    """§1.4: an area the integration did not apply is the owner's; a reload leaves it alone."""
    await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)
    garden = area_registry.async_create("Garden")
    hall = _device(hass, mock_config_entry, HALL)
    dr.async_get(hass).async_update_device(hall.id, area_id=garden.id)

    await hass.config_entries.async_reload(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert _device(hass, mock_config_entry, HALL).area_id == garden.id


async def test_a_machine_placed_device_follows_its_room(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    area_registry: ar.AreaRegistry,
) -> None:
    """§1.4: the registry still holds what was last applied → the room is the truth again."""
    await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)
    old = area_registry.async_create("Old Room")
    hall = _device(hass, mock_config_entry, HALL)
    dr.async_get(hass).async_update_device(hall.id, area_id=old.id)
    store = Store[dict[str, dict[str, str]]](hass, 1, area_store_key(mock_config_entry.entry_id))
    await store.async_save({"applied": {hall.id: old.id}})

    await hass.config_entries.async_reload(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    hallway = area_registry.async_get_area_by_name(HALLWAY)
    assert hallway is not None
    assert _device(hass, mock_config_entry, HALL).area_id == hallway.id


async def test_removing_the_entry_drops_the_area_record(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """The record is entry-scoped: removing the entry deletes it."""
    await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)
    store = Store[dict[str, dict[str, str]]](hass, 1, area_store_key(mock_config_entry.entry_id))
    assert await store.async_load() is not None

    await hass.config_entries.async_remove(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert await store.async_load() is None


@pytest.mark.parametrize(
    ("name", "device", "expected"),
    [
        pytest.param("Kitchen Downlight", "Kitchen", "Downlight", id="starts-with-the-device-name"),
        pytest.param("Kitchen", "Kitchen", "Kitchen", id="only-the-device-name"),
        pytest.param("Spot over the Kitchen", "Kitchen", "Spot over the Kitchen", id="merely-contains-it"),
        pytest.param("Kitchenette Spot", "Kitchen", "Kitchenette Spot", id="not-a-whole-word"),
        pytest.param("Kitchen   Spot", "Kitchen", "Spot", id="extra-whitespace"),
        pytest.param("Spot", "", "Spot", id="no-device-name"),
    ],
)
def test_strip_device_prefix(name: str, device: str, expected: str) -> None:
    """``foundation.md`` §2: a leading device name is stripped; an equal or merely containing name is kept."""
    assert strip_device_prefix(name, device) == expected


@pytest.mark.parametrize("create", [True, False], ids=["on", "off"])
async def test_the_options_flow_switches_area_creation(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    area_registry: ar.AreaRegistry,
    create: bool,  # noqa: FBT001 - the parameter column
) -> None:
    """B.4's real options flow writes ``create_areas``; the reload's area pass obeys it (review M15)."""
    await setup_integration(hass, mock_config_entry, platforms=DUMMY_PLATFORMS)
    living = area_registry.async_get_area_by_name(LIVING_ROOM)
    assert living is not None
    area_registry.async_delete(living.id)  # the kitchen device has no area again

    menu = await hass.config_entries.options.async_init(mock_config_entry.entry_id)
    form = await hass.config_entries.options.async_configure(menu["flow_id"], {"next_step_id": "areas"})
    await hass.config_entries.options.async_configure(form["flow_id"], {CONF_CREATE_AREAS: create})
    await hass.async_block_till_done()  # OptionsFlowWithReload reloads the entry

    assert mock_config_entry.options[CONF_CREATE_AREAS] is create
    assert (area_registry.async_get_area_by_name(LIVING_ROOM) is not None) is create
    assert (_device(hass, mock_config_entry, KITCHEN).area_id is not None) is create
