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

"""
aesop.automap3 - (EOB3 step 109, our addition) EOB1/2's automap for EOB3.

EOB3's level map is the dungeon class's statics 0-1023, [y * 32 + x]: 255 an open square,
else a wall block (its type picks the pictures "draw walls" uses). Doors, items and the rest
are things (entities: x, y, lvl at offsets 2, 3, 4) standing in squares; a door's class is
named "... door", an item's descends from "items" (a carried one has x, y 255).

Drawn as EOB1/2's (renderer._automap / _draw_minimap): the squares walked on (or the whole
level), the walls round them, doors, items on the floor light blue, the party's triangle and,
in the wide map box, the facing as a letter; what's left to do blue, with an item there purple (todo3).
"""
from __future__ import annotations

import json

OPEN = 255
DOOR, ITEM, SOLID = 1, 2, 3
# Things that may stand in an open square and block it, drawn solid: the "solid wall" family (secret,
# glass, ice walls), trees, statues ... - while they do: `blocks` asks each as EOB3's own step does.
# (our fix) Graves and rubble are walked over, a cut tree or an opened wall no longer blocks.
BLOCKING = ("solid wall", "tree", "movable trees", "grave", "monster wall", "ruins rubble", "ruins statue",
            "temple statue", "temple fountain", "mausoleum pedestal", "wall of force")
ASK_IMPEDANCE, PARTY = 3000, 0                       # ("report" 3000: "impedance" [dungeon], for the kernel's step)
IN_HAND = 0xFFFE                                     # (an item's W:place while it's on the pointer)
DELTAS = ((0, -1), (1, 0), (0, 1), (-1, 0))         # by facing: north, east, south, west
FACING_LETTERS = "NESW"


def read(rt) -> bytes:
    """The party's level's map (1024 bytes), or b"" before there is one."""
    ob = rt.objects
    if not ob.has_class("dungeon"):
        return b""
    for i in range(len(ob.list)):
        if ob.lookup(i) >= 0 and ob.class_of(i) == "dungeon":
            S = ob.statics(i)
            base = ob.cls("dungeon").base
            return bytes(S[base:base + 1024])
    return b""


def taken(ob, i: int) -> bool:
    """Somebody has the item (its x, y may still be the square it lay on)."""
    place = int.from_bytes(ob.statics(i)[0:2], "little")
    return place == IN_HAND or (place < 0x8000 and ob.lookup(place) >= 0 and ob.class_of(place) == "PC")


def blocks(rt, i: int) -> bool:
    """Whether a thing keeps the party out of its square now: EOB3's own answer (-1: it does), kept by
    the thing's class and state."""
    from aesop import acts3
    ob = rt.objects
    known = rt.__dict__.setdefault("_blocks_known", {})
    c = ob.class_of(i)
    key = c, bytes(ob.statics(i)[10:])           # (its flags, open or shut ...)
    if key not in known:
        got = ob.send(i, acts3.msg(rt, "report"), [ASK_IMPEDANCE, PARTY])
        known[key] = got in (-1, 0xFFFF, 0xFFFFFFFF)
    return known[key]


def blocked(rt, level: int) -> set:
    """The squares (x, y) of a level where something standing there stops the party (a shut door, a
    tree, a statue ...)."""
    ob, out = rt.objects, set()
    for i in range(1000, len(ob.list)):              # (the level's own things)
        if ob.lookup(i) < 0:
            continue
        S = ob.statics(i)
        if len(S) < 12 or S[4] != level or (S[2], S[3]) in out:
            continue
        c = ob.class_of(i)
        if c and ob.is_a(c, "entities") and (ob.is_a(c, "doors") or any(
                ob.has_class(k) and ob.is_a(c, k) for k in BLOCKING)) and blocks(rt, i):
            out.add((S[2], S[3]))
    return out


def things(rt, level: int) -> dict:
    """{block: DOOR | ITEM} - the doors and the items on the floor of `level` (a door wins)."""
    ob = rt.objects
    out: dict = {}
    for i in range(len(ob.list)):
        if ob.lookup(i) < 0:
            continue
        c = ob.class_of(i)
        if not c or not ob.is_a(c, "entities"):
            continue
        S = ob.statics(i)
        x, y, lv = S[2], S[3], S[4]
        if lv != level or x >= 32 or y >= 32:
            continue
        b = y * 32 + x
        if ob.is_a(c, "doors"):                       # (review: gates too)
            out[b] = DOOR
        elif any(ob.has_class(k) and ob.is_a(c, k) for k in BLOCKING):
            if out.get(b) != DOOR and blocks(rt, i):
                out[b] = SOLID
        elif out.get(b) not in (DOOR, SOLID) and ob.is_a(c, "items") \
                and not taken(ob, i):     # (our fix: not one just picked up, or come back after a throw)
            out[b] = ITEM
    return out


