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

"""(trilogy build) Step E9: EOB2's saves, in the original 46,891-byte layout
(EOBDATA0-5.SAV). The layout checks run without EOB2's files; the rest
skips without EOB2_DATA."""
from _env import SRC, DATA, OUT, DATA2  # (paths: see _env.py)
import struct
import sys

fails = 0
EOB1_ORIG_SHA1 = "94758c2cfa39c9e7ada496f93bd68ace35923fd8"   # (Task 2: today's EOB1 re-save of the original, pinned)


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


# --- Task 1: the layouts as data ----------------------------------------------------------------

import games
import saveload

L1 = games.REGISTRY["eob1"].tables.SAVE_LAYOUT
L2 = games.REGISTRY["eob2"].tables.SAVE_LAYOUT
expect("each layout adds up to its game's save size", (L1.size(), L2.size()),
       (games.REGISTRY["eob1"].save_size, games.REGISTRY["eob2"].save_size))
expect("... 33,101 and 46,891", (L1.size(), L2.size()), (33101, 46891))
expect("EOB1's layout is today's: 243-byte characters, 2,040-byte levels, 500 items, 12 levels",
       (L1.char_size, saveload._CHAR.size, L1.level_part, saveload.LEVEL_PART, L1.items, L1.levels),
       (243, 243, 2040, 2040, 500, 12))
expect("a level record: packed walls, 30 monsters, the walls of force",
       [L.level_part == 1200 + 30 * L.monster_size + 6 * L.walls_of_force for L in (L1, L2)], [True, True])
expect("EOB2's: 20-byte name, 345-byte characters, 600 items, 17 x 2,130 levels, 30-byte monsters",
       (L2.header, L2.char_size, L2.items, L2.levels, L2.level_part, L2.monster_size, L2.walls_of_force),
       (20, 345, 600, 17, 2130, 30, 5))

# --- Task 2: EOB1's saves, byte for byte (the guard), and readers that take a layout --------------

from assets import read_game_file
from game import Game, Player
from assets import load_level
from party import parse_save

if DATA:
    g1 = Game(load_level(DATA, 1), Player(10, 15, 0), data_dir=DATA)
    g1.rng.seed(1)
    b1 = saveload.build_save(g1)
    b2 = saveload.build_save(saveload.load_save(DATA, b1))
    expect("EOB1: a game of ours saves, loads and saves the same bytes", (len(b1), b1 == b2), (33101, True))
    orig1 = read_game_file(DATA, "EOBDATA.SAV")
    if orig1:
        orig1 = bytes(orig1)
        again = saveload.build_save(saveload.load_save(DATA, orig1))
        diff = [i for i in range(len(orig1)) if orig1[i] != again[i]]
        print(f"     EOB1's original EOBDATA.SAV re-saved: {len(diff)} bytes differ (first {diff[:5]})")
        import hashlib
        expect("EOB1's original save: today's re-save, pinned byte for byte (characterisation)",
               hashlib.sha1(again).hexdigest(), EOB1_ORIG_SHA1)

if not DATA2:
    print("skipped: EOB2_DATA isn't set (the rest of the file)")
    print("FAILS:", fails)
    sys.exit(1 if fails else 0)

from assets import read_game_file

ORIG = bytes(read_game_file(DATA2, "EOBDATA0.SAV"))
off = L2.header + 6 * L2.char_size
expect("the user's EOBDATA0.SAV: 46,891 bytes; level 4, sub 0, block 171 where the layout says",
       (len(ORIG), struct.unpack_from("<HhH", ORIG, off)), (46891, (4, 0, 171)))

sv = parse_save(ORIG, layout=L2)
c0 = sv.characters[0]
expect("parse_save(EOB2 layout): six characters, the first 78/78 hp; level 4 sub 0 block 171; 600 items",
       (len(sv.characters), (c0.hp, c0.hp_max), sv.level, sv.sub, sv.block, len(sv.items)),
       (6, (78, 78), 4, 0, 171, 600))
expect("... and the save's own name, from its 20-byte header", (isinstance(sv.name, str), len(sv.name) > 0),
       (True, True))
if DATA:
    games.select("eob2")
    sv1 = parse_save(bytes(read_game_file(DATA, "EOBDATA.SAV")), layout=L1)
    games.select("eob1")
    expect("an EOB1 save still parses with EOB1's layout while EOB2 is the game (the transfer's case)",
           (len(sv1.items), sv1.sub, sv1.name, 1 <= sv1.level <= 12), (500, 0, None, True))

# --- Task 3: loading EOB2 saves -----------------------------------------------------------------------

