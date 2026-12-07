#!/usr/bin/env python3
"""Per-module coverage gate for the integration (WP-B.2, quality scale R7 §5.1).

The rule ``test-coverage`` is "above 95 % for EVERY module", not the average
and not rounded ("a rounded 95 % can be 94.7 %"); core additionally keeps
``config_flow.py`` and ``diagnostics.py`` at 100 % through Codecov. This
script reads the ``coverage.json`` that ``uv run pytest`` writes (the
``--cov-report=json`` addopt) and applies the gate:

* every module with statements must sit strictly above 95.0 % — but this
  fails only once the quality-scale rule ``test-coverage`` is ``done``
  (WP-B.30 flips it). Until then the table prints and the exit code stays 0:
  the gate lands before the code does, and a WP cannot flip the rule without
  the numbers already holding.
* the 100 % files (below) are enforced as soon as the file exists in the
  report and the rule that owns it is ``done``.
* an empty report (no integration file at all) always fails: in CI that means
  the suite never imported the package — a red gate, not a green one.

Usage::

    uv run pytest                                  # writes coverage.json
    uv run python scripts/check_coverage.py        # the gate (CI coverage job)
    uv run python scripts/check_coverage.py --report   # table only, never fails
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

if TYPE_CHECKING:
    from collections.abc import Sequence

DEFAULT_COVERAGE_FILE = "coverage.json"
DEFAULT_RULES_FILE = "custom_components/loxone_miniserver/quality_scale.yaml"
DEFAULT_MIN_PERCENT = 95.0
FULL_PERCENT = 100.0
PACKAGE_PART = "custom_components/loxone_miniserver/"

#: Files core's Codecov keeps at 100 % and the quality-scale rule that turns
#: each bar on. The flow files ride on ``config-flow-test-coverage`` (WP-B.4
#: writes the flows and their tests); ``diagnostics.py`` on ``diagnostics``
#: (WP-B.29). A file is only enforced once it exists in the report. Since
#: WP-P.20 the custom overlay replaces ``config_flow.py`` and
#: ``options_flow.py`` and the core-bound flows are shipped as
#: ``_core/<name>`` (``scripts/build_custom.py``): both halves keep the bar.
FULL_COVERAGE_FILES: tuple[tuple[str, str], ...] = (
    ("config_flow.py", "config-flow-test-coverage"),
    ("options_flow.py", "config-flow-test-coverage"),
    ("subentry_flow.py", "config-flow-test-coverage"),
    ("_core/config_flow.py", "config-flow-test-coverage"),
    ("_core/options_flow.py", "config-flow-test-coverage"),
    ("compat/takeover/flow.py", "config-flow-test-coverage"),
    ("diagnostics.py", "diagnostics"),
)


class CoverageFileError(ValueError):
    """The coverage JSON cannot be read or has the wrong shape."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ModuleCoverage:
    """One row of the gate: a package module and its coverage summary."""

    path: str
    percent: float
    covered_lines: int
    num_statements: int


def read_modules(coverage_file: Path) -> list[ModuleCoverage]:
    """Return one :class:`ModuleCoverage` per package file in the coverage JSON.

    Raises :class:`CoverageFileError` when the file is unreadable or not a
    coverage JSON report.
    """
    try:
        data: dict[str, Any] = json.loads(coverage_file.read_text(encoding="utf-8"))
    except OSError as exc:
        message = f"cannot read {coverage_file}: {exc}"
        raise CoverageFileError(message) from exc
    except json.JSONDecodeError as exc:
        message = f"{coverage_file} is not valid JSON: {exc}"
        raise CoverageFileError(message) from exc
    files = data.get("files")
    if not isinstance(files, dict):
        message = f"{coverage_file} has no 'files' map; is it a coverage JSON report?"
        raise CoverageFileError(message)
    modules: list[ModuleCoverage] = []
    for raw_path, info in files.items():
        path = str(raw_path).replace("\\", "/")
        if PACKAGE_PART not in path:
            continue
        summary: dict[str, Any] = info.get("summary", {}) if isinstance(info, dict) else {}
        modules.append(
            ModuleCoverage(
                path=path[path.index(PACKAGE_PART) :],
                percent=float(summary.get("percent_covered", 0.0)),
                covered_lines=int(summary.get("covered_lines", 0)),
                num_statements=int(summary.get("num_statements", 0)),
            )
        )
    return sorted(modules, key=lambda module: module.path)


