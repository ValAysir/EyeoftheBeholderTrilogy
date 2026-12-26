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

"""tools/render_maps.py - draw every level of a game from above, to check that its
levels load (our addition: the trilogy build, step E1). Needs Pillow.

    python tools/render_maps.py --game eob2 DATA_DIR OUT_DIR [--levels 1 4 ...]

Writes LEVELn.png (LEVELn_s.png for sub-level s > 0) and maps.png, a sheet of
them all. Rock is grey, open ground black; walls facing open ground white,
doors yellow, the level's own walls (levers, niches, decorated: index 25 and
up) cyan. A red dot marks a block with a script trigger, a green dot a
monster's start, the blue triangle the party's start.
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

import assets  # noqa: E402
import games  # noqa: E402
from assets import FaceKind, Level  # noqa: E402

BACK, ROCK = (0, 0, 0), (70, 70, 70)
WALL, DOOR, SPECIAL = (255, 255, 255), (255, 220, 0), (0, 200, 255)
TRIGGER, MONSTER, START = (230, 40, 40), (40, 220, 40), (60, 120, 255)
FIRST_LEVEL_WALL = 25           # indices from here on are defined by the level's .INF


def _solid(level: Level, x: int, y: int) -> bool:
    return all(level.face_kind(x, y, s) == FaceKind.WALL for s in range(4))


def render_map(level: Level, start: tuple[int, int, int] | None = None, cell: int = 12) -> Image.Image:
    """The level from above: 32 x 32 cells of `cell` pixels in a one-cell border.
    `start` is the party's (x, y, facing)."""
    size = (level.width + 2) * cell
    im = Image.new("RGB", (size, size), BACK)
    d = ImageDraw.Draw(im)

    def box(x, y):
        return (x + 1) * cell, (y + 1) * cell

    for y in range(level.height):
        for x in range(level.width):
            if _solid(level, x, y):
                x0, y0 = box(x, y)
                d.rectangle([x0, y0, x0 + cell - 1, y0 + cell - 1], fill=ROCK)
    # side 0 north, 1 east, 2 south, 3 west: (neighbour dx, dy), the edge's two ends
    sides = {0: ((0, -1), (0, 0, 1, 0)), 1: ((1, 0), (1, 0, 1, 1)),
             2: ((0, 1), (0, 1, 1, 1)), 3: ((-1, 0), (0, 0, 0, 1))}
    for y in range(level.height):
        for x in range(level.width):
            for side, ((dx, dy), (ax, ay, bx, by)) in sides.items():
                kind = level.face_kind(x, y, side)
                nx, ny = x + dx, y + dy
                if kind == FaceKind.OPEN and not level.in_bounds(nx, ny):
                    kind = FaceKind.WALL            # (beyond the map is rock: Level.face)
                if kind == FaceKind.OPEN:
                    continue
                if kind == FaceKind.WALL and (_solid(level, x, y) and (not level.in_bounds(nx, ny)
                                                                  or _solid(level, nx, ny))):
                    continue                # (rock against rock or the map's edge: nothing to see)
                x0, y0 = box(x, y)
                line = [x0 + ax * (cell - 1), y0 + ay * (cell - 1), x0 + bx * (cell - 1), y0 + by * (cell - 1)]
                if kind == FaceKind.DOOR:
                    d.line(line, fill=DOOR, width=3)
                else:
                    wid = level.face(x, y, side)
                    d.line(line, fill=SPECIAL if wid >= FIRST_LEVEL_WALL else WALL, width=1)

    dot = max(2, cell // 5)
    info = level.info
    if info is not None:
        for block in info.triggers:
            x0, y0 = box(block % 32, block // 32)
            d.rectangle([x0 + 2, y0 + 2, x0 + 2 + dot - 1, y0 + 2 + dot - 1], fill=TRIGGER)
        t = info.monster_table
        for k in range(0, len(t), 14):
            block = struct.unpack_from("<H", t, k + 2)[0]
            if t[k] == 0xFF or block == 0:          # (0: parked off the map)
                continue
            x0, y0 = box(block % 32, block // 32)
            d.rectangle([x0 + cell - 2 - dot, y0 + cell - 2 - dot, x0 + cell - 3, y0 + cell - 3], fill=MONSTER)
    if start is not None:
        sx, sy, facing = start
        x0, y0 = box(sx, sy)
        c, r = cell / 2, cell * 0.42
        tip = {0: (0, -1), 1: (1, 0), 2: (0, 1), 3: (-1, 0)}[facing]
        side = (-tip[1], tip[0])
        pts = [(x0 + c + tip[0] * r, y0 + c + tip[1] * r),
               (x0 + c - tip[0] * r + side[0] * r, y0 + c - tip[1] * r + side[1] * r),
               (x0 + c - tip[0] * r - side[0] * r, y0 + c - tip[1] * r - side[1] * r)]
        d.polygon(pts, fill=START)
    return im


def contact_sheet(pictures: list[tuple[str, Image.Image]], columns: int = 6, scale: float = 0.5) -> Image.Image:
    """Every map, smaller, with its name above it."""
    w = int(pictures[0][1].width * scale)
    h = int(pictures[0][1].height * scale)
    label = 14
    rows = (len(pictures) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * (w + 8), rows * (h + label + 8)), (25, 25, 25))
    d = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for i, (name, im) in enumerate(pictures):
        x, y = (i % columns) * (w + 8) + 4, (i // columns) * (h + label + 8) + 4
        d.text((x, y), name, fill=(230, 230, 230), font=font)
        sheet.paste(im.resize((w, h), Image.BOX), (x, y + label))
    return sheet


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--game", default="eob1", choices=sorted(games.REGISTRY))
    ap.add_argument("data_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--levels", type=int, nargs="*", help="only these levels")
    args = ap.parse_args(argv)
    game = games.select(args.game)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    pictures = []
    for n in args.levels or range(1, game.num_levels + 1):
        infos = assets.load_level_infos(args.data_dir, n)
        if not infos:
            print(f"LEVEL{n}.INF not found under {args.data_dir}")
            return 1
        for s in range(len(infos)):
            level = assets.load_level(args.data_dir, n, sub=s)
            if level.number != n:
                print(f"LEVEL{n}: its maze ({infos[s].maz_file}) wasn't found")
                return 1
            lv, sub, x, y, facing = game.start
            name = f"LEVEL{n}" + (f"_{s}" if s else "")
            im = render_map(level, (x, y, facing) if (n, s) == (lv, sub) else None)
            im.save(out / f"{name}.png")
            pictures.append((name, im))
    contact_sheet(pictures).save(out / "maps.png")
    print(f"{len(pictures)} maps in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
