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


"""(trilogy build) Steps 83-84: smooth movement (our addition, transitions.py) - the view's
layers move by depth: a step grows (or shrinks) each depth's things from its place on the
screen to the next one's, a sidestep slides them, near ones faster; a turn pans. Off unless
switched on; nothing but the view's rectangle on the screen is touched. Needs the real pygame."""
from _env import SRC
import os
import sys
from types import SimpleNamespace as NS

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
import transitions as TR

# 1. What kind of move: a turn, a step (forward, back, sideways), or none (a jump, a new level)
lv = object()


def pose(x, y, f, level=lv):
    return (id(level), x, y, f)


expect("turn right", TR.classify(pose(5, 5, 0), pose(5, 5, 1)), "turn_right")
expect("turn left", TR.classify(pose(5, 5, 0), pose(5, 5, 3)), "turn_left")
expect("about turn: none", TR.classify(pose(5, 5, 0), pose(5, 5, 2)), None)
expect("forward (north)", TR.classify(pose(5, 5, 0), pose(5, 4, 0)), "forward")
expect("back", TR.classify(pose(5, 5, 0), pose(5, 6, 0)), "back")
expect("sidestep right (facing north: east)", TR.classify(pose(5, 5, 0), pose(6, 5, 0)), "right")
expect("sidestep left", TR.classify(pose(5, 5, 1), pose(5, 4, 1)), "left")
expect("two squares (a teleporter): none", TR.classify(pose(5, 5, 0), pose(5, 3, 0)), None)
expect("another level: none", TR.classify(pose(5, 5, 0), pose(5, 4, 0, object())), None)
expect("moved and turned (stairs): none", TR.classify(pose(5, 5, 0), pose(5, 4, 1)), None)

# 2. On the screen: the view's rectangle only, its layers moving by depth
W, H = 176 * 2, 120 * 2                                 # (a view at 2x)
RECT = pygame.Rect(10, 5, W, H)
screen = pygame.Surface((W + 20, H + 10))
GREY, RED, BLUE, GREEN, GOLD = (40, 40, 40), (200, 0, 0), (0, 0, 200), (0, 200, 0), (200, 160, 40)


class FakeRenderer:
    """Layers: the backdrop grey; a red block filling depth 3's front rectangle (old pose) -
    the same square blue at depth 2 (any newer pose); a green strip at depth 1 (old pose
    only). A gold frame line on top."""
    def __init__(self):
        self.calls = []

    def view_rect(self):
        return RECT

    def view_layers(self, game, xyf):
        self.calls.append(xyf)
        newer = xyf != (5, 5, 0)
        out = []
        for which in ("back", 3, 2, 1, 0):
            pic = pygame.Surface((W, H), pygame.SRCALPHA)
            pic.fill((0, 0, 0, 0))
            if which == "back":
                pic.fill(GREY)
            elif which == (2 if newer else 3):     # (the same square: a step on, it's a depth nearer)
                x1, y1, x2, y2 = TR.FRONT[which]
                pic.fill(BLUE if newer else RED, (x1 * 2, y1 * 2, (x2 - x1) * 2, (y2 - y1) * 2))
            elif which == 1 and not newer:          # (a strip at its left, like a side wall)
                x1, y1, x2, y2 = TR.FRONT[1]
                pic.fill(GREEN, (x1 * 2, y1 * 2, 16 * 2, (y2 - y1) * 2))
            out.append((which, pic))
        return out

    def view_overlays(self):
        line = pygame.Surface((W, 2))
        line.fill(GOLD)
        return [(line, (RECT.x, RECT.y))]


def at(x, y):
    """The colour at a point of the view, in the 176 x 120 view's units."""
    return tuple(screen.get_at((RECT.x + round(x * 2), RECT.y + round(y * 2))))[:3]


def drawn():
    screen.fill((9, 9, 9))
    screen.fill(GREY, RECT)


