#!/usr/bin/env python3
"""Generate the custom (HACS) build from the core-bound tree and the custom overlay (WP-P.19).

Three trees, one direction (core plan §1.1)::

    integration/loxone_miniserver/   core-bound: exactly what a core PR contains
  + custom/overlay/                  custom-only: takeover, translations, brand/,
                                     the custom manifest keys, replacement files
  = custom_components/loxone_miniserver/   generated, committed (HACS installs it)

Rules, in this order:

* A core file without an overlay counterpart is copied byte for byte.
* An overlay file without a core counterpart is copied byte for byte.
* ``manifest.json`` in the overlay is a set of keys, not a whole manifest: each
  key replaces the core manifest's key (``null`` removes it), and the result is
  written in hassfest's order (``domain``, ``name``, then the rest sorted).
* An overlay ``.py`` file that collides with a core ``.py`` file replaces it, and
  the core file is copied to ``_core/<same path>`` so the replacement can import
  and wrap it. Its relative imports gain one leading dot, so ``from .const import
  X`` in a core file still names the package's ``const`` from inside ``_core/``.
  ``_core/__init__.py`` is the core ``__init__.py`` when that one collides, and a
  one-line docstring module otherwise.
* Any other collision is an error: there is no rule that says which side wins.

``--check`` builds in memory and exits 1 when the committed tree differs - a
missing, stale or extra file. ``tests/test_custom_build.py`` runs the same check
so the suite fails when someone edits the generated tree or forgets to rebuild.
Edit ``integration/`` or ``custom/overlay/``, never ``custom_components/``.
"""

from __future__ import annotations

import argparse
import ast
import json
import shutil
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
DOMAIN = "loxone_miniserver"
CORE_DIR = Path("integration") / DOMAIN
OVERLAY_DIR = Path("custom") / "overlay"
OUTPUT_DIR = Path("custom_components") / DOMAIN
CORE_COPY = "_core"
MANIFEST = "manifest.json"
SKIP_DIRS = frozenset({"__pycache__", ".mypy_cache", ".ruff_cache", ".pytest_cache"})
SKIP_FILES = frozenset({".DS_Store"})
#: hassfest's manifest order: these first, the remaining keys sorted.
MANIFEST_HEAD = ("domain", "name")
_CORE_INIT_STUB = b'"""Core-bound modules that a custom overlay file replaces and wraps (scripts/build_custom.py)."""\n'


class LayoutError(ValueError):
    """The two source trees cannot be combined without a rule this script does not have."""


def _source_files(base: Path) -> dict[str, Path]:
    """Every shipped file under ``base`` keyed by its posix path relative to ``base``."""
    if not base.is_dir():
        raise LayoutError(f"no source tree at {base}")
    files: dict[str, Path] = {}
    for path in base.rglob("*"):
        if not path.is_file() or path.name in SKIP_FILES:
            continue
        relative = path.relative_to(base)
        if SKIP_DIRS & set(relative.parts):
            continue
        files[relative.as_posix()] = path
    return files


def merge_manifest(core: bytes, overlay: bytes) -> bytes:
    """Apply the overlay's keys to the core manifest; ``null`` deletes a key."""
    merged: dict[str, Any] = json.loads(core)
    changes = json.loads(overlay)
    if not isinstance(merged, dict) or not isinstance(changes, dict):
        raise LayoutError(f"{MANIFEST} must be a JSON object on both sides")
    for key, value in changes.items():
        if value is None:
            merged.pop(key, None)
        else:
            merged[key] = value
    head = {key: merged[key] for key in MANIFEST_HEAD if key in merged}
    tail = {key: merged[key] for key in sorted(merged) if key not in head}
    return (json.dumps(head | tail, indent=2, ensure_ascii=False) + "\n").encode()


