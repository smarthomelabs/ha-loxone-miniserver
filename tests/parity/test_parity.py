"""The parity scaffold: the frozen identity list against the integration (WP-B.5).

WP-B.5 produces no record, so every record is pending; each platform package
deletes its pending lines as it delivers them, and this test then checks the
delivered entity's identity field by field (``tests/parity/checks.py``).
"""

from __future__ import annotations

import subprocess
import sys
from typing import TYPE_CHECKING

import pytest
from custom_components.loxone_miniserver import switch
from tests.parity import checks
from tests.parity.house import PARITY_OPTIONS
from tests.registry import dummy

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import SetupIntegration


async def _set_up(hass: HomeAssistant, entry: MockConfigEntry, setup_integration: SetupIntegration) -> None:
    """The takeover population that sees every frozen shape: circuits and scenes on."""
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, options=PARITY_OPTIONS)
    await setup_integration(hass, entry)


async def test_the_integration_matches_the_frozen_identity_list(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """Every delivered record exists as frozen, every pending one is absent, the lists are consistent."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert checks.file_problems() == []
    assert checks.entity_problems(hass) == []


def test_every_record_is_pending_in_wp_b5() -> None:
    """WP-B.5 ships no production schema: the pending lists hold the whole snapshot."""
    waiting = checks.pending()
    for record in checks.records():
        assert record["unique_id"] in waiting[checks.list_file(record)]


async def test_the_scaffold_catches_a_produced_but_pending_id(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A package that builds an id must also remove it from pending: the dummy switch builds "Hall Light"."""
    monkeypatch.setattr(switch, "SCHEMAS", (dummy.SWITCH_ROW,))
    await _set_up(hass, mock_config_entry, setup_integration)

    problems = checks.entity_problems(hass)

    assert problems == [
        "switch 00000000-0000-0000-0000000000001001 is produced but still pending: remove it from pending/switch.txt"
    ]


def test_the_snapshot_is_the_generator_output() -> None:
    """``entity_names.json`` is exactly what ``scripts/gen_entity_names.py`` renders from the spec rules."""
    result = subprocess.run(
        [sys.executable, "scripts/gen_entity_names.py", "--check"], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stdout + result.stderr
