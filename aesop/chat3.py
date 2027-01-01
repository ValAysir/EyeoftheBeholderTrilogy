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
aesop.chat3 - (EOB3 step 106, our addition) EOB2's chat box for EOB3.

EOB3's party members speak in the message strip: the speaker's name, then one of its strings
(' says, "..."', ' remarks, "..."', ' says with a disapproving frown, "..."' - about ten in
the game). A line that starts with a party member's name and holds a quote is shown over the
bottom of the 3D view in the user's hires .../ui/playfield/chat_box (EOB2's, step 76: the same
picture, place and proportions) with the speaker's portrait, for CHAT_MS of play.
"""
from __future__ import annotations

import re

CHAT_MS = 5000                          # (EOB2's Game.CHAT_MS)
CHAT_BOX = "ui/playfield/chat_box"
CHAT_WIDTH = 0.56                       # of the view's width (EOB2's renderer.EnhancedRenderer)
BOX_W, BOX_H = 868, 204                 # the user's picture's proportions
CHAT_FACE = (18 / 868, 14 / 204, 174 / 204)                 # the portrait square: x, y, size (of the box)
CHAT_TEXT = (226 / 868, 18 / 204, 616 / 868, 168 / 204)     # the text area: x, y, w, h
TEXT_ROWS = (3, 2)                      # one size for every line, smaller only for one that wouldn't fit (EOB2's
                                        # grows to 5: a short line stood out): 7-row lines, times the view's scale / 3
WHITE = (255, 255, 255)

_QUOTE = re.compile(r'"(.+)"\s*$', re.S)


def _word_at(line: str, name: str, at: int) -> bool:
    end = at + len(name)
    return line.startswith(name, at) and not (at > 0 and line[at - 1].isalnum()) \
        and not (end < len(line) and line[end].isalnum())


def said(line: str, names: dict):
    """(box, the quote) when `line` is a party member's line, else None: their name first (a
    whole word) then a quote closed at the end ('Name says, "..."'), or a quote first and their
    name after it, outside the quotes ('"...," remarks Name.' - the quoted parts joined)."""
    line = line.strip()
    named = sorted(((b, n) for b, n in names.items() if n), key=lambda kv: -len(kv[1]))
    if line.startswith('"'):
        parts = line.split('"')                      # (odd parts: inside quotes)
        if len(parts) < 3 or len(parts) % 2 == 0:
            return None                              # (a quote not closed yet)
        outside = " ".join(parts[0::2])
        for box, name in named:
            if any(_word_at(outside, name, i) for i in range(len(outside)) if outside.startswith(name, i)):
                return box, " ".join(p.strip() for p in parts[1::2] if p.strip())
        return None
    for box, name in named:
        if not _word_at(line, name, 0):
            continue
        rest = line[len(name):]
        m = _QUOTE.search(rest)
        if m and rest.count('"') >= 2:
            return box, m.group(1).strip()
    return None


def box_rect(view):
    """Where the box goes on the canvas: centred over the bottom of `view` (x, y, w, h)."""
    vx, vy, vw, vh = view
    w = int(vw * CHAT_WIDTH)
    h = w * BOX_H // BOX_W
    return vx + (vw - w) // 2, vy + vh - h, w, h


class ChatBox:
    """Draws the box; keeps its scaled picture and fonts."""

    def __init__(self, pg, pack, smooth: bool = True) -> None:
        self.pg, self.pack, self.smooth = pg, pack, smooth
        self._pics: dict = {}
        self._fonts: dict = {}
        self._font_path = None
        self._font_tried = False

    def picture(self, w: int, h: int):
        ck = (w, h)
        if ck not in self._pics:
            pic = None
            path = self.pack.find(CHAT_BOX) if self.pack is not None else None
            if path is not None:
                try:
                    pic = self.pg.transform.smoothscale(self.pg.image.load(str(path)).convert_alpha(), (w, h))
                except Exception as exc:          # noqa: BLE001 (a bad picture: no box)
                    print(f"[eob3] chat box picture {path}: {exc}")
            self._pics[ck] = pic
        return self._pics[ck]

    def _font(self, px: int):
        if not self._font_tried:
            self._font_tried = True
            self._font_path = self.pack.find_font("ui/fonts/FONT6") if self.pack is not None else None
        if px not in self._fonts:
            import hires
            em = hires.TTF_EM if self._font_path else 1.0
            try:
                self.pg.font.init()
                self._fonts[px] = self.pg.font.Font(str(self._font_path) if self._font_path else None,
                                                    max(6, round(px * em)))
            except Exception:                     # noqa: BLE001 (no fonts: no text)
                self._fonts[px] = None
        return self._fonts[px]

    def draw(self, canvas, view, face, quote: str, k: float, sharp_face: bool = False) -> bool:
        """The box over the bottom of `view` on `canvas` (`k`: canvas pixels per game pixel),
        `face` (a surface, or None) in its square and the quote; False without the picture."""
        x, y, w, h = box_rect(view)
        pic = self.picture(w, h)
        if pic is None:
            return False
        pg = self.pg
        canvas.blit(pic, (x, y))
        if face is not None:
            fx, fy, fs = CHAT_FACE
            size = max(1, int(h * fs))
            scale = pg.transform.scale if sharp_face or face.get_bitsize() < 24 else pg.transform.smoothscale
            canvas.blit(scale(face, (size, size)), (x + int(w * fx), y + int(h * fy)))
        tx, ty, tw, th = CHAT_TEXT
        self._text(canvas, quote, (x + int(w * tx), y + int(h * ty), int(w * tw), int(h * th)), k)
        return True

    def _text(self, canvas, text, area, k: float) -> None:
        """The quote, the font as big as lets it fit (EOB2's _chat_text: 5x down to 2x)."""
        import widescreen as W
        ax, ay, aw, ah = area
        lines, row, font = [text], 7, None
        for mult in TEXT_ROWS:
            row = max(4, round(7 * mult * k / 3))   # (EOB2's sizes are at its 3x enhanced view)
            font = self._font(row)
            if font is None:
                return
            lines = W.wrap_to(text, aw, lambda t, f=font: f.size(t)[0])
            if len(lines) * row <= ah or mult == TEXT_ROWS[-1]:
                break
        lines = lines[:max(1, ah // row)]
        top = ay + (ah - len(lines) * row) // 2
        for i, line in enumerate(lines):
            canvas.blit(font.render(line, True, WHITE), (ax, top + i * row))
