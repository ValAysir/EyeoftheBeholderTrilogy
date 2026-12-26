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


"""(EOB3 step E3-1) aesop.boot: EYE.RES's start-up code runs from the "start" object with
stand-in built-ins, through the original's opening sequence for the title menu.
Skips without EOB3_DATA."""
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


if not DATA3:
    print("skip: EOB3_DATA not set")
    sys.exit(0)

from aesop.res import ResFile
from aesop.boot import boot, MODE_INTR
from aesop.stub import StubRuntime

res = ResFile(Path(DATA3) / "EYE.RES")
r = boot(res, max_ops=200_000)
expect("prefix", r.calls[:7], [("peekmem", (1264,)), ("pokemem", (1264, 0)), ("init_sound", (0,)),
       ("init_graphics", ()), ("init_interface", ()), ("set_palette", (0, 334)),
       ("create_program", (-1, 1322))])
# the menu's own "create" runs inside create_program, so start's next call comes after the menu's
names = [c[0] for c in r.calls]
expect("menu draws, then start flushes input", ("set_mouse_pointer" in names[7:names.index("flush_input_events")],
       names.index("flush_input_events") > 7), (True, True))
expect("main menu object", r.menu_class, "main menu")
expect("ran on", r.ops > 1000, True)
expect("stops", r.stopped_by in ("end", "budget"), True)                     # Review Focus 2
expect("objects made", r.objects >= 2, True)
print(f"   ops {r.ops}, {r.seconds:.3f}s, objects {r.objects}, stopped by {r.stopped_by}, "
      f"{len(r.calls)} calls; unknown: {sorted(r.unknown)[:40]}")

# Review Focus 3: a built-in the stand-in doesn't know is recorded and answers 0
stub = StubRuntime()
expect("unknown answers 0", stub.call("no_such_function", [1, 2], None), 0)
expect("unknown recorded", ("no_such_function" in stub.unknown, stub.calls[-1]),
       (True, ("no_such_function", (1, 2))))
expect("peekmem/pokemem", (stub.call("pokemem", [5, 9], None), stub.call("peekmem", [5], None)), (0, 9))

# the budget stops a run that never ends, quickly
r2 = boot(res, max_ops=5_000)
expect("small budget", (r2.stopped_by, r2.ops <= 5_001), ("budget", True))
expect("mode", MODE_INTR, 0x494E5452)

print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
