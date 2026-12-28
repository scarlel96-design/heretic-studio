"""Draw the Heretic Studio mark and write PNG, ICO, and ICNS files.

The mark is a blue rounded square with a white H. No purple or pink gradient.
Run from the repository root: python installer/brand/build_icons.py
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

BLUE = (0x2F, 0x6B, 0xFF, 0xFF)
WHITE = (255, 255, 255, 255)
CLEAR = (0, 0, 0, 0)
HERE = Path(__file__).resolve().parent
SIZES = (16, 24, 32, 48, 64, 128, 256, 512)
ICNS_TYPES = {
    16: b"icp4",
    32: b"icp5",
    64: b"icp6",
    128: b"ic07",
    256: b"ic08",
    512: b"ic09",
}


def _inside_round_rect(x: float, y: float, size: float, radius: float) -> bool:
    if x < 0 or y < 0 or x >= size or y >= size:
        return False
    if radius <= x < size - radius or radius <= y < size - radius:
        return True
    corners = (
        (radius, radius),
        (size - radius - 1, radius),
        (radius, size - radius - 1),
        (size - radius - 1, size - radius - 1),
    )
    limit = radius * radius
    for cx, cy in corners:
        if (x - cx) ** 2 + (y - cy) ** 2 <= limit:
            return True
    return False


def _inside_h(nx: float, ny: float) -> bool:
    stem = 0.16
    left = 0.22 <= nx <= 0.22 + stem and 0.20 <= ny <= 0.80
    right = 0.62 <= nx <= 0.62 + stem and 0.20 <= ny <= 0.80
    bar = 0.22 <= nx <= 0.78 and 0.42 <= ny <= 0.58
    return left or right or bar


def _pixel(size: int, x: int, y: int) -> tuple[int, int, int, int]:
    samples = 4
    blue = 0
    white = 0
    total = samples * samples
    radius = size * 0.22
    for sy in range(samples):
        for sx in range(samples):
            px = x + (sx + 0.5) / samples
            py = y + (sy + 0.5) / samples
            if not _inside_round_rect(px, py, size, radius):
                continue
            if _inside_h(px / size, py / size):
                white += 1
            else:
                blue += 1
    if white == 0 and blue == 0:
        return CLEAR
    if white >= blue and white:
        coverage = white / total
        return (255, 255, 255, round(255 * coverage))
    coverage = (blue + white) / total
    return (BLUE[0], BLUE[1], BLUE[2], round(255 * coverage))


def _png(size: int) -> bytes:
    rows = bytearray()
    for y in range(size):
        rows.append(0)
        for x in range(size):
            rows.extend(_pixel(size, x, y))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b"")


def _ico(images: list[tuple[int, bytes]]) -> bytes:
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = bytearray()
    blob = bytearray()
    for size, payload in images:
        stored = 0 if size >= 256 else size
        entries.extend(struct.pack("<BBBBHHII", stored, stored, 0, 0, 1, 32, len(payload), offset))
        offset += len(payload)
        blob.extend(payload)
    return bytes(header + entries + blob)


def _icns(images: list[tuple[int, bytes]]) -> bytes:
    body = bytearray()
    for size, payload in images:
        tag = ICNS_TYPES[size]
        body.extend(tag)
        body.extend(struct.pack(">I", 8 + len(payload)))
        body.extend(payload)
    return b"icns" + struct.pack(">I", 8 + len(body)) + bytes(body)


def main() -> None:
    pngs = [(size, _png(size)) for size in SIZES]
    (HERE / "heretic-studio.png").write_bytes(dict(pngs)[256])
    ico_sizes = [item for item in pngs if item[0] <= 256]
    (HERE / "heretic-studio.ico").write_bytes(_ico(ico_sizes))
    icns_sizes = [item for item in pngs if item[0] in ICNS_TYPES]
    (HERE / "heretic-studio.icns").write_bytes(_icns(icns_sizes))


if __name__ == "__main__":
    main()
