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

"""(EOB3 step E3-8a, task 2) A controller in the EOB3 window (SDL's dummy driver; pad input
from the script as ("pad", ...)): the stick walks, Start opens and closes the inventory, a
hold released when the inventory closes or the pad goes, the camp's menu found, the mouse
hiding the pad's frame. Needs EOB3_DATA (with SAVEGAME)."""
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


if not DATA3 or not (Path(DATA3) / "SAVEGAME").is_dir():
    print("skip: EOB3_DATA (with SAVEGAME) needed")
    sys.exit(0)

from aesop import host
from _aesop_png import save_indexed

START = [(20, ("click", 160, 118)), (60, ("click", 60, 21))]      # Continue, Quick Start Party


def press(at, name, hold=4):
    return [(at, ("pad", "button", name)), (at + hold, ("pad", "button_up", name))]


def run(tag, script):
    base = Path(OUT) / "padplay" / tag
    shutil.rmtree(base, ignore_errors=True)
    return host.run(DATA3, input_script=START + sorted(script, key=lambda s: s[0]) + [(script[-1][0] + 60, ("close",))],
                    window=(640, 400), save_base=base)


code, h = run("walk", [(200, ("pad", "axis", "lefty", -1.0)), (204, ("pad", "axis", "lefty", 0.0))])
expect("stick up: a step forward (EOB3's up key)", [c for f, c in h.keys_posted if f >= 200][:1], [0x4800])
expect("the dungeon seen", "dungeon" in h.pad_screens, True)

expect("the pad's buttons on the row's hands", sorted(h.hand_buttons_shown), ["a", "b", "x", "y"])

code, h = run("inventory", press(200, "start") + press(300, "start") + [(360, ("pad", "axis", "leftx", 0.0))])
expect("Start: the inventory, Start again: closed", h.pad_screens[-2:], ["inventory", "dungeon"])

code, h = run("shot", press(200, "start") + press(260, "dpad_right") + [(320, ("pad", "axis", "leftx", 0.0))])
h.pg.image.save(h.canvas, str(Path(OUT) / "eob3_pad_inventory.png"))     # (the window: our frame on it)
expect("the frame drawn on the inventory's slot", h.pad_frame_shown, True)

expect("... none over the inventory", h.hand_buttons_shown, [])

code, h = run("held", [(200, ("pad", "button", "y")), (240, ("pad", "button", "start")), (244, ("pad", "button_up", "start")),
                       (300, ("pad", "button_up", "y"))])
expect("a hold across the inventory opening: released by the end", h._left, False)        # Review Focus 2
expect("Start during a hold: the inventory still opens", "inventory" in h.pad_screens, True)

from aesop import events as _events                    # (final review) the buttons a tap/hold/tap sends
_log = []
_orig_mb = _events.EventSystem.mouse_button


def _mb(self, left, right):
    _log.append((left, right))
    return _orig_mb(self, left, right)


_events.EventSystem.mouse_button = _mb
code, h = run("taps", press(200, "y") + press(260, "y", hold=20) + press(330, "y") + [(400, ("pad", "axis", "leftx", 0.0))])
_events.EventSystem.mouse_button = _orig_mb
rights = [i for i in range(len(_log)) if _log[i][1] and (i == 0 or not _log[i - 1][1])]
expect("tap, hold, tap: two right clicks, the hold no right button", (len(rights), any(l and r for l, r in _log)), (2, False))
expect("...and nothing left down", (h._left, h._right), (False, False))

code, h = run("turn", [(200, ("pad", "axis", "leftx", 1.0)), (203, ("pad", "axis", "leftx", 0.0))])
before = [p for p in h.positions if p[0] < 200][-1]
after = h.positions[-1]
expect("stick right: a turn (same square, new facing)", (after[1:4] == before[1:4], after[4] != before[4]), (True, True))

code, h = run("spells", [(200, ("pad", "axis", "lefttrigger", 1.0)), (203, ("pad", "axis", "lefttrigger", 0.0))]
              + press(220, "x") + press(280, "dpad_down") + press(320, "b") + [(380, ("pad", "axis", "leftx", 0.0))])
backs = [f for f, c in h.keys_posted if c == 0x5000 and f >= 280]
expect("the book: the spells screen, no step back, B closes it", ("spells" in h.pad_screens, backs, h.pad_screens[-1]),
       (True, [], "dungeon"))

