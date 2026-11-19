"""The link's one visible face: its diagnostic sensor (WP-B.27).

The sensor is what turns "the Miniserver accepted the command" into the only
question that matters — *did the value arrive* (``foundation.md`` §4: ``Code
200`` proves nothing [O]). It ships **disabled** (``ha-quality-scale``: a
diagnostic is off by default), sits on the target control's device, and carries
its identity in ``storage-layout.md`` §3's pre-registered shape. Every test here
enables it the way the owner does — registry, then the entity comes back — and
reads only what the owner can read: state and attributes.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from custom_components.loxone_miniserver.const import DOMAIN
from custom_components.loxone_miniserver.value_links import (
    RESULT_CONFIRMED,
    RESULT_NO_READ_BACK,
    RESULT_UNCONFIRMED,
)
from homeassistant.const import EntityCategory, Platform
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity_registry import RegistryEntryDisabler
from tests.helpers import wait_until
from tests.value_links.conftest import (
    BOOLEAN_SOURCE,
    PUSHBUTTON,
    SLIDER,
    SLIDER_VALUE,
    SOURCE,
    add_boolean_helper,
    add_number_helper,
    link_attributes,
    link_issues,
    link_sensor,
    load_link,
    set_boolean,
    set_value,
    write_actions,
)

if TYPE_CHECKING:
    from aioloxone.testing import MiniserverHarness
    from homeassistant.core import HomeAssistant, State
    from homeassistant.helpers.entity_registry import EntityRegistry
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import SetupIntegration


async def enable_sensor(
    hass: HomeAssistant, entry: MockConfigEntry, registry: EntityRegistry, control_uuid: str, subentry_id: str
) -> str:
    """Enable the link's sensor the way the owner does and let the entry come back with it; return its entity id."""
    registered = link_sensor(registry, control_uuid, subentry_id)
    registry.async_update_entity(registered.entity_id, disabled_by=None)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    return registered.entity_id


async def test_the_link_ships_one_disabled_diagnostic_entity_on_its_target(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    entity_registry: EntityRegistry,
) -> None:
    """Registry shape of a link: ``storage-layout.md`` §3's unique id, on the target control's device, tagged with its
    subentry, diagnostic, and off until the owner wants it.
    """

    await add_number_helper(hass)
    await set_value(hass, SOURCE, 21.37)

    link = await load_link(hass, mock_config_entry, setup_integration, min_interval=0)

    registered = link_sensor(entity_registry, SLIDER, link.subentry_id)
    assert registered.unique_id == f"{SLIDER}-link_{link.subentry_id}"
    assert registered.entity_category is EntityCategory.DIAGNOSTIC
    assert registered.disabled_by is RegistryEntryDisabler.INTEGRATION
    assert registered.config_subentry_id == link.subentry_id
    assert registered.name is None  # named by its translation key alone: the link's title is project text
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, SLIDER), mock_config_entry.entry_id)
    assert device is not None  # the target control's own device, not a device invented for the link
    assert registered.device_id == device.id
    assert hass.states.get(registered.entity_id) is None  # disabled: no state until it is enabled
    assert write_actions(loxone_harness, SLIDER) == ["21.5"]  # and the link sends with or without the reading


async def test_the_enabled_sensor_shows_the_last_value_and_how_it_ended(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    entity_registry: EntityRegistry,
) -> None:
    """The docs' "Did it arrive?": the last value sent, the moment, and what the read-back answered — here confirmed by
    the control's own ``value`` stream.
    """

    await add_number_helper(hass)
    loxone_harness.echo(SLIDER, None, SLIDER_VALUE, None)  # the fake answers a write with the value it just set
    await set_value(hass, SOURCE, 21.37)
    link = await load_link(hass, mock_config_entry, setup_integration, min_interval=0)

    entity_id = await enable_sensor(hass, mock_config_entry, entity_registry, SLIDER, link.subentry_id)

    await wait_until(lambda: shown(hass, entity_id, "21.5"))
    attributes = link_attributes(hass, entity_id)
    assert attributes["result"] == RESULT_CONFIRMED
    assert attributes["unconfirmed_sends"] == 0
    assert attributes["sent_at"] is not None

    await set_value(hass, SOURCE, 25)

    await wait_until(lambda: shown(hass, entity_id, "25"))


