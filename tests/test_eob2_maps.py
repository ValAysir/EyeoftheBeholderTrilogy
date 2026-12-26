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

"""The top-down map pictures (trilogy build, step E1): tools/render_maps.py draws
every EOB2 level and sub-level, and EOB1's level 1 as a baseline, into
tests/_out/maps. Needs EOB2_DATA; skips without it."""
from _env import SRC, DATA, OUT, DATA2  # (paths: see _env.py)
import sys
from pathlib import Path

if not DATA2:
    print("skip: EOB2_DATA not set")
    print("FAILS: 0")
    sys.exit(0)

sys.path.insert(0, str(Path(SRC) / "tools"))
import render_maps as R

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


MAPS = Path(OUT) / "maps"
for game, data in (("eob2", DATA2), ("eob1", DATA)):
    out = MAPS / game
    expect(f"{game}: tool runs", R.main(["--game", game, data, str(out)] + (["--levels", "1"] if game == "eob1" else [])), 0)

names2 = sorted(p.name for p in (MAPS / "eob2").glob("LEVEL*.png"))
expect("one picture per EOB2 level and sub-level", len(names2), 22)
expect("sub-level pictures named", [n for n in names2 if "_" in n],
       ["LEVEL11_1.png", "LEVEL16_1.png", "LEVEL1_1.png", "LEVEL3_1.png", "LEVEL7_1.png", "LEVEL8_1.png"])
expect("EOB1 baseline", sorted(p.name for p in (MAPS / "eob1").glob("LEVEL*.png")), ["LEVEL1.png"])

from PIL import Image
CELL = 12
sizes, walls = set(), True
for p in sorted((MAPS / "eob2").glob("LEVEL*.png")) + [MAPS / "eob1" / "LEVEL1.png"]:
    im = Image.open(p).convert("RGB")
    sizes.add(im.size)
    walls &= (255, 255, 255) in {c for _n, c in im.getcolors(1 << 16)}
expect("every picture 34 x 34 cells", sizes, {(34 * CELL, 34 * CELL)})
expect("every picture has walls (white)", walls, True)
im = Image.open(MAPS / "eob2" / "LEVEL4.png").convert("RGB")
cx, cy = (1 + 11) * CELL + CELL // 2, (1 + 5) * CELL + CELL // 2
expect("level 4: the start (blue) at block (11, 5)", im.getpixel((cx, cy)), R.START)
expect("contact sheet", (MAPS / "eob2" / "maps.png").exists(), True)

print("FAILS:", fails)
sys.exit(1 if fails else 0)
