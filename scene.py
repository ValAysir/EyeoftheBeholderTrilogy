# Eye of the Beholder clone in Python
# Copyright (C) 2026 The EOB Python clone authors
#
# Portions of this file are based on ScummVM's kyra engine
# (https://www.scummvm.org), Copyright (C) the ScummVM Team, licensed
# under the GNU General Public License version 3 or later.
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
scene.py - Builds the original first-person dungeon view from wall tiles.

Pure Python (no Pygame), so the output can be checked by saving it as an
image. The result is a 176x120 buffer of palette indices, exactly the size
of EOB's view window in the top-left corner of the play screen.

How the original draws the view
-------------------------------
EOB doesn't project walls. Every wall piece for every position in view is
pre-drawn and cut into 8x8 tiles (the .VCN file). The .VMP file says which
tile goes where: the view is a grid of 22 x 15 tiles, and for each of the
wall positions below there is a fixed rectangle of grid cells to fill.

        Visible blocks (P = party, looking up the page)

         0 |  1 |  2 |  3 |  4 |  5 |  6       depth 3
           |  7 |  8 |  9 | 10 | 11 |          depth 2
                | 12 | 13 | 14 |               depth 1
                | 15 | 16 | 17 |               depth 0 (16 = party's block)
                     (P)

Drawing starts with the floor/ceiling backdrop, then paints wall pieces from
the far ones to the near ones, so nearer walls cover farther ones. Side
walls on the left are drawn as-is; the matching right-hand pieces are the
same tiles mirrored, which is why the .VMP only stores one side.

The slot positions and ordering follow ScummVM's reimplementation of the
original renderer (engines/kyra, KyraRpgEngine::generateBlockDrawingBuffer).
"""

from __future__ import annotations

import drawlist
import wallview
from games import T
from assets import FLAG_SHAPE, Level, LevelGraphics, Shape

GRID_W, GRID_H = 22, 15          # view size in 8x8 tiles
VIEW_W, VIEW_H = GRID_W * 8, GRID_H * 8   # 176 x 120 pixels
BACKDROP = GRID_W * GRID_H       # 330: offset of the floor/ceiling layer
WALL_SET_SIZE = 431              # .VMP entries per wall set

# Where each tile-rectangle of a wall set starts inside its 431 entries.
VMP_OFFSETS = (102, 97, 129, 117, 81, 159, 45, 239, 0)

# The pieces' names (as export_assets.py names their pictures), by offset.
PIECE_NAMES = {102: "d3_side_outer", 97: "d3_side_inner", 129: "d3_front", 117: "d2_side_outer",
               81: "d2_side_inner", 159: "d2_front", 45: "d1_side", 239: "d1_front", 0: "d0_side"}

# (our addition: wallview.py) The pieces of walls running away from the party: the depth plane they
# start at, and how many squares to the side they are by the grid column they're placed at.
SIDE_PIECES = {102: (3, {-2: 3, 2: 2, 21: 3, 17: 2}), 97: (3, {8: 1, 13: 1}), 117: (2, {0: 2, 20: 2}),
               81: (2, {6: 1, 14: 1}), 45: (1, {3: 1, 16: 1}), 0: (0, {0: 1, 19: 1})}
FRONT_PIECES = {129: 3, 159: 2}
D1_FRONT = 239

# Visible block slots as (lateral, depth): lateral is blocks to the right.
SLOTS = ([(lat, 3) for lat in range(-3, 4)] +
         [(lat, 2) for lat in range(-2, 3)] +
         [(lat, 1) for lat in range(-1, 2)] +
         [(lat, 0) for lat in range(-1, 2)])

# (trilogy build: smooth movement) the view's layers, far to near: the floor and ceiling,
# then each depth's walls and what's in its squares (render_layer)
LAYERS = ("back", 3, 2, 1, 0)

FLIP = 0x4000
OVERLAY = 0x8000
TILE_MASK = 0x3FFF

DELTAS = ((0, -1), (1, 0), (0, 1), (-1, 0))   # N, E, S, W

# Which side of each slot can carry decorations, as (front-ish, side) pairs
# per slot: 0 = the side facing the party, 1 = side facing right,
# 2 = side facing left, None = nothing drawn there.
_F, _R, _L, _N = 0, 1, 2, None
DECO_SIDES = (
    _N, _N,  _F, _R,  _F, _R,  _F, _N,  _F, _L,  _F, _L,  _N, _N,   # depth 3: slots 0-6
    _F, _R,  _F, _R,  _F, _N,  _F, _L,  _F, _L,                     # depth 2: slots 7-11
    _F, _R,  _F, _N,  _F, _L,                                       # depth 1: slots 12-14
    _N, _R,  _F, _N,  _N, _L,                                       # depth 0: slots 15-17
)


class SceneBuilder:
    """Turns (level, position, facing) into a 176x120 indexed view."""

    def __init__(self, level: Level, gfx: LevelGraphics, item_gfx=None, objects=None):
        """`objects`, when given, supplies what's lying and flying about:
        `.items` (items.ItemWorld for this level) and `.flying` (a list of
        objects with block, pos, item, direction). `item_gfx` is
        assets.ItemGraphics."""
        self.level = level
        self.gfx = gfx
        self.item_gfx = item_gfx
        self.objects = objects
        self.drawn: dict = {}        # (our addition: hitfx) a monster's id -> where the view shows it: x, y, w, h
        self.teleporter_pulse = 0    # flips about twice a second (set by the game)
        self._pieces = {}            # (enhanced graphics) wall pieces as pictures
        self._only = None            # (smooth movement) the one layer being drawn (LAYERS), or None
        self._depth = None           # ... the depth build_grid is placing
        self._cell_depth = [None] * (BACKDROP * 2)   # ... which depth last wrote each grid cell

    def _slot_blocks(self, x: int, y: int, facing: int) -> list[tuple[int, int]]:
        """The 18 slots' squares as (x, y). Past the map's edge the original's square
        numbers run on modulo 1024 (block + offset & 0x3FF), so a view out of the map
        shows its other side (our fix, found by the view references: we showed rock)."""
        fdx, fdy = DELTAS[facing]
        rdx, rdy = DELTAS[(facing + 1) % 4]
        out = []
        for lat, depth in SLOTS:
            bx, by = x + fdx * depth + rdx * lat, y + fdy * depth + rdy * lat
            if not self.level.in_bounds(bx, by) and self.level.width == 32 and self.level.height == 32:
                b = (by * 32 + bx) & 0x3FF
                bx, by = b % 32, b // 32
            out.append((bx, by))
        return out

    def _visible_blocks(self, x: int, y: int, facing: int) -> list[int | None]:
        """Square numbers (y * 32 + x) for the 18 slots; None off the map."""
        return [by * 32 + bx if self.level.in_bounds(bx, by) else None
                for bx, by in self._slot_blocks(x, y, facing)]

    # -- Step 1: which wall index is on each relevant side of each slot ------

    def _visible(self, x: int, y: int, facing: int):
        """For each of the 18 slots: (front, side_facing_right, side_facing_left)
        wall indices. 'front' is the side of the block that faces the party."""
        fdx, fdy = DELTAS[facing]
        rdx, rdy = DELTAS[(facing + 1) % 4]
        front = (facing + 2) % 4
        right = (facing + 1) % 4     # side pointing to the party's right
        left = (facing + 3) % 4
        out = []
        for bx, by in self._slot_blocks(x, y, facing):
            out.append((self.level.face(bx, by, front),
                        self.level.face(bx, by, right),
                        self.level.face(bx, by, left)))
        return out

    # -- Step 2: fill the 22x15 tile grid ------------------------------------------

    def _place(self, buf, start_x, start_y, wall, offset, w, h, mirrored=False):
        """Copy a w x h rectangle of .VMP entries for `wall` into the grid."""
        wall_set = self.level.vmp_map[wall]
        if not wall_set:
            return
        vmp = self.gfx.vmp
        base = (wall_set - 1) * WALL_SET_SIZE + offset + BACKDROP
        rec = drawlist.current
        if rec is not None and rec.scene is self:
            if self._only is None or self._only == self._depth:
                self._record_piece(rec, buf, wall_set, offset, base, start_x, start_y, w, h, mirrored)
            elif offset == -BACKDROP:          # (another layer: its see-through tiles still need the backdrop)
                self._record_backdrop(base, w, h, mirrored)
        for row in range(h):
            for col in range(w):
                gx = start_x + col
                if not 0 <= gx < GRID_W:
                    continue
                src = base + row * w + (w - 1 - col if mirrored else col)
                v = vmp[src]
                if not v:
                    continue
                if mirrored:   # mirroring a piece also mirrors each tile in it
                    v ^= FLIP
                buf[(start_y + row) * GRID_W + gx] = v
                self._cell_depth[(start_y + row) * GRID_W + gx] = self._depth

    def _record_backdrop(self, base, w, h, mirrored):
        """The floor and ceiling as a picture, kept for the see-through tiles
        drawn over it, without noting it (another layer is being drawn)."""
        name = self.gfx.name or "?"
        pic = self._pieces.get(base)
        if pic is None:
            pic = self._pieces[base] = self.piece_picture(base, w, h, 0, False)
        self._rec_backdrop = (f"walls/{name}/backdrop", pic, mirrored)

    def _record_piece(self, rec, buf, wall_set, offset, base, start_x, start_y, w, h, mirrored):
        """(enhanced graphics) Note a wall piece - or the floor and ceiling -
        as one picture, named as export_assets.py names it."""
        backdrop = offset == -BACKDROP
        name = self.gfx.name or "?"
        key = f"walls/{name}/backdrop" if backdrop else \
            f"walls/{name}/set{wall_set:02d}_{PIECE_NAMES.get(offset, offset)}"
        pic = self._pieces.get(base)
        if pic is None:
            pic = self._pieces[base] = self.piece_picture(base, w, h, 0 if backdrop else 16, not backdrop)
        if backdrop:
            self._rec_backdrop = (key, pic, mirrored)
            rec.image(key, w * 8, h * 8, pic[0], start_x * 8, 0, mirrored, drawlist.VIEW_CLIP, pic[1])
            return
        # A see-through ("overlay") tile replaces whatever an earlier piece put in
        # its cell: in the original only the floor/ceiling shows behind it, so put
        # that back first.
        vmp = self.gfx.vmp
        bkey, bpic, bmir = getattr(self, "_rec_backdrop", (None, None, False))
        if bpic is not None:
            for row in range(h):
                for col in range(w):
                    gx = start_x + col
                    if not 0 <= gx < GRID_W:
                        continue
                    v = vmp[base + row * w + (w - 1 - col if mirrored else col)]
                    if v & OVERLAY and buf[(start_y + row) * GRID_W + gx]:
                        cx, cy = gx * 8, (start_y + row) * 8
                        rec.image(bkey, VIEW_W, VIEW_H, bpic[0], 0, 0, bmir, (cx, cy, cx + 8, cy + 8), bpic[1])
        view, clip = self._piece_view(name, wall_set, offset, pic[1], start_x, start_y, w, h, mirrored)
        rec.image(key, w * 8, h * 8, pic[0], start_x * 8, start_y * 8, mirrored, clip or drawlist.VIEW_CLIP, pic[1],
                  ("wall", view) if view else None)

    # -- (our addition) redrawn walls from their front pictures alone: wallview.py --

    def _piece_view(self, name, wall_set, offset, alpha, start_x, start_y, w, h, mirrored):
        """How a wall piece is made from its set's front picture: (view, clip), or (None, None)."""
        front = f"walls/{name}/set%02d_d1_front"
        plane = FRONT_PIECES.get(offset)
        if plane or (offset == 102 and self._is_frame(wall_set)):
            # (a door frame beside the one ahead, three squares off, is drawn with a side piece's cells)
            cuts, clip, x = self._frame_cuts(wall_set, plane or 3), None, start_x * 8
            if not plane:
                clip = (max(0, x), start_y * 8, min(VIEW_W, x + w * 8), (start_y + h) * 8)
                if mirrored:                          # (its right-hand part, not its left)
                    x += w * 8 - 48
            _x, y, _w, fh = wallview.front_rect(0, plane or 3)
            return ("flat", front % wall_set, None, cuts, (x, y, _w, fh), False,
                    wallview.FRONT_LIGHT[plane or 3]), clip
        if offset in SIDE_PIECES and any(alpha):
            plane, places = SIDE_PIECES[offset]
            lateral = places.get(start_x)
            if lateral:
                source = wallview.SIDE_SET.get((name, wall_set), wall_set)
                recess = wallview.RECESSES.get((name, wall_set))
                if recess and not plane:              # (right beside the party the original's is a plain wall)
                    source, recess = 1, None
                return ("side", front % source, 1 if mirrored else -1, lateral, plane, (0.0, 0.0, 1.0, 1.0), False,
                        recess), None
        return None, None

    def _front_opening(self, wall_set, offset):
        """wallview.opening() of a set's front piece."""
        cache = self.__dict__.setdefault("_openings", {})
        if (wall_set, offset) not in cache:
            w, h = {129: (6, 5), 159: (10, 8), D1_FRONT: (16, 12)}[offset]
            _pix, alpha = self.piece_picture((wall_set - 1) * WALL_SET_SIZE + offset + BACKDROP, w, h, 16)
            rows = [y for y in range(h * 8) if any(alpha[y * w * 8:(y + 1) * w * 8])] or [0]
            a, b = rows[0], rows[-1] + 1            # (the far fronts have empty rows over and under them)
            cache[wall_set, offset] = wallview.opening(alpha[a * w * 8:b * w * 8], w * 8, b - a)
        return cache[wall_set, offset]

    def _is_frame(self, wall_set) -> bool:
        o = self._front_opening(wall_set, D1_FRONT)
        return o[0] is not None and o[1] is not None

    def _frame_cuts(self, wall_set, plane):
        """A door frame further off keeps the original's opening (its doors, and what
        shows through, are placed by it), which isn't the near one's simply shrunk."""
        if not self._is_frame(wall_set):
            return None
        return wallview.slices(self._front_opening(wall_set, D1_FRONT),
                               self._front_opening(wall_set, 159 if plane == 2 else 129))

    def _fit_view(self, small, big, x, y, mirrored, light):
        """A smaller sprite (drawn at x, y) made from the bigger one: what shows of one
        fitted to what shows of the other."""
        rec = drawlist.current
        if rec is None or rec.scene is not self or big is None or big is small or not big.key:
            return None
        a, b = self._shown_box(big), self._shown_box(small)
        if a is None or b is None:
            return None
        if T.EVEN_COLUMNS:
            x &= ~1
        bx = small.width - b[2] if mirrored else b[0]
        crop = (a[0] / big.width, a[1] / big.height, a[2] / big.width, a[3] / big.height)
        return ("flat", big.key, crop, None, (x + bx, y + b[1], b[2] - b[0], b[3] - b[1]), mirrored, light)

    def _shown_box(self, shape):
        cache = self.__dict__.setdefault("_shown_boxes", {})
        if id(shape) not in cache:
            w, h, px = shape.width, shape.height, shape.pixels
            rows = [y for y in range(h) if any(px[y * w:(y + 1) * w])]
            cols = [x for x in range(w) if any(px[x::w])]
            cache[id(shape)] = (shape, (cols[0], rows[0], cols[-1] + 1, rows[-1] + 1) if rows else None)
        return cache[id(shape)][1]

    def _decoration_view(self, deco, index, on_side, mirrored):
        """A wall decoration seen on the wall of a slot, made from its near front
        sprite, just where that has it on the wall (the original's smaller ones
        shift about by a pixel or two)."""
        shape = self.gfx.deco_shapes.get(deco.shapes[1]) if deco.shapes[1] >= 0 else None
        if shape is None or not shape.key:
            return None
        lateral, depth = SLOTS[index]
        x = VIEW_W - deco.xs[1] - shape.width if mirrored else deco.xs[1]
        if T.EVEN_COLUMNS:
            x &= ~1
        rect = (x, deco.ys[1], shape.width, shape.height)
        if on_side:
            return ("side", shape.key, 1 if lateral > 0 else -1, abs(lateral), depth, wallview.on_wall(rect),
                    mirrored, None)
        return ("flat", shape.key, None, None, wallview.on_front(rect, lateral, depth), mirrored,
                wallview.FRONT_LIGHT[depth])

    def piece_picture(self, base, w, h, colour_offset, wall_layer=True):
        """A rectangle of .VMP entries as (pixels, alpha): what _place would
        put in the grid, painted (overlay tiles see-through where colour 0)."""
        pix = bytearray(w * 8 * h * 8)
        alpha = bytearray(w * 8 * h * 8)
        vmp, tiles, colours = self.gfx.vmp, self.gfx.tiles, self.gfx.colours
        for ty in range(h):
            for tx in range(w):
                e = vmp[base + ty * w + tx]
                if not e:
                    continue
                overlay = bool(e & OVERLAY) and wall_layer
                src = (e & TILE_MASK) * 32
                for row in range(8):
                    px = []
                    for b in tiles[src + row * 4:src + row * 4 + 4]:
                        px.append(colours[(b >> 4) + colour_offset])
                        px.append(colours[(b & 0x0F) + colour_offset])
                    if e & FLIP:
                        px.reverse()
                    o = (ty * 8 + row) * w * 8 + tx * 8
                    for col, c in enumerate(px):
                        if overlay and not c:
                            continue
                        pix[o + col] = c
                        alpha[o + col] = 1
        return bytes(pix), bytes(alpha)

    def build_grid(self, x: int, y: int, facing: int) -> list[int]:
        """Return 660 entries: 330 wall-layer cells, then 330 backdrop cells."""
        buf = [0] * (BACKDROP * 2)
        flags = self.level.wall_flags

        def has_wall(w: int) -> bool:
            return bool(w) and not flags[w] & FLAG_SHAPE

        def is_shape(w: int) -> bool:
            return bool(flags[w] & FLAG_SHAPE)

        # Backdrop: mirrored on alternate squares/facings, so it seems to move.
        flip_floor = (x + y + facing) & 1
        self._cell_depth = [None] * (BACKDROP * 2)
        self._depth = "back"
        self._place(buf, 0, GRID_H, 1, -BACKDROP, GRID_W, GRID_H, mirrored=bool(flip_floor))

        v = self._visible(x, y, facing)
        F, R, L = 0, 1, 2      # front / side facing right / side facing left
        o = VMP_OFFSETS

        # Depth 3: far side walls, then far fronts.
        self._depth = 3
        if v[0][R]: self._place(buf, -2, 3, v[0][R], o[0], 3, 5)
        if v[6][L]: self._place(buf, 21, 3, v[6][L], o[0], 3, 5, mirrored=True)

        t, t2 = v[1][R], v[2][F]
        if has_wall(t) and not is_shape(t2): self._place(buf, 2, 3, t, o[0], 3, 5)
        elif t and is_shape(t2):             self._place(buf, 2, 3, t2, o[0], 3, 5)
        t, t2 = v[5][L], v[4][F]
        if has_wall(t) and not is_shape(t2): self._place(buf, 17, 3, t, o[0], 3, 5, mirrored=True)
        elif t and is_shape(t2):             self._place(buf, 17, 3, t2, o[0], 3, 5, mirrored=True)

        if v[2][R]: self._place(buf, 8, 3, v[2][R], o[1], 1, 5)
        if v[4][L]: self._place(buf, 13, 3, v[4][L], o[1], 1, 5, mirrored=True)

        if has_wall(v[1][F]): self._place(buf, -4, 3, v[1][F], o[2], 6, 5)
        if has_wall(v[5][F]): self._place(buf, 20, 3, v[5][F], o[2], 6, 5)
        if has_wall(v[2][F]): self._place(buf, 2, 3, v[2][F], o[2], 6, 5)
        if has_wall(v[4][F]): self._place(buf, 14, 3, v[4][F], o[2], 6, 5)
        if v[3][F]:           self._place(buf, 8, 3, v[3][F], o[2], 6, 5)

        # Depth 2.
        self._depth = 2
        if v[7][R]:  self._place(buf, 0, 3, v[7][R], o[3], 2, 6)
        if v[11][L]: self._place(buf, 20, 3, v[11][L], o[3], 2, 6, mirrored=True)
        if v[8][R]:  self._place(buf, 6, 2, v[8][R], o[4], 2, 8)
        if v[10][L]: self._place(buf, 14, 2, v[10][L], o[4], 2, 8, mirrored=True)

        if has_wall(v[8][F]):  self._place(buf, -4, 2, v[8][F], o[5], 10, 8)
        if has_wall(v[10][F]): self._place(buf, 16, 2, v[10][F], o[5], 10, 8)
        if v[9][F]:            self._place(buf, 6, 2, v[9][F], o[5], 10, 8)

        # Depth 1.
        self._depth = 1
        if v[12][R]: self._place(buf, 3, 1, v[12][R], o[6], 3, 12)
        if v[14][L]: self._place(buf, 16, 1, v[14][L], o[6], 3, 12, mirrored=True)

        if not is_shape(v[12][F]): self._place(buf, -13, 1, v[12][F], o[7], 16, 12)
        if not is_shape(v[14][F]): self._place(buf, 19, 1, v[14][F], o[7], 16, 12)
        if v[13][F]:               self._place(buf, 3, 1, v[13][F], o[7], 16, 12)

        # Depth 0: the walls right beside the party.
        self._depth = 0
        if v[15][R]: self._place(buf, 0, 0, v[15][R], o[8], 3, 15)
        if v[17][L]: self._place(buf, 19, 0, v[17][L], o[8], 3, 15, mirrored=True)
        return buf

    # -- Step 3: paint tiles into pixels ------------------------------------------

    def _draw_tile(self, out, cx, cy, entry, colour_offset, transparent):
        tile = entry & TILE_MASK
        mirrored = bool(entry & FLIP)
        tiles, colours = self.gfx.tiles, self.gfx.colours
        src = tile * 32
        for row in range(8):
            line = tiles[src + row * 4: src + row * 4 + 4]
            px = []
            for b in line:
                px.append(colours[(b >> 4) + colour_offset])
                px.append(colours[(b & 0x0F) + colour_offset])
            if mirrored:
                px.reverse()
            o = (cy * 8 + row) * VIEW_W + cx * 8
            if transparent:
                for i, c in enumerate(px):
                    if c:
                        out[o + i] = c
            else:
                out[o:o + 8] = bytes(px)

    # -- Step 4: sprites on top (decorations, doors) ---------------------------

    def _clip_columns(self, v, index):
        """Visible column range (in 8-pixel units) for sprites in a slot.

        Nearer walls hide parts of farther blocks; the original keeps tables
        saying, for each pair of slots, how much a wall in one hides the other.
        Returns (x1, x2); nothing is drawn when x2 <= x1.
        """
        x1, x2, _y1, _y2 = self._clip_rect(v, index)
        return x1, x2

    def _clip_rect(self, v, index):
        """(x1, x2) in 8-pixel columns plus (y1, y2) rows. The rows only
        narrow when a door frame that isn't fully open cuts the view: then
        monsters behind it are clipped to the door opening
        (setLevelShapesDim / setDoorShapeDim)."""
        flags, vmp_map = self.level.wall_flags, self.level.vmp_map
        x1, x2, y1, y2 = 0, GRID_W, 0, VIEW_H
        m = index * 18

        def door_rows():
            level = max(1, self.level.number)
            dist = T.DISTANCE_MAP[index]
            per_level = getattr(T, "DOOR_FRAME_INDEX1", None)
            if per_level is None:                   # (trilogy build) EOB2: setDoorShapeDim, dim -1
                a = dist + 1 if dist != 3 else dist
                return T.DOOR_FRAME_Y1[a], T.DOOR_FRAME_Y2[a]
            return (T.DOOR_FRAME_Y1[dist + per_level[level - 1]],
                    T.DOOR_FRAME_Y2[dist + T.DOOR_FRAME_INDEX2[level - 1]])

        for i in range(18):
            front = v[i][0]
            a = flags[front]
            if a & FLAG_SHAPE:                       # doors limit by their frame
                t = T.CLIP_DATA2[(m + i) * 2]
                if t > x1:
                    x1 = t
                    if not a & 0x10:
                        y1, y2 = door_rows()
                t = T.CLIP_DATA2[(m + i) * 2 + 1]
                if t < x2:
                    x2 = t
                    if not a & 0x10:
                        y1, y2 = door_rows()
            else:
                t = T.CLIP_DATA1[m + i]
                if not vmp_map[front] or t == -40:
                    continue
                if t == -41:                          # completely hidden
                    return GRID_W, 0, y1, y2
                if 0 < t < x2:
                    x2 = t
                if t < 0 and x1 < -t:
                    x1 = -t
            if x2 < x1:
                break
        return x1, x2, y1, y2

    def _blit(self, out, shape, x, y, mirrored, clip, view=None):
        """Draw a sprite with colour 0 transparent, clipped to (x1, y1, x2, y2).
        `view` (our addition): how the enhanced graphics make it (wallview.py)."""
        cx1, cy1, cx2, cy2 = clip
        if T.EVEN_COLUMNS:                            # EOB1 draws on even columns (drawBlockObject)
            x &= ~1
        rec = drawlist.current
        if rec is not None and rec.scene is self:
            rec.shape(shape, x, y, mirrored, (max(cx1, 0), max(cy1, 0), min(cx2, VIEW_W), min(cy2, VIEW_H)),
                      ("wall", view) if view else None)
        w, h, px = shape.width, shape.height, shape.pixels
        for row in range(max(0, cy1 - y), min(h, cy2 - y)):
            line = px[row * w:(row + 1) * w]
            if mirrored:
                line = line[::-1]
            o = (y + row) * VIEW_W
            for col in range(max(0, cx1 - x), min(w, cx2 - x)):
                c = line[col]
                if c:
                    out[o + x + col] = c

    def _draw_decorations(self, out, v, index, clip, flip_floor):
        gfx = self.gfx
        for i in (1, 0):                              # side face first, then front
            side = DECO_SIDES[index * 2 + i]
            if side is None:
                continue
            link = gfx.wall_decoration[v[index][side]]
            views = self._decoration_views(link, index, i, flip_floor)
            while link > 0:
                deco = gfx.decorations[link - 1]
                ix = T.DECO_SHAPE_INDEX[index * 2 + i]
                size = abs(ix) - 1
                if i == 0 and (deco.flags & 1 or (deco.flags & 2 and flip_floor)):
                    ix = -ix
                sid = deco.shapes[size]
                shape = gfx.deco_shapes.get(sid) if sid >= 0 else None
                view = views.get(link)
                if view and not shape:                # (only in the enhanced graphics: the original has no picture)
                    drawlist.current.image(view[1], 0, 0, b"", 0, 0, False,
                                           (max(clip[0], 0), max(clip[1], 0), min(clip[2], VIEW_W), min(clip[3], VIEW_H)),
                                           None, ("wall", view))
                if shape:
                    x = 0
                    if i == 0:                        # front faces shift with the slot
                        x = T.SHAPE_COORDS[(index * 5 + 4) * 2] if deco.flags & 4 else T.DECO_X[index]
                    if ix < 0:
                        x += VIEW_W - deco.xs[size] - shape.width
                        view = view or self._floor_view(deco, size, shape, x, True)
                        self._blit(out, shape, x, deco.ys[size], True, clip, view)
                    else:
                        view = view or self._floor_view(deco, size, shape, x + deco.xs[size], False)
                        self._blit(out, shape, x + deco.xs[size], deco.ys[size], False, clip, view)
                link = deco.next

    def _floor_view(self, deco, size, shape, x, mirrored):
        """(our addition) A hole or plate in the floor or ceiling, from the one a square
        ahead (size 1). The party's own square's (size 0) shows only its far edge, in another
        shape: a picture of its own if there is one, else the far edge of size 1's."""
        near = self.gfx.deco_shapes.get(deco.shapes[1]) if deco.shapes[1] >= 0 else None
        if not deco.flags & 4 or size > 3 or size == 1 or near is None or not near.key:
            return None
        if size:
            return self._fit_view(shape, near, x, deco.ys[size], mirrored, wallview.FRONT_LIGHT[size])
        nx = VIEW_W - deco.xs[1] - near.width if mirrored else deco.xs[1]
        if T.EVEN_COLUMNS:
            nx &= ~1
        return ("under", near.key, (nx, deco.ys[1], near.width, near.height), mirrored)

    def _decoration_views(self, link, index, i, flip_floor) -> dict:
        """(our addition) How the enhanced graphics make each decoration of a wall
        (i: 0 its front, 1 its side) from the near front ones: {link: view}. Only
        where the original shows something of them (a ladder isn't seen from the side)."""
        rec = drawlist.current
        lateral, depth = SLOTS[index]
        if rec is None or rec.scene is not self or link <= 0 or (i == 0 and depth < 2):
            return {}
        decos = self.gfx.decorations
        chain = []
        while link > 0:
            chain.append(link)
            link = decos[link - 1].next
        sizes = range(4, 10) if i else (2, 3)
        if not any(decos[n - 1].shapes[s] >= 0 for n in chain for s in sizes):
            return {}
        odd = (flip_floor + lateral + depth + 1) & 1      # (as from the square in front of the wall)
        out = {}
        for n in chain:
            deco = decos[n - 1]
            if not deco.flags & 4:
                out[n] = self._decoration_view(deco, index, i == 1, bool(deco.flags & 1 or (deco.flags & 2 and odd)))
        return out

    def _door_blit(self, out, shape, x, y, mirrored, clip, dist):
        """(our addition) A door's part: further off, the enhanced graphics make it from its nearest sprite."""
        view = None
        if dist < 2 and drawlist.current is not None:
            near = self.__dict__.setdefault("_door_near", {})
            if not near:
                gfx = self.gfx
                for slot, s in gfx.door_shapes.items():
                    near[id(s)] = gfx.door_shapes.get(slot - slot % 3)
                for slot, sw in gfx.door_switches.items():
                    big = gfx.door_switches.get(slot - slot % 3)
                    near[id(sw[0])] = big[0] if big else None
            view = self._fit_view(shape, near.get(id(shape)), x, y, mirrored, wallview.FRONT_LIGHT[3 - dist])
        self._blit(out, shape, x, y, mirrored, clip, view)

    def _draw_door(self, out, v, index, clip_cols):
        """Draw the door in a slot, in the style of the current level.

        Levels 1-3 and 12: one panel that rises into the frame.
        Levels 4-6: two halves that slide apart sideways.
        Levels 7-9: a fixed top piece plus a panel that rises.
        Levels 10-11: two parts that split up and down.
        """
        gfx = self.gfx
        if gfx.door_defs:
            self._draw_door_typed(out, v, index, clip_cols)
            return
        wall = v[index][0]
        if wall >= len(T.DOOR_SHAPE_INDEX):
            return
        dist = T.DISTANCE_MAP[index]
        slot = T.DOOR_SHAPE_INDEX[wall] + 2 - dist     # nearer = bigger sprite
        shape = gfx.door_shapes.get(slot)
        if shape is None:
            return
        level = max(1, self.level.number)
        y1 = T.DOOR_FRAME_Y1[dist + T.DOOR_FRAME_INDEX1[level - 1]]
        y2 = T.DOOR_FRAME_Y2[dist + T.DOOR_FRAME_INDEX2[level - 1]]
        clip = (clip_cols[0] * 8, y1, clip_cols[1] * 8, y2)

        w = T.SHAPE_COORDS[(index * 5 + 4) * 2]
        x = 88 + w                                     # door centre
        # How far the door has opened: its frame number (0 closed .. 4 open)
        # times a per-distance step; walls 30+ are always-open special doors.
        frame = wall - T.DOOR_SCALE_OFFS[wall] if wall < 30 else None

        def amount(mult, fixed):
            return mult[dist] * frame if frame is not None else fixed[dist]

        button_dx = 0
        if 4 <= level <= 6:                            # sliding halves
            y = T.DOOR_Y7[dist] - shape.height
            c1 = max(T.DOOR_COORDS_EXT[index * 2] >> 3, clip_cols[0])
            c2 = min(T.DOOR_COORDS_EXT[index * 2 + 1] >> 3, clip_cols[1])
            clip = (c1 * 8, y1, c2 * 8, y2)
            shift = amount(T.DOOR_SCALE_MULT3, T.DOOR_SCALE_MULT4)
            self._door_blit(out, shape, x - shift - shape.width, y, False, clip, dist)   # left half
            self._door_blit(out, shape, x + shift, y, True, clip, dist)                  # right half (mirrored)
            button_dx = shift
        elif 7 <= level <= 9:                          # fixed top + rising panel
            top = gfx.door_shapes.get(slot + 3)
            if top:
                self._door_blit(out, top, x - top.width // 2, T.DOOR_Y3[dist] - top.height, False, clip, dist)
            y = T.DOOR_Y3[dist] - amount(T.DOOR_SCALE_MULT1, T.DOOR_SCALE_MULT2)
            self._door_blit(out, shape, x - shape.width // 2, y, False, clip, dist)
        elif 10 <= level <= 11:                        # splits up and down
            shift = -amount(T.DOOR_SCALE_MULT5, T.DOOR_SCALE_MULT6)
            self._door_blit(out, shape, x - shape.width // 2, T.DOOR_Y4[dist] + shift + shift, False, clip, dist)
            top = gfx.door_shapes.get(slot + 3)
            if top:
                self._door_blit(out, top, x - shape.width // 2, T.DOOR_Y5[dist] - ((shift >> 3) + (shift >> 2)), False, clip, dist)
        else:                                          # rises into the frame
            bottom = T.DOOR_Y6[dist] if level == 12 else T.DOOR_Y1[dist]
            y = bottom - shape.height - amount(T.DOOR_SCALE_MULT1, T.DOOR_SCALE_MULT2)
            self._door_blit(out, shape, x - shape.width // 2, y, False, clip, dist)

        if gfx.wall_decoration[wall] == -1 and slot in gfx.door_switches:
            sw, sx, sy = gfx.door_switches[slot]
            self._door_blit(out, sw, sx + w + button_dx, sy, False, clip, dist)

    def _draw_door_typed(self, out, v, index, clip_cols):
        """A door whose kind the level's .INF gives (trilogy build: EOB2; drawDoor,
        DarkMoonEngine::drawDoorIntern). Door kind 0 rises into the frame, 1 is
        the same with a second panel (the next door's sprites), 2 splits, its
        top part (again the next door's sprite) going up."""
        gfx = self.gfx
        wall = v[index][0]
        if wall >= len(T.DOOR_SHAPE_INDEX):
            return
        door_type = T.DOOR_SHAPE_INDEX[wall]
        door = gfx.door_defs.get(door_type)
        dist = T.DISTANCE_MAP[index]
        slot = door_type * 3 + 2 - dist
        shape = gfx.door_shapes.get(slot)
        if shape is None or door is None:
            return
        clip = (clip_cols[0] * 8, T.DOOR_FRAME_Y1[dist], clip_cols[1] * 8, T.DOOR_FRAME_Y2[dist])  # setDoorShapeDim
        w = T.SHAPE_COORDS[(index * 5 + 4) * 2]
        x = 88 + w - shape.width // 2
        step = wall - T.DOOR_SCALE_OFFS[wall]
        kind = door.door_type
        if kind in (0, 1):
            y = T.DOOR_Y1[dist] - shape.height
            if kind == 1:
                self._door_blit(out, shape, x, y, False, clip, dist)
                shape = gfx.door_shapes.get(slot + 3)
                if shape is None:
                    return
            y -= step * T.DOOR_SCALE_MULT1[dist]
            if self.level.special_types[wall] == 5:
                y -= T.DOOR_TYPE5_OFFS[slot]
        elif kind == 2:
            y = T.DOOR_Y2[dist] - step * T.DOOR_SCALE_MULT3[dist]
        else:
            return
        self._door_blit(out, shape, x, y, False, clip, dist)
        if kind == 2:
            top = gfx.door_shapes.get(slot + 3)
            if top is not None:
                y = T.DOOR_FRAME_Y2[dist] - top.height + ((step * T.DOOR_SCALE_MULT3[dist]) >> 1) - 1
                self._door_blit(out, top, x, y, False, clip, dist)
        if gfx.wall_decoration[wall] == -1 and not door.no_switch and slot in gfx.door_switches:
            sw, sx, sy = gfx.door_switches[slot]
            self._door_blit(out, sw, sx + w, sy, False, clip, dist)

    def _draw_wall_of_force(self, out, index, clip_cols):
        """EOB2's wall of force (wall 74; drawWallOfForce): rows of its sprites,
        alternating, as many as the distance needs."""
        shapes = self.gfx.wall_of_force
        dist = T.DISTANCE_MAP[index]
        if not shapes or dist >= 3:
            return
        clip = (clip_cols[0] * 8, 0, clip_cols[1] * 8, VIEW_H)
        y = T.WALL_OF_FORCE_DS_Y[dist]
        sid = T.WALL_OF_FORCE_SHP_ID[dist] + self.teleporter_pulse
        h, w = shapes[sid].height, shapes[sid].width
        for _ in range(T.WALL_OF_FORCE_NUM_H[dist]):
            x = T.WALL_OF_FORCE_DS_X[index]
            for _ in range(T.WALL_OF_FORCE_NUM_W[dist]):
                self._blit(out, shapes[sid], x, y, False, clip)
                x += w
            y += h
            sid ^= 1

    # Small per-item offsets so several items on one spot don't stack exactly.
    _ITEM_JITTER = (0, -2, 1, -1, 2, 0, 1, -1)
    _NICHE_Y = (0x25, 0x31, 0x38, 0x00)

    def _draw_items(self, out, v, blocks, index, clip_cols, facing):
        """Items lying in a slot's square: on the floor, or in its wall niche."""
        world = self.objects.items
        block = blocks[index]
        if block is None or not world.queues.get(block):
            return
        wall = v[index][0]
        flags = 0x80 if index == 16 else self.level.wall_flags[wall]
        if self.level.vmp_map[wall] and not flags & 0x80:   # solid wall without a niche
            return
        dist = T.DISTANCE_MAP[index]
        for o in world.ring(block, start_next=True):
            it = world.items[o]
            if not (it.pos == 8 or it.pos < 4):              # flying items are drawn separately
                continue
            clip = (clip_cols[0] * 8, 0, clip_cols[1] * 8, VIEW_H)
            if it.pos == 8:                                  # in a niche
                ps = 0
                x = T.ITEM_NICHE_X[index]
                y = self._NICHE_Y[dist]
            else:
                ps = T.ITEM_POS_INDEX[(facing << 2) + (it.pos & 3)]
                k = (index * 5 + ps) * 2
                x = T.SHAPE_COORDS[k] + 88
                y = T.SHAPE_COORDS[k + 1] + 124
            size = T.ITEM_SCALE_INDEX[(dist << 2) + ps]
            if flags & 8 and ps < 2 and size:                 # behind a door frame
                tile = T.ITEM_TILE_INDEX[index]
                if tile != -1:
                    c1, c2 = self._clip_columns(v, tile)
                    clip = (c1 * 8, 0, c2 * 8, VIEW_H)
                y -= 4
            if size < 0:
                continue
            shape = self.item_gfx.floor_sprite(T.ITEM_SHAPE_MAP[it.icon], size)
            if shape is None:
                continue
            if size and not T.ITEM_SIZES_IN_SHEET:      # (EOB2) scaleShape shades as it shrinks
                shape = self._shaded(shape, size)
            x = x + (self._ITEM_JITTER[o & 7] << 1) - shape.width // 2
            y -= shape.height
            if it.pos != 8:
                y += self._ITEM_JITTER[(o >> 1) & 7]
            self._blit(out, shape, x, y, False, clip)

    def _shaded(self, shape, steps):
        """A sprite shaded `steps` times with the level's fade table, as
        scaleShape's setShapeFadingLevel does (trilogy build: EOB2's items)."""
        cache = self.__dict__.setdefault("_shade_cache", {})
        key = (id(shape), steps)
        if key not in cache:
            fade = self.gfx.fade
            px = bytearray(shape.pixels)
            for i, p in enumerate(px):
                if p:
                    for _ in range(steps):
                        p = fade[p]
                    px[i] = p
            cache[key] = (shape, Shape(shape.width, shape.height, bytes(px), key=shape.key,
                                       fx=("shade", steps), real_w=shape.real_w))
        return cache[key][1]

    def _draw_flying(self, out, v, blocks, index, clip_cols, facing):
        """Thrown items passing through a slot's square."""
        block = blocks[index]
        wall = v[index][0]
        if block is None or (self.level.vmp_map[wall] and not self.level.wall_flags[wall] & 0x80):
            return
        slots = [None] * 5
        for fo in list(self.objects.flying) + list(getattr(self.objects, "ice_storms", ())):   # (and a storm that stays)
            if fo.block == block:
                slots[T.DRAW_OBJ_POS_INDEX[facing * 5 + (fo.pos & 3)]] = fo
        world = self.objects.items
        clip = (clip_cols[0] * 8, 0, clip_cols[1] * 8, VIEW_H)
        for fo in slots:
            if fo is None:
                continue
            p = T.ITEM_POS_INDEX[(facing << 2) + (fo.pos & 3)]
            x = T.SHAPE_COORDS[(index * 5 + p) * 2] + 88
            size = T.FLIGHT_SCALE_INDEX[(index << 2) + p]
            if size < 0:
                continue
            if getattr(fo, "magic", -1) >= 0:              # a flying spell
                shape = self.item_gfx.thrown[size][fo.sprite] if fo.sprite < len(self.item_gfx.thrown[size]) else None
                if shape is None:
                    continue
                mirrored = bool(T.FLIGHT_FLIP_INDEX[(fo.direction << 2) + (fo.pos & 3)])
                if fo.flags & 0x40:                         # balls fly in the middle of the square
                    cx = T.SHAPE_COORDS[(index * 5 + 4) * 2] + 88
                    self._blit(out, shape, cx - shape.width // 2, 44 - shape.height // 2, mirrored, clip)
                else:
                    self._blit(out, shape, x - shape.width // 2, 39 - shape.height, mirrored, clip)
                continue
            shape_id = T.ITEM_SHAPE_MAP[world.items[fo.item].icon]
            toward = 0 if fo.direction == facing else (1 if fo.direction == facing ^ 2 else -1)
            thrown = T.FLIGHT_SHAPE_MAP[shape_id] if shape_id < len(T.FLIGHT_SHAPE_MAP) else -1
            if toward == -1 or thrown == -1:                 # seen side-on, or no flight sprite
                shape = self.item_gfx.floor_sprite(shape_id, size)
                mirrored = fo.direction == (facing + 1) & 3
            else:
                shape = self.item_gfx.thrown[size][thrown + toward]
                mirrored = bool(T.FLIGHT_FLIP_INDEX[(fo.direction << 2) + (fo.pos & 3)])
            if shape is None:
                continue
            self._blit(out, shape, x - shape.width // 2, 39 - shape.height, mirrored, clip)

    _TELEPORTER_X = (0x28, 0x1C, 0x12)
    _TELEPORTER_Y = (0x0D, 0x15, 0x1A)

    def _draw_teleporter(self, out, index, clip_cols):
        """The sparkle cloud of a teleporter square (wall index 52)."""
        shapes = self.gfx.teleporter
        size = 2 - T.DISTANCE_MAP[index]                 # 2 = nearest ... 0 = farthest
        if size < 0 or not shapes:
            return
        clip = (clip_cols[0] * 8, 0, clip_cols[1] * 8, VIEW_H)
        x1 = T.ITEM_NICHE_X[index] - self._TELEPORTER_X[size]
        y1 = self._TELEPORTER_Y[size]
        for i in range(2):
            d = size * 2 + i
            off = -4 if d == 0 else 0
            shape = shapes[d ^ self.teleporter_pulse]
            for k in range(13):
                cx = T.TELEPORTER_COORDS[d * 26 + k * 2]
                cy = T.TELEPORTER_COORDS[d * 26 + k * 2 + 1]
                self._blit(out, shape, x1 + off + cx, y1 + off + cy, False, clip)

    # drawSceneShapes' draw flags (trilogy build: the view references draw in layers).
    DRAW_DECORATIONS, DRAW_ITEMS, DRAW_DOORS, DRAW_MONSTERS = 0x01, 0x02, 0x04, 0x08
    DRAW_WALL_OF_FORCE, DRAW_FLYING, DRAW_TELEPORTER, DRAW_ALL = 0x10, 0x20, 0x40, 0xFF

    def _draw_shapes(self, out, x, y, facing, flags=0xFF):
        v = self._visible(x, y, facing)
        flip_floor = (x + y + facing) & 1
        wall_flags = self.level.wall_flags
        have_objects = self.objects is not None and self.item_gfx is not None
        blocks = self._visible_blocks(x, y, facing) if have_objects else None
        for index in T.DRAW_ORDER:                    # far to near
            if self._only is not None and self._only != SLOTS[index][1]:
                continue                              # (another layer's)
            x1, x2 = self._clip_columns(v, index)
            if x2 <= x1:
                continue
            if flags & self.DRAW_DECORATIONS:
                self._draw_decorations(out, v, index, (x1 * 8, 0, x2 * 8, VIEW_H), flip_floor)
            if have_objects and flags & self.DRAW_ITEMS:
                self._draw_items(out, v, blocks, index, (x1, x2), facing)
            if flags & self.DRAW_DOORS and index < 15 and wall_flags[v[index][0]] & FLAG_SHAPE:
                self._draw_door(out, v, index, (x1, x2))
            if have_objects and flags & self.DRAW_MONSTERS and index < 15 and blocks[index] is not None \
                    and getattr(self.objects, "monsters", None) is not None \
                    and self.objects.monsters.count(blocks[index]):
                import monsters as M
                _cx1, _cx2, y1, y2 = self._clip_rect(v, index)
                M.draw_block_monsters(self, out, index, blocks[index], facing,
                                      (x1 * 8, y1, x2 * 8, y2))
            if flags & self.DRAW_WALL_OF_FORCE and index < 15 \
                    and v[index][0] == getattr(T, "WALL_OF_FORCE_WALL", None):
                self._draw_wall_of_force(out, index, (x1, x2))
            if have_objects and flags & self.DRAW_FLYING:
                self._draw_flying(out, v, blocks, index, (x1, x2), facing)
            if flags & self.DRAW_TELEPORTER and v[index][0] == T.TELEPORTER_WALL:
                self._draw_teleporter(out, index, (x1, x2))

    def render(self, x: int, y: int, facing: int, flags: int = 0xFF) -> bytes:
        """The 176x120 view as palette indices. `flags` picks what's drawn over the
        wall tiles, as drawSceneShapes' draw flags (DRAW_*; trilogy build)."""
        self.drawn.clear()
        out = self._render_tiles(x, y, facing)
        if flags and (self.gfx.decorations or self.gfx.door_shapes or self.objects is not None):
            self._draw_shapes(out, x, y, facing, flags)
        return bytes(out)

    def render_layer(self, x: int, y: int, facing: int, which, flags: int = 0xFF):
        """(trilogy build: smooth movement) One of the view's LAYERS - "back" (the
        floor and ceiling, all of it) or a depth (its walls, and what's in its
        squares) - as (pixels, mask): mask 1 where the layer shows. Laid over
        each other far to near, the layers make render()'s view exactly. With a
        drawlist recording for this scene, only this layer's pieces are noted."""
        n = VIEW_W * VIEW_H
        self._only = which
        try:
            grid = self.build_grid(x, y, facing)
            pix, mask = bytearray(n), bytearray(n)
            cells = self._cell_depth
            for cy in range(GRID_H):
                for cx in range(GRID_W):
                    i = cy * GRID_W + cx
                    if which == "back":
                        self._draw_tile(pix, cx, cy, grid[BACKDROP + i], 0, False)
                        continue
                    if cells[i] != which or not grid[i]:
                        continue
                    entry = grid[i]
                    if entry & OVERLAY:                # see-through: only its own pixels
                        tile = bytearray(n)
                        self._draw_tile(tile, cx, cy, entry & ~OVERLAY, 16, True)
                        for row in range(8):
                            o = (cy * 8 + row) * VIEW_W + cx * 8
                            for k in range(o, o + 8):
                                if tile[k]:
                                    pix[k], mask[k] = tile[k], 1
                    else:
                        self._draw_tile(pix, cx, cy, entry, 16, False)
                        for row in range(8):
                            o = (cy * 8 + row) * VIEW_W + cx * 8
                            mask[o:o + 8] = b"\x01" * 8
            if which == "back":
                return bytes(pix), b"\x01" * n
            if flags and (self.gfx.decorations or self.gfx.door_shapes or self.objects is not None):
                # what's drawn over the walls: drawn twice, on two different grounds -
                # where both agree, something was drawn
                a = bytearray(pix)
                b = bytearray(pix)
                for i in range(n):
                    if not mask[i]:
                        b[i] = 255
                rec = drawlist.current
                self._draw_shapes(a, x, y, facing, flags)
                drawlist.current = None                 # (noted once)
                try:
                    self._draw_shapes(b, x, y, facing, flags)
                finally:
                    drawlist.current = rec
                for i in range(n):
                    if a[i] == b[i]:
                        pix[i], mask[i] = a[i], 1
            return bytes(pix), bytes(mask)
        finally:
            self._only = None

    def _render_tiles(self, x: int, y: int, facing: int) -> bytearray:
        grid = self.build_grid(x, y, facing)
        out = bytearray(VIEW_W * VIEW_H)
        for cy in range(GRID_H):
            for cx in range(GRID_W):
                i = cy * GRID_W + cx
                entry = grid[i]
                overlay = 0
                if entry & OVERLAY:              # wall tile drawn over the backdrop
                    overlay, entry = entry & ~OVERLAY, 0
                if entry:                         # wall tile: colours 16-31
                    self._draw_tile(out, cx, cy, entry, 16, False)
                else:                             # backdrop tile: colours 0-15
                    self._draw_tile(out, cx, cy, grid[BACKDROP + i], 0, False)
                    if overlay:
                        self._draw_tile(out, cx, cy, overlay, 16, True)
        return out