games.select("eob2")
g = saveload.load_save(DATA2, ORIG)
expect("the user's save loads: level 4 sub 0, block 171 facing 2",
       (g.level_number, g.level.sub, g.player.y * 32 + g.player.x, g.player.facing), (4, 0, 171, 2))
expect("... its party (names, the first 78/78 hp, spells known as they were)",
       ([c.name for c in g.party[:6]] == [c.name for c in sv.characters], (g.party[0].hp, g.party[0].hp_max),
        g.party[0].mage_spells == sv.characters[0].mage_spells), (True, (78, 78), True))
expect("... its 18 script flags and 'prevent rest'", (g.flags[:18] == sv.script_flags, g.prevent_rest),
       (True, sv.prevent_rest))
expect("... every level it had visited", sorted(set(g.saved_levels) | {g.level_number}), sorted(sv.level_walls))
lv = next(iter(sv.level_monsters))
recs = sv.level_monsters[lv]
world = g.monsters if lv == g.level_number else g.saved_monsters[lv]
expect("... and its monsters, each on its own sub-level", [m.sub for m in world.monsters[:30]], [r[29] for r in recs])

sub_save = bytearray(ORIG)
from game import find_start
lvl16 = A.load_level(DATA2, 16, 1) if False else None
import assets as A
start16 = find_start(A.load_level(DATA2, 16, 1), 16)
struct.pack_into("<HhH", sub_save, off, 16, 1, start16.y * 32 + start16.x)
gs = saveload.load_save(DATA2, bytes(sub_save))
expect("a save on a sub-level (16, sub 1) loads onto that sub-level (Review Focus 1)",
       (gs.level_number, gs.level.sub), (16, 1))

wof_save = bytearray(ORIG)
items_end = L2.header + 6 * L2.char_size + L2.party_size() + L2.script_size() + L2.items * 14
rec4 = items_end + 3 * L2.level_part + 1200 + 30 * L2.monster_size
struct.pack_into("<HI", wof_save, rec4, 100, 20)
gw = saveload.load_save(DATA2, bytes(wof_save))
expect("a wall of force in the file (level 4: square 100, 20 ticks) is back in play",
       [w for w in gw.walls_of_force if w[0] == 4], [[4, 100, 20 * 55]])
games.select("eob1")

# --- Task 4: writing EOB2 saves, byte for byte ------------------------------------------------------

import io
import contextlib
import faces as F
games.select("eob2")
g = saveload.load_save(DATA2, ORIG)
again = saveload.build_save(g, sv.name)
diff = [k for k in range(len(ORIG)) if ORIG[k] != again[k]]
print(f"     the user's EOBDATA0.SAV re-saved: {len(diff)} bytes differ (first {diff[:6]})")
expect("the user's EOBDATA0.SAV: load, save -> the same 46,891 bytes (Review Focus 2)", (len(again), diff), (46891, []))

g.player.x, g.player.y = g.player.x + 1, g.player.y
g.party[0].hp -= 5
ours = saveload.build_save(g, "OUR GAME")
g2 = saveload.load_save(DATA2, ours)
expect("a game of ours: save, load, save -> identical", (saveload.build_save(g2, "OUR GAME") == ours,
                                                       parse_save(ours).name), (True, "OUR GAME"))

g3 = saveload.load_save(DATA2, ORIG)
from items import Item, FREE
while len(g3.items.items) < 610:
    g3.items.items.append(Item(0, 1, 0, 1, 1, 0, 0, 0, 0, 0, 0))
want_last = g3.items.items[609]
out = io.StringIO()
with contextlib.redirect_stdout(out):
    big = saveload.build_save(g3)
ex = saveload.extras_of(g3)
g4 = saveload.load_save(DATA2, big, ex)
expect("over 600 items: a warning, the file still 46,891 bytes, the rest back from our slot's extras (RF 3)",
       ("600" in out.getvalue(), len(big), len(g4.items.items), len(g4.items.items) > 609 and g4.items.items[609] == want_last),
       (True, 46891, 610, True))

g5 = saveload.load_save(DATA2, ORIG)
c = g5.party[0]
pool = next((p for p in range(F.POOL_SIZE) if saveload._record_face(p) != p), F.POOL_SIZE - 1)
c.portrait, c.portrait_alt = pool, "eob1/fighter_alt.png"
c.mage_spells[3] = saveload._mage_identify()
w = g5.party[5] if len(g5.party) > 5 else None
import copy
reserve_char = copy.deepcopy(g5.party[1])
reserve_char.name = "RESERVE"
g5.reserve = [reserve_char]
data5, ex5 = saveload.build_save(g5), saveload.extras_of(g5)
g6 = saveload.load_save(DATA2, data5, ex5)
c6 = g6.party[0]
expect("a pool face, portrait_alt and Identify survive an EOB2 save (Review Focus 5)",
       (c6.portrait, c6.portrait_alt, c6.mage_spells[3]), (pool, "eob1/fighter_alt.png", saveload._mage_identify()))
