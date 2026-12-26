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

"""EOB2's levels (trilogy build, step E1): its LEVELn.INF parser and loading a
level and sub-level. Needs EOB2_DATA (the DARKMOON folder); skips without it."""
from _env import SRC, DATA, OUT, DATA2  # (paths: see _env.py)
import struct
import sys

if not DATA2:
    print("skip: EOB2_DATA not set")
    print("FAILS: 0")
    sys.exit(0)

import assets
import games
from formats import decode_cps
from games.eob2.levels import parse_level_file

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


def raises(label, fn, kind=ValueError, text=None):
    global fails
    try:
        fn()
    except kind as e:
        ok = text is None or text in str(e)
        fails += not ok
        print(("ok  " if ok else "FAIL"), label, repr(e), "" if ok else f"(wanted {text!r} in it)")
        return
    except Exception as e:      # the wrong kind of error
        fails += 1
        print("FAIL", label, repr(e), f"(wanted {kind.__name__})")
        return
    fails += 1
    print("FAIL", label, "no error")


RAW = {n: decode_cps(assets.read_game_file(DATA2, f"LEVEL{n}.INF"))[0] for n in range(1, 17)}
INFO = {n: parse_level_file(RAW[n], f"LEVEL{n}") for n in range(1, 17)}

# --- Step E2: CPS compression method 3 (Screen::decodeFrame3; EOB2's monster sheets)
from formats import decode_cps as _dc
_hdr = lambda payload, out: struct.pack("<HHIH", len(payload) + 8, 3, out, 0) + payload
expect("CPS method 3: run, repeat, copy",
       _dc(_hdr(bytes([0, 0, 3, 7, 0xFE, 5, 2, 1, 2]), 7))[0], bytes([7, 7, 7, 5, 5, 1, 2]))

# --- Task 2: the parser
expect("sub-level counts", {n: len(INFO[n]) for n in INFO if len(INFO[n]) != 1},
       {1: 2, 3: 2, 7: 2, 8: 2, 11: 2, 16: 2})
expect("subs numbered", all(i.sub == s for n in INFO for s, i in enumerate(INFO[n])), True)
l4 = INFO[4][0]
expect("level 4: maz, gfx, palette, sound", (l4.maz_file, l4.gfx_name, l4.palette_file, l4.sound_file),
       ("LEVEL4.MAZ", "FOREST", "FOREST", "FOREST"))
expect("level 4: script timers", l4.script_timers, [(437, 180)])
expect("level 4: no doors", l4.doors, [])
expect("borrowed mazes", [INFO[n][0].maz_file for n in (6, 14, 15, 16)],
       ["LEVEL5.MAZ", "LEVEL12.MAZ", "LEVEL14.MAZ", "LEVEL15.MAZ"])
l10 = INFO[10][0]
expect("level 10: azure palette on mezz", (l10.palette_file, l10.gfx_name), ("AZURE", "MEZZ"))
expect("level 10: no monster data (review focus 4)", (l10.monster_table, l10.monster_timers), (b"", []))
expect("level 10: script starts after the tag", (min(o for _f, o in l10.triggers.values()), l10.script[2]), (2, 0xEE))
l2 = INFO[2][0]
expect("level 2: doors", [(d.toggle, d.file, d.wall) for d in l2.doors], [(0, "DOOR1", 0), (1, "DOOR1", 1)])
expect("level 2: door shapes and switches", [(len(d.shapes), len(d.switches)) for d in l2.doors], [(3, 2), (3, 2)])
expect("level 2: monster sets", l2.monster_sets, [(1, "CLERIC2"), (1, "SKELWAR")])
expect("level 2: monster decorations", l2.monster_decorations, [True, False])
expect("level 2: monster shapes", l2.monster_shapes, ["CLERIC2", "SKELWAR"])
expect("level 2: decoration files", l2.decoration_files, [("BROWN1", "BROWN.DEC"), ("BROWN2", "BROWN.DEC")])
expect("level 2: steps", l2.script_steps, 90)
l1 = INFO[1]
expect("level 1 sub 1: monster sets", l1[1].monster_sets, [(2, "SPIDER"), None])
expect("level 1: monster props", (sorted(l1[0].monster_props), sorted(l1[1].monster_props)), (list(range(8)), [0]))
p0 = l1[0].monster_props[0]
expect("monster props: three damage dice, three decorations", (len(p0.dmg_dc), len(p0.decorations)), (3, 3))
expect("level 1: a 16-bit trigger flag kept (review focus 5)", any(f == 0x800 for f, _o in l1[0].triggers.values()), True)
expect("level 1: script length, triggers", (len(l1[0].script), len(l1[0].triggers)), (5611, 64))
expect("level 1: subs share the script", l1[1].script is l1[0].script or l1[1].script == l1[0].script, True)
tables_ok = True
for n in INFO:
    t = INFO[n][0].monster_table
    if n != 10 and len(t) != 420:
        tables_ok = False
    for k in range(0, len(t), 14):
        if t[k] != 0xFF and struct.unpack_from("<H", t, k + 2)[0] >= 1024:
            tables_ok = False