def deepen_relative_imports(source: bytes) -> bytes:
    """Give every relative ``from`` import one more leading dot (a core module moved into ``_core/``)."""
    text = source.decode()
    lines = text.splitlines(keepends=True)
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.ImportFrom) and node.level > 0:
            index = node.lineno - 1
            line = lines[index]
            # col_offset is the ``from`` keyword; the dots follow the first run of blanks.
            start = node.col_offset + len("from")
            while line[start] in " \t":
                start += 1
            if line[start] != ".":
                raise LayoutError(f"line {node.lineno}: cannot find the dots of a relative import")
            lines[index] = line[:start] + "." + line[start:]
    return "".join(lines).encode()


def build_tree(root: Path) -> dict[str, bytes]:
    """The generated tree as ``{relative posix path: content}``, built from the two sources."""
    core = _source_files(root / CORE_DIR)
    overlay = _source_files(root / OVERLAY_DIR)
    if any(name.startswith(f"{CORE_COPY}/") for name in (*core, *overlay)):
        raise LayoutError(f"{CORE_COPY}/ is generated; neither source tree may contain it")
    tree: dict[str, bytes] = {name: path.read_bytes() for name, path in core.items()}
    wrapped: list[str] = []
    for name, path in sorted(overlay.items()):
        content = path.read_bytes()
        if name not in core:
            tree[name] = content
        elif name == MANIFEST:
            tree[name] = merge_manifest(tree[name], content)
        elif name.endswith(".py"):
            tree[f"{CORE_COPY}/{name}"] = deepen_relative_imports(tree[name])
            tree[name] = content
            wrapped.append(name)
        else:
            raise LayoutError(f"{name} exists in {CORE_DIR} and {OVERLAY_DIR}; only .py files and {MANIFEST} merge")
    if wrapped and "__init__.py" not in wrapped:
        tree[f"{CORE_COPY}/__init__.py"] = _CORE_INIT_STUB
    return dict(sorted(tree.items()))


def _committed_tree(root: Path) -> dict[str, bytes]:
    output = root / OUTPUT_DIR
    if not output.is_dir():
        return {}
    return {name: path.read_bytes() for name, path in _source_files(output).items()}


def check(root: Path) -> list[str]:
    """Return one line per difference between the committed and the expected tree."""
    expected, actual = build_tree(root), _committed_tree(root)
    problems = [f"missing: {name}" for name in expected if name not in actual]
    problems += [f"stale: {name}" for name in expected if name in actual and actual[name] != expected[name]]
    problems += [f"not from any source: {name}" for name in actual if name not in expected]
    return problems


def generate(root: Path) -> list[str]:
    """Write the generated tree; delete files no source produces. Return what changed."""
    expected, actual = build_tree(root), _committed_tree(root)
    output = root / OUTPUT_DIR
    changed: list[str] = []
    for name, content in expected.items():
        if actual.get(name) != content:
            target = output / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            changed.append(f"wrote {name}")
    for name in actual.keys() - expected.keys():
        (output / name).unlink()
        changed.append(f"deleted {name}")
    for directory in sorted((p for p in output.rglob("*") if p.is_dir()), reverse=True):
        if directory.name in SKIP_DIRS:
            shutil.rmtree(directory)
        elif not any(directory.iterdir()):
            directory.rmdir()
    return sorted(changed)


def main(argv: list[str] | None = None) -> int:
    """Build (default) or check (``--check``) the generated custom tree."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--check", action="store_true", help="fail (exit 1) when the committed tree differs")
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="repository root")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    try:
        if args.check:
            problems = check(root)
            for line in problems:
                print(f"{OUTPUT_DIR}: {line}")
            if problems:
                print(
                    f"{OUTPUT_DIR} is generated: edit {CORE_DIR} or {OVERLAY_DIR}, then run "
                    "`uv run --frozen python scripts/build_custom.py` and commit the result"
                )
                return 1
            print(f"{OUTPUT_DIR} is current with {CORE_DIR} + {OVERLAY_DIR}")
            return 0
        for line in generate(root):
            print(line)
        return 0
    except LayoutError as err:
        print(f"error: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
