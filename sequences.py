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
sequences.py - The animated sequences: the intro, Xanathar's death, the
portal, and the ending.

Ported from ScummVM's EoBIntroPlayer (engines/kyra/sequence/sequences_eob.cpp)
and EoBCoreEngine::seq_xdeath / seq_portal / seq_playFinale (DOS version).

Like the original, a sequence draws on a set of 320x200 pages (SeqScreen;
page 0 is what's shown) and waits between frames. Here a sequence is a
generator: it yields the time to wait (in milliseconds) whenever page 0
should be shown. play_fullscreen() runs one in the Pygame window (the
intro); CutsceneDialog runs one over the 3D view while playing (it sits in
game.camp like the camp menus).
"""

from __future__ import annotations

import random

import audio
from assets import read_game_file
from formats import decode_image, load_palette

TICK = 55                       # the game's timer tick, ms
FILL1, FILL2 = 12, 157          # the intro's two background colours

# --- Data (eob1_dos.h) ---------------------------------------------------------------

FILES_OPENING = ("AND.CMP", "SSI.CMP", "PRESENT.CMP", "DAND.CMP", "WESTWOOD.CMP", "WESTWOOD.COL")
OPENING_DELAYS = (0x8C, 0x32, 0x64, 0x32, 0x8C)
FILES_TOWER = ("TOWRMAGE.COL", "TOWRMAGE.CMP")
FILES_ORB = ("ORB.CMP", "TOWRMAGE.CMP")
FILES_WD_ENTRY = ("WTRDP2.COL", "WTRDP1.CMP", "WTRDP2.CMP", "WTRDP3.CMP")
FILES_KING = ("KING.CMP", "ADVENTUR.CMP")
FILES_HANDS = ("HANDS.CMP",)
FILES_WD_EXIT = ("WTRDP3.CMP", "ORB.COL", "ORB.CMP", "TUNNEL.CMP", "ZOOMTUNL.COL")
FILES_TUNNEL = ("AVALANCH.CMP", "ZOOMTUNL.CMP")
WD_ENCODE_X = (0x00, 0x18, 0x02, 0x04, 0x1A, 0x05, 0x10, 0x06, 0x10, 0x07, 0x11, 0x04, 0x13, 0x05, 0x06, 0x13,
               0x09, 0x14, 0x0B, 0x0D, 0x16, 0x0D, 0x16, 0x0E, 0x1A, 0x0E, 0x17, 0x0F, 0x1B, 0x0F, 0x17)
WD_ENCODE_Y = (0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 1, 1, 1, 0, 0, 0, 0, 0, 1, 1, 0, 1, 1, 0, 0, 0, 1, 1)
WD_ENCODE_WH = (2, 2, 2, 1, 1, 1, 1, 1, 1, 2, 2, 1, 1, 1, 1, 1, 2, 2, 2, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
WD_DS_X = (0x120, 0x120, 0x120, 0x130, 0x130, 0xB2, 0xB2, 0xBC, 0xBC, 0xAE, 0xAE, 0x125, 0x125, 0x125,
           0x101, 0x101, 0xE9, 0xE9, 0xE9, 0xAB, 0xAB, 0xCC, 0xCC, 0xF0, 0xF0, 0x10C, 0x10C, 0xE0, 0xE0,
           0xBA, 0xBA)
WD_DS_Y = (0x28, 0x28, 0x28, 0x38, 0x38, 0x26, 0x26, 0x1D, 0x1D, 0x34, 0x34, 0x50, 0x50, 0x50, 0x50, 0x50,
           0x0D, 0x0D, 0x0D, 0x0D, 0x0D, 0x2A, 0x2A, 0x66, 0x66, 0x67, 0x67, 0x1C, 0x1C, 0x44, 0x44)
TVL_X1 = (0x00, 0x08, 0x10, 0x00, 0x0F, 0x00)
TVL_Y1 = (0x00, 0x00, 0x00, 0x30, 0x36, 0x86)
TVL_X2 = (0x10, 0x10, 0x0F, 0x0C, 0x0B, 0x0B)
TVL_Y2 = (0x35, 0x35, 0x35, 0x35, 0x35, 0x61)
TVL_W = (0x08, 0x08, 0x0B, 0x0F, 0x12, 0x12)
TVL_H = (0x1A, 0x30, 0x36, 0x45, 0x50, 0x28)
PORTAL_SEQ = (
    0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01, 0x00, 0x02, 0x00, 0x01, 0x00,
    0x00, 0x00, 0x01, 0x00, 0x02, 0x00, 0x03, 0x00, 0x02, 0x00, 0x01, 0x00, 0x02, 0x00, 0x03, 0x00,
    0x04, 0x00, 0x03, 0x00, 0x02, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00,
    0x00, 0x01, 0x00, 0x02, 0x00, 0x01, 0x00, 0x00, 0x00, 0x01, 0x00, 0x02, 0x00, 0x03, 0x00, 0x04,
    0x00, 0x01, 0x01, 0x00, 0x02, 0x01, 0x03, 0x02, 0x02, 0x03, 0x01, 0x04, 0x00, 0x02, 0x01, 0x03,
    0x02, 0x04, 0x03, 0x02, 0x04, 0x03, 0x03, 0x04, 0x02, 0x02, 0x01, 0x01, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x01, 0x01, 0x02, 0x02, 0x03, 0x03, 0x04, 0x04, 0x04, 0x05, 0x04, 0x06, 0x03, 0x07,
    0x02, 0x08, 0x02, 0x08, 0x01, 0x09, 0x01, 0x09, 0x01, 0x09, 0x00, 0x0A, 0xFF, 0xFF)

S_BONUS = ("Congratulations on completing all 12 Beholder Bonuses.\n\nThe names of the character in your "
           "winning Beholder Bonus party are:\n\n", "\n", "\n\nPassword: {:04x}\n")


class Shape:
    __slots__ = ("w", "h", "pixels")

    def __init__(self, w, h, pixels):
        self.w, self.h, self.pixels = w, h, pixels


def screen_keys(name: str) -> tuple:
    """(our addition) The enhanced graphics' names for a full-screen picture
    ("AND.CMP" -> screens/AND_CMP, as export_assets.py names it; or _CPS)."""
    stem, _, ext = name.upper().partition(".")
    return tuple(dict.fromkeys((f"screens/{stem}_{ext}", f"screens/{stem}_CMP", f"screens/{stem}_CPS")))


class SeqScreen:
    """Seven 320x200 pages and a palette (the original's Screen, the parts
    the sequences use). Page 0 is the screen.

    `record` (our addition, the enhanced graphics): each page keeps a
    drawlist.History of what's drawn on it - the pictures loaded (named for
    replacing: screen_keys), copies between pages carrying them along, fills
    - so page 0 can be redrawn with the replacement pictures (anything not
    noted, e.g. sprites cut out and dissolves, is shown from the original's
    pixels: drawlist.verify)."""

    def __init__(self, data_dir, rng=None, record=None):
        self.data_dir = data_dir
        self.pages = [bytearray(64000) for _ in range(7)]
        # (trilogy build) EOB2 has no EOBPAL.COL: black until the caller sets one
        self.palette = load_palette(read_game_file(data_dir, "EOBPAL.COL") or bytes(768))
        self.base_palette = list(self.palette)     # palette 0 (what fadeFromBlack fades to)
        self.cur = 0                     # the "current page" some calls draw on
        self.rng = rng or random.Random()
        # (our addition) `record`: a hires.Pack - keep histories while a page shows a
        # picture it has a replacement for (only then: they cost time)
        self.pack = record
        self.record = record is not None
        self.live = [False] * 7          # the page holds (some of) a replaced picture
        self.recording = False
        self._after_pixels = []
        self.blend = None                # (fading: ((frame, ops) before, (frame, ops) after, how far))
        if self.record:
            import drawlist
            for p in self.pages:
                drawlist.attach(p)

    def _replaced(self, name: str) -> bool:
        return self.pack is not None and any(self.pack.find(k) for k in screen_keys(name))

    def _update_recording(self) -> None:
        on = self.record and any(self.live)
        if on and not self.recording:                 # (starting again: the pages as they are now)
            import drawlist
            for p in self.pages:
                h = drawlist.history(p)
                if h is not None:
                    h.ops = drawlist._Ops()
                    h.snapshot(0, 0, 320, 200)
        self.recording = on

    def _hist(self, page: int):
        if not self.recording:
            return None
        import drawlist
        return drawlist.history(self.pages[page])

    def ops(self, page: int = 0) -> list:
        h = self._hist(page)
        return list(h.ops) if h is not None else []

    def close(self) -> None:
        """Stop keeping the pages' histories."""
        if self.record:
            import drawlist
            for p in self.pages:
                drawlist.detach(p)
            self.record = self.recording = False

    OPS_LIMIT = 300                      # (more pieces than this on a page: shown as its pixels)

    def _note_copy(self, src, sx, sy, dst, dx, dy, w, h) -> None:
        if not self.record:
            return
        whole = (dx, dy, w, h) == (0, 0, 320, 200)
        if (self.live[src] and not self.live[dst]) or (whole and self.live[dst] != self.live[src]):
            self.live[dst] = self.live[src]
            self._update_recording()
        if self.recording:
            import drawlist
            drawlist.copy_region(self.pages[src], sx, sy, self.pages[dst], dx, dy, w, h)
            hist = self._hist(dst)
            if hist is not None and len(hist.ops) > self.OPS_LIMIT:
                hist.ops = drawlist._Ops()           # (a picture built of many little pieces)
                self._after_pixels.append(dst)

    def load_bitmap(self, name: str, page: int) -> None:
        data = read_game_file(self.data_dir, name)
        self.pages[page][:] = decode_image(data) if data else bytes(64000)
        if self.record:
            self.live[page] = bool(data) and self._replaced(name)
            self._update_recording()
        h = self._hist(page)
        if h is not None:
            import drawlist
            h.ops = drawlist._Ops()
            h.snapshot(0, 0, 320, 200, screen_keys(name) if data else None)

    def load_amiga_bitmap(self, name: str, page: int) -> None:
        """(our addition: the trilogy build) loadBitmap on the Amiga: a picture
        from the game folder's amiga folder (Screen_EoB::loadBitmap); its palette,
        if it carries one, becomes palette 0 (base_palette) - not yet shown."""
        from assets import read_amiga_file
        from formats import decode_amiga_cps
        data = read_amiga_file(self.data_dir, name)
        pixels, palettes = decode_amiga_cps(data) if data else (bytes(64000), [])
        self.pages[page][:] = pixels
        if palettes:
            self.base_palette = list(palettes[0]) + [(0, 0, 0)] * (256 - len(palettes[0]))
        if self.record:
            self.live[page] = bool(data) and self._replaced(name)
            self._update_recording()
        h = self._hist(page)
        if h is not None:
            import drawlist
            h.ops = drawlist._Ops()
            h.snapshot(0, 0, 320, 200, screen_keys(name) if data else None)

    def shape_of(self, page, x8, y, w8, h) -> Shape:
        """encodeShape with the pages paired (_pageMapping[i] = i & ~1): the
        current page itself (the council's pictures sit on pages 4 and 6)."""
        return self._cut(page, x8, y, w8, h)

    def _cut(self, page, x8, y, w8, h) -> Shape:
        src = self.pages[page]
        w, x = w8 * 8, x8 * 8
        rows = []
        for r in range(h):
            if 0 <= y + r < 200:
                rows.append(bytes(src[(y + r) * 320 + x:(y + r) * 320 + x + w]).ljust(w, b"\0"))
            else:
                rows.append(bytes(w))
        return Shape(w, h, b"".join(rows))

    def load_palette(self, name: str) -> None:
        """loadAndSetPalette: a .COL file, colour 0 black."""
        data = read_game_file(self.data_dir, name)
        if data:
            pal = load_palette(data)
            pal[0] = (0, 0, 0)
            self.palette = pal

    def copy_page(self, src: int, dst: int) -> None:
        self._note_copy(src, 0, 0, dst, 0, 0, 320, 200)
        self.pages[dst][:] = self.pages[src]
        self._flush_pixels()

    _after_pixels: list

    def _flush_pixels(self) -> None:
        """Pages whose pieces were too many: noted as their pixels now."""
        for page in getattr(self, "_after_pixels", ()):
            hist = self._hist(page)
            if hist is not None:
                hist.snapshot(0, 0, 320, 200)
        self._after_pixels = []

    def clear(self, page: int) -> None:
        self.pages[page][:] = bytes(64000)
        if self.record and self.live[page]:
            self.live[page] = False
            self._update_recording()
        h = self._hist(page)
        if h is not None:
            h.fill(0, 0, 319, 199, 0)

    def copy(self, x1, y1, x2, y2, w, h, src, dst) -> None:
        """copyRegion (clipped to the page)."""
        if x1 < 0:
            x2, w, x1 = x2 - x1, w + x1, 0
        if x2 < 0:
            x1, w, x2 = x1 - x2, w + x2, 0
        if y1 < 0:
            y2, h, y1 = y2 - y1, h + y1, 0
        if y2 < 0:
            y1, h, y2 = y1 - y2, h + y2, 0
        w = min(w, 320 - x1, 320 - x2)
        h = min(h, 200 - y1, 200 - y2)
        if w <= 0 or h <= 0:
            return
        self._note_copy(src, x1, y1, dst, x2, y2, w, h)
        s, d = self.pages[src], self.pages[dst]
        rows = [bytes(s[(y1 + r) * 320 + x1:(y1 + r) * 320 + x1 + w]) for r in range(h)]
        for r, row in enumerate(rows):
            o = (y2 + r) * 320 + x2
            d[o:o + w] = row
        self._flush_pixels()

    def fill(self, x1, y1, x2, y2, colour, page=None) -> None:
        p = self.pages[self.cur if page is None else page]
        x1, y1, x2, y2 = max(0, x1), max(0, y1), min(319, x2), min(199, y2)
        if x2 < x1:
            return
        row = bytes([colour]) * (x2 - x1 + 1)
        for y in range(y1, y2 + 1):
            p[y * 320 + x1:y * 320 + x2 + 1] = row
        h = self._hist(self.cur if page is None else page)
        if h is not None:
            h.fill(x1, y1, x2, y2, colour)

    def vline(self, x, colour, page=None):
        p = self.pages[self.cur if page is None else page]
        for y in range(200):
            p[y * 320 + x] = colour
        h = self._hist(self.cur if page is None else page)
        if h is not None:
            h.fill(x, 0, x, 199, colour)

    def hline(self, y, colour, page=None):
        p = self.pages[self.cur if page is None else page]
        p[y * 320:y * 320 + 320] = bytes([colour]) * 320
        h = self._hist(self.cur if page is None else page)
        if h is not None:
            h.fill(0, y, 319, y, colour)

    def shape(self, x8, y, w8, h, page=None) -> Shape:
        """encodeShape: from the current page's partner (page | 1), as Screen_EoB."""
        return self._cut((self.cur if page is None else page) | 1, x8, y, w8, h)

    def draw(self, page, shape, x, y, flip=False, clip=(0, 0, 320, 200)) -> None:
        """drawShape: colour 0 is see-through; clip = (x, y, w, h)."""
        if shape is None:
            return
        cx, cy, cw, ch = clip
        d = self.pages[page]
        w = shape.w
        for r in range(shape.h):
            yy = y + r
            if yy < cy or yy >= cy + ch:
                continue
            line = shape.pixels[r * w:(r + 1) * w]
            if flip:
                line = line[::-1]
            o = yy * 320
            for c, v in enumerate(line):
                if v:
                    xx = x + c
                    if cx <= xx < cx + cw:
                        d[o + xx] = v
        hist = self._hist(page)
        if hist is not None:                         # (as the original's pixels, see-through 0)
            hist.image(None, w, shape.h, shape.pixels, x, y, flip,
                       (max(0, cx), max(0, cy), min(320, cx + cw), min(200, cy + ch)),
                       bytes(1 if v else 0 for v in shape.pixels))

    def set_pixel(self, page, x, y, v):
        if 0 <= x < 320 and 0 <= y < 200:
            self.pages[page][y * 320 + x] = v


