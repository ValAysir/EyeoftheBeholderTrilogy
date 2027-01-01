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
aesop.hits3 - (our addition) hitfx in EOB3: the slash as a character strikes, the green splat with the damage on a
monster hurt by a blow, an arrow or a thrown weapon (told by aesop.log3, which follows each blow).

Where a monster is seen: EOB3's "draw" [NPC] draws all of a square's monsters in one go, asking each for its "report"
1001 (how it's mirrored or coloured) just before its picture - so the picture drawn next is that one's.
"""
from __future__ import annotations

import hitfx
from aesop import acts3, party3

ASKED_LAST = 1001
OFF_HAND = 20                                     # (the inventory's slot)


class Hits3:
    def __init__(self, host) -> None:
        self.host = host
        self.fx = hitfx.HitFx()
        self.drawing = None                       # the monster whose picture comes next
        self._new: dict | None = None             # where this view's monsters are, while it's drawn
        self._on = None
        self._boxes: dict = {}

    def install(self) -> None:
        rt = self.host.runtime
        ob = rt.objects
        if self._on is ob or not ob.has_class("NPC") or not ob.has_class("kernel"):
            return
        self._on, self.drawing, self._new = ob, None, None
        self.fx.clear()
        self.fx.where = {}
        ob.wrap(acts3.msg(rt, "draw view"), self._view)
        ob.wrap(acts3.msg(rt, "report"), self._report)

    def _view(self, index, args, proceed):
        outer, self._new = self._new, {}
        try:
            return proceed()
        finally:
            self.fx.where, self._new, self.drawing = self._new, outer, None

    def _report(self, index, args, proceed):
        out = proceed()
        if self._new is not None and args and args[0] == ASKED_LAST:
            self.drawing = index
        return out

    def seen(self, num: int, index: int, x: int, y: int, mirror: int, scale: int) -> None:
        """The picture of `drawing`, as draw_bitmap gets it: the part of it that's painted."""
        who, self.drawing = self.drawing, None
        scr = self.host.runtime.screen
        w, h, _px, mask = scr.shape(num, index)
        if (num, index) not in self._boxes:
            rows = [r for r in range(h) if any(mask[r * w:(r + 1) * w])]
            cols = [c for c in range(w) if any(mask[r * w + c] for r in rows)]
            self._boxes[(num, index)] = (cols[0], rows[0], cols[-1] + 1, rows[-1] + 1) if rows else (0, 0, w, h)
        x0, y0, x1, y1 = self._boxes[(num, index)]
        if mirror & 1:
            x0, x1 = w - x1, w - x0
        k = scale / 256 if scale > 0 and scale != 256 else 1
        x, y = x + (w - w * k) / 2, y + (h - h * k) / 2
        if self._new is not None:
            self._new[who] = (x + x0 * k, y + y0 * k, (x1 - x0) * k, (y1 - y0) * k)

    # -- what happens (log3) --
    def swing(self, weapon: int, pc: int, foe) -> None:
        if not hitfx.ENABLED:
            return
        from aesop import iteminfo3
        rt = self.host.runtime
        ob = rt.objects
        size = hitfx.SMALL
        if ob.class_of(weapon) != "bare hands":
            n, sides, plus = iteminfo3.dice(rt, weapon)
            size = hitfx.size_of(n * sides + plus, bool(iteminfo3.ask(rt, weapon, iteminfo3.FLAGS) & iteminfo3.TWO_HANDS))
        at = ob.cls("PC").base + party3.INVENTORY + 2 * OFF_HAND
        self.fx.swing(size, foe, party3._w(ob.statics(pc), at) == weapon)

    def tick(self, ms: int) -> None:
        self.install()
        self.fx.pose(self.host._party())
        if not self.fx:
            return
        self.fx.update(ms)
        self.host.runtime.screen.dirty = True

    def draw(self, view) -> bool:
        """Over the view (its rectangle on the canvas); True if there was any."""
        h = self.host
        if not self.fx or h._in_menu():
            return False
        hires = h.hires if h.hires is not None and h.hires.showing() else None
        self.fx.draw(h.pg, h.canvas, view, hires.reps.pack if hires is not None else None, self._plain_splat)
        return True

    def _plain_splat(self):
        from aesop.hires import SPLATS
        scr, pg = self.host.runtime.screen, self.host.pg
        w, h, px, mask = scr.shape(scr.res.find("Character display"), SPLATS[0])
        out = pg.Surface((w, h), pg.SRCALPHA)
        for i, on in enumerate(mask):
            r, g, b = scr.palette[px[i]][:3]
            if on and g > max(r, b):                # (its corners are the hand box's brown)
                out.set_at((i % w, i // w), (r, g, b))
        return out.subsurface(out.get_bounding_rect())
