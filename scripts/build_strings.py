#!/usr/bin/env python3
"""Build the shipped translation and icon files from per-area fragments.

Parallel platform work packages must never edit the same generated JSON
(prompts README §2). They edit their own fragment instead:

    strings/<lang>/<area>.json   ->  custom/overlay/translations/<lang>.json
        merged (deep, sorted)     and integration/loxone_miniserver/strings.json
    icons/<area>.json             integration/loxone_miniserver/icons.json

``strings.json`` and ``icons.json`` are core-bound; the four translation files
are custom-only (core gets its languages from Lokalise), so they sit in the
custom overlay (WP-P.19). A build that changed a file also regenerates
``custom_components/`` with ``scripts/build_custom.py``, so the shipped tree
follows at once.

``strings.json`` is the English merge (HA's source of truth); the CI
``translations`` job requires ``translations/en.json`` to equal it, so this
script writes both. A language may lack keys; Home Assistant falls back to
English (WP-B.30 completes de/nl/cs).

Fails when one key path is defined in two fragments: an accidental shadow is
worse than a merge conflict. ``--check`` regenerates in memory and exits 1
when any generated file on disk differs (``tests/test_bootstrap.py`` runs it
that way, which is what keeps the shipped files from drifting).

``--require-complete`` (with ``--check``) additionally exits 1 when a
non-English language lacks any key of the English merge, and (review
round 2, L3) when a language carries a key English does not have: dead
weight no code can reference. The release gate (WP-B.30) ships ``de``,
``nl`` and ``cs`` complete, and CI runs the flag from now on so a
fragment added in English alone fails the build. Giving the flag
without ``--check`` is an error rather than a silently ignored option:
the plain build it triggers enforces nothing (L3).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
CORE = Path("integration") / "loxone_miniserver"
OVERLAY = Path("custom") / "overlay"

LANGUAGES = ("en", "de", "nl", "cs")
AREAS = (
    "config",
    "options",
    "exceptions",
    "issues",
    "services",
    "entry",
    "light",
    "scene",
    "cover",
    "climate",
    "fan",
    "sensor",
    "energy",
    "binary_sensor",
    "switch",
    "button",
    "event",
    "select",
    "number",
    "text",
    "alarm_control_panel",
    "media_player",
    "camera",
    "image",
    "weather",
    "lock",
    "valve",
    "health",
    "unsupported",
    "value_links",
    "diagnostics",
    "takeover",
)


class DuplicateKeyError(ValueError):
    """A key path is defined in two fragments; refuse to pick a winner."""


def _merge_into(
    target: dict[str, Any], source: dict[str, Any], *, source_name: str, path: tuple[str, ...] = ()
) -> None:
    """Deep-merge ``source`` into ``target``, erroring on any leaf defined twice."""
    for key, value in source.items():
        where = ".".join((*path, key))
        if key not in target:
            target[key] = value
            continue
        if isinstance(target[key], dict) and isinstance(value, dict):
            _merge_into(target[key], value, source_name=source_name, path=(*path, key))
            continue
        raise DuplicateKeyError(f"{where} is defined in two fragments (second: {source_name})")


def merge_fragments(fragments: list[tuple[str, dict[str, Any]]]) -> dict[str, Any]:
    """Merge ``(name, tree)`` fragments in order; a duplicate leaf key raises."""
    merged: dict[str, Any] = {}
    for name, tree in fragments:
        _merge_into(merged, tree, source_name=name)
    return merged


def _load_fragments(directory: Path) -> list[tuple[str, dict[str, Any]]]:
    fragments: list[tuple[str, dict[str, Any]]] = []
    for fragment in sorted(directory.glob("*.json")):
        data = json.loads(fragment.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"{fragment} must contain a JSON object")
        fragments.append((fragment.name, data))
    return fragments


def render(tree: dict[str, Any]) -> str:
    """Serialise like the formatter expects: sorted keys, 2-space indent, trailing newline."""
    return json.dumps(tree, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def build_targets(root: Path) -> dict[Path, str]:
    """Return every generated file path and its expected content, given a repo root."""
    core, overlay = root / CORE, root / OVERLAY
    strings_dir, icons_dir = root / "strings", root / "icons"
    targets: dict[Path, str] = {}
    for lang in LANGUAGES:
        merged = merge_fragments(_load_fragments(strings_dir / lang))
        if lang == "en":
            targets[core / "strings.json"] = render(merged)
        targets[overlay / "translations" / f"{lang}.json"] = render(merged)
    targets[core / "icons.json"] = render(merge_fragments(_load_fragments(icons_dir)))
    return targets


def generate(root: Path) -> list[Path]:
    """Write every generated file; return what changed."""
    changed: list[Path] = []
    for path, content in build_targets(root).items():
        if not path.is_file() or path.read_text(encoding="utf-8") != content:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            changed.append(path)
    return changed


def check(root: Path) -> list[Path]:
    """Return generated files that are missing or stale."""
    stale: list[Path] = []
    for path, content in build_targets(root).items():
        if not path.is_file() or path.read_text(encoding="utf-8") != content:
            stale.append(path)
    return stale


def _leaf_paths(tree: dict[str, Any], path: tuple[str, ...] = ()) -> set[str]:
    """Every leaf key path of a merged tree, dotted."""
    leaves: set[str] = set()
    for key, value in tree.items():
        where = (*path, key)
        if isinstance(value, dict):
            leaves |= _leaf_paths(value, where)
        else:
            leaves.add(".".join(where))
    return leaves


def incomplete_languages(root: Path) -> dict[str, list[str]]:
    """Key paths of the English merge that a non-English language lacks (WP-B.30)."""
    strings_dir = root / "strings"
    english = _leaf_paths(merge_fragments(_load_fragments(strings_dir / "en")))
    missing: dict[str, list[str]] = {}
    for lang in LANGUAGES:
        if lang == "en":
            continue
        language_keys = _leaf_paths(merge_fragments(_load_fragments(strings_dir / lang)))
        if gaps := sorted(english - language_keys):
            missing[lang] = gaps
    return missing


def orphan_languages(root: Path) -> dict[str, list[str]]:
    """Key paths a non-English language carries but the English merge lacks (review round 2, L3).

    Code references keys through ``strings.json``, so such a key renders in
    that language's file forever and is read by nothing: dead weight that
    no run reports while completeness only looks one way.
    """
    strings_dir = root / "strings"
    english = _leaf_paths(merge_fragments(_load_fragments(strings_dir / "en")))
    orphans: dict[str, list[str]] = {}
    for lang in LANGUAGES:
        if lang == "en":
            continue
        language_keys = _leaf_paths(merge_fragments(_load_fragments(strings_dir / lang)))
        if extras := sorted(language_keys - english):
            orphans[lang] = extras
    return orphans


def _report_completeness(root: Path) -> int:
    """Print every missing and orphan key path per language; return how many there are."""
    incomplete = incomplete_languages(root)
    for lang, gaps in incomplete.items():
        for key in gaps:
            print(f"{lang} lacks: {key}")
    orphans = orphan_languages(root)
    for lang, extras in orphans.items():
        for key in extras:
            print(f"{lang} carries a key English does not have: {key}")
    return sum(len(gaps) for gaps in incomplete.values()) + sum(len(extras) for extras in orphans.values())


def main(argv: list[str] | None = None) -> int:
    """Run the build (default) or the drift check (``--check``)."""
    parser = argparse.ArgumentParser(description=__doc__ or None)
    parser.add_argument("--check", action="store_true", help="fail (exit 1) when a generated file drifts")
    parser.add_argument(
        "--require-complete",
        action="store_true",
        help="with --check, also fail when a non-English language lacks an English key"
        " or carries a key English does not have",
    )
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="repository root holding strings/ and icons/")
    args = parser.parse_args(argv)
    if args.require_complete and not args.check:
        # L3: without --check the build below regenerates and enforces nothing, so the
        # flag would be silently ignored.
        parser.error("--require-complete only has a meaning with --check")
    try:
        if args.check:
            stale = check(args.root)
            for path in stale:
                print(f"stale generated file: {path.relative_to(args.root)}")
            if stale:
                print("run `uv run python scripts/build_strings.py` and commit the result")
                return 1
            if args.require_complete:
                total = _report_completeness(args.root)
                if total:
                    print(f"{total} key mismatch(es) in the non-English languages")
                    return 1
            print("generated translations and icons are up to date")
            return 0
        changed = generate(args.root)
        for path in changed:
            print(f"wrote {path.relative_to(args.root)}")
        if changed and (args.root / CORE / "manifest.json").is_file():
            # custom_components/ is generated from the files just written (WP-P.19).
            builder = Path(__file__).resolve().parent / "build_custom.py"
            command = [sys.executable, str(builder), "--root", str(args.root)]
            return subprocess.run(command, check=False).returncode  # noqa: S603 - our own script, no shell
        return 0
    except DuplicateKeyError as err:
        print(f"error: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
