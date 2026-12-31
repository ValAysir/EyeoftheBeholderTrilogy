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
aesop.vm - the SOP bytecode interpreter. Ported from Thirdeye vm/vm.cpp
(github.com/psi29a/thirdeye, GPLv3), itself after John Miles' RT.ASM.

Values are signed 32-bit. The operand stack's top slot is the accumulator:
constants and loads overwrite it, PUSH opens a new slot, binary operators
pop the right operand into the left. Branches test the top without popping.

Each handler starts with a word: the size of its locals, THIS included. Its
frame lives in `mem` (one byte area for the whole machine, growing down):
locals below the frame pointer (THIS at fptr-2), parameters at fptr+0,
fptr+4, ... so auto offsets are signed (fptr - offset). The operand stack is
a Python list per handler (faster than bytes; no opcode addresses it).

Addresses (LEAA/LESA/LECA/LETA/LEXA) are tagged values: the high nibble is the
space (8 code, 9 stack, 10 static, 11 extern); static and extern addresses
carry the object in bits 14-27 and the offset in bits 0-13.

Static and extern accesses outside an object's statics read 0 and drop
writes, as the DOS engine's heap slack did (Thirdeye's "permissive" seam).
"""
from __future__ import annotations

import struct

CODE, STACK, STATIC, EXTERN = 0x8, 0x9, 0xA, 0xB
STACK_BYTES = 65536
GUARD = 16

_s8 = struct.Struct("<b").unpack_from
_s16 = struct.Struct("<h").unpack_from
_s32 = struct.Struct("<i").unpack_from
_u16 = struct.Struct("<H").unpack_from
_p8 = struct.Struct("<B").pack_into
_p16 = struct.Struct("<H").pack_into
_p32 = struct.Struct("<I").pack_into


class VmError(Exception):
    """Bytecode the interpreter can't run (bad opcode, divide by zero, overflow...)."""


class OpBudget(Exception):
    """The run went past its op budget (Interpreter.max_ops)."""


def wrap(x: int) -> int:
    return ((x + 0x80000000) & 0xFFFFFFFF) - 0x80000000


def make_addr(space: int, offset: int, obj: int = 0) -> int:
    if space in (STATIC, EXTERN):
        if not (0 <= offset <= 0x3FFF and 0 <= obj <= 0x3FFF):
            raise VmError(f"static/extern address out of range (offset {offset}, object {obj})")
        return wrap(space << 28 | obj << 14 | offset)
    return wrap(space << 28 | (offset & 0x0FFFFFFF))


def decode_addr(v: int) -> tuple[int, int, int]:
    """(space, offset, object) of a tagged address; space 0 if it isn't one."""
    u = v & 0xFFFFFFFF
    space = u >> 28
    if space in (CODE, STACK):
        return space, u & 0x0FFFFFFF, 0
    if space in (STATIC, EXTERN):
        return space, u & 0x3FFF, (u >> 14) & 0x3FFF
    return 0, 0, 0


class Context:
    """What a running handler knows about where it runs (None parts for raw code)."""
    __slots__ = ("name", "code", "runtime", "statics", "static_base", "this", "message", "klass")

    def __init__(self, name="code", code=b"", runtime=None, statics=None, static_base=0, this=0,
                 message=-1, klass=None):
        self.name, self.code, self.runtime = name, code, runtime or {}
        self.statics, self.static_base, self.this = statics, static_base, this
        self.message, self.klass = message, klass