expect("... and a reserve character (EOB2's longer record read back with EOB2's layout)",
       [getattr(r, "name", r) for r in g6.reserve], ["RESERVE"])
games.select("eob1")

# --- Task 5: slots, the regular game's saves, the final save --------------------------------------------

import tempfile
from pathlib import Path
games.select("eob2")
with tempfile.TemporaryDirectory() as tmp:
    saveload.SAVE_DIR = Path(tmp) / "eob2"                  # (the first time: no folder yet)
    saveload.import_original(DATA2)
    names = saveload.slot_names()
    expect("the regular game's EOBDATA0.SAV becomes slot 1, named from its own header",
           (saveload.slot_file(0).read_bytes() == ORIG, names[0], names[1:]), (True, sv.name, [None] * 5))
    gi = saveload.load_save(DATA2, saveload.slot_file(0).read_bytes())
    expect("... and loads as the user's game", (gi.level_number, gi.player.y * 32 + gi.player.x), (4, 171))

    ok1 = saveload.save_slot(gi, 1, "MY GAME")
    ok2, ok3 = saveload.quick_save(gi), saveload.auto_save(gi)
    files = [saveload.slot_file(k) for k in (1, saveload.QUICK_SLOT, saveload.AUTO_SLOT)]
    expect("EOB2 slot, quick save and autosave: EOB2's 46,891-byte files",
           ((ok1, ok2, ok3), [f.stat().st_size for f in files]), ((True, True, True), [46891] * 3))
    expect("... the slot's name in the file's header too", parse_save(files[0].read_bytes()).name, "MY GAME")

    gf = saveload.load_save(DATA2, ORIG)
    held = next(k for k in range(1, len(gf.items.items)) if gf.items.items[k].block == 0 and
                gf.items.items[k].type > 0 and not any(k in c.inventory for c in gf.party))
    gf.hand = held
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        started = games.current().finale(gf)
    final = saveload.SAVE_DIR / saveload.FINAL_NAME
    expect("the dragon's death: the final save, EOB2's layout, in saves/eob2/EOBDATA.SAV",
           (started, final.is_file() and final.stat().st_size), (True, 46891))
    gl = saveload.load_save(DATA2, final.read_bytes())
    expect("... it loads; the item in hand went into a pack; no 'E9' line in the log",
           (gl.hand, any(held in c.inventory for c in gl.party), "E9" in out.getvalue()), (0, True, False))
saveload.use_game("eob2")
games.select("eob1")

# --- Final review: the fix pass ------------------------------------------------------------------------

import os
import random
games.select("eob2")


def plays(gm, frames=400) -> str:
    """Run the game a while after loading; '' if nothing went wrong."""
    try:
        for _ in range(frames):
            gm.update(55)
        return ""
    except Exception as exc:                      # (the test reports it)
        return f"{type(exc).__name__}: {exc}"


expect("the user's save loads and then plays (400 frames)", plays(saveload.load_save(DATA2, ORIG)), "")
fresh = Game(A.load_level(DATA2, 1), find_start(A.load_level(DATA2, 1), 1), data_dir=DATA2)
fresh.rng.seed(3)
expect("a fresh EOB2 game of ours: saved, loaded, and then plays",
       plays(saveload.load_save(DATA2, saveload.build_save(fresh, "FRESH"))), "")

eff = bytearray(ORIG)
struct.pack_into("<I", eff, off + 14, 0x5)
ge = saveload.load_save(DATA2, bytes(eff))
expect("EOB2's party effect bits load and re-save as they are (Review Focus 2)",
       (ge.party_effects, saveload.build_save(ge, sv.name) == bytes(eff)), (0x5, True))

with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp) / "data"
    folder.mkdir()
    for name in os.listdir(DATA2):
        os.symlink(os.path.join(DATA2, name), folder / name)
    (folder / "EOBDATA1.SAV").write_bytes(bytes(random.Random(1).randrange(256) for _ in range(46891)))
    saveload.SAVE_DIR = Path(tmp) / "eob2"
    err = ""
    try:
        saveload.import_original(folder)
    except Exception as exc:
        err = type(exc).__name__
    names = saveload.slot_names()
    expect("a damaged EOBDATA1.SAV in the folder doesn't break the import; EOBDATA0's slot is there and named",
           (err, names[0]), ("", sv.name))
saveload.use_game("eob2")
games.select("eob1")

print("FAILS:", fails)
sys.exit(1 if fails else 0)
