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

"""(EOB3 step E3-7, task 3) The film player: each of the four films plays its ACF scripts
to the end, timed by its music's callbacks, drawing pictures on screen; a skip ends it; a
missing film or an opcode it can't do ends quietly with a log. Saves a contact sheet of
each film every 5 s (tests/_out/eob3_films.png). Needs EOB3_DATA's films."""
from _env import SRC, OUT, DATA3  # (paths: see _env.py)
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if len(repr(got)) < 300 else repr(got)[:300],
          "" if ok else f"(wanted {want!r})")


if not DATA3 or not (Path(DATA3) / "INTRO.GFF").is_file():
    print("skip: EOB3_DATA's films needed")
    sys.exit(0)

from aesop.cine import Film, open_film

FILMS = ("INTRO.GFF", "DARK.GFF", "LICH.GFF", "FINALE.GFF")
sheets = {}
for name in FILMS:
    f = Film(open_film(DATA3, name))
    t, shots, started = 0, [], time.time()
    while not f.finished and t < 10 * 60 * 1000:
        f.advance(33)
        t += 33
        if t % 5000 < 33:
            shots.append((bytes(f.screen), list(f.palette)))
    expect(f"{name}: plays to its end", (f.finished, f.log), (True, []))
    expect(f"{name}: lasts a sensible time ({t / 1000:.0f} s)", 20 <= t / 1000 <= 300, True)
    print(f"   ({name}: {time.time() - started:.1f} s to compute)")
    sheets[name] = shots

f = Film(open_film(DATA3, "INTRO.GFF"))
for _ in range(91):                       # 3 s, a frame at a time (a wait counts one new tick)
    f.advance(33)
expect("INTRO at 3 s: a picture on screen", len(set(f.screen)) > 16, True)
f.skip()
expect("skip ends it", f.finished, True)
expect("a missing film", open_film(DATA3, "NOPE.GFF"), None)
expect("INTRO's scripts in CINE.EXE's order (7 before 6)", Film(open_film(DATA3, "INTRO.GFF")).order, [1, 2, 3, 4, 5, 7, 6])
expect("the others in theirs", [Film(open_film(DATA3, n)).order for n in ("LICH.GFF", "DARK.GFF", "FINALE.GFF")],
       [[1, 2], [1, 2, 3], [1, 2, 3, 4]])
expect("not a film", open_film(Path(SRC) / "tests", "_env.py"), None)


class OneScript:
    """A film of one ACF script and nothing else."""
    def __init__(self, acf):
        self.acf = acf

    def chunk(self, tag, number):
        return self.acf if (tag, number) == ("ACF", 1) else None

    def numbers(self, tag):
        return [1] if tag == "ACF" else []


bad = Film(OneScript(b"\x02\x7e\x02\x00"))     # opcode 126 (the films never use it), then the end
bad.advance(100)
expect("an opcode it can't do: logged, the film ends", (bad.finished, len(bad.log)), (True, 1))
broken = Film(OneScript(b"\x08\x14\x00"))       # a length past the end
broken.advance(100)
expect("a damaged script: logged, the film ends", (broken.finished, len(broken.log)), (True, 1))
# (final review) scripts that decode but carry bad data: logged, the film ends - no crash
for label, acf in (("WaitFrame with no argument", b"\x02\x06\x02\x00"),
                   ("LoadBitmap with one argument", b"\x04\x28\x00\x00\x02\x00"),
                   ("FadeToPaletteChunk with no PAL", b"\x06\x40\x05\x00\x01\x00\x02\x00")):
    odd = Film(OneScript(acf))
    try:
        for _ in range(30):
            odd.advance(33)
        expect(f"{label}: logged, the film ends", (odd.finished, len(odd.log)), (True, 1))
    except Exception as exc:                       # noqa: BLE001
        expect(f"{label}: logged, the film ends", type(exc).__name__, "no exception")
short_pal = OneScript(b"\x06\x40\x01\x00\x01\x00\x02\x00")
short_pal.chunk = lambda tag, n, a=short_pal.acf: a if (tag, n) == ("ACF", 1) else (b"\x10" * 30 if tag == "PAL" else None)
odd = Film(short_pal)
try:
    for _ in range(300):
        odd.advance(33)
    expect("a short PAL: faded as far as it goes, no crash", odd.finished, True)
except Exception as exc:                           # noqa: BLE001
    expect("a short PAL: faded as far as it goes, no crash", type(exc).__name__, "no exception")
silent = Film(OneScript(struct.pack("<HH", 0x0604, 3) + b"\x02\x00"))   # WaitFrame(3), no song
for _ in range(150):
    silent.advance(33)
expect("waits with no song still end (the fallback tick)", silent.finished, True)

from PIL import Image
rows = max(len(s) for s in sheets.values())
sheet = Image.new("RGB", (160 * rows, 100 * len(FILMS)))
for r, name in enumerate(FILMS):
    for c, (scr, pal) in enumerate(sheets[name]):
        im = Image.new("RGB", (320, 200))
        im.putdata([pal[v] for v in scr])
        sheet.paste(im.resize((160, 100)), (c * 160, r * 100))
sheet.save(Path(OUT) / "eob3_films.png")
print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
