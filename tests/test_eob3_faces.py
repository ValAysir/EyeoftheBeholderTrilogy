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

"""(EOB3 step E3-6, task 1) EOB3's faces in EOB1/2: the pool 0-68, 0-43 and 53-68 on offer
(44-52 and 69-81 locked out), no sex filter, EOB3's pictures in the games' own colours, and
without an EOB3 folder the originals (53-68 stand-ins). Parts need EOB3_DATA."""
from _env import SRC, DATA, OUT, DATA2, DATA3  # (paths: see _env.py)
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


import eob3_faces
import faces
import hud as H
import chargen

# --- the pool
expect("pool", (faces.POOL_SIZE, faces.OFFERED[:2], faces.OFFERED[43:46], len(faces.OFFERED)),
       (69, (0, 1), (43, 53, 54), 60))
expect("locked out", [p in faces.OFFERED for p in (44, 52, 68, 69, 81)], [False, False, True, False, False])
expect("no sex filter", hasattr(faces, "sex_ok"), False)
expect("stand-ins: EOB1 record", [faces.stand_in(60, 44), faces.stand_in(47, 44), faces.stand_in(12, 44)],
       [faces.NEW_STAND_IN, 35, 12])
expect("EOB2's record holds them all", faces.stand_in(60, 69), 60)
expect("record faces", (games.REGISTRY["eob1"].tables.RECORD_FACES, games.REGISTRY["eob2"].tables.RECORD_FACES),
       (44, 69))

eye = eob3_faces.find_eye_res_in(DATA3) if DATA3 else None
if DATA3:
    rgb = eob3_faces.load_rgb(eye)
    expect("82 portraits, 31x32", (len(rgb), rgb[0][:2]), (82, (31, 32)))
    pal = [(0, 0, 0), (255, 255, 255)] + [(9, 9, 9)] * 254
    out = eob3_faces.to_indexed(rgb[60], pal, [0, 1])
    expect("32x32, only the allowed colours", (len(out), set(out) <= {0, 1}), (1024, True))
    expect("the 32nd column: the allowed colour nearest black", {out[y * 32 + 31] for y in range(32)}, {0})
expect("not a folder with EYE.RES", eob3_faces.find_eye_res_in(DATA), None)

# --- EOB1 without EOB3: the originals, still 69 long
eob3_faces._no_search = True                 # (test hook: don't look for the EOB3 folder on the disk)
eob3_faces.EYE_RES = None
games.select("eob1")
g0 = H.load_hud_graphics(DATA)
expect("no EOB3: 69 portraits", len(g0.portraits), 69)
expect("... 53-68 stand-ins", g0.portraits[60].pixels == g0.portraits[faces.NEW_STAND_IN].pixels, True)
expect("... keyed by their number", g0.portraits[60].key, "portraits/characters/portrait60")
orig_used = {v for f in g0.portraits[:44] for v in f.pixels}

# --- EOB1 with EOB3
if DATA3:
    eob3_faces.EYE_RES = eye
    g = H.load_hud_graphics(DATA)
    expect("69 portraits", len(g.portraits), 69)
    expect("converted to the original faces' colours", all(set(f.pixels) <= orig_used for f in g.portraits), True)
    expect("EOB3's pictures, not the originals'", g.portraits[5].pixels != g0.portraits[5].pixels, True)
    expect("EOB1's Anya is EOB3's 44", g.npc_portraits[0].pixels == g.portraits[44].pixels, True)
    expect("hi-res keys kept", (g.portraits[5].key, g.portraits[60].key),
           ("portraits/characters/portrait05", "portraits/characters/portrait60"))
    from PIL import Image
    from assets import read_game_file
    from formats import load_palette
    p = load_palette(bytes(read_game_file(DATA, games.current().launcher_palette)))
    k = 4 if max(max(c[:3]) for c in p) <= 63 else 1
    sheet = Image.new("RGB", (12 * 34, 6 * 34))
    for i, f in enumerate(g.portraits):
        tile = Image.new("RGB", (f.width, f.height))
        tile.putdata([tuple(v * k for v in p[c][:3]) for c in f.pixels])
        sheet.paste(tile, ((i % 12) * 34, (i // 12) * 34))
    sheet.resize((sheet.width * 3, sheet.height * 3), Image.NEAREST).save(OUT + "/eob3_faces_eob1.png")
    if DATA2:
        games.select("eob2")
        g2 = H.load_hud_graphics(DATA2)
        expect("EOB2: 69, EOB3's 60", (len(g2.portraits), g2.portraits[60].pixels != g2.portraits[0].pixels),
               (69, True))
        games.select("eob1")
    eob3_faces.EYE_RES = None

# --- character creation: the offer, no sex filter
eob3_faces.EYE_RES = None                    # (_no_search: no EOB3 folder)
plain0 = [p for p, a in chargen.CharGen.face_list() if not a]
expect("no EOB3 folder: creation offers 0-43 only (final review)", (plain0[-1], len(plain0)), (43, 44))
if DATA3:
    eob3_faces.EYE_RES = eye
fl = chargen.CharGen.face_list()
plain = [p for p, a in fl if not a]
if DATA3:
    expect("with EOB3: 0-43 then 53-68", (plain[:2], plain[42:46], plain[-1], len(plain)), ([0, 1], [42, 43, 53, 54], 68, 60))
eob3_faces.EYE_RES = None
gen = chargen.CharGen(DATA, g0, random.Random(5))
gen.chars[0].race_sex = 1                    # a woman: face 0 isn't a woman's in the original's ranges
expect("no sex filter: face 0 for a woman", fl[gen.next_free_face(0, 1, 1)], (0, ""))

# --- an EOB1 save of face 60: a stand-in in the record, the face in the extras
import saveload
from game import Game, Player
from assets import load_level
from party import parse_save
game = Game(load_level(DATA, 1), Player(10, 15, 0), data_dir=DATA)
game.party[0].portrait = 60
data = saveload.build_save(game)
extras = saveload.extras_of(game)
expect("EOB1 record: the stand-in", parse_save(data).characters[0].portrait, faces.NEW_STAND_IN)
expect("... the extras: 60", extras.get("portrait_pool", [None])[0], 60)
expect("... loaded back: 60", saveload.load_save(DATA, data, extras).party[0].portrait, 60)
import transfer
expect("EOB1 -> EOB2 transfer keeps face 60 (final review)", transfer.read_party(data, extras)[0][0].portrait, 60)

games.select("eob1")
print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