# --- Common effects ----------------------------------------------------------------------

def crossfade(s: SeqScreen, x1, y1, x2, y2, w, h, src, dst):
    """crossFadeRegion: the new picture appears pixel by pixel, in a
    shuffled order, a row's worth every 3 ms. (Our addition: with the
    enhanced graphics' replacement pictures on, page 0's enhanced picture
    fades from the old to the new instead: SeqScreen.blend.)"""
    wb = list(range(w))
    hb = list(range(h))
    for i in range(w):
        j = s.rng.randint(0, w - 1)
        wb[i], wb[j] = wb[j], wb[i]
    for i in range(h):
        j = s.rng.randint(0, h - 1)
        hb[i], hb[j] = hb[j], hb[i]
    sp, dp = s.pages[src], s.pages[dst]
    fading = None
    if s.record and dst == 0:
        before = (bytes(dp), s.ops(0) if s.recording else [("raw", 0, 0, 320, 200)])
        s._note_copy(src, x1, y1, dst, x2, y2, w, h)
        if s.recording:
            after = bytearray(dp)
            for r in range(h):
                after[(y2 + r) * 320 + x2:(y2 + r) * 320 + x2 + w] = sp[(y1 + r) * 320 + x1:(y1 + r) * 320 + x1 + w]
            fading = (before, (bytes(after), s.ops(0)))
    for i in range(h):
        ih = i
        for ii in range(w):
            sx, sy = x1 + wb[ii], y1 + hb[ih]
            dp[(y2 + hb[ih]) * 320 + x2 + wb[ii]] = sp[sy * 320 + sx]
            ih += 1
            if ih >= h:
                ih = 0
        if i % 10 == 9:
            if fading is not None:
                s.blend = fading + ((i + 1) / h,)
            yield 30
    s.blend = None
    if fading is None:
        s._note_copy(src, x1, y1, dst, x2, y2, w, h)     # (all of it there now: the picture, noted)
    yield 0


