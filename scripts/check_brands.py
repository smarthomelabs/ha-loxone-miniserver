#!/usr/bin/env python3
"""Offline check of a home-assistant/brands asset folder (WP-P.24, core plan §2.2).

The brands repository (home-assistant/brands) validates every PR with its own
CI, which we cannot run offline. This script checks the rules we can verify
from the files alone — the same table ``docs/brand.md`` records for the
artwork, which the owner approved (decision D10, 2026-12-05):

* ``icon.png`` is a square PNG, exactly 256 x 256; ``icon@2x.png`` exactly
  512 x 512 (the @2x of the icon).
* ``logo.png`` is landscape with its shortest side between 128 and 256 px;
  ``logo@2x.png`` is landscape and has double the logo's dimensions (a 1 px
  per-side rounding tolerance, see ``DOUBLE_TOLERANCE_PX``) and a shortest
  side between 256 and 512 px.
* every file is a complete PNG — every chunk's CRC is recomputed here with
  ``zlib.crc32`` and ``IEND`` must be present, last, empty (no payload
  bytes) and with nothing after it — with an
  alpha channel (a palette PNG's tRNS transparency is resolved to an alpha
  band; an LA PNG's own alpha band is used directly) and a transparent
  background: a pixel below ``ALPHA_THRESHOLD`` that touches the canvas
  edge.
* no large empty borders: the visible artwork (alpha at or above
  ``ALPHA_THRESHOLD``) must come within ``TRIM_MAX_FRACTION`` of every edge.
* file sizes stay under ``MAX_BYTES`` (our sanity limit; the brands repo's
  own size rule is not verifiable offline).
* the folder holds exactly the four assets, each a regular file (no
  symlinks, no extra entries — ``docs/brand.md`` excludes symlinks).

``dark_`` variants are legal in the brands repo, but the style guide (§1)
says this mark has none, so any other file name in the folder is a failure.

Usage::

    uv run --frozen python scripts/check_brands.py            # the folder of record
    uv run --frozen python scripts/check_brands.py <dir>      # another folder

Exit code 0 when every check passes, 1 otherwise. Pillow is used for the
pixel checks; it is already in the environment as a Home Assistant runtime
dependency, so the script adds no dependency of its own.
"""

from __future__ import annotations

import argparse
import struct
import sys
import zlib
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

#: The folder the brands PR ships, relative to the repository root.
DEFAULT_FOLDER = "docs/core/brands/core_integrations/loxone_miniserver"

#: Exact pixel sizes the brands repo expects for the icons.
ICON_SIZES = {"icon.png": (256, 256), "icon@2x.png": (512, 512)}

#: Shortest-side bounds (minimum, maximum) for the logo and its @2x.
LOGO_SHORTEST = (128, 256)
LOGO2X_SHORTEST = (256, 512)

#: Files that may exist besides the four assets (nothing today: the mark has
#: no dark variant, style guide §1).
ALLOWED_EXTRA_FILES: frozenset[str] = frozenset()

#: A pixel counts as artwork once its alpha reaches this value; below it the
#: pixel is background or invisible anti-aliasing.
ALPHA_THRESHOLD = 8

#: The visible artwork must come within this fraction of a side, or within
#: ``TRIM_MIN_MARGIN_PX`` pixels of it — whichever is larger — or the image
#: carries an empty border that should be trimmed away.
TRIM_MAX_FRACTION = 0.02
TRIM_MIN_MARGIN_PX = 2

#: How far an @2x render may sit from exactly double the base size, per
#: side. The logo and its @2x are rasterised from the same SVG master
#: (``docs/assets/logo.svg``) at their own heights, so an odd master width
#: rounds to a half-pixel: 743 x 2 = 1486, the master's 1485/384 ratio at
#: height 192 gives 742.5 -> 743. The shipped pair (owner artwork, D10) is
#: 743x192 and 1485x384, exactly this case; anything beyond 1 px is a
#: mismatched pair and fails.
DOUBLE_TOLERANCE_PX = 1

#: Sanity limit per file; sizes here are an order of magnitude below it.
MAX_BYTES = 100_000

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

