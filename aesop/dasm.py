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
aesop.dasm - disassembles a code resource the way DAESOP does (Mirek Luza's
dasm.cpp, via github.com/psi29a/thirdeye, GPLv3): walking from each message
handler (whose first two bytes are its locals' size), each JSR target (the
same) and each branch/CASE target, straight on until BRA, END or RTS. Bytes
no walk reaches are data (inline strings for LECA, tables for LTBA & co.),
listed one per DB line.
"""
from __future__ import annotations

import struct
from typing import NamedTuple

from aesop.opcodes import OPS, SIZES

CODE_START = 14
_BRANCH = {0x00, 0x01, 0x02}
_TABLES = {0x28, 0x29, 0x2A, 0x2B}        # LTBA LTWA LTDA LETA: their word is a table in the code
_STOPS = {0x02, 0x56, 0x25}               # BRA END RTS
CASE, JSR = 0x03, 0x24


class Line(NamedTuple):
    offset: int
    raw: bytes
    mnemonic: str
    operands: tuple


class DasmError(Exception):
    pass


def instruction(code: bytes, at: int) -> list[Line]:
    """The line(s) of the instruction at `at` (a CASE gives its entries and default as more lines)."""
    op = OPS.get(code[at])
    if op is None:
        raise DasmError(f"no instruction 0x{code[at]:02x} at {at}")
    if op.code == CASE:
        count = struct.unpack_from("<H", code, at + 1)[0]
        out = [Line(at, code[at:at + 3], "CASE", (count,))]
        p = at + 3
        for _ in range(count):
            value, target = struct.unpack_from("<iH", code, p)
            out.append(Line(p, code[p:p + 6], "CASE_ENTRY", (value, target)))
            p += 6
        out.append(Line(p, code[p:p + 2], "CASE_DEFAULT", struct.unpack_from("<H", code, p)))
        if p + 2 > len(code):
            raise DasmError(f"CASE at {at} runs past the end")
        return out
    p, values = at + 1, []
    for kind in op.operands:
        n = SIZES[kind]
        if p + n > len(code):
            raise DasmError(f"{op.name} at {at} runs past the end")
        if kind == "byte":
            values.append(code[p])
        elif kind == "long":
            values.append(struct.unpack_from("<i", code, p)[0])
        else:
            values.append(struct.unpack_from("<H", code, p)[0])
        p += n
    return [Line(at, code[at:p], op.name, tuple(values))]


def disassemble(cr) -> list[Line]:
    code = cr.code
    n = len(code)
    done = bytearray(n)                   # 1: instruction bytes, 2: a handler's/procedure's locals word
    tables: set[int] = set()
    lines: dict[int, list[Line]] = {}
    todo: list[tuple[int, bool]] = [(off, True) for off in sorted(cr.handlers.values())]

    while todo:
        at, framed = todo.pop(0)
        if not (0 <= at < n) or done[at]:
            continue
        if framed:
            done[at:at + 2] = b"\x02\x02"
            at += 2
        while at < n and not done[at] and at not in tables:
            ls = instruction(code, at)
            last = ls[-1]
            end = last.offset + len(last.raw)
            first = ls[0]
            c = code[at]
            if c in _BRANCH:
                todo.append((first.operands[0], False))
            elif c == JSR:
                todo.append((first.operands[0], True))
            elif c == CASE:
                todo.extend((l.operands[-1], False) for l in ls[1:])
            elif c in _TABLES:
                tables.add(first.operands[0])
            lines[at] = ls
            done[at:end] = b"\x01" * (end - at)
            if c in _STOPS:
                break
            at = end

    out: list[Line] = []
    at = CODE_START
    while at < n:
        if at in lines:
            out.extend(lines[at])
            last = lines[at][-1]
            at = last.offset + len(last.raw)
        elif done[at] == 2:
            at += 1
        else:
            out.append(Line(at, code[at:at + 1], "DB", (code[at],)))
            at += 1
    return out