def whirl(s: SeqScreen):
    """whirlTransition: the picture is wiped by lines, eight passes."""
    for i in range(2):
        for ii in range(8):
            if ii & 1:
                for x in range(i + ii, 320, 8):
                    s.vline(x, FILL1, 0)
            else:
                for y in range(i + ii, 200, 8):
                    s.hline(y, FILL1, 0)
            yield 16


def box_morph(s: SeqScreen, tdx, tdy, tfx, tfy, tsx, tsy, tfw, tfh, ox1, oy1, ow, oh, fill=-1):
    """boxMorphTransition: a picture grows out of a box that moves into place."""
    ox2 = ox1 + ow
    oy2 = min(oy1 + oh, 21)
    if fill != -1:
        s.fill(0, 170, 319, 186, fill, 0)
        s.fill(0, 170, 319, 186, fill, 2)
    w = h = 1
    while True:
        s.copy(tsx << 3, tsy << 3, tdx << 3, tdy << 3, w << 3, h << 3, 2, 0)
        if ox1 < tdx:
            s.copy(312, 0, ox1 << 3, 0, 8, 176, 0, 0)
        if oy1 < tdy:
            s.copy(0, 192, 0, oy1 << 3, 320, 8, 0, 0)
        if tfx + tfw <= ox2:
            s.copy(312, 0, ox2 << 3, 0, 8, 176, 0, 0)
        if tfy + tfh <= oy2:
            s.copy(0, 192, 0, oy2 << 3, 320, 8, 0, 0)
        done = not (tdx != tfx or tdy != tfy or w != tfw or h != tfh or ox1 < tfx or oy1 < tfy
                    or tfx + tfw < ox2 or tfy + tfh < oy2)
        tdx += (tfx > tdx) - (tfx < tdx)
        tdy += (tfy > tdy) - (tfy < tdy)
        if w != tfw:
            w += 2
        w = min(w, tfw)
        if h != tfh:
            h += 2
        h = min(h, tfh)
        ox1 = min(ox1 + 1, tfx)
        oy1 = min(oy1 + 1, tfy)
        if tfx + tfw < ox2:
            ox2 -= 1
        if tfy + tfh < oy2:
            oy2 -= 1
        yield TICK
        if done:
            break


def _subtitle(s: SeqScreen, src_y, dst_y, h):
    """The English subtitles are pictures, from TEXT.CMP (page 6)."""
    s.copy(0, src_y, 0, dst_y, 320, h, 6, 0)


def _blur(s: SeqScreen, x1, y1, x2, y2, w, h, step):
    """copyBlurRegion: a sparser copy of a picture on page 3 (the orb and
    the city fading in)."""
    p = s.pages[3]
    src = y1 * 320 + x1
    if step == 1:
        while h > 0:
            dx = x2
            for i in range(0, w, 2):
                s.set_pixel(3, dx, y2, p[src + i]); dx += 1
                s.set_pixel(3, dx, y2, 0); dx += 1
            dx = x2
            y2 += 1
            src += 320
            for i in range(0, w, 2):
                s.set_pixel(3, dx, y2, 0); dx += 1
                s.set_pixel(3, dx, y2, p[src + i + 1]); dx += 1
            y2 += 1
            src += 320
            h -= 2
    elif step == 2:
        while h > 0:
            dx = x2
            for i in range(0, w, 2):
                s.set_pixel(3, dx, y2, p[src + i]); dx += 1
                s.set_pixel(3, dx, y2, 0); dx += 1
            dx = x2
            y2 += 1
            src += 320
            for i in range(w):
                s.set_pixel(3, dx, y2, 0); dx += 1
            y2 += 1
            src += 320
            h -= 2
    else:
        for i in range(h):
            dx = x2
            if i % 3 == 0:
                ii = 0
                while ii < w - 3:
                    s.set_pixel(3, dx, y2, p[src + ii]); dx += 1
                    s.set_pixel(3, dx, y2, 0); dx += 1
                    s.set_pixel(3, dx, y2, 0); dx += 1
                    ii += 3
                while ii < w:
                    s.set_pixel(3, dx, y2, 0); dx += 1
                    ii += 1
            else:
                for _ in range(w):
                    s.set_pixel(3, dx, y2, 0); dx += 1
            y2 += 1
            src += 320


# --- The intro -------------------------------------------------------------------------------

def intro(s: SeqScreen, credits: bool = True):
    """EoBIntroPlayer::start: the opening credits, the title, then the story."""
    if credits:
        yield from _opening_credits(s)
        audio.song("title")
        s.load_bitmap("TITLE-V.CMP", 5)
        s.copy_page(5, 2)
        yield from crossfade(s, 0, 0, 0, 0, 320, 200, 2, 0)
        yield 120 * TICK
    s.load_bitmap("TEXT.CMP", 5)
    s.copy_page(5, 6)
    if not credits:
        audio.song("story")
    for scene in (_tower, _orb, _waterdeep_entry, _king, _hands, _waterdeep_exit, _tunnel):
        yield from scene(s)
    yield from whirl(s)
    audio.stop()


def _opening_credits(s):
    audio.song("credits")
    s.load_bitmap(FILES_OPENING[4], 3)
    s.copy_page(3, 0)
    s.load_palette(FILES_OPENING[5])
    yield OPENING_DELAYS[0] * TICK
    for i in range(4):
        s.load_bitmap(FILES_OPENING[i], 3)
        s.copy_page(3, 4)
        yield from crossfade(s, 0, 50, 0, 50, 320, 102, 4, 0)
        yield OPENING_DELAYS[i + 1] * TICK
    yield 50 * TICK


def _tower(s):
    s.load_bitmap(FILES_TOWER[1], 3)
    s.cur = 2
    mage = s.shape(0, 0, 16, 56)
    s.copy_page(3, 4)
    s.clear(2)
    for i in range(0, 200, 64):
        s.copy(128, 104, 96, i, 128, 64, 4, 2)
    s.fill(0, 184, 319, 199, FILL1)
    s.cur = 0
    yield from whirl(s)
    s.load_palette(FILES_TOWER[0])
    s.cur = 2
    s.clear(2)
    for i in range(0, 200, 64):
        s.copy(128, 104, 0, i, 128, 64, 4, 2)
    s.cur = 0
    _subtitle(s, 0, 168, 32)
    for i in range(64):
        s.copy(0, 142 - i, 96, 0, 128, i + 1, 4, 0)
        s.copy(0, 0, 96, i + 1, 128, 167 - i, 2, 0)
        yield TICK
    for i in range(23):
        s.copy(0, 78 - i, 96, 0, 24, 65 + i, 4, 0)
        s.copy(104, 78 - i, 200, 0, 24, 65 + i, 4, 0)
        s.copy(24, 109, 120, i + 31, 80, 34, 4, 0)
        s.copy(152, 0, 120, 32, 80, i + 1, 4, 0)
        s.copy(0, 0, 96, 65 + i, 128, 103 - i, 2, 0)
        yield TICK
    for i in range(56):
        s.copy(0, 55, 96, i, 24, 54, 4, 0)
        s.copy(104, 55, 200, i, 24, 54, 4, 0)
        s.copy(0, 109, 96, 54 + i, 128, 34, 4, 0)
        if i < 32:
            s.fill(128, 0, 255, i + 1, FILL1, 2)
            s.copy(152, 0, 120, 32, 80, i + 25, 4, 0)
        else:
            s.fill(128, 0, 255, i + 1, FILL1, 2)
            s.copy(152, i + 1, 120, 32 + i + 1, 80, 23, 4, 0)
            s.copy(152, 0, 152, 32, 80, i + 1, 4, 2)
        s.draw(2, mage, 128, i - 55)
        s.copy(128, 0, 96, 0, 128, i + 1, 2, 0)
        s.copy(0, 0, 96, i + 88, 128, 80 - i, 2, 0)
        yield TICK
    s.fill(0, 168, 319, 199, FILL1)
    _subtitle(s, 32, 168, 32)
    yield 65 * TICK


