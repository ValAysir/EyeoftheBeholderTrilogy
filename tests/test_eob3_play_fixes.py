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

"""EOB3 play fixes: an item held with the controller goes with the inventory's frame, and the floor is
reached with the inventory open; daggers and hammers (always thrown) wait for a foe their throw can
hit; a hurt monster flashes; graves and cut trees aren't blocks on the map."""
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


import eob3_pad
from aesop import acts3, automap3, gambits3, host, party3
from aesop.gambits3 import World

# --- the rules, on a world by hand ------------------------------------------------------------
DAGGER, SWORD = 1, 2
KINDS = {DAGGER: ("dagger", "weapons", "items"), SWORD: ("long sword", "weapons", "items")}
FLAGS = {DAGGER: 4, SWORD: 0}


class Doer:
    def __init__(self):
        self.n = 0

    def attack(self, pc, h):
        self.n += 1
        return True


def hand(box, item, region, dist, monster_dist=None):
    pc = party3.PC3(obj=30 + box, box=box, name="P", cls=0, levels=(9, 0, 0), hp=9, hp_max=9, food=100, status=0,
                    effects=0, hands=(item, 0), carried=[item], busy_hands=(False, False))
    m = party3.Mon3(obj=900, cls="m", x=10, y=10 - (monster_dist or dist), level=1, hp=9, undead=False,
                    turn_tried=False, region=region)
    w = World(party=[pc], monsters=[m], place=(1, 10, 10, 0), open_square=lambda x, y: True, running=[],
              kind=lambda i: KINDS[i][0], family=lambda i: KINDS.get(i, ()), memorised=lambda p, s: 0,
              arrows=lambda p: 0, spells=[], flags=lambda i: FLAGS[i])
    d = Doer()
    return bool(gambits3._hand(w, pc, 0, dist, True, d)) and d.n == 1


# (facing north: regions 0 and 2 are the left, 1 and 3 the right, 4 the whole square)
expect("a dagger, front left: foes on the left, on the right, filling the square",
       [hand(0, DAGGER, r, 1) for r in range(5)], [True, False, True, False, True])
expect("... front right", [hand(1, DAGGER, r, 1) for r in range(5)], [False, True, False, True, True])
expect("... from the row behind, three squares off", [hand(2, DAGGER, r, 3) for r in range(5)],
       [hand(0, DAGGER, r, 3) for r in range(5)])
expect("a sword still strikes either side ahead", [hand(0, SWORD, r, 1) for r in range(4)], [True] * 4)
expect("... and nothing further off", hand(0, SWORD, 0, 2), False)

# --- in play ------------------------------------------------------------------------------------
steps = {}
_tick = host.Host._pad_tick


def tick(self, ms):
    _tick(self, ms)
    if self.frames in steps:
        steps[self.frames](self)


host.Host._pad_tick = tick


def run(name, script, at, layout="wide", graphics="enhanced_smooth"):
    steps.clear()
    steps.update(at)
    base = Path(OUT) / f"eob3_play_fixes_{name}"
    shutil.rmtree(base, ignore_errors=True)
    try:
        host.run(DATA3, input_script=script, window=(1280, 800), save_base=base, layout=layout,
                 graphics=graphics, start="quick")
    except SystemExit:
        pass


def press(t, name, frames=4):
    return [(t, ("pad", "button", name)), (t + frames, ("pad", "button_up", name))]


def flick(t, value=1.0):
    return [(t, ("pad", "axis", "righty", value)), (t + 4, ("pad", "axis", "righty", 0.0))]


def calm(h):
    h.runtime.objects.around[acts3.msg(h.runtime, "party pursued?")] = lambda i, a, p: 0


seen = {}


def note(key):
    def f(h):
        lv, x, y, _f = h._party()
        seen[key] = (h._pad_screen(), h.pad_map.look.holding(), h._pointer_at(),
                     automap3.things(h.runtime, lv).get(y * 32 + x))
    return f


