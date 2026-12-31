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

"""(EOB3 step E3-8b, task 4) EOB3 in the wide layout (SDL's dummy driver; window mouse input
from the script as ("wmove"/"wclick", x, y)): the dungeon as pieces and the title as the
whole frame, a mapped click taking an item, the pointer over the background, the message
history, 16:9, and "original" as before. Needs EOB3_DATA (with SAVEGAME)."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
import os
import shutil
import sys
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


if not DATA3 or not (Path(DATA3) / "SAVEGAME").is_dir():
    print("skip: EOB3_DATA (with SAVEGAME) needed")
    sys.exit(0)

import pygame
import widescreen as W
import eob3_pad as P
from aesop import host
from aesop.wide import WideView, BACKGROUND

START = [(20, ("click", 160, 118)), (60, ("click", 60, 21))]      # Continue, Quick Start Party
SEEN = {}
_orig = host.Host._pad_tick


def _watch(self, ms):
    _orig(self, ms)
    if self.wide is not None:
        SEEN.setdefault(self.frames, (self._wide_state(), self.runtime.screen.pointer, self.runtime.events.pointer()))


host.Host._pad_tick = _watch


def run(tag, script, layout="wide", window=(1280, 800)):
    SEEN.clear()
    base = Path(OUT) / "wideplay" / tag
    shutil.rmtree(base, ignore_errors=True)
    end = max(s[0] for s in script) + 40 if script else 140
    return host.run(DATA3, input_script=START + sorted(script, key=lambda s: s[0]) + [(end, ("close",))],
                    window=window, save_base=base, layout=layout)


pygame.init()
pygame.display.set_mode((1280, 800))
wv = WideView(pygame, (1280, 800), "16:10", "sharp", [])


def centre(r):
    return (r[0] + r[2]) // 2, (r[1] + r[3]) // 2


portrait = wv.to_screen(centre(P.PORTRAITS[0]), W.State3())
slot = wv.to_screen((188, 47), W.State3(inventory=True, side="left"))
code, h = run("inventory", [(200, ("wclick",) + portrait), (260, ("wclick",) + slot)])
expect("dungeon: pieces, not whole; the wide canvas", (SEEN[150][0].whole, h.canvas.get_size()), (False, (1280, 800)))
expect("title: whole frame", SEEN[10][0].whole, True)
expect("a mapped portrait click opens the inventory, the second row still shown",
       (SEEN[240][0].inventory, SEEN[240][0].rows[:2]), (True, (True, True)))
expect("a mapped slot click takes the item (the pointer becomes it)", SEEN[290][1] != SEEN[240][1], True)
h.pg.image.save(h.canvas, str(Path(OUT) / "eob3_wide.png"))

code, h = run("pointer", [(200, ("wmove", 20, 20))])
expect("background: the game's pointer not moved", SEEN[230][2], SEEN[190][2])
# (step 111) EOB3's arrow: the system's pointer (as EOB1/2's), not drawn by us
expect("background: the system's pointer at the mouse", h._system_pointer, True)
mx, my, mw, mh = W.MESSAGE_BOX
k = 1280 / 1920
bright = any(sum(h.canvas.get_at((int(x * k), int(y * k)))[:3]) > 600
             for x in range(mx + 18, mx + mw - 18, 2) for y in range(my + 18, my + 120, 2))
expect("history shown in the message box", bright, True)

code, h = run("padafter", [(200, ("wmove", 640, 300)), (230, ("pad", "button", "y")), (234, ("pad", "button_up", "y"))])
expect("the pad after the mouse: the pointer follows the game's again", h.mouse_pos, None)

view = wv.to_screen((88, 60), W.State3())
wv9 = WideView(pygame, (1280, 720), "16:9", "sharp", [])
view9 = wv9.to_screen((88, 60), W.State3())
code, h = run("wide169", [(200, ("wmove",) + view9)], layout="wide_16_9", window=(1280, 720))
expect("16:9: the canvas, and a mapped move reaching (88, 60)", (h.canvas.get_size(), SEEN[230][2]), ((1280, 720), (88, 60)))

code, h = run("original", [], layout="original", window=(640, 400))
expect("original unchanged", (h.canvas.get_size(), h.wide), ((640, 400), None))
print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