expect("monster tables: 420 bytes, blocks on the map", tables_ok, True)
expect("walls parsed (flags with 0x04 inverted, as EOB1)", len(l1[0].walls), 31)

# review focus 1: damaged files
bad_chain = bytearray(RAW[1]); bad_chain[2:4] = b"\0\0"
one_byte_less = RAW[1][:400] + RAW[1][401:]
raises("cut short", lambda: parse_level_file(RAW[1][:900], "LEVEL1"), text="LEVEL1")
raises("chain pointing backwards", lambda: parse_level_file(bytes(bad_chain), "LEVEL1"), text="LEVEL1")
raises("a byte missing in sub 0", lambda: parse_level_file(one_byte_less, "LEVEL1"), text="LEVEL1")
raises("empty", lambda: parse_level_file(b"", "LEVEL1"), text="LEVEL1")
bad_door = bytearray(RAW[2])
expect("(level 2's first door's number is at byte 59)", (bad_door[45], bad_door[59]), (0xEC, 0))
bad_door[59] = 9
raises("a door number past the two door slots", lambda: parse_level_file(bytes(bad_door), "LEVEL2"), text="LEVEL2")

# --- Task 3: loading a level and sub-level
from assets import FaceKind
from games.eob2.levels import DoorDef


def solid(lv, block):
    x, y = block % 32, block // 32
    return all(lv.face_kind(x, y, s) == FaceKind.WALL for s in range(4))


games.select("eob2")
try:
    LV = {}
    for n in range(1, 17):
        for s in range(len(INFO[n])):
            LV[n, s] = assets.load_level(DATA2, n, sub=s)
    expect("every level and sub loads 32 x 32", all((lv.width, lv.height) == (32, 32) for lv in LV.values()), True)
    expect("numbered", all((lv.number, lv.sub, lv.info.sub) == (n, s, s) for (n, s), lv in LV.items()), True)
    expect("load_level_infos", len(assets.load_level_infos(DATA2, 3)), 2)
    expect("load_level_info sub 1", assets.load_level_info(DATA2, 3, 1).sub, 1)
    raises("a sub-level the level lacks (review focus 2)", lambda: assets.load_level(DATA2, 2, sub=1),
           text="LEVEL2 has 1 sub-level")
    s0_ids = {w.wall_id: w.flags for w in INFO[1][0].walls}
    s1_ids = {w.wall_id for w in INFO[1][1].walls}
    kept = {i: f for i, f in s0_ids.items() if i not in s1_ids}
    expect("sub 1 builds on sub 0's walls", bool(kept) and all(LV[1, 1].wall_flags[i] == f for i, f in kept.items()), True)
    expect("... and has its own", all(LV[1, 1].wall_flags[w.wall_id] == w.flags for w in INFO[1][1].walls), True)

    def toggled(toggle):
        lv = assets.Level(32, 32, [[(0, 0, 0, 0)] * 32 for _ in range(32)])
        lv.wall_flags = [0] * 256 if toggle else [0xFF] * 256
        lv.apply_info(assets.LevelInfo("X.MAZ", "X", [], [], [], doors=[DoorDef(toggle, "DOOR1", 1, 0, 0)]))
        return [lv.wall_flags[i] & 2 for i in range(12, 23)]
    expect("door toggle 1 sets 0x02 on 13-16, 18-21", toggled(1), [0, 2, 2, 2, 2, 0, 2, 2, 2, 2, 0])
    expect("door toggle 0 clears it", toggled(0), [2, 0, 0, 0, 0, 2, 0, 0, 0, 0, 2])
    expect("the start block is open", solid(LV[4, 0], 5 * 32 + 11), False)
    bad = []
    for (n, s), lv in LV.items():
        t = lv.info.monster_table
        for k in range(0, len(t), 14):
            block = struct.unpack_from("<H", t, k + 2)[0]
            if t[k] != 0xFF and block and solid(lv, block):
                bad.append((n, block))
    # Monsters parked off the map for the scripts to bring in later sit at block 0 or
    # inside rock, as in EOB1's data (its level 9 has one at block 244): these are
    # the original's, the same in every sub-level of their level.
    expect("monsters in rock: only the original's parked ones", sorted(set(bad)),
           [(6, 870), (7, 17), (8, 555), (9, 89)])
    expect("trigger blocks on the map", all(b < 1024 for lv in LV.values() for b in lv.info.triggers), True)