#: A PNG chunk's fixed header: a 4-byte length and a 4-byte type.
CHUNK_HEADER_BYTES = 8


@dataclass
class FileReport:
    """What one asset file was and what failed for it."""

    name: str
    size_bytes: int
    dimensions: str
    problems: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """True when the file broke no rule."""
        return not self.problems


def _fail(report: FileReport, problem: str) -> None:
    report.problems.append(problem)


def _alpha_margins(alpha: Image.Image) -> tuple[int, int, int, int]:
    """Return the empty (left, top, right, bottom) margins of the artwork.

    The margin is the distance from each canvas edge to the nearest pixel
    whose alpha is at least ``ALPHA_THRESHOLD``.
    """
    width, height = alpha.size
    band = alpha.point(lambda v: 255 if v >= ALPHA_THRESHOLD else 0)
    bbox = band.getbbox()
    if bbox is None:  # completely transparent image
        return (width, height, width, height)
    left, top, right, bottom = bbox
    return (left, top, width - right, height - bottom)


def _edge_transparent(alpha: Image.Image) -> bool:
    """True when a transparent pixel touches the canvas edge.

    "Transparent background" means the background shows through at the
    border of the canvas. A lone transparent pixel punched into otherwise
    opaque artwork never touches the edge and does not count (WP-P.24
    review item 5).
    """
    width, height = alpha.size
    data = alpha.tobytes()
    return any(
        data[x] < ALPHA_THRESHOLD or data[(height - 1) * width + x] < ALPHA_THRESHOLD for x in range(width)
    ) or any(data[y * width] < ALPHA_THRESHOLD or data[y * width + width - 1] < ALPHA_THRESHOLD for y in range(height))


def _to_alpha_image(image: Image.Image) -> tuple[Image.Image, bool]:
    """Return (image to inspect, has alpha); palette transparency resolved.

    A palette PNG carries its transparency as a table entry, not a channel,
    so ``getchannel("A")`` would crash on it; resolve it to an alpha band.
    An LA image already has an alpha band and is used as it is. An image
    without alpha at all is reported by the caller and its alpha-dependent
    checks are skipped.
    """
    if image.mode == "P" and "transparency" in image.info:
        return image.convert("RGBA"), True
    if image.mode == "LA":
        return image, True
    return image, image.mode == "RGBA"


def _check_common(report: FileReport, image: Image.Image) -> None:
    """Rules every brands asset obeys: format, transparency, trim, size."""
    if image.format != "PNG":
        _fail(report, f"not a PNG image (Pillow says {image.format})")
    work, has_alpha = _to_alpha_image(image)
    if has_alpha:
        if work is not image:
            report.notes.append("palette transparency resolved to an alpha band")
        alpha = work.getchannel("A")
        histogram = alpha.histogram()
        alpha_min = next(count for count, pixels in enumerate(histogram) if pixels)
        if alpha_min >= ALPHA_THRESHOLD:
            _fail(report, f"no transparent background (lowest alpha {alpha_min})")
        elif not _edge_transparent(alpha):
            _fail(report, "no transparent background (no transparent pixel touches the canvas edge)")
        else:
            report.notes.append(f"transparent background (lowest alpha {alpha_min})")
        margins = _alpha_margins(alpha)
        width, height = image.size
        allowed = max(round(min(width, height) * TRIM_MAX_FRACTION), TRIM_MIN_MARGIN_PX)
        sides = ("left", "top", "right", "bottom")
        for side, margin in zip(sides, margins, strict=True):
            if margin > allowed:
                _fail(
                    report,
                    f"untrimmed empty border: {side} margin {margin} px "
                    f"(more than the allowed {allowed} px) — trim the image",
                )
        report.notes.append(f"empty margins l={margins[0]} t={margins[1]} r={margins[2]} b={margins[3]}")
    else:
        _fail(report, f"no alpha channel (mode {image.mode})")
    if report.size_bytes > MAX_BYTES:
        _fail(report, f"file is {report.size_bytes} bytes (sanity limit {MAX_BYTES})")


