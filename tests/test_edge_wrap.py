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

"""Past the map's edge, the party steps and reaches as the original does: square
numbers run on modulo 1024 (calcNewBlockPosition: block + offset & 0x3FF), so
north of row 0 is row 31 and west of column 0 is the row above's last column.
(In EOB1's data no such crossing is walkable or clickable; this is the rule.)"""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys
sys.path.insert(0, SRC)
from game import Game, Player
from assets import Level, load_level

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


lv = Level(32, 32, [[(0, 0, 0, 0)] * 32 for _ in range(32)])
expect("ahead: north of row 0 is row 31", lv.ahead(30, 0, 0), (30, 31))
expect("ahead: west of column 0 is the row above's last column", lv.ahead(0, 5, 3), (31, 4))
expect("ahead: east of (31, 31) is (0, 0)", lv.ahead(31, 31, 1), (0, 0))
expect("ahead: inside the map", lv.ahead(4, 4, 2), (4, 5))
small = Level(3, 3, [[(0, 0, 0, 0)] * 3 for _ in range(3)])
expect("a map that isn't 32 x 32 doesn't wrap", small.ahead(0, 0, 0), (0, -1))

g = Game(lv, Player(30, 0, 0))
expect("the party walks north off row 0", (g.move_forward(), g.player.x, g.player.y), (True, 30, 31))
g = Game(small, Player(0, 0, 0))
expect("... not on a small map", g.move_forward(), False)

g = Game(load_level(DATA, 4), Player(30, 0, 0), data_dir=DATA)
expect("EOB1 level 4 (30, 0) north: the wall across the edge stops the party", g.move_forward(), False)
expect("... and clicking it does nothing (special type 255)", g.click_wall(None), False)

print("FAILS:", fails)
sys.exit(1 if fails else 0)
