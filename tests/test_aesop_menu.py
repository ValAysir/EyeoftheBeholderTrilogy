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


"""(EOB3 step E3-2) aesop.runtime: EYE.RES's start-up runs with the real built-ins (no
window: dispatch_event only dispatches) and draws the title menu - the Title palette,
the menu's pictures and text - then waits for a choice. Saves tests/_out/eob3_title_menu.png
to look at. Skips without EOB3_DATA."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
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
from aesop.palette import Palette
from aesop.boot import boot
from aesop.runtime import Runtime, Relaunch, Quit
from _aesop_png import save_indexed

res = ResFile(Path(DATA3) / "EYE.RES")
made = {}


def factory(objects, vm):
    rt = Runtime(res, record=True)
    rt.attach(objects, vm)
    made["rt"] = rt
    return rt


r = boot(res, max_ops=3_000_000, runtime_factory=factory)
rt = made["rt"]
scr = rt.screen
print(f"   ops {r.ops}, {r.seconds:.2f}s, objects {r.objects}, stopped by {r.stopped_by}; "
      f"unknown {sorted(rt.unknown)}")
expect("waiting for a choice", r.stopped_by, "budget")
pal = Palette(res.entry(334).data)
expect("title palette", [scr.palette[i] for i in range(pal.count)], [pal.rgb(i) for i in range(pal.count)])
expect("something drawn", sum(1 for p in scr.pixels if p) > 20_000, True)
expect("no unported built-ins on the way", sorted(rt.unknown), [])
windows = [(h, rt.events.window(h)) for h in range(2, 256) if rt.events.window(h)]
print("   menu windows:", windows[:12])
expect("menu windows", len(windows) >= 5, True)

# Review Focus 5: too few arguments -> 0, recorded, nothing raised
expect("too few args", rt.call("draw_bitmap", [1], None), 0)
expect("recorded", "draw_bitmap/argc" in rt.unknown, True)
rt.unknown.discard("draw_bitmap/argc")
expect("unknown name answers 0", rt.call("no_such_builtin", [], None), 0)

# Review fix: a wrong kind of resource answers 0 and is noted, never a traceback
for call, label in ((("draw_bitmap", [1, 334, 0, 0, 0]), "draw_bitmap/resource"),
                    (("set_palette", [0, 183]), "set_palette/resource"),
                    (("text_style", [40, 0, 2]), "text_style/resource"),
                    (("visible_bitmap_rect", [0, 0, 0, 0, 0, 0]), "visible_bitmap_rect/resource"),
                    (("draw_bitmap", [1, 60000, 0, 0, 0]), "draw_bitmap/resource")):
    try:
        expect(label + " answers 0", rt.call(*call, None), 0)
        expect(label + " noted", label in rt.unknown, True)
    except Exception as e:                       # noqa: BLE001
        expect(label, type(e).__name__, "no exception")
expect("text_style still sets justify", scr.text[40].justify, 2)
rt.unknown -= {"draw_bitmap/resource", "set_palette/resource", "text_style/resource",
               "visible_bitmap_rect/resource"}

# maths and memory
expect("absv/minv/maxv", (rt.call("absv", [-5], None), rt.call("minv", [3, -2], None),
                          rt.call("maxv", [3, -2], None)), (5, -2, 3))
vals = {rt.call("rnd", [1, 6], None) for _ in range(200)}
expect("rnd range", vals <= set(range(1, 7)) and len(vals) == 6, True)
expect("dice", all(3 <= rt.call("dice", [3, 6, 0], None) <= 18 for _ in range(50)), True)
rt.call("pokemem", [1264, 77], None)
expect("pokemem", rt.call("peekmem", [1264], None), 77)

# launch: the boot mode poked first goes with it
try:
    rt.call("launch", [0, 0], None)
    expect("launch", "no exception", "Relaunch")
except Relaunch as e:
    expect("launch mode", e.mode, 77)
expect("quit is an exception", issubclass(Quit, Exception), True)

save_indexed(Path(OUT) / "eob3_title_menu.png", scr.pixels, scr.palette)
print("saved", Path(OUT) / "eob3_title_menu.png")
print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
