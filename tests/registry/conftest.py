"""Fixtures for the WP-B.5 registry, entity, command and device suites.

The fake serves the fixture house plus ``tests/fixtures/controls/B.5.json``: a
``jLocked`` state on "Hall Light", a lighting controller "Kitchen" with three
circuits, a read-only switch "Garage Light" (``restrictions`` bit 1), a secured
"Vault Switch" and an "Attic Switch" with no room or category whose value
arrives on its own control address. The
dummy rows of :mod:`tests.registry.dummy` stand in for the platform packages.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from tests.registry import dummy

if TYPE_CHECKING:
    from aioloxone.testing import FakeMiniserverConfig
    from homeassistant.core import HomeAssistant, State
    from homeassistant.helpers.entity_registry import EntityRegistry, RegistryEntry
    from tests.conftest import FakeConfigFactory, Loxapp3With

P: Final = "00000000-0000-0000-"
HALL: Final = P + "0000000000001001"
HALL_ACTIVE: Final = P + "0000000000001002"
HALL_LOCK: Final = P + "0000000000001009"
DIMMER: Final = P + "0000000000002001"
KITCHEN: Final = P + "0000000000008001"
DOWNLIGHT: Final = KITCHEN + "/AI1"
DOWNLIGHT_POSITION: Final = P + "0000000000008011"
KITCHEN_CIRCUIT: Final = KITCHEN + "/AI2"
KITCHEN_CIRCUIT_POSITION: Final = P + "0000000000008021"
SPOT: Final = KITCHEN + "/AI3"
GARAGE: Final = P + "0000000000009001"
#: ``isSecured``: written through ``secured_command`` with the visualisation password.
VAULT: Final = P + "0000000000009101"
#: No room, no category, and its value arrives on the control address itself.
ATTIC: Final = P + "0000000000009201"
LIVING_ROOM: Final = "Living Room"
HALLWAY: Final = "Hallway"
MODIFICATIONS: Final = P + "0000000000000303"


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The fixture house plus the WP-B.5 overlay."""
    return loxone_fake_config_factory(loxapp3_with("B.5"))


@pytest.fixture
def dummy_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    """Register the dummy rows for this test (``tests/registry/dummy.py``)."""
    dummy.install(monkeypatch)


def state_of(hass: HomeAssistant, entity_id: str) -> State:
    """The entity's current state; it must exist."""
    state = hass.states.get(entity_id)
    assert state is not None, entity_id
    return state


def registered(entity_registry: EntityRegistry, entity_id: str) -> RegistryEntry:
    """The entity's registry entry; it must exist."""
    entry = entity_registry.async_get(entity_id)
    assert entry is not None, entity_id
    return entry
