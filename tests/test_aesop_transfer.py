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

"""(EOB3 step E3-6, task 2) The party transfer: a file in EOB2's save layout read by
player_attrib / item_attrib (items placed on the body as Thirdeye places them), the
transfer built-ins, and write_initial_tempfiles. Parts need EOB3_DATA / EOB2_DATA."""
from _env import SRC, OUT, DATA2, DATA3  # (paths: see _env.py)
import shutil
import struct
import sys
from pathlib import Path

sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


from aesop.transfer import TransferFile, ITEM_CLASSES, ITEMS_OFFSET

SIZE = 46891
data = bytearray(SIZE)


def rec(pc):
    return 20 + pc * 345


def put_char(pc, name, xp=0, hp=0):
    data[rec(pc) + 2:rec(pc) + 2 + len(name)] = name.encode()
    struct.pack_into("<i", data, rec(pc) + 41, xp)
    struct.pack_into("<h", data, rec(pc) + 29, hp)


def put_item(pc, slot, item_id, itype, flags=0, value=0):
    struct.pack_into("<H", data, rec(pc) + 2 + 219 + 2 * slot, item_id)
    r = ITEMS_OFFSET + item_id * 14
    data[r + 2], data[r + 4] = flags, itype
    struct.pack_into("<b", data, r + 13, value)


put_char(0, "Bob", 750000, 51)
put_char(1, "Carol", 600000, 80)
put_char(3, "Alice", 500000, 91)            # place 2 left empty (Review Focus 3)
for pc in (0, 1, 3):
    data[rec(pc) + 1] = 1                   # present
data[rec(2) + 1] = 1                        # (place 2 "present" but blank: read as it is)
put_item(0, 0, 1, 1, flags=0x40, value=3)   # a long sword +3 in the first hand
put_item(0, 5, 2, 24)                       # plate mail in the pack
put_item(0, 6, 3, 31)                       # rations
put_item(1, 0, 4, 0)                        # an axe

t = TransferFile(bytes(data))
expect("items offset", ITEMS_OFFSET, 2182)
expect("name byte", t.player_attrib(0, 2, 1), ord("B"))
expect("xp", t.player_attrib(1, 41, 4), 600000)
expect("unsigned word", t.player_attrib(0, 29, 2), 51)
expect("long sword (type 1) in the right hand", (t.item_attrib(0, 16, 1), t.item_attrib(0, 16, 2),
                                                 t.item_attrib(0, 16, 0)), (1, 3, 0x40))
expect("plate (24) in the pack stays in the pack", (t.item_attrib(0, 3, 1), t.item_attrib(0, 14, 1)), (24, -1))
expect("rations: their own place in the pack", t.item_attrib(0, 4, 1), 31)
expect("axe in Carol's hand", t.item_attrib(1, 16, 1), 0)
expect("empty slot", (t.item_attrib(0, 0, 1), t.item_attrib(0, 0, 0)), (-1, 0))
expect("unknown type -> no class", ITEM_CLASSES.get(33), None)
expect("long sword's class", ITEM_CLASSES[1], 1324)
expect("an empty place (pc 2) reads zeros", (t.player_attrib(2, 2, 1), t.item_attrib(2, 16, 1)), (0, -1))
expect("out of range", (t.player_attrib(4, 2, 1), t.item_attrib(0, 26, 1), t.player_attrib(0, 2, 3)), (0, -1, 0))
neg = bytearray(data)
struct.pack_into("<i", neg, rec(0) + 45, -1)
expect("4 bytes signed (no second class: -1)", TransferFile(bytes(neg)).player_attrib(0, 45, 4), -1)
expect("a short file reads zeros", TransferFile(b"\0" * 30).player_attrib(1, 2, 1), 0)
if DATA2 and (Path(DATA2) / "EOBDATA0.SAV").is_file():
    real = TransferFile((Path(DATA2) / "EOBDATA0.SAV").read_bytes())
    expect("a real EOB2 save: first name readable", chr(real.player_attrib(0, 2, 1)).isalpha(), True)

# --- (play test 2) everything keeps its place: hands, belt, rings; EOB2's own things stay behind
rv = bytearray(SIZE)
data_backup, data = data, rv
put_char(0, "Mage"); rv[rec(0) + 1] = 1
for n_, (slot_, type_) in enumerate({0: 5, 1: 29, 2: 30, 15: 35, 17: 24, 18: 43, 19: 21, 20: 44, 21: 32, 22: 5, 24: 15,
                                     25: 47, 26: 47, 3: 38, 4: 57}.items()):
    put_item(0, slot_, 30 + n_, type_)
data = data_backup
k = TransferFile(bytes(rv))
expect("a spell book in the off hand stays there", (k.item_attrib(0, 16, 1), k.item_attrib(0, 20, 1)), (5, 29))
expect("a holy symbol first in the pack", k.item_attrib(0, 0, 1), 30)
expect("the pack's last place", k.item_attrib(0, 13, 1), 35)
expect("body, bracers, helmet, neck, boots", [k.item_attrib(0, s_, 1) for s_ in (14, 15, 25, 24, 19)], [24, 43, 21, 44, 32])
expect("the belt", [k.item_attrib(0, s_, 1) for s_ in (21, 22, 23)], [5, -1, 15])
expect("magic rings on the fingers", [k.item_attrib(0, s_, 1) for s_ in (17, 18)], [47, 47])
expect("a key and the Medusa Shield stay behind", [k.item_attrib(0, s_, 1) for s_ in (1, 2)], [-1, -1])

