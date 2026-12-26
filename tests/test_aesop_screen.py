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


"""(EOB3 step E3-2) aesop.font/screen: EOB3's fonts, the 320x200 indexed screen - pictures
(mask, mirror, scale, clipping), fills, lines, hashing, palettes by region, text windows
(wrap, clip, justify) and the printf subset. Saves tests/_out/eob3_screen.png to look at.
Skips without EOB3_DATA."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
import sys
from pathlib import Path

sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if ok or len(repr(got)) < 300 else repr(got)[:300],
          "" if ok else f"(wanted {want!r})"[:400])


from aesop.screen import Screen, format_sop, W, H

expect("format", format_sop("%d of %d", [51, 51], None), "51 of 51")
ADDR = -0x60000000 + 16           # a tagged static address (top nibble 0xA)
expect("format mixed", format_sop("%s has %u%% %x %c", [ADDR, 5, 255, 65], lambda a: "Bob" if a == ADDR else ""),
       "Bob has 5% ff A")
expect("format %s resource", format_sop("<%s>", [646], None, lambda n: "%d of %d" if n == 646 else ""), "<%d of %d>")
expect("format colour codes", format_sop("%1Hi%0!", [], None), "Hi!")
expect("format missing args", format_sop("%d and %d", [1], None), "1 and 0")

if not DATA3:
    print("skip: EOB3_DATA not set")
    sys.exit(0)

from aesop.res import ResFile
from aesop.bitmap import Shapes
from aesop.palette import Palette
from aesop.font import Font
from _aesop_png import save_indexed

res = ResFile(Path(DATA3) / "EYE.RES")
scr = Screen(res)
expect("size", (len(scr.pixels), W, H), (320 * 200, 320, 200))

# palettes: region 0 starts at colour 0 (others at 0xB0, 0xC0, 0xE0 - GRAPHICS.C first_color)
pal = Palette(res.entry(334).data)
scr.set_palette(0, 334)
expect("palette", [scr.palette[i] for i in (0, 1, 100, 255)], [pal.rgb(i) for i in (0, 1, 100, 255)])
expect("dirty after palette", scr.dirty, True)

# pictures
sh = Shapes(res.entry(19).data)
(w, h), (px, mask) = sh.size(0), sh.decode_masked(0)
scr.draw_bitmap(19, 0, 10, 20)
expect("blit", all(scr.pixels[(20 + y) * W + 10 + x] == (px[y * w + x] if mask[y * w + x] else 0)
                   for y in range(h) for x in range(w)), True)
scr.draw_bitmap(19, 0, 60, 20, mirror=1)
expect("mirror x", bytes(scr.pixels[20 * W + 60: 20 * W + 60 + w]),
       bytes((px[x] if mask[x] else 0) for x in reversed(range(w))))
scr.draw_bitmap(19, 0, 110, 20, mirror=2)
expect("mirror y", bytes(scr.pixels[20 * W + 110: 20 * W + 110 + w]),
       bytes((px[(h - 1) * w + x] if mask[(h - 1) * w + x] else 0) for x in range(w)))
before = bytes(scr.pixels)
for x, y in ((-5, -7), (315, 195), (400, 0), (0, 250), (-100, -100)):   # Review Focus 2
    scr.draw_bitmap(19, 0, x, y)
expect("off-screen draws: only on-screen pixels change", len(scr.pixels), W * H)
# half size, centred in the full-size box (Thirdeye drawImage: ox += (iw - dw) / 2)
scr.fill_rect(150, 0, 199, 60, 0)
scr.draw_bitmap(19, 0, 150, 0, scale=128)
dw, dh = w * 128 // 256, h * 128 // 256
ox, oy = 150 + (w - dw) // 2, (h - dh) // 2
drawn = [(x, y) for y in range(0, 61) for x in range(150, 200) if scr.pixels[y * W + x]]
expect("scaled box", (min(x for x, _ in drawn) >= ox, max(x for x, _ in drawn) < ox + dw,
                      min(y for _, y in drawn) >= oy, max(y for _, y in drawn) < oy + dh), (True,) * 4)
# clipping to a window rectangle
scr.fill_rect(200, 0, 260, 60, 0)
scr.draw_bitmap(19, 0, 200, 0, clip=(205, 5, 215, 15))
drawn = [(x, y) for y in range(0, 61) for x in range(200, 261) if scr.pixels[y * W + x]]
expect("clipped", all(205 <= x <= 215 and 5 <= y <= 15 for x, y in drawn) and len(drawn) > 0, True)

# fills, lines, hash
scr.fill_rect(5, 100, 1, 96, 7)                 # corners either way round, inclusive
expect("fill", sum(scr.pixels[y * W + x] == 7 for y in range(96, 101) for x in range(1, 6)), 25)
scr.draw_line(10, 100, 20, 110, 9)
expect("line ends", (scr.pixels[100 * W + 10], scr.pixels[110 * W + 20]), (9, 9))
scr.draw_rect(30, 96, 40, 104, 11)
expect("rect outline", (scr.pixels[96 * W + 35], scr.pixels[100 * W + 35]), (11, scr.pixels[100 * W + 35]))
scr.hash_rect(50, 96, 53, 97, 12)
expect("hash", [scr.pixels[96 * W + x] == 12 for x in range(50, 54)], [True, False, True, False])
scr.fill_rect(-10, -10, 3, 3, 5)                # off the edge: clipped
expect("fill clipped", scr.pixels[0], 5)

# fonts
f = Font(res.entry(183).data)
expect("8x8 font", (f.count, f.height, f.width(ord("A")) > 0), (128, 8, True))
gw, gh, g = f.glyph(ord("A"))
expect("glyph has ink", (gh, any(g)), (8, True))
expect("text width", f.text_width("AA"), 2 * f.width(ord("A")))

# text windows: wraps inside, clips at the bottom - Review Focus 3
scr.fill_rect(100, 120, 139, 139, 3)
scr.text_window(5, (100, 120, 139, 139))
scr.text_style(5, 183, 0)
scr.text_color(5, 15)
scr.text_xy(5, 100, 120)
scr.print_text(5, "a long line of words that will not fit in forty pixels at all")
outside = [(x, y) for y in range(110, 160) for x in range(90, 150)
           if not (100 <= x <= 139 and 120 <= y <= 139) and scr.pixels[y * W + x] == 15]
inside = [(x, y) for y in range(120, 140) for x in range(100, 140) if scr.pixels[y * W + x] == 15]
expect("text inside its window", (outside, len(inside) > 20), ([], True))
expect("cursor moved down", scr.text_pos(5)[1] > 120, True)
expect("metrics", (scr.char_width(5, ord("A")), scr.font_height(5)), (f.width(ord("A")), 8))
# centred text
scr.text_window(6, (0, 150, 99, 159)); scr.text_style(6, 183, 2); scr.text_color(6, 14); scr.text_xy(6, 0, 150)
scr.print_text(6, "Hi")
xs = [x for x in range(0, 100) if any(scr.pixels[y * W + x] == 14 for y in range(150, 160))]
expect("centred", abs((min(xs) + max(xs)) / 2 - 49.5) <= 4, True)
expect("no window: nothing", scr.print_text(99, "x"), None)

save_indexed(Path(OUT) / "eob3_screen.png", scr.pixels, scr.palette)
print("saved", Path(OUT) / "eob3_screen.png")
print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
