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

"""(trilogy build) Step E7: EOB2's character generation - levels and
experience, a mage's first spells, Turn Undead, the starting kit, and the
screen with EOB2's files. Skips without EOB2's data."""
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


if not DATA2:
    print("skipped: EOB2_DATA isn't set")
    print("FAILS:", fails)
    sys.exit(0)

from items import load_items
from party import Character, start_party

games.select("eob2")
try:
    items = load_items(DATA2)

    def party_of(classes, rng_seed=1):
        chars = []
        for i, cls in enumerate(classes):
            c = Character(id=i, name=f"C{i}", cls=cls, race_sex=0, hp=10, hp_max=10)
            start = games.T.START_LEVELS[cls]
            c.levels = list(start[:3])
            c.experience = [games.T.START_EXPERIENCE // start[3]] * 3
            chars.append(c)
        return start_party(chars, items, random.Random(rng_seed))

    # 0 fighter, 3 mage, 4 cleric, 2 paladin; then 9 fighter/mage/thief
    p = party_of([0, 3, 4, 2])
    q = party_of([9, 5, 0, 0])
    expect("levels and experience: fighter", (p[0].levels, p[0].experience), ([7, 0, 0], [69000] * 3))
    expect("... fighter/mage/thief", (q[0].levels, q[0].experience), ([5, 5, 6], [23000] * 3))
    expect("a mage's first spells (the original's book, and Magic Missile - ours)", hex(p[1].mage_spells_known), hex(0x81CB6 | 8))
    expect("cleric and paladin: Turn Undead in slot 0", (p[2].cleric_spells[0], p[3].cleric_spells[0]), (29, 29))
    expect("... not a fighter", p[0].cleric_spells[0], 0)

    def kit(c):
        return sorted((items.items[i].type, items.items[i].value) for i in c.inventory if i)

    def tmpl(t, v=None):
        it = items.items[t]
        return (it.type, it.value if v is None else v)

    for who, c in (("fighter", p[0]), ("mage", p[1]), ("cleric", p[2]), ("paladin", p[3]), ("thief", q[1])):
        k = kit(c)
        expect(f"{who}: two template-10 items and template 24 / 2", (k.count(tmpl(10)), tmpl(24, 2) in k), (2, True))
    expect("character 0 carries template 93", tmpl(93) in kit(p[0]), True)
    expect("... the others don't", [tmpl(93) in kit(c) for c in p[1:4]], [False] * 3)
    expect("mage: 7, 21 / 4, 21 / 13", [tmpl(7) in kit(p[1]), tmpl(21, 4) in kit(p[1]), tmpl(21, 13) in kit(p[1])],
           [True] * 3)
    expect("cleric: 8, 20 / 49", [tmpl(8) in kit(p[2]), tmpl(20, 49) in kit(p[2])], [True, True])
    expect("paladin: 27, 20 / 49", [tmpl(27) in kit(p[3]), tmpl(20, 49) in kit(p[3])], [True, True])
    expect("thief: 6", tmpl(6) in kit(q[1]), True)
    expect("two empty places", [c.present for c in p[4:6]], [False, False])

    # The screen
    import chargen as CG
    from camp import Event
    from hud import load_hud_graphics
    hudg = load_hud_graphics(DATA2)
    g = CG.CharGen(DATA2, hudg, random.Random(5))
    expect("the screen uses PALETTE.COL", g.palette[:4] == __import__("assets").load_image(
        DATA2, "CHARGEN.CPS", "PALETTE.COL").palette[:4], True)

    def tick(n=1):
        for _ in range(n):
            g.tick(33)

    def key(k):
        g.send(Event("key", key=k))
        tick(15)

    tick(10)
    from PIL import Image
    os.makedirs(OUT + "/e7", exist_ok=True)
    img = Image.frombytes("P", (320, 200), bytes(g.screen))
    img.putpalette([v for rgb in g.palette for v in rgb])
    img.convert("RGB").resize((960, 600), Image.NEAREST).save(OUT + "/e7/eob2_chargen.png")
    key("enter")                 # box 0: race menu
    key("enter")                 # HUMAN MALE
    key("enter")                 # FIGHTER
    key("enter")                 # LAWFUL GOOD
    c = g.chars[0]
    expect("made on the EOB2 screen: a fighter at level 7, 69000", (c.cls, c.levels, c.experience),
           (0, [7, 0, 0], [69000] * 3))
finally:
    games.select("eob1")

print("FAILS:", fails)
sys.exit(1 if fails else 0)
