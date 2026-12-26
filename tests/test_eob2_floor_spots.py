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

"""(our addition) EOB2's floor spots with the controller: Darkmoon level 6's soil (23,25),
planted by clicking it with a tropelet seed. Left / right flicks reach its halves; another item
there: "Nothing happens."; an empty hand: EOB2's own line."""
from _env import SRC, DATA2  # (paths: see _env.py)
import os
import sys
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


if not DATA2:
    print("skip: needs EOB2_DATA")
    print("all ok")
    sys.exit(0)

import pygame
pygame.init()
pygame.display.set_mode((1, 1))
import games
games.select("eob2")
import assets
import gamepad
from game import Game, find_start

SOIL, SEED = 823, 261                     # (level 6's soil; one of its four tropelet seeds)
SIDES = {"south": (SOIL + 32, 0), "north": (SOIL - 32, 2), "west": (SOIL - 1, 1), "east": (SOIL + 1, 3)}


def at(start, facing, hand=None):
    lvl = assets.load_level(DATA2, 1, 0)
    g = Game(lvl, find_start(lvl, 1), data_dir=DATA2, load_graphics=True)
    g.change_level(6, start, facing)
    if hand == "seed":
        g.set_hand(SEED, announce=False)
    elif hand == "sword":
        it = g.party[0].inventory[0]
        g.party[0].inventory[0] = 0
        g.set_hand(it, announce=False)
    msgs = []
    g.show = lambda m, *a, **k: msgs.append(m)
    return g, msgs


def flick(g, d):
    before = [list(r) for r in g.level.faces]
    gamepad.flick(g, d)
    return [list(r) for r in g.level.faces] != before


g, _ = at(*SIDES["south"])
expect("the soil is a floor spot", g.floor_spot(SOIL), True)
expect("... the square beside it isn't", g.floor_spot(SOIL + 1), False)

for side, (start, facing) in SIDES.items():
    for d in ("left", "right", "up"):
        g, msgs = at(start, facing, "seed")
        expect(f"from the {side}, flick {d} with the seed: the teleport", (flick(g, d), g.hand), (True, 0))

g, msgs = at(*SIDES["south"])
flick(g, "left")
expect("empty hand: EOB2's own line", msgs, ["the floor feels soft here."])
g, msgs = at(*SIDES["south"], "sword")
sword = g.hand
changed = flick(g, "left")
expect("another item: Nothing happens., still in hand, nothing changed", (msgs, g.hand == sword, changed),
       (["Nothing happens."], True, False))
g, msgs = at(*SIDES["south"], "sword")
flick(g, "right")
expect("... right flick too", msgs, ["Nothing happens."])

# (review) a seed lying on the soil (where the old left flick dropped it): an empty hand's
# left / right flick picks it up first
for d, area in (("left", 2), ("right", 3)):
    g, msgs = at(*SIDES["south"], "seed")
    g.floor_click(area)                       # (the seed put down on the soil's floor, that side)
    flick(g, d)
    expect(f"empty hand, a seed lying there: flick {d} picks it up", g.hand, SEED)

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
