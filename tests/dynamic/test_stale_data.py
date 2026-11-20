"""Presence is the whole file, compared case-insensitively (WP-B.25, ``foundation.md`` §1.3).

This module overrides ``loxone_fake_config``: the dimmer's ``details.contact``
carries the uuid of a device that is no control of the project — the "counts as
data, is not stale" rule of §1.3 in the shape a window-monitor contact list
really takes. A registry row keyed on that uuid therefore survives the sweep.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from tests.dynamic.conftest import DIMMER, add_orphan, device_for
from tests.registry import dummy

if TYPE_CHECKING:
    from aioloxone.testing import FakeMiniserverConfig
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import FakeConfigFactory, Loxapp3With, SetupIntegration

P = "00000000-0000-0000-"
CONTACT = P + "000000000000f001"
#: The upper-case spelling of :data:`CONTACT` — the other half of the same rule.
CONTACT_UPPER = P + "000000000000F001"
ABSENT = P + "000000000000f002"

pytestmark = pytest.mark.usefixtures("dummy_registry")


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The house with a dimmer whose details reference :data:`CONTACT` — data, not a control."""
    return loxone_fake_config_factory(loxapp3_with({DIMMER: {"details": {"contact": CONTACT}}}))


async def test_a_uuid_present_as_data_is_not_stale(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    entity_registry: er.EntityRegistry,
) -> None:
    """§1.3: the file is searched whole — a uuid that appears only as data keeps its registry rows."""
    add_orphan(hass, mock_config_entry, CONTACT)
    add_orphan(hass, mock_config_entry, ABSENT)  # the control case: the same shape, nowhere in the file

    await setup_integration(hass, mock_config_entry, platforms=dummy.DUMMY_PLATFORMS)

    assert device_for(hass, mock_config_entry, CONTACT) is not None
    assert entity_registry.async_get_entity_id(Platform.SWITCH, DOMAIN, CONTACT) is not None
    assert device_for(hass, mock_config_entry, ABSENT) is None  # and the sweep still runs at all
    assert entity_registry.async_get_entity_id(Platform.SWITCH, DOMAIN, ABSENT) is None


async def test_case_differences_do_not_make_objects_stale(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    entity_registry: er.EntityRegistry,
) -> None:
    """§1.3: the registry may spell the id in upper case while the file spells it lower — same token."""
    add_orphan(hass, mock_config_entry, CONTACT_UPPER)  # the file carries the lower-case CONTACT

    await setup_integration(hass, mock_config_entry, platforms=dummy.DUMMY_PLATFORMS)

    assert device_for(hass, mock_config_entry, CONTACT_UPPER) is not None
    assert entity_registry.async_get_entity_id(Platform.SWITCH, DOMAIN, CONTACT_UPPER) is not None
