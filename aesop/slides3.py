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
aesop.slides3 - (EOB3 step 107, our addition) EOB1/2's smooth movement (transitions.py) for
EOB3: on a turn, sidestep or step the view's pieces move by depth instead of jumping.

EOB3's kernel "draw view" sends the dungeon's "draw floor" (the backdrop), "draw walls" (25
wall cells, far to near, one picture each at the cell's fixed place) and "draw objects" (18
squares far to near, each thing's "draw" [window, square]), then "show". Around those
messages every picture drawn into the view is tagged with its layer - "back", or how many
squares ahead (3, 2, 1, 0: transitions.FRONT's depths) - and a pass's pictures are kept for
the pose they show. A layer is redrawn from its own pictures on a scratch screen (whole, not
cut by nearer ones, as EOB1/2's are), with the replacements in the enhanced graphics, and
transitions.prepare / draw move them.
"""
from __future__ import annotations

VIEW_W, VIEW_H = 176, 120

# The dungeon class's tables (EYE.RES, checked by tests/test_eob3_slides.py): each wall cell's
# place (x: table 66, y: table 14) and squares ahead (- table 374, facing north); the objects'
# squares in the order "draw objects" visits them (table 802): 7 three ahead, 5 two, 3 one,
# 3 in the party's row.
WALL_X = (-16, 16, 64, 104, 136, 168, -32, 16, 64, 112, 160, 0, 48, 112, 160, -32, 48, 128, 24, 128,
          -104, 24, 152, 0, 152)
WALL_Y = (27, 27, 27, 27, 27, 27, 27, 27, 27, 27, 27, 26, 20, 20, 26, 20, 20, 20, 8, 8, 8, 8, 8, 0, 0)
WALL_AHEAD = (3,) * 11 + (2,) * 7 + (1,) * 5 + (0,) * 2
SQUARE_AHEAD = (3,) * 7 + (2,) * 5 + (1,) * 3 + (0,) * 3
LAYERS = ("back", 3, 2, 1, 0)

# (review) The depths' rectangles for transitions.draw: EOB3's front walls at 3, 2, 1 squares
# ahead (the cells' places, the tall wall sets' full pictures: lower than EOB1/2's far ones);
# 0, -1 and 4 carried on as transitions.FRONT's are (x1.6 wide, x1.6 high, the bottoms and
# tops spreading as they do).
FRONT3 = {
    4: (73.6, 31.4, 102.4, 54.2),
    3: (64, 27, 112, 64),
    2: (48, 20, 128, 80),
    1: (24, 8, 152, 104),
    0: (-14.4, -11, 190.4, 142.6),
    -1: (-75.8, -41, 251.8, 204.8),
}
KEEP = 3                                  # poses' passes kept (the last few)


def in_view(clip, x, y) -> bool:
    """A picture drawn where it can show in the 3D view (its clip window inside it)."""
    if clip is None:
        return x < VIEW_W and y < VIEW_H
    x1, y1, x2, y2 = clip
    return x1 < VIEW_W and y1 < VIEW_H and x2 >= 0 and y2 >= 0


class Recorder:
    """Tags the view's pictures as EOB3 draws them; keeps the last passes by pose."""

    def __init__(self, host) -> None:
        self.host = host
        self.on = False
        self.ops = None                    # the pass under way: [(layer, args of draw_bitmap)]
        self.layer = None                  # the layer being drawn now (None: not the view's)
        self._cell = 0                     # the next wall cell "draw walls" can be at
        self._walls = False
        self.passes: dict = {}             # pose -> (ops, the view's pixels as shown, palette)
        self.on_pass = None                # on_pass(pose): a pass shown
        self.covered = False               # something drawn over the view since its last pass
        self.in_show = False               # inside EOB3's "show" (it presents the view mid-script)

    def install(self) -> None:
        from aesop import acts3
        rt = self.host.runtime
        ob = rt.objects
        if not ob.has_class("dungeon"):
            return
        for name, fn in (("draw floor", self._floor), ("draw walls", self._walls_msg),
                         ("draw objects", self._objects), ("draw", self._draw), ("show", self._show)):
            ob.wrap(acts3.msg(rt, name), fn)       # (aesop.rest3 watches "show" too)
        scr = rt.screen
        real = type(scr).draw_bitmap.__get__(scr)

        def draw_bitmap(num, index, x, y, mirror=0, scale=0, clip=None, flat=None):
            if self.ops is None and not self.covered and x < VIEW_W and y < VIEW_H and in_view(clip, x, y):
                self.covered = True                 # (drawn over the view outside its pass: the camp, a dialog)
            if self.layer is not None and self.ops is not None and in_view(clip, x, y):
                layer = self.layer
                if self._walls:
                    layer = self._wall_layer(x, y)
                if layer is not None:
                    self.ops.append((layer, (num, index, x, y, mirror, scale, clip)))
            return real(num, index, x, y, mirror, scale, clip, flat)
        scr.draw_bitmap = draw_bitmap
        self.on = True

    def _wall_layer(self, x, y):
        for i in range(self._cell, len(WALL_X)):
            if (WALL_X[i], WALL_Y[i]) == (x, y):
                self._cell = i + 1
                return WALL_AHEAD[i]
        return None                        # (an odd draw: not in any layer)

    def _floor(self, index, args, proceed):
        self.ops = []
        return self._within("back", proceed)

    def _walls_msg(self, index, args, proceed):
        self._cell, self._walls = 0, True
        try:
            return self._within(0, proceed)
        finally:
            self._walls = False

    def _objects(self, index, args, proceed):
        return self._within(None, proceed)

    def _draw(self, index, args, proceed):
        if self.ops is None or self.layer is not None or len(args) < 2 or not 0 <= args[1] < len(SQUARE_AHEAD):
            return proceed()               # (outside "draw objects", or inside a thing's own draw)
        return self._within(SQUARE_AHEAD[args[1]], proceed)

    def _within(self, layer, proceed):
        before = self.layer
        self.layer = layer
        try:
            return proceed()
        finally:
            self.layer = before

    def _show(self, index, args, proceed):
        # (review) the pass kept, and a move started, before EOB3's "show" presents it - else the
        # new view flashes up before the slide's first frame (the old view)
        self._keep_pass()
        self.in_show = True                        # (its present is mid-script: the view's own)
        try:
            return proceed()
        finally:
            self.in_show = False

    def _keep_pass(self) -> None:
        if self.ops is not None:
            from aesop import party3
            rt = self.host.runtime
            try:
                pose = party3.party_place(rt)
            except Exception:              # noqa: BLE001 (no party: not the dungeon's view)
                pose = None
            if pose is not None:
                scr = rt.screen
                shown = bytes(b"".join(bytes(scr.pixels[y * 320:y * 320 + VIEW_W]) for y in range(VIEW_H)))
                self.passes.pop(pose, None)
                self.passes[pose] = (self.ops, shown, list(scr.palette))
                while len(self.passes) > KEEP:
                    self.passes.pop(next(iter(self.passes)))
                self.covered = False
                if self.on_pass is not None:
                    self.on_pass(pose)
        self.ops = None


def replay(res, screen, ops, wants=None):
    """A scratch screen with `ops` drawn on it, every picture's pixels owned (a stamp each, so
    the mask is owner != 0); `screen`'s decoded shapes reused."""
    from aesop.screen import Screen
    s = Screen(res)
    s._shapes, s._decoded = screen._shapes, screen._decoded
    s.owner = bytearray(320 * 200)
    s.wants = wants or (lambda num, index: True)
    for _layer, (num, index, x, y, mirror, scale, clip) in ops:
        Screen.draw_bitmap(s, num, index, x, y, mirror, scale, clip)
    return s


def layer_index(res, screen, ops, layer):
    """(indexed pixels, mask) of the 176 x 120 view for one layer's pictures (tests)."""
    s = replay(res, screen, [o for o in ops if o[0] == layer])
    px = bytes(b"".join(bytes(s.pixels[y * 320:y * 320 + VIEW_W]) for y in range(VIEW_H)))
    mask = bytes(b"".join(bytes(1 if o else 0 for o in s.owner[y * 320:y * 320 + VIEW_W]) for y in range(VIEW_H)))
    return px, mask


def layers(pg, res, screen, passed, size, reps=None, smooth=False):
    """A pass's layers as transitions.prepare wants them: [(which, picture)] at `size` (the
    view's on the canvas), "back" solid, the rest see-through where nothing of theirs is."""
    ops, _shown, palette = passed
    w, h = size
    out = []
    for which in LAYERS:
        mine = [o for o in ops if o[0] == which]
        s = replay(res, screen, mine)
        lut = [bytes((r, g, b, 255)) for r, g, b in palette] + [b"\0\0\0\0"] * (256 - len(palette))
        clear = b"\0\0\0\0"
        rgba = bytearray()
        for y in range(VIEW_H):
            row = s.pixels[y * 320:y * 320 + VIEW_W]
            own = s.owner[y * 320:y * 320 + VIEW_W]
            if which == "back":
                rgba += b"".join(lut[p] for p in row)
            else:
                rgba += b"".join(lut[p] if o else clear for p, o in zip(row, own))
        pic = pg.image.frombytes(bytes(rgba), (VIEW_W, VIEW_H), "RGBA")
        scale = pg.transform.smoothscale if smooth else pg.transform.scale
        big = scale(pic, (w, h))
        if reps is not None and reps.active and mine:
            from aesop import hires
            s.owner = bytearray(320 * 200)            # (again: stamps only for the replaced, as on screen)
            s.stamps, s._stamp_ids, s.stamp_pixels = {}, {}, {}
            s.wants = reps.has
            from aesop.screen import Screen
            for _l, (num, index, x, y, mirror, sc, clip) in mine:
                Screen.draw_bitmap(s, num, index, x, y, mirror, sc, clip)
            comp = hires.Composer(pg, reps)
            comp.begin(s)
            comp.draw(big, (0, 0, VIEW_W, VIEW_H), (0, 0, w, h))
        out.append((which, big))
    return out


class Slides:
    """The slides on a host: watches the passes' poses; on a single turn, step or sidestep the
    old pose's last pass and the new one's layers move (transitions.draw) over the view."""

    def __init__(self, host) -> None:
        self.host = host
        self.rec = Recorder(host)
        self.rec.on_pass = self._pass
        self.pose = None
        self.anim = None                   # (kind, old pass, new pass, start ms - None till first drawn)
        self._prepared: dict = {}          # (id(ops), size, enhanced) -> prepared layers (the last few)
        self._tmp = None                   # the slide's picture, then put on the canvas

    def install(self) -> None:
        self.rec.install()

    @staticmethod
    def _now() -> float:
        import time
        return time.monotonic() * 1000

    def _pass(self, pose) -> None:
        import transitions
        kind = transitions.classify(self.pose, pose) if self.pose is not None and self.pose != pose else None
        if kind is not None and getattr(self.host, "smooth_moves", False):
            old, new = self.rec.passes.get(self.pose), self.rec.passes.get(pose)
            self.anim = (kind, old, new, None) if old and new else None   # (its clock from its first frame)
            if self.anim is not None:              # (review) the layers made now, before the clock starts
                size = self.host._view_canvas_rect()[2:]
                self._layers(old, size)
                self._layers(new, size)
        elif self.pose != pose:
            self.anim = None
        self.pose = pose

    def active(self) -> bool:
        import transitions
        if self.anim is not None and self.anim[3] is not None \
                and self._now() - self.anim[3] >= transitions.length_of(self.anim[0]):
            self.anim = None
            self.host.runtime.screen.dirty = True  # (one more frame: the view as it is)
        return self.anim is not None

    def _layers(self, passed, size):
        import transitions
        h = self.host
        reps = h.hires.reps if h.hires is not None else None
        key = (id(passed[0]), size, reps is not None)
        got = self._prepared.get(key)
        if got is None:
            got = transitions.prepare(layers(h.pg, h.runtime.res, h.runtime.screen, passed, size, reps,
                                             smooth=h._view_smooth()))      # (as the still view: step 108)
            if len(self._prepared) >= 4:
                self._prepared.pop(next(iter(self._prepared)))
            self._prepared[key] = got
        return got

    def draw(self, canvas, view) -> bool:
        """The slide over `view` (x, y, w, h on `canvas`) when one is under way."""
        if not self.active():
            return False
        import transitions
        kind, old, new, start = self.anim
        if start is None:
            start = self._now()
            self.anim = (kind, old, new, start)
        if not self.host._chat_view_clear(mid_script=True):
            self.anim = None
            return False
        x, y, w, h = view
        if w <= 0 or h <= 0:
            return False
        a, b = self._layers(old, (w, h)), self._layers(new, (w, h))
        t = (self._now() - start) / transitions.length_of(kind)
        pg = self.host.pg
        if self._tmp is None or self._tmp.get_size() != (w, h):
            self._tmp = pg.Surface((w, h))
        transitions.draw(self._tmp, kind, a, b, max(0.0, min(1.0, t)), front=FRONT3)
        canvas.blit(self._tmp, (x, y))            # (clipped by the canvas: the 16:9 crop)
        return True
