#!/usr/bin/env python3
"""Generate the placeholder brand artwork for the Loxone Miniserver integration.

Decision D10 (brand artwork) is unanswered, so this script ships a plain,
original geometric mark - a neutral slate "hub" glyph, no text, no green,
nothing that imitates the Loxone wordmark or logo - at exactly the sizes the
Marketplace ``brands`` check wants (docs/brand.md, R7 §4):

    brand/icon.png     256 x 256   (required)
    brand/icon@2x.png  512 x 512
    brand/logo.png     320 x 160   (landscape, shortest side within 128-256)
    brand/logo@2x.png  640 x 320   (shortest side within 256-512)

PNGs are written with ``zlib`` + ``struct`` only: no new dependency
(AGENTS.md "never add a dependency without approval"). Shapes are rasterised
with signed-distance functions, which antialias for free. The owner replaces
these files (and this script becomes optional) once real artwork exists.
"""

from __future__ import annotations

import argparse
import struct
import sys
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BRAND_DIR = REPO_ROOT / "custom_components" / "loxone_miniserver" / "brand"


class DistanceField:
    """Signed distance of every pixel of an image to a shape."""

    def __init__(self, width: int, height: int, values: list[float]) -> None:
        """Wrap a flat width*height list of per-pixel signed distances."""
        self.width = width
        self.height = height
        self.values = values

    def alpha(self, softness: float = 1.0) -> list[float]:
        """Coverage per pixel: 1 inside, 0 outside, antialiased over ``softness`` px."""
        return [max(0.0, min(1.0, 0.5 - d / softness)) for d in self.values]


def _rect(
    width: int,
    height: int,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    radius: float,
) -> DistanceField:
    """Signed distance to a rounded rectangle given in absolute pixels."""
    cx0, cy0 = x0 + radius, y0 + radius
    cx1, cy1 = x1 - radius, y1 - radius
    values: list[float] = []
    for py in range(height):
        y = py + 0.5
        for px in range(width):
            x = px + 0.5
            qx = max(cx0 - x, 0.0, x - cx1)
            qy = max(cy0 - y, 0.0, y - cy1)
            outside = (qx * qx + qy * qy) ** 0.5
            inside = min(max(cx0 - x, x - cx1), max(cy0 - y, y - cy1))
            values.append((outside + inside) - radius)
    return DistanceField(width, height, values)


def _circle(width: int, height: int, cx: float, cy: float, radius: float) -> DistanceField:
    """Signed distance to a disc."""
    values: list[float] = []
    for py in range(height):
        y = py + 0.5 - cy
        for px in range(width):
            x = px + 0.5 - cx
            values.append((x * x + y * y) ** 0.5 - radius)
    return DistanceField(width, height, values)


def _segment(width: int, height: int, ax: float, ay: float, bx: float, by: float, half_width: float) -> DistanceField:
    """Signed distance to a thick line segment (rounded caps)."""
    dx, dy = bx - ax, by - ay
    length_sq = dx * dx + dy * dy
    values: list[float] = []
    for py in range(height):
        y = py + 0.5
        for px in range(width):
            x = px + 0.5
            t = 0.0 if length_sq == 0 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / length_sq))
            px_on, py_on = ax + t * dx, ay + t * dy
            values.append(((x - px_on) ** 2 + (y - py_on) ** 2) ** 0.5 - half_width)
    return DistanceField(width, height, values)


def _paint(
    width: int,
    height: int,
    layers: list[tuple[DistanceField, tuple[int, int, int]]],
) -> bytes:
    """Composite (distance field, RGB) layers front-to-last onto transparent RGBA."""
    rgba = bytearray(width * height * 4)
    for field, color in layers:  # later layers paint over earlier ones
        for i, cov in enumerate(field.alpha()):
            if cov <= 0.0:
                continue
            o = i * 4
            src_a = round(cov * 255)
            dst_a = rgba[o + 3]
            out_a = src_a + dst_a - src_a * dst_a // 255
            if out_a == 0:
                continue
            for c in range(3):
                src = color[c]
                dst = rgba[o + c]
                rgba[o + c] = (src * src_a + dst * dst_a * (255 - src_a) // 255) // out_a
            rgba[o + 3] = out_a
    return bytes(rgba)


def _png(width: int, height: int, rgba: bytes) -> bytes:
    """Wrap raw RGBA bytes into a minimal PNG (8-bit truecolor+alpha, no interlace)."""
    stride = width * 4
    raw = b"".join(b"\x00" + rgba[y * stride : (y + 1) * stride] for y in range(height))
    body = b"".join(
        b"".join((struct.pack(">I", len(data)), tag, data, struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)))
        for tag, data in (
            (b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)),
            (b"IDAT", zlib.compress(raw, 9)),
            (b"IEND", b""),
        )
    )
    return b"\x89PNG\r\n\x1a\n" + body


SLATE = (57, 65, 75)  # dark neutral grey-blue, deliberately not green
FOG = (215, 219, 224)  # light neutral grey


def _hub_mark(
    width: int, height: int, cx: float, cy: float, reach: float, hub: float, spoke: float, sat: float
) -> list[tuple[DistanceField, tuple[int, int, int]]]:
    """A hub disc, four satellites and connecting spokes: an original generic mark."""
    layers: list[tuple[DistanceField, tuple[int, int, int]]] = []
    offset = reach * 1.15
    satellites = [
        (cx - offset, cy - offset),
        (cx + offset, cy - offset),
        (cx - offset, cy + offset),
        (cx + offset, cy + offset),
    ]
    for sx, sy in satellites:
        layers.append((_segment(width, height, cx, cy, sx, sy, spoke), FOG))
    for sx, sy in satellites:
        layers.append((_circle(width, height, sx, sy, sat), FOG))
    layers.append((_circle(width, height, cx, cy, hub), FOG))
    return layers


def icon(size: int) -> bytes:
    """Square badge: slate rounded square with the hub mark in fog."""
    layers: list[tuple[DistanceField, tuple[int, int, int]]] = [
        (_rect(size, size, size * 0.02, size * 0.02, size * 0.98, size * 0.98, size * 0.22), SLATE),
        *_hub_mark(size, size, size / 2, size / 2, size * 0.30, size * 0.115, size * 0.024, size * 0.055),
    ]
    return _png(size, size, _paint(size, size, layers))


def logo(width: int, height: int) -> bytes:
    """Landscape lockup: the hub mark left, three neutral bars right (no letters)."""
    cx, cy, r = height * 0.5, height * 0.5, height * 0.34
    layers = _hub_mark(width, height, cx, cy, r, height * 0.115, height * 0.022, height * 0.055)
    bar_h, x0 = height * 0.10, height * 1.18
    for i, frac in enumerate((1.0, 0.72, 0.86)):
        y = height * (0.27 + 0.23 * i)
        x1 = x0 + (width - x0 - height * 0.15) * frac
        layers.insert(0, (_rect(width, height, x0, y, x1, y + bar_h, bar_h / 2), SLATE))
    return _png(width, height, _paint(width, height, layers))


def main() -> int:
    """Write the four placeholder PNGs."""
    parser = argparse.ArgumentParser(description=__doc__ or None)
    parser.add_argument("--out", type=Path, default=BRAND_DIR, help="target brand/ directory")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    targets = {
        "icon.png": icon(256),
        "icon@2x.png": icon(512),
        "logo.png": logo(320, 160),
        "logo@2x.png": logo(640, 320),
    }
    for name, blob in targets.items():
        path = args.out / name
        path.write_bytes(blob)
        print(f"wrote {path} ({len(blob)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
