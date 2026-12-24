"""Types the spec consumes elsewhere are **known**, never "unsupported" (WP-B.26 review 1).

``docs/spec/entities/climate.md`` intro: "**Daytimer sub-controls create no
entity.** A room controller's schedule blocks (``IRCV2Daytimer``, and the legacy
``IRCDaytimer``) are parsed as the schedule data the presets describe — never as
entities of their own … A standalone daytimer block contributes no entity in 1.0
either." So no control of a daytimer type — sub-control or standalone — may ever
grow a ``-unsupported`` sensor or appear as unsupported on the generated page.

Real ``hass``, the library's fake Miniserver: the fixture house plus the WP-B.9
room-controller overlay, whose Bath controller carries an ``IRCV2Daytimer``
sub-control. Registry mechanism: a row that applies and ``exclude``s — the
supported-but-never-built marker ``energy.py`` already uses for
``EnergyManager``/``EnergyFlowMonitor``. Whether the owner wants a standalone
``Daytimer`` visible is an open owner question (WP-B.26 report); behaviour here
is the spec sentence and nothing more.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
from aioloxone.structure import parse_structure
from custom_components.loxone_miniserver.registry import type_unsupported_controls
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from tests.conftest import FakeConfigFactory, Loxapp3With, SetupIntegration, initial_states

if TYPE_CHECKING:
    from aioloxone.testing import FakeMiniserverConfig
    from pytest_homeassistant.common import MockConfigEntry

P: Final = "00000000-0000-0000-"
BATH: Final = P + "000000000000e901"
BATH_SCHEDULE: Final = P + "000000000000e912"

DAYTIMER_TYPES: Final = ("Daytimer", "IRCDaytimer", "IRCV2Daytimer", "PoolDaytimer")


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The fixture house plus the WP-B.9 room-controller overlay, on the sensor platform.

    The overlay carries inline (non-uuid) mask strings inside one AC's ``states``;
    the value table cannot hold those, so only uuid-keyed states are served here
    (``tests/platforms/test_climate.py`` drops the same entry, and no climate
    platform is loaded in this test either).
    """
    document = loxapp3_with("B.9")
    states = {uuid: value for uuid, value in initial_states(document).items() if len(uuid.replace("-", "")) == 32}
    return loxone_fake_config_factory(document, states=states)


async def test_the_room_controllers_daytimer_grows_no_unsupported_sensor(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """B.9's Bath controller keeps its schedule out of the entity registry (climate.md intro)."""
    await setup_integration(hass, mock_config_entry, platforms=[Platform.SENSOR])

    ids = {
        item.unique_id
        for item in er.async_entries_for_config_entry(er.async_get(hass), mock_config_entry.entry_id)
        if item.unique_id
    }
    assert not [uid for uid in ids if uid.endswith("-unsupported")], f"daytimer sensors appeared: {sorted(ids)}"
    assert BATH_SCHEDULE not in {uid.removesuffix("-unsupported") for uid in ids}


@pytest.mark.usefixtures("loaded_platform_schemas")
def test_the_daytimer_types_are_known_to_the_registry() -> None:
    """Every daytimer block, sub-control or standalone, is supported and builds nothing."""
    child = {"name": "Schedule", "type": "IRCV2Daytimer", "uuidAction": BATH_SCHEDULE, "states": {}, "details": {}}
    document = {
        "controls": {
            BATH: {
                "name": "Bath Climate",
                "type": "IRoomControllerV2",
                "uuidAction": BATH,
                "states": {},
                "details": {},
                "subControls": {BATH_SCHEDULE: child},
            },
            **{
                f"{P}000000000000d{index:03d}": {
                    "name": f"Standalone {control_type}",
                    "type": control_type,
                    "uuidAction": f"{P}000000000000d{index:03d}",
                    "states": {},
                    "details": {},
                }
                for index, control_type in enumerate(DAYTIMER_TYPES, start=1)
            },
        }
    }
    parsed = parse_structure(json.dumps(document).encode())

    assert [control.type for control in type_unsupported_controls(parsed)] == []


def test_the_page_does_not_list_daytimer_types_as_unsupported() -> None:
    """The generated page: the daytimers left the Unsupported table (nothing to request)."""
    page = (Path(__file__).resolve().parents[2] / "docs" / "supported-controls.md").read_text(encoding="utf-8")
    unsupported_section = page.split("## Unsupported", 1)[1].split("\n## ", 1)[0]
    for control_type in DAYTIMER_TYPES:
        assert f"| `{control_type}` |" not in unsupported_section, control_type
