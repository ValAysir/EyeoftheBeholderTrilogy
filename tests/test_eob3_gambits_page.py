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

"""(EOB3 step E3-8d) The gambits page in EOB3's inventory (aesop.gambits_page + the host): the
stop after EOB3's two pages, with the mouse and the pad, in both layouts. Needs EOB3_DATA."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
import os
import shutil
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
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


if not DATA3:
    print("skip: needs EOB3_DATA")
    print("all ok")
    sys.exit(0)

from aesop import host, gambits3, gambits_page

SEEN = {}
orig = host.Host._pad_tick


def tick(self, ms):
    orig(self, ms)
    inv = self._inventory()
    SEEN[self.frames] = (inv[0] if inv else None, self.gambits_page,
                         self.page_sheet.picking if self.page_sheet else None,
                         {k: [list(g) for g in v["list"]] for k, v in self.gambit_state.items()},
                         {k: v["on"] for k, v in self.gambit_state.items()}, gambits3.busy(self))
    if self.gambits_page:
        SEEN.setdefault("frame", bytes(self.frame_surface.get_buffer().raw)[:64000])


host.Host._pad_tick = tick


def w(x, y):                           # (the classic window at 640x400: twice the game's pixels)
    return 2 * x, 2 * y


def run(tag, script, layout="original"):
    SEEN.clear()
    b = Path(OUT) / "gambits_page" / tag
    shutil.rmtree(b, ignore_errors=True)
    code, h = host.run(DATA3, input_script=sorted(script, key=lambda s: s[0]) + [(script[-1][0] + 30, ("close",))],
                       window=(640, 400), save_base=b, layout=layout, start="quick")
    return h


CORNER = (310, 157)
# the mouse: the portrait opens the inventory, the corner steps the pages
h = run("mouse", [(120, ("wclick", *w(200, 25))), (140, ("wclick", *w(*CORNER))), (160, ("wclick", *w(*CORNER))),
                  (180, ("wclick", *w(200, 53))), (200, ("wclick", *w(200, 64))),
                  (220, ("wclick", *w(190, 153))), (240, ("wclick", *w(*CORNER)))])
expect("EOB3's equipment page, then its character page", (SEEN[135][0], SEEN[155][0]), (1, 2))
expect("the corner again: our gambits page", (SEEN[175][0], SEEN[175][1]), (2, True))
expect("... busy: no gambit acts while it's open", SEEN[175][5], True)
expect("the first condition clicked: its list", SEEN[195][2], (0, "cond"))
first = next(iter(SEEN[215][3].values()), [[""]])[0][0] if SEEN[215][3] else ""
expect("'Single enemy' picked (the list's third line)", first, "single")
expect("ALL OFF: everyone's off", set(SEEN[235][4].values()), {False})
expect("the corner on our page: EOB3's first page", (SEEN[255][0], SEEN[255][1]), (1, False))

# the pad: Start the inventory, R1 R1 to ours, A a list, B closes it, L1 back
press = lambda at, name: [(at, ("pad", "button", name)), (at + 4, ("pad", "button_up", name))]
h = run("pad", press(120, "start") + press(140, "rb") + press(160, "rb") + press(180, "a") + press(200, "b")
        + press(220, "lb") + [(250, ("pad", "axis", "leftx", 0.0))])
expect("pad: R1 R1 reach the gambits page", SEEN[175][:2], (2, True))
expect("... A opens the ON/OFF? no - the cursor starts on the first condition: its list", SEEN[195][2], (0, "cond"))
expect("... B closes the list, the page stays", SEEN[215][1:3], (True, None))
expect("... L1 back to EOB3's character page", SEEN[235][:2], (2, False))
h = run("pad L1", press(120, "start") + press(140, "lb") + [(180, ("pad", "axis", "leftx", 0.0))])
expect("pad: L1 from EOB3's first page goes round to ours", SEEN[175][:2], (2, True))

# drawn: the frame the window shows has the page (its background over the character info)
expect("drawn into the frame (classic)", "frame" in SEEN, True)
h = run("wide", [(120, ("click", 200, 25)), (140, ("click", *CORNER))] +
        press(170, "rb") + [(190, ("pad", "axis", "leftx", 0.0))], layout="wide")
expect("the wide layout: the page open and drawn", (SEEN[185][1], "frame" in SEEN), (True, True))

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
