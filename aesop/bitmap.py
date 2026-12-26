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
aesop.bitmap - EYE.RES pictures: AESOP/16 "1.10" VFX shape tables. Ported from
Thirdeye graphics/bitmap.cpp (github.com/psi29a/thirdeye, GPLv3).

    "1.10", u32 count, count * {u32 offset, u32 colour}; at each offset a 24-byte
    header (u16 height-1, u16 width-1, ...) and the rows: 0 = end of row,
    1 = skip the next byte's count of transparent pixels, even n = run of n>>1
    copies of the next byte, odd n = n>>1 literal bytes.

decode_masked gives the pixels (palette indices) and a mask (1 = painted): a
painted pixel can be index 0, so the mask is what marks transparency.
"""
from __future__ import annotations

import struct


class BitmapError(Exception):
    pass


class Shapes:
    def __init__(self, data: bytes) -> None:
        if len(data) < 8 or data[:4] != b"1.10":
            raise BitmapError("not a 1.10 shape table")
        self.data = data
        self.count = struct.unpack_from("<I", data, 4)[0]
        if 8 + 8 * self.count > len(data):
            raise BitmapError("shape directory runs past the end")
        self._offsets = [struct.unpack_from("<I", data, 8 + 8 * i)[0] for i in range(self.count)]

    def _check(self, i: int) -> int:
        if not 0 <= i < self.count:
            raise IndexError(f"shape {i} of {self.count}")
        off = self._offsets[i]
        if off + 24 > len(self.data):
            raise BitmapError(f"shape {i} runs past the end")
        return off

    def size(self, i: int) -> tuple[int, int]:
        off = self._check(i)
        h, w = struct.unpack_from("<HH", self.data, off)
        return w + 1, h + 1

    def decode(self, i: int) -> bytes:
        return self.decode_masked(i)[0]

    def decode_masked(self, i: int) -> tuple[bytes, bytes]:
        off = self._check(i)
        w, h = self.size(i)
        px = bytearray(w * h)
        mask = bytearray(w * h)
        d = self.data
        pos, end = off + 24, len(d)
        for y in range(h):
            if pos >= end:
                break
            x, row = 0, y * w
            while pos < end:
                m = d[pos]
                pos += 1
                if m == 0:
                    break
                if m == 1:
                    if pos >= end:
                        break
                    x += d[pos]
                    pos += 1
                    continue
                n = m >> 1
                if m & 1:                                 # literal pixels
                    take = d[pos:pos + n]
                    pos += len(take)
                    keep = max(0, min(len(take), w - x))
                    px[row + x:row + x + keep] = take[:keep]
                    mask[row + x:row + x + keep] = b"\x01" * keep
                    x += len(take)
                else:                                     # a run of one pixel
                    if pos >= end:
                        break
                    keep = max(0, min(n, w - x))
                    px[row + x:row + x + keep] = bytes((d[pos],)) * keep
                    mask[row + x:row + x + keep] = b"\x01" * keep
                    pos += 1
                    x += n
        return bytes(px), bytes(mask)
