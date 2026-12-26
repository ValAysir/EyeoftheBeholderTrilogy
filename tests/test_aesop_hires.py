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

"""(EOB3 step E3-8c) View → Enhanced for EOB3: a replacement picture, under the EOB3 export's
name, drawn where EOB3's own picture shows (the pixels it still owns); nothing extra with no
files. Needs EOB3_DATA."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
import os
import shutil
import sys
import time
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


if not DATA3:
    print("skip: needs EOB3_DATA")
    print("all ok")
    sys.exit(0)

import pygame
pygame.init()
pygame.display.set_mode((1, 1))
from aesop import hires
from aesop.bench import find_res
from aesop.res import ResFile
from aesop.screen import Screen
import export_eob3

res = ResFile(find_res(DATA3))
WRAITH = res.find("Sword wraith")
pals = export_eob3._pals(res)
expect("the export's name for a monster's picture", export_eob3.key_for(res.name(WRAITH), 6, 0, pals),
       "eob3/monsters/sword_wraith/00")

root = Path(OUT) / "aesop_hires"
shutil.rmtree(root, ignore_errors=True)
(root / "eob3" / "monsters" / "sword_wraith").mkdir(parents=True)
red = pygame.Surface((1, 1))
red.fill((255, 0, 0))
pygame.image.save(red, str(root / "eob3" / "monsters" / "sword_wraith" / "00.png"))
dirs = [root / "eob3", root / "common"]

reps = hires.Replacements(res, dirs)
expect("a replacement found", (reps.active, reps.has(WRAITH, 0), reps.has(WRAITH, 1)), (True, True, False))

scr = Screen(res)
scr.palette = [(i, i, i) for i in range(256)]
hires.track(scr, reps)
scr.fill_rect(0, 0, 319, 199, 3)
scr.draw_bitmap(WRAITH, 0, 100, 50)
w, h, px, mask = scr.shape(WRAITH, 0)
solid = [(x, y) for y in range(h) for x in range(w) if mask[y * w + x]]
expect("the monster's pixels owned by its stamp", all(scr.owner[(50 + y) * 320 + 100 + x] for x, y in solid), True)


def frame_canvas(size=(640, 400), smooth=False):
    frame = pygame.Surface((320, 200), depth=8)
    frame.set_palette(scr.palette)
    frame.get_buffer().write(bytes(scr.pixels))
    canvas = pygame.Surface(size)
    pygame.transform.scale(frame.convert(canvas), size, canvas)
    comp = hires.Composer(pygame, reps, smooth=smooth)
    comp.begin(scr)
    comp.draw(canvas, (0, 0, 320, 200), (0, 0) + tuple(size))
    return canvas, comp


canvas, comp = frame_canvas()
sx, sy = solid[len(solid) // 2]
expect("Enhanced: the replacement drawn over the monster", canvas.get_at((2 * (100 + sx), 2 * (50 + sy)))[:3], (255, 0, 0))
expect("... not outside it", canvas.get_at((2 * 99, 2 * 49))[:3], (3, 3, 3))

# a fill over its top half: that half the game's colour, the rest still the replacement
scr.fill_rect(100, 50, 100 + w - 1, 50 + h // 2 - 1, 9)
canvas, comp = frame_canvas()
top = next((x, y) for x, y in solid if y < h // 2)
bottom = next((x, y) for x, y in solid if y >= h // 2 + 2)
expect("covered part stays covered (the game's colour)", canvas.get_at((2 * (100 + top[0]), 2 * (50 + top[1])))[:3], (9, 9, 9))
expect("... the uncovered part still replaced", canvas.get_at((2 * (100 + bottom[0]), 2 * (50 + bottom[1])))[:3], (255, 0, 0))

# Enh. smooth: the replacement smooth-scaled
calls = []
_ss = pygame.transform.smoothscale
pygame.transform.smoothscale = lambda *a, **k: (calls.append(1), _ss(*a, **k))[1]
scr.draw_bitmap(WRAITH, 0, 100, 50)
frame_canvas(smooth=True)
pygame.transform.smoothscale = _ss
expect("Enh. smooth: smoothscale used", bool(calls), True)

# a text over it: no longer the monster's
scr.text_window(0, (0, 0, 319, 199))
scr.text_style(0, res.find("Main font") or next(n for n in res.numbers() if "font" in (res.name(n) or "").lower()))
scr.text_xy(0, 100 + sx - 1, 50 + sy - 1)
scr.print_text(0, "WWWW")
expect("text drawn over it: those pixels not the monster's", any(
    scr.owner[(50 + sy + dy) * 320 + 100 + sx + dx] == 0 for dx in range(4) for dy in range(4)), True)

# no files: nothing tracked, nothing composed
empty = root / "empty"
empty.mkdir()
none = hires.Replacements(res, [empty])
scr2 = Screen(res)
hires.track(scr2, none)
scr2.draw_bitmap(WRAITH, 0, 100, 50)
expect("no files: no stamps kept", (none.active, scr2.owner, scr2.stamps), (False, None, {}))
c2 = hires.Composer(pygame, none)
t0 = time.perf_counter()
for _ in range(100):
    c2.begin(scr2)
    c2.draw(canvas, (0, 0, 320, 200), (0, 0, 640, 400))
expect("no files: compose does nothing (100 frames under 5 ms)", (time.perf_counter() - t0) < 0.005, True)

# the cost with art: 20 stamps at 1280x800
scr.fill_rect(0, 0, 319, 199, 3)
for i in range(20):
    scr.draw_bitmap(WRAITH, i % 6 and 0, (i * 37) % 260, (i * 23) % 120)
big = pygame.Surface((1280, 800))
comp = hires.Composer(pygame, reps)
comp.begin(scr)
comp.draw(big, (0, 0, 320, 200), (0, 0, 1280, 800))         # (the pictures scaled once, as in play)
t0 = time.perf_counter()
for _ in range(10):
    comp.begin(scr)
    comp.draw(big, (0, 0, 320, 200), (0, 0, 1280, 800))
ms = (time.perf_counter() - t0) * 100
print(f"   compose with art: {ms:.2f} ms a frame")
expect("compose with art under 8 ms at 1280x800", ms < 8, True)

# wide: the replacement in its piece
from aesop.wide import WideView
import widescreen as W
scr.fill_rect(0, 0, 319, 199, 3)
scr.draw_bitmap(WRAITH, 0, 40, 20)                          # (in the 3D view)
size = (1280, 800)
canvas = pygame.Surface(size)
view = WideView(pygame, size, "16:10", "sharp", [empty])
view.hires = hires.Composer(pygame, reps)
view.hires.begin(scr)
frame = pygame.Surface((320, 200), depth=8)
frame.set_palette(scr.palette)
frame.get_buffer().write(bytes(scr.pixels))
st = W.State3(rows=(True, True, False), inventory=False, whole=False)
view.compose(canvas, frame, st, [])
x, y = view.to_screen((40 + sx, 20 + sy), st)
expect("wide: the replacement in its piece", canvas.get_at((x + 1, y + 1))[:3], (255, 0, 0))

# (review) a picture drawn inside a clip window: its replacement stays inside the window too
scr.fill_rect(0, 0, 319, 199, 3)
half = w // 2
scr.draw_bitmap(WRAITH, 0, 100, 50, clip=(100, 50, 100 + half - 1, 199))
canvas, comp = frame_canvas()
outside = next((x, y) for x, y in solid if x >= half + 2)
expect("clipped: no replacement outside the clip window",
       canvas.get_at((2 * (100 + outside[0]), 2 * (50 + outside[1])))[:3], (3, 3, 3))
inside = next((x, y) for x, y in solid if x < half - 2)
expect("... but inside it", canvas.get_at((2 * (100 + inside[0]), 2 * (50 + inside[1])))[:3], (255, 0, 0))

# (review) something changing over a replaced picture every frame: one piece kept, still fast
scr.fill_rect(0, 0, 319, 199, 3)
scr.draw_bitmap(WRAITH, 0, 100, 50)
comp = hires.Composer(pygame, reps)
t0 = time.perf_counter()
for i in range(20):
    scr.fill_rect(100 + sx, 50 + sy, 100 + sx, 50 + sy + (i % 5), 9)      # (a bar changing over it)
    scr.draw_bitmap(WRAITH, 0, 100, 50)
    scr.fill_rect(100 + sx, 50 + sy, 100 + sx, 50 + sy + (i % 5), 9)
    comp.begin(scr)
    comp.draw(big, (0, 0, 320, 200), (0, 0, 1280, 800))
ms = (time.perf_counter() - t0) * 50
print(f"   compose, the picture changing every frame: {ms:.2f} ms a frame")
expect("changing every frame: pieces kept bounded (one per picture)", len(comp._pieces) <= len(scr.stamps), True)
expect("... under 8 ms at 1280x800", ms < 8, True)

# (review) pictures no longer showing are forgotten each frame, not only at 255
for i in range(200):
    scr.draw_bitmap(WRAITH, 0, i % 240, (i * 7) % 110)
scr.fill_rect(0, 0, 319, 199, 3)
comp.begin(scr)
expect("hidden pictures forgotten at the next frame", len(scr.stamps), 0)

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