def _orb(s):
    s.load_bitmap(FILES_ORB[0], 3)
    s.cur = 2
    shapes = [None] * 5
    shapes[4] = s.shape(0, 0, 20, 136)
    s.load_bitmap(FILES_ORB[1], 3)
    shapes[3] = s.shape(16, 0, 16, 104)
    s.fill(0, 0, 127, 103, FILL1, 3)          # (fillRect on the current page's partner? no:)
    s.fill(0, 0, 127, 103, FILL1)
    for i in range(1, 4):
        _blur(s, 128, 0, 0, 0, 128, 104, i)
        shapes[3 - i] = s.shape(0, 0, 16, 104)
    s.fill(0, 0, 159, 135, FILL1)
    s.cur = 0
    s.copy_page(3, 4)
    s.clear(0)
    audio.play(6)
    for i in range(-1, 4):
        if i >= 0:
            s.draw(2, shapes[i], 16, 16)
        s.draw(2, shapes[4], 0, 0)
        s.copy(0, 0, 80, 24, 160, 136, 2, 0)
        yield 3 * TICK
    _subtitle(s, 64, 168, 16)
    yield 40 * TICK
    audio.play(6)
    for i in range(3, -2, -1):
        s.fill(16, 16, 143, 119, FILL1, 2)
        if i >= 0:
            s.draw(2, shapes[i], 16, 16)
        s.draw(2, shapes[4], 0, 0)
        s.copy(0, 0, 80, 24, 160, 136, 2, 0)
        yield 3 * TICK
    yield 40 * TICK


def _waterdeep_entry(s):
    s.load_palette(FILES_WD_ENTRY[0])
    s.load_bitmap(FILES_WD_ENTRY[1], 3)
    s.cur = 2
    sh = {43: s.shape(0, 0, 20, 136)}
    for i in range(1, 4):
        _blur(s, 0, 0, 0, 0, 160, 136, i)
        sh[43 - i] = s.shape(0, 0, 20, 136)
    s.cur = 0
    s.copy_page(3, 4)
    s.fill(0, 168, 319, 199, FILL1, 0)
    audio.play(6)
    for i in range(4):
        s.draw(0, sh[40 + i], 80, 24)
        yield 3 * TICK
    _subtitle(s, 80, 168, 16)
    yield 50 * TICK
    s.cur = 2
    sh[45] = s.shape(20, 0, 20, 136)
    s.load_bitmap(FILES_WD_ENTRY[2], 3)
    sh[46] = s.shape(0, 0, 20, 136)
    sh[47] = s.shape(20, 0, 20, 136)
    s.load_bitmap(FILES_WD_ENTRY[3], 3)
    for i in range(31):
        sh[i] = s.shape(WD_ENCODE_X[i], 136 + (WD_ENCODE_Y[i] << 3), WD_ENCODE_WH[i], WD_ENCODE_WH[i] << 3)
    for i in range(3):
        sh[50 + i] = s.shape(5 * i, 152, 5, 32)
    s.copy_page(3, 4)
    for i in range(3):
        s.fill(0, 0, 159, 135, FILL1, 2)
        s.draw(2, sh[45 + i], 0, 0)
        s.copy(0, 0, 80, 24, 160, 136, 2, 0)
        yield 3 * TICK
    s.copy(0, 0, 80, 24, 160, 136, 4, 0)
    yield 4 * TICK
    s.copy(160, 0, 80, 24, 160, 136, 4, 0)
    s.fill(0, 168, 319, 199, FILL1, 0)
    yield 4 * TICK
    s.copy(0, 184, 40, 184, 232, 16, 4, 0)
    cx, cy = 264, 11
    for i in range(70):
        s.copy(cx - 2, cy - 2, 0, 0, 48, 36, 4, 4)
        s.draw(4, sh[51 if (i & 3) == 3 else 50 + (i & 3)], cx, cy)
        s.copy(cx - 2, cy - 2, cx - 82, cy + 22, 48, 36, 4, 0)
        s.copy(0, 0, cx - 2, cy - 2, 48, 36, 4, 4)
        cx -= 1
        cy += 1
        for _ in range(5):
            k = s.rng.randint(0, 255) % 31
            s.draw(0, sh[k], WD_DS_X[k] - 80, WD_DS_Y[k] + 24)
        if not s.rng.randint(0, 255) & 7:
            audio.play(5 if s.rng.getrandbits(1) else 14)
        yield 3 * TICK


def _king(s):
    s.load_bitmap(FILES_KING[0], 3)
    s.copy_page(3, 4)
    x, y, w, h = 15, 14, 1, 1
    for _ in range(10):
        s.copy(x << 3, y << 3, x << 3, y << 3, w << 3, h << 3, 4, 0)
        if x > 6:
            x -= 1
        if y > 0:
            y -= 2
        w += 3
        if x + w > 34:
            w = 34 - x
        h += 3
        if y + h > 23:
            h = 23 - y
        yield TICK
    yield 25 * TICK
    adv_x = (0, 6, 12, 19)
    adv_w = (6, 6, 7, 6)
    mod_y = (-4, -8, -2, -2, 1, 0, 0, 0)
    s.load_bitmap(FILES_KING[1], 3)
    s.cur = 2
    shapes, dy, step = [], [], []
    for i in range(4):
        shapes.append(s.shape(adv_x[i], 0, adv_w[i], 98))
        dy.append(180 + ((s.rng.randint(0, 255) & 3) << 3))
        step.append((i * 5) & 3)
    s.copy_page(0, 4)
    running = True
    while running:
        running = False
        for i in range(4):
            if dy[i] <= 82:
                continue
            step[i] = (step[i] + 1) & 7
            dy[i] += mod_y[step[i]]
            if dy[i] < 82:
                dy[i] = 82
            if dy[i] < 180:
                s.copy((adv_x[i] + 8) << 3, dy[i] - 2, 0, dy[i] - 2, adv_w[i] << 3, 182 - dy[i], 4, 4)
                s.draw(4, shapes[i], 0, dy[i])
                s.copy(0, dy[i] - 2, (adv_x[i] + 8) << 3, dy[i] - 2, adv_w[i] << 3, 182 - dy[i], 4, 0)
            running = True
        if not s.rng.randint(0, 255) & 3:
            audio.play(7)
        yield 2 * TICK
    _subtitle(s, 96, 160, 32)
    yield 70 * TICK


