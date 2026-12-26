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

"""(our addition: the trilogy build) EOB1's ending as the Amiga version plays
it after Piergeiron's letter: the council (ScummVM EoBAmigaFinalePlayer)."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import random
import shutil
import sys
from pathlib import Path
sys.path.insert(0, SRC)
import sequences

fails = 0
SHOTS = Path(OUT) / "council"
SHOTS.mkdir(parents=True, exist_ok=True)


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


HAVE = (Path(DATA) / "amiga" / "COUNCILA.CPS").exists()
if not HAVE:
    print("skip: no amiga folder in EOB_DATA (tools/adf_extract.py makes it)")
    print("FAILS:", fails)
    sys.exit(0)

# --- Task 1: the files
expect("the council's files are here", sequences.council_available(DATA), True)
bare = Path(OUT) / "council_bare"
shutil.rmtree(bare, ignore_errors=True)
(bare / "amiga").mkdir(parents=True)
expect("no amiga folder: not available (review focus 1)", sequences.council_available(bare.parent / "nowhere"), False)
for n in sequences.COUNCIL_FILES:
    shutil.copy(next(p for p in (Path(DATA) / "amiga").iterdir() if p.name.upper() == n), bare / "amiga" / n)
expect("all three: available", sequences.council_available(bare), True)
(bare / "amiga" / "COUNCILB.CPS").write_bytes(b"\x00\x00\x03\xf3broken")
expect("a damaged one: not available", sequences.council_available(bare), False)

s = sequences.SeqScreen(DATA, rng=random.Random(1))
before = list(s.palette)
s.load_amiga_bitmap("COUNCILA.CPS", 4)
expect("COUNCILA's palette is palette 0 (32 colours, padded to 256)",
       (len(s.base_palette), s.base_palette[0], s.base_palette[32:] == [(0, 0, 0)] * 224), (256, (0, 0, 0), True))
expect("... not yet shown", s.palette == before, True)
pal_a = list(s.base_palette)
s.load_amiga_bitmap("COUNCILB.CPS", 6)
expect("COUNCILB (no palette) leaves it", s.base_palette == pal_a, True)
sh = s.shape_of(4, 0, 72, 3, 32)
expect("shape_of reads that page itself", (sh.w, sh.h, sh.pixels[:24] == bytes(s.pages[4][72 * 320:72 * 320 + 24])), (24, 32, True))

# --- Task 2: the sequence
BLACK = [(0, 0, 0)] * 256
f = sequences.SeqScreen(DATA, rng=random.Random(1))
f.palette = [(200, 200, 200)] * 256
expect("fadeToBlack(0x54) lasts 1400 ms (delay/60 s)", abs(sum(sequences.fade(f, BLACK, 0x54)) - 1400) <= 60, True)
expect("... and ends black", f.palette == BLACK, True)


def shot(seq, name):
    from PIL import Image
    im = Image.frombytes("P", (320, 200), bytes(seq.pages[0]))
    im.putpalette([v for c in seq.palette for v in c][:768])
    im.convert("RGB").resize((640, 400), Image.NEAREST).save(SHOTS / name)


s = sequences.SeqScreen(DATA, rng=random.Random(1))
gen = sequences.council(s)
total, phase, waits, error = 0, None, 0, None
try:
    for n, wait in enumerate(gen):                 # (review focus 5: the hands at x = -3 must not raise)
        if s.council_phase != phase:
            if phase:
                shot(s, f"{phase}.png")
            phase = s.council_phase
        if phase == "waiting":
            waits += 1
            if waits > 20:
                break
        else:
            total += wait
        if n > 5000:
            break
except Exception as exc:                            # noqa: BLE001
    error = repr(exc)
expect("runs without an error", error, None)
expect("reaches the endless wait (review focus 4)", (phase, waits > 20), ("waiting", True))
expect("... yielding 100 ms there", wait, 100)
expect(f"length before the wait {total / 1000:.1f} s: 40-120 s", 40000 <= total <= 120000, True)
shot(s, "waiting.png")
rows = lambda y1, y2: any(s.pages[0][y * 320:(y + 1) * 320].strip(b"\0") for y in range(y1, y2))
only_fill = all(set(s.pages[0][y * 320:(y + 1) * 320]) <= {sequences.COUNCIL_FILL} for y in range(170, 187))
expect("the last line is drawn at y 92; 170-186 hold only the fill", (rows(92, 107), only_fill), (True, True))
expect("the palette is the council's at the end", s.palette[:32] == s.base_palette[:32], True)

# --- Task 4: the redraw pack gets the council's pictures, by the names the game uses
import export_assets
xout = Path(OUT) / "council_export"
shutil.rmtree(xout, ignore_errors=True)
export_assets.export_council(export_assets.Exporter(DATA, xout))
got = sorted(p.name for p in (xout / "screens").iterdir())
expect("exported", got, ["COUNCILA_CPS.png", "COUNCILB_CPS.png", "TEXT2_CPS.png"])
expect("... the names the game looks for", sequences.screen_keys("COUNCILA.CPS")[0], "screens/COUNCILA_CPS")
from PIL import Image
im = Image.open(xout / "screens" / "COUNCILB_CPS.png").convert("RGB")
expect("... in the council's colours (not all black)", im.getbbox() is not None and len(im.getcolors(65536) or []) > 16, True)

print("FAILS:", fails)
sys.exit(1 if fails else 0)