def _check_exact(report: FileReport, width: int, height: int, expected: tuple[int, int]) -> None:
    if (width, height) != expected:
        _fail(report, f"size {width}x{height}, brands expects exactly {expected[0]}x{expected[1]}")


def _check_shortest(report: FileReport, width: int, height: int, bounds: tuple[int, int]) -> None:
    shortest = min(width, height)
    if not bounds[0] <= shortest <= bounds[1]:
        _fail(
            report,
            f"shortest side {shortest} px outside {bounds[0]}-{bounds[1]} px",
        )


def _check_double(report: FileReport, width: int, height: int, base: tuple[int, int]) -> None:
    """Check an @2x render against its base size, up to rasteriser rounding."""
    expected = (base[0] * 2, base[1] * 2)
    delta_w, delta_h = abs(width - expected[0]), abs(height - expected[1])
    if delta_w > DOUBLE_TOLERANCE_PX or delta_h > DOUBLE_TOLERANCE_PX:
        _fail(
            report,
            f"size {width}x{height} is not double the logo's {base[0]}x{base[1]} "
            f"(expected within {DOUBLE_TOLERANCE_PX} px of {expected[0]}x{expected[1]})",
        )
    elif delta_w or delta_h:
        report.notes.append(
            f"@2x sits {delta_w}x{delta_h} px off exact double "
            f"{expected[0]}x{expected[1]} (rasteriser rounding, within tolerance)"
        )


def _chunk_problems(data: bytes) -> list[str]:
    """Walk every PNG chunk and recompute its CRC with ``zlib.crc32``.

    Pillow's ``Image.verify()`` stops at the ``IEND`` header without
    checking it (WP-P.24c review item 2), so the file framing is checked
    here in full: each chunk's length, type, payload and CRC, with ``IEND``
    present, last, empty and with nothing after it. One problem string per defect;
    an empty list means the file is a structurally complete PNG.
    """
    problems: list[str] = []
    offset = len(PNG_SIGNATURE)
    while True:
        if len(data) - offset < CHUNK_HEADER_BYTES:
            if offset == len(data):
                problems.append("invalid PNG data: no IEND chunk")
            else:
                problems.append(f"invalid PNG data: truncated chunk header at offset {offset}")
            return problems
        (length,) = struct.unpack(">I", data[offset : offset + 4])
        ctype = data[offset + 4 : offset + CHUNK_HEADER_BYTES]
        end = offset + 8 + length + 4
        if len(data) < end:
            problems.append(f"invalid PNG data: truncated chunk {ctype!r} at offset {offset}")
            return problems
        if zlib.crc32(data[offset + 4 : end - 4]) != int.from_bytes(data[end - 4 : end], "big"):
            problems.append(f"invalid PNG data: bad CRC in chunk {ctype!r}")
        if ctype == b"IEND":
            if length != 0:
                problems.append(f"invalid PNG data: IEND chunk has a {length}-byte payload (it must be empty)")
            if end != len(data):
                problems.append(f"invalid PNG data: {len(data) - end} bytes after the IEND chunk")
            return problems
        offset = end


def _check_size_rules(report: FileReport, path: Path, width: int, height: int) -> None:
    """The per-name size rules: exact icons, landscape logos, the @2x ratio."""
    if path.name in ICON_SIZES:
        _check_exact(report, width, height, ICON_SIZES[path.name])
    elif path.name == "logo.png":
        if width <= height:
            _fail(report, "logo is not landscape (width <= height)")
        _check_shortest(report, width, height, LOGO_SHORTEST)
    elif path.name == "logo@2x.png":
        if width <= height:
            _fail(report, "logo@2x is not landscape (width <= height)")
        logo = path.with_name("logo.png")
        if logo.is_file() and not logo.is_symlink():
            try:
                with Image.open(logo) as logo_image:
                    _check_double(report, width, height, (logo_image.width, logo_image.height))
            except OSError:
                # The base logo's own report carries its unreadable problem;
                # this file only notes that its ratio could not be checked
                # (WP-P.24c review item 3) — no second failure, no error text
                # naming the base logo on this file's line.
                report.notes.append("logo.png unreadable, @2x ratio not checked")
        else:
            report.notes.append("logo.png missing, @2x ratio not checked")
        _check_shortest(report, width, height, LOGO2X_SHORTEST)
    else:
        _fail(report, "not one of the four brands asset names")


