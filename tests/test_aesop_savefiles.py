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


"""(EOB3 step E3-3) aesop.savefiles: EOB3's SAVEGAME files (AESOP save_range dumps and
SAVEGAME.DIR), read and written byte for byte, and our own working copy of the folder.
Skips without EOB3_DATA (with its SAVEGAME folder)."""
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

from aesop.savefiles import read_range, write_range, read_dir, write_dir, working_dir
from aesop.res import ResFile
from aesop.vm import Interpreter
from aesop.objects import ObjectSystem

SG = Path(DATA3) / "SAVEGAME"
res = ResFile(Path(DATA3) / "EYE.RES")

items = read_range(SG / "ITEMS.TMP")
expect("items range", (items[0].slot, items[-1].slot, len(items)), (0, 999, 1000))
expect("items live", sum(r.cls is not None for r in items), 471)
lvl3 = read_range(SG / "LVL03.TMP")
expect("level range", (lvl3[0].slot, lvl3[-1].slot), (1000, 1999))
expect("level live", sum(r.cls is not None for r in lvl3), 331)
expect("all parse", all(len(read_range(f)) == 1000 for f in sorted(SG.iterdir())
                        if f.suffix.upper() in (".TMP", ".BIN")), True)

# restore raw, save again: the same bytes as the original's save_range
for name, first, last in (("LVL01_00.BIN", 1000, 1999), ("ITEMS_00.BIN", 0, 999)):
    objs = ObjectSystem(res, Interpreter(None, None))
    for r in read_range(SG / name):
        if r.cls is not None:
            objs.alloc(r.slot, r.cls)
            s = objs.statics(r.slot)
            s[:len(r.data)] = r.data[:len(s)]
    out = Path(OUT) / ("rt_" + name)
    write_range(out, objs, first, last)
    expect(f"{name} round trip", out.read_bytes() == (SG / name).read_bytes(), True)

names = read_dir(SG / "SAVEGAME.DIR")
expect("dir first", names[0], "Quick Start Party")
expect("dir rest unused", all(n is None for n in names[1:]), True)
d = Path(OUT) / "SAVEGAME.DIR"
write_dir(d, names)
expect("dir round trip", read_dir(d), names)

# Review Focus 1: a truncated file gives the records before the cut, a damaged class is kept as
# a record (the loader skips classes EYE.RES lacks), nothing raises
raw = (SG / "LVL03.TMP").read_bytes()
cut = Path(OUT) / "cut.TMP"
cut.write_bytes(raw[:5000])
part = read_range(cut)
expect("truncated: some records", 0 < len(part) < 1000, True)
cut.write_bytes(b"")
expect("empty: none", read_range(cut), [])
cut.write_bytes(b"\x00garbage")
expect("not a range: none", read_range(cut), [])

# our working copy: made once, then left alone
base = Path(OUT) / "wd"
shutil.rmtree(base, ignore_errors=True)
w = working_dir(Path(DATA3), base)
expect("copied", sorted(p.name for p in w.iterdir() if p.name != ".complete") == sorted(p.name for p in SG.iterdir()), True)
(w / "LVL01.TMP").write_bytes(b"edited")
w2 = working_dir(Path(DATA3), base)
expect("left alone", (w2 == w, (w / "LVL01.TMP").read_bytes()), (True, b"edited"))
expect("install untouched", (SG / "LVL01.TMP").read_bytes()[:1], b"\x1a")

# Review fixes: the working copy is writable even when the install's files are read-only, and a
# copy that stopped partway is finished next time
import os
import stat
ro = Path(OUT) / "ro_install"
shutil.rmtree(ro, ignore_errors=True)
shutil.copytree(SG, ro / "SAVEGAME")
for f in (ro / "SAVEGAME").iterdir():
    f.chmod(0o444)
base2 = Path(OUT) / "wd2"
shutil.rmtree(base2, ignore_errors=True)
w = working_dir(ro, base2)
expect("copies writable", all(f.stat().st_mode & stat.S_IWUSR for f in w.iterdir()), True)
shutil.rmtree(base2, ignore_errors=True)
half = base2 / "eob3" / "SAVEGAME"
half.mkdir(parents=True)
(half / "ITEMS.TMP").write_bytes((SG / "ITEMS.TMP").read_bytes())          # a copy cut short
w = working_dir(ro, base2)
expect("half copy finished", (w / "LVL14.TMP").is_file() and (w / "SAVEGAME.DIR").is_file(), True)
for f in (ro / "SAVEGAME").iterdir():
    f.chmod(0o644)

print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
