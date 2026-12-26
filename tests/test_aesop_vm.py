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


"""(EOB3 step E3-1) aesop.vm/objects: the interpreter's arithmetic, branches, CASE, JSR/RTS
on hand-made bytecode (each handler starts with its 2-byte locals size), errors that name
the offset, and real EYE.RES objects (create, send, class). The real-object part skips
without EOB3_DATA."""
from _env import SRC, DATA3  # (paths: see _env.py)
import sys
from pathlib import Path

sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if ok or len(repr(got)) < 300 else repr(got)[:300],
          "" if ok else f"(wanted {want!r})"[:400])


from aesop.vm import Interpreter, VmError, OpBudget

run = lambda b: Interpreter(None, None).execute(bytes(b))
H = [2, 0]                                    # a handler's header: 2 bytes of locals (THIS)
expect("sub", run(H + [0x1d, 7, 0x04, 0x1d, 2, 0x0a, 0x56]), 5)
expect("div trunc", run(H + [0x1d, 7, 0x08, 0x04, 0x1d, 2, 0x0c, 0x56]), -3)
expect("mod sign", run(H + [0x1d, 7, 0x08, 0x04, 0x1d, 2, 0x0d, 0x56]), -1)
expect("wrap", run(H + [0x1f, 0xff, 0xff, 0xff, 0x7f, 0x1b, 0x56]), -2 ** 31)
expect("mul wrap", run(H + [0x1f, 0, 0, 1, 0, 0x04, 0x1f, 0, 0, 1, 0, 0x0b, 0x56]), 0)
expect("shr logical", run(H + [0x1d, 1, 0x08, 0x04, 0x1d, 28, 0x14, 0x56]), 15)
expect("cmp signed", run(H + [0x1d, 1, 0x08, 0x04, 0x1d, 1, 0x15, 0x56]), 1)
expect("brf", run(H + [0x1d, 0, 0x01, 10, 0, 0x1d, 1, 0x56, 0x1d, 2, 0x56]), 2)
expect("brt keeps value", run(H + [0x1d, 3, 0x00, 7, 0, 0x56, 0x56]), 3)
case = H + [0x1d, 5, 0x03, 2, 0, 4, 0, 0, 0, 24, 0, 5, 0, 0, 0, 27, 0, 21, 0,
            0x1d, 9, 0x56, 0x1d, 1, 0x56, 0x1d, 2, 0x56]
expect("case match", run(case), 2)
case[3] = 6
expect("case default", run(case), 9)
expect("jsr/rts", run(H + [0x24, 6, 0, 0x56, 2, 0, 0x1d, 4, 0x25]), 4)
expect("locals", run([6, 0, 0x1d, 42, 0x30, 4, 0, 0x04, 0x2d, 4, 0, 0x56]), 42)
expect("locals start zero", run([6, 0, 0x2e, 6, 0, 0x56]), 0)
for label, code in (("div0", H + [0x1d, 1, 0x04, 0x1d, 0, 0x0c, 0x56]),     # Review Focus 4
                    ("mod0", H + [0x1d, 1, 0x04, 0x1d, 0, 0x0d, 0x56])):
    try:
        run(code)
        expect(label, "no error", "VmError")
    except VmError as e:
        expect(label + " names offset", "offset 7" in str(e), True)
try:
    run(H + [0x58])
    expect("bad opcode", "no error", "VmError")
except VmError as e:
    expect("bad opcode", "0x58" in str(e), True)
vm = Interpreter(None, None, max_ops=1000)
try:
    vm.execute(bytes(H + [0x02, 2, 0]))                    # BRA to itself
    expect("budget", "no error", "OpBudget")
except OpBudget:
    expect("budget", vm.ops, 1001)

if DATA3:
    from aesop.res import ResFile
    from aesop.objects import ObjectSystem

    class Stop(Exception):
        pass

    class Recorder:
        def __init__(self):
            self.calls = []

        def call(self, name, args, ctx):
            self.calls.append((name, tuple(args)))
            if name == "pokemem":
                raise Stop
            return 0

    res = ResFile(Path(DATA3) / "EYE.RES")
    rec = Recorder()
    objs = ObjectSystem(res, Interpreter(None, rec))
    try:
        objs.create("start")
        expect("start ran", "no stop", "Stop")
    except Stop:
        pass
    expect("start's first call", rec.calls, [("peekmem", (1264,)), ("pokemem", (1264, 0))])
    expect("class", objs.class_of(0), "start")
    expect("unknown message", objs.send(0, 9999, []), -1)
    expect("dead object", objs.send(77, 0, []), -1)
    k = objs.alloc(-1, "kernel")
    expect("kernel statics", len(objs.statics(k)) >= 252, True)
    axe = objs.alloc(-1, "axe")
    expect("axe's chain", [n for n in ("axe", "weapons", "arms", "items", "entities") if objs.is_a("axe", n)],
           ["axe", "weapons", "arms", "items", "entities"])
    expect("axe inherits its chain's statics", len(objs.statics(axe)),
           sum(objs.cls(n).static_size for n in ("axe", "weapons", "arms", "items", "entities")))
    expect("base class first", (objs.cls("entities").base, objs.cls("items").base, objs.cls("arms").base),
           (0, 10, 12))
else:
    print("skip: EOB3_DATA not set (real objects)")

print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
