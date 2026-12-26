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


"""(EOB3 step E3-3) Playing EOB3 in our window (headless: SDL's dummy driver): title menu ->
Continue the Quest -> the Quick Start Party slot -> the graveyard; keys move and turn the
party; with the camp menu up a letter doesn't move it; a dungeon redraw's cost measured.
Skips without EOB3_DATA (with SAVEGAME)."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
import os
import shutil
import statistics
import sys
import time
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if ok or len(repr(got)) < 300 else repr(got)[:300],
          "" if ok else f"(wanted {want!r})"[:400])


if not DATA3 or not (Path(DATA3) / "SAVEGAME").is_dir():
    print("skip: EOB3_DATA (with SAVEGAME) not set")
    sys.exit(0)

from aesop import host
from _aesop_png import save_indexed

CONTINUE, QUICK_START = (160, 118), (60, 21)
base = Path(OUT) / "play"
shutil.rmtree(base, ignore_errors=True)
script = [(10, ("click", *CONTINUE)), (70, ("click", *QUICK_START)),
          (160, ("key", "w")), (200, ("key", "e")), (240, ("key", "q")), (280, ("key", "s")),
          (320, ("key", "c")), (380, ("key", "w")), (420, ("key", 27)),
          (760, ("close",))]
import hashlib
fingerprint = lambda: {f.name: hashlib.sha1(f.read_bytes()).hexdigest() for f in (Path(DATA3) / "SAVEGAME").iterdir()}
before = fingerprint()
t0 = time.process_time()
code, h = host.run(DATA3, input_script=script, window=(640, 400), save_base=base)
cpu = time.process_time() - t0
expect("ran to the end", code, 0)
moves = h.positions                         # (frame, level, x, y, facing) each time it changed
print("   positions:", moves)
places = [m[1:] for m in moves if m[1]]             # (level 0: the kernel before the save loads)
expect("loaded: level 3 (7,24) facing east", places[0] if places else None, (3, 7, 24, 1))
expect("W: a step east", (3, 8, 24, 1) in places or (3, 7, 24, 1) == places[-1] and len(places) > 1, True)
facings = [p[3] for p in places]
expect("E then Q turned", 2 in facings and facings.count(1) >= 2, True)
in_camp = [m for m in moves if 330 <= m[0] <= 415 and m[1]]
expect("no move while the camp menu is up", in_camp, [])          # Review Focus 3
expect("W typed as a letter in camp", [k for f, k in h.keys_posted if 375 <= f <= 385], [ord("w")])
expect("redraws measured only for dungeon moves", len(h.redraws) <= 4, True)
expect("no unknown built-ins", sorted(h.runtime.unknown), [])
red = h.redraws
if red:
    ops = [r[0] for r in red]
    ms = [r[1] for r in red]
    print(f"   redraws after a move: {len(red)}; ops median {statistics.median(ops):.0f} max {max(ops)}; "
          f"CPU ms median {statistics.median(ms):.1f} max {max(ms):.1f}")
expect("redraws measured", len(red) >= 2, True)
print(f"   CPU {cpu:.1f}s over {h.frames} frames ({h.frames / 30:.0f}s)")
expect("sleeps when idle", cpu < h.frames / 30 * 0.9, True)                # Review Focus 5
save_indexed(Path(OUT) / "eob3_play.png", h.last_frame, h.last_palette)
expect("the install's SAVEGAME untouched", fingerprint() == before, True)          # Review Focus 2
expect("the working copy is ours", (base / "eob3" / "SAVEGAME" / "ITEMS.TMP").is_file(), True)

print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