def check_file(path: Path) -> FileReport:
    """Run every offline rule against one asset file."""
    report = FileReport(name=path.name, size_bytes=0, dimensions="unreadable")
    try:
        report.size_bytes = path.stat().st_size
        data = path.read_bytes()
    except OSError as exc:
        _fail(report, f"unreadable image: {exc}")
        return report
    if data[: len(PNG_SIGNATURE)] != PNG_SIGNATURE:
        _fail(report, "not a PNG file (bad signature)")
    else:
        problems = _chunk_problems(data)
        for problem in problems:
            _fail(report, problem)
        if problems:
            return report
    try:
        with Image.open(path) as image:
            width, height = image.size
            report.dimensions = f"{width}x{height}"
            image.verify()  # integrity before pixel work (WP-P.24 review item 4)
    except (OSError, SyntaxError, ValueError) as exc:
        _fail(report, f"invalid PNG data: {exc}")
        return report
    try:
        with Image.open(path) as image:
            image.load()
            _check_size_rules(report, path, width, height)
            _check_common(report, image)
    except OSError as exc:
        _fail(report, f"unreadable image: {exc}")
    return report


def check_folder(folder: Path) -> list[FileReport]:
    """Check the folder of record: the four assets as regular files, nothing else.

    Every directory entry is classified first (WP-P.24 review item 7), so a
    symlink standing in for an asset, an unexpected subdirectory or an extra
    file is reported instead of silently followed or skipped.
    """
    reports: list[FileReport] = []
    expected = (*ICON_SIZES, "logo.png", "logo@2x.png")
    entries = {entry.name: entry for entry in folder.iterdir()}
    for name in expected:
        entry = entries.get(name)
        if entry is None:
            reports.append(FileReport(name=name, size_bytes=0, dimensions="missing", problems=["missing file"]))
        elif entry.is_symlink() or not entry.is_file():
            reports.append(
                FileReport(
                    name=name,
                    size_bytes=0,
                    dimensions="n/a",
                    problems=[
                        "not a regular file (the four assets are regular files; docs/brand.md excludes symlinks)"
                    ],
                )
            )
        else:
            reports.append(check_file(entry))
    unexpected = set(entries) - set(expected) - ALLOWED_EXTRA_FILES
    for name in sorted(unexpected):
        entry = entries[name]
        try:
            size = entry.stat().st_size
        except OSError:
            size = 0
        reports.append(
            FileReport(
                name=name,
                size_bytes=size,
                dimensions="n/a",
                problems=[
                    "unexpected entry in the brands folder (the mark has no dark "
                    "variant; only icon, icon@2x, logo and logo@2x belong here)"
                ],
            )
        )
    return reports


def main(argv: list[str] | None = None) -> int:
    """Print one line per asset and fail when any rule is broken."""
    parser = argparse.ArgumentParser(description=__doc__.partition("\n\n")[0])
    parser.add_argument(
        "folder",
        nargs="?",
        default=DEFAULT_FOLDER,
        type=Path,
        help=f"brands asset folder (default: {DEFAULT_FOLDER})",
    )
    args = parser.parse_args(argv)
    if not args.folder.is_dir():
        print(f"brands check: {args.folder} is not a directory", file=sys.stderr)
        return 1
    reports = check_folder(args.folder)
    for report in reports:
        state = "OK" if report.ok else "FAIL"
        line = f"{report.name}: {state} {report.dimensions} {report.size_bytes} bytes"
        print(line)
        for note in report.notes:
            print(f"    {note}")
        for problem in report.problems:
            print(f"    PROBLEM: {problem}")
    failed = sum(1 for report in reports if not report.ok)
    if failed:
        print(f"Brands check FAILED for {failed} of {len(reports)} files in {args.folder}.")
        return 1
    print(f"Brands check passed for {len(reports)} files in {args.folder}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
