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


"""(EOB3 step E3-2) aesop.host: EOB3 in our window (headless here: SDL's dummy driver) -
the title menu presented at 30 fps, input fed by a script: "Abandon the Quest" quits,
closing the window quits, "Gather a New Party" comes back to the menu for now (E3-6).
Saves the last frame as tests/_out/eob3_host_menu.png. Skips without EOB3_DATA."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
import os
import statistics
import subprocess
import sys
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


if not DATA3:
    print("skip: EOB3_DATA not set")
    sys.exit(0)

from aesop import host
from _aesop_png import save_indexed

ABANDON = (160, 142)          # window 6, (78,139)-(248,146)
NEW_PARTY = (160, 126)        # window 4, (78,123)-(248,130)

code, h = host.run(DATA3, input_script=[(20, ("click", *ABANDON))], window=(640, 400))
expect("abandon quits", code, 0)
expect("menu frames", 15 <= h.frames <= 60, True)
per = [n for n in h.ops_per_frame if n]
print(f"   frames {h.frames}, ops per frame: median {statistics.median(per) if per else 0:.0f}, "
      f"max {max(per) if per else 0}")
save_indexed(Path(OUT) / "eob3_host_menu.png", h.last_frame, h.last_palette)

code, h = host.run(DATA3, input_script=[(5, ("close",))], window=(640, 400))      # Review Focus 4
expect("close quits", code, 0)
expect("closed at once", h.frames <= 8, True)

code, h = host.run(DATA3, input_script=[(20, ("click", *NEW_PARTY)), (70, ("click", *ABANDON))],
                   window=(640, 400))
expect("new party: back to the menu, then abandon", code, 0)
expect("it went round", [p for p in h.relaunches], ["chgen"])

code, h = host.run(DATA3, input_script=[(20, ("key", 27)), (40, ("close",))], window=(640, 400))
expect("a key doesn't break it", code, 0)

# Review fix: the chain doesn't run out after 20 trips to the menu and back
trips = [(15 + 12 * i, ("click", *NEW_PARTY)) for i in range(22)]
code, h = host.run(DATA3, input_script=trips + [(15 + 12 * 22 + 15, ("click", *ABANDON))], window=(640, 400))
expect("22 round trips", (code, len(h.relaunches)), (0, 22))

# Review fix: after a pixel fade the whole new picture is shown (dirty for the next present)
from aesop.runtime import Runtime
from aesop.res import ResFile
from aesop.vm import Interpreter
from aesop.objects import ObjectSystem
hh = host.Host(window=(640, 400))
res = ResFile(Path(DATA3) / "EYE.RES")
rt = Runtime(res, host=hh)
vm = Interpreter(None, rt)
rt.attach(ObjectSystem(res, vm), vm)
hh.bind(rt, vm)
hh.present()
rt.screen.fill_rect(0, 0, 319, 199, 5)
hh.pixel_fade((10, 10, 20, 20), 3)
expect("fade: outside the rect is the new picture", hh.last_frame[0], 5)
hh.close()

# the program's own flag
p = subprocess.run([sys.executable, str(Path(SRC) / "eob.py"), "--eob3", "/nonexistent/eob3"],
                   capture_output=True, text=True, timeout=60, env=dict(os.environ))
expect("--eob3 without the game", (p.returncode, "No EOB3 folder" in p.stdout, "Traceback" in p.stderr),
       (1, True, False))

print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
