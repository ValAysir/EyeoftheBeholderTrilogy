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
aesop.code - one SOP code resource (a class): its header, its import table
(runtime functions it calls, extern variables it reads) and its export table
(message handlers, public statics, parent class). Ported from Thirdeye
vm/vm.cpp's header read and engine.cpp's registerClasses
(github.com/psi29a/thirdeye, GPLv3).

Header (14 bytes): u16 static size, u32 .IMPT resource, u32 .EXPT resource,
u32 parent (unreliable: the real parent is the export table's N:PARENT).
"""
from __future__ import annotations

import struct

HEADER = struct.Struct("<HIII")


class CodeResource:
    def __init__(self, res, name: str) -> None:
        num = res.find(name)
        if num is None:
            raise KeyError(name)
        self.name = name
        self.number = num
        self.code: bytes = res.entry(num).data
        self.static_size, self.import_resource, self.export_resource, _parent = HEADER.unpack_from(self.code, 0)
        imp = res.find(name + ".IMPT")
        exp = res.find(name + ".EXPT")
        imports = res.dictionary(imp) if imp is not None else []
        exports = res.dictionary(exp) if exp is not None else []
        # runtime functions: ("C:name", number) by number; the number is RCRS's operand
        self.imports: list[tuple[str, int]] = sorted(((k, int(v)) for k, v in imports if k.startswith("C:")),
                                                     key=lambda kv: kv[1])
        self.runtime: dict[int, str] = {v: k[2:] for k, v in self.imports}
        # extern variables: import offset -> (tag "W:name", the class number that exports it)
        self.externs: dict[int, tuple[str, int]] = {}
        for k, v in imports:
            if len(k) > 2 and k[1] == ":" and k[0] in "BWL" and "," in v:
                off, src = v.split(",", 1)
                self.externs[int(off)] = (k, int(src))
        self.handlers: dict[int, int] = {}
        self.public: dict[str, int] = {}          # "W:name" -> offset in this class's statics
        self.public_array: dict[str, int] = {}    # "W:name" -> element count, for arrays ("229,6")
        self.parent: str | None = None
        self.parent_number: int | None = None
        for k, v in exports:
            if k.startswith("M:"):
                self.handlers[int(k[2:])] = int(v)
            elif k == "N:PARENT":
                self.parent_number = int(v)
                self.parent = res.name(int(v)) or None
            elif len(k) > 2 and k[1] == ":" and k[0] in "BWL":
                off, _, count = v.partition(",")
                self.public[k] = int(off)
                if count:
                    self.public_array[k] = int(count)

    def __repr__(self) -> str:
        return f"CodeResource({self.name!r}, #{self.number}, parent={self.parent!r})"
