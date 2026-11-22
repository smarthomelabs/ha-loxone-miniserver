"""The parity scaffold: the frozen identity list against the integration (WP-B.5).

Every record starts pending (WP-B.5); each platform package deletes its
pending lines as it delivers them, and this test then checks the
delivered entity's identity field by field (``tests/parity/checks.py``).
"""

from __future__ import annotations

import dataclasses
import importlib
import importlib.util
import subprocess
import sys
from typing import TYPE_CHECKING, Any

import pytest
from custom_components.loxone_miniserver import switch
from tests.parity import checks
from tests.parity.house import PARITY_OPTIONS, parity_house
from tests.registry import dummy

if TYPE_CHECKING:
    from pathlib import Path

    from homeassistant.core import HomeAssistant
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import SetupIntegration


def _generator() -> Any:
    """The oracle script as a module: it is a script, not an importable package."""
    path = checks.ROOT.parents[1] / "scripts" / "gen_entity_names.py"
    spec = importlib.util.spec_from_file_location("gen_entity_names_under_test", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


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
    switch records as pending in a seeded copy of the lists. WP-B.7 delivered
    the last pending list, so the seed starts from an empty directory: the
    scaffold must not need a pending file to exist in the tree.
    """
    (tmp_path / "pending").mkdir()
    switch_ids = sorted(record["unique_id"] for record in checks.records() if record["domain"] == "switch")
    (tmp_path / "pending" / "switch.txt").write_text("\n".join(switch_ids) + "\n", encoding="utf-8")
    monkeypatch.setattr(checks, "PENDING", tmp_path / "pending")
    monkeypatch.setattr(switch, "SCHEMAS", (dummy.SWITCH_ROW,))
    await _set_up(hass, mock_config_entry, setup_integration)

    problems = checks.entity_problems(hass)

    assert problems == [
        "switch 00000000-0000-0000-0000000000001001 is produced but still pending: remove it from pending/switch.txt"
    ]


def _misspell_rule(module: Any, uid: str, **changes: Any) -> None:
    """Replace one rule of a freshly loaded generator with a misspelt copy of itself.

    Each load has its own ``Rule`` class, so the row is found by its own field
    values and replaced inside the module it came from.
    """
    module.RULES = tuple(
        dataclasses.replace(rule, uid="{state:totall}", **changes)
        if (rule.control_type, rule.uid) == ("Wallbox", uid)
        else rule
        for rule in module.RULES
    )


def test_a_rule_that_names_a_state_the_house_lacks_raises() -> None:
    """The oracle refuses a rule whose state no control advertises; opting out is per row.

    Skipping such a rule silently is how a frozen id goes missing: a misspelt
    state in the rule table would mint no record and say nothing (WP-B.12 review,
    finding 7). A row that really may be absent says so (``optional``) — §2.1
    freezes one register per **advertised** state, so every meter row does.
    """
    frozen_ids = {record["unique_id"] for record in _generator().build(parity_house())}

    strict = _generator()
    _misspell_rule(strict, "{state:pricePerkWh}")
    with pytest.raises(KeyError, match="totall"):
        strict.build(parity_house())

    # The same miss on a row that declares it may be absent is the documented skip:
    # the house still builds, and the row contributes nothing to the frozen list.
    lenient = _generator()
    _misspell_rule(lenient, "{state:pricePerkWh}", optional=True)
    skipped_ids = {record["unique_id"] for record in lenient.build(parity_house())}

    assert skipped_ids < frozen_ids


def test_the_snapshot_is_the_generator_output() -> None:
    """``entity_names.json`` is exactly what ``scripts/gen_entity_names.py`` renders from the spec rules."""
    result = subprocess.run(
        [sys.executable, "scripts/gen_entity_names.py", "--check"], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stdout + result.stderr
