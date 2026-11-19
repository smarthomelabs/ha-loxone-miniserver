"""The selective-import options step: two pages, counts, save and reload (WP-B.26).

Real ``hass``, the library's fake Miniserver (the same fixture house plus the
``B.26`` overlay): the menu gains the ``import`` step, page one lists rooms and
types with their preview counts, page two the single controls of what page one
left in, saving stores exactly the ``excluded`` key (D18: nothing stored when
nothing is excluded) and the reloading flow takes the exclusions effect.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

import pytest
from custom_components.loxone_miniserver.const import CONF_EXCLUDED, DOMAIN
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry
from tests.config_flow.conftest import marker, submit_options
from tests.conftest import FakeConfigFactory, Loxapp3With, SetupIntegration

if TYPE_CHECKING:
    from aioloxone.testing import FakeMiniserverConfig

P: Final = "00000000-0000-0000-"
SAUNA: Final = P + "000000000000d801"
MACHINE: Final = P + "000000000000d811"
HALL_LIGHT: Final = P + "0000000000001001"
LIVING_ROOM: Final = P + "0000000000000101"
HALLWAY: Final = P + "0000000000000102"
DIMMER: Final = P + "0000000000002001"


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The fixture house plus the WP-B.26 overlay."""
    return loxone_fake_config_factory(loxapp3_with("B.26"))


async def _open_import(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, Any]:
    """Menu to page one."""
    menu = dict(await hass.config_entries.options.async_init(entry.entry_id))
    assert menu["type"] is FlowResultType.MENU
    assert menu["menu_options"] == ["entities", "areas", "import"]
    return dict(await submit_options(hass, str(menu["flow_id"]), {"next_step_id": "import"}))