class Interpreter:
    def __init__(self, objects, runtime, max_ops: int | None = None) -> None:
        self.objects = objects
        self.runtime = runtime
        self.max_ops = max_ops
        self.ops = 0
        self.mem = bytearray(STACK_BYTES + GUARD)
        self.top = STACK_BYTES
        self.current: Context | None = None

    # ---- entry points ----
    def execute(self, code: bytes, start: int = 0, this: int = 0, args=(), ctx: Context | None = None) -> int:
        """Run the handler at `start` (its locals word first) to END; the top of stack."""
        if ctx is None:
            ctx = Context(code=code, this=this)
        return self._handler(ctx, start, list(args))

    def _handler(self, ctx: Context, start: int, args: list) -> int:
        code = ctx.code
        if start + 2 > len(code):
            raise VmError(f"{ctx.name}: handler at {start} is outside the code")
        auto = _u16(code, start)[0]
        saved_top, saved_ctx = self.top, self.current
        fptr = self._frame(auto, args, ctx.this)
        self.current = ctx
        try:
            return self._run(ctx, start + 2, fptr)
        finally:
            self.top, self.current = saved_top, saved_ctx

    def _frame(self, auto: int, args, this: int) -> int:
        size = auto + 4 * len(args) + GUARD
        base = self.top - size
        if base < 0:
            raise VmError("stack overflow (handlers nested too deep)")
        mem = self.mem
        mem[base:base + size] = bytes(size)
        fptr = base + auto
        for i, a in enumerate(args):
            _p32(mem, fptr + 4 * i, a & 0xFFFFFFFF)
        if auto >= 2:
            _p16(mem, fptr - 2, this & 0xFFFF)
        self.top = base
        return fptr

    # ---- memory helpers for the runtime ----
    def read_string(self, addr: int, limit: int = 256) -> str:
        """The NUL-terminated string a tagged address points at ('' if none)."""
        space, off, obj = decode_addr(addr)
        out = bytearray()
        if space == CODE:
            code = self.current.code if self.current else b""
            if off < 14:
                return ""
            while off < len(code) and code[off] and len(out) < limit:
                out.append(code[off])
                off += 1
        elif space == STACK:
            mem = self.mem
            while off < len(mem) and mem[off] and len(out) < limit:
                out.append(mem[off])
                off += 1
        elif space in (STATIC, EXTERN) and self.objects is not None:
            s = self.objects.statics_or_none(obj)
            while s is not None and off < len(s) and s[off] and len(out) < limit:
                out.append(s[off])
                off += 1
        return out.decode("latin-1")

    def read_bytes(self, addr: int, n: int) -> bytes | None:
        """n bytes where a tagged address points (statics, externs, the stack, code); None if
        they aren't all there."""
        space, off, obj = decode_addr(addr)
        if space == STACK:
            src = self.mem
        elif space == CODE:
            src = self.current.code if self.current else b""
        elif space in (STATIC, EXTERN) and self.objects is not None:
            src = self.objects.statics_or_none(obj)
        else:
            return None
        if src is None or off < 0 or off + n > len(src):
            return None
        return bytes(src[off:off + n])

    def write_bytes(self, addr: int, data: bytes) -> bool:
        """Write bytes where a tagged address points (statics, externs, the stack); False if
        it points nowhere writable (code, a dead object, out of range)."""
        space, off, obj = decode_addr(addr)
        if space == STACK:
            if 0 <= off and off + len(data) <= len(self.mem):
                self.mem[off:off + len(data)] = data
                return True
            return False
        if space in (STATIC, EXTERN) and self.objects is not None:
            s = self.objects.statics_or_none(obj)
            if s is not None and 0 <= off and off + len(data) <= len(s):
                s[off:off + len(data)] = data
                return True
        return False

    # ---- the dispatch loop ----
    def _run(self, ctx: Context, pc: int, fptr: int) -> int:  # noqa: C901 (one loop, on purpose: speed)
        code = ctx.code
        mem = self.mem
        S = ctx.statics
        sb = ctx.static_base
        objects = self.objects
        st = [0]
        calls = []                                   # JSR returns: (pc, fptr, top, depth)
        limit = (self.max_ops - self.ops) if self.max_ops is not None else 1 << 62
        n = 0
        ncode = len(code)
        try:
            while True:
                n += 1
                if n > limit:
                    self.ops += n
                    n = 0
                    raise OpBudget(f"{ctx.name}: over {self.max_ops} ops at offset {pc}")
                at = pc
                if pc >= ncode:
                    raise VmError(f"{ctx.name}: ran past the end of the code at offset {pc}")
                op = code[pc]
                pc += 1
                # most frequent first (counted over EYE.RES)
                if op == 0x04:                                    # PUSH
                    st.append(0)
                elif op == 0x1D:                                  # SHTC
                    st[-1] = code[pc]; pc += 1
                elif op == 0x2D:                                  # LAW
                    st[-1] = _s16(mem, fptr - _s16(code, pc)[0])[0]; pc += 2
                elif op == 0x20:                                  # RCRS
                    st[-1] = _u16(code, pc)[0]; pc += 2
                elif op == 0x21:                                  # CALL
                    argc = code[pc]; pc += 1
                    args = st[len(st) - argc:] if argc else []
                    if argc:
                        del st[len(st) - argc:]
                    handle = st[-1]
                    name = ctx.runtime.get(handle) or f"fn#{handle}"
                    if self.runtime is None:
                        raise VmError(f"{ctx.name}: runtime function {name} called at offset {at}, "
                                      "but no runtime is wired in")
                    self.ops += n; n = 0
                    r = self.runtime.call(name, args, self)
                    limit = (self.max_ops - self.ops) if self.max_ops is not None else 1 << 62
                    st[-1] = wrap(int(r or 0))
                elif op == 0x02:                                  # BRA
                    pc = _u16(code, pc)[0]
                elif op == 0x01:                                  # BRF
                    pc = _u16(code, pc)[0] if st[-1] == 0 else pc + 2
                elif op == 0x30:                                  # SAW
                    _p16(mem, fptr - _s16(code, pc)[0], st[-1] & 0xFFFF); pc += 2
                elif op == 0x1E:                                  # INTC
                    st[-1] = _u16(code, pc)[0]; pc += 2
                elif op == 0x56:                                  # END
                    return st[-1]
                elif op == 0x27:                                  # AIS
                    sh = code[pc]; pc += 1
                    i = st.pop()
                    st[-1] = wrap(st[-1] + (i << sh))
                elif op == 0x22:                                  # SEND
                    argc = code[pc]
                    msg = _u16(code, pc + 1)[0]
                    pc += 3
                    args = st[len(st) - argc:] if argc else []
                    if argc:
                        del st[len(st) - argc:]
                    if objects is None:
                        raise VmError(f"{ctx.name}: SEND at offset {at} but no object system")
                    self.ops += n; n = 0
                    r = objects.send(st[-1], msg, args)
                    limit = (self.max_ops - self.ops) if self.max_ops is not None else 1 << 62
                    st[-1] = wrap(r)
                elif op == 0x2E:                                  # LAD
                    st[-1] = _s32(mem, fptr - _s16(code, pc)[0])[0]; pc += 2
                elif op == 0x08:                                  # NEG
                    st[-1] = wrap(-st[-1])
                elif op == 0x00:                                  # BRT
                    pc = _u16(code, pc)[0] if st[-1] != 0 else pc + 2
                elif op == 0x17:                                  # EQ
                    r = st.pop(); st[-1] = 1 if st[-1] == r else 0
                elif op in (0x39, 0x3A, 0x3B, 0x3F, 0x40, 0x41):  # LSB LSW LSD LSBA LSWA LSDA
                    off = _u16(code, pc)[0]; pc += 2
                    if op >= 0x3F:
                        off += st[-1]
                    size = (1, 2, 4)[(op - 0x39) % 3]
                    st[-1] = self._sload(S, sb + off, size)
                elif op in (0x3C, 0x3D, 0x3E):                    # SSB SSW SSD (no pop)
                    off = _u16(code, pc)[0]; pc += 2
                    self._sstore(S, sb + off, op - 0x3C, st[-1])
                elif op in (0x42, 0x43, 0x44):                    # SSBA SSWA SSDA (leave the data)
                    off = _u16(code, pc)[0]; pc += 2
                    data = st.pop()
                    self._sstore(S, sb + off + st[-1], op - 0x42, data)
                    st[-1] = data
                elif op == 0x2C:                                  # LAB
                    st[-1] = _s8(mem, fptr - _s16(code, pc)[0])[0]; pc += 2
                elif op == 0x2F:                                  # SAB
                    _p8(mem, fptr - _s16(code, pc)[0], st[-1] & 0xFF); pc += 2
                elif op == 0x31:                                  # SAD
                    _p32(mem, fptr - _s16(code, pc)[0], st[-1] & 0xFFFFFFFF); pc += 2
                elif 0x46 <= op <= 0x51:                          # extern scalars/arrays
                    xr = _u16(code, pc)[0]; pc += 2
                    k = op - 0x46                                 # 0-2 L, 3-5 S, 6-8 LA, 9-11 SA
                    size = (1, 2, 4)[k % 3]
                    data = st.pop() if k in (3, 4, 5, 9, 10, 11) else None
                    u = st[-1] & 0xFFFFFFFF
                    obj, extra = (u & 0xFFFF, u >> 16) if k >= 6 else (u & 0xFFFF, 0)
                    target = self._extern(ctx, obj, xr)
                    if data is None:
                        st[-1] = self._sload(target, self._xoff(ctx, xr) + extra, size) if target is not None else 0
                    else:
                        if target is not None:
                            self._sstore(target, self._xoff(ctx, xr) + extra, k % 3, data)
                        st[-1] = data
                elif 0x09 <= op <= 0x1A and op != 0x12:           # binary operators
                    r = st.pop()
                    l = st[-1]
                    if op == 0x09:
                        v = l + r
                    elif op == 0x0A:
                        v = l - r
                    elif op == 0x0B:
                        v = l * r
                    elif op == 0x0C or op == 0x0D:
                        if r == 0:
                            raise VmError(f"{ctx.name}: {'divide' if op == 0x0C else 'modulo'} by zero "
                                          f"at offset {at}")
                        q = abs(l) // abs(r)
                        if (l < 0) != (r < 0):
                            q = -q
                        v = q if op == 0x0C else l - q * r
                    elif op == 0x0E:
                        v = 1
                        for _ in range(max(0, r)):
                            v = wrap(v * l)
                    elif op == 0x0F:
                        v = l & r
                    elif op == 0x10:
                        v = l | r
                    elif op == 0x11:
                        v = l ^ r
                    elif op == 0x13:
                        v = l << (r & 31)
                    elif op == 0x14:
                        v = (l & 0xFFFFFFFF) >> (r & 31)
                    elif op == 0x15:
                        v = 1 if l < r else 0
                    elif op == 0x16:
                        v = 1 if l <= r else 0
                    elif op == 0x18:
                        v = 1 if l != r else 0
                    elif op == 0x19:
                        v = 1 if l >= r else 0
                    else:                                         # 0x1A GT (0x17 EQ is above)
                        v = 1 if l > r else 0
                    st[-1] = wrap(v)
                elif op == 0x06:                                  # NOT
                    st[-1] = 1 if st[-1] == 0 else 0
                elif op == 0x07:                                  # SETB
                    st[-1] = 1 if st[-1] != 0 else 0
                elif op == 0x1B:                                  # INC
                    st[-1] = wrap(st[-1] + 1)
                elif op == 0x1C:                                  # DEC
                    st[-1] = wrap(st[-1] - 1)
                elif op == 0x05:                                  # DUP
                    st.append(st[-1])
                elif op == 0x1F:                                  # LNGC
                    st[-1] = _s32(code, pc)[0]; pc += 4
                elif op == 0x03:                                  # CASE
                    sel = st[-1]
                    count = _u16(code, pc)[0]; pc += 2
                    target = None
                    for _ in range(count):
                        if target is None and _s32(code, pc)[0] == sel:
                            target = _u16(code, pc + 4)[0]
                        pc += 6
                    pc = target if target is not None else _u16(code, pc)[0]
                elif op in (0x28, 0x29, 0x2A):                    # LTBA LTWA LTDA
                    off = _u16(code, pc)[0] + st[-1]; pc += 2
                    size = (1, 2, 4)[op - 0x28]
                    if not 0 <= off <= ncode - size:
                        raise VmError(f"{ctx.name}: table read outside the code at offset {at}")
                    st[-1] = (_s8, _s16, _s32)[op - 0x28](code, off)[0]
                elif op == 0x2B or op == 0x54:                    # LETA LECA
                    st[-1] = make_addr(CODE, _u16(code, pc)[0]); pc += 2
                elif op in (0x32, 0x33, 0x34):                    # LABA LAWA LADA
                    p = fptr - _s16(code, pc)[0] + st[-1]; pc += 2
                    self._stack_check(p, (1, 2, 4)[op - 0x32], ctx, at)
                    st[-1] = (_s8, _s16, _s32)[op - 0x32](mem, p)[0]
                elif op in (0x35, 0x36, 0x37):                    # SABA SAWA SADA
                    o = _s16(code, pc)[0]; pc += 2
                    data = st.pop()
                    p = fptr - o + st[-1]
                    size = (1, 2, 4)[op - 0x35]
                    self._stack_check(p, size, ctx, at)
                    (_p8, _p16, _p32)[op - 0x35](mem, p, data & (0xFF, 0xFFFF, 0xFFFFFFFF)[op - 0x35])
                    st[-1] = data
                elif op == 0x38:                                  # LEAA
                    st[-1] = make_addr(STACK, fptr - _s16(code, pc)[0]); pc += 2
                elif op == 0x45:                                  # LESA
                    st[-1] = make_addr(STATIC, sb + _u16(code, pc)[0], ctx.this); pc += 2
                elif op == 0x52:                                  # LEXA
                    xr = _u16(code, pc)[0]; pc += 2
                    st[-1] = make_addr(EXTERN, self._xoff(ctx, xr), st[-1] & 0xFFFF)
                elif op == 0x53:                                  # SXAS
                    i = st.pop()
                    st[-1] = wrap((st[-1] & 0xFFFF) | (i & 0xFFFF) << 16)
                elif op == 0x26:                                  # AIM
                    w = _u16(code, pc)[0]; pc += 2
                    i = st.pop()
                    st[-1] = wrap(st[-1] + i * w)
                elif op == 0x24:                                  # JSR
                    target = _u16(code, pc)[0]; pc += 2
                    if target + 2 > ncode:
                        raise VmError(f"{ctx.name}: JSR outside the code at offset {at}")
                    calls.append((pc, fptr, self.top, len(st)))
                    fptr = self._frame(_u16(code, target)[0], (), ctx.this)
                    st.append(0)
                    pc = target + 2
                elif op == 0x25:                                  # RTS
                    if not calls:
                        raise VmError(f"{ctx.name}: RTS without JSR at offset {at}")
                    ret = st[-1]
                    pc, fptr, self.top, depth = calls.pop()
                    del st[depth:]
                    st[-1] = ret                                  # (our fix: over the top, as a CALL's result; one
                                                                  #  more left the off hand's recovery on the main)
                elif op == 0x23:                                  # PASS
                    argc = code[pc]; pc += 1
                    args = st[len(st) - argc:] if argc else []
                    if argc:
                        del st[len(st) - argc:]
                    if objects is None:
                        raise VmError(f"{ctx.name}: PASS at offset {at} but no object system")
                    self.ops += n; n = 0
                    r = objects.pass_up(ctx, args)
                    limit = (self.max_ops - self.ops) if self.max_ops is not None else 1 << 62
                    st[-1] = wrap(r)
                elif op == 0x55:                                  # SOLE
                    st[-1] = objects.lookup(st[-1] & 0xFFFF) if objects is not None else -1
                elif op == 0x12:                                  # BNOT
                    st[-1] = ~st[-1]
                elif op == 0x57:                                  # BRK: the debugger hook, a no-op
                    pass
                else:
                    raise VmError(f"{ctx.name}: invalid opcode 0x{op:02x} at offset {at}")
        except (struct.error, IndexError) as err:
            raise VmError(f"{ctx.name}: bad memory access at offset {at} ({err})") from err
        finally:
            self.ops += n

    # ---- statics and externs ----
    @staticmethod
    def _sload(S, off: int, size: int) -> int:
        if S is None or off < 0 or off + size > len(S):
            return 0
        if size == 1:
            return _s8(S, off)[0]
        if size == 2:
            return _s16(S, off)[0]
        return _s32(S, off)[0]

    @staticmethod
    def _sstore(S, off: int, kind: int, value: int) -> None:
        size = (1, 2, 4)[kind]
        if S is None or off < 0 or off + size > len(S):
            return
        (_p8, _p16, _p32)[kind](S, off, value & (0xFF, 0xFFFF, 0xFFFFFFFF)[kind])

    def _extern(self, ctx: Context, obj: int, xr: int):
        if self.objects is None:
            raise VmError(f"{ctx.name}: extern access but no object system")
        return self.objects.statics_or_none(obj)

    def _xoff(self, ctx: Context, xr: int) -> int:
        if self.objects is None or ctx.klass is None:
            raise VmError(f"{ctx.name}: extern access but no object system")
        return self.objects.resolve_extern(ctx.klass, xr)

    def _stack_check(self, p: int, size: int, ctx: Context, at: int) -> None:
        if p < 0 or p + size > len(self.mem):
            raise VmError(f"{ctx.name}: stack access out of range at offset {at}")
