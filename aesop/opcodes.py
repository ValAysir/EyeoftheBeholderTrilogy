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
aesop.opcodes - the SOP bytecode's 88 instructions (0x00-0x57), from DAESOP's
bytecode.def (Mirek Luza, via github.com/psi29a/thirdeye, GPLv3).

Operand kinds, in order: "byte" (1), "word" (2), "long" (4), "import" (2: an
entry of the object's import table), "message" (2: a message number). CASE has
its own layout: a word count, then count * {long value, word target}, then a
word default target.
"""
from __future__ import annotations

from typing import NamedTuple


class Op(NamedTuple):
    code: int
    name: str
    operands: tuple[str, ...]


SIZES = {"byte": 1, "word": 2, "long": 4, "import": 2, "message": 2}

_TABLE = """
00 BRT word|01 BRF word|02 BRA word|03 CASE *|04 PUSH|05 DUP|06 NOT|07 SETB|08 NEG|09 ADD|0A SUB|0B MUL
0C DIV|0D MOD|0E EXP|0F BAND|10 BOR|11 XOR|12 BNOT|13 SHL|14 SHR|15 LT|16 LE|17 EQ|18 NE|19 GE|1A GT
1B INC|1C DEC|1D SHTC byte|1E INTC word|1F LNGC long|20 RCRS import|21 CALL byte|22 SEND byte,message
23 PASS byte|24 JSR word|25 RTS|26 AIM word|27 AIS byte|28 LTBA word|29 LTWA word|2A LTDA word|2B LETA word
2C LAB word|2D LAW word|2E LAD word|2F SAB word|30 SAW word|31 SAD word|32 LABA word|33 LAWA word|34 LADA word
35 SABA word|36 SAWA word|37 SADA word|38 LEAA word|39 LSB word|3A LSW word|3B LSD word|3C SSB word
3D SSW word|3E SSD word|3F LSBA word|40 LSWA word|41 LSDA word|42 SSBA word|43 SSWA word|44 SSDA word
45 LESA word|46 LXB import|47 LXW import|48 LXD import|49 SXB import|4A SXW import|4B SXD import
4C LXBA import|4D LXWA import|4E LXDA import|4F SXBA import|50 SXWA import|51 SXDA import|52 LEXA import
53 SXAS|54 LECA word|55 SOLE|56 END|57 BRK
"""


def _build() -> dict[int, Op]:
    ops = {}
    for item in _TABLE.replace("\n", "|").split("|"):
        parts = item.split()
        if not parts:
            continue
        code, name = int(parts[0], 16), parts[1]
        kinds = tuple(parts[2].split(",")) if len(parts) > 2 and parts[2] != "*" else ()
        ops[code] = Op(code, name, kinds)
    return ops


OPS: dict[int, Op] = _build()
BY_NAME: dict[str, int] = {op.name: code for code, op in OPS.items()}