async def test_the_import_pages_offer_rooms_types_and_controls_with_counts(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """Page one counts, page two restricted to what page one leaves in."""
    await setup_integration(hass, mock_config_entry, platforms=[Platform.LIGHT, Platform.SWITCH, Platform.SENSOR])

    page_one = await _open_import(hass, mock_config_entry)
    assert page_one["step_id"] == "import"
    assert page_one["description_placeholders"]["total"] == "8"  # the overlay's three plus the house's five visualised
    assert page_one["description_placeholders"]["imported"] == "8"  # D18: nothing excluded by default
    rooms_field = marker(page_one, "rooms")
    labels = {
        option["value"]: option["label"] for option in page_one["data_schema"].schema[rooms_field].config["options"]
    }
    # Hall Light, Front Door Contact, Hallway Button (2 entities) and the overlay's Time Machine.
    assert labels[HALLWAY] == "Hallway — 4 controls, 5 entities", labels
    assert labels[P + "0000000000000101"] == "Living Room — 4 controls, 4 entities", labels
    type_labels = {
        option["value"] for option in page_one["data_schema"].schema[marker(page_one, "types")].config["options"]
    }
    assert {"Sauna", "MyFutureType", "Switch"} <= type_labels

    page_two = dict(await submit_options(hass, page_one["flow_id"], {"rooms": [HALLWAY], "types": []}))
    assert page_two["step_id"] == "import_controls"
    offered = {
        option["value"] for option in page_two["data_schema"].schema[marker(page_two, "controls")].config["options"]
    }
    assert SAUNA in offered  # Living Room stays
    assert MACHINE not in offered  # excluded with its Hallway
    assert HALL_LIGHT not in offered
    assert DIMMER in offered

    result = dict(await submit_options(hass, page_two["flow_id"], {"controls": [SAUNA]}))
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert mock_config_entry.options[CONF_EXCLUDED] == {"rooms": [HALLWAY], "types": [], "controls": [SAUNA]}
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    assert registry.async_get_entity_id("sensor", DOMAIN, f"{SAUNA}-unsupported") is None
    assert registry.async_get_entity_id("sensor", DOMAIN, f"{MACHINE}-unsupported") is None
    assert registry.async_get_entity_id("switch", DOMAIN, HALL_LIGHT) is None
    assert registry.async_get_entity_id("sensor", DOMAIN, f"{DIMMER}-unsupported") is None  # never existed
    assert registry.async_get_entity_id("light", DOMAIN, DIMMER) is not None  # Living Room control stays


async def test_clearing_the_selection_stores_nothing(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """Submitting all-empty lists removes the key: the stored default is the key being absent."""
    await setup_integration(hass, mock_config_entry, platforms=[Platform.SENSOR])
    hass.config_entries.async_update_entry(
        mock_config_entry, options={CONF_EXCLUDED: {"rooms": [HALLWAY], "types": [], "controls": []}}
    )
    await hass.config_entries.async_reload(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    page_one = await _open_import(hass, mock_config_entry)
    default_rooms = marker(page_one, "rooms").default()
    assert default_rooms == [HALLWAY]  # the form shows the stored exclusion as selected
    page_two = dict(await submit_options(hass, page_one["flow_id"], {"rooms": [], "types": []}))
    result = dict(await submit_options(hass, page_two["flow_id"], {"controls": []}))
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert CONF_EXCLUDED not in mock_config_entry.options
    await hass.async_block_till_done()
    assert er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"{MACHINE}-unsupported") is not None


async def test_the_step_survives_an_entry_that_is_not_loaded(hass: HomeAssistant) -> None:
    """No structure to offer, no harm: the lists are empty and saving keeps what was stored."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id="504F94000001", data={}, options={})
    entry.add_to_hass(hass)
    assert entry.state is not ConfigEntryState.LOADED

    page_one = await _open_import(hass, entry)
    assert page_one["description_placeholders"]["total"] == "0"
    page_two = dict(await submit_options(hass, page_one["flow_id"], {"rooms": [], "types": []}))
    result = dict(await submit_options(hass, page_two["flow_id"], {"controls": []}))
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert CONF_EXCLUDED not in entry.options


async def test_a_stored_control_survives_its_room_being_excluded_above_it(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """Review 2(a): a stored control the new page-1 room exclusion hides is neither rejected nor lost."""
    await setup_integration(hass, mock_config_entry, platforms=[Platform.LIGHT, Platform.SWITCH, Platform.SENSOR])
    hass.config_entries.async_update_entry(
        mock_config_entry, options={CONF_EXCLUDED: {"rooms": [], "types": [], "controls": [SAUNA]}}
    )
    await hass.config_entries.async_reload(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    page_one = await _open_import(hass, mock_config_entry)
    page_two = dict(await submit_options(hass, page_one["flow_id"], {"rooms": [LIVING_ROOM], "types": []}))
    offered = {
        option["value"] for option in page_two["data_schema"].schema[marker(page_two, "controls")].config["options"]
    }
    assert SAUNA not in offered  # its room is now excluded, so page two cannot offer it
    # page two as shown (default empty, nothing checked) submits cleanly and keeps the stored control
    assert marker(page_two, "controls").default() == []
    result = dict(await submit_options(hass, page_two["flow_id"], {"controls": []}))
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert mock_config_entry.options[CONF_EXCLUDED]["controls"] == [SAUNA]
    assert mock_config_entry.options[CONF_EXCLUDED]["rooms"] == [LIVING_ROOM]


async def test_stored_rooms_are_kept_when_the_entry_is_not_loaded(hass: HomeAssistant) -> None:
    """Review 2(b): not loaded — the step opens, offers nothing, and a stored room is neither rejected nor lost."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="504F94000001",
        data={},
        options={CONF_EXCLUDED: {"rooms": [HALLWAY], "types": ["Sauna"], "controls": [SAUNA]}},
    )
    entry.add_to_hass(hass)
    assert entry.state is not ConfigEntryState.LOADED

    page_one = await _open_import(hass, entry)
    assert marker(page_one, "rooms").default() == []  # nothing is offered, so nothing is pre-ticked
    assert marker(page_one, "types").default() == []
    page_two = dict(await submit_options(hass, page_one["flow_id"], {"rooms": [], "types": []}))
    result = dict(await submit_options(hass, page_two["flow_id"], {"controls": []}))
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_EXCLUDED] == {"rooms": [HALLWAY], "types": ["Sauna"], "controls": [SAUNA]}


async def test_stored_choices_that_left_the_structure_survive_submitting_as_shown(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """Review 2(c): a stored room/type/control no longer in the structure stays stored and never rejects."""
    gone_room = P + "0000000000000199"
    gone_control = P + "000000000000d999"
    await setup_integration(hass, mock_config_entry, platforms=[Platform.SENSOR])
    hass.config_entries.async_update_entry(
        mock_config_entry,
        options={CONF_EXCLUDED: {"rooms": [gone_room], "types": ["GoneType"], "controls": [gone_control]}},
    )
    await hass.config_entries.async_reload(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    page_one = await _open_import(hass, mock_config_entry)
    assert marker(page_one, "rooms").default() == []  # the gone room is not offered, so not defaulted
    page_two = dict(await submit_options(hass, page_one["flow_id"], {"rooms": [], "types": []}))
    result = dict(await submit_options(hass, page_two["flow_id"], {"controls": []}))
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert mock_config_entry.options[CONF_EXCLUDED] == {
        "rooms": [gone_room],
        "types": ["GoneType"],
        "controls": [gone_control],
    }
