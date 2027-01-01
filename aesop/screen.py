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
aesop.screen - the AESOP screen for EOB3 (step E3-2): 320x200 palette indices
with the palette beside them (applied when the host presents, as the VGA DAC
did), and what GIL2VFX drew on it: pictures (mask, mirror, scale, clipped to
a window), fills, lines, outlines, hash patterns, and the numbered text
windows with their fonts. Ported from Thirdeye graphics/graphics.cpp and
runtime/graphics.cpp (github.com/psi29a/thirdeye, GPLv3).

Pages: like Thirdeye, every page draws onto this one screen (EOB3 has no
copy_window); a window's rectangle is the clip.
"""
from __future__ import annotations

from aesop.bitmap import Shapes
from aesop.font import Font
from aesop.palette import Palette
from aesop.vm import decode_addr

W, H = 320, 200
# where each palette region starts in the 256 colours (GRAPHICS.C first_color):
# PAL_FIXED 0x00, PAL_WALLS 0xB0, PAL_M1 0xC0, PAL_M2 0xE0, PAL_OUT 0xB0
FIRST_COLOR = (0x00, 0xB0, 0xC0, 0xE0, 0xB0)


def format_sop(fmt: str, args, read_string, load_string=None) -> str:
    """GRAPHICS.C vsprint: %d %u %i %x %X %c %s %a %%; %0-%9 are colour codes (dropped).
    %s: a tagged address is read as a string, anything else is a string resource number."""
    out, ai, i, n = [], 0, 0, len(fmt)
    while i < n:
        c = fmt[i]
        if c != "%" or i + 1 >= n:
            out.append(c)
            i += 1
            continue
        conv = fmt[i + 1]
        i += 2
        if conv == "%":
            out.append("%")
            continue
        if "0" <= conv <= "9":
            continue
        a = args[ai] if ai < len(args) else 0
        ai += 1
        if conv in "dui":
            out.append(str(a))
        elif conv in "xX":
            out.append(format(a & 0xFFFFFFFF, "X" if conv == "X" else "x"))
        elif conv == "c":
            out.append(chr(a & 0xFF))
        elif conv == "s":
            if decode_addr(a)[0]:
                out.append(read_string(a) if read_string else "")
            elif a > 0 and load_string:
                out.append(load_string(a))
        elif conv == "a":
            out.append(read_string(a) if read_string else "")
        else:
            out.append("%" + conv)
    return "".join(out)


class Run:
    """(step 111) A line of text kept out of the picture (the enhanced views draw it in the
    common font): its first letter's top left, where it ends (x1, exclusive), its height, the
    letters, colour, font and the text window it was printed in."""
    __slots__ = ("x0", "y", "x1", "h", "text", "fg", "font", "win")

    def __init__(self, x0, y, h, fg, font, win) -> None:
        self.x0, self.y, self.x1, self.h = x0, y, x0, h
        self.text, self.fg, self.font, self.win = "", fg, font, win

    def hits(self, x0, y0, x1, y1) -> bool:
        """Inside the box (x0, y0)-(x1, y1), inclusive."""
        return self.x0 <= x1 and x0 < self.x1 and self.y <= y1 and y0 < self.y + self.h


class TextWin:
    __slots__ = ("font", "font_num", "htab", "vtab", "fg", "x0", "y0", "x1", "y1", "justify", "bound")

    def __init__(self) -> None:
        self.font: Font | None = None
        self.font_num = -1
        self.htab = self.vtab = 0
        self.fg = 15
        self.x0, self.y0, self.x1, self.y1 = 0, 0, W - 1, H - 1
        self.justify = 0
        self.bound = -1


class Screen:
    def __init__(self, res) -> None:
        self.res = res
        self.pixels = bytearray(W * H)
        self.palette: list[tuple[int, int, int]] = [(0, 0, 0)] * 256
        self.dirty = True
        self.pointer = None                    # (resource, shape) of the mouse pointer
        self.on_print = None                   # (E3-8b) on_print(window rect, text) before printing
        # (step 111) the enhanced views: text in these fonts (resource numbers) kept out of the
        # picture, as lines (Run); None: off
        self.text_runs: list | None = None
        self.run_fonts: set = set()
        self._shapes: dict[int, Shapes] = {}
        self._decoded: dict[tuple[int, int], tuple[int, int, bytes, bytes]] = {}
        self._fonts: dict[int, Font] = {}
        self.text: dict[int, TextWin] = {}
        # (E3-8c) View → Enhanced: which picture each pixel shows, for the ones with a
        # replacement (aesop.hires.track turns it on; None: off, nothing kept)
        self.owner: bytearray | None = None    # 320x200 stamp ids, 0 = none
        self.stamps: dict[int, tuple] = {}     # id -> (resource, shape, x, y, w, h, mirror, box x0, y0, x1, y1)
        self.wants = None                      # wants(resource, shape): it has a replacement
        self.face_alts: dict = {}              # (our addition) portrait resource -> the letter of the face to show
        self._stamp_ids: dict[tuple, int] = {}
        self.stamp_pixels: dict[int, int] = {}  # id -> pixels its last draw wrote (all shown: whole)
        # (our fix) pictures whose replacement takes the original's place (the item icons:
        # overlay(resource, shape) -> bool): what each of their pixels covered is kept, so the
        # original can be left out of the frame the player sees
        self.overlay = None
        self.under_pixels = bytearray(W * H)
        self.under_owner = bytearray(W * H)
        self.overlay_at: dict[int, list] = {}   # id -> the pixels its picture wrote

    # ---- resources ----
    def shapes(self, num: int) -> Shapes:
        s = self._shapes.get(num)
        if s is None:
            s = self._shapes[num] = Shapes(self.res.entry(num).data)
        return s

    def shape(self, num: int, index: int):
        """(w, h, pixels, mask) of a picture, decoded once."""
        key = (num, index)
        d = self._decoded.get(key)
        if d is None:
            s = self.shapes(num)
            (w, h), (px, mask) = s.size(index), s.decode_masked(index)
            d = self._decoded[key] = (w, h, px, mask)
        return d

    def font(self, num: int) -> Font:
        f = self._fonts.get(num)
        if f is None:
            f = self._fonts[num] = Font(self.res.entry(num).data)
        return f

    # ---- palette ----
    def set_palette(self, region: int, num: int) -> None:
        first = FIRST_COLOR[region] if 0 <= region < len(FIRST_COLOR) else 0
        pal = Palette(self.res.entry(num).data)
        for i in range(pal.count):
            if first + i < 256:
                self.palette[first + i] = pal.rgb(i)
        self.dirty = True

    # ---- (E3-8c) pixel ownership ----
    MAX_STAMPS = 255

    def _stamp(self, key: tuple) -> int:
        """The stamp id for a picture drawn at a place (the same draw again: the same id); 0
        when all are in use even after dropping those no pixel shows."""
        sid = self._stamp_ids.get(key)
        if sid is not None:
            return sid
        if len(self.stamps) >= self.MAX_STAMPS:
            self.drop_hidden_stamps()
            if len(self.stamps) >= self.MAX_STAMPS:
                return 0
        sid = next(i for i in range(1, self.MAX_STAMPS + 1) if i not in self.stamps)
        self.stamps[sid] = key
        self._stamp_ids[key] = sid
        return sid

    def drop_hidden_stamps(self) -> None:
        """Forget the stamps no pixel shows any more."""
        if self.owner is None:
            return
        shown = set(self.owner)
        for sid, at in self.overlay_at.items():       # (what shows under an icon still counts)
            shown.update(self.under_owner[p] for p in at if self.owner[p] == sid)
        for sid in [i for i in self.stamps if i not in shown]:
            self._stamp_ids.pop(self.stamps.pop(sid), None)
            self.stamp_pixels.pop(sid, None)
            self.overlay_at.pop(sid, None)

    # ---- drawing ----
    @staticmethod
    def _box(clip):
        x1, y1, x2, y2 = (0, 0, W - 1, H - 1) if clip is None else clip
        return max(0, x1), max(0, y1), min(W - 1, x2), min(H - 1, y2)

    def _touch(self, x0, y0, x1, y1, covers=None) -> None:
        """(step 111) Lines drawn over (inclusive box; `covers(x, y)`: a pixel written there) forgotten."""
        runs = self.text_runs
        if not runs:
            return
        keep = []
        for r in runs:
            if r.hits(x0, y0, x1, y1):
                if covers is None:
                    continue
                bx0, by0 = max(x0, r.x0), max(y0, r.y)
                bx1, by1 = min(x1, r.x1 - 1), min(y1, r.y + r.h - 1)
                if any(covers(x, y) for y in range(by0, by1 + 1) for x in range(bx0, bx1 + 1)):
                    continue
            keep.append(r)
        if len(keep) != len(runs):
            runs[:] = keep

    def draw_bitmap(self, num: int, index: int, x: int, y: int, mirror: int = 0, scale: int = 0,
                    clip=None, flat: int | None = None) -> None:
        """(`flat`: our addition, all of it in that colour)"""
        w, h, px, mask = self.shape(num, index)
        if flat is not None:
            px = bytes((flat,)) * len(px)
        if w <= 0 or h <= 0:
            return
        dw, dh = w, h
        if scale > 0 and scale != 256:
            dw, dh = w * scale // 256, h * scale // 256
            x += (w - dw) // 2
            y += (h - dh) // 2
            if dw <= 0 or dh <= 0:
                return
        cx1, cy1, cx2, cy2 = self._box(clip)
        x_from, x_to = max(x, cx1), min(x + dw - 1, cx2)
        y_from, y_to = max(y, cy1), min(y + dh - 1, cy2)
        if x_from > x_to or y_from > y_to:
            return
        if self.text_runs:                         # (step 111) lines under its pixels forgotten
            def covers(sx, sy, _w=w, _h=h, _dw=dw, _dh=dh, _x=x, _y=y):
                rx, ry = (sx - _x) * _w // _dw, (sy - _y) * _h // _dh
                if mirror & 1:
                    rx = _w - 1 - rx
                if mirror & 2:
                    ry = _h - 1 - ry
                return bool(mask[ry * _w + rx])
            self._touch(x_from, y_from, x_to, y_to, covers)
        out = self.pixels
        own = self.owner
        sid = 0
        if own is not None and self.wants is not None and self.wants(num, index):
            # (its place, and the box it could draw in: the clip window's part of it)
            sid = self._stamp((num, self.face_alts.get(num, index), x, y, dw, dh, mirror, x_from, y_from, x_to + 1, y_to + 1))
        flip_x, flip_y = mirror & 1, mirror & 2
        native = dw == w and dh == h
        wrote = 0
        if sid and self.overlay is not None and self.overlay(num, index):
            at = []
            for sy in range(y_from, y_to + 1):
                ry = (sy - y) * h // dh
                if flip_y:
                    ry = h - 1 - ry
                for sx in range(x_from, x_to + 1):
                    rx = (sx - x) * w // dw
                    if flip_x:
                        rx = w - 1 - rx
                    k = ry * w + rx
                    if mask[k]:
                        p = sy * W + sx
                        if own[p] not in self.overlay_at:      # (over another icon: what was
                            self.under_pixels[p] = out[p]      #  under that one stays)
                            self.under_owner[p] = own[p]
                        out[p] = px[k]
                        own[p] = sid
                        at.append(p)
            self.overlay_at[sid] = at
            self.stamp_pixels[sid] = len(at)
            self.dirty = True
            return
        for sy in range(y_from, y_to + 1):
            ry = sy - y if native else (sy - y) * h // dh
            if flip_y:
                ry = h - 1 - ry
            row = ry * w
            base = sy * W
            if native and not flip_x:
                a = row + (x_from - x)
                b = row + (x_to - x) + 1
                m = mask[a:b]
                if m.count(1) == len(m):          # a solid run: copy straight
                    out[base + x_from: base + x_to + 1] = px[a:b]
                    if own is not None:
                        own[base + x_from: base + x_to + 1] = bytes((sid,)) * (x_to - x_from + 1)
                        wrote += x_to - x_from + 1
                    continue
                for i, on in enumerate(m):
                    if on:
                        out[base + x_from + i] = px[a + i]
                        if own is not None:
                            own[base + x_from + i] = sid
                            wrote += 1
                continue
            for sx in range(x_from, x_to + 1):
                rx = sx - x if native else (sx - x) * w // dw
                if flip_x:
                    rx = w - 1 - rx
                k = row + rx
                if mask[k]:
                    out[base + sx] = px[k]
                    if own is not None:
                        own[base + sx] = sid
                        wrote += 1
        if sid:
            self.stamp_pixels[sid] = wrote
        self.dirty = True

    def bitmap_rect(self, num: int, index: int, x: int, y: int, mirror: int = 0):
        """The visible pixels' box (x1, y1, x2, y2) of a picture drawn at x, y, or None."""
        w, h, _px, mask = self.shape(num, index)
        xs = [i % w for i in range(w * h) if mask[i]]
        ys = [i // w for i in range(w * h) if mask[i]]
        if not xs:
            return None
        x1, x2, y1, y2 = min(xs), max(xs), min(ys), max(ys)
        if mirror & 1:
            x1, x2 = w - 1 - x2, w - 1 - x1
        if mirror & 2:
            y1, y2 = h - 1 - y2, h - 1 - y1
        return x + x1, y + y1, x + x2, y + y2

    def fill_rect(self, x1: int, y1: int, x2: int, y2: int, colour: int) -> None:
        if x2 < x1:
            x1, x2 = x2, x1
        if y2 < y1:
            y1, y2 = y2, y1
        x1, y1, x2, y2 = max(0, x1), max(0, y1), min(W - 1, x2), min(H - 1, y2)
        if x1 > x2 or y1 > y2:
            return
        self._touch(x1, y1, x2, y2)
        run = bytes((colour & 0xFF,)) * (x2 - x1 + 1)
        for y in range(y1, y2 + 1):
            self.pixels[y * W + x1: y * W + x2 + 1] = run
        if self.owner is not None:
            none = bytes(x2 - x1 + 1)
            for y in range(y1, y2 + 1):
                self.owner[y * W + x1: y * W + x2 + 1] = none
        self.dirty = True

    def _plot(self, x: int, y: int, colour: int) -> None:
        if 0 <= x < W and 0 <= y < H:
            if self.text_runs:
                self._touch(x, y, x, y)
            self.pixels[y * W + x] = colour & 0xFF
            if self.owner is not None:
                self.owner[y * W + x] = 0

    def draw_line(self, x1: int, y1: int, x2: int, y2: int, colour: int) -> None:
        if x1 == x2 or y1 == y2:
            self.fill_rect(x1, y1, x2, y2, colour)
            return
        dx, sx = abs(x2 - x1), (1 if x1 < x2 else -1)
        dy, sy = -abs(y2 - y1), (1 if y1 < y2 else -1)
        err = dx + dy
        while True:
            self._plot(x1, y1, colour)
            if x1 == x2 and y1 == y2:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x1 += sx
            if e2 <= dx:
                err += dx
                y1 += sy
        self.dirty = True

    def draw_rect(self, x1: int, y1: int, x2: int, y2: int, colour: int) -> None:
        self.draw_line(x1, y1, x2, y1, colour)
        self.draw_line(x1, y2, x2, y2, colour)
        self.draw_line(x1, y1, x1, y2, colour)
        self.draw_line(x2, y1, x2, y2, colour)

    def hash_rect(self, x1: int, y1: int, x2: int, y2: int, colour: int) -> None:
        if x2 < x1:
            x1, x2 = x2, x1
        if y2 < y1:
            y1, y2 = y2, y1
        kept = list(self.text_runs) if self.text_runs is not None else None
        for y in range(y1, y2 + 1):
            for x in range(x1 + ((x1 ^ y) & 1), x2 + 1, 2):
                self._plot(x, y, colour)
        if kept is not None:                       # (our fix: hatched over, not wiped - a resting book's spells)
            self.text_runs[:] = kept
        self.dirty = True

    # ---- text windows ----
    def _tw(self, wnd: int) -> TextWin:
        t = self.text.get(wnd)
        if t is None:
            t = self.text[wnd] = TextWin()
        return t

    def text_window(self, wnd: int, rect, handle: int = -1) -> None:
        t = self._tw(wnd)
        t.x0, t.y0, t.x1, t.y1 = rect
        t.bound = handle

    def window_moved(self, handle: int, rect) -> None:
        """A window's edges changed (set_x1 & co): text windows bound to it follow."""
        for t in self.text.values():
            if t.bound == handle:
                t.x0, t.y0, t.x1, t.y1 = rect

    def text_style(self, wnd: int, font_num: int, justify: int | None = None) -> None:
        t = self._tw(wnd)
        t.font = self.font(font_num)
        t.font_num = font_num
        if justify is not None:
            t.justify = justify

    def text_color(self, wnd: int, fg: int) -> None:
        self._tw(wnd).fg = fg & 0xFF

    def text_xy(self, wnd: int, x: int, y: int) -> None:
        t = self._tw(wnd)
        t.htab, t.vtab = x, y

    def text_pos(self, wnd: int):
        t = self.text.get(wnd)
        return (t.htab, t.vtab) if t else (0, 0)

    def char_width(self, wnd: int, ch: int) -> int:
        t = self.text.get(wnd)
        return t.font.width(ch) if t and t.font else 0

    def font_height(self, wnd: int) -> int:
        t = self.text.get(wnd)
        if not t or not t.font:
            return 0
        g = t.font.glyph(ord("A"))
        return g[1] if g else t.font.height

    def _wipe_text_box(self, x0, y0, x1, y1) -> None:
        """Clear a text line: flat fill with the colour just inside the box (the menu's way)."""
        if x0 < 0 or y0 < 0 or x1 >= W or y1 >= H or x1 < x0 or y1 < y0:
            return
        sx = x0 + 1 if x0 + 1 < W else x0
        sy = y0 + 1 if y0 + 1 < H else y0
        self.fill_rect(x0, y0, x1, y1, self.pixels[sy * W + sx])

    def print_text(self, wnd: int, text: str) -> None:
        """Print at the window's cursor: wrapped at spaces inside the window, clipped to it,
        scrolled up a line at its bottom; justify 1 right, 2 centred (Thirdeye printText)."""
        t = self.text.get(wnd)
        if t is None or t.font is None:
            return None
        if self.on_print is not None:                 # (E3-8b) the wide message box's history
            self.on_print((t.x0, t.y0, t.x1, t.y1), text)
        font = t.font
        line_h = self.font_height(wnd) or 8
        pixels = self.pixels
        own = self.owner
        runs = self.text_runs if t.font_num in self.run_fonts else None     # (step 111)
        win = (t.x0, t.y0, t.x1, t.y1)
        cur = [None]

        def glyph_w(ch: str) -> int:
            return font.width(ord(ch))

        def scroll_up() -> None:
            w, h = t.x1 - t.x0 + 1, t.y1 - t.y0 + 1
            if w <= 0 or h <= 0 or t.x0 < 0 or t.y0 < 0 or t.x1 >= W or t.y1 >= H:
                return
            if self.text_runs:                    # (step 111) the window's lines move up with it
                for r in self.text_runs:
                    if t.x0 <= r.x0 <= t.x1 and t.y0 <= r.y <= t.y1:
                        r.y -= line_h
                self.text_runs[:] = [r for r in self.text_runs if not (t.x0 <= r.x0 <= t.x1 and r.y < t.y0
                                                                       and r.y + line_h >= t.y0)]
                cur[0] = None
            seen = b"".join(bytes(pixels[y * W + t.x0:y * W + t.x1 + 1]) for y in range(t.y0, t.y1 + 1))
            back = max(set(seen), key=seen.count)     # (our fix: not one pixel's, which a letter may cover)
            if h > line_h:
                for y in range(t.y0, t.y1 - line_h + 1):
                    src = (y + line_h) * W + t.x0
                    pixels[y * W + t.x0: y * W + t.x0 + w] = pixels[src: src + w]
                    if own is not None:
                        own[y * W + t.x0: y * W + t.x0 + w] = own[src: src + w]
            self.fill_rect(t.x0, max(t.y0, t.y1 - line_h + 1), t.x1, t.y1, back)

        def cout(ch: str) -> None:
            if ch == "\n":
                t.htab = t.x0
                if t.vtab + 2 * line_h - 1 > t.y1:
                    scroll_up()
                else:
                    t.vtab += line_h
                return
            if ch == "\r":
                t.htab = t.x0
                return
            g = font.glyph(ord(ch))
            if g is None:
                return
                # (no glyph: nothing drawn, no advance)
            gw, gh, gp = g
            cx1, cy1 = max(t.x0, 0), max(t.y0, 0)
            cx2, cy2 = min(t.x1, W - 1), min(t.y1, H - 1)
            fg = t.fg
            if runs is not None:                  # (step 111) kept out of the picture, as a line
                x, y = t.htab, t.vtab
                if x + gw > cx1 and x <= cx2 and y + gh > cy1 and y <= cy2:
                    r = cur[0]
                    if r is None or r.y != y or r.x1 != x or r.fg != fg or r not in runs:
                        r = cur[0] = Run(x, y, line_h, fg, t.font_num, win)
                        runs.append(r)
                    if any(gp):                   # (a letter over another line: that one's gone)
                        others = [o for o in runs if o is not r and o.hits(x, y, x + gw - 1, y + gh - 1)]
                        if others:
                            runs[:] = [o for o in runs if o not in others]
                    r.text += ch
                    r.x1 = x + gw
                    self.dirty = True
                t.htab += gw
                return
            for gy in range(gh):
                sy = t.vtab + gy
                if sy < cy1 or sy > cy2:
                    continue
                row = gy * gw
                base = sy * W
                for gx in range(gw):
                    if gp[row + gx]:
                        sx = t.htab + gx
                        if cx1 <= sx <= cx2:
                            pixels[base + sx] = fg
                            if own is not None:
                                own[base + sx] = 0
            t.htab += gw                      # advances even past the edge, like the original

        n, pos = len(text), 0
        while pos < n:
            line_end = pos
            first_end = pos
            while first_end < n and text[first_end] not in " \n":
                first_end += 1
            if first_end < n and text[first_end] == "\n":
                first_end += 1
            line_end = first_end
            acc = t.htab
            for i in range(pos, n):
                ch = text[i]
                if ch == "\n":
                    line_end = i + 1
                    break
                if ch == " ":
                    line_end = i
                acc += glyph_w(ch)
                if acc > t.x1 + 1:
                    break
                if i + 1 == n:
                    line_end = n
                    break
            if line_end == pos:
                line_end = min(pos + 1, n)
            w_line = sum(glyph_w(c) for c in text[pos:line_end])
            w_win = t.x1 - t.htab + 1
            if t.justify == 1:
                t.htab = t.x1 - w_line + 1 if w_line <= w_win else t.x0
            elif t.justify == 2 and w_line < w_win:
                t.htab += (w_win - w_line + 1) // 2
            for c in text[pos:line_end]:
                cout(c)
            if line_end >= n:
                break
            pos = line_end
            if text[line_end - 1] != "\n":
                cout("\n")
                while pos < n and text[pos] == " ":
                    pos += 1
        self.dirty = True
        return None
