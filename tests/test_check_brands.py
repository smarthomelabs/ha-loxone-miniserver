"""Automated CLI tests for ``scripts/check_brands.py`` (WP-P.24b, review item 2).

The review found the checker's manual case list left PNG format, logo range
boundaries and file size untested and hid two false passes and one crash.
Every rule runs here against generated PNG inputs under ``tmp_path`` —
nothing in the repository tree is mutated — asserting the CLI exit status
and the expected ``PROBLEM:`` reason text, plus a passing run on the staged
folder of record and on a generated four-file folder (which also pins the
approved 743x192 -> 1485x384 rounding tolerance).

Non-vacuity (the edge-connected-transparency defect reintroduction and its
catch) is recorded in the P.24b section of ``docs/rework/reports/WP-P.24.md``.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "check_brands.py"

#: The transparent background colour (distinct from the artwork colour, so a
#: palette PNG keeps it as its own palette entry).
BG_RGB = (255, 0, 255)
ART_RGB = (200, 30, 30)

#: The staged four-file set; logo@2x is 1 px off exact double by design.
GOOD_SIZES: dict[str, tuple[int, int]] = {
    "icon.png": (256, 256),
    "icon@2x.png": (512, 512),
    "logo.png": (743, 192),
    "logo@2x.png": (1485, 384),
}

MAX_BYTES = 100_000


def _run(folder: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run the checker CLI exactly as an owner would, from the repository root."""
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(folder), *args],
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
        cwd=REPO_ROOT,
    )


