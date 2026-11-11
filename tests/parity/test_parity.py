"""The parity scaffold: the frozen identity list against the integration (WP-B.5).

Every record starts pending (WP-B.5); each platform package deletes its
pending lines as it delivers them, and this test then checks the
delivered entity's identity field by field (``tests/parity/checks.py``).
"""

from __future__ import annotations

import importlib
import shutil
import subprocess
import sys
from typing import TYPE_CHECKING

import pytest
from custom_components.loxone_miniserver import switch
from tests.parity import checks
from tests.parity.house import PARITY_OPTIONS
from tests.registry import dummy

if TYPE_CHECKING:
    from pathlib import Path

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


def test_a_platform_without_schemas_has_every_record_pending() -> None:
    """A platform module with no production row yet (``SCHEMAS`` empty) still lists all its records as pending.

    WP-B.5 shipped no schema, so this held for the whole snapshot; each platform
    package removes its own file once it builds the ids (WP-B.6: ``light``).
    """
    waiting = checks.pending()
    for record in checks.records():
        module = importlib.import_module(f"custom_components.loxone_miniserver.{record['domain']}")
        if not module.SCHEMAS:
            assert record["unique_id"] in waiting[checks.list_file(record)]


async def test_the_scaffold_catches_a_produced_but_pending_id(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A package that builds an id must also remove it from pending: the dummy switch builds "Hall Light".

    WP-B.14 delivered every switch record and deleted ``pending/switch.txt``; the
    dummy row replaces the production switch rows, so the test restores the
    switch records as pending in a copy of the lists.
    """
    shutil.copytree(checks.PENDING, tmp_path / "pending")
    switch_ids = sorted(record["unique_id"] for record in checks.records() if record["domain"] == "switch")
    (tmp_path / "pending" / "switch.txt").write_text("\n".join(switch_ids) + "\n", encoding="utf-8")
    monkeypatch.setattr(checks, "PENDING", tmp_path / "pending")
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
