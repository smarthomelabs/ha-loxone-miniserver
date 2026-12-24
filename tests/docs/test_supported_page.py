"""The generated supported-controls page tracks the registry (WP-B.26).

The page is the user-facing answer to "is my block supported", so it must not
drift from the code: it is generated from ``registry.all_schemas()`` crossed
with the library's ``CONTROL_TYPES``, and a hand-edit or a forgotten
regeneration fails here the same way ``gen_supported.py --check`` fails in CI.
The script is not an importable package; load it by path like
``tests/test_gen_entity_names.py`` does.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from types import ModuleType

    from custom_components.loxone_miniserver.registry import ControlSchema

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_generator() -> ModuleType:
    path = REPO_ROOT / "scripts" / "gen_supported.py"
    spec = importlib.util.spec_from_file_location("gen_supported", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["gen_supported"] = module
    spec.loader.exec_module(module)
    return module


generator = _load_generator()


def _table_rows(page: str, section: str) -> list[str]:
    """The data rows of one ``##`` table of the page, as markdown lines (up to the next heading)."""
    body = page.split(f"## {section}", 1)[1].split("\n## ", 1)[0]
    return [line for line in body.splitlines() if line.startswith("| `")]


def test_the_committed_page_is_the_current_tree_rendered() -> None:
    """No hand edits, no stale page: exactly what ``gen_supported.py --check`` demands."""
    assert generator.PAGE.read_text(encoding="utf-8") == generator.render()


def test_every_registry_type_lands_on_exactly_one_side_of_the_page() -> None:
    """Every library type appears once; registry rows for unregistered types get their own table.

    The three sets — supported table, unsupported table, alias table — partition
    the page's rows: a type on both sides or on neither means the generator and
    the registry disagree.
    """
    from aioloxone.controls import CONTROL_TYPES

    page = generator.render()
    supported = [line.split("`")[1] for line in _table_rows(page, "Supported")]
    unsupported = [line.split("`")[1] for line in _table_rows(page, "Unsupported")]
    aliases_section = "Rows for types the library does not"
    aliased = [line.split("`")[1] for line in _table_rows(page, aliases_section)] if aliases_section in page else []

    assert set(supported) | set(unsupported) | set(aliased) == set(CONTROL_TYPES) | {
        type_str for row in generator.load_schemas() for type_str in row.control_types
    }, "page rows and library/registry types disagree"
    assert not (set(supported) & set(unsupported)), "a type on both sides of the page"
    assert sorted(supported + unsupported) == sorted(CONTROL_TYPES)
    for control_type in supported:
        assert control_type in CONTROL_TYPES, f"supported table lists unregistered {control_type}"


def test_a_registry_row_moves_its_type_from_unsupported_to_supported() -> None:
    """The page follows the registry: remove a type's rows and it reappears as unsupported.

    Non-vacuity fuel in the other direction too: a hand-added row for a type the
    generator does not produce fails the committed-page test above, which is the
    card's ``a hand-edited page fails a test`` requirement.
    """
    from aioloxone.controls import CONTROL_TYPES

    rows = generator.load_schemas()
    listed: dict[str, int] = {}
    for row in rows:
        for type_str in row.control_types:
            listed[type_str] = listed.get(type_str, 0) + 1
    # a type only one row lists: dropping that row must move it whole to Unsupported
    probe = next(type_str for type_str, count in sorted(listed.items()) if count == 1 and type_str in CONTROL_TYPES)
    stripped = [row for row in rows if probe not in row.control_types]
    page = generator.render_page(stripped, version="0.0.0")
    unsupported = [line.split("`")[1] for line in _table_rows(page, "Unsupported")]
    supported = [line.split("`")[1] for line in _table_rows(page, "Supported")]
    assert probe in unsupported
    assert probe not in supported


def test_the_check_command_fails_on_a_tampered_page(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Review 7: the generator's own ``--check`` — the committed page passes, one added word fails.

    The old test only compared two different strings (a tautology, review round 2);
    this exercises the check branch the way CI calls it, and the committed-page test
    above stays the guard that a stale page must pass through ``--check``.
    """
    committed = generator.PAGE.read_text(encoding="utf-8")
    tampered = committed.replace("\n## Unsupported", "\n## Unsupported (hand edit)\n", 1)
    assert tampered != committed, "the tamper did not change anything: the proof would be vacuous"

    copy = tmp_path / "supported-controls.md"
    monkeypatch.setattr(generator, "PAGE", copy)
    monkeypatch.setattr(generator, "ROOT", tmp_path)  # the check prints PAGE relative to ROOT
    monkeypatch.setattr(sys, "argv", ["gen_supported.py", "--check"])
    copy.write_text(committed, encoding="utf-8")
    assert generator.main() == 0, capsys.readouterr().out
    copy.write_text(tampered, encoding="utf-8")
    assert generator.main() == 1


def test_types_whose_rows_build_nothing_say_so_instead_of_main_entity() -> None:
    """Review 5: ``nothing_built`` rows render "(none in 1.0)", never "(main entity)".

    EnergyManager and EnergyFlowMonitor have registry rows that exclude by design
    (``energy.py``), and the daytimer family is spec-consumed schedule data
    (``climate.py``, ``climate.md`` intro) — the page must not claim entities for
    them, and the headline must not count them among the types that build.
    """
    page = generator.render()
    for control_type in (
        "EnergyManager",
        "EnergyFlowMonitor",
        "Daytimer",
        "IRCDaytimer",
        "IRCV2Daytimer",
        "PoolDaytimer",
    ):
        row = next(line for line in _table_rows(page, "Supported") if line.startswith(f"| `{control_type}` |"))
        assert "(none in 1.0)" in row, row
        assert "(main entity)" not in row, row


def test_the_headline_counts_are_recounted_from_the_registry() -> None:
    """The intro's build/none/unsupported counts are what the rows say, not what they used to be."""
    from aioloxone.controls import CONTROL_TYPES
    from custom_components.loxone_miniserver.registry import nothing_built

    by_type: dict[str, list[ControlSchema]] = {}
    for row in generator.load_schemas():
        for type_str in row.control_types:
            by_type.setdefault(type_str, []).append(row)
    known = [type_str for type_str in CONTROL_TYPES if type_str in by_type]
    building = [type_str for type_str in known if any(row.exclude is not nothing_built for row in by_type[type_str])]
    unsupported = [type_str for type_str in CONTROL_TYPES if type_str not in by_type]

    page = generator.render()
    headline = f"of the **{len(CONTROL_TYPES)}** library control types, **{len(building)}** build"
    assert headline in page
    assert f"**{len(known) - len(building)}**" in page
    assert f"**{len(unsupported)}**" in page


def test_the_page_carries_the_cards_evidence_column() -> None:
    """Card deliverable: "since version, evidence (D/O/I) and open live checks"."""
    header = (
        "| Loxone type | Home Assistant platforms | Entities | Since | Evidence (D/O/I) | Open live checks | Notes |"
    )
    page = generator.render()
    assert page.count(header) >= 2  # the Supported and Unsupported tables agree on the shape
