"""Changed parts ride their parent's device (WP-B.25, owner decision I-D1).

This module serves the house **with the B.5 overlay** so a ``LightControllerV2``
with circuits exists: a renamed circuit is a diff member whose device is the
controller's — the pass must not rename the controller after the circuit, and a
renamed control that builds no entity (no row, no device) must simply be
skipped.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest
from custom_components.loxone_miniserver.const import DOMAIN
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from tests.dynamic.conftest import require_device, settle, state_of

if TYPE_CHECKING:
    from aioloxone.testing import FakeMiniserverConfig
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import FakeConfigFactory, Loxapp3With
    from tests.dynamic.conftest import Deployer

P = "00000000-0000-0000-"
KITCHEN = P + "0000000000008001"
CIRCUIT = KITCHEN + "/AI1"
#: "House Status" in the fixture house: no dummy row plans it, so it has no device.
HOUSE_STATUS = P + "0000000000006001"

pytestmark = pytest.mark.usefixtures("dummy_registry")


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The house plus the B.5 overlay: the lighting controller and its circuits."""
    return loxone_fake_config_factory(loxapp3_with("B.5"))


async def test_a_changed_circuit_does_not_rename_the_controller_and_a_deviceless_control_is_skipped(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
    entity_registry: er.EntityRegistry,
) -> None:
    """I-D1 and the device-less control: the name pass names owning devices only."""
    kitchen = require_device(hass, loaded, KITCHEN)
    circuit_id = entity_registry.async_get_entity_id("light", DOMAIN, CIRCUIT)
    assert circuit_id is not None
    assert state_of(hass, circuit_id).attributes["friendly_name"] == "Kitchen Downlight"
    assert device_for_none(hass, loaded, HOUSE_STATUS)

    def rename(doc: dict[str, Any]) -> None:
        doc["controls"][KITCHEN]["subControls"][CIRCUIT]["name"] = "Renamed Circuit"
        doc["controls"][HOUSE_STATUS]["name"] = "Renamed Status"

    deploy.deploy(rename)
    await settle(hass, loaded)

    after = dr.async_get(hass).async_get(kitchen.id)
    assert after is not None
    assert after.name == "Kitchen"  # the controller is named by the controller, never by a circuit
    assert device_for_none(hass, loaded, HOUSE_STATUS)  # still no device for a control with no entity


async def test_a_renamed_controller_renames_the_riding_entities_prefix_away(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
    entity_registry: er.EntityRegistry,
) -> None:
    """§2 again live: a circuit keeps its raw name; the device-prefix stripping follows the new device name."""
    kitchen = require_device(hass, loaded, KITCHEN)
    circuit_id = entity_registry.async_get_entity_id("light", DOMAIN, CIRCUIT)
    assert circuit_id is not None

    def rename(doc: dict[str, Any]) -> None:
        doc["controls"][KITCHEN]["name"] = "Cook Room"

    deploy.deploy(rename)
    await settle(hass, loaded)

    after = dr.async_get(hass).async_get(kitchen.id)
    assert after is not None
    assert after.name == "Cook Room"
    # "Kitchen Downlight" no longer starts with the device name: nothing is stripped any more
    assert state_of(hass, circuit_id).attributes["friendly_name"] == "Cook Room Kitchen Downlight"


def device_for_none(hass: HomeAssistant, entry: MockConfigEntry, uuid: str) -> bool:
    """True when no device carries ``(loxone_miniserver, uuid)``."""
    return dr.async_get(hass).async_get_device_by_identifier((DOMAIN, uuid), entry.entry_id) is None
