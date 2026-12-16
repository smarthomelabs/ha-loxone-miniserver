#!/usr/bin/env python3
"""Build the shipped translation and icon files from per-area fragments.

Parallel platform work packages must never edit the same generated JSON
(prompts README §2). They edit their own fragment instead:

    strings/<lang>/<area>.json         ->  integration/loxone_miniserver/strings.json (en)
    custom/strings/<lang>/<area>.json  ->  custom/overlay/strings.json (en)
        both, merged (deep, sorted)    ->  custom/overlay/translations/<lang>.json
    icons/<area>.json                      integration/loxone_miniserver/icons.json

``strings.json`` and ``icons.json`` are core-bound; the four translation files
are custom-only (core gets its languages from Lokalise), so they sit in the
custom overlay (WP-P.19). Since WP-P.20 the core-bound ``strings.json`` holds
only core keys: the takeover's and the compat step's texts are fragments under
``custom/strings/`` and land in the overlay's ``strings.json`` (a key patch that
``scripts/build_custom.py`` deep-merges onto the core one) and in the
translations, so the custom build ships every key as before. A build always regenerates ``custom_components/``
with ``scripts/build_custom.py`` (and ``--check`` checks it), so the shipped
tree follows at once even after a run whose second stage failed (WP-P.19b, M-4).

The custom build's ``strings.json`` is the English merge of both fragment
trees (HA's source of truth); the CI ``translations`` job requires
``translations/en.json`` to equal it, so this script writes both halves. A
language may lack keys; Home Assistant falls back to English (WP-B.30
completes de/nl/cs).

Fails when one key path is defined in two fragments, core or custom: an
accidental shadow is worse than a merge conflict. ``--check`` regenerates in memory and exits 1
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
import copy
import json
import re
import subprocess
import sys
from functools import cache
from importlib.resources import files
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
CORE = Path("integration") / "loxone_miniserver"
OVERLAY = Path("custom") / "overlay"
#: The custom-only fragments (WP-P.20): takeover and compat texts, never in core.
CUSTOM_STRINGS = Path("custom") / "strings"

LANGUAGES = ("en", "de", "nl", "cs")
_COMMON_REFERENCE = re.compile(r"\[%key:(common::[\w:]+)%\]")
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
    """Merge ``(name, tree)`` fragments in order; a duplicate leaf key raises.

    The fragments are copied first: the core and the custom-only halves are
    merged once alone and once together (WP-P.20), and a merge that adopted a
    fragment's subtree would otherwise mutate it for the next one.
    """
    merged: dict[str, Any] = {}
    for name, tree in fragments:
        _merge_into(merged, copy.deepcopy(tree), source_name=name)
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


@cache
def _ha_strings() -> dict[str, Any]:
    """Load the pinned Home Assistant version's English strings when needed."""
    strings: dict[str, Any] = json.loads(files("homeassistant").joinpath("strings.json").read_text(encoding="utf-8"))
    return strings


def resolve_common_references(tree: dict[str, Any]) -> dict[str, Any]:
    """Render common Home Assistant references for the custom build."""
    rendered: dict[str, Any] = {}
    for key, value in tree.items():
        resolved = value
        if isinstance(value, dict):
            resolved = resolve_common_references(value)
        elif isinstance(value, str) and (reference := _COMMON_REFERENCE.fullmatch(value)):
            resolved = _ha_strings()
            for segment in reference[1].split("::"):
                resolved = resolved[segment]
        rendered[key] = resolved
    return rendered


def _language_fragments(root: Path, lang: str) -> tuple[list[tuple[str, dict[str, Any]]], ...]:
    """The core and the custom-only fragments of one language, each named by its tree."""
    core = [(f"strings/{lang}/{name}", tree) for name, tree in _load_fragments(root / "strings" / lang)]
    custom = [(f"{CUSTOM_STRINGS}/{lang}/{name}", tree) for name, tree in _load_fragments(root / CUSTOM_STRINGS / lang)]
    return core, custom


def merged_language(root: Path, lang: str) -> dict[str, Any]:
    """Everything the custom build ships for *lang*: core and custom-only fragments in one tree."""
    core, custom = _language_fragments(root, lang)
    return merge_fragments([*core, *custom])


def build_targets(root: Path) -> dict[Path, str]:
    """Return every generated file path and its expected content, given a repo root."""
    core, overlay = root / CORE, root / OVERLAY
    icons_dir = root / "icons"
    targets: dict[Path, str] = {}
    for lang in LANGUAGES:
        core_fragments, custom_fragments = _language_fragments(root, lang)
        merged = merge_fragments([*core_fragments, *custom_fragments])
        if lang == "en":
            targets[core / "strings.json"] = render(merge_fragments(core_fragments))
            targets[overlay / "strings.json"] = render(merge_fragments(custom_fragments))
        targets[overlay / "translations" / f"{lang}.json"] = render(
            resolve_common_references(merged) if lang == "en" else merged
        )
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
    english = _leaf_paths(merged_language(root, "en"))
    missing: dict[str, list[str]] = {}
    for lang in LANGUAGES:
        if lang == "en":
            continue
        language_keys = _leaf_paths(merged_language(root, lang))
        if gaps := sorted(english - language_keys):
            missing[lang] = gaps
    return missing


def orphan_languages(root: Path) -> dict[str, list[str]]:
    """Key paths a non-English language carries but the English merge lacks (review round 2, L3).

    Code references keys through ``strings.json``, so such a key renders in
    that language's file forever and is read by nothing: dead weight that
    no run reports while completeness only looks one way.
    """
    english = _leaf_paths(merged_language(root, "en"))
    orphans: dict[str, list[str]] = {}
    for lang in LANGUAGES:
        if lang == "en":
            continue
        language_keys = _leaf_paths(merged_language(root, lang))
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


def _check_fragments_stage(root: Path) -> int:
    """Report generated fragment files that drifted; 1 when any does."""
    stale = check(root)
    for path in stale:
        print(f"stale generated file: {path.relative_to(root)}")
    if stale:
        print("run `uv run python scripts/build_strings.py` and commit the result")
        return 1
    return 0


def _finish_check(args: argparse.Namespace) -> int:
    """After the shipped tree passed: language completeness, then the green line."""
    if args.require_complete:
        total = _report_completeness(args.root)
        if total:
            print(f"{total} key mismatch(es) in the non-English languages")
            return 1
    print("generated translations and icons are up to date")
    return 0


def _run_custom_stage(root: Path, *, check: bool) -> int:
    """Run the second stage, ``scripts/build_custom.py``, on a full checkout; 0 without a core tree.

    Run on every invocation, not only when the fragments stage wrote something:
    after a run whose second stage failed the merged files are already on disk,
    and skipping the second stage then would report success over a stale shipped
    tree (WP-P.19b, review M-4). In check mode the call carries ``--check``: the
    shipped translations are build_custom's output, so its drift check covers the
    shipped-file case a fragments-only check misses.
    """
    if not (root / CORE / "manifest.json").is_file():
        return 0
    builder = Path(__file__).resolve().parent / "build_custom.py"
    command = [sys.executable, str(builder), "--root", str(root)]
    if check:
        command.append("--check")
    return subprocess.run(command, check=False).returncode  # noqa: S603 - our own script, no shell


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
            returncode = _check_fragments_stage(args.root)
        else:
            for path in generate(args.root):
                print(f"wrote {path.relative_to(args.root)}")
            returncode = 0
        if returncode == 0:
            returncode = _run_custom_stage(args.root, check=args.check)
        if returncode:
            return returncode
        return _finish_check(args) if args.check else 0
    except DuplicateKeyError as err:
        print(f"error: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
