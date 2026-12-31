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

"""(EOB3, 30 Dec play test) A redrawn item icon takes the original's place: what the old
icon covered shows round the new one. Needs EOB3_DATA."""
from _env import DATA3, OUT  # (paths: see _env.py)
import os
import shutil
import sys
from pathlib import Path
os.environ["SDL_VIDEODRIVER"] = "dummy"
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


if not DATA3:
    print("skip: EOB3_DATA not set")
    sys.exit(0)

import pygame
pygame.init()
pygame.display.set_mode((320, 200))
from aesop import hires
from aesop.bench import find_res
from aesop.res import ResFile
from aesop.screen import Screen

res = ResFile(find_res(DATA3))
icons = res.find("Icons")
d = Path(OUT) / "eob3_icon_overlay"
shutil.rmtree(d, ignore_errors=True)
(d / "eob3").mkdir(parents=True)
reps = hires.Replacements(res, [d / "eob3"])
redraw = d / "eob3" / (reps.key(icons, 1) + ".png")
redraw.parent.mkdir(parents=True)
pygame.image.save(pygame.Surface((64, 64), pygame.SRCALPHA), str(redraw))     # (all see-through)
reps = hires.Replacements(res, [d / "eob3"])

screen = Screen(res)
hires.track(screen, reps)
screen.fill_rect(0, 0, 319, 199, 7)
screen.draw_bitmap(icons, 1, 200, 40)
drawn = sum(1 for p in screen.pixels if p != 7)
expect("the original is in the game's screen", drawn > 0, True)
composer = hires.Composer(pygame, reps)
composer.begin(screen)
expect("... and left out of the frame shown", set(composer.base(screen.pixels)), {7})
screen.draw_bitmap(icons, 1, 200, 40)                       # (drawn again over itself)
composer.begin(screen)
expect("redrawn in place: still the slot under it", set(composer.base(screen.pixels)), {7})
screen.fill_rect(200, 40, 204, 60, 3)                       # (something drawn over part of it)
composer.begin(screen)
expect("what covers it stays", set(composer.base(screen.pixels)), {3, 7})
composer.begin(screen, hide=(0, 0, 319, 199))
expect("under the gambits page: left as it is", bytes(composer.base(screen.pixels)), bytes(screen.pixels))

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