code, h = run("unplug", [(200, ("pad", "button", "y")), (240, ("pad", "axis", "lefty", -1.0)), (250, ("pad", "unplug")),
                         (300, ("pad", "axis", "leftx", 0.0))])
walks = [f for f, c in h.keys_posted if c == 0x4800 and f > 260]
expect("unplugged while held: nothing held, no more walking", (h._left, h.pad.held, walks), (False, None, []))  # RF 1

code, h = run("camp", press(200, "back") + press(260, "dpad_down") + [(320, ("pad", "axis", "leftx", 0.0))])
expect("Back: the camp, a menu", "menu" in h.pad_screens, True)

import eob3_pad as P                                    # (pad swap) the names clicked, logged
nm = lambda i: P.centre(P.NAMES[i])
code, h = run("mouseswap", [(200, ("rclick",) + nm(0)), (260, ("rclick",) + nm(3)), (330, ("pad", "axis", "leftx", 0.0))])
expect("mouse swap logged, and swapped", (h.messages.lines[-2:], h.names.get(0)),
       (["Swapping Sir Mikeal...", "...with Lady Reeya"], "Lady Reeya"))
code, h = run("sameswap", [(200, ("rclick",) + nm(0)), (260, ("rclick",) + nm(0)), (330, ("pad", "axis", "leftx", 0.0))])
expect("same name twice: no second line, state cleared", (h.messages.lines[-1], h.swap_first), ("Swapping Sir Mikeal...", None))
HOLD = 2000 * 30 // 1000 + 4
swap = [(200, ("pad", "axis", "lefttrigger", 1.0)), (200, ("pad", "axis", "righttrigger", 1.0)),
        (200 + HOLD, ("pad", "axis", "lefttrigger", 0.0)), (200 + HOLD, ("pad", "axis", "righttrigger", 0.0))]
t = 200 + HOLD + 10
_orig_tick = host.Host._pad_tick


def _shot(self, ms):
    _orig_tick(self, ms)
    if self.frames == t + 20:
        self.pg.image.save(self.canvas, str(Path(OUT) / "eob3_pad_swap.png"))     # ("Swapping. . ." and the frame)


host.Host._pad_tick = _shot
code, h = run("padswap", swap + press(t, "a") + press(t + 30, "dpad_right") + press(t + 60, "dpad_down")
              + press(t + 90, "a") + [(t + 150, ("pad", "axis", "leftx", 0.0))])
expect("pad swap: boxes 0 and 3 changed places, logged", (h.names.get(0), h.names.get(3), h.messages.lines[-2:]),
       ("Lady Reeya", "Sir Mikeal", ["Swapping Sir Mikeal...", "...with Lady Reeya"]))
host.Host._pad_tick = _orig_tick

# (final review) the log follows the game's own swap across the inventory and the camp
code, h = run("invbetween", [(200, ("rclick",) + nm(0)), (240, ("click",) + P.centre(P.PORTRAITS[1])),
                             (300, ("click",) + P.centre(P.HEADER)), (360, ("rclick",) + nm(3)), (420, ("pad", "axis", "leftx", 0.0))])
expect("inventory between the picks: still logged as one swap", (h.messages.lines[-2:], h.swap_first, h.names.get(0)),
       (["Swapping Sir Mikeal...", "...with Lady Reeya"], None, "Lady Reeya"))
code, h = run("incamp", [(200, ("click",) + P.centre(P.CAMP)), (260, ("rclick",) + nm(0)), (300, ("rclick",) + nm(3)),
                         (360, ("pad", "axis", "leftx", 0.0))])
expect("both picks in the camp: logged", (h.messages.lines[-2:], h.swap_first),
       (["Swapping Sir Mikeal...", "...with Lady Reeya"], None))
t2 = 200 + HOLD + 10
code, h = run("padinvb", swap + press(t2, "a") + [(t2 + 30, ("click",) + P.centre(P.PORTRAITS[1])),
                                                  (t2 + 90, ("click",) + P.centre(P.HEADER))]
              + press(t2 + 150, "b") + [(t2 + 200, ("pad", "axis", "leftx", 0.0))])
expect("pad pick, mouse inventory, pad B: one line, let go",
       (h.messages.lines.count("Swapping Sir Mikeal..."), h.swap_first), (1, None))

code, h = run("mouse", press(200, "dpad_down") + [(240, ("move", 50, 50))])
expect("the mouse moved: the pad's frame hidden", h.pad_frame_shown, False)              # Review Focus 4
print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