TR.ENABLED = True
fr = FakeRenderer()
tr = TR.Transitions()
game = NS(camp=None, parchment=None, defeated=False, player=NS(x=5, y=5, facing=0), level=lv,
          items=NS(changes=0), monsters=None, flying=[])
game.level = NS(faces=[[0]])
drawn()
tr.after_draw(screen, fr, game, 0)
game.player.y = 4                                      # a step forward
drawn()
tr.after_draw(screen, fr, game, 1000)
expect("a step: both poses' layers made", fr.calls, [(5, 5, 0), (5, 4, 0)])
drawn()
tr.after_draw(screen, fr, game, 1000 + TR.STEP_MS // 2)
mid = TR._lerp(TR.FRONT[3], TR.FRONT[2], TR._ease(0.5))   # depth 3's square half way to depth 2's place
expect("half way: depth 3's square has grown towards depth 2's place",
       (at(mid[0] + 1, mid[1] + 6) != GREY, at(mid[0] - 3, mid[1] + 6)), (True, GREY))
expect("... the new view's same square (blue) right over the old there",
       at((mid[0] + mid[2]) / 2, (mid[1] + mid[3]) / 2), BLUE)
expect("... depth 1's old wall gone past the edges (towards the party's own square)",
       at(5, 60) == GREEN or at(5, 60) == GREY, True)
expect("... the frame's line kept on top", tuple(screen.get_at((RECT.x + 50, RECT.y)))[:3], GOLD)
expect("... outside the view untouched", tuple(screen.get_at((2, 2)))[:3], (9, 9, 9))
drawn()
tr.after_draw(screen, fr, game, 1000 + round(TR.STEP_MS * 0.3))
q = TR._lerp(TR.FRONT[3], TR.FRONT[2], TR._ease(0.3))
c = at((q[0] + q[2]) / 2, (q[1] + q[3]) / 2)
expect("earlier on: the old (red) and the new (blue) blended", (c[0] > 0, c[2] > 0), (True, True))
drawn()
tr.after_draw(screen, fr, game, 1000 + TR.STEP_MS + 1)
expect("... done: the renderer's own view, untouched", (tr.anim, at(88, 60)), (None, GREY))

# A sidestep right: depth 3's square slides left by its width, depth 1's faster
fr.calls.clear()
game.player.x = 6
drawn()
tr.after_draw(screen, fr, game, 3000)
expect("the next move: the last pose's layers kept, only the new made", fr.calls, [(6, 4, 0)])
drawn()
tr.after_draw(screen, fr, game, 3000 + TR.SIDE_MS // 2)
e = TR._ease(0.5)
x1, y1, x2, y2 = TR.FRONT[3]
expect("sidestep right: depth 3's square half its width to the left", at(x1 - (x2 - x1) * e + 2, 40) != GREY, True)

# A turn: the view pans
tr = TR.Transitions()
fr = FakeRenderer()
game.player.x, game.player.y, game.player.facing = 5, 5, 0
drawn()
tr.after_draw(screen, fr, game, 0)
game.player.facing = 1
drawn()
tr.after_draw(screen, fr, game, 100)
drawn()
tr.after_draw(screen, fr, game, 100 + TR.TURN_MS // 2)
expect("turning right: the old red square moving out to the left", at(2, 40), RED)

# 3. Not while a dialog covers the view, and not when switched off
tr = TR.Transitions()
drawn()
tr.after_draw(screen, fr, game, 0)
game.camp = object()
game.player.facing = 2
drawn()
tr.after_draw(screen, fr, game, 100)
expect("a dialog open: no slide", (tr.anim, at(88, 60)), (None, GREY))
game.camp = None
TR.ENABLED = False
tr = TR.Transitions()
drawn()
tr.after_draw(screen, fr, game, 0)
game.player.facing = 3
drawn()
tr.after_draw(screen, fr, game, 100)
expect("switched off: the new view at once", (tr.anim, at(88, 60)), (None, GREY))

print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
