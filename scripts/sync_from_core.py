#!/usr/bin/env python3
"""Pull files that are merged in Home Assistant core back into this repository (WP-P.21).

Core plan section 1.1: once a pull request is merged, core ``dev`` is the source
of its files, because core reviewers and other contributors edit them there.
A row of ``docs/core/export-map.yaml`` with ``merged: true`` marks that point.

For each verbatim file of a merged row (``integration/loxone_miniserver/<f>``
and the row's tests under ``tests_source``) the script compares three versions:
the repository file, the core file, and the *base* - the repository file's
sha256 recorded in ``docs/core/core-sync.json`` when it last matched core.

* repository == core: in sync.
* repository == base, core differs: core moved on; the update is shown, and
  written with ``--apply`` (the base moves to the new content).
* repository != base: a local edit of a merged file. Refused, with or without
  ``--apply``: the edit goes to core first (or is reverted), never the other way.
* no base recorded: refused. ``--init-base`` records the current repository
  files as the base once, when the pull request merges; the owner checks
  first that they are what was exported. ``--init-base`` never moves a base
  that is already recorded: a file whose content still equals its base keeps
  it, and a file edited since its base is refused with the diff that a later
  ``--apply`` would discard (core's version against the local edit). Only
  ``--init-base --force-base`` replaces such a base, and names each file.

The generated files (``manifest.json``, ``strings.json``, ``icons.json``,
``quality_scale.yaml``) have no verbatim source here, and neither has a file the
exporter rewrites for a partial file set: ``const.py``'s two registration tuples
(``registrations`` in the map), a module with a scheduled member, and a module
with a ``# feature:`` marker (``export_core.scheduled_files``). Their diff
against what ``export_core.py`` would write for the highest merged row is shown
and never written: reconcile the source (``integration/``, ``strings/``, the
export map) by hand.

Dry run by default: prints what it would do and the unified diffs. Exit 0 when
nothing is refused, 1 when a file is refused or missing in core, 2 on usage.
After ``--apply``, rebuild the custom tree: ``scripts/build_custom.py``.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import importlib.util
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from types import ModuleType

REPO_ROOT = Path(__file__).resolve().parents[1]
STATE_FILE = Path("docs") / "core" / "core-sync.json"


def _load_exporter() -> ModuleType:
    path = Path(__file__).resolve().with_name("export_core.py")
    spec = importlib.util.spec_from_file_location("export_core", path)
    if spec is None or spec.loader is None:  # pragma: no cover - the file sits next to this one
        raise ImportError(path)
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("export_core", module)
    spec.loader.exec_module(module)
    return module


export_core = _load_exporter()


@dataclass(frozen=True, slots=True)
class Pair:
    """One merged file: where it lives here and in core."""

    repo: Path
    core: Path
    key: str


@dataclass(slots=True)
class Outcome:
    """What the run decided for one file."""

    key: str
    action: str
    diff: str = ""


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def unified_diff(old: bytes, new: bytes, old_name: str, new_name: str) -> str:
    """Unified diff of two file contents; binary files get a one-line note."""
    try:
        a, b = old.decode().splitlines(keepends=True), new.decode().splitlines(keepends=True)
    except UnicodeDecodeError:
        return f"binary files {old_name} and {new_name} differ\n"
    return "".join(difflib.unified_diff(a, b, old_name, new_name))


def read_state(repo_root: Path) -> dict[str, str]:
    """Recorded base hashes, keyed by repository path."""
    path = repo_root / STATE_FILE
    if not path.is_file():
        return {}
    data = json.loads(path.read_text("utf-8"))
    return dict(data.get("files", {}))


def write_state(repo_root: Path, state: dict[str, str]) -> None:
    """Persist the base hashes, sorted, one per line."""
    path = repo_root / STATE_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"files": dict(sorted(state.items()))}, indent=2) + "\n", "utf-8")


def merged_pairs(
    repo_root: Path, core: Path, map_path: Path, *, skip: frozenset[str] = frozenset()
) -> tuple[list[Pair], int | None]:
    """Verbatim files of merged rows, and the highest merged PR number; ``skip`` are the exporter's own files."""
    export_map = export_core.load_map(repo_root / map_path)
    merged = [row for _, row in sorted(export_map.prs.items()) if row.merged]
    domain = export_map.domain
    pairs: list[Pair] = []
    for row in merged:
        for name in row.files:
            if name in skip:
                continue
            repo = repo_root / export_core.CORE_TREE / domain / name
            pairs.append(
                Pair(
                    repo, core / "homeassistant" / "components" / domain / name, repo.relative_to(repo_root).as_posix()
                )
            )
        for name in row.tests:
            repo = repo_root / export_map.tests_source / name
            pairs.append(
                Pair(repo, core / "tests" / "components" / domain / name, repo.relative_to(repo_root).as_posix())
            )
    return pairs, (merged[-1].number if merged else None)


