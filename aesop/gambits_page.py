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
aesop.gambits_page - (EOB3 step E3-8d) the gambits page in EOB3's inventory: the stop after
EOB3's own two pages (equipment, character info), drawn by us over the character page's area
in EOB3's 6x8 font and its colours, laid out as EOB1/2's page 3: the title and the character's
ON/OFF, the gambits as condition over action (6 at a time, arrows), ALL OFF / ALL ON; a field
clicked (or a pad face button) opens its choice list ("- none -" first, 12 lines, arrows, BACK).
The page's state is a gambits3.Sheet3 (gambits.Sheet's moves, activate, choose, cancel).
"""
from __future__ import annotations

import gambits

FONT = "6x8 font"
LINE = 8
AREA = (178, 36, 317, 169)               # (x0, y0, x1, y1) the character page's area we cover
CORNER = (302, 148, 319, 166)            # EOB3's page corner (left showing)
X, X_ACTION, X_SWITCH = 181, 189, 245
ARROWS_TOP = (272, 50)                   # (EOB3's previous / next character arrows: x from, below y)
Y_TITLE, Y_ROWS, Y_BOTTOM = 38, 50, 150
ARROW_UP, ARROW_DOWN = (305, 50, 315, 58), (305, 130, 315, 138)
ALL_RECT = (180, 150, 240, 158)
BACK_RECT = (250, 150, 290, 158)
MAX_CHARS = 21                           # (a label cut to fit beside the arrows)


def _cut(s: str, n: int = MAX_CHARS) -> str:
    return s if len(s) <= n else s[:n - 1] + "."


def _row_y(i: int) -> int:
    return Y_ROWS + i * LINE


def label_of(sheet, what: str, key: str, c) -> str:
    if not key:
        return gambits.S_NONE
    return dict(sheet.options(what, c)).get(key, gambits.S_NONE)


def lines(sheet, c, party_on: bool) -> list:
    """What the page shows: [(x, y, text, field or hit key, highlighted)]."""
    out = []
    pad = getattr(sheet, "show_cursor", False)
    if sheet.picking is not None:
        opts = sheet.options(sheet.picking[1], c)
        for i in range(sheet.pick_top, min(len(opts), sheet.pick_top + gambits.PICK_ROWS)):
            out.append((X, _row_y(i - sheet.pick_top) - 4, _cut(opts[i][1], MAX_CHARS + 1), ("pick", i),
                        pad and i == sheet.pick))
        out.append((X, Y_TITLE, _cut(gambits.S_CONDITION if sheet.picking[1] == "cond" else gambits.S_ACTION), None, False))
        out.append((BACK_RECT[0], BACK_RECT[1], gambits.S_BACK, "back", False))
        return out
    out.append((X, Y_TITLE, gambits.S_TITLE, None, False))
    out.append((X_SWITCH, Y_TITLE, gambits.S_ON if c.gambits_on else gambits.S_OFF, 0, pad and sheet.cursor == 0))
    n = gambits.slots(c)
    if n == 0:
        out.append((X, Y_ROWS, gambits.S_NO_SLOTS, None, False))
    g = gambits.gambits_of(c)
    for k in range(sheet.top, min(n, sheet.top + gambits.ROWS_SHOWN)):
        r = 2 * (k - sheet.top)
        cf, af = 2 * k + 1, 2 * k + 2
        out.append((X, _row_y(r), _cut(f"{k + 1}.{label_of(sheet, 'cond', g[k][0], c)}"), cf, pad and sheet.cursor == cf))
        out.append((X_ACTION, _row_y(r + 1), _cut(label_of(sheet, "action", g[k][1], c), MAX_CHARS - 1), af,
                    pad and sheet.cursor == af))
    all_field = sheet.all_field(c)
    out.append((ALL_RECT[0], ALL_RECT[1], gambits.S_ALL_OFF if party_on else gambits.S_ALL_ON, "all",
                pad and sheet.cursor == all_field))
    return out


def arrows_shown(sheet, c) -> tuple:
    """(up, down) arrows: more above / below."""
    if sheet.picking is not None:
        n = len(sheet.options(sheet.picking[1], c))
        return sheet.pick_top > 0, sheet.pick_top + gambits.PICK_ROWS < n
    return sheet.top > 0, sheet.top + gambits.ROWS_SHOWN < gambits.slots(c)


def hit(x: int, y: int, sheet, c):
    """What a click at (x, y) is on: a field number, ("pick", i), ("arrow", -1/+1), "all",
    "back", or None (not the page's)."""
    if not (AREA[0] <= x <= AREA[2] and AREA[1] <= y <= AREA[3]) or \
            (CORNER[0] <= x <= CORNER[2] and CORNER[1] <= y <= CORNER[3]) or \
            (x >= ARROWS_TOP[0] and y < ARROWS_TOP[1]):
        return None
    for rect, step in ((ARROW_UP, -1), (ARROW_DOWN, 1)):
        if rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]:
            return ("arrow", step)
    for lx, ly, _text, key, _hl in lines(sheet, c, True):
        if key is not None and ly <= y < ly + LINE and lx - 2 <= x < (305 if lx != X_SWITCH else ARROWS_TOP[0]):
            return key
    return "page"                              # (on the page, on nothing)


def draw(pixels: bytearray, font, sheet, c, party_on: bool, colours: dict) -> None:
    """The page over the character page's area of a 320x200 frame."""
    x0, y0, x1, y1 = AREA
    bg = colours["bg"]
    for y in range(y0, y1 + 1):
        row = y * 320
        right = ARROWS_TOP[0] - 1 if y < ARROWS_TOP[1] else (x1 if y < CORNER[1] else CORNER[0] - 1)
        pixels[row + x0:row + right + 1] = bytes((bg,)) * (right - x0 + 1)
    for lx, ly, text, colour in texts(sheet, c, party_on, colours):
        _text(pixels, font, lx, ly, text, colour)


def texts(sheet, c, party_on: bool, colours: dict) -> list:
    """The page's words: [(x, y, text, colour)]."""
    out = [(lx, ly, text, colours["hi"] if hl else (colours["dim"] if text.endswith(gambits.S_NONE) else colours["fg"]))
           for lx, ly, text, _key, hl in lines(sheet, c, party_on)]
    up, down = arrows_shown(sheet, c)
    if up:
        out.append((ARROW_UP[0], ARROW_UP[1], "^", colours["fg"]))
    if down:
        out.append((ARROW_DOWN[0], ARROW_DOWN[1], "v", colours["fg"]))
    return out


def _text(pixels, font, x, y, text, colour) -> None:
    for ch in text:
        g = font.glyph(ord(ch))
        if g is None:
            x += 6
            continue
        w, h, pix = g
        for gy in range(h):
            py = y + gy
            if not 0 <= py < 200:
                continue
            for gx in range(w):
                if pix[gy * w + gx] and 0 <= x + gx < 320:
                    pixels[py * 320 + x + gx] = colour
        x += w


def colours_of(palette) -> dict:
    """The page's colours from EOB3's palette (the character page's green, light text)."""
    def near(rgb):
        return min(range(len(palette)), key=lambda i: sum((a - b) ** 2 for a, b in zip(palette[i], rgb)))
    return {"bg": near((85, 105, 45)), "fg": near((235, 235, 235)), "dim": near((150, 160, 130)),
            "hi": near((255, 255, 85))}
