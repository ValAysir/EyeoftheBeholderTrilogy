"""(our addition) The Sega CD cutscenes' subtitles: the disc's font (FONTK12) and the text box in the window plane.

A port of ScummVM's SegaCDFont (engines/kyra/graphics/screen_eob_segacd.cpp) and the bits of Screen::printText
it is used through (word wrap, line breaks), for the English disc. Text is Shift-JIS: the intro's lines are full-width
Latin letters (12x12, proportional widths from a table), the endings plain ASCII shown full width.
"""
from __future__ import annotations

import segaseq_tables as T

BOX_W, BOX_H = 38, 6                     # tiles: the text box in the window plane
BG, FG = 14, 15                          # colours of palette 3: the bar's black and the text's white


class SegaFont:
    def __init__(self, data: bytes):
        self.d = data[131072:]           # (the English half of the file)
        self.full_width = False
        self.rows = BOX_H * 8            # (the drawing area's height: the subtitle box; the credits use a whole screen)

    # ---- glyphs (SegaCDFont::getGlyphData) ----
    def glyph(self, c: int):
        """(width, height, pitch, offset into the font data) of character code `c` (a lead byte, or lead | trail << 8)."""
        if c in (0, 13):
            return 0, 0, 0, 0
        if c < 256:
            if self.full_width:
                c = T.FONT_CONV2[min(max(c - 32, 0), 223)]
                hi, lo = c >> 8, c & 0xFF
            else:
                if c < 128:
                    c = c + 96 if c >= 96 else c - 32
                    if c & 0xF000:
                        c = 0
                elif c >= 224:
                    c -= 64
                elif c >= 160:
                    c -= 96
                return 8, 8, 8, c << 3
        else:
            lo, hi = c >> 8, c & 0xFF
        if lo > 0x9E:
            hi = (hi - (176 if hi > 0x9F else 112)) << 1
            lo -= 126
        else:
            hi = ((hi - (177 if hi > 0x9F else 113)) << 1) + 1
            lo -= 31
            if lo >= 97:
                lo -= 1
        c = (hi << 8) | lo
        if c >= 0x5000:
            c = 0x2121
        c -= T.FONT_CONV1[min(max((c >> 8) - 32, 0), len(T.FONT_CONV1) - 1)]
        width = T.FONT_WIDTH1[c] if 0 <= c < 188 else 12
        return width, 12, 12, 0x19A0 + 18 * c

    def fetch(self, s: bytes, i: int):
        """The next character code of `s` at `i`, and the index after it."""
        c = s[i]
        i += 1
        if (0x81 <= c <= 0x9F or 0xE0 <= c <= 0xFC) and i < len(s):
            c |= s[i] << 8
            i += 1
        return c, i

    def width(self, s: bytes, next_word_only: bool = False) -> int:
        cur = best = 0
        i = 0
        while i < len(s):
            c, i = self.fetch(s, i)
            if c == 0 or (next_word_only and c in (2, 6, 13, 32, 0x4081)):
                break
            if c == 13:
                if cur > best:
                    best = cur
                else:
                    cur = 0
            else:
                cur += self.glyph(c)[0]
        return max(cur, best)

    def draw(self, pix: bytearray, stride: int, c: int, x: int, y: int, color: int) -> None:
        w, h, pitch, off = self.glyph(c)
        if not pitch:
            return
        d, pos = self.d, off
        for row in range(h):
            if pos >= len(d):
                break
            bits = d[pos] << 8
            pos += 1
            if pitch != 8:
                bits |= d[pos] if pos < len(d) else 0
                if row & 1:
                    bits = (bits << 4) & 0xFFFF
                    pos += 1
            yy = y + row
            for col in range(pitch):
                if bits & 0x8000 and 0 <= yy < self.rows and 0 <= x + col < stride:
                    pix[yy * stride + x + col] = color
                bits = (bits << 1) & 0xFFFF

    def layout(self, s: bytes, x: int, y: int, pix: bytearray, stride: int, color: int, margin: int, wrap: bool = True) -> None:
        """Screen::printText: draws `s` from (x, y), wrapping at `margin` (words, for the English disc) and on carriage returns."""
        x0 = x
        height = 0
        i = 0
        while i < len(s):
            c, i = self.fetch(s, i)
            height = max(height, self.glyph(c)[1])
            if c == 0:
                break
            if c == 13:
                x, y = x0, y + height
                continue
            cw = self.glyph(c)[0]
            need = (self.width(s[i:], True) + cw) if wrap else cw
            if x + need > margin:
                x, y = x0, y + height
                if wrap:                                  # (a space at the start of the line is dropped)
                    if i >= len(s):
                        return
                    c, i = self.fetch(s, i)
                    cw = self.glyph(c)[0]
                if y >= BOX_H * 8:
                    break
            self.draw(pix, stride, c, x, y, color)
            x += cw


def render_box(font: SegaFont, s: bytes, scene: int) -> bytes:
    """The subtitle box (38 x 6 tiles of 4 bits, row of tiles by row of tiles) for `s` shown by scene `scene`."""
    w = BOX_W * 8
    pix = bytearray([BG]) * (w * BOX_H * 8)
    font.full_width = scene >= 55
    x = y = 0
    if 53 <= scene < 55:
        x, y = 152 - (font.width(s) >> 1), 16
    font.layout(s, x, y, pix, w, FG, w)
    font.full_width = False
    out = bytearray(BOX_W * BOX_H * 32)
    for ty in range(BOX_H):
        for tx in range(BOX_W):
            o = (ty * BOX_W + tx) * 32
            for r in range(8):
                base = (ty * 8 + r) * w + tx * 8
                for c in range(0, 8, 2):
                    out[o + r * 4 + c // 2] = (pix[base + c] << 4) | pix[base + c + 1]
    return bytes(out)
