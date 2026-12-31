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
aesop.flash3 - (our fix) a monster that's hurt flashes in EOB3.

EOB3 does it itself: "take damage", "die" and "inflict effect" [NPC] set bit 256 of the monster's
NPCstat (it's drawn in the hit's colours), draw the view, clear the bit and draw it again. On its
machines the first picture stood while the second was drawn; here that takes no time, so it was
never seen. (The colours are draw_bitmap's fade level 12, a table made by EOB3's own program which
isn't in its files: here a hurt monster is all white, as EOB1/2's.) The first picture's
difference from the second is kept, and shown over the view for a few frames while the game goes on.
"""
from __future__ import annotations

STAT_HIT, HIT_LEVEL = 256, 12
FRAMES = 3                                         # how long it shows (30 a second; EOB1/2's: combat.FLASH_MS)
VIEW_W, VIEW_H, W = 176, 120, 320


class Flash:
    def __init__(self, host) -> None:
        self.host = host
        self._objects = None
        self._first = None                         # the hit's picture, till the next one's drawn
        self.spots: dict[int, tuple] = {}          # pixel -> (the hit's colour, the plain one)
        self.until = 0

    def tick(self) -> None:
        """Each frame: watching the running program; the flash over."""
        ob = self.host.runtime.objects
        if ob is not self._objects:
            self._objects = ob
            self._first, self.spots = None, {}
            if ob is not None and ob.has_class("NPC") and ob.has_class("kernel"):
                from aesop import acts3
                ob.wrap(acts3.msg(self.host.runtime, "draw view"), self._drawn)
        if self.spots and self.host.frames >= self.until:
            self.spots = {}
            self.host.runtime.screen.dirty = True

    def _hit_now(self) -> bool:
        """A monster is being drawn in the hit's colours: one of those handlers is running."""
        ob = self.host.runtime.objects
        for i in list(ob.running):
            if ob.lookup(i) < 0:
                continue
            c = ob.class_of(i)
            if c and ob.is_a(c, "NPC"):
                at = ob.cls("NPC").base + 1        # (NPCstat's high byte)
                if ob.statics(i)[at] & (STAT_HIT >> 8):
                    return True
        return False

    def colour(self, level: int):
        """draw_bitmap's fade level -> the one colour to draw in (a monster just hit), or None."""
        if level != HIT_LEVEL or not self._hit_now():
            return None
        pal = self.host.runtime.screen.palette
        return max(range(1, len(pal)), key=lambda i: sum(pal[i]))

    def _view(self) -> bytes:
        px = self.host.runtime.screen.pixels
        return b"".join(bytes(px[y * W:y * W + VIEW_W]) for y in range(VIEW_H))

    def _drawn(self, index, args, proceed):
        out = proceed()
        if self._hit_now():
            self._first = self._view()
        elif self._first is not None:
            first, self._first = self._first, None
            now = self._view()
            if first != now:
                self.spots.update({(n // VIEW_W) * W + n % VIEW_W: (a, b)
                                   for n, (a, b) in enumerate(zip(first, now)) if a != b})
                self.until = self.host.frames + FRAMES
                self.host.runtime.screen.dirty = True
        return out

    def show(self, pixels):
        """The picture with the flash in it (wherever the view is still as it was drawn)."""
        if not self.spots:
            return pixels
        out = bytearray(pixels)
        for at, (hit, plain) in self.spots.items():
            if out[at] == plain:
                out[at] = hit
        return out
