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

"""The right stick at the walls in EOB3 (eob3_pad.Mapper._aim): a flick reaches what hangs there - plaques, buttons, levers,
locks, buttons hidden low - each by its own rectangle, as EOB1/2's. Real flicks in the game; what EOB3 then tells the thing.
"""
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
    print("skip: EOB3_DATA not set")
    sys.exit(0)

import magic
from aesop import acts3, gambits3, host, iteminfo3, party3, rules3
from aesop.screen import Screen

SEEN, HOOKS, SAID, BUSY = {}, {}, [], [False]
gambits3.update = lambda *a, **k: None                   # (no gambits: only what's done here)
_tick, _print = host.Host._pad_tick, Screen.print_text


def tick(self, ms):
    _tick(self, ms)
    if BUSY[0]:
        return
    for at in sorted(k for k in HOOKS if k <= self.frames):
        BUSY[0] = True
        HOOKS.pop(at)(self)
        BUSY[0] = False


def say(self, wnd, text):
    SAID.append(text.strip())
    return _print(self, wnd, text)


host.Host._pad_tick, Screen.print_text = tick, say


def run(name, hooks, script=()):
    HOOKS.clear()
    HOOKS.update(hooks)
    base = Path(OUT) / f"eob3_flicks_{name}"
    shutil.rmtree(base, ignore_errors=True)
    host.run(DATA3, input_script=sorted(list(script) + [(max(list(hooks) + [t for t, _a in script]) + 10, ("close",))],
                                        key=lambda a: a[0]),
             window=(1280, 800), save_base=base, layout="wide", graphics="enhanced_smooth", start="quick")


def send(h, obj, name, *args):
    return h.runtime.objects.send(obj, acts3.msg(h.runtime, name), list(args))


def things(h, cls):
    ob = h.runtime.objects
    return [i for i in range(1000, 2000) if ob.lookup(i) >= 0 and ob.is_a(ob.class_of(i), cls)]


def to(level, x, y, facing):
    def go(h):
        send(h, 0, "move", x, y, level, facing)
        for i in things(h, "NPC"):                       # (nobody to disturb the work)
            send(h, i, "remove")
            h.runtime.rt_destroy_object([i])
        send(h, 0, "draw view", 0)
    return go


CLICKED = []
WAYS = {"up": (0, -1), "up_right": (0.8, -0.8), "right": (1, 0), "down": (0, 1)}


def flick(t, way):
    x, y = WAYS[way]
    return [(t, ("pad", "axis", "rightx", float(x))), (t, ("pad", "axis", "righty", float(y))),
            (t + 4, ("pad", "axis", "rightx", 0.0)), (t + 4, ("pad", "axis", "righty", 0.0))]


def listen(h):
    h.runtime.objects.wrap(acts3.msg(h.runtime, "user click"), lambda i, a, p: (CLICKED.append(i), p())[1])


# (where the party stands: level, x, y, facing; the flick; what should be clicked)
PLACES = [("a plaque of the tomb", (1, 17, 16, 1), "up", 1080),
          ("a plaque of its second level", (2, 14, 20, 2), "up", 1090),
          ("a plaque with a button under it: up and to the side, the plaque", (2, 5, 22, 1), "up_right", 1142),
          ("a lever under a plaque", (1, 4, 3, 2), "up", 1085),
          ("... and the plaque", (1, 4, 3, 2), "up_right", 1081),
          ("a door's button", (1, 5, 5, 1), "right", 1031),
          ("a button hidden low in the wall", (1, 30, 19, 0), "right", 1212),
          ("... up, the button under that plaque (the party falls)", (2, 5, 22, 1), "up", 1141)]
hooks, script, got = {95: listen}, [], {}
for n, (label, at, way, _want) in enumerate(PLACES):
    t = 100 + 30 * n

    def go(h, at=at):
        to(*at)(h)
        CLICKED.clear()
        SAID.clear()

    hooks[t] = go
    script += flick(t + 8, way)
    hooks[t + 26] = lambda h, n=n: got.update({n: (list(CLICKED), " ".join(SAID)[:60])})
run("walls", hooks, script)
for n, (label, _at, way, want) in enumerate(PLACES):
    expect(f"{label} ({way})", got[n][0], [want])
    print("      ", got[n][1])
print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
