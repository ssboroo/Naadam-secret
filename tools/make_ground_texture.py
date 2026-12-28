#!/usr/bin/env python3
"""Original steppe ground texture with gentle color variation."""
import math
import struct
import zlib
from pathlib import Path

W = H = 256
OUT = Path(__file__).resolve().parents[1] / "assets" / "textures" / "steppe.png"


def chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def main() -> None:
    rows = []
    for y in range(H):
        row = bytearray([0])
        for x in range(W):
            n = (
                math.sin(x * 0.11) * 0.5
                + math.cos(y * 0.09) * 0.4
                + math.sin((x + y) * 0.045) * 0.35
                + math.sin(x * 0.37 + y * 0.21) * 0.15
            )
            t = (n + 1.4) / 2.8
            r = int(78 + t * 46)
            g = int(118 + t * 52)
            b = int(42 + t * 22)
            row.extend((r, g, b))
        rows.append(bytes(row))
    raw = b"".join(rows)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9))
    png += chunk(b"IEND", b"")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(png)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
