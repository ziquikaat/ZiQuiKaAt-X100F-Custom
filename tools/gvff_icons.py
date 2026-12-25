#!/usr/bin/env python3
"""Open-source 36x36 OpenVG GVFF vector icon generator for Fujifilm X100F 2.12.

2-path EVEN_ODD OpenVG GVFF format (exact match to stock X100F FilmSim icons):
- Automatically renders WHITE canister with dark cutout letters on dark strip.
- Automatically inverts to BLACK canister with white cutout letters when selected.
- Matches Fujifilm's authentic large-first-letter + subscript-second-letter layout:
  Nc (CLASSIC Neg.), E (ETERNA/CINEMA), Eb (ETERNA BLEACH), Nn (NOSTALGIC Neg.), Ra (REALA ACE).
"""

from __future__ import annotations

import struct

# 5 consecutive unused 36x36 fmt=1 icon IDs in X100F 2.12 (0 stock refs)
CUSTOM_ICON_BASE = 0xFF0007F1
CUSTOM_ICON_IDS = [CUSTOM_ICON_BASE + i for i in range(5)]

VG_CLOSE_PATH   = 0x00
VG_MOVE_TO_ABS  = 0x02
VG_LINE_TO_ABS  = 0x04


def _gvff_prefix() -> bytes:
    """Build standard 300-byte (0x12C) 36x36 2-path GVFF header + 3 paints + Path0 bbox + Path1 header."""
    out = bytearray()
    out += struct.pack(
        "<12I2f",
        0x46465647, 0x0AAFE940, 0x00010002, 0x001902CF,
        0x00000038, 0x00000002, 0x00000003, 0x00000000,
        0x034DE980, 0xFFFFFFFE, 0x00000000, 0x00000000,
        36.0, -36.0,
    )
    out += struct.pack("<2I4f2I2I", 0, 0x1B00, 1.0, 0.0, 0.0, 1.0, 0, 0xBAD00000, 0, 0)
    out += struct.pack("<I4f2I2I", 0x1B00, 0.0, 0.0, 0.0, 1.0, 0, 0xBAD00000, 0, 0)
    out += struct.pack("<I4f2I1I", 0x1B00, 1.0, 1.0, 1.0, 1.0, 0, 0xBAD00000, 0)
    # Path 0 (36x36 bounding box)
    out += struct.pack(
        "<9I2f2I",
        2, 0, 1, 0, 2, 0x29A, 0x1900, 0x1800, 0x1700,
        1.0, 10.0, 5, 32,
    )
    out += bytes([VG_MOVE_TO_ABS, VG_LINE_TO_ABS, VG_LINE_TO_ABS, VG_LINE_TO_ABS, VG_CLOSE_PATH, 0, 0, 0])
    out += struct.pack("<8f", 36.0, -36.0, 0.0, -36.0, 0.0, 0.0, 36.0, 0.0)
    # Path 1 header (exact stock FilmSim icon paint/stroke/EVEN_ODD settings)
    out += struct.pack(
        "<9I2f",
        3, 0, 1, 0, 1, 0x29A, 0x1900, 0x1801, 0x1701,
        0.75, 10.0,
    )
    assert len(out) == 0x12C
    return bytes(out)


def _rect(x0: float, y0: float, x1: float, y1: float) -> list[tuple[float, float]]:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _xform(
    poly: list[tuple[float, float]],
    dx: float,
    dy: float,
    sx: float = 1.0,
    sy: float = 1.0,
) -> list[tuple[float, float]]:
    return [(x * sx + dx, y * sy + dy) for x, y in poly]


def _canister_polys() -> list[list[tuple[float, float]]]:
    """Authentic Fujifilm 36x36 film canister silhouette + 3 top sprocket holes (all clockwise)."""
    outer = [
        (3.5, 8.0), (7.5, 8.0), (7.5, 5.5), (14.5, 5.5), (14.5, 8.0),
        (33.0, 8.0), (34.5, 9.5), (34.5, 29.0), (33.0, 30.5),
        (4.0, 30.5), (2.5, 29.0), (2.5, 9.5),
    ]
    holes = [
        _rect(22.0, 10.0, 24.0, 12.0),
        _rect(26.0, 10.0, 28.0, 12.0),
        _rect(30.0, 10.0, 32.0, 12.0),
    ]
    return [outer] + holes


# Normalized bold sans-serif glyphs in unit box x=[0..10], y=[0..16] (ALL strictly clockwise!)
def _g_N(dx: float, dy: float, sx: float, sy: float) -> list[list[tuple[float, float]]]:
    return [_xform([
        (0, 0), (2.7, 0), (7.3, 9.6), (7.3, 0), (10, 0),
        (10, 16), (7.3, 16), (2.7, 6.4), (2.7, 16), (0, 16),
    ], dx, dy, sx, sy)]