finally:
    games.select("eob1")

# --- Step E2 Task 5: a level's items are its own (addLevelItems: level == current, block > 0)
sys.path.insert(0, str(__import__("pathlib").Path(SRC) / "tools" / "reference_harness"))
import view_refs as _V
_scene4, _gfx4 = _V._scene(DATA2, "eob2", 4, 0)
_world = _scene4.objects.items
_placed = {i for ring in _world.queues for i in _world.ring(ring, start_next=True)} if _world.queues else set()
expect("level 4's items: its own, on the map", sorted(_placed) == sorted(
    i for i, it in enumerate(_world.items) if i and it.level == 4 and it.block > 0), True)
expect("... and some", len(_placed) > 0, True)
# --- Step E2 Task 6: monsters (review focus 2, 3)
import copy
import random
import monsters as M
games.select("eob2")
i2 = assets.load_level_info(DATA2, 1)
made = M.parse_level_monsters(i2, random.Random(0))
expect("level 1: monsters made from the level's own types", sum(1 for m in made.monsters if m.block) > 0, True)
expect("... with their palettes (index % 3)", all(m.palette == k % 3 for k, m in enumerate(made.monsters) if m.block), True)
expect("... kinds from MonsterProps", all(m.kind.size == i2.monster_props[m.type].u30 for m in made.monsters if m.block), True)
lacking = copy.copy(i2)
lacking.monster_props = {k: v for k, v in i2.monster_props.items() if k != 0}
made2 = M.parse_level_monsters(lacking, random.Random(0))
expect("a type the sub-level doesn't define: not made (review focus 3)",
       any(m.block and m.type == 0 for m in made2.monsters), False)
expect("parse_dcr: an entry with no width is None (review focus 2)",
       M.parse_dcr(struct.pack("<H", 1) + bytes([0, 0, 0, 4, 1, 1]) + bytes(30), bytes(64000))[:6],
       [None] * 6)
nodcr = copy.copy(assets.load_level_info(DATA2, 4))
nodcr.monster_decorations = [True, False]            # WOLF has no .DCR
g = M.load_monster_graphics(DATA2, nodcr)
expect("a set marked with decorations but no .DCR: none, no error", [d for d in g.decorations if d], [])
# a monster just hit flashes, decorations and all (drawMonsterShape gets its flags)
from types import SimpleNamespace
from assets import Shape
games.select("eob2")
blits = []
fake_scene = SimpleNamespace(objects=SimpleNamespace(monsters=None, monster_gfx=None),
                             _blit=lambda out, shp, x, y, flip, clip: blits.append(shp))
mg = M.MonsterGraphics([Shape(8, 2, bytes([5] * 16))] + [None] * 35, bytes(range(256)))
mg.decorations[0] = (Shape(8, 1, bytes([7] * 8)), 0, 0)
world = M.MonsterWorld()
kind = M.MonsterType(0, 0, 1, 1, [], 0, 0, 0, 0, 0, 0, 0, 0, 0, decorations=(1, 0, 0))
world.monsters[0] = M.Monster(type=0, block=33, pos=4, dir=2, flags=2, level_kind=kind)
fake_scene.objects.monsters, fake_scene.objects.monster_gfx = world, mg
import unittest.mock as _mock
with _mock.patch.object(M, "monster_frame", lambda m, f, s: 1):
    M.draw_block_monsters(fake_scene, bytearray(176 * 120), 13, 33, 0, (0, 0, 176, 120))
expect("a flashing monster's decoration flashes too", [set(b.pixels) - {0} for b in blits],
       [{M.FLASH_COLOUR}, {M.FLASH_COLOUR}])
games.select("eob1")

old = assets.parse_maz(assets.read_game_file(DATA, "LEVEL1.MAZ"), name="LEVEL1")
old.apply_info(assets.parse_level_info(decode_cps(assets.read_game_file(DATA, "LEVEL1.INF"))[0]))
new = assets.load_level(DATA, 1)
expect("EOB1 level 1 as before", (new.sub, new.wall_flags, new.vmp_map, new.special_types, new.faces),
       (0, old.wall_flags, old.vmp_map, old.special_types, old.faces))

print("FAILS:", fails)
sys.exit(1 if fails else 0)
