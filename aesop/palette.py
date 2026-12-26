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
aesop.palette - EYE.RES palettes. Ported from Thirdeye graphics/palette.cpp
(github.com/psi29a/thirdeye, GPLv3).

    u16 colours, u16 colour array offset, u16 fade offsets[11] (0%, 10% .. 100%),
    then at 26 the colours (3 bytes each, 6-bit VGA values), then the fade tables
    (one byte per colour: the index to use at that fade level).
"""
from __future__ import annotations

import struct

COLOURS_AT = 26


class PaletteError(Exception):
    pass


class Palette:
    def __init__(self, data: bytes) -> None:
        if len(data) < COLOURS_AT:
            raise PaletteError("palette header truncated")
        self.data = data
        self.count, self._colours_at = struct.unpack_from("<HH", data, 0)
        self._fades = struct.unpack_from("<11H", data, 4)
        if COLOURS_AT + 3 * self.count > len(data):
            raise PaletteError("palette colours truncated")

    def rgb(self, i: int) -> tuple[int, int, int]:
        """Colour i as 8-bit RGB (6-bit VGA scaled so 63 -> 255)."""
        o = COLOURS_AT + 3 * i
        r, g, b = self.data[o:o + 3]
        return (r << 2 | r >> 4, g << 2 | g >> 4, b << 2 | b >> 4)

    def vga(self, i: int) -> tuple[int, int, int]:
        """Colour i as stored (6-bit)."""
        o = COLOURS_AT + 3 * i
        return tuple(self.data[o:o + 3])

    def fade(self, level: int) -> bytes:
        """The index table for fade level 0-10 (0%-100%): colour i becomes table[i]."""
        if not 0 <= level <= 10:
            raise IndexError(level)
        o = self._fades[level]
        if o + self.count > len(self.data):
            raise PaletteError(f"fade table {level} truncated")
        return self.data[o:o + self.count]
