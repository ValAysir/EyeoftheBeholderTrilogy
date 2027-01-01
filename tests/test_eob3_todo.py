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

"""EOB3's "something left to do" on the automap (aesop.todo3, games/eob3/map_todo): on all fourteen levels every place
listed is one the party can stand at; locks, their doors, puzzles and the items for them marked only once beside them,
and no longer once opened, solved, taken; blue, purple with an item on the floor."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
import os
import shutil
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
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


if not DATA3:
    print("skip: EOB3_DATA not set")
    sys.exit(0)

import renderer as R
from aesop import acts3, automap3, gambits3, host, todo3
from games.eob3 import map_todo as D

SEEN, HOOKS, BUSY = {}, {}, [False]
gambits3.update = lambda *a, **k: None
_tick = host.Host._pad_tick


def tick(self, ms):
    _tick(self, ms)
    if BUSY[0]:
        return
    for at in sorted(k for k in HOOKS if k <= self.frames):
        BUSY[0] = True
        HOOKS.pop(at)(self)
        BUSY[0] = False


host.Host._pad_tick = tick
ALL = automap3.Walked()
ALL.levels = {n: bytearray([255] * 128) for n in range(1, 15)}
NONE = automap3.Walked()


def send(h, obj, name, *args):
    return h.runtime.objects.send(obj, acts3.msg(h.runtime, name), list(args))


def look(h, walked=ALL, events=()):
    level = h._party()[0]
    return todo3.Look(h.runtime, level, automap3.read(h.runtime), automap3.things(h.runtime, level), walked, set(events))


def at(blocks):
    return {(b % 32, b // 32) for b in blocks}


def spot(h, x, y, side):
    """Where that place alone is marked."""
    q = look(h)
    q.mark(x, y, side)
    return at(q.out)


HIDDEN = {(1, 4, 4), (1, 15, 1), (1, 3, 20), (1, 18, 27), (1, 21, 13), (1, 23, 13)}     # (behind secret walls, till opened)
DONE_AT_FIRST = {(12, 18, 15), (12, 19, 17), (12, 21, 16)}                              # (a trap: to do once it shuts)


def level(n):
    def go(h):
        q = look(h)
        got = at(q.blocks())
        bad = [(n, *s) for p in D.PUZZLES[n] for s in p.spots if len(spot(h, *s)) != (4 if s[2] == 15 else 1)]
        bad += [(n, *t) for p in D.PUZZLES[n] for t in p.done if t[0] == "walked" and not q.open(t[1], t[2])]
        done = [(n, *s) for p in D.PUZZLES[n] if all(q.is_done(t) for t in p.done if t[0] != "walked")
                and not any(t[0] == "walked" for t in p.done) for s in p.spots]
        SEEN.setdefault("bad", set()).update(b[:3] for b in bad)
        SEEN.setdefault("done", set()).update(b[:3] for b in done)
        SEEN.setdefault("count", {})[n] = len(got)
        SEEN.setdefault("unseen", set()).update(at(look(h, NONE).blocks()))
        t0 = time.perf_counter()
        look(h).blocks()
        SEEN["ms"] = max(SEEN.get("ms", 0), (time.perf_counter() - t0) * 1000)
    return go


def thing(h, cls, x=None, y=None):
    ob = h.runtime.objects
    return next(i for i in range(len(ob.list)) if ob.lookup(i) >= 0 and ob.class_of(i) == cls
                and (x is None or tuple(ob.statics(i)[2:4]) == (x, y)))


def temple1(h):
    """Level 11: an altar answered; the fountain and the statue, by the journal; the holy symbols' altars."""
    ob = h.runtime.objects
    a = at(look(h).blocks())
    send(h, 1006, "disable")
    b = at(look(h).blocks())
    c = at(look(h, events={"fountain", "statue"}).blocks())
    send(h, 1063, "enable")
    d = at(look(h).blocks())
    SEEN["11"] = [sorted(a - b), sorted(b - c), sorted(b - d)]


