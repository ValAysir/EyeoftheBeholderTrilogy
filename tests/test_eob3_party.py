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

"""(EOB3 step E3-6, task 3) A new EOB3 party from our EOB2 character creation: level 11 in
every class, hit points for those levels, EOB2's starting kit, written in EOB2's save
layout; and the EOB2 saves Summon the Heroes offers. Needs EOB2_DATA."""
from _env import SRC, DATA, OUT, DATA2  # (paths: see _env.py)
import json
import random
import shutil
import sys
from pathlib import Path

import games

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


if not DATA2:
    print("skipped: EOB2_DATA isn't set")
    sys.exit(0)

import chargen
import eob3_faces
import eob3_party
import hud as H
import rules
from aesop.transfer import TransferFile, ITEM_CLASSES

eob3_faces._no_search = True
games.select("eob2")
hud = H.load_hud_graphics(DATA2)
gen = chargen.CharGen(DATA2, hud, random.Random(3), start_level=eob3_party.START_LEVEL,
                      experience=eob3_party.eob3_experience)
expect("start level", eob3_party.START_LEVEL, 11)

setups = [("BRUNO", 0, 0), ("ELLA", 2, 6), ("MAX", 0, 3), ("RIA", 1, 4)]   # name, race_sex, class
for i, (name, rs, cls) in enumerate(setups):
    c = gen.chars[i]
    c.name, c.race_sex, c.cls = name, rs, cls
    gen.generate_stats(i)
c, c2 = gen.chars[0], gen.chars[1]
expect("level 11 fighter, EOB3's experience", (c.levels, c.experience), ([11, 0, 0], [750000, -1, -1]))
lo, hi = chargen.hp_range(c)
expect("hp in its range, full", (lo <= c.hp <= hi, c.hp == c.hp_max, c.hp > 30), (True, True, True))
expect("multi-class: 11 in each", c2.levels[:2], [11, 11])
expect("... the experience of each (EOB3's cleric table: 675,000)", c2.experience, [750000, 675000, -1])
expect("EOB3's tables: mage, thief, paladin at 11", [eob3_party.eob3_experience(c, 0, 11) for c in (3, 5, 2)],
       [375000, 220000, 900000])
plain = chargen.CharGen(DATA2, hud, random.Random(3))
plain.chars[0].race_sex, plain.chars[0].cls = 0, 0
plain.generate_stats(0)
expect("without start_level: EOB2's own start", plain.chars[0].levels, list(games.T.START_LEVELS[0][:3]))

four = [gen.chars[i] for i in range(4)]
items = eob3_party.new_party_items(four, DATA2, random.Random(4))
data = eob3_party.party_file(four, items, "NEW PARTY")
expect("size", len(data), 46891)
t = TransferFile(data)
names = [bytes(t.player_attrib(p, 2 + i, 1) for i in range(len(four[p].name))).decode() for p in range(4)]
expect("names back", names, [n for n, _, _ in setups])
expect("experience back", t.player_attrib(0, 41, 4), c.experience[0])
expect("a weapon in the fighter's hand", ITEM_CLASSES.get(t.item_attrib(0, 16, 1)) is not None, True)
expect("places 4-5 empty", (data[20 + 4 * 345 + 2], data[20 + 5 * 345 + 2]), (0, 0))

# --- Summon's sources: our slots, then the EOB2 folder's saves
saves = Path(OUT) / "e36_saves"
shutil.rmtree(saves, ignore_errors=True)
saves.mkdir(parents=True)
(saves / "SLOT1.SAV").write_bytes((Path(DATA2) / "EOBDATA0.SAV").read_bytes())
(saves / "SLOT2.SAV").write_bytes(b"short")                     # damaged: not offered
(saves / "slots.json").write_text(json.dumps({"0": {"name": "Mine"}, "1": {"name": "Broken"}}))
srcs = eob3_party.eob2_sources(saves, DATA2)
expect("sources", [lbl for lbl, _ in srcs], ["Mine", "EOB2 folder: EOBDATA0.SAV"])
expect("a source's bytes", len(srcs[0][1]()), 46891)
expect("no folders: nothing", eob3_party.eob2_sources(Path(OUT) / "nowhere", Path(OUT) / "no_data"), [])

games.select("eob1")
print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