def done_rules(rules_file: Path) -> frozenset[str]:
    """Rules marked ``done`` in quality_scale.yaml (todo/exempt are not gates yet)."""
    raw: Any = yaml.safe_load(rules_file.read_text(encoding="utf-8"))
    rules: Any = raw.get("rules", {}) if isinstance(raw, dict) else {}
    done = set()
    for rule, value in rules.items():
        status = value if isinstance(value, str) else (value or {}).get("status", "")
        if status == "done":
            done.add(str(rule))
    return frozenset(done)


def _matches(path: str, name: str) -> bool:
    """Whether *path* ends with the path segments of *name* (no suffix collisions)."""
    needle = name.split("/")
    parts = path.split("/")
    return parts[-len(needle) :] == needle


def gate(modules: Sequence[ModuleCoverage], *, minimum: float, statuses: frozenset[str]) -> list[str]:
    """Problem lines; empty when the gate holds. ``[]`` also means "nothing enforced yet"."""
    if not modules:
        return ["no module under custom_components/loxone_miniserver in the report"]
    problems: list[str] = []
    module_gate_on = "test-coverage" in statuses
    for module in modules:
        if module.num_statements == 0:
            continue
        owner = next((rule for name, rule in FULL_COVERAGE_FILES if _matches(module.path, name)), None)
        if owner is not None and owner in statuses:
            if module.percent < FULL_PERCENT:
                problems.append(f"{module.percent:6.2f} %  {module.path}  (needs 100 %, rule {owner})")
            continue
        if module_gate_on and module.percent <= minimum:
            problems.append(
                f"{module.percent:6.2f} %  {module.path}  "
                f"({module.covered_lines}/{module.num_statements} lines, needs above {minimum:g} %)"
            )
    return problems


def format_table(modules: Sequence[ModuleCoverage]) -> str:
    """One aligned row per module."""
    rows = [f"{'percent':>8}  {'covered':>9}  path"]
    rows += [
        f"{module.percent:8.2f}  {module.covered_lines:>5}/{module.num_statements:<3}  {module.path}"
        for module in modules
    ]
    return "\n".join(rows)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the gate; 0 on pass (or while the gate is gated off), 1 on violations."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1] if __doc__ else None)
    parser.add_argument("coverage_file", nargs="?", default=DEFAULT_COVERAGE_FILE, type=Path)
    parser.add_argument(
        "--rules", default=DEFAULT_RULES_FILE, type=Path, help="quality_scale.yaml to read statuses from"
    )
    parser.add_argument("--min", default=DEFAULT_MIN_PERCENT, type=float, dest="minimum")
    parser.add_argument("--report", action="store_true", help="print the table only, never fail")
    args = parser.parse_args(argv)

    try:
        modules = read_modules(args.coverage_file)
    except CoverageFileError as exc:
        print(f"coverage gate: {exc}", file=sys.stderr)
        return 1
    print(format_table(modules))
    if args.report:
        return 0
    statuses = done_rules(args.rules)
    problems = gate(modules, minimum=args.minimum, statuses=statuses)
    if "test-coverage" not in statuses:
        print("per-module gate: gated off (quality_scale rule test-coverage is not done; WP-B.30 flips it)")
    for path, rule in FULL_COVERAGE_FILES:
        state = "enforced" if rule in statuses else f"todo ({rule})"
        print(f"100 % file {path}: {state}")
    if problems:
        print("Coverage gate FAILED:")
        print("\n".join(problems))
        return 1
    print(f"Coverage gate passed for {len(modules)} modules.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
