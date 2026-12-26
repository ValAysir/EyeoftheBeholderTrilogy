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

"""(trilogy build) Step E7: the shared face pool - faces 0-43, and EOB1's nine
NPCs as faces 44-52 (EOB2's CHARGENA.CPS holds them; EOB1 cuts them from its
own OUTTAKE.CPS), their hi-res names, character creation offering them, and
an EOB1 save keeping one (a stand-in in the original record)."""
from _env import SRC, DATA, OUT, DATA2  # (paths: see _env.py)
import os
import random
import sys

import games

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


import faces
import hud as H

# --- The tables
# (E3-6: no sex filter any more - tests/test_eob3_faces.py)
expect("stand-ins", [faces.stand_in(47, 44), faces.stand_in(47, 53), faces.stand_in(12, 44)], [35, 47, 12])
expect("an EOB1 NPC's portrait as a pool face", [faces.npc_face(-3), faces.npc_face(7), faces.npc_face(-9)],
       [46, 7, 52])
expect("hi-res names", [faces.hires_key(46), faces.hires_key(52), faces.hires_key(12)],
       ["portraits/npcs/npc_portrait3_Kirath", "portraits/npcs/npc_portrait9_Keirgar", None])
expect("variants of the NPC faces found by their names",
       H.find_portrait_variants(["portraits/npcs/npc_portrait3_Kirathb", "portraits/characters/portrait50c",
                                 "portraits/characters/portrait38b", "portraits/npcs/npc_portrait1_Insalb"]),
       {46: ["b"], 50: ["c"], 38: ["b"]})

# --- EOB1: faces 44-52 from its own OUTTAKE.CPS
hudg = H.load_hud_graphics(DATA)
expect("EOB1: 69 portraits (E3-6: 53-68 EOB3's)", len(hudg.portraits), 69)
expect("... 44 + n is NPC portrait n", [hudg.portraits[44 + n].pixels == hudg.npc_portraits[n].pixels for n in range(9)],
       [True] * 9)
expect("... keyed by the NPC's name, the pool name as another", (hudg.portraits[46].key,
                                                                 "portraits/characters/portrait46" in
                                                                 hudg.portraits[46].alt_keys),
       ("portraits/npcs/npc_portrait3_Kirath", True))
import chargen as CG
fl = CG.CharGen.face_list()
expect("(E3-6) character creation no longer offers EOB1's NPCs", (46, "") in fl, False)

g = CG.CharGen(DATA, hudg, random.Random(5))
from camp import Event


def tick(n=1):
    for _ in range(n):
        g.tick(33)


def key(k):
    g.send(Event("key", key=k))
    tick(15)


tick(10)
key("enter")             # race
key("enter")             # HUMAN MALE
key("enter")             # FIGHTER
key("enter")             # LAWFUL GOOD: the faces
key("left")              # back from the first face: the end of the list, EOB3's new faces
expect("(E3-6) none of 44-52 on offer", [(p, "") in fl for p in range(44, 53)], [False] * 9)
from PIL import Image
os.makedirs(OUT + "/e7", exist_ok=True)
img = Image.frombytes("P", (320, 200), bytes(g.screen))
img.putpalette([v for rgb in g.palette for v in rgb])
img.convert("RGB").resize((960, 600), Image.NEAREST).save(OUT + "/e7/eob1_faces_offered.png")

# --- Saving: the record holds a stand-in, the extras the face
import saveload
from game import Game, Player
from assets import load_level
game = Game(load_level(DATA, 1), Player(10, 15, 0), data_dir=DATA)
game.party[0].portrait = 47
data = saveload.build_save(game)
from party import parse_save
sv = parse_save(data)
extras = saveload.extras_of(game)
expect("EOB1 save: the record holds the stand-in", sv.characters[0].portrait, 35)
expect("... the extras the face", extras.get("portrait_pool", [None])[0], 47)
back = saveload.load_save(DATA, data, extras)
expect("... loaded back: 47", back.party[0].portrait, 47)
bare = saveload.load_save(DATA, data, None)
expect("... without the extras (Review Focus 1): the stand-in", bare.party[0].portrait, 35)
expect("... saved again from the extras-loaded game: still 47",
       saveload.extras_of(back).get("portrait_pool", [None])[0], 47)
from party import Character
w = Character(id=0, flags=1, name="WAITER", portrait=50)
game.reserve = [w]
extras = saveload.extras_of(game)
back = saveload.load_save(DATA, saveload.build_save(game), extras)
expect("a member waiting in the reserve keeps face 50", back.reserve[0].portrait, 50)

# --- EOB2: the same faces from its own CHARGENA.CPS
if DATA2:
    games.select("eob2")
    try:
        hud2 = H.load_hud_graphics(DATA2)
        expect("EOB2: 69 portraits (E3-6); 46 is Kirath's, as in EOB1",
               (len(hud2.portraits), hud2.portraits[46].key, hud2.portraits[46].pixels == hudg.portraits[46].pixels),
               (69, "portraits/npcs/npc_portrait3_Kirath", True))
    finally:
        games.select("eob1")
else:
    print("skipped the EOB2 part: EOB2_DATA isn't set")

print("FAILS:", fails)
sys.exit(1 if fails else 0)