def _hands(s):
    s.cur = 2
    s.clear(0)
    sh = {0: s.shape(0, 140, 21, 60), 1: s.shape(21, 140, 12, 60)}
    s.load_bitmap(FILES_HANDS[0], 5)
    s.fill(0, 160, 319, 199, FILL1, 0)
    s.fill(0, 0, 191, 63, FILL2, 2)
    s.draw(2, sh[0], 0, 4)
    s.draw(2, sh[1], 151, 4)
    yield from box_morph(s, 25, 8, 18, 4, 3, 0, 21, 8, 6, 0, 28, 23)
    _subtitle(s, 128, 176, 16)
    yield 15 * TICK
    audio.play(11)
    for i in range(-22, 21, 4):
        s.fill(0, 0, 167, 63, FILL2)
        s.draw(2, sh[0], i, 4)
        s.draw(2, sh[1], 105 - i, 4)
        s.copy(0, 0, 144, 32, 168, 64, 2, 0)
        yield TICK
    audio.play(10)
    yield 15 * TICK
    s.cur = 4
    sh[5] = s.shape(17, 0, 11, 120)
    sh[6] = s.shape(28, 112, 1, 31)
    sh[7] = s.shape(9, 138, 14, 54)
    s.cur = 2
    s.fill(0, 0, 135, 63, FILL2)
    s.draw(2, sh[5], 32, -80)
    s.draw(2, sh[6], 40, -16)
    yield from box_morph(s, 18, 16, 10, 12, 0, 0, 17, 8, 17, 3, 25, 10)
    yield 15 * TICK
    for i in range(-80, 1, 4):
        s.fill(0, 0, 135, 63, FILL2)
        s.draw(2, sh[5], 32, i)
        s.draw(2, sh[6], 40, i + 64)
        s.copy(0, 0, 80, 96, 136, 64, 2, 0)
        yield TICK
    audio.play(12)
    yield 5 * TICK
    for i in range(0, -54, -4):
        s.fill(0, 0, 135, 63, FILL2)
        s.draw(2, sh[7], 12, 64 + i)
        s.draw(2, sh[5], 32, i)
        s.copy(0, 0, 80, 96, 136, 64, 2, 0)
        yield TICK
    yield 15 * TICK
    s.cur = 4
    sh[10] = s.shape(0, 0, 17, 136)
    sh[11] = s.shape(0, 136, 9, 48)
    s.cur = 2
    s.fill(0, 0, 143, 95, FILL2)
    s.draw(2, sh[10], -56, -56)
    s.draw(2, sh[11], 52, 49)
    yield from box_morph(s, 9, 6, 0, 0, 0, 0, 18, 12, 8, 11, 21, 10)
    yield 15 * TICK
    audio.play(11)
    for i in range(-56, -7, 4):
        s.fill(0, 0, 143, 95, FILL2)
        s.draw(2, sh[10], i, i)
        s.draw(2, sh[11], 55 if i == -8 else 52, 52 if i == -8 else 49)
        s.copy(0, 0, 0, 0, 144, 96, 2, 0)
        yield TICK
    audio.play(10)
    yield 30 * TICK
    s.cur = 4
    sh[15] = s.shape(28, 0, 11, 40)
    sh[16] = s.shape(28, 40, 10, 72)
    s.cur = 2
    s.fill(0, 0, 87, 112, FILL2)
    s.draw(2, sh[16], 0, 90)
    yield from box_morph(s, 20, 13, 15, 6, 0, 0, 11, 14, 0, 0, 24, 16)
    yield 15 * TICK
    dy = 90
    for i in range(-40, 1, 4):
        s.fill(0, 0, 87, 112, FILL2)
        s.draw(2, sh[16], 0, dy)
        s.copy(0, 0, 120, 48, 88, 112, 2, 0)
        yield TICK
        dy -= 5
    audio.play(13)
    for i in range(-40, 1, 4):
        s.fill(0, 0, 87, 39, FILL2)
        s.draw(2, sh[15], 0, i)
        s.copy(0, 0, 120, 48, 88, 112, 2, 0)
        yield TICK
    yield 48 * TICK


def _waterdeep_exit(s):
    s.load_bitmap(FILES_WD_EXIT[0], 3)
    s.cur = 2
    sh = {}
    for i in range(31):
        sh[i] = s.shape(WD_ENCODE_X[i], 136 + (WD_ENCODE_Y[i] << 3), WD_ENCODE_WH[i], WD_ENCODE_WH[i] << 3)
    for i in range(3):
        sh[40 + i] = s.shape(5 * i + 15, 152, 5, 32)
    sh[50] = s.shape(31, 136, 5, 32)
    s.copy_page(3, 4)
    s.copy(0, 0, 0, 136, 48, 36, 4, 4)
    s.fill(0, 168, 319, 199, FILL1, 0)
    s.copy(160, 0, 80, 24, 160, 136, 4, 0)
    cx, cy = 140, 128
    for i in range(70):
        fx = max(cx - 2, 160)
        fy = min(cy - 2, 98)
        s.copy(fx, fy, 0, 0, 48, 36, 4, 4)
        s.draw(4, sh[41 if (i & 3) == 3 else 40 + (i & 3)], cx, cy)
        s.draw(4, sh[50], 160, 104)
        s.copy(fx, fy, fx - 80, fy + 24, 48, 36, 4, 0)
        s.copy(0, 0, fx, fy, 48, 36, 4, 4)
        cx += 1
        cy -= 1
        for _ in range(5):
            k = s.rng.randint(0, 255) % 31
            s.draw(0, sh[k], WD_DS_X[k] - 80, WD_DS_Y[k] + 24)
        if not s.rng.randint(0, 255) & 7:
            audio.play(5 if s.rng.getrandbits(1) else 14)
        yield 3 * TICK
    s.cur = 0
    s.fill(0, 168, 319, 199, FILL1, 0)
    s.copy(0, 136, 0, 0, 48, 36, 0, 4)
    s.load_bitmap(FILES_WD_EXIT[2], 5)
    s.copy_page(5, 2)
    yield from whirl(s)
    s.load_palette(FILES_WD_EXIT[1])
    yield 6 * TICK
    _subtitle(s, 144, 184, 16)
    cx, cy, dy = 0, 136, 0
    for i in range(19):
        s.copy(cx, cy, 80, dy + 16, 160, 8, 2, 0)
        cy += 8
        dy += 8
        if i == 6:
            cx, cy = 160, 0
        yield TICK
    audio.song("waterdeep")
    yield 60 * TICK
    for i in range(56):
        s.copy(0, 136 + i, 80, 16, 160, 56 - i, 2, 0)
        s.copy(160, 0, 80, 72 - i, 160, 96 + i, 2, 0)
        yield TICK
    for i in range(1, 48):
        s.copy(160, i, 80, 16, 160, 152, 2, 0)
        yield TICK
    s.load_bitmap(FILES_WD_EXIT[3], 5)
    s.copy_page(5, 2)
    yield 30 * TICK
    s.cur = 0
    s.fill(0, 16, 319, 31, FILL1)
    s.fill(0, 136, 319, 199, FILL1)
    s.copy(0, 0, 80, 32, 160, 120, 2, 0)
    s.load_palette(FILES_WD_EXIT[4])
    yield 50 * TICK


def _tunnel(s):
    s.cur = 4
    sh2 = s.shape(20, 0, 20, 120)
    sh1 = s.shape(0, 0, 20, 120)
    s.draw(4, sh2, 160, 0, flip=True)
    s.draw(4, sh1, 0, 0, flip=True)
    for _ in range(3):
        s.copy(0, 0, 80, 32, 160, 120, 4, 0)
        audio.play(7)
        yield 8 * TICK
        s.copy(0, 0, 80, 32, 160, 120, 2, 0)
        audio.play(7)
        yield 8 * TICK
    _subtitle(s, 160, 184, 16)
    yield 18 * TICK
    s.copy(160, 0, 80, 32, 160, 120, 2, 0)
    yield 5 * TICK
    s.copy(0, 122, 80, 32, 160, 60, 2, 0)
    s.copy(160, 122, 80, 92, 160, 60, 2, 0)
    yield 5 * TICK
    s.copy(160, 0, 80, 32, 160, 120, 4, 0)
    for i in range(6):
        s.copy(i * 48, 185, 56, (i << 3) + 24, 48, 8, 2, 2)
    yield 5 * TICK
    s.copy(0, 0, 80, 32, 160, 120, 2, 0)
    s.load_bitmap(FILES_TUNNEL[0], 3)
    s.copy_page(3, 4)
    yield 40 * TICK
    s.copy(264, 0, 136, 56, 48, 48, 4, 0)
    audio.play(8)
    s.copy(0, 0, 0, 0, 320, 184, 0, 2)
    yield 16 * TICK
    audio.play(4)
    for i in range(30):
        if i == 0:
            s.fill(0, 168, 319, 199, FILL1, 0)
        s.copy(80, 25 + (s.rng.randint(0, 255) & 7), 80, 24, 160, 144, 2, 0)
        yield TICK
    audio.play(9)
    for i in range(6):
        s.copy(TVL_X1[i] << 3, TVL_Y1[i], TVL_X2[i] << 3, TVL_Y2[i], TVL_W[i] << 3, TVL_H[i], 4, 2)
        for _ in range(4):
            yield TICK
            s.copy(80, 25 + (s.rng.randint(0, 255) & 7), 80, 24, 160, 144, 2, 0)
    s.copy(0, 0, 0, 0, 320, 168, 2, 0)
    yield 40 * TICK
    s.load_bitmap(FILES_TUNNEL[1], 3)
    s.copy_page(3, 4)
    audio.play(6)
    s.copy(0, 0, 80, 32, 160, 120, 4, 0)
    yield 2 * TICK
    s.copy(160, 0, 80, 32, 160, 120, 4, 0)
    yield 2 * TICK
    s.copy(0, 120, 80, 30, 160, 64, 4, 0)
    s.copy(160, 120, 80, 94, 160, 64, 4, 0)
    _subtitle(s, 176, 184, 16)
    s.cur = 0
    yield 50 * TICK


# --- In the game: Xanathar's death and the portal ------------------------------------------------