def _g_C(dx: float, dy: float, sx: float, sy: float) -> list[list[tuple[float, float]]]:
    """Simple crisp clockwise C (8 vertices, matches _g_E simplicity)."""
    return [_xform([
        (0, 0), (10, 0), (10, 2.8), (2.7, 2.8),
        (2.7, 13.2), (10, 13.2), (10, 16), (0, 16),
    ], dx, dy, sx, sy)]


def _g_E(dx: float, dy: float, sx: float, sy: float) -> list[list[tuple[float, float]]]:
    return [_xform([
        (0, 0), (10, 0), (10, 2.8), (2.7, 2.8), (2.7, 6.5),
        (8.8, 6.5), (8.8, 9.3), (2.7, 9.3), (2.7, 13.2),
        (10, 13.2), (10, 16), (0, 16),
    ], dx, dy, sx, sy)]


def _g_B(dx: float, dy: float, sx: float, sy: float) -> list[list[tuple[float, float]]]:
    outer = _xform([
        (0, 0), (8.2, 0), (10, 1.8), (10, 6.2), (8.4, 7.8),
        (10, 9.4), (10, 14.2), (8.2, 16), (0, 16),
    ], dx, dy, sx, sy)
    h1 = _xform(_rect(2.7, 2.6, 7.3, 6.3), dx, dy, sx, sy)
    h2 = _xform(_rect(2.7, 9.5, 7.3, 13.4), dx, dy, sx, sy)
    return [outer, h1, h2]


def _g_R(dx: float, dy: float, sx: float, sy: float) -> list[list[tuple[float, float]]]:
    outer = _xform([
        (0, 0), (8.2, 0), (10, 1.8), (10, 7.0), (8.2, 8.8),
        (6.8, 8.8), (10, 16), (7.1, 16), (4.3, 9.0), (2.7, 9.0),
        (2.7, 16), (0, 16),
    ], dx, dy, sx, sy)
    h = _xform(_rect(2.7, 2.6, 7.3, 6.4), dx, dy, sx, sy)
    return [outer, h]


def _g_A(dx: float, dy: float, sx: float, sy: float) -> list[list[tuple[float, float]]]:
    outer = _xform([
        (3.5, 0), (6.5, 0), (10, 16), (7.3, 16), (6.5, 12.2),
        (3.5, 12.2), (2.7, 16), (0, 16),
    ], dx, dy, sx, sy)
    h = _xform([(5.0, 3.6), (6.0, 9.5), (4.0, 9.5)], dx, dy, sx, sy)
    return [outer, h]


def build_gvff_icon(polys: list[list[tuple[float, float]]]) -> bytes:
    """Encode list of closed 2D polygons (x in 0..36, y in 0..36 down) into 2-path GVFF bytes."""
    segs = bytearray()
    coords: list[float] = []
    for poly in polys:
        if len(poly) < 3:
            continue
        segs.append(VG_MOVE_TO_ABS)
        coords.extend([float(poly[0][0]), -float(poly[0][1])])
        for x, y in poly[1:]:
            segs.append(VG_LINE_TO_ABS)
            coords.extend([float(x), -float(y)])
        segs.append(VG_CLOSE_PATH)

    nseg = len(segs)
    # Fujifilm GVFF parser ALWAYS advances coords by (nseg + 4) & ~3 (4 pad bytes when nseg % 4 == 0!)
    segs.extend(b"\x00" * (4 - (nseg % 4)))
    coord_bytes = len(coords) * 4

    out = bytearray(_gvff_prefix())
    out += struct.pack("<II", nseg, coord_bytes)
    out += segs
    out += struct.pack(f"<{len(coords)}f", *coords)
    return bytes(out)


def build_all_5_filmsim_icons() -> list[tuple[str, bytes]]:
    """Build 5 Fujifilm-style canister GVFF icons: Nc, E, Eb, Nn, Ra."""
    base = _canister_polys()
    return [
        ("NC", build_gvff_icon(base + _g_N(6.0, 12.0, 1.35, 1.03) + _g_C(21.5, 17.3, 0.95, 0.70))),
        ("E",  build_gvff_icon(base + _g_E(11.5, 12.0, 1.35, 1.03))),
        ("EB", build_gvff_icon(base + _g_E(6.0, 12.0, 1.35, 1.03) + _g_B(21.5, 17.3, 0.95, 0.70))),
        ("NN", build_gvff_icon(base + _g_N(6.0, 12.0, 1.35, 1.03) + _g_N(21.5, 17.3, 0.95, 0.70))),
        ("RA", build_gvff_icon(base + _g_R(6.0, 12.0, 1.35, 1.03) + _g_A(21.5, 17.3, 0.95, 0.70))),
    ]


if __name__ == "__main__":
    icons = build_all_5_filmsim_icons()
    total = 0
    for label, data in icons:
        print(f"{label:2s}: {len(data):4d} B")
        total += len(data)
    print(f"Total 5 GVFF icons: {total} B")
