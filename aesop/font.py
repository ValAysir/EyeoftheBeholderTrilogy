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
aesop.font - EYE.RES fonts (EOB3 step E3-2). Ported from Thirdeye graphics/font.cpp
(github.com/psi29a/thirdeye, GPLv3).

    AESOP/16 "2." VFX font: "2.\\0\\0", u32 count, u32 height, u32 background,
    u32 offsets[count]; at each offset u32 width, then width*height bytes
    (one per pixel, 0 = no ink).

Every EYE.RES font is this kind (183 "8x8 font", 184 "6x8 font", 185 "Ornate font").
"""
from __future__ import annotations

import struct


class FontError(Exception):
    pass


class Font:
    def __init__(self, data: bytes) -> None:
        if len(data) < 16 or data[:2] != b"2.":
            raise FontError("not an AESOP '2.' font")
        self.count, self.height, self.background = struct.unpack_from("<III", data, 4)
        if not 0 < self.height <= 512:
            raise FontError(f"font height {self.height}")
        self._glyphs: dict[int, tuple[int, int, bytes]] = {}
        for i in range(min(self.count, 256)):
            if 16 + 4 * i + 4 > len(data):
                break
            off = struct.unpack_from("<I", data, 16 + 4 * i)[0]
            if off + 4 > len(data):
                continue
            width = struct.unpack_from("<I", data, off)[0]
            if not 0 < width <= 512:
                continue
            pix = data[off + 4: off + 4 + width * self.height]
            pix = pix + bytes(width * self.height - len(pix))
            self._glyphs[i] = (width, self.height, pix)

    def glyph(self, ch: int):
        """(width, height, pixels) of character ch (pixels: 0 = none), or None."""
        return self._glyphs.get(ch & 0xFF)

    def width(self, ch: int) -> int:
        g = self._glyphs.get(ch & 0xFF)
        return g[0] if g else 0

    def text_width(self, s: str) -> int:
        return sum(self.width(ord(c)) for c in s)
