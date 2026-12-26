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

"""(our addition: the trilogy build) The Amiga versions' pictures: CPS files
holding 5 bit-planes (32 colours) and their palettes, as ScummVM reads them."""
from _env import SRC, DATA, OUT, STUBS, DATA2  # (paths: see _env.py)
import os
import sys
from pathlib import Path
sys.path.insert(0, SRC)
import formats

fails = 0
AMIGA1 = Path(DATA) / "amiga"                                  # (written by tools/adf_extract.py)
AMIGA2 = Path(DATA2) / "amiga" if DATA2 else Path(OUT) / "no_eob2"
SHOTS = Path(OUT) / "amiga_gfx"
SHOTS.mkdir(parents=True, exist_ok=True)


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


def refused(label, data):
    try:
        formats.decode_amiga_cps(data)
        expect(label, "decoded", "ValueError")
    except ValueError:
        expect(label, "ValueError", "ValueError")


def shot(name, pixels, palette):
    from PIL import Image
    im = Image.frombytes("P", (320, 200), bytes(pixels))
    im.putpalette([v for c in palette for v in c] + [0] * (768 - 3 * len(palette)))
    im.convert("RGB").resize((640, 400), Image.NEAREST).save(SHOTS / name)


# Bit-planes: an 8x1 picture, pixel x has colour x (planes = the colour's bits, MSB = left pixel)
planes = bytes(sum(((x >> p) & 1) << (7 - x) for x in range(8)) for p in range(5))
expect("planes to colours", list(formats.amiga_planar_to_chunky(planes, 8, 1)), list(range(8)))
expect("Amiga palette: white, red", formats.amiga_palette(b"\x0f\xff\x0f\x00", 2), [(255, 255, 255), (255, 0, 0)])
expect("a mid grey (8 -> 33 of 63 -> 134)", formats.amiga_palette(b"\x08\x88", 1), [(134, 134, 134)])

if (AMIGA1 / "COUNCILA.CPS").exists():
    pix, pals = formats.decode_amiga_cps((AMIGA1 / "COUNCILA.CPS").read_bytes())
    expect("COUNCILA: 320x200", len(pix), 64000)
    expect("... 32 colours", max(pix) < 32, True)
    expect("... its palette (hidden after the picture)", (len(pals), len(pals[0]) if pals else 0), (1, 32))
    expect("... colour 0 black", pals[0][0], (0, 0, 0))
    pix_b, pals_b = formats.decode_amiga_cps((AMIGA1 / "COUNCILB.CPS").read_bytes())
    expect("COUNCILB: no palette of its own", (len(pix_b), pals_b), (64000, []))
    refused("an Amiga program (like Council.Cps) refused", b"\x00\x00\x03\xf3" + bytes(60))
    refused("SFX1.CPS (sounds) refused", (AMIGA1 / "SFX1.CPS").read_bytes())
    shot("councila.png", pix, pals[0])
    shot("councilb.png", pix_b, pals[0])
else:
    print("skip: EOB1's Amiga files not extracted")
if (AMIGA2 / "PLAYFLD.CPS").exists():
    pix2, pals2 = formats.decode_amiga_cps((AMIGA2 / "PLAYFLD.CPS").read_bytes())
    expect("EOB2 PLAYFLD: a palette in the header", (len(pix2), len(pals2)), (64000, 1))
    shot("eob2_playfld.png", pix2, pals2[0])
else:
    print("skip: EOB2's Amiga files not extracted")

# --- Task 3: the Amiga look-up order (the game folder's amiga\ first, then the folder)
import shutil
import amiga
from assets import read_amiga_file, read_game_file
root = Path(OUT) / "amiga_lookup"
shutil.rmtree(root, ignore_errors=True)
(root / "flat").mkdir(parents=True); (root / "sub" / "amiga").mkdir(parents=True); (root / "both" / "amiga").mkdir(parents=True)
(root / "flat" / "SFX1.CPS").write_bytes(b"flat")
(root / "sub" / "amiga" / "SFX1.CPS").write_bytes(b"sub")
(root / "both" / "SFX1.CPS").write_bytes(b"top"); (root / "both" / "amiga" / "sfx1.cps").write_bytes(b"amiga")
expect("the game folder only (today's set-up)", read_amiga_file(root / "flat", "SFX1.CPS"), b"flat")
expect("amiga\\ only", read_amiga_file(root / "sub", "SFX1.CPS"), b"sub")
expect("both: amiga\\ wins (any case)", read_amiga_file(root / "both", "SFX1.CPS"), b"amiga")
expect("missing", read_amiga_file(root / "flat", "NOPE.CPS"), None)
expect("the PC reader never takes an Amiga file", read_game_file(root / "sub", "SFX1.CPS"), None)
if (AMIGA1 / "SFX1.CPS").exists():
    only = root / "eyeonly"
    shutil.copytree(AMIGA1, only / "amiga")
    reader = lambda n: read_amiga_file(only, n)
    expect("Amiga sound found in amiga\\ only", amiga.AmigaSound.available(reader), True)

print("FAILS:", fails)
sys.exit(1 if fails else 0)
