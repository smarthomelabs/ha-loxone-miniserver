"""The parity scaffold: the frozen identity list against the integration (WP-B.5, WP-B.30).

Every record is delivered or a declared exception; the pending phase the
scaffold shipped with was retired at the release gate, and attribute claims
(unit, class, state class, precision) are the contract's job now
(``tests/parity/test_entity_contract.py``).
"""

from __future__ import annotations

import dataclasses
import importlib.util
import subprocess
import sys
from typing import TYPE_CHECKING, Any

import pytest
from tests.parity import checks
from tests.parity.house import PARITY_OPTIONS, parity_house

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


async def _set_up(hass: HomeAssistant, entry: MockConfigEntry, setup_integration: SetupIntegration) -> None:
    """The takeover population that sees every frozen shape: circuits and scenes on."""
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, options=PARITY_OPTIONS)
    await setup_integration(hass, entry)


async def test_the_integration_matches_the_frozen_identity_list(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """Every delivered record exists as frozen, none of the excused ones exists, the lists are consistent."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert checks.file_problems() == []
    assert checks.entity_problems(hass) == []


def test_no_record_is_pending_anymore() -> None:
    """The release gate retired the pending phase: no list file and no directory may exist.

    WP-B.5 shipped every record pending; each platform package deleted its own
    file as it delivered, the last one going with WP-B.7. A pending file that
    reappears means an id was parked instead of delivered or declared.
    """
    assert checks.PENDING.is_dir() is False
    assert list(checks.ROOT.glob("pending*")) == []


def test_a_revived_pending_list_is_a_problem(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The guard is real: point it at a seeded pending directory and it reports it."""
    (tmp_path / "pending").mkdir()
    (tmp_path / "pending" / "switch.txt").write_text("00000000-0000-0000-0000000000001001\n", encoding="utf-8")
    monkeypatch.setattr(checks, "PENDING", tmp_path / "pending")

    assert checks.file_problems() == [
        "pending/switch.txt exists: the pending phase was retired at the release gate, delete it"
    ]


def test_an_invented_named_exception_is_a_problem(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The named-exception allowlist is real: a fourth dot-styled entry is reported, never accepted.

    Card Goal 1 allows exactly three names; review M3 found the old regex
    accepting any ``<domain>.<name>`` an author invented.
    """
    (tmp_path / "sensor.yaml").write_text(
        "sensor.invented_exception:\n  reason: r\n  evidence: e\n  owner: o\n  decision: d\n", encoding="utf-8"
    )
    monkeypatch.setattr(checks, "DECLARED", tmp_path)

    assert len(checks.NAMED_EXCEPTIONS) == 3  # the three the card names, and only those
    assert checks.file_problems() == [
        "declared_exceptions/sensor.yaml sensor.invented_exception is not one of the card's named exceptions "
        f"({', '.join(sorted(checks.NAMED_EXCEPTIONS))})"
    ]


def test_the_removals_list_only_removes_frozen_records_and_states_its_fields(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """not_continued.yaml guards its entries exactly as an exception file does (Q2's mechanism)."""
    bogus = "00000000-0000-0000-000000000000ffff"
    (tmp_path / "not_continued.yaml").write_text(
        f'"{bogus}":\n  reason: r\n  evidence: e\n  owner: o\n',  # not a record, and no decision
        encoding="utf-8",
    )
    monkeypatch.setattr(checks, "NOT_CONTINUED", tmp_path / "not_continued.yaml")

    assert checks.file_problems() == [
        f"not_continued.yaml names {bogus}, which is not a frozen record",
        f"not_continued.yaml {bogus} lacks ['decision']",
    ]


async def test_a_removal_that_is_still_produced_is_a_problem(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """The removals list is enforced on the registry: a delivered id listed as removed is reported."""
    await _set_up(hass, mock_config_entry, setup_integration)
    delivered = "00000000-0000-0000-000000000000a402"  # the comfort-temperature sensor, built by the house
    seed = tmp_path / "not_continued.yaml"
    seed.write_text(f'"{delivered}":\n  reason: r\n  evidence: e\n  owner: o\n  decision: d\n', encoding="utf-8")
    monkeypatch.setattr(checks, "NOT_CONTINUED", seed)

    problems = checks.entity_problems(hass)  # the seed also un-excuses the twelve real removals: expected noise
    assert [p for p in problems if delivered in p] == [f"sensor {delivered} is not continued but is produced"]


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