def sync(  # noqa: C901 - the three-way decision table of the module docstring, one branch per row
    repo_root: Path,
    core: Path,
    *,
    map_path: Path,
    apply: bool = False,
    init_base: bool = False,
    force_base: bool = False,
) -> list[Outcome]:
    """Compare every merged file with core and decide; writes only with ``apply`` or ``init_base``."""
    export_core.check_core_checkout(core)
    export_map = export_core.load_map(repo_root / map_path)
    cut = frozenset(export_core.scheduled_files(repo_root, export_map))
    pairs, last_merged = merged_pairs(repo_root, core, map_path, skip=cut)
    state = read_state(repo_root)
    outcomes: list[Outcome] = []
    for pair in pairs:
        if not pair.core.is_file():
            outcomes.append(Outcome(pair.key, "refused: missing in core (merged row, but core has no such file)"))
            continue
        if not pair.repo.is_file():
            outcomes.append(Outcome(pair.key, "refused: missing in this repository"))
            continue
        here, there = pair.repo.read_bytes(), pair.core.read_bytes()
        if init_base:
            outcomes.append(_init_base(pair, here, there, state, force=force_base))
            continue
        diff = unified_diff(here, there, f"a/{pair.key}", f"b/core/{pair.key}")
        base = state.get(pair.key)
        if here == there:
            state.setdefault(pair.key, _sha(here))
            outcomes.append(Outcome(pair.key, "in sync"))
        elif base is None:
            outcomes.append(Outcome(pair.key, "refused: no base recorded (run --init-base once the PR merges)", diff))
        elif _sha(here) != base:
            outcomes.append(
                Outcome(pair.key, "refused: local edit of a merged file (send it to core first, or revert it)", diff)
            )
        elif apply:
            pair.repo.write_bytes(there)
            state[pair.key] = _sha(there)
            outcomes.append(Outcome(pair.key, "updated from core", diff))
        else:
            outcomes.append(Outcome(pair.key, "would update from core", diff))
    if last_merged is not None and not init_base:
        outcomes += _generated(repo_root, core, map_path, last_merged, export_map=export_map, cut=cut)
    if apply or init_base:
        write_state(repo_root, state)
    return outcomes


def _init_base(pair: Pair, here: bytes, there: bytes, state: dict[str, str], *, force: bool) -> Outcome:
    """Record a base only where none exists; never move one over a local edit unless forced."""
    base, current = state.get(pair.key), _sha(here)
    if base is None:
        state[pair.key] = current
        return Outcome(pair.key, "base recorded")
    if base == current:
        return Outcome(pair.key, "base kept (unchanged)")
    if force:
        state[pair.key] = current
        return Outcome(pair.key, "base replaced (--force-base)")
    lost = unified_diff(there, here, f"a/core/{pair.key}", f"b/{pair.key}")
    return Outcome(
        pair.key,
        f"refused: base kept, {pair.key} has a local edit since its base; recording it as the base would let"
        " --apply replace it with core's version, losing the lines marked + below"
        " (send the edit to core first, or --force-base to re-base on purpose)",
        lost,
    )


def _generated(
    repo_root: Path, core: Path, map_path: Path, pr: int, *, export_map: Any, cut: frozenset[str]
) -> list[Outcome]:
    """Diff of each generated and each cut file: core against what the exporter writes for ``pr`` today."""
    try:
        export = export_core.build_export(repo_root, pr, map_path=map_path)
    except export_core.ExportError as err:
        return [Outcome("generated files", f"not compared: export of PR {pr} fails ({err.problems[0]})")]
    domain = export_map.domain
    merged = {name for row in export_map.prs.values() if row.merged for name in row.files}
    outcomes = []
    for name in [
        *(f"generated {one}" for one in export_core.GENERATED),
        *(f"cut {one}" for one in sorted(cut & merged)),
    ]:
        written = name.removeprefix("generated ").removeprefix("cut ")
        core_file = core / "homeassistant" / "components" / domain / written
        if not core_file.is_file():
            outcomes.append(Outcome(name, "refused: missing in core (merged row, but core has no such file)"))
            continue
        ours, theirs = export.component[written], core_file.read_bytes()
        if ours == theirs:
            outcomes.append(Outcome(name, "in sync"))
        else:
            diff = unified_diff(ours, theirs, f"a/export/{written}", f"b/core/{written}")
            outcomes.append(Outcome(name, "differs: reconcile the source by hand (never written)", diff))
    return outcomes


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--core", type=Path, required=True, help="Home Assistant core checkout (dev)")
    parser.add_argument(
        "--map", type=Path, default=export_core.DEFAULT_MAP, help="export map, relative to the repository"
    )
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT, help=argparse.SUPPRESS)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="write core's version of files only core changed")
    mode.add_argument("--init-base", action="store_true", help="record today's repository files as the base")
    parser.add_argument(
        "--force-base",
        action="store_true",
        help="with --init-base: replace a recorded base even where the file was edited since (names each file)",
    )
    args = parser.parse_args(argv)
    if args.force_base and not args.init_base:
        parser.error("--force-base only goes with --init-base")
    try:
        outcomes = sync(
            args.repo_root,
            args.core.resolve(),
            map_path=args.map,
            apply=args.apply,
            init_base=args.init_base,
            force_base=args.force_base,
        )
    except export_core.ExportError as err:
        print("sync_from_core: " + "; ".join(err.problems), file=sys.stderr)
        return 2
    if not outcomes:
        print("sync_from_core: no row of the export map is merged; nothing to sync")
        return 0
    for outcome in outcomes:
        print(f"{outcome.action}: {outcome.key}")
        if outcome.diff:
            print(outcome.diff, end="" if outcome.diff.endswith("\n") else "\n")
    refused = [o for o in outcomes if o.action.startswith("refused")]
    if args.apply and any(o.action == "updated from core" for o in outcomes):
        print("next: uv run --frozen python scripts/build_custom.py")
    if not args.apply and not args.init_base and any(o.action.startswith("would") for o in outcomes):
        print("dry run: nothing written (--apply writes the 'would update' files)")
    return 1 if refused else 0


if __name__ == "__main__":
    sys.exit(main())
