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
aesop.objects - AESOP's objects and messages. Ported from Thirdeye
vm/objects.cpp (github.com/psi29a/thirdeye, GPLv3), after RTOBJECT.C/RTLINK.C.

Every code resource is a class. An object is a slot in the object list holding
a class and its statics: the whole parent chain's, base class first (each
class's block after all its ancestors'). A message goes to the lowest class in
the chain with a handler for it (none: -1); PASS sends the current message on
to the parent of the class whose handler is running. Extern variables (another
object's exported statics) are resolved through the exporting class's chain.

    objs = ObjectSystem(res, Interpreter(None, runtime))
    objs.create("start")        # slot + message 0 "create"
"""
from __future__ import annotations

import sys

from aesop.code import CodeResource
from aesop.vm import Context, VmError

MSG_CREATE, MSG_DESTROY, MSG_RESTORE = 0, 1, 2
MAX_DEPTH = 256
MAX_GENERATIONS = 16


class Klass:
    __slots__ = ("name", "number", "code", "static_size", "handlers", "runtime", "externs",
                 "public", "parent", "base")

    def __init__(self, cr: CodeResource) -> None:
        self.name = cr.name
        self.number = cr.number
        self.code = cr.code
        self.static_size = cr.static_size
        self.handlers = cr.handlers
        self.runtime = cr.runtime
        self.externs = cr.externs
        self.public = cr.public
        self.parent = cr.parent_number          # class number, or None
        self.base = 0                           # where this class's statics start in an instance


class ObjectSystem:
    def __init__(self, res, interp) -> None:
        self.res = res
        self.interp = interp
        interp.objects = self
        self._classes: dict[int, Klass] = {}
        self._extern_cache: dict[tuple[int, int], int] = {}
        self.around: dict = {}                 # (step 105) message number -> fn(index, args, proceed)
        self.list: list[int | None] = []        # object index -> class number (None: free)
        self._statics: list[bytearray | None] = []
        self.depth = 0
        self.natives: dict[int, bytearray] = {}   # runtime-owned buffers the scripts can address
        self.running: dict[int, int] = {}         # object index -> handlers of it now running
        if sys.getrecursionlimit() < 6000:
            sys.setrecursionlimit(6000)         # nested SENDs run as nested Python calls

    # ---- classes ----
    def _num(self, name_or_num) -> int:
        if isinstance(name_or_num, int):
            return name_or_num
        num = self.res.find(name_or_num)
        if num is None:
            raise VmError(f"no class named {name_or_num!r}")
        return num

    def cls(self, name_or_num) -> Klass:
        num = self._num(name_or_num)
        k = self._classes.get(num)
        if k is None:
            name = self.res.name(num)
            if self.res.find(name + ".IMPT") is None:
                raise VmError(f"resource {num} ({name!r}) is not a class")
            k = Klass(CodeResource(self.res, name))
            self._classes[num] = k
            if k.parent is not None and self.res.find(self.res.name(k.parent) + ".IMPT") is None:
                k.parent = None
            k.base = sum(c.static_size for c in self._ancestors(k))
        return k

    def has_class(self, name: str) -> bool:
        num = self.res.find(name)
        return num is not None and self.res.find(name + ".IMPT") is not None

    def _ancestors(self, k: Klass) -> list[Klass]:
        out, cur = [], k.parent
        while cur is not None:
            p = self.cls(cur)
            out.append(p)
            cur = p.parent
            if len(out) > MAX_GENERATIONS:
                raise VmError(f"class {k.name}: parent chain too deep")
        return out

    def is_a(self, name_or_num, base) -> bool:
        k, want = self.cls(name_or_num), self._num(base)
        return k.number == want or any(a.number == want for a in self._ancestors(k))

    def static_size(self, name_or_num) -> int:
        k = self.cls(name_or_num)
        return k.base + k.static_size

    def resolve_extern(self, k: Klass, xr: int) -> int:
        key = (k.number, xr)
        off = self._extern_cache.get(key)
        if off is not None:
            return off
        ext = k.externs.get(xr)
        if ext is None:
            raise VmError(f"class {k.name}: no extern import at {xr}")
        tag, src = ext
        cur = src
        while cur is not None:
            c = self.cls(cur)
            if tag in c.public:
                off = c.base + c.public[tag]
                self._extern_cache[key] = off
                return off
            cur = c.parent
        raise VmError(f"unresolved external reference {tag} (class {k.name} -> {src})")

    def _resolve(self, num: int, message: int):
        cur = num
        while cur is not None:
            k = self.cls(cur)
            off = k.handlers.get(message)
            if off is not None:
                return k, off
            cur = k.parent
        return None, None

    # ---- objects ----
    def alloc(self, index: int, name_or_num, data: bytes | None = None) -> int:
        """A slot (index -1: the next one at the end) holding a fresh instance (statics zero,
        or `data`); no message sent. A slot already holding the same class keeps its buffer
        (a handler running on it keeps writing where the object is)."""
        num = self.cls(name_or_num).number
        if index < 0:
            index = len(self.list)
        while index >= len(self.list):
            self.list.append(None)
            self._statics.append(None)
        size = self.static_size(num)
        old = self._statics[index]
        if self.list[index] == num and old is not None and len(old) == size:
            buf = old
            buf[:] = bytes(size)
        else:
            buf = bytearray(size)
        if data:
            buf[:min(size, len(data))] = data[:size]
        self.list[index] = num
        self._statics[index] = buf
        return index

    def drop(self, index: int) -> None:
        """Free a slot without a message (restore_range replacing the world)."""
        if 0 <= index < len(self.list):
            self.list[index] = None

    def create_program(self, index: int, name_or_num) -> int:
        """create_program/create_object: a slot, then "create" (or "restore" if it has none)."""
        i = self.alloc(index, name_or_num)
        num = self.list[i]
        if self._resolve(num, MSG_CREATE)[0] is not None:
            self.send(i, MSG_CREATE, [])
        elif self._resolve(num, MSG_RESTORE)[0] is not None:
            self.send(i, MSG_RESTORE, [])
        return i

    def create(self, name_or_num) -> int:
        return self.create_program(-1, name_or_num)

    def destroy(self, index: int) -> int:
        if self.lookup(index) < 0:
            return -1
        r = self.send(index, MSG_DESTROY, [])
        self.list[index] = None
        return r

    def lookup(self, index: int) -> int:
        return index if 0 <= index < len(self.list) and self.list[index] is not None else -1

    def class_of(self, index: int) -> str | None:
        if self.lookup(index) < 0:
            return None
        return self.res.name(self.list[index])

    def statics(self, index: int) -> bytearray:
        if self.lookup(index) < 0:
            raise VmError(f"no object at {index}")
        return self._statics[index]

    def statics_or_none(self, index: int):
        if self.lookup(index) >= 0:
            return self._statics[index]
        return self.natives.get(index)

    def live(self) -> int:
        return sum(1 for c in self.list if c is not None)

    # ---- messages ----
    def send(self, index: int, message: int, args) -> int:
        if self.lookup(index) < 0:
            return -1
        hook = self.around.get(message) if self.around else None
        if hook is not None:                       # (step 105: our rules around one of EOB3's messages)
            return hook(index, args, lambda: self._send(index, message, args))
        return self._send(index, message, args)

    def wrap(self, message: int, fn) -> None:
        """(our addition) `fn` around a message, and around whatever is around it already: two of
        our parts can watch the same message."""
        inner = self.around.get(message)
        if inner is None:
            self.around[message] = fn
        else:
            self.around[message] = lambda index, args, proceed: fn(index, args, lambda: inner(index, args, proceed))

    def _send(self, index: int, message: int, args) -> int:
        k, off = self._resolve(self.list[index], message)
        if k is None:
            return -1
        return self._run(k, off, index, message, args)

    def pass_up(self, ctx: Context, args) -> int:
        k = ctx.klass
        if k is None or k.parent is None:
            return -1
        k2, off = self._resolve(k.parent, ctx.message)
        if k2 is None:
            return -1
        return self._run(k2, off, ctx.this, ctx.message, args)

    def _run(self, k: Klass, off: int, index: int, message: int, args) -> int:
        if self.depth >= MAX_DEPTH:
            raise VmError(f"messages nested too deep (> {MAX_DEPTH})")
        self.depth += 1
        self.running[index] = self.running.get(index, 0) + 1
        try:
            ctx = Context(k.name, k.code, k.runtime, self._statics[index], k.base, index, message, k)
            return self.interp._handler(ctx, off, list(args))
        finally:
            self.depth -= 1
            left = self.running[index] - 1
            if left:
                self.running[index] = left
            else:
                del self.running[index]
