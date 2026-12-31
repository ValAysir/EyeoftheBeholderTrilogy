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

"""(EOB3, 30 Dec play test 2) Summoned in the game itself (SDL's dummy driver): the book and
holy symbol still in hand, the first spells memorised, the pad answering "which mage?" and
memorising. Needs EOB2_DATA and EOB3_DATA (with SAVEGAME)."""
from _env import DATA2, DATA3, OUT  # (paths: see _env.py)
import os
import shutil
import sys
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


if not DATA2 or not DATA3 or not (Path(DATA3) / "SAVEGAME").is_dir():
    print("skip: EOB2_DATA and EOB3_DATA (with SAVEGAME) needed")
    sys.exit(0)

import random
import chargen
import eob3_faces
import eob3_party
import games
import hud as H
from aesop import acts3, host, party3

eob3_faces._no_search = True
games.select("eob2")
gen = chargen.CharGen(DATA2, H.load_hud_graphics(DATA2), random.Random(7), start_level=11,
                      experience=eob3_party.eob3_experience)
for i, (name, cls) in enumerate([("BRUNO", 0), ("ELLA", 3), ("MAX", 4), ("RIA", 3)]):
    c = gen.chars[i]
    c.name, c.race_sex, c.cls = name, 0, cls
    gen.generate_stats(i)
four = [gen.chars[i] for i in range(4)]
items = eob3_party.new_party_items(four, DATA2, random.Random(8))
kind = lambda n: items.items[n].type if n else None
for c, want in ((four[1], 29), (four[2], 30), (four[3], 29)):      # (the book / symbol into the off hand)
    at = next(k for k, n in enumerate(c.inventory) if kind(n) == want)
    c.inventory[at], c.inventory[1] = c.inventory[1], c.inventory[at]
save = eob3_party.party_file(four, items, "SIX")
games.select("eob1")

seen = {}
tick = host.Host._pad_tick


def watch(self, ms):
    tick(self, ms)
    rt = self.runtime
    if self._party() is None:
        return
    if self.frames == 395:
        ob = rt.objects
        seen["hands"] = [ob.class_of(p.hands[1]) for p in party3.party(rt)[1:4]]
        seen["spells"] = [party3.memorised(rt, p, n) for p, n in zip(party3.party(rt)[1:4], (13, 112, 13))]
    if self.frames in (515, 600, 700, 790):
        seen[self.frames] = (self._pad_screen(), acts3.spell_page(rt))


host.Host._pad_tick = watch
host.Host.pick_eob2_save = lambda self: save


def press(at, name):
    return [(at, ("pad", "button", name)), (at + 4, ("pad", "button_up", name))]


base = Path(OUT) / "summonplay"
shutil.rmtree(base, ignore_errors=True)
script = [(20, ("click", 160, 134)), (80, ("click", 160, 161))] + press(420, "back") + press(460, "dpad_down") \
    + press(470, "dpad_down") + press(480, "dpad_down") + press(490, "a") + press(540, "dpad_right") + press(560, "a") + press(660, "b") \
    + press(730, "b") + [(820, ("close",))]
code, h = host.run(DATA3, input_script=script, window=(640, 400), save_base=base)
expect("the book / holy symbol still in the off hand", seen.get("hands"), ["spellbook", "holy symbol", "spellbook"])
expect("Magic Missile / Cure Light Wounds memorised", seen.get("spells"), [1, 1, 1])
expect("which mage?: the pad's target screen", seen.get(515), ("target", False))
expect("... A on the second box: her memorise page, a menu", seen.get(600), ("menu", True))
expect("... B: back in the camp", seen.get(700), ("menu", False))
expect("... B again: camp broken", seen.get(790), ("dungeon", False))

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