async def test_the_sensor_counts_accepted_sends_the_control_never_reports(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    entity_registry: EntityRegistry,
) -> None:
    """Three accepted sends whose read-back never matches read as ``unconfirmed`` — a reading, not a repair issue
    (``docs/decisions/B.27-value-links.md``) — and the next send the control *does* answer clears the record.

    The clearing is per confirmed send, not per wall clock: nothing watches the
    value stream between sends, so a late echo of an old value changes nothing
    here (review LOW), and that is the documented behaviour this test pins.
    """

    await add_number_helper(hass)
    loxone_harness.echo(SLIDER, None, SLIDER_VALUE, 0.0)  # the fake answers every write with a value nobody sent
    await set_value(hass, SOURCE, 1)
    link = await load_link(hass, mock_config_entry, setup_integration, min_interval=0)
    entity_id = await enable_sensor(hass, mock_config_entry, entity_registry, SLIDER, link.subentry_id)

    for value in (2, 3):
        await set_value(hass, SOURCE, value)
        await wait_until(lambda: counted(hass, entity_id) == value)  # noqa: B023 - the row's own count
    assert link_attributes(hass, entity_id)["result"] == RESULT_UNCONFIRMED
    assert link_issues(hass) == []  # deliberately no repair issue: a consuming program looks exactly like this

    await set_value(hass, SOURCE, 0)  # the echo's standing answer is 0.0: this send it matches

    await wait_until(lambda: link_attributes(hass, entity_id)["result"] == RESULT_CONFIRMED)
    assert link_attributes(hass, entity_id)["unconfirmed_sends"] == 0  # the confirmed send starts the record over


async def test_a_pulse_shows_no_read_back_and_no_counter(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    entity_registry: EntityRegistry,
) -> None:
    """``button.md`` §3: the press echo is momentary, so a pulse is never checked — the reading says so instead of
    lying.
    """

    await add_boolean_helper(hass)
    link = await load_link(
        hass, mock_config_entry, setup_integration, source=BOOLEAN_SOURCE, target=PUSHBUTTON, min_interval=0
    )
    entity_id = await enable_sensor(hass, mock_config_entry, entity_registry, PUSHBUTTON, link.subentry_id)

    await set_boolean(hass, BOOLEAN_SOURCE, on=True)

    await wait_until(lambda: shown(hass, entity_id, "pulse"))
    attributes = link_attributes(hass, entity_id)
    assert attributes["result"] == RESULT_NO_READ_BACK
    assert attributes["unconfirmed_sends"] == 0


async def test_removing_the_link_removes_its_sensor_and_stops_the_sending(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    entity_registry: EntityRegistry,
) -> None:
    """A removed link must stop sending — the watcher reload is for correctness — and Home Assistant removes the entity
    tagged with the subentry.
    """

    loxone_harness.echo(SLIDER, None, SLIDER_VALUE, None)  # fast read-backs, as in test_the_enabled_sensor...
    await add_number_helper(hass)
    await set_value(hass, SOURCE, 21.37)
    link = await load_link(hass, mock_config_entry, setup_integration, min_interval=0)
    entity_id = await enable_sensor(hass, mock_config_entry, entity_registry, SLIDER, link.subentry_id)
    await wait_until(lambda: shown(hass, entity_id, "21.5"))
    assert "21.5" in write_actions(loxone_harness, SLIDER)  # the delivery sentinel for the window below

    stored = hass.config_entries.async_get_entry(mock_config_entry.entry_id)
    assert stored is not None
    assert hass.config_entries.async_remove_subentry(stored, link.subentry_id)
    await wait_until(
        lambda: (
            entity_registry.async_get_entity_id(Platform.SENSOR, DOMAIN, f"{SLIDER}-link_{link.subentry_id}") is None
        )
    )

    writes_before = len(write_actions(loxone_harness, SLIDER))
    await set_value(hass, SOURCE, 30)

    # Absence is only shown with a window: the registry wait above is already
    # satisfied by async_remove_subentry itself, and a live link reaches the
    # socket within milliseconds — nothing here after half a second means the
    # removed link's listener is really gone (review: the bare block kept this
    # test green with the reload deleted).
    with pytest.raises(TimeoutError):
        await wait_until(lambda: len(write_actions(loxone_harness, SLIDER)) != writes_before, within=0.5)


# ------------------------------------------------------------------ assertions


def shown(hass: HomeAssistant, entity_id: str, value: str) -> bool:
    """Whether the entity currently reports ``value``."""
    state: State | None = hass.states.get(entity_id)
    return state is not None and state.state == value


def counted(hass: HomeAssistant, entity_id: str) -> int:
    """The sensor's ``unconfirmed_sends``; 0 while the entity has no state yet."""
    state = hass.states.get(entity_id)
    return 0 if state is None else state.attributes.get("unconfirmed_sends", 0)