def letter(pg, pack, ch: str, px: int):
    """The facing's letter as EOB1/2 draws it: from the hi-res FONT8 glyph sheet (16 a row, each
    glyph 8 x 8 in a 10 x 10 cell), `px` square, white; None without the sheet."""
    path = pack.find("ui/fonts/FONT8_glyphs_16_per_row") if pack is not None else None
    if path is None:
        return None
    try:
        sheet = pg.image.load(str(path)).convert_alpha() if pg.display.get_surface() else pg.image.load(str(path))
    except Exception:                                  # noqa: BLE001 (a bad sheet: none)
        return None
    sw, sh = sheet.get_size()
    fx, fy = sw / 160, sh / 80
    c = ord(ch) & 127
    gx, gy = (c % 16) * 10 + 1, (c // 16) * 10 + 1
    piece = sheet.subsurface((round(gx * fx), round(gy * fy), max(1, round(8 * fx)), max(1, round(8 * fy)))).copy()
    piece = pg.transform.smoothscale(piece.convert_alpha() if pg.display.get_surface() else piece, (px, px))
    piece.fill((255, 255, 255, 0), special_flags=pg.BLEND_RGBA_MAX)
    return piece


class Walked:
    """The squares the party has stood on, per level."""

    def __init__(self) -> None:
        self.levels: dict = {}

    def mark(self, level: int, x: int, y: int) -> bool:
        if not (0 <= x < 32 and 0 <= y < 32):
            return False
        bits = self.levels.setdefault(level, bytearray(128))
        b = y * 32 + x
        if bits[b >> 3] & (1 << (b & 7)):
            return False
        bits[b >> 3] |= 1 << (b & 7)
        return True

    def has(self, level: int, b: int) -> bool:
        bits = self.levels.get(level)
        return bool(bits and bits[b >> 3] & (1 << (b & 7)))

    def to_json(self) -> str:
        return json.dumps({str(lv): bytes(bits).hex() for lv, bits in sorted(self.levels.items())})

    @classmethod
    def from_json(cls, text: str) -> "Walked":
        w = cls()
        try:
            for lv, hx in json.loads(text).items():
                bits = bytearray.fromhex(hx)
                if len(bits) == 128:
                    w.levels[int(lv)] = bits
        except (ValueError, AttributeError, TypeError):
            pass
        return w


def draw(pg, surface, rect, level_map: bytes, marks: dict, walked, pose, cell: int, clip=None,
         todo=()) -> None:
    """The map round the party in `rect` (x, y, w, h) of `surface`, `cell` pixels a square,
    the party in the middle. `walked`: (Walked, level) to show only those squares, or None
    for the whole level. `todo`: the squares with something left to do."""
    import renderer as R
    if len(level_map) < 1024 or pose is None:
        return
    level, px, py, facing = pose
    x0, y0, w, h = rect
    old_clip = surface.get_clip()
    surface.set_clip(pg.Rect(clip or rect).clip(old_clip) if old_clip else pg.Rect(clip or rect))
    cols, rows = w // cell + 2, h // cell + 2
    cx, cy = x0 + w // 2 - cell // 2, y0 + h // 2 - cell // 2

    def seen(bx, by):
        return 0 <= bx < 32 and 0 <= by < 32 and (walked is None or walked[0].has(walked[1], by * 32 + bx))

    def solid(bx, by):
        return not (0 <= bx < 32 and 0 <= by < 32) or level_map[by * 32 + bx] != OPEN \
            or marks.get(by * 32 + bx) == SOLID

    line = max(1, cell // 10)
    for my in range(-(rows // 2), rows // 2 + 1):
        for mx in range(-(cols // 2), cols // 2 + 1):
            bx, by = px + mx, py + my
            if not seen(bx, by):
                continue
            rx, ry = cx + mx * cell, cy + my * cell
            b = by * 32 + bx
            if solid(bx, by) or marks.get(b) == SOLID:
                surface.fill(R.MAP_SOLID, (rx, ry, cell, cell))
                continue
            mark = marks.get(b, 0)
            surface.fill(R.MAP_MARK_COLOURS.get((mark == ITEM) + 2 * (b in todo), R.MAP_OPEN), (rx, ry, cell, cell))
            for side, (dx, dy) in enumerate(DELTAS):
                if solid(bx + dx, by + dy):
                    r = {0: (rx, ry, cell, line), 1: (rx + cell - line, ry, line, cell),
                         2: (rx, ry + cell - line, cell, line), 3: (rx, ry, line, cell)}[side]
                    surface.fill(R.MAP_LINE, r)
            if mark == DOOR:                         # (a bar across the way through)
                t = max(2, cell // 5)
                across_ns = solid(bx - 1, by) and solid(bx + 1, by)
                r = (rx, ry + (cell - t) // 2, cell, t) if across_ns else (rx + (cell - t) // 2, ry, t, cell)
                surface.fill(R.DOOR, r)
    fx, fy = DELTAS[facing & 3]
    rx_, ry_ = DELTAS[(facing + 1) & 3]
    mx, my = cx + cell / 2, cy + cell / 2
    s = cell * 0.42
    tri = [(mx + fx * s, my + fy * s), (mx - fx * s + rx_ * s * 0.8, my - fy * s + ry_ * s * 0.8),
           (mx - fx * s - rx_ * s * 0.8, my - fy * s - ry_ * s * 0.8)]
    pg.draw.polygon(surface, R.PLAYER, tri)
    surface.set_clip(old_clip)