for layout, graphics in (("wide", "enhanced_smooth"), ("original", "original")):
    seen.clear()
    run("pad_" + layout, press(120, "start") + press(160, "a", 18) + press(200, "dpad_right") + press(220, "dpad_down")
        + flick(260) + flick(300) + [(345, ("close",))],
        {100: calm, 190: note("took"), 240: note("moved"), 285: note("dropped"), 330: note("again")}, layout, graphics)
    expect(layout + ": held in the inventory, and after moving, dropping, picking up", [seen[k][:2] for k in seen],
           [("inventory", True), ("inventory", True), ("inventory", False), ("inventory", True)])
    a, b = seen["took"][2], seen["moved"][2]
    expect(layout + ": the item goes with the frame", (b[0] > a[0], b[1] > a[1], seen["again"][2] == b), (True,) * 3)
    expect(layout + ": the map marks it only while it lies there", [seen[k][3] == automap3.ITEM for k in seen],
           [False, False, True, False])


def ahead(h):
    """A monster of the level put in the next square."""
    rt = h.runtime
    ob = rt.objects
    lv, x, y, f = h._party()
    i = next(i for i in range(1000, 2000) if ob.lookup(i) >= 0 and ob.is_a(ob.class_of(i), "NPC")
             and ob.statics(i)[4] == lv)
    ob.send(i, acts3.msg(rt, "remove"), [])
    dx, dy = automap3.DELTAS[f]
    ob.send(i, acts3.msg(rt, "place"), [x + dx, y + dy, lv])
    ob.send(0, acts3.msg(rt, "draw view"), [0])
    h._test_foe = i


def shown(h):
    return bytes(h.flash.show(h.runtime.screen.pixels)) != bytes(h.runtime.screen.pixels)


def hurt(h):
    seen["before"] = shown(h)
    h.runtime.objects.send(h._test_foe, acts3.msg(h.runtime, "take damage"), [1, 0, 0])
    seen["hit"] = shown(h)
    pal = h.runtime.screen.palette
    seen["white"] = {min(pal[hit]) > 200 for hit, _plain in h.flash.spots.values()}


def after(h):
    seen["after"] = shown(h)


def kill(h):
    h.runtime.objects.send(h._test_foe, acts3.msg(h.runtime, "take damage"), [2000, 0, 0])
    seen["killed"] = shown(h)


def trees(h):
    rt = h.runtime
    ob = rt.objects
    lv = h._party()[0]
    kinds = {}
    for i in range(1000, len(ob.list)):
        if ob.lookup(i) >= 0 and len(ob.statics(i)) >= 12 and ob.statics(i)[4] == lv:
            kinds.setdefault(ob.class_of(i), []).append(i)
    things = automap3.things(rt, lv)

    def at(i):
        S = ob.statics(i)
        return S[3] * 32 + S[2]
    alone = [i for i in kinds["grave"] if not any(at(i) == at(j) for k in ("tree", "movable trees") for j in kinds[k])]
    seen["graves"] = (len(alone) > 100, any(things.get(at(i)) == automap3.SOLID for i in alone))
    seen["trees"] = all(things.get(at(i)) == automap3.SOLID for i in kinds["tree"] + kinds["movable trees"])
    cut = kinds["movable trees"][0]
    S = ob.statics(cut)
    spot = (S[2], S[3])
    seen["standing"] = spot in automap3.blocked(rt, lv)
    ob.send(cut, acts3.msg(rt, "disable"), [])          # (as its last blow does)
    seen["cut"] = (automap3.things(rt, lv).get(at(cut)) == automap3.SOLID, spot in automap3.blocked(rt, lv))


seen.clear()
run("foe", [(190, ("close",))], {90: calm, 100: ahead, 120: hurt, 135: after, 150: kill, 170: trees})
expect("no flash before, one on a hit, over soon after", (seen["before"], seen["hit"], seen["after"]), (False, True, False))
expect("... in white", seen["white"], {True})
expect("a killing blow flashes too", seen["killed"], True)
expect("graves (many) aren't blocks on the map", seen["graves"], (True, False))
expect("standing trees are", (seen["trees"], seen["standing"]), (True, True))
expect("a cut one isn't, nor does it stop a gambit", seen["cut"], (False, False))
print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
