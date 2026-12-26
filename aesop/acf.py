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
aesop.acf - (EOB3 step E3-7) the films' ACF scripts, as CINE.EXE reads them
(docs/eob3/cine_acf.md).

Little-endian 16-bit words; an instruction's first word is its length in bytes (low byte)
and its opcode (high byte), its arguments the words after. Opcode 0 ends the script.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass


class AcfError(Exception):
    pass


@dataclass(frozen=True)
class Instr:
    op: int
    args: tuple
    at: int            # word index


# CINE.EXE's names (docs/eob3/cine_acf.md) for the opcodes the four films use
NAMES = {
    0: "End", 1: "DeclareFile", 2: "Ignored", 3: "InterruptOn", 4: "InterruptOff",
    5: "NextFrame", 6: "WaitFrame", 7: "Repeat", 8: "FloodFillPageOneAndWait",
    20: "PaletteEntry", 21: "SetPalette",
    40: "LoadBitmap", 41: "FreeBitmap", 42: "DrawBitmap", 43: "ShowBitmaps",
    60: "Pixelate", 63: "FadeSlotsToVal", 64: "FadeToPaletteChunk",
    88: "VerticalVenicianWipe", 90: "HorizontalWipe", 91: "VerticalWipe",
    100: "PlaySong", 127: "ParalaxBitmapsRight",
}


def decode(data: bytes) -> list[Instr]:
    """The script up to and including its opcode 0."""
    out, pos = [], 0
    while True:
        if pos + 2 > len(data):
            raise AcfError(f"no end (opcode 0) by byte {pos}")
        length, op = data[pos], data[pos + 1]
        if length < 2 or length % 2:
            raise AcfError(f"an instruction of {length} bytes at {pos}")
        if pos + length > len(data):
            raise AcfError(f"an instruction at {pos} runs past the script's {len(data)} bytes")
        args = struct.unpack_from(f"<{(length - 2) // 2}H", data, pos + 2)
        out.append(Instr(op, args, pos // 2))
        pos += length
        if op == 0:
            return out
