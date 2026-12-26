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


"""(EOB3 step E3-4) Saving: the camp menu's Save Game -> slot 2 -> a typed name -> Enter writes
ITEMS_02.BIN, every LVLxx_02.BIN and SAVEGAME.DIR in our working copy, all or nothing.
Skips without EOB3_DATA (with SAVEGAME)."""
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
from aesop.eye import EyeRuntime
from aesop.savefiles import working_dir, read_range, read_dir
from aesop.headless import HeadlessHost

res = ResFile(Path(DATA3) / "EYE.RES")
CAMP_SAVE, SLOT2 = (85, 73), (60, 29)


def session(tag, typed, extra=(), frames=330, fresh=True):
    base = Path(OUT) / "save" / tag
    if fresh:
        shutil.rmtree(base, ignore_errors=True)
    wd = working_dir(Path(DATA3), base)
    script = [(60, ("key", 0x63)), (100, ("click", *CAMP_SAVE)), (160, ("click", *SLOT2))]
    script += [(200 + 2 * i, ("key", ord(c))) for i, c in enumerate(typed)]
    script += [(200 + 2 * len(typed) + 10, ("key", 13))] + list(extra)
    h = HeadlessHost(input_script=script, max_frames=frames)
    made = {}

    def factory(objects, vm):
        rt = EyeRuntime(res, wd, host=h, record=True)
        rt.attach(objects, vm)
        h.bind(rt, vm)
        made["rt"] = rt
        return rt

    boot(res, mode=MODE_CINE, max_ops=None, runtime_factory=factory)
    return wd, made["rt"]


wd, rt = session("ok", "My Save")
expect("save_game called, nothing unknown", ("save_game" in [c[0] for c in rt.calls], sorted(rt.unknown)), (True, []))
files = sorted(p.name for p in wd.iterdir() if p.name.endswith("_02.BIN"))
expect("slot 2 files", files, ["ITEMS_02.BIN"] + [f"LVL{n:02d}_02.BIN" for n in range(1, 15)])
items = read_range(wd / "ITEMS_02.BIN")
expect("kernel saved at slot 0 with the party's place", (res.name(items[0].cls), items[0].data[243:247]),
       ("kernel", bytes((7, 24, 1, 3))))
expect("level 3 saved live", sum(r.cls is not None for r in read_range(wd / "LVL03_02.BIN")) > 300, True)
expect("other levels copied", (wd / "LVL04_02.BIN").read_bytes() == (wd / "LVL04.TMP").read_bytes(), True)
names = read_dir(wd / "SAVEGAME.DIR")
expect("directory", names[:3], ["Quick Start Party", "My Save", None])
expect("no stray .new files", [p.name for p in wd.iterdir() if p.name.endswith(".new")], [])

# slot 0 (the new game's files) is refused
before = {p.name: p.read_bytes() for p in wd.iterdir() if p.name.endswith("_00.BIN")}
expect("slot 0 refused", rt.call("save_game", [0, 3], None), 0)
expect("_00 untouched", {p.name: p.read_bytes() for p in wd.iterdir() if p.name.endswith("_00.BIN")} == before, True)

# a save that fails partway replaces nothing (Review Focus 1)
old = {p.name: p.read_bytes() for p in wd.iterdir() if p.name.endswith("_02.BIN")}
(wd / "LVL07_02.BIN.new").mkdir()                        # this write will fail
expect("failed save answers 0", rt.call("save_game", [2, 3], None), 0)
expect("nothing replaced", {p.name: p.read_bytes() for p in wd.iterdir() if p.name.endswith("_02.BIN")} == old, True)
expect("no .new files left", [p.name for p in wd.iterdir() if p.name.endswith(".new") and p.is_file()], [])
(wd / "LVL07_02.BIN.new").rmdir()

# a name longer than the slot: cut, the other slots intact (Review Focus 3)
wd, rt = session("long", "A" * 40, frames=420)
names = read_dir(wd / "SAVEGAME.DIR")
expect("long name cut", (len(names[1] or ""), names[0], names[2]), (min(31, len(names[1] or "")), "Quick Start Party", None))
expect("long name kept its start", (names[1] or "").startswith("AAAA"), True)

# suspend_game: ITEMS.TMP and the level's TMP written together, no stray files
expect("suspend", (rt.call("suspend_game", [3], None), [p.name for p in wd.iterdir() if p.name.endswith(".new")]), (0, []))

# restore_level_objects needs the slot's files: a slot with none restores nothing and says 0
expect("restore empty slot", rt.call("restore_level_objects", [9, 3], None), 0)
expect("restore one argument", rt.call("restore_level_objects", [2], None), 0)

# ---- review fixes ----
from aesop.savefiles import Staged
# 1. a rename that fails during commit puts back the files already replaced
st = Path(OUT) / "staged"
shutil.rmtree(st, ignore_errors=True)
st.mkdir(parents=True)
for n in ("A", "B", "C"):
    (st / n).write_text("old")
txn = Staged(st)
for n in ("A", "B", "C"):
    txn.write(n, b"new")
import pathlib
real_replace = pathlib.Path.replace


def locked(self, target):                                    # C is locked (a scanner, OneDrive...)
    if self.name == "C.new":
        raise PermissionError(13, "locked", str(target))
    return real_replace(self, target)


pathlib.Path.replace = locked
try:
    expect("commit refused", txn.commit(), False)
finally:
    pathlib.Path.replace = real_replace
expect("A, B and C as they were", [(st / n).read_text() for n in "ABC"], ["old", "old", "old"])
expect("no .new or .bak left", sorted(p.name for p in st.iterdir() if p.suffix in (".new", ".bak")), [])

# 2. a save that fails takes its new name back: the slot keeps its old name (empty here)
wd, rt = session("failname", "Before Boss")                  # saved in slot 2 as "Before Boss"
off = 4 * 32                                                 # slot 5's line in the name buffer
rt.slot_names[off:off + 8] = b"Doomed\0\0"
rt.call("write_save_directory", [], None)
expect("named before the save", read_dir(wd / "SAVEGAME.DIR")[4], "Doomed")
(wd / "LVL07_05.BIN.new").mkdir()
expect("save fails", rt.call("save_game", [5, 3], None), 0)
names = read_dir(wd / "SAVEGAME.DIR")
expect("failed save: name taken back", (names[4], names[1]), (None, "Before Boss"))
expect("buffer too", bytes(rt.slot_names[off:off + 6]), b"______")
(wd / "LVL07_05.BIN.new").rmdir()

# 3. a restore whose party copy fails leaves the levels alone
lvl_before = (wd / "LVL03.TMP").read_bytes()
(wd / "ITEMS.TMP.new").mkdir()
expect("items copy fails", rt.call("restore_items", [2], None), 0)
expect("then no levels", rt.call("restore_level_objects", [2, 3], None), 0)
expect("level TMP unchanged", (wd / "LVL03.TMP").read_bytes() == lvl_before, True)
(wd / "ITEMS.TMP.new").rmdir()

print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
