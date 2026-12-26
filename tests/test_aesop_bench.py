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


"""(EOB3 step E3-1) aesop.bench: the interpreter's speed report (EOB --aesop-bench), and its
answer when there's no EOB3 folder. The report part skips without EOB3_DATA."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
import os
import subprocess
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


from aesop import bench

MISSING = "No EOB3 folder found (the one with EYE.RES). Run: EOB --aesop-bench <folder>"
code, text = bench.run("/nonexistent/eob3")                  # Review Focus 5
expect("no folder", (code, text), (1, MISSING))

# Review fix: an unreadable folder is the same clear line, not a traceback
import pathlib
real_iterdir = pathlib.Path.iterdir
def refuse(self):
    raise PermissionError(13, "Permission denied", str(self))
pathlib.Path.iterdir = refuse
try:
    unreadable = bench.run(OUT)
finally:
    pathlib.Path.iterdir = real_iterdir
expect("unreadable folder", unreadable, (1, MISSING))

# Review fix: the Windows EOB.exe has no console (sys.stdout is None): the result goes in a box
shown = []
real_stdout = sys.stdout
sys.stdout = None
try:
    rc = bench.main(["/nonexistent/eob3"], show=shown.append)
finally:
    sys.stdout = real_stdout
expect("no console: shown", (rc, shown), (1, [MISSING]))

if DATA3:
    code, text = bench.run(DATA3)
    print(text)
    expect("report ok", code, 0)
    expect("two speeds", text.count("ops/s"), 2)
    expect("estimate", "ms per 50,000 ops" in text, True)
    # the game's own entry point: prints the report, saves it, exits with its code, no window
    env = dict(os.environ, EOB_SAVE_DIR=str(Path(OUT) / "saves"))
    p = subprocess.run([sys.executable, str(Path(SRC) / "eob.py"), "--aesop-bench", DATA3],
                       capture_output=True, text=True, env=env, timeout=300)
    expect("eob.py exit", p.returncode, 0)
    expect("eob.py prints", "ops/s" in p.stdout, True)
    saved = Path(OUT) / "saves" / "aesop_bench.txt"
    expect("saved", saved.exists() and "ops/s" in saved.read_text(), True)
    p = subprocess.run([sys.executable, str(Path(SRC) / "eob.py"), "--aesop-bench", "/nonexistent/eob3"],
                       capture_output=True, text=True, env=env, timeout=60)
    expect("eob.py no folder", (p.returncode, "No EOB3 folder" in p.stdout, "Traceback" in p.stderr),
           (1, True, False))
else:
    print("skip: EOB3_DATA not set (report)")

print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
