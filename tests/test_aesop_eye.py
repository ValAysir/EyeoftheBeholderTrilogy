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


"""(EOB3 step E3-3) aesop.eye: EOB3's own built-ins - straight into the game (boot mode CINE)
from our working copy of SAVEGAME: the Quick Start Party restored (kernel and party from
ITEMS.TMP, level 3's objects from LVL03.TMP), the kernel's loop running, the in-game screen
drawn. Saves tests/_out/eob3_ingame.png to look at. Skips without EOB3_DATA (with SAVEGAME)."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
import shutil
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


if not DATA3 or not (Path(DATA3) / "SAVEGAME").is_dir():
    print("skip: EOB3_DATA (with SAVEGAME) not set")
    sys.exit(0)

from aesop.res import ResFile
from aesop.boot import boot, MODE_CINE
from aesop.eye import EyeRuntime, ui_screen, KERNEL
from aesop.savefiles import working_dir
from aesop.headless import HeadlessHost
from _aesop_png import save_indexed

res = ResFile(Path(DATA3) / "EYE.RES")
base = Path(OUT) / "eye"
shutil.rmtree(base, ignore_errors=True)
wd = working_dir(Path(DATA3), base)
made = {}


host = HeadlessHost()


def factory(objects, vm):
    rt = EyeRuntime(res, wd, host=host, record=True)
    rt.attach(objects, vm)
    host.bind(rt, vm)
    made["rt"] = rt
    return rt


r = boot(res, mode=MODE_CINE, max_ops=6_000_000, runtime_factory=factory)
print(f"   frames {host.frames}, presents {host.presents}")
rt = made["rt"]
objs = rt.objects
print(f"   ops {r.ops}, {r.seconds:.2f}s, objects {r.objects}, stopped by {r.stopped_by}; unknown {sorted(rt.unknown)}")
expect("the kernel's loop", r.stopped_by, "budget")
expect("no unported built-ins", sorted(rt.unknown), [])
k = objs.statics(0)
expect("kernel at 0", objs.class_of(0), "kernel")
expect("party at level 3 (7,24) facing east", (k[246], k[243], k[244], k[245]), (3, 7, 24, 1))
pcs = [i for i in range(len(objs.list)) if objs.class_of(i) == "PC"]
names = set()
for i in pcs:
    s = objs.statics(i)
    for n in ("Sir Mikeal", "Stonebeard", "Salina", "Lady Reeya"):
        if n.encode() in s:
            names.add(n)
expect("the party", sorted(names), ["Lady Reeya", "Salina", "Sir Mikeal", "Stonebeard"])
level_objs = sum(1 for i in range(1000, min(2000, len(objs.list))) if objs.lookup(i) >= 0)
expect("level 3's objects", level_objs >= 300, True)
expect("not in a menu", ui_screen(objs), False)
scr = rt.screen
expect("drawn", sum(1 for p in scr.pixels if p) > 30_000, True)
save_indexed(Path(OUT) / "eob3_ingame.png", scr.pixels, scr.palette)
print("saved", Path(OUT) / "eob3_ingame.png")

# helpers: step/distance (Thirdeye's tables: N, E, S, W)
# step_X/Y(coord, facing, move type, distance): type 2 = forward (Thirdeye's DX/DY rows)
expect("step_X forward facing east", rt.call("step_X", [5, 1, 2, 1], None), 6)
expect("step_Y forward facing north", rt.call("step_Y", [5, 0, 2, 1], None), 4)
expect("step wraps", rt.call("step_X", [31, 1, 2, 1], None), 0)
expect("distance", rt.call("distance", [0, 0, 3, 4], None), 5)
expect("seek_direction", [rt.call("seek_direction", [5, 5, x, y], None) for x, y in ((5, 4), (6, 5), (5, 6), (4, 5), (5, 5))],
       [0, 2, 4, 6, -1])
expect("step_FDIR", (rt.call("step_FDIR", [0, 1], None), rt.call("step_FDIR", [0, 3], None)), (3, 1))

# ---- review fixes ----
from aesop.vm import Interpreter
from aesop.objects import ObjectSystem
from aesop.eye import CAMP

# the camp menu counts as a menu (Thirdeye uiScreenActive: camp B:active@0, outtake@1, selecting@5)
o2 = ObjectSystem(res, Interpreter(None, None))
o2.alloc(0, "kernel")
c = o2.alloc(-1, CAMP)
expect("camp closed: dungeon", ui_screen(o2), False)
o2.statics(c)[o2.cls(CAMP).base + 0] = 1
expect("camp open: a menu", ui_screen(o2), True)

# a damaged kernel record doesn't remove the running kernel; a missing level file empties the
# range instead of leaving the old level's objects; file errors answer 0 and are noted
import struct
bad = base / "bad"
shutil.rmtree(bad, ignore_errors=True)
wb = working_dir(Path(DATA3), bad)
d = bytearray((wb / "ITEMS.TMP").read_bytes())
struct.pack_into("<I", d, 3, 60000)                 # slot 0's class: not a class in EYE.RES
(wb / "ITEMS.TMP").write_bytes(bytes(d))
(wb / "LVL04.TMP").unlink()
h2 = HeadlessHost(max_frames=40)
m2 = {}


def factory2(objects, vm):
    rt2 = EyeRuntime(res, wb, host=h2)
    rt2.attach(objects, vm)
    h2.bind(rt2, vm)
    m2["rt"] = rt2
    return rt2


r2 = boot(res, mode=MODE_CINE, max_ops=3_000_000, runtime_factory=factory2)
rt2 = m2["rt"]
expect("bad kernel record: kernel kept, frames go on", (rt2.objects.class_of(0), h2.frames >= 40 or r2.stopped_by),
       ("kernel", True))
expect("bad record noted", any(u.startswith("restore_range/") for u in rt2.unknown), True)
rt2.call("change_level", [3, 4], None)
left = sum(1 for i in range(1000, min(2000, len(rt2.objects.list))) if rt2.objects.lookup(i) >= 0)
expect("missing level file: no old objects left", left, 0)
rt3 = EyeRuntime(res, base / "nowhere")
vm3 = Interpreter(None, rt3)
rt3.attach(ObjectSystem(res, vm3), vm3)
try:
    expect("save into a missing folder: 0", rt3.call("suspend_game", [3], None), 0)
    expect("noted", any(u.startswith("save_range/") for u in rt3.unknown), True)
except Exception as e:                       # noqa: BLE001
    expect("save into a missing folder", type(e).__name__, "no exception")

print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
