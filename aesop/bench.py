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
aesop.bench - how fast the AESOP interpreter runs here (EOB3 step E3-1):
EOB --aesop-bench [EOB3 folder]. Prints a short report and saves it as
saves/aesop_bench.txt. Two speeds: a tight bytecode loop (the interpreter
alone) and EYE.RES's own start-up code with stand-in built-ins.

The folder: the one given; else EOB3_DATA; else a folder holding EYE.RES
near the program (a few levels down, as the launcher looks for the games).
"""
from __future__ import annotations

import os
import platform
import sys
import time
from pathlib import Path

MISSING = "No EOB3 folder found (the one with EYE.RES). Run: EOB --aesop-bench <folder>"
GUESS_OPS = 50_000            # a guess at one dungeon redraw's ops, until E3-2 measures one


def _eye_res(folder) -> Path | None:
    p = Path(folder)
    try:
        if not p.is_dir():
            return None
        for f in p.iterdir():
            if f.name.upper() == "EYE.RES" and f.is_file():
                return f
    except OSError:                        # unreadable: as if it weren't there
        return None
    return None


def find_res(data_dir: str | None) -> Path | None:
    if data_dir:
        return _eye_res(data_dir)
    if os.environ.get("EOB3_DATA"):
        found = _eye_res(os.environ["EOB3_DATA"])
        if found:
            return found
    try:
        import paths
        here = paths.app_dir()
    except Exception:                      # noqa: BLE001 (no program folder: nothing to search)
        return None
    for root in (here, here.parent, here.parent.parent):
        depth0 = len(root.parts)
        for dirpath, dirnames, filenames in os.walk(root):
            if len(Path(dirpath).parts) - depth0 >= 4:
                dirnames[:] = []
            dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in ("__pycache__", "saves")]
            if any(f.upper() == "EYE.RES" for f in filenames):
                return _eye_res(dirpath)
    return None


def loop_code(iterations: int) -> bytes:
    """A handler counting a local up to `iterations`: 7 ops a turn (LAW INC SAW PUSH LNGC LT BRT)."""
    n = iterations.to_bytes(4, "little", signed=True)
    return bytes([6, 0,                         # locals: THIS + one long
                  0x2D, 4, 0,                   # 2: LAW  @4
                  0x1B,                         # 5: INC
                  0x30, 4, 0,                   # 6: SAW  @4  (a word: the count stays below 32768 a pass)
                  0x04,                         # 9: PUSH
                  0x1F, *n,                     # 10: LNGC iterations
                  0x15,                         # 15: LT
                  0x00, 2, 0,                   # 16: BRT 2
                  0x56])                        # 19: END


def run(data_dir: str | None = None) -> tuple[int, str]:
    from aesop.boot import boot
    from aesop.res import ResFile, ResError
    from aesop.vm import Interpreter

    res_path = find_res(data_dir)
    if res_path is None:
        return 1, MISSING
    try:
        res = ResFile(res_path)
    except ResError as err:
        return 1, f"Can't read {res_path}: {err}"

    lines = ["AESOP interpreter speed (EOB3 step E3-1)",
             f"  platform: {platform.system()} {platform.machine()}, Python {platform.python_version()}"
             + (" (packaged)" if getattr(sys, "frozen", False) else "")]
    # 1. the interpreter alone: 20 passes of 7,000 turns of a 7-op loop, about a million ops
    vm = Interpreter(None, None)
    code = loop_code(7_000)
    t0 = time.perf_counter()
    for _ in range(20):
        vm.execute(code)
    loop_s = time.perf_counter() - t0
    loop_rate = vm.ops / loop_s
    lines.append(f"  bytecode loop: {vm.ops:,} ops in {loop_s:.3f} s = {loop_rate:,.0f} ops/s")
    # 2. the game's own start-up code (stand-in built-ins), a million ops
    r = boot(res, max_ops=1_000_000)
    boot_rate = r.ops / r.seconds if r.seconds else 0.0
    lines.append(f"  EYE.RES start-up: {r.ops:,} ops in {r.seconds:.3f} s = {boot_rate:,.0f} ops/s "
                 f"({len(r.calls):,} built-in calls)")
    slow = min(loop_rate, boot_rate) or 1.0
    lines.append(f"  estimate: {GUESS_OPS / slow * 1000:.1f} ms per 50,000 ops "
                 "(a guess at one dungeon redraw; E3-2 measures a real one; 33 ms is one frame at 30 fps)")
    return 0, "\n".join(lines)


def _box(text: str) -> None:
    """A message box: the Windows EOB.exe has no console to print to."""
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, text, "Eye of the Beholder - AESOP speed", 0x40)
        except Exception:                  # noqa: BLE001 (nowhere else to say it)
            pass


def main(argv: list[str], show=None) -> int:
    """eob.py --aesop-bench [folder]: the report printed (or, with no console, in a box) and
    saved; returns the exit code."""
    folder = argv[0] if argv else None
    code, text = run(folder)
    if code == 0:
        try:
            import paths
            out = paths.save_dir() / "aesop_bench.txt"
            out.write_text(text + "\n")
            text += f"\n  saved: {out}"
        except OSError as err:
            text += f"\n  (couldn't save the report: {err})"
    if sys.stdout is None:                 # the windowed Windows build
        (show or _box)(text)
    else:
        print(text)
    return code