def temple3(h):
    """Level 13: a lock opened, its door and its key no longer; a beacon lit; an item picked up."""
    ob = h.runtime.objects
    lock = thing(h, "temple copper lock", 17, 6)
    a = at(look(h).blocks())
    send(h, lock, "set state", 1)
    b = at(look(h).blocks())
    send(h, 1020, "set state", 1)
    c = at(look(h).blocks())
    ember = thing(h, "ember of hope", 20, 3)
    ob.statics(ember)[0:2] = automap3.IN_HAND.to_bytes(2, "little")
    d = at(look(h).blocks())
    ob.statics(ember)[0:2] = b"\xff\xff"
    SEEN["13"] = [sorted(a - b), sorted(b - c), sorted(c - d)]
    for i in range(1000, 2000):
        if ob.lookup(i) >= 0 and ob.is_a(ob.class_of(i), "locks"):
            send(h, i, "set state", 1)
    key = thing(h, "copper key", 28, 2)
    SEEN["spare key"] = (28, 2) in b, (28, 2) in at(look(h).blocks()), key > 0
    h.walked = automap3.Walked()
    send(h, 0, "move", 20, 3, 13, 1)
    send(h, 0, "draw view", 0)


def drawn(h):
    """The map box's colours: the ember's square under the party purple, seen from the next square too."""
    h.present()
    SEEN["drawn"] = at(h.map_todo)
    import widescreen as W
    x, y, w, hh = h.wide._dst(W.MAP_BOX)
    c = max(4, round(W.MAP_CELL * h.wide.k))
    cx, cy = x + w // 2, y + hh // 2
    SEEN["colour"] = tuple(h.canvas.get_at((cx + c // 2 - 4, cy - c // 2 + 3)))[:3]
    h.pg.image.save(h.canvas, str(Path(OUT) / "eob3_todo.png"))


for n in range(1, 15):
    HOOKS[100 + 12 * n] = lambda h, n=n: send(h, 0, "move", *((20, 3) if n == 13 else (16, 16)), n, 0)
    HOOKS[108 + 12 * n] = level(n)
HOOKS.update({280: lambda h: send(h, 0, "move", 16, 16, 11, 0), 288: temple1,
              295: lambda h: send(h, 0, "move", 20, 3, 13, 0), 303: temple3, 340: drawn})
base = Path(OUT) / "eob3_todo"
shutil.rmtree(base, ignore_errors=True)
host.run(DATA3, input_script=[(350, ("close",))], window=(1280, 800), save_base=base, layout="wide",
         graphics="enhanced_smooth", start="quick")

expect("each place is one the party can stand at", SEEN["bad"] - HIDDEN, set())
expect("no puzzle solved to begin with", SEEN["done"], DONE_AT_FIRST)
expect("nothing marked where the party hasn't been", SEEN["unseen"], set())
print("     marks a level, all of it seen:", SEEN["count"])
expect("every level with puzzles has some", [n for n, c in SEEN["count"].items() if not c], [3, 4])
expect("famine, pestilence, drought, war: the drought's cup given", (9, 22) in SEEN["11"][0] or (11, 22) in SEEN["11"][0], True)
expect("... fountain and statue, by the journal", len(SEEN["11"][1]) >= 5, True)
expect("... a holy symbol on its altar", SEEN["11"][2], [(5, 6)])
expect("a lock opened: it and its door", SEEN["13"][0], [(16, 5), (16, 6)])
expect("... a beacon lit", SEEN["13"][1], [(16, 2)])
expect("... an ember picked up", SEEN["13"][2], [(20, 3)])
expect("a key lying about: while a lock of its kind is shut", SEEN["spare key"], (True, False, True))
expect("played: only what's by the party", SEEN["drawn"], {(20, 3)})
expect("... purple, the item and what it's for", SEEN["colour"], R.MAP_MARK_COLOURS[3])
print(f"     {SEEN['ms']:.1f} ms a look (twice a second)")
expect("quick enough", SEEN["ms"] < 25, True)
print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