# --- (final review) potions, scrolls, wands come; arrows counted; the second ring; gaps closed
rv = bytearray(SIZE)
data_backup, data = data, rv
put_char(0, "Ann"); put_char(1, "GONE"); put_char(2, "Cy"); put_char(3, "Di"); put_char(4, "Npc")
for pc in (0, 2, 3, 4):
    rv[rec(pc) + 1] = 1                     # present (flags & 1); place 1 dropped (flags 0), place 4 an NPC
put_item(0, 3, 10, 39)                      # a potion in the pack
put_item(0, 4, 11, 34)                      # a scroll
put_item(0, 25, 12, 42)                     # a ring
put_item(0, 26, 13, 42)                     # the second ring (EOB slot 26)
put_item(0, 16, 20, 16)                     # the quiver: arrows 20 -> 21 -> 22 -> 20
for a_, n_, p_ in ((20, 21, 22), (21, 22, 20), (22, 20, 21)):
    struct.pack_into("<hh", rv, ITEMS_OFFSET + a_ * 14 + 8, n_, p_)
    rv[ITEMS_OFFSET + a_ * 14 + 4] = 16
data = data_backup
r = TransferFile(bytes(rv))
carried = sorted(r.item_attrib(0, s_, 1) for s_ in range(26) if r.item_attrib(0, s_, 1) in (34, 39))
expect("a potion and a scroll come across", carried, [34, 39])
expect("both rings worn", (r.item_attrib(0, 17, 1), r.item_attrib(0, 18, 1)), (42, 42))
expect("arrows: the quiver's ring of three", r.arrow_count(0), 3)
expect("... and not also carried as an item", [s_ for s_ in range(26) if r.item_attrib(0, s_, 1) == 16], [])
names = [bytes(r.player_attrib(p_, 2 + i, 1) for i in range(4)).split(b"\0")[0].decode() for p_ in range(4)]
expect("the first four present come across (a dropped one skipped)", names, ["Ann", "Cy", "Di", "Npc"])
expect("item reads follow the same order", r.item_attrib(0, 17, 1), 42)
# Review Focus 3 as before: fewer than four present - the rest read as empty
few = bytearray(SIZE)
data_backup, data = data, few
put_char(0, "Solo"); few[rec(0) + 1] = 1
data = data_backup
f = TransferFile(bytes(few))
expect("one present: an empty second place", (f.player_attrib(0, 2, 1), f.player_attrib(1, 2, 1)), (ord("S"), 0))

# --- the built-ins
if DATA3 and (Path(DATA3) / "SAVEGAME").is_dir():
    from aesop.eye import EyeRuntime
    from aesop.headless import HeadlessHost
    from aesop.res import ResFile
    from aesop.savefiles import working_dir
    from aesop.vm import CODE

    class FakeVm:
        def read_string(self, addr, limit=256):
            return {1: "CHARGEN\\CREATE.SAV", 2: "TRANSFER.SAV"}[addr & 0xFF]

    base = Path(OUT) / "transfer"
    shutil.rmtree(base, ignore_errors=True)
    wd = working_dir(Path(DATA3), base)
    h = HeadlessHost()
    rt = EyeRuntime(ResFile(Path(DATA3) / "EYE.RES"), wd, host=h)
    rt.vm = FakeVm()
    create, transfer = (CODE << 28) | 1, (CODE << 28) | 2
    expect("no file: 0", rt.call("open_transfer_file", [create], None), 0)
    h.transfer_files["CREATE.SAV"] = bytes(data)
    expect("CREATE.SAV: its length", rt.call("open_transfer_file", [create], None), SIZE)
    expect("player_attrib through the runtime", rt.call("player_attrib", [1, 2, 1], None), ord("C"))
    expect("item_attrib through the runtime", rt.call("item_attrib", [0, 16, 1], None), 1)
    rt.call("close_transfer_file", [], None)
    expect("closed: zeros", rt.call("player_attrib", [1, 2, 1], None), 0)
    expect("TRANSFER.SAV missing: 0", rt.call("open_transfer_file", [transfer], None), 0)
    expect("read_initial_items, arrow_count", (rt.call("read_initial_items", [], None),
                                               rt.call("arrow_count", [0], None)), (0, 0))
    expect("nothing unknown", sorted(rt.unknown), [])

    # write_initial_tempfiles: ITEMS.TMP from the live objects, each LVLnn_00.BIN -> LVLnn.TMP
    from aesop.boot import boot, MODE_INTR
    made = {}

    def factory(objects, vm):
        r = EyeRuntime(ResFile(Path(DATA3) / "EYE.RES"), wd, host=HeadlessHost(max_frames=5))
        r.attach(objects, vm)
        made["rt"] = r
        return r

    (wd / "LVL01.TMP").write_bytes(b"old")
    boot(ResFile(Path(DATA3) / "EYE.RES"), mode=MODE_INTR, max_ops=200000, runtime_factory=factory)
    made["rt"].call("write_initial_tempfiles", [], None)
    expect("LVL01.TMP is the new game's", (wd / "LVL01.TMP").read_bytes() == (wd / "LVL01_00.BIN").read_bytes(), True)
    expect("LVL14.TMP too", (wd / "LVL14.TMP").read_bytes() == (wd / "LVL14_00.BIN").read_bytes(), True)
    expect("ITEMS.TMP written (save_range format)", (wd / "ITEMS.TMP").read_bytes()[:1], b"\x1a")
    expect("nothing unknown after", [u for u in made["rt"].unknown if "initial" in u or "save_range" in u], [])
else:
    print("skip: the built-ins need EOB3_DATA (with SAVEGAME)")

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
