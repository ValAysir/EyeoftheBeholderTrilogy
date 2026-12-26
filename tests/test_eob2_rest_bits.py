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

"""(the user's EOB2 play test, 11 Dec) A hand or the spellbook stuck "resting" for good:
- saved while a hand rests: the loader readies the hands but kept their timers, and the
  rest's end flipped the ready hand back to resting ("Use bug": Afia's top hand);
- Dispel Magic (EOB2: everyone), death or stone clear every timer - a book or hand resting
  then had nothing to end it ("Spell bug": Giulia's book);
- a hand / book resting with no timer to end it is freed (old saves repaired).
And the camp's "which mage?" picker: its frame drawn in the wide layout, the pad's row frame
hidden while a camp menu is up."""
from _env import SRC, DATA2, OUT  # (paths: see _env.py)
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
import actions
import rules
import saveload
import spells
from game import Game, find_start


def new_game(graphics=False):
    lv = assets.load_level(DATA2, 1, 0)
    return Game(lv, find_start(lv, 1), data_dir=DATA2, load_graphics=graphics)


def run(g, ms):
    for _ in range(ms // 55 + 1):
        rules.update_char_timers(g, 55)


def resting(c):
    return c.disabled_slots & 7


# 1. saved while a hand rests ("Use bug")
g = new_game()
ci = 0
c = g.party[ci]
actions.use_hand(g, ci, 0)
run(g, 18 * 55 + 10)                       # (the result shown; now resting)
expect("a used hand rests", (bool(c.disabled_slots & 1), any(c.events[i] == 4 and c.timers[i] for i in range(10))),
       (True, True))
g2 = saveload.load_save(DATA2, saveload.build_save(g, "rest"), saveload.extras_of(g))
c2 = g2.party[ci]
expect("loaded: the hand ready", c2.disabled_slots & 1, 0)
run(g2, 3000)
expect("... and still ready after the old rest would have ended", c2.disabled_slots & 1, 0)

# 2. Dispel Magic / death / stone while a book and a hand rest ("Spell bug")
g = new_game()
for ci, c in enumerate(g.party):
    if c.present:
        c.disabled_slots |= spells.BOOK_SLOT_DISABLED
        rules.set_char_timer(g, ci, 72, rules.EVT_BOOK_READY_)
        actions.use_hand(g, ci, 0)
rules.remove_all_effects(g, 1)              # (what Dispel Magic does to each, and death, and stone)
c = g.party[1]
expect("the others' rests still end by their timers (not yet)", resting(g.party[0]) != 0, True)
expect("effects cleared: the book and the hands ready (no timer left to end their rest)", resting(c), 0)
run(g, 6000)
expect("... and stay ready", resting(c), 0)
expect("... theirs ended by them", resting(g.party[0]), 0)

# 3. a rest with nothing to end it (an old save) is freed
g = new_game()
c = g.party[2]
c.disabled_slots |= 1 | spells.BOOK_SLOT_DISABLED
run(g, 55)
expect("a hand / book resting with no timer: freed", resting(c), 0)

# 4. a rest's end readies the hand, never flips a ready one to resting
g = new_game()
c = g.party[0]
c.disabled_slots &= ~1
rules.set_char_timer(g, 0, 1, 4)            # (the hand's rest-over, the hand already ready)
run(g, 200)
expect("rest over on a ready hand: still ready", c.disabled_slots & 1, 0)

# 5. the camp's "which mage?" picker
import camp as C
import gamepad
import renderer
g = new_game(graphics=True)
mages = [ci for ci, c in enumerate(g.party) if c.present][:2]
for ci in mages:                             # (two mages with books)
    g.party[ci].cls = 3
g.open_camp()


def pump(n=3):
    for _ in range(n):
        g.update(55)


pump()
gamepad.apply(g, ("dpad", "down"))
gamepad.apply(g, ("dpad", "down"))
gamepad.apply(g, ("face_tap", 1, 1, "a"))     # Memorize Spells
pump()
expect("two mages: the picker is up", (type(g.camp.view).__name__, g.camp.frame_char), ("SelectView", mages[0]))
r = renderer.WideRenderer(g)
screen = pygame.display.set_mode(r.size)


def boxes_picture():
    g.camp.frame_clock = 0
    r._last_key = None
    r.draw(screen, g)
    return pygame.image.tostring(screen, "RGB")


a = boxes_picture()
gamepad.apply(g, ("dpad", "right"))
pump(1)
expect("the D-pad moves the picker", g.camp.frame_char, mages[1])
b = boxes_picture()
expect("wide layout: the picker's frame shows (the picture changes as it moves)", a != b, True)
cr = renderer.ClassicRenderer(g)
cs = pygame.display.set_mode((960, 600))


def classic_picture(row):
    g.pad_row = row
    cr._last_key = None
    g.camp.frame_clock = 0
    cr.draw(cs, g)
    return pygame.image.tostring(cs, "RGB")


expect("in a camp menu the pad's row frame isn't drawn (only the picker's)",
       classic_picture(0) == classic_picture(None), True)

# (review) the other dialogs in game.camp (the defeat screen, NPC talk, script dialogues)
# still draw in every layout
import menus
g.camp = menus.DefeatDialog()
drew = []
for rr, sc in ((cr, cs), (r, screen)):
    try:
        rr._last_key = None
        rr.draw(sc, g)
        drew.append(True)
    except Exception as exc:
        drew.append(f"{type(exc).__name__}: {exc}")
expect("a defeat screen (not the camp) draws, classic and wide", drew, [True, True])

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
