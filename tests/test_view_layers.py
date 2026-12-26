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


"""(trilogy build) Step 84: the view in layers for smooth movement - the floor and ceiling,
then each depth's walls and what's in its squares (scene.SceneBuilder.render_layer): laid
over each other, far to near, they make the view exactly. Skips without EOB_DATA."""
from _env import SRC, DATA
import sys

sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if ok or len(repr(got)) < 200 else repr(got)[:200],
          "" if ok else f"(wanted {want!r})"[:300])


if not DATA:
    print("skip: EOB_DATA not set")
    sys.exit(0)

import games
games.select("eob1")
import assets
from game import Game, Player
from scene import SceneBuilder, VIEW_W, VIEW_H, LAYERS

g = Game(assets.load_level(DATA, 2, 0), Player(2, 3, 3), data_dir=DATA, load_graphics=True)
sb = SceneBuilder(g.level, g.gfx, g.item_gfx, g)
expect("the layers, far to near", LAYERS, ("back", 3, 2, 1, 0))
checked = 0
for (x, y, f) in ((2, 3, 3), (2, 3, 0), (5, 10, 1), (10, 12, 2), (20, 20, 0)):
    if not g.level.in_bounds(x, y):
        continue
    whole = sb.render(x, y, f)
    stack = bytearray(VIEW_W * VIEW_H)
    shown = {}
    for which in LAYERS:
        pix, mask = sb.render_layer(x, y, f, which)
        shown[which] = sum(mask)
        for i, m in enumerate(mask):
            if m:
                stack[i] = pix[i]
    expect(f"({x},{y}) facing {f}: the layers laid over each other make the view", bytes(stack) == whole, True)
    expect("... the backdrop covers it all", shown["back"], VIEW_W * VIEW_H)
    checked += 1
expect("views checked", checked >= 3, True)
partial = [d for d in (3, 2, 1) if 0 < sum(sb.render_layer(2, 3, 0, d)[1]) < VIEW_W * VIEW_H]
expect("a depth's layer is see-through where it has nothing", bool(partial), True)

print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
