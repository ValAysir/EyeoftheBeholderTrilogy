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
aesop/wide.py - EOB3 in the wide layout (our addition, E3-8b; widescreen.py has the layout).

MessageLog keeps what the scripts print into the message strip (its text window starts at
y 176 or below) as lines, for the wide message box's history: a message arrives in parts,
each starting with "\\n".
"""

from __future__ import annotations

STRIP_TOP = 176
KEEP = 200


class MessageLog:
    def __init__(self) -> None:
        self.done: list[str] = []
        self.current = ""

    def add(self, rect, text: str) -> None:
        """Screen.on_print: (the text window's x0, y0, x1, y1, the text)."""
        if rect is None or rect[1] < STRIP_TOP:
            return
        parts = text.split("\n")
        self.current += parts[0]
        for part in parts[1:]:
            self._end()
            self.current = part

    def _end(self) -> None:
        line = self.current.strip()
        if line:
            self.done.append(line)
            del self.done[:-KEEP]
        self.current = ""

    @property
    def lines(self) -> list[str]:
        cur = self.current.strip()
        out = self.done + ([cur] if cur else [])
        return out[-KEEP:]


BACKGROUND = (24, 20, 18)              # (no picture: plain stone-dark)
BOX_ALPHA = 170                        # the message / map boxes darkened, as EOB1/2's MAP_ALPHA
PAD = 18                               # the message box's margin (1920 units)
TEXT_SCALE = 4                         # 4x the original's 7-row lines, as EOB1/2's
WHITE = (255, 255, 255)
COLOURS = {5: (255, 255, 85)}            # (iteminfo.INFO_COLOUR: EOB1/2's yellow)


class WideView:
    """EOB3's 320x200 frame composed into widescreen.py's layout at the window's size
    (`size`: the canvas, 16:10 or 16:9 as `aspect`)."""

    def __init__(self, pg, size, aspect: str, scaling: str, dirs) -> None:
        import widescreen as W
        self.pg, self.W = pg, W
        self.size = tuple(size)
        self.k = self.size[0] / W.SCREEN_W
        self.crop = W.crop_of(aspect)
        self.smooth = scaling == "smooth"
        self.dirs = [d for d in dirs]
        self._pics: dict = {}
        self._cached: dict = {}            # box name -> its scaled picture (the inventory's open)
        self._font = None
        self._font_tried = False
        self.hires = None                  # (E3-8c) View → Enhanced: an aesop.hires.Composer

    # -- geometry --
    def _dst(self, r):
        x, y, w, h = r
        k = self.k
        x0, y0 = round(x * k), round((y - self.crop) * k)
        return x0, y0, max(1, round((x + w) * k) - x0), max(1, round((y + h - self.crop) * k) - y0)

    def to_game(self, pos, st):
        W = self.W
        return W.to_game_in((pos[0] / self.k, pos[1] / self.k), W.pieces3(st, self.crop), self.crop)

    def to_screen(self, pt, st):
        x, y = self.W.to_screen_in(pt, self.W.pieces3(st, self.crop), self.crop)
        return round(x * self.k), round(y * self.k)

    def frame_rects(self, rect, st) -> list:
        """A game rectangle (x0, y0, x1, y1 inclusive) -> window rectangles, one per piece."""
        k = self.k
        return [(round(x * k), round(y * k), max(1, round(w * k)), max(1, round(h * k)))
                for x, y, w, h in self.W.to_screen_parts(
                    rect, [p for p in self.W.pieces3(st, self.crop) if p.clicks], self.crop)]   # (our fix: not on
        #                                    the party boxes kept beside the inventory, which lies over them)

    # -- pictures --
    def _find(self, key: str, exts):
        for d in self.dirs:
            for ext in exts:
                p = d / f"{key}{ext}"
                if p.is_file():
                    return p
        return None

    def _pic(self, name: str, rect):
        _, _, w, h = self._dst(rect)
        ck = (name, w, h)
        if ck not in self._pics:
            pic = None
            path = self._find(f"ui/layout/{name}", (".png",))
            if path is not None:
                try:
                    img = self.pg.image.load(str(path))
                    pic = self.pg.transform.smoothscale(img.convert_alpha(), (w, h))
                except Exception as exc:          # noqa: BLE001 (a bad picture: plain colours)
                    print(f"[eob3] layout picture {path}: {exc}")
            self._pics[ck] = pic
        return self._pics[ck]

    def _text_font(self):
        if not self._font_tried:
            self._font_tried = True
            import hires
            path = self._find("ui/fonts/FONT6", (".ttf", ".otf"))
            em = hires.TTF_EM if path else 1.0                         # (pygame's own font: its full size)
            px = max(8, round(7 * TEXT_SCALE * em * self.k))
            try:
                self.pg.font.init()
                self._font = self.pg.font.Font(str(path) if path else None, px)
            except Exception as exc:              # noqa: BLE001 (no fonts: no history text)
                print(f"[eob3] message font: {exc}")
                self._font = None
        return self._font

    # -- composing --
    def _scaled(self, frame, src, dst):
        sub = frame.subsurface(src)
        size = (dst[2], dst[3])
        smooth = self.smooth
        if self.hires is not None and getattr(self.hires, "reps", None) is not None:
            smooth = bool(self.hires.reps.smooth)   # (16 Dec: the enhanced view - the View choice decides,
                                                    #  Enhanced sharp, Enh. smooth smooth - as EOB1/2's)
        if smooth:
            return self.pg.transform.smoothscale(sub, size)
        return self.pg.transform.scale(sub, size)

    def _piece(self, canvas, frame, p):
        dst = self._dst(p.dst)
        if p.picture == "cached" and p.name in self._cached:
            canvas.blit(self._cached[p.name], dst[:2])
            return
        pic = self._scaled(frame, p.src, dst)
        if self.hires is not None:         # (E3-8c) the replacements in this piece
            self.hires.draw(pic, p.src, (0, 0) + pic.get_size())
        if p.name.startswith("box") or p.name in ("arrows", "camp"):
            self._cached[p.name] = pic
        canvas.blit(pic, dst[:2])

    def _box(self, canvas, name, rect):
        dst = self._dst(rect)
        shade = self.pg.Surface(dst[2:], self.pg.SRCALPHA)
        shade.fill((0, 0, 0, BOX_ALPHA))
        canvas.blit(shade, dst[:2])
        pic = self._pic(name, rect)
        if pic is not None:
            canvas.blit(pic, dst[:2])

    def compose(self, canvas, frame, st, lines) -> None:
        """`frame`: the game's 320x200 picture (8-bit, its palette set)."""
        W = self.W
        bg = self._pic("background", (0, 0, W.SCREEN_W, W.SCREEN_H))
        if bg is not None:
            canvas.blit(bg, self._dst((0, 0, W.SCREEN_W, W.SCREEN_H))[:2])
        else:
            canvas.fill(BACKGROUND)
        src = frame.convert(canvas) if frame.get_bitsize() == 8 else frame
        pcs = W.pieces3(st, self.crop)
        if getattr(st, "talk", None):
            canvas.fill((0, 0, 0), self._dst(W.VIEW))
        for p in pcs:
            if p.layer == "under":
                self._piece(canvas, src, p)
        if not st.whole:
            pic = self._pic("view_frame", W.VIEW_FRAME)
            if pic is not None:
                canvas.blit(pic, self._dst(W.VIEW_FRAME)[:2])
            self._box(canvas, "message_box", W.MESSAGE_BOX)
            self._box(canvas, "map_box", W.MAP_BOX)
            if not getattr(st, "talk", None):            # (the words' box lies over part of them)
                self._messages(canvas, lines)
        for p in pcs:
            if p.layer == "over":
                self._piece(canvas, src, p)

    def _messages(self, canvas, lines) -> None:
        font = self._text_font()
        if font is None or not lines:
            return
        W, k = self.W, self.k
        x, y, w, h = W.MESSAGE_BOX
        row_h = font.get_linesize()
        room = round((w - 2 * PAD) * k)
        rows = max(1, (round((h - 2 * PAD) * k)) // row_h)
        shown = W.message_lines(lines, room, rows, lambda text, r: W.wrap_to(text, r, lambda s: font.size(s)[0]))
        x0, y0, _, _ = self._dst((x + PAD, y + PAD, 1, 1))
        for i, (text, _colour) in enumerate(shown):                 # (only ours have a colour: an item's)
            canvas.blit(font.render(text, True, COLOURS.get(_colour, WHITE)), (x0, y0 + i * row_h))
