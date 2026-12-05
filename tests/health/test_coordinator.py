"""The health pass is Home Assistant's own coordinator (audit M6, WP-P.2).

``appropriate-polling`` permits exactly one poller; the honest shape for a
periodic read in Home Assistant is ``DataUpdateCoordinator``, and the private
entity-component lookups (``DATA_INSTANCES``, the cover ``DATA_COMPONENT``)
are replaced by registries the entities keep on their own runtime.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import TYPE_CHECKING

from custom_components.loxone_miniserver import coordinator
from custom_components.loxone_miniserver.coordinator import LoxoneHealthCoordinator, LoxoneHealthSensor
from custom_components.loxone_miniserver.health import HEALTH_POLL_INTERVAL
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator
from tests.helpers import wait_until

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import SetupIntegration

#: Every module of the package, keyed by file name (the source-level assertions).
_PACKAGE = "custom_components/loxone_miniserver"


async def test_the_health_pass_is_the_one_coordinator(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """``runtime.health`` is a ``DataUpdateCoordinator`` with the one interval (D20).

    Non-vacuous before M6: the object was a hand-rolled ``HealthMonitor`` —
    not a coordinator and without ``update_interval``.
    """
    await setup_integration(hass, mock_config_entry)
    await wait_until(lambda: mock_config_entry.runtime_data.health is not None)
    health = mock_config_entry.runtime_data.health
    assert isinstance(health, DataUpdateCoordinator)
    assert isinstance(health, LoxoneHealthCoordinator)
    assert health.update_interval == HEALTH_POLL_INTERVAL
    assert health.config_entry is mock_config_entry
    # the pass ran: the data the coordinator hands its listeners is the state
    assert health.data is health.state


def test_the_health_sensor_is_a_coordinator_entity() -> None:
    """``LoxoneHealthSensor`` follows the coordinator, not a pushed monitor."""
    assert issubclass(LoxoneHealthSensor, CoordinatorEntity)
    assert coordinator.LoxoneHealthSensor.__module__ == "custom_components.loxone_miniserver.coordinator"


def test_the_package_reads_no_private_entity_component_instances() -> None:
    """No ``entity_component`` / cover ``DATA_COMPONENT`` lookups anywhere (audit M6).

    The registries live on ``runtime.message_center_sensors`` and
    ``runtime.covers``; a re-introduced private lookup fails here even if
    every behavioural test still passes with the component present.
    """

    offenders: list[str] = []
    for path in sorted(Path(_PACKAGE).rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            text = ast.unparse(node)
            if isinstance(node, (ast.Import, ast.ImportFrom)) and "entity_component" in text:
                offenders.append(f"{path}: imports entity_component")
            elif isinstance(node, ast.Attribute) and node.attr in {"DATA_INSTANCES", "DATA_COMPONENT"}:
                offenders.append(f"{path}: reads {node.attr}")
            elif isinstance(node, ast.ImportFrom) and "cover.const" in (node.module or ""):
                offenders.append(f"{path}: imports from {node.module}")
    assert not offenders
