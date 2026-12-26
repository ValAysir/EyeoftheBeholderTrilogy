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

"""(EOB3 step E3-7, task 1) The films' GFFI container and their pictures: the directory,
palettes, BMP (full pictures) and BMA (animations: chained bitmap files). Needs EOB3_DATA
with the films (INTRO.GFF ...)."""
from _env import SRC, OUT, DATA3  # (paths: see _env.py)
import sys
from pathlib import Path

sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if len(repr(got)) < 300 else repr(got)[:300],
          "" if ok else f"(wanted {want!r})")


def raises(exc, fn):
    try:
        fn()
    except exc:
        return True
    return False


FILMS = ("INTRO.GFF", "FINALE.GFF", "LICH.GFF", "DARK.GFF")
if not DATA3 or not (Path(DATA3) / "INTRO.GFF").is_file():
    print("skip: EOB3_DATA's films (INTRO.GFF ...) needed")
    sys.exit(0)

from aesop.gff import GffFile, GffError, palette, decode_bmp, decode_bma, bma_parts

g = GffFile(Path(DATA3) / "INTRO.GFF")
expect("ACF numbers", sorted(g.numbers("ACF")), [1, 2, 3, 4, 5, 6, 7])
expect("BMA numbers", sorted(g.numbers("BMA")), [1, 2, 3, 4, 5, 6])
pal = palette(g.chunk("PAL", 1))
expect("PAL 1: 256 colours, 8-bit", (len(pal), max(max(c) for c in pal)), (256, 255))
bg = decode_bmp(g.chunk("BMP", 1))
expect("BMP 1: one 320x200 picture", [(p.width, p.height) for p in bg], [(320, 200)])
expect("... a real picture: its top 120 lines (the scene), the rest left", (len(set(bg[0].pixels)) > 16,
       all(bg[0].mask[:320 * 120]), any(bg[0].mask[320 * 120:])), (True, True, False))
small = decode_bmp(g.chunk("BMP", 2))
expect("BMP 2: partly covered (transparent where it isn't)", 0 < sum(small[0].mask) < 320 * 200, True)
frames = decode_bma(g.chunk("BMA", 1))
expect("BMA 1: one bitmap file of 66 frames", (len(bma_parts(g.chunk("BMA", 1))), len(frames)), (1, 66))
expect("BMA 2: chained bitmap files", len(bma_parts(g.chunk("BMA", 2))) > 1, True)
total = 0
for f in FILMS:
    gf = GffFile(Path(DATA3) / f)
    for n in gf.numbers("BMA"):
        total += len(decode_bma(gf.chunk("BMA", n)))
    for n in gf.numbers("BMP"):
        total += len(decode_bmp(gf.chunk("BMP", n)))
expect("every BMP and BMA of the four films decodes", total > 500, True)
expect("not a GFF", raises(GffError, lambda: GffFile(Path(DATA3) / "EYE.RES")), True)
expect("a missing chunk", g.chunk("BMP", 99), None)
expect("damaged picture data", raises(GffError, lambda: decode_bmp(g.chunk("BMP", 1)[:300])), True)

from PIL import Image


def png(pic, pal, name):
    img = Image.new("RGB", (pic.width, pic.height))
    img.putdata([pal[c] if m else (40, 0, 40) for c, m in zip(pic.pixels, pic.mask)])
    img.resize((pic.width * 2, pic.height * 2), Image.NEAREST).save(Path(OUT) / name)


png(bg[0], pal, "gff_intro_bmp1.png")
png(frames[0], pal, "gff_intro_bma1_first.png")
png(frames[-1], pal, "gff_intro_bma1_last.png")
print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
