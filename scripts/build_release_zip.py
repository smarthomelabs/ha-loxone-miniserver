#!/usr/bin/env python3
"""Build the HACS release zip (WP-F.2, finding I-7).

HACS unpacks a release asset with ``extractall`` **into**
``<config>/custom_components/loxone_miniserver/`` (hacs repositories/base.py
``async_download_zip_file``, repositories/integration.py ``localpath``), so
the integration's own files must sit at the *root* of the archive:
``manifest.json`` at the top, not under a ``loxone_miniserver/`` prefix. The
inline builder that ``.github/workflows/release.yml`` used to run wrote its
entries relative to ``custom_components/``, which nested the integration one
directory too deep and Home Assistant found no integration. This script
writes entries relative to the integration directory instead.

Deterministic output: entries sorted by arcname, timestamps fixed to the zip
epoch, one normalised file mode - two builds of the same tree produce the
same bytes, so a re-tag can be verified by hashing.

Usage::

    python scripts/build_release_zip.py [output.zip] [--root REPO] [--check-version TAG]

``--check-version`` refuses to build unless the release tag (``v`` prefix
optional) equals the manifest ``version`` (decision D9); the release workflow
passes ``${GITHUB_REF#refs/tags/v}``.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
INTEGRATION_DIR = Path("custom_components/loxone_miniserver")
SKIP_DIRS = frozenset({"__pycache__", ".mypy_cache", ".ruff_cache", ".pytest_cache"})
SKIP_FILES = frozenset({".DS_Store"})
FIXED_DATE_TIME: tuple[int, int, int, int, int, int] = (1980, 1, 1, 0, 0, 0)  # the zip epoch


def integration_files(root: Path) -> list[Path]:
    """Every file to ship, sorted by arcname, caches and OS droppings excluded."""
    src = root / INTEGRATION_DIR
    if not src.is_dir():
        sys.exit(f"no integration directory at {src}")
    files: list[Path] = []
    for path in src.rglob("*"):
        if not path.is_file() or path.name in SKIP_FILES:
            continue
        relative = path.relative_to(src)
        if SKIP_DIRS & set(relative.parts):
            continue
        files.append(path)
    files.sort(key=lambda p: p.relative_to(src).as_posix())
    return files


def manifest_version(root: Path) -> str:
    """The ``version`` from the integration manifest."""
    manifest = json.loads((root / INTEGRATION_DIR / "manifest.json").read_text(encoding="utf-8"))
    version = manifest.get("version")
    if not isinstance(version, str) or not version:
        sys.exit(f"{root / INTEGRATION_DIR / 'manifest.json'} carries no usable version")
    return version


def check_version(root: Path, tag: str) -> None:
    """Exit non-zero unless the release tag names the manifest version (decision D9)."""
    wanted = tag.removeprefix("v")
    actual = manifest_version(root)
    if wanted != actual:
        sys.exit(f"--check-version: tag {tag} does not equal the manifest version {actual}")
    print(f"tag {tag} equals manifest version {actual}")


def build_zip(root: Path, output: Path) -> int:
    """Write the archive; return the number of entries."""
    src = root / INTEGRATION_DIR
    output.parent.mkdir(parents=True, exist_ok=True)
    entries = 0
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in integration_files(root):
            info = zipfile.ZipInfo(path.relative_to(src).as_posix(), date_time=FIXED_DATE_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3  # unix, whatever machine builds
            info.external_attr = 0o644 << 16  # one normalised mode; HACS extracts, never executes
            with path.open("rb") as source, archive.open(info, "w") as target:
                shutil.copyfileobj(source, target)
            entries += 1
    return entries


def main(argv: list[str] | None = None) -> int:
    """Check the tag if asked, build the zip, report."""
    parser = argparse.ArgumentParser(description="Build the HACS release zip for loxone_miniserver.")
    parser.add_argument(
        "output",
        nargs="?",
        default="loxone_miniserver.zip",
        help="path of the zip to write (default: loxone_miniserver.zip in the current "
        "directory; hacs.json names that file)",
    )
    parser.add_argument(
        "--root", type=Path, default=REPO_ROOT, help="repository root (default: this script's repository)"
    )
    parser.add_argument(
        "--check-version",
        metavar="TAG",
        help="refuse to build unless this release tag (v prefix optional) equals the manifest version",
    )
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    if args.check_version is not None:
        check_version(root, args.check_version)
    output = Path(args.output)
    entries = build_zip(root, output)
    print(f"{output}: {entries} entries, {output.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