def xanathar_death(s: SeqScreen):
    """seq_xdeath: the view (page 0, 176x120) shows Xanathar exploding."""
    s.load_bitmap("XDEATH2.CPS", 3)
    s.cur = 2
    shapes1 = [s.shape(i // 2 * 14, i // 2 * 88, 14, 88) for i in range(4)]
    s.load_bitmap("XDEATH3.CPS", 3)
    shape2 = s.shape(22, 0, 16, 95)
    s.load_bitmap("XDEATH1.CPS", 3)
    s.copy_page(3, 2)
    s.cur = 0
    for i in range(10):
        if i == 2:
            audio.play(72)
        elif i in (4, 6):
            audio.play(54)
        else:
            audio.play(34)
        if i < 6:
            s.copy((i % 3) * 104, i // 3 * 88, 32, 10, 104, 88, 2, 0)
        else:
            audio.play(42)
            s.draw(0, shapes1[i - 6], 32, 10)
        yield 4 * TICK
    s.copy(0, 0, 0, 0, 176, 120, 0, 5)
    for i in range(19):
        audio.play(119)
        s.copy(0, 0, 0, 0, 176, 120, 5, 2)
        s.draw(2, shape2, 24, i * 5 - 90 + 8, clip=(0, 8, 176, 120))
        s.copy(0, 0, 0, 0, 176, 120, 2, 0)
        yield 2 * TICK
    audio.play(5)
    yield 60 * TICK


def portal(s: SeqScreen):
    """seq_portal: the portal on level 11 lights up and opens."""
    s.load_bitmap("PORTALA.CPS", 3)
    s.cur = 2
    shapes = [None] * 16
    for i in range(5):
        shapes[1 + i] = s.shape(i * 3, 0, 3, 75)
        shapes[6 + i] = s.shape(i * 3, 80, 3, 75)
        shapes[11 + i] = s.shape(15, i * 18, 15, 18)
    shapes[0] = s.shape(30, 0, 8, 77)
    s.load_bitmap("PORTALB.CPS", 2)
    s.copy(24, 0, 24, 0, 144, 104, 2, 5)
    s.copy(24, 0, 24, 0, 144, 104, 0, 2)
    s.draw(2, shapes[11], 28, 9)
    s.draw(2, shapes[1], 34, 28)
    s.draw(2, shapes[6], 120, 28)
    s.draw(2, shapes[0], 56, 27)
    audio.play(33)
    audio.play(19)
    yield from crossfade(s, 24, 0, 24, 0, 144, 104, 2, 0)
    yield 30 * TICK
    s.copy(24, 0, 24, 0, 144, 104, 5, 2)
    pos = 0
    while PORTAL_SEQ[pos] != 0xFF:
        k = PORTAL_SEQ[pos]
        pos += 1
        s.draw(0, shapes[11 + k], 28, 9)
        s.draw(0, shapes[1 + k], 34, 28)
        s.draw(0, shapes[6 + k], 120, 28)
        if k == 1 and pos >= 3 and PORTAL_SEQ[pos - 3] == 0:
            audio.play(24)
            audio.play(86)
        k = PORTAL_SEQ[pos]
        pos += 1
        if k == 0:
            s.draw(0, shapes[0], 56, 27)
        else:
            k -= 1
            s.copy((k % 5) << 6, k // 5 * 77, 56, 27, 64, 77, 2, 0)
        if k == 1:
            audio.play(31)
        elif k == 3 and PORTAL_SEQ[pos - 2] == 3:
            audio.play(90)
        yield 2 * TICK


def finale_text(game) -> str:
    """The ending (seq_playFinale): TEXT.DAT text 51, and with all twelve
    Beholder bonuses found, the names and the password."""
    import actions
    text = actions.parchment_text(game, 51) or ""
    if (game.flags[17] & 0x1FFE) == 0x1FFE:
        text += S_BONUS[0]
        for c in game.party[:6]:
            text += S_BONUS[1]
            if c.flags & 1:
                text += c.name
        password = 0
        for c in game.party[:4]:
            if c.flags & 1:
                password += sum(ord(ch) * ord(ch) for ch in c.name)
        text += S_BONUS[2].format(password)
    return text


# --- Running sequences ----------------------------------------------------------------------------

class Skipper:
    """(trilogy build, E8) The original's skip flag, for sequences in parts
    (EOB2's finale): a key sets it (play_fullscreen), the sequence asks it
    (call it) and clears it between parts (reset - resetSkipFlag)."""

    def __init__(self):
        self.pressed = False

    def __call__(self) -> bool:
        return self.pressed

    def press(self) -> None:
        self.pressed = True

    def reset(self) -> None:
        self.pressed = False


def play_fullscreen(screen, clock, seq: SeqScreen, gen, scale: int = 3, skippable: bool = True, skipper=None):
    """Run a sequence in the window. Returns False if the window was closed.
    (trilogy build) With a `skipper`, a key only sets it: the sequence
    itself decides what a key skips, and runs to its end."""
    import pygame
    from renderer import BG, _Indexed, image_to_surface
    pygame.mouse.set_visible(False)
    presenter = None
    if seq.record:                             # (our addition: redrawn with the replacement pictures)
        from renderer import ScreenPresenter
        presenter = ScreenPresenter(screen, scale)

    def redrawn(ops) -> bool:
        """Any replacement picture on the screen now? (else the quick way)"""
        pack = presenter.compositor.pack
        return any(op[0] == "image" and any(pack.find(k) for k in op[1] if isinstance(k, str)) for op in ops)

    def show():
        if presenter is not None and seq.blend is not None:
            (f1, o1), (f2, o2), t = seq.blend
            if redrawn(o1) or redrawn(o2):
                presenter.show_mix(presenter.picture(f1, seq.palette, o1),
                                   presenter.picture(f2, seq.palette, o2), t)
                return
        if presenter is not None:
            ops = seq.ops(0) if seq.recording else []
            if redrawn(ops):
                presenter.show(seq.pages[0], seq.palette, ops)
                return
            surf = image_to_surface(_Indexed(bytes(seq.pages[0]), seq.palette))
            presenter.screen.blit(pygame.transform.scale(surf, presenter.screen.get_size()), (0, 0))
            pygame.display.flip()
            return
        surf = image_to_surface(_Indexed(bytes(seq.pages[0]), seq.palette))
        screen.fill(BG)
        screen.blit(pygame.transform.scale(surf, (320 * scale, 200 * scale)), (0, 0))
        pygame.display.flip()

    from controllers import MenuPad
    pad = MenuPad()                            # (our addition) a controller's button skips too
    try:
        for wait in gen:
            show()
            left = wait
            while True:
                for event in pygame.event.get():
                    if event.type == pygame.QUIT:
                        return False
                    if skippable and event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                        if skipper is not None:
                            skipper.press()
                            continue
                        audio.stop()
                        return True
                    pad.handle(event)
                audio.update()
                dt = clock.tick(60)
                if pad.keys(dt) and skippable:
                    if skipper is not None:
                        skipper.press()
                        continue
                    audio.stop()
                    return True
                left -= dt
                if left <= 0:
                    break
        return True
    finally:
        pygame.mouse.set_visible(True)
        if presenter is not None:
            presenter.close()
        seq.close()


class CutsceneView:
    """What the renderer draws: the sequence's page 0 over the 3D view."""

    def __init__(self, cutscene):
        self.cutscene = cutscene
        self.version = 0

    def draw(self, buf, hud):
        import drawlist
        page = self.cutscene.seq.pages[0]
        x1, y1, w, h = self.cutscene.region
        drawlist.raw(x1, y1, w, h)
        for y in range(y1, y1 + h):
            buf[y * 320 + x1:y * 320 + x1 + w] = page[y * 320 + x1:y * 320 + x1 + w]


class CutsceneDialog:
    """A sequence over the view while the game waits (it takes game.camp's
    place, like the camp menus). `then` is called when it's over."""

    def __init__(self, seq: SeqScreen, gen, region=(0, 0, 176, 120), then=None):
        self.seq, self._gen, self.region, self.then = seq, gen, region, then
        self.view = CutsceneView(self)
        self.done = False
        self.frame_clock = 0
        self.quit_game = False
        self.load_slot = None
        self.to_main_menu = False
        self.left = 0
        self._next()

    def _next(self):
        try:
            self.left += next(self._gen)
            self.view.version += 1
        except StopIteration:
            self.done = True

    def send(self, ev) -> None:
        pass                                  # (no skipping during the game)

    def tick(self, dt: int) -> None:
        self.frame_clock += dt
        self.left -= dt
        while not self.done and self.left <= 0:
            self._next()

    def draw(self, buf, hud) -> None:
        self.view.draw(buf, hud)


def view_screen(game) -> SeqScreen:
    """A SeqScreen whose page 0 holds the 3D view as it is now."""
    from scene import VIEW_H, VIEW_W, SceneBuilder
    seq = SeqScreen(game.data_dir, game.rng)
    seq.palette = list(game.gfx.palette) if game.gfx else seq.palette
    if game.gfx is not None:
        view = SceneBuilder(game.level, game.gfx, game.item_gfx, game).render(
            game.player.x, game.player.y, game.player.facing)
        for r in range(VIEW_H):
            seq.pages[0][r * 320:r * 320 + VIEW_W] = view[r * VIEW_W:(r + 1) * VIEW_W]
    return seq


# --- The Amiga version's ending: the council (our addition: the trilogy build) ---------------

COUNCIL_FILES = ("COUNCILA.CPS", "COUNCILB.CPS", "TEXT2.CPS")


def council_available(data_dir) -> bool:
    """The council's pictures are in the game folder's amiga folder (written
    by tools/adf_extract.py from the Amiga disks) and decode."""
    from assets import read_amiga_file
    from formats import decode_amiga_cps
    if not data_dir:
        return False
    try:
        return all(decode_amiga_cps(read_amiga_file(data_dir, n) or b"") for n in COUNCIL_FILES)
    except (ValueError, OSError):
        return False


# The animation tables (devtools/create_kyradat/resources/eob1_amiga.h). Each
# council entry is 13 bytes: two copies (x/8, y, w/8, h, dest x/8, dest y), a counter.
COUNCIL_ANIM1 = (
    0x21, 0x58, 0x03, 0x10, 0x07, 0x60, 0x24, 0x58, 0x03, 0x10, 0x07, 0x60, 0x00, 0x0b, 0x68, 0x02,
    0x08, 0x0b, 0x60, 0x0d, 0x68, 0x02, 0x08, 0x0b, 0x60, 0x00, 0x0f, 0x68, 0x01, 0x08, 0x0f, 0x48,
    0x10, 0x68, 0x01, 0x08, 0x0f, 0x48, 0x00, 0x07, 0x68, 0x02, 0x08, 0x21, 0x58, 0x09, 0x68, 0x02,
    0x08, 0x21, 0x58, 0x00, 0x00, 0x70, 0x03, 0x10, 0x25, 0x60, 0x00, 0x80, 0x03, 0x10, 0x25, 0x60,
    0x00, 0x21, 0x48, 0x03, 0x10, 0x19, 0x50, 0x24, 0x48, 0x03, 0x10, 0x19, 0x50, 0x00)
COUNCIL_ANIM2 = (
    0x0f, 0x98, 0x03, 0x18, 0x00, 0x40, 0x0c, 0x98, 0x03, 0x18, 0x00, 0x40, 0x00, 0x06, 0x70, 0x03,
    0x20, 0x07, 0x38, 0x03, 0x70, 0x03, 0x20, 0x07, 0x38, 0x00, 0x03, 0x90, 0x03, 0x20, 0x0d, 0x38,
    0x00, 0x90, 0x03, 0x20, 0x0d, 0x38, 0x00, 0x09, 0x98, 0x03, 0x18, 0x19, 0x38, 0x06, 0x98, 0x03,
    0x18, 0x19, 0x38, 0x00, 0x15, 0x98, 0x03, 0x18, 0x1f, 0x40, 0x12, 0x98, 0x03, 0x18, 0x1f, 0x40,
    0x00, 0x1b, 0x98, 0x03, 0x18, 0x25, 0x38, 0x18, 0x98, 0x03, 0x18, 0x25, 0x38, 0x00)
COUNCIL_ANIM3 = (0x1f, 0x68, 0x07, 0x30, 0x11, 0x40, 0x18, 0x68, 0x07, 0x30, 0x11, 0x40)
COUNCIL_ANIM4 = (0x00, 0xb0, 0x05, 0x10, 0x00, 0x78, 0x09, 0x70, 0x04, 0x28, 0x0c, 0x68,
                 0x11, 0x68, 0x07, 0x30, 0x11, 0x60, 0x00, 0xb0, 0x05, 0x10, 0x1e, 0x78)
COUNCIL_EYES = (0x01, 0x00, 0x0f, 0x01, 0x00, 0x0f, 0x02, 0x03, 0x04, 0x0f, 0x01, 0x04, 0x0f, 0x01,
                0x04, 0x0f, 0x01, 0x04, 0x0f, 0x03, 0x02, 0x00, 0x0f, 0x02, 0x03, 0x04, 0x28, 0xff)
COUNCIL_HANDS = (-3, 0x4c, 0x18, 0x47, 0x36, 0x41, 0x4c, 0x39, 0x59, 0x32, 0xdb, 0x55,
                 0xc2, 0x49, 0xa9, 0x3c, 0x90, 0x30, 0x57, 0x35, 0x59, 0x34, 0x5b, 0x33)
COUNCIL_TEXT_DURATION = (
    0x04, 0x02, 0x05, 0x02, 0x0b, 0x02, 0x04, 0x02, 0x08, 0x7f, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x04, 0x02, 0x05, 0x02, 0x06, 0x02, 0x08, 0x7f, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x7f, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x02, 0x02, 0x05, 0x7e, 0x05, 0x02, 0x03, 0x02, 0x03, 0x7e, 0x7f, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x07, 0x02, 0x04, 0x02, 0x05, 0x02, 0x07, 0x02, 0x02, 0x02, 0x06, 0x02,
    0x04, 0x00, 0x00, 0x00, 0x00, 0x00, 0x7f, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x02, 0x02, 0x08, 0x02, 0x04, 0x02, 0x03, 0x02, 0x0a, 0x7f,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x7f, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x05, 0x02, 0x04, 0x02, 0x05, 0x02, 0x02, 0x05,
    0x02, 0x03, 0x02, 0x03, 0x02, 0x04, 0x02, 0x0a, 0x7f)
COUNCIL_TEXT_MODE = (1, 1, 0, 1, 1, 0)          # (entry: which lines move the speaker's lips)
COUNCIL_MOUTH = (0x03, 0x68, 0x05, 0x68)        # (playDialogue: the mouth's two pictures, x/8, y)
COUNCIL_FILL = 31                               # (the Amiga palette's colour behind the text)
FADE_FRAME_MS = 30
BLACK_PALETTE = [(0, 0, 0)] * 256


def fade(s: SeqScreen, target, delay: int):
    """Screen::fadePalette: from the shown palette to `target`, lasting
    delay/60 of a second (getFadeParams); here in steps of about 30 ms."""
    total = delay * 1000 // 60
    steps = max(1, round(total / FADE_FRAME_MS))
    start = list(s.palette) + [(0, 0, 0)] * (256 - len(s.palette))
    target = list(target) + [(0, 0, 0)] * (256 - len(target))
    for i in range(1, steps + 1):
        t = i / steps
        s.palette = [tuple(round(a + (b - a) * t) for a, b in zip(c0, c1)) for c0, c1 in zip(start, target)]
        yield total * i // steps - total * (i - 1) // steps


class _Council:
    """EoBAmigaFinalePlayer (ScummVM sequences_eob.cpp): the Amiga version's
    ending, after Piergeiron's letter - the council of Waterdeep receives the
    beholder's eye, inspects it, and congratulates the party."""

    def __init__(self, s: SeqScreen):
        self.s = s
        self.anim1 = bytearray(COUNCIL_ANIM1)       # (the counters at [12] change: own copies)
        self.anim2 = bytearray(COUNCIL_ANIM2)
        self.cur_frame = 0                          # (_animCurFrame)
        self.text = []

    def _blit(self, crds, src=4, dst=0):
        self.s.copy(crds[0] << 3, crds[1], crds[4] << 3, crds[5], crds[2] << 3, crds[3], src, dst)

    def _phase(self, name):
        self.s.council_phase = name

    # -- start --
    def start(self):
        s = self.s
        self._phase("start")
        s.palette = list(BLACK_PALETTE)              # (after the letter's fade to black)
        s.clear(0)
        s.clear(2)
        s.load_amiga_bitmap("TEXT2.CPS", 3)        # (loadShapeSetBitmap("TEXT2", 5, 3); pages 2/3 pair)
        self.text = [s.shape_of(3, 0, i << 4, 40, 15) for i in range(10)]
        s.clear(2)
        s.clear(3)
        s.load_amiga_bitmap("COUNCILA.CPS", 4)
        s.load_amiga_bitmap("COUNCILB.CPS", 6)
        yield 80 * TICK                            # (delayUntil(tick): the original's loading time)
        audio.song("finale")                       # (snd_playSong(0))
        yield from self.entry()
        yield from self.delivery()
        yield from self.inspection()
        yield from self.surprise()
        yield from self.congratulation()

    def entry(self):
        s, rng = self.s, self.s.rng
        self._phase("entry")
        s.palette = list(s.base_palette)           # (setScreenPalette(getPalette(0)))
        s.copy(0, 0, 0, 0, 320, 72, 4, 2)
        s.copy(0, 0, 0, 80, 320, 72, 2, 2)
        for i in range(1, 21):
            s.copy((20 - i) << 3, 80, (20 - i) << 3, 48, i << 4, 72, 2, 0)
            yield 2 * TICK
        for _ in range(15):
            self.animate1(2, -1)
            yield 4 * TICK
        for i in range(65):
            self.animate1(rng.randint(1, 3), -1)
            yield 4 * TICK
            if i in (45, 47):
                self.animate1(99, -1)
                yield 0
            if i % 16 == 0:
                yield from self.dialogue(i >> 4, COUNCIL_TEXT_MODE[i >> 4])

    def delivery(self):
        s = self.s
        self._phase("delivery")
        eye = s.shape_of(4, 0, 72, 3, 32)
        for y in (152, 139, 131, 129, 127):
            s.copy(120, 30, 120, 110, 56, 42, 2, 2)
            s.draw(2, eye, 153, y)
            s.copy(120, 110, 120, 78, 56, 42, 2, 0)
            self.animate1(2, -1)
            yield 4 * TICK
        for i in range(6):
            s.copy(120, 30, 120, 110, 64, 42, 2, 2)
            s.copy((i * 5 + 3) << 3, 72, 144, 120, 48, 32, 4, 2)
            s.copy(120, 110, 120, 78, 64, 42, 2, 0)
            self.animate1(2, -1)
            yield 4 * TICK
        for _ in range(5):
            self.animate2(5, 2)
            self.animate1(2, -1)
            yield 4 * TICK

    def inspection(self):
        s = self.s
        self._phase("inspection")
        s.fill(0, 170, 319, 186, COUNCIL_FILL, 0)
        s.clear(2)
        face = s.shape_of(6, 0, 0, 8, 40)
        s.draw(2, face, 96, 24)
        s.draw(2, face, 160, 24, flip=True)
        s.fill(0, 48, 9, 120, COUNCIL_FILL, 0)
        s.fill(312, 48, 319, 120, COUNCIL_FILL, 0)
        yield from box_morph(s, 18, 6, 12, 3, 12, 3, 16, 5, 1, 5, 39, 10, COUNCIL_FILL)
        eyes = [s.shape_of(6, (i << 2) + 8, 0, 4, 24) for i in range(5)]
        yield 10 * TICK
        for i in range(2, 81):
            s.copy(192, 56, 96, 160 - i, 128, i, 6, 0)
            yield TICK
            if i == 40:
                yield from self.dialogue(5, False)
        for e in COUNCIL_EYES:
            if e == 0xFF:
                break
            if e in (15, 40):
                yield e * TICK
                continue
            s.draw(2, eyes[e], 112, 32)
            s.draw(2, eyes[e], 176, 32, flip=True)
            s.copy(112, 32, 112, 32, 96, 24, 2, 0)
            yield TICK

    def surprise(self):
        s = self.s
        self._phase("surprise")
        s.copy(0, 0, 0, 0, 320, 72, 4, 2)
        s.copy(0, 0, 0, 80, 320, 72, 2, 2)
        s.copy(224, 96, 144, 144, 40, 8, 4, 2)
        for i in range(4):
            self._blit(COUNCIL_ANIM4[i * 6:i * 6 + 6], 4, 2)
        yield from box_morph(s, 0, 9, 0, 6, 0, 10, 40, 9, 12, 3, 16, 21, COUNCIL_FILL)
        for _ in range(15):
            self.animate1(4, 2)
            self.animate2(6, -1)
            yield 4 * TICK
        yield from self.animate2_all(2, True)
        yield 10 * TICK
        yield from self.dialogue(6, True)
        yield 60 * TICK
        yield from fade(s, BLACK_PALETTE, 16)
        s.clear(0)

    def congratulation(self):
        s = self.s
        self._phase("congratulation")
        hand1 = s.shape_of(6, 12, 24, 12, 64)
        hand2 = s.shape_of(6, 12, 88, 12, 72)
        hands = s.shape_of(6, 24, 136, 15, 64)
        s.clear(2)
        yield from fade(s, s.base_palette, 1)
        yield from self.dialogue(7, False)
        for i in range(1, 13):
            s.copy((12 - i) << 3, 40, (26 - i) << 3, 24, i << 3, 120, 6, 0)
            yield 2 * TICK
        yield 75 * TICK
        yield from fade(s, BLACK_PALETTE, 32)
        s.clear(0)
        yield from fade(s, s.base_palette, 1)
        h = COUNCIL_HANDS

        def show_hands():
            s.copy(0, 50, 0, 50, 320, 90, 2, 0)
            s.clear(2)

        for i in range(0, 10, 2):
            s.draw(2, hand1, h[i], h[i + 1])
            show_hands()
            yield TICK
        yield from self.dialogue(8, False)
        yield 50 * TICK
        for i in range(10, 18, 2):
            s.draw(2, hand2, h[i], h[i + 1])
            s.draw(2, hand1, h[8], h[9])
            show_hands()
            yield TICK
        for i in range(18, 24, 2):
            s.draw(2, hands, h[i], h[i + 1])
            show_hands()
            yield 2 * TICK
        for _ in range(3):                         # (the handshake)
            for dy in list(range(0, 12, 4)) + list(range(12, 0, -4)):
                s.draw(2, hands, 91, dy + 51)
                show_hands()
                yield 25                           # (delay(25): milliseconds)
        yield 40 * TICK
        yield from fade(s, BLACK_PALETTE, 48)
        s.clear(0)
        yield from self.dialogue(9, False)
        yield from fade(s, s.base_palette, 48)
        self._phase("waiting")
        while True:                                # (until a key, a click or a button: then the menu)
            yield 100

    # -- the animations --
    def animate1(self, frames: int, skip: int) -> None:
        """animateCouncil1: the council members' heads and hands move."""
        a = self.anim1
        if frames == 99:
            sub = 6 if self.cur_frame else 0
            self.cur_frame ^= 1
            self._blit(COUNCIL_ANIM3[sub:sub + 6])
            return
        frame, alt = 5, 2
        for i in range(frames):
            if i:
                r = self.s.rng.randint(0, 200)
                frame = r >> 3 if r <= 32 else -1
                alt = 1
            if frame == -1 or frame == skip:
                continue
            base = frame * 13
            if alt == a[base + 12]:
                a[base + 12] = 0
                sub = 6
            else:
                a[base + 12] += 1
                sub = 0
            self._blit(a[base + sub:base + sub + 6])

    def animate2(self, frames: int, skip: int) -> None:
        """animateCouncil2: the others at the table."""
        a = self.anim2
        for _ in range(frames):
            r = self.s.rng.randint(0, 250)
            frame = r >> 3 if r <= 40 else -1
            if frame == -1 or frame == skip:
                continue
            base = frame * 13
            sub = a[base + 12] * 6
            a[base + 12] ^= 1
            self._blit(a[base + sub:base + sub + 6])

    def animate2_all(self, skip: int, speech: bool):
        """animateCouncil2(98, ...): all of them turn, one by one, in a random order."""
        a, rng = self.anim2, self.s.rng
        frames = list(range(6))
        for i in range(6):
            j = rng.randint(0, 5)
            frames[i], frames[j] = frames[j], frames[i]
        for f in frames:
            if f == skip:
                continue
            a[f * 13 + 12] = 0
            self._blit(a[f * 13:f * 13 + 6])
            if speech:
                self.animate1(2, -1)
            yield 3 * TICK

    def dialogue(self, line: int, with_anim: bool):
        """playDialogue: a line of text (a picture from TEXT2.CPS); with the
        speaker's mouth moving for as long as the line lasts."""
        s = self.s
        s.fill(0, 170, 319, 186, COUNCIL_FILL, 0)
        if not with_anim:
            s.draw(0, self.text[line], 0, 92 if line == 9 else 170)
            return
        s.draw(0, self.text[line], 0, 170)
        offs = 2
        for n in COUNCIL_TEXT_DURATION[line * 17:]:
            if n == 0x7F:
                break
            if n == 0x7E:
                continue
            offs ^= 2
            s.copy(COUNCIL_MOUTH[offs] << 3, COUNCIL_MOUTH[offs + 1], 152, 72, 16, 8, 4, 0)
            self.animate1(2, 2)
            yield n * TICK
        s.copy(COUNCIL_MOUTH[2] << 3, COUNCIL_MOUTH[3], 152, 72, 16, 8, 4, 0)


def council(s: SeqScreen):
    """The council (EoBAmigaFinalePlayer::start), as a sequence for
    play_fullscreen; it ends only when skipped (a key, click or button)."""
    s.council_phase = None
    yield from _Council(s).start()
