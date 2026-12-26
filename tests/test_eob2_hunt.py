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


"""(trilogy build) What a bug hunt through EOB2 found (30 Nov): sub-level saves, items in the
air at the stairs, items that wouldn't leave the backpack, --level in EOB2, rest refused where a
script forbids it, forcing EOB2's doors, and EOB2's own wording. Skips without EOB2_DATA."""
from _env import SRC, DATA2, OUT, STUBS  # (paths: see _env.py)
import os
import subprocess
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


if not DATA2:
    print("skip: EOB2_DATA not set")
    sys.exit(0)

import games
games.select("eob2")
import game as G
import saveload
from assets import load_level


def attempt(f):
    try:
        return f()
    except Exception as e:
        return f"{type(e).__name__}: {e}"


# 1. A save made on a sub-level loads and plays: its monsters keep their kinds (the .INFs'
#    monster props as the original's one table has them: each sub-level's over the one before).
for lv in (1, 7, 8, 11):
    g = G.Game(load_level(DATA2, lv, 0), G.Player(1, 1, 0), data_dir=DATA2)
    st = G.find_start(load_level(DATA2, lv, 1), lv)
    g.change_level(lv, st.y * 32 + st.x, 0, 1)
    g2 = saveload.load_save(DATA2, saveload.build_save(g), saveload.extras_of(g))
    kindless = sorted({m.type for m in g2.monsters.monsters if m.block and m.level_kind is None})

    def run(g2=g2):
        for _ in range(300):
            g2.update(55)
        return "runs"
    expect(f"a save on {lv}b: every monster has its kind, and it plays", (kindless, attempt(run)), ([], "runs"))

# 2. Changing level with several items in the air (the stairs' scripts move some of them)
for (lv, x, y, f) in [(1, 15, 17, 3), (11, 13, 2, 1), (12, 19, 13, 2)]:
    g = G.Game(load_level(DATA2, lv, 0), G.Player(x, y, f), data_dir=DATA2)
    dag = next(i for i, it in enumerate(g.items.items) if i and it.block != -1 and it.type in (3, 1, 2, 0))
    for side in (0, 1, 0):
        g.hand = g.items.duplicate(dag)
        g.throw_hand(side)
        g.update(55)
    expect(f"level {lv}: down the stairs with three items in the air", attempt(lambda: (g.move_forward(), "ok")[1]),
           "ok")

# 3. Items flagged 0x20 leave the backpack (EOB2: only the hands hold on to them -
#    validateInventorySlotForItem, slot < 2)
import inventory
g = G.new_game_from(DATA2)
for template in (429, 407, 47):
    item = g.items.duplicate(template)
    c = g.party[0]
    c.inventory[5] = item
    expect(f"EOB2: item {template} ({g.items.name(item) if hasattr(g.items, 'name') else item!r}, 0x20) can be taken out of the backpack",
           inventory.can_put(g, 0, 5, 0), True)
    c.inventory[5] = 0

# 4. --level N in EOB2 starts there
START = r"""
import sys, game
real = game.Game.__init__
def init(self, level, player, *a, **k):
    real(self, level, player, *a, **k)
    print("START", self.level_number)
game.Game.__init__ = init
sys.argv = ["game.py"] + sys.argv[1:]
try:
    game.main()
except SystemExit:
    pass
"""
env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(Path(STUBS) / "fakepg"), SRC]),
           EOB_SAVE_DIR=__import__("tempfile").mkdtemp())
for lv in (2, 13):
    r = subprocess.run([sys.executable, "-c", START, "--game", "eob2", "--data-dir", DATA2, "--no-launcher",
                        "--mute", "--skip-title", "--default-party", "--level", str(lv)], cwd=OUT, env=env,
                       capture_output=True, text=True, timeout=600)
    expect(f"--game eob2 --level {lv}: starts there, no traceback",
           ([l for l in r.stdout.splitlines() if l.startswith("START")][-1:], "Traceback" in r.stderr),
           ([f"START {lv}"], False))

# 5. Rest refused where a script forbids it (restParty: "You do not feel it is safe to rest here.");
#    and the script's word holds across levels (EoBInfProcessor keeps _preventRest)
import camp
g = G.new_game_from(DATA2)
g.prevent_rest = 1
hurt = g.party[1]
hurt.hp = 1
gen = camp.Camp(g).rest_party(until_healed=True)
first = attempt(lambda: next(gen))
expect("rest where a script forbids it: refused with EOB2's line, no healing",
       (first if isinstance(first, str) else type(first).__name__, g.messages[-1:], hurt.hp),
       ("StopIteration: True", ["You do not feel it is safe to rest here."], 1))
lv, sub = g.level_number, getattr(g.level, "sub", 0)
st = G.find_start(load_level(DATA2, 5, 0), 5)
g.change_level(5, st.y * 32 + st.x, 0, 0)
expect("... still forbidden after a level change (until a script allows it)", g.prevent_rest, 1)

# 6. Forcing EOB2's stuck doors (wall 51: clickedDoorPry) - becomes the other door kind 8? no: EOB2's
#    rule: 51 -> 8, else 18; and EOB2's own messages.
T = games.current().tables
g = G.new_game_from(DATA2)
for c in g.party:
    c.strength = 18
x, y = 5, 5
g.level.set_face(x, y, 0, 51)
g.level.set_face(x, y, 2, 51)
import random
g.open_door = lambda block: None                         # (the door as forcing leaves it)
for seed in range(40):
    g.rng = random.Random(seed)
    g.force_door(y * 32 + x, 0)
    if g.level.face(x, y, 0) != 51:
        break
expect("forcing EOB2's stuck door (51) makes it door 8, with EOB2's line",
       (g.level.face(x, y, 0), "You force the door." in g.messages), (8, True))
for c in g.party:
    c.hp = 0
g.force_door(y * 32 + x, 0)
expect("... nobody able: EOB2's line", g.messages[-1], "You are not capable of forcing the door.")

# 7. EOB2's own wording
import rules
import inventory as I
g = G.new_game_from(DATA2)
food = next(i for i, it in enumerate(g.items.items) if i and it.type in (I.TYPE_RATIONS, I.TYPE_IRON_RATIONS))
g.hand = g.items.duplicate(food)
g.items.items[g.hand].value = -1
I.eat_held_item(g, 0)
expect("rotten food: EOB2's line", g.messages[-1], "That food is rotten!  You don't want to eat that!")
import camp
expect("camp: no mage able - EOB2's line", games.text("S_NO_MAGE", camp.S_NO_MAGE),
       " \r You do not have\r a mage in your\r party.")

games.select("eob1")
print("ok" if not fails else f"{fails} failed")
sys.exit(1 if fails else 0)
