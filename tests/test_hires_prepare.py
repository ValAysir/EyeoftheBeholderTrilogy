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


"""(trilogy build) Step 80: the enhanced graphics' pictures prepared once for quick drawing
(cut to the part that shows; opaque ones without alpha) draw exactly the same pixels.
Needs the real pygame; the game frames need EOB_HIRES (a hi-res folder) as well."""
from _env import SRC, DATA, DATA2  # (paths: see _env.py)
import os
import sys

sys.path.insert(0, SRC)
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


try:
    import pygame
    pygame.Surface((1, 1)).get_bounding_rect
except Exception:
    print("skip: no pygame")
    sys.exit(0)
pygame.display.init()
pygame.font.init()
pygame.display.set_mode((64, 64))
from hires_pygame import PygameBackend

B = PygameBackend()

# 1. Pictures of each kind, drawn plainly and prepared, over the same busy background
back = pygame.Surface((200, 150))
for y in range(150):
    for x in range(0, 200, 10):
        back.fill(((x * 7 + y) % 256, (y * 3) % 256, (x + y * 5) % 256), (x, y, 10, 1))


def kind(name):
    pic = pygame.Surface((90, 70), pygame.SRCALPHA)
    pic.fill((0, 0, 0, 0))
    if name == "opaque":
        pic.fill((200, 30, 60, 255))
    elif name == "margins":                        # see-through round a solid middle
        pic.fill((10, 200, 90, 255), (20, 15, 40, 30))
    elif name == "soft":                           # half see-through edges
        pic.fill((10, 200, 90, 255), (20, 15, 40, 30))
        pic.fill((250, 250, 0, 128), (10, 5, 60, 6))
    elif name == "empty":
        pass
    return pic


for name in ("opaque", "margins", "soft", "empty"):
    pic = kind(name)
    plain, prepared = back.copy(), back.copy()
    clip = (5, 8, 190, 140)
    B.blit(plain, pic, 37, 21, clip)
    got, dx, dy = B.prepare(pic)
    if got is not None:
        B.blit(prepared, got, 37 + dx, 21 + dy, clip)
    expect(f"{name}: the same pixels", pygame.image.tobytes(plain, "RGB") == pygame.image.tobytes(prepared, "RGB"), True)
    expect(f"... {'nothing to draw' if name == 'empty' else 'smaller or plain'}",
           got is None if name == "empty" else (got.get_size() != (90, 70) or not got.get_flags() & pygame.SRCALPHA),
           True)

# 2. A whole enhanced frame, with and without preparing (needs a hi-res folder)
HIRES = os.environ.get("EOB_HIRES")
if HIRES and DATA2:
    import games
    games.select("eob2")
    import renderer as R
    import paths
    from game import Game, Player, load_level
    R.EnhancedRenderer.HIRES_DIRS = tuple(paths.hires_dirs(HIRES, "eob2"))
    R.GRAPHICS = "enhanced"
    lv, sub, sx, sy, sf = games.current().start
    g = Game(load_level(DATA2, lv, sub), Player(sx, sy, sf), data_dir=DATA2, load_graphics=True)
    screen = pygame.display.set_mode(R.ClassicRenderer.window_size())
    frames = []
    for prepare in (False, True):
        quick = ("prepare", "view", "flatten")      # (without them: as before)
        if not prepare:
            saved = {n: getattr(PygameBackend, n) for n in quick}
            for n in quick:
                delattr(PygameBackend, n)
        else:
            for n, f in saved.items():
                setattr(PygameBackend, n, f)
        r = R.make_renderer(g)
        shots = []
        for _ in range(4):
            g.turn_right()
            g.update(16)
            r.draw(screen, g)
            shots.append(pygame.image.tobytes(screen, "RGB"))
        frames.append(shots)
    expect("a game's frames: the same pixels", frames[0] == frames[1], True)
else:
    print("     (no EOB_HIRES: the whole-frame check skipped)")

print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
