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
aesop.stub - stand-in built-ins for running EYE.RES before the real ones exist
(EOB3 step E3-1): records every call, keeps peekmem/pokemem's memory, makes and
destroys objects through the object system, and answers 0 to everything else
(recording those names in .unknown: the list of what's left to write).
"""
from __future__ import annotations

KNOWN = {"peekmem", "pokemem", "create_program", "create_object", "destroy_object"}


class StubRuntime:
    def __init__(self, mem: dict[int, int] | None = None) -> None:
        self.mem: dict[int, int] = dict(mem or {})
        self.calls: list[tuple[str, tuple[int, ...]]] = []
        self.unknown: set[str] = set()

    def call(self, name: str, args, vm) -> int:
        self.calls.append((name, tuple(args)))
        if name == "peekmem":
            return self.mem.get(args[0], 0)
        if name == "pokemem":
            self.mem[args[0]] = args[1]
            return 0
        objects = getattr(vm, "objects", None) if vm is not None else None
        if name == "create_program" and objects is not None:
            return objects.create_program(args[0], args[1])
        if name == "create_object" and objects is not None:
            return objects.create(args[0])
        if name == "destroy_object" and objects is not None:
            return objects.destroy(args[0])
        self.unknown.add(name)
        return 0
