# Eye of the Beholder clone in Python
# Copyright (C) 2026 The EOB Python clone authors
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""
aesop.gff - (EOB3 step E3-7) the films' container: INTRO/DARK/LICH/FINALE.GFF, as CINE.EXE
reads them.

A GFFI file: a 28-byte header ("GFFI", ..., u32 directory offset at byte 12); the directory
(u32, u32 size, u16 tag count) lists per tag (4 chars, u32 count) its chunks as {u32 number,
u32 offset, u32 size}. Tags: PAL (768 bytes of 6-bit RGB), BMP (pictures), BMA (animations),
ACF (the film's scripts, aesop/acf.py), PSEQ/FSEQ/LSEQ (XMIDI: PC speaker, AdLib, Roland),
CSEQ, MERR (CINE.EXE's error texts), ADV (sound drivers).

A BMP or BMA chunk is one or more "bitmap files" back to back, each {u32 its size, u16
count, count x u32 offset (from the file's start)}; at each offset a picture {u16 width,
u16 height} and its lines: a y byte (0xFF ends the picture), then spans {u16 x (bit 15:
the line's last span), u8 width, u8 packet count} each followed by packets - a byte b,
(b >> 1) + 1 pixels: b odd, one colour repeated; even, that many colours. Pixels no span
covers are left as they were (the mask). The format and decoding are Thirdeye's
(apps/thirdeye/graphics/bitmap.cpp, after Andreas Larsson's RLE notes).
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path


class GffError(Exception):
    pass


@dataclass
class Picture:
    width: int
    height: int
    pixels: bytes          # row-major palette indices
    mask: bytes            # 1 where the picture draws, 0 where what's under it shows


class GffFile:
    def __init__(self, path) -> None:
        self.path = Path(path)
        self.data = data = self.path.read_bytes()
        if len(data) < 28 or data[:4] != b"GFFI":
            raise GffError(f"{self.path.name} isn't a GFFI file")
        self._chunks: dict[tuple[str, int], tuple[int, int]] = {}
        try:
            d = struct.unpack_from("<I", data, 12)[0]
            _, _, ntags = struct.unpack_from("<IIH", data, d)
            o = d + 10
            for _ in range(ntags):
                tag, n = struct.unpack_from("<4sI", data, o)
                o += 8
                name = tag.decode("latin-1").strip(" \0")
                for _ in range(n):
                    num, off, size = struct.unpack_from("<III", data, o)
                    o += 12
                    if off + size > len(data):
                        raise GffError(f"{self.path.name}: {name} {num} runs past the file")
                    self._chunks[(name, num)] = (off, size)
        except struct.error as exc:
            raise GffError(f"{self.path.name}: a damaged directory ({exc})") from None

    def chunk(self, tag: str, number: int) -> bytes | None:
        at = self._chunks.get((tag, number))
        return self.data[at[0]:at[0] + at[1]] if at else None

    def numbers(self, tag: str) -> list[int]:
        return sorted(n for t, n in self._chunks if t == tag)


def palette(data: bytes) -> list[tuple[int, int, int]]:
    """A PAL chunk (256 x 6-bit RGB) as 8-bit colours."""
    data = bytes(data[:768]).ljust(768, b"\0")
    return [tuple(min(63, data[i * 3 + k]) * 255 // 63 for k in range(3)) for i in range(256)]


def _picture(data: bytes, at: int) -> Picture:
    try:
        w, h = struct.unpack_from("<HH", data, at)
        pos = at + 4
        pixels = bytearray(w * h)
        mask = bytearray(w * h)
        while True:
            y = data[pos]
            pos += 1
            if y == 0xFF:
                break
            if y >= h:
                raise GffError(f"a line {y} outside the picture's {h}")
            while True:
                xw, width, _packets = struct.unpack_from("<HBB", data, pos)
                pos += 4
                x, last = xw & 0x7FFF, xw & 0x8000
                while width > 0:
                    b = data[pos]
                    pos += 1
                    n = (b >> 1) + 1
                    if x + n > w:
                        raise GffError(f"a span past the picture's width {w}")
                    row = y * w + x
                    if b & 1:
                        pixels[row:row + n] = bytes([data[pos]]) * n
                        pos += 1
                    else:
                        if pos + n > len(data):
                            raise GffError("pixels past the data")
                        pixels[row:row + n] = data[pos:pos + n]
                        pos += n
                    mask[row:row + n] = b"\1" * n
                    x += n
                    width -= n
                if last:
                    break
        return Picture(w, h, bytes(pixels), bytes(mask))
    except (IndexError, struct.error):
        raise GffError("picture data ends early") from None


def _bitmap_file(data: bytes, at: int = 0) -> list[Picture]:
    try:
        count = struct.unpack_from("<H", data, at + 4)[0]
        offsets = struct.unpack_from(f"<{count}I", data, at + 6)
    except struct.error:
        raise GffError("a bitmap file's table ends early") from None
    return [_picture(data, at + off) for off in offsets]


def bma_parts(data: bytes) -> list[bytes]:
    """A chunk's bitmap files, each from its own u32 size."""
    out, at = [], 0
    while at + 6 <= len(data):
        size = struct.unpack_from("<I", data, at)[0]
        if size < 6 or at + size > len(data):
            raise GffError(f"a bitmap file of {size} bytes at {at} in a chunk of {len(data)}")
        out.append(bytes(data[at:at + size]))
        at += size
    return out


def decode_bmp(data: bytes) -> list[Picture]:
    """A BMP chunk's pictures."""
    return [p for part in bma_parts(data) for p in _bitmap_file(part)]


def decode_bma(data: bytes) -> list[Picture]:
    """An animation's frames, in order, across its bitmap files."""
    return decode_bmp(data)
