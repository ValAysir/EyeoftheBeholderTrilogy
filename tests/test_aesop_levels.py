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


"""(EOB3 step E3-3) Every EOB3 level: the party put beside each level's first stairs or
teleporter (the kernel's place in a working ITEMS.TMP), booted straight in - the level's objects
load, the view draws, nothing unknown, no script error. Then a real trip: the graveyard's trail
to the forest, walked and answered "Yes" (the scripts' own change_level). The install's
SAVEGAME is unchanged afterwards. Skips without EOB3_DATA (with SAVEGAME)."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
import hashlib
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
from aesop.eye import EyeRuntime
from aesop.savefiles import working_dir, read_range
from aesop.headless import HeadlessHost
from _aesop_png import save_indexed

res = ResFile(Path(DATA3) / "EYE.RES")
SG = Path(DATA3) / "SAVEGAME"
fingerprint = lambda: {f.name: hashlib.sha1(f.read_bytes()).hexdigest() for f in SG.iterdir()}
before = fingerprint()
KERNEL_AT = 9                  # ITEMS.TMP: 0x1A + the kernel's 8-byte record header


def play(level, x, y, facing, script, frames, tag):
    base = Path(OUT) / "levels" / tag
    shutil.rmtree(base, ignore_errors=True)
    wd = working_dir(Path(DATA3), base)
    d = bytearray((wd / "ITEMS.TMP").read_bytes())
    d[KERNEL_AT + 243], d[KERNEL_AT + 244], d[KERNEL_AT + 245], d[KERNEL_AT + 246] = x, y, facing, level
    (wd / "ITEMS.TMP").write_bytes(bytes(d))
    h = HeadlessHost(input_script=script, max_frames=frames)
    made = {}

    def factory(objects, vm):
        rt = EyeRuntime(res, wd, host=h, record=True)
        rt.attach(objects, vm)
        h.bind(rt, vm)
        made["rt"] = rt
        return rt

    r = boot(res, mode=MODE_CINE, max_ops=None, runtime_factory=factory)
    return r, made["rt"]


def first_transition(n):
    for rec in read_range(SG / f"LVL{n:02d}.TMP"):
        if rec.cls is None:
            continue
        name = res.name(rec.cls).lower()
        if " to " in name or "stairs" in name or "teleporter" in name:
            return rec.data[2], rec.data[3]
    return 16, 16


STEP = ((0, -1), (1, 0), (0, 1), (-1, 0))
for n in range(1, 15):
    tx, ty = first_transition(n)
    # beside it, facing it
    for facing, (dx, dy) in enumerate(STEP):
        x, y = tx - dx, ty - dy
        if 0 <= x < 32 and 0 <= y < 32:
            break
    r, rt = play(n, x, y, facing, [], 80, f"l{n}")
    k = rt.objects.statics(0)
    live = sum(1 for rec in read_range(SG / f"LVL{n:02d}.TMP") if rec.cls is not None)
    loaded = sum(1 for i in range(1000, min(2000, len(rt.objects.list))) if rt.objects.lookup(i) >= 0)
    view = sum(1 for yy in range(0, 120) for xx in range(0, 176) if rt.screen.pixels[yy * 320 + xx])
    expect(f"level {n:2d} at ({x},{y}) facing {facing}: no script error, nothing unknown, objects, view",
           (r.stopped_by.startswith("error: Quit"), sorted(rt.unknown), k[246], loaded >= live * 9 // 10,
            view > 5000), (True, [], n, True, True))
    save_indexed(Path(OUT) / "levels" / f"level{n:02d}.png", rt.screen.pixels, rt.screen.palette)

# a real trip: the graveyard's trail (31,3) east to the forest - walk, then "Yes"
r, rt = play(3, 30, 3, 1, [(60, ("key", 0x4800)), (100, ("key", 0x4800)), (150, ("click", 160, 175))], 300, "trip")
k = rt.objects.statics(0)
expect("trail to the forest", ((3, 4) in [c[1] for c in rt.calls if c[0] == "change_level"], k[246],
                               rt.level_loads), (True, 4, [3, 4]))
expect("graveyard kept in its TMP", len([x for x in read_range(Path(OUT) / "levels" / "trip" / "eob3" / "SAVEGAME"
                                                                / "LVL03.TMP") if x.cls is not None]) > 300, True)
expect("nothing unknown on the way", sorted(rt.unknown), [])
expect("the install's SAVEGAME untouched", fingerprint() == before, True)                # Review Focus 2

print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
