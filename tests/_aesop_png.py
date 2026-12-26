# Eye of the Beholder clone in Python - tests helper (EOB3 step E3-2)
# Copyright (C) 2026 The EOB Python clone authors. GPLv3 (see LICENSE).
"""A stdlib PNG writer for the AESOP tests: a 320x200 indexed screen through its palette."""
import struct
import zlib
from pathlib import Path


def save_indexed(path, pixels, palette, w=320, h=200, scale=2):
    rows = []
    for y in range(h):
        line = b"".join(bytes(palette[pixels[y * w + x]]) * scale for x in range(w))
        rows.extend([line] * scale)
    raw = b"".join(b"\0" + r for r in rows)
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w * scale, h * scale, 8, 2, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
