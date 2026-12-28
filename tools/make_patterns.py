#!/usr/bin/env python3
"""Original tileable festival patterns for deels, gers, and UI ornaments."""
import math
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "assets" / "textures"


def chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def write_png(path: Path, w: int, h: int, pixel) -> None:
    rows = []
    for y in range(h):
        row = bytearray([0])
        for x in range(w):
            row.extend(pixel(x, y, w, h))
        rows.append(bytes(row))
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(b"".join(rows), 9))
    png += chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)
    print("wrote", path)


def deel_pixel(x, y, w, h):
    u = x / w
    v = y / h
    base = (236, 228, 210)
    # Repeating diamond lattice and a border band.
    dx = abs((u * 8) % 1 - 0.5)
    dy = abs((v * 8) % 1 - 0.5)
    if dx + dy < 0.18:
        return (196, 146, 42)
    if v < 0.08 or v > 0.92 or u < 0.04 or u > 0.96:
        return (42, 78, 140)
    if int(v * 18) % 6 == 0:
        return (168, 48, 52)
    return base


def ger_pixel(x, y, w, h):
    v = y / h
    if 0.42 < v < 0.58:
        band = int(x / w * 16) % 2
        return (176, 42, 46) if band == 0 else (232, 196, 72)
    if 0.18 < v < 0.26:
        return (36, 84, 156)
    weave = 8 if ((x // 8) + (y // 8)) % 2 == 0 else 0
    return (214 + weave, 198 + weave, 160)


def steppe_pixel(x, y, w, h):
    n = math.sin(x * 0.07) * 0.45 + math.cos(y * 0.05) * 0.35 + math.sin((x + y) * 0.03) * 0.25
    t = (n + 1.2) / 2.4
    return (int(62 + t * 28), int(118 + t * 36), int(48 + t * 16))


def main() -> None:
    write_png(ROOT / "deel_pattern.png", 256, 256, deel_pixel)
    write_png(ROOT / "ger_pattern.png", 256, 256, ger_pixel)
    write_png(ROOT / "steppe.png", 256, 256, steppe_pixel)


if __name__ == "__main__":
    main()