def _art(size: tuple[int, int], background: str) -> Image.Image:
    """Opaque artwork with the requested background shape.

    ``ring``  — a 1 px fully transparent border: transparent background,
                margins of 1 px, so every other check passes.
    ``hole``  — a transparent centre pixel in an otherwise opaque canvas:
                low alpha present but never touching the edge.
    ``opaque``— no transparent pixel at all.
    """
    width, height = size
    image = Image.new("RGBA", (width, height), (*ART_RGB, 255))
    draw = ImageDraw.Draw(image)
    if background == "ring":
        draw.rectangle([0, 0, width - 1, height - 1], outline=(*BG_RGB, 0), width=1)
    elif background == "hole":
        draw.point([(width // 2, height // 2)], fill=(*BG_RGB, 0))
    return image


def _write_indexed(path: Path, size: tuple[int, int], *, transparent: bool) -> None:
    """An indexed PNG; entry 0 is the background colour, entry 1 the artwork.

    With ``transparent`` the tRNS chunk marks entry 0 fully transparent;
    without it the file carries no tRNS chunk at all (plain indexed PNG).
    """
    image = Image.new("P", size)
    image.putpalette([*BG_RGB, *ART_RGB] + [0] * (768 - 6))
    width, height = size
    rings = (_on_ring(x, y, width, height) for y in range(height) for x in range(width))
    image.putdata([0 if ring else 1 for ring in rings])
    if transparent:
        image.save(path, "PNG", transparency=0)
    else:
        image.save(path, "PNG")


def _write_png(path: Path, size: tuple[int, int], background: str = "ring", *, mode: str = "RGBA") -> None:
    """Write one generated asset; ``mode`` in {RGBA, LA, P, P-palette}."""
    if mode == "P":
        _write_indexed(path, size, transparent=True)
        return
    image = _art(size, background)
    if mode == "LA":
        image = image.convert("LA")
    image.save(path, "PNG")


def _on_ring(x: int, y: int, width: int, height: int) -> bool:
    return x in (0, width - 1) or y in (0, height - 1)


def _good_folder(tmp_path: Path) -> Path:
    folder = Path(tempfile.mkdtemp(dir=tmp_path))
    for name, size in GOOD_SIZES.items():
        _write_png(folder / name, size)
    return folder


def _replace(folder: Path, name: str, size: tuple[int, int], background: str = "ring", *, mode: str = "RGBA") -> None:
    _write_png(folder / name, size, background, mode=mode)


def _assert_ok(result: subprocess.CompletedProcess[str]) -> None:
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Brands check passed for 4 files" in result.stdout


def _assert_problem(result: subprocess.CompletedProcess[str], *reasons: str) -> None:
    assert result.returncode == 1, result.stdout + result.stderr
    for reason in reasons:
        assert f"PROBLEM: {reason}" in result.stdout, result.stdout


def _pad_png(path: Path, target: int) -> None:
    """Pad a valid PNG to exactly *target* bytes with a private ancillary chunk."""
    raw = bytearray(path.read_bytes())
    insert_at = raw.index(b"IEND") - 4  # the IEND chunk's length field
    data_length = target - len(raw) - 12  # length + type + CRC around the payload
    assert data_length > 0
    chunk = data_length.to_bytes(4, "big") + b"prVt" + b"\x00" * data_length
    chunk += zlib.crc32(b"prVt" + b"\x00" * data_length).to_bytes(4, "big")
    raw[insert_at:insert_at] = chunk
    path.write_bytes(bytes(raw))


# --- passing runs -----------------------------------------------------------------------


def test_staged_folder_passes_by_default() -> None:
    """The CLI's default folder is the staged folder of record and it passes."""
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
        cwd=REPO_ROOT,
    )
    _assert_ok(result)


def test_generated_folder_passes_with_rounding_note(tmp_path: Path) -> None:
    """A generated good folder passes and keeps the approved 743x192 -> 1485x384 pair."""
    folder = _good_folder(tmp_path)
    result = _run(folder)
    _assert_ok(result)
    assert "@2x sits 1x0 px off exact double 1486x384" in result.stdout
    assert "transparent background (lowest alpha 0)" in result.stdout


# --- format and integrity ---------------------------------------------------------------


def test_garbage_file_is_reported_not_crashing(tmp_path: Path) -> None:
    folder = _good_folder(tmp_path)
    (folder / "icon.png").write_bytes(b"definitely not a png")
    result = _run(folder)
    _assert_problem(
        result,
        "not a PNG file (bad signature)",
    )
    assert "invalid PNG data" in result.stdout


def test_jpeg_content_is_a_format_failure(tmp_path: Path) -> None:
    folder = _good_folder(tmp_path)
    image = Image.new("RGB", (256, 256), ART_RGB)
    image.save(folder / "icon.png", "JPEG")
    result = _run(folder)
    _assert_problem(result, "not a PNG image (Pillow says JPEG)")


def test_corrupt_idat_payload_byte_fails(tmp_path: Path) -> None:
    """A flipped byte inside IDAT must fail, not pass (caught by CRC check)."""
    folder = _good_folder(tmp_path)
    raw = bytearray((folder / "icon.png").read_bytes())
    raw[raw.index(b"IDAT") + 8] ^= 0xFF  # a payload byte, not the type or CRC
    (folder / "icon.png").write_bytes(bytes(raw))
    result = _run(folder)
    assert result.returncode == 1, result.stdout
    assert "PROBLEM: invalid PNG data" in result.stdout


def _flip_last_crc(path: Path, chunk_type: bytes) -> None:
    raw = bytearray(path.read_bytes())
    raw[raw.index(chunk_type) + 4] ^= 0xFF  # the first byte of the chunk's CRC
    path.write_bytes(bytes(raw))


def test_flipped_iend_crc_fails(tmp_path: Path) -> None:
    """A flipped IEND CRC fails: Pillow stops at the IEND header, we recompute it."""
    folder = _good_folder(tmp_path)
    _flip_last_crc(folder / "icon.png", b"IEND")
    result = _run(folder)
    _assert_problem(result, "invalid PNG data: bad CRC in chunk b'IEND'")


def test_truncated_file_fails(tmp_path: Path) -> None:
    """A file cut short inside the IEND chunk fails as truncated, not as OK."""
    folder = _good_folder(tmp_path)
    raw = (folder / "icon.png").read_bytes()
    (folder / "icon.png").write_bytes(raw[:-4])  # part of the IEND CRC is gone
    result = _run(folder)
    _assert_problem(result, "invalid PNG data: truncated chunk b'IEND' at offset")


def test_missing_iend_fails(tmp_path: Path) -> None:
    """A file that ends after the last IDAT has no IEND chunk and fails."""
    folder = _good_folder(tmp_path)
    raw = (folder / "icon.png").read_bytes()
    (folder / "icon.png").write_bytes(raw[: raw.index(b"IEND") - 4])
    result = _run(folder)
    _assert_problem(result, "invalid PNG data: no IEND chunk")


def test_iend_with_payload_fails(tmp_path: Path) -> None:
    """An IEND carrying a payload fails even with its CRC recomputed (P.24d item 1)."""
    folder = _good_folder(tmp_path)
    path = folder / "icon.png"
    raw = path.read_bytes()
    head = raw[: raw.index(b"IEND") - 4]  # everything before the IEND chunk
    payload = b"\x00"
    chunk = (1).to_bytes(4, "big") + b"IEND" + payload
    chunk += zlib.crc32(b"IEND" + payload).to_bytes(4, "big")
    path.write_bytes(head + chunk)
    result = _run(folder)
    _assert_problem(result, "invalid PNG data: IEND chunk has a 1-byte payload (it must be empty)")


def test_bytes_after_iend_fail(tmp_path: Path) -> None:
    """Trailing bytes after a complete IEND chunk fail; IEND must be last."""
    folder = _good_folder(tmp_path)
    path = folder / "icon.png"
    path.write_bytes(path.read_bytes() + b"\x00\x00\x00\x00junk")
    result = _run(folder)
    _assert_problem(result, "invalid PNG data: 8 bytes after the IEND chunk")


def test_unreadable_file_is_reported_not_crashing(tmp_path: Path) -> None:
    """A mode-000 icon.png yields its diagnostic and the summary, no traceback."""
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        pytest.skip("chmod 000 does not block a root read")
    folder = _good_folder(tmp_path)
    (folder / "icon.png").chmod(0o000)
    result = _run(folder)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "PROBLEM: unreadable image" in result.stdout, result.stdout
    assert "Brands check FAILED for 1 of 4 files" in result.stdout
    assert "Traceback" not in result.stderr, result.stderr


def test_unreadable_logo_does_not_mark_2x_unreadable(tmp_path: Path) -> None:
    """A mode-000 logo.png is the only failure; logo@2x notes the unchecked ratio (P.24d item 2)."""
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        pytest.skip("chmod 000 does not block a root read")
    folder = _good_folder(tmp_path)
    (folder / "logo.png").chmod(0o000)
    result = _run(folder)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "logo@2x.png: OK" in result.stdout, result.stdout
    assert "logo.png unreadable, @2x ratio not checked" in result.stdout, result.stdout
    problem_lines = [line for line in result.stdout.splitlines() if "PROBLEM:" in line]
    assert len(problem_lines) == 1, result.stdout
    assert "unreadable image" in problem_lines[0], result.stdout
    assert "Brands check FAILED for 1 of 4 files" in result.stdout
    assert "Traceback" not in result.stderr, result.stderr


# --- transparency and alpha -------------------------------------------------------------


def test_opaque_rgba_is_no_transparent_background(tmp_path: Path) -> None:
    folder = _good_folder(tmp_path)
    _replace(folder, "icon.png", (256, 256), "opaque")
    result = _run(folder)
    _assert_problem(result, "no transparent background (lowest alpha 255)")


def test_transparent_center_pixel_is_not_a_background(tmp_path: Path) -> None:
    """Low alpha away from the canvas edge does not make a transparent background."""
    folder = _good_folder(tmp_path)
    _replace(folder, "icon.png", (256, 256), "hole")
    result = _run(folder)
    _assert_problem(result, "no transparent background (no transparent pixel touches the canvas edge)")


def test_palette_transparency_is_resolved_and_passes(tmp_path: Path) -> None:
    """An indexed PNG with a tRNS entry passes (WP-P.24 review item 3)."""
    folder = _good_folder(tmp_path)
    _replace(folder, "icon.png", (256, 256), mode="P")
    result = _run(folder)
    _assert_ok(result)
    assert "palette transparency resolved to an alpha band" in result.stdout


def test_la_mode_passes(tmp_path: Path) -> None:
    """An LA PNG keeps its own alpha band: no palette-conversion note (P.24c item 3)."""
    folder = _good_folder(tmp_path)
    _replace(folder, "icon.png", (256, 256), mode="LA")
    result = _run(folder)
    _assert_ok(result)
    assert "palette transparency resolved to an alpha band" not in result.stdout


def test_indexed_png_without_transparency_has_no_alpha(tmp_path: Path) -> None:
    """A palette PNG without tRNS is a reported failure, not a crash."""
    folder = _good_folder(tmp_path)
    _write_indexed(folder / "icon.png", (256, 256), transparent=False)
    result = _run(folder)
    _assert_problem(result, "no alpha channel (mode P)")


def test_opaque_rgb_has_no_alpha_and_no_crash(tmp_path: Path) -> None:
    """A correctly sized opaque RGB PNG is a failure, not a ValueError (item 3)."""
    folder = _good_folder(tmp_path)
    Image.new("RGB", (256, 256), ART_RGB).save(folder / "icon.png", "PNG")
    result = _run(folder)
    _assert_problem(result, "no alpha channel (mode RGB)")


def test_fully_transparent_image_fails_trim(tmp_path: Path) -> None:
    folder = _good_folder(tmp_path)
    Image.new("RGBA", (256, 256), (*BG_RGB, 0)).save(folder / "icon.png", "PNG")
    result = _run(folder)
    _assert_problem(result, "untrimmed empty border: left margin 256 px (more than the allowed 5 px) — trim the image")


# --- sizes and boundaries ---------------------------------------------------------------


def test_icon_sizes_exact(tmp_path: Path) -> None:
    for name, bad_size in (("icon.png", (255, 256)), ("icon@2x.png", (511, 512))):
        folder = _good_folder(tmp_path)
        _replace(folder, name, bad_size)
        expected = (256, 256) if name == "icon.png" else (512, 512)
        result = _run(folder)
        _assert_problem(result, f"size {bad_size[0]}x{bad_size[1]}, brands expects exactly {expected[0]}x{expected[1]}")


def test_logo_shortest_side_boundaries(tmp_path: Path) -> None:
    """127 and 257 px fail; 128 and 256 px pass (with a matching @2x)."""
    folder = _good_folder(tmp_path)
    _replace(folder, "logo.png", (300, 127))
    _replace(folder, "logo@2x.png", (600, 254))
    result = _run(folder)
    _assert_problem(result, "shortest side 127 px outside 128-256 px")

    folder = _good_folder(tmp_path)
    _replace(folder, "logo.png", (300, 257))
    _replace(folder, "logo@2x.png", (600, 514))
    result = _run(folder)
    _assert_problem(result, "shortest side 257 px outside 128-256 px")

    for base in ((300, 128), (511, 256)):
        folder = _good_folder(tmp_path)
        _replace(folder, "logo.png", base)
        _replace(folder, "logo@2x.png", (base[0] * 2, base[1] * 2))
        result = _run(folder)
        _assert_ok(result)


def test_logo2x_shortest_side_boundaries(tmp_path: Path) -> None:
    folder = _good_folder(tmp_path)
    _replace(folder, "logo.png", (300, 128))
    _replace(folder, "logo@2x.png", (600, 255))
    result = _run(folder)
    _assert_problem(result, "shortest side 255 px outside 256-512 px")

    folder = _good_folder(tmp_path)
    _replace(folder, "logo.png", (300, 128))
    _replace(folder, "logo@2x.png", (600, 513))
    result = _run(folder)
    _assert_problem(result, "shortest side 513 px outside 256-512 px")

    folder = _good_folder(tmp_path)
    _replace(folder, "logo.png", (300, 128))
    _replace(folder, "logo@2x.png", (600, 256))
    result = _run(folder)
    _assert_ok(result)


def test_both_logos_must_be_landscape(tmp_path: Path) -> None:
    """Landscape applies to both logo sizes (WP-P.24 review item 6)."""
    folder = _good_folder(tmp_path)
    _replace(folder, "logo.png", (128, 300))
    result = _run(folder)
    _assert_problem(result, "logo is not landscape (width <= height)")

    folder = _good_folder(tmp_path)
    _replace(folder, "logo.png", (100, 200))
    _replace(folder, "logo@2x.png", (200, 400))
    result = _run(folder)
    _assert_problem(result, "logo@2x is not landscape (width <= height)")

    # The review's false pass: the 129x128 base logo is landscape, but its
    # 257x257 @2x render is square (width <= height), and the old code
    # accepted a square @2x.
    folder = _good_folder(tmp_path)
    _replace(folder, "logo.png", (129, 128))
    _replace(folder, "logo@2x.png", (257, 257))
    result = _run(folder)
    _assert_problem(result, "logo@2x is not landscape (width <= height)")


def test_double_ratio_mismatch_fails(tmp_path: Path) -> None:
    folder = _good_folder(tmp_path)
    _replace(folder, "logo.png", (200, 100))
    _replace(folder, "logo@2x.png", (500, 200))
    result = _run(folder)
    _assert_problem(result, "size 500x200 is not double the logo's 200x100 (expected within 1 px of 400x200)")


# --- file size --------------------------------------------------------------------------


def test_file_size_limit_is_inclusive(tmp_path: Path) -> None:
    folder = _good_folder(tmp_path)
    _pad_png(folder / "icon.png", MAX_BYTES)
    result = _run(folder)
    _assert_ok(result)

    folder = _good_folder(tmp_path)
    _pad_png(folder / "icon.png", MAX_BYTES + 1)
    result = _run(folder)
    _assert_problem(result, f"file is {MAX_BYTES + 1} bytes (sanity limit {MAX_BYTES})")


# --- folder entries ---------------------------------------------------------------------


def test_extra_file_and_subdirectory_are_unexpected(tmp_path: Path) -> None:
    folder = _good_folder(tmp_path)
    (folder / "dark_icon.png").write_bytes(b"")
    result = _run(folder)
    _assert_problem(
        result,
        "unexpected entry in the brands folder (the mark has no dark "
        "variant; only icon, icon@2x, logo and logo@2x belong here)",
    )

    folder = _good_folder(tmp_path)
    (folder / "extra").mkdir()
    result = _run(folder)
    _assert_problem(
        result,
        "unexpected entry in the brands folder (the mark has no dark "
        "variant; only icon, icon@2x, logo and logo@2x belong here)",
    )

    folder = _good_folder(tmp_path)
    (folder / "junk.png").symlink_to(folder / "missing-target.png")
    result = _run(folder)
    _assert_problem(
        result,
        "unexpected entry in the brands folder (the mark has no dark "
        "variant; only icon, icon@2x, logo and logo@2x belong here)",
    )


def test_symlinked_asset_is_rejected(tmp_path: Path) -> None:
    """A symlink standing in for icon.png fails even though its target is valid."""
    folder = _good_folder(tmp_path)
    (folder / "icon.png").unlink()
    real = tmp_path / "real" / "icon.png"
    real.parent.mkdir()
    _write_png(real, (256, 256))
    (folder / "icon.png").symlink_to(real)
    result = _run(folder)
    _assert_problem(result, "not a regular file (the four assets are regular files; docs/brand.md excludes symlinks)")


def test_directory_named_as_asset_is_rejected(tmp_path: Path) -> None:
    folder = _good_folder(tmp_path)
    (folder / "icon.png").unlink()
    (folder / "icon.png").mkdir()
    result = _run(folder)
    _assert_problem(result, "not a regular file (the four assets are regular files; docs/brand.md excludes symlinks)")


def test_missing_file_is_reported(tmp_path: Path) -> None:
    folder = _good_folder(tmp_path)
    (folder / "logo.png").unlink()
    result = _run(folder)
    _assert_problem(result, "missing file")
    assert "logo.png missing, @2x ratio not checked" in result.stdout
