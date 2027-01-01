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

"""EOB3's status icons on the portraits, as EOB1/2's (aesop.status3): which, in what order, from EOB3's
own state and running spells; drawn on the portrait's foot, not over the inventory, enhanced only."""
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


import eob3_pad
from aesop import acts3, gambits3, host, iteminfo3, party3, status3
from aesop.gambits3 import Running

SEEN, HOOKS = {}, {}
_tick = host.Host._pad_tick
gambits3.update = lambda *a, **k: None


def tick(self, ms):
    _tick(self, ms)
    for at in sorted(k for k in HOOKS if k <= self.frames):
        HOOKS.pop(at)(self)


host.Host._pad_tick = tick


def run(name, script, hooks, layout="wide", graphics="enhanced_smooth"):
    HOOKS.clear()
    HOOKS.update(hooks)
    SEEN.clear()
    base = Path(OUT) / f"eob3_status_{name}"
    shutil.rmtree(base, ignore_errors=True)
    host.run(DATA3, input_script=script + [(max([t for t, _a in script] + list(hooks)) + 10, ("close",))],
             window=(1280, 800), save_base=base, layout=layout, graphics=graphics, start="quick")


def put(h, box, name, *data):
    ob = h.runtime.objects
    p = next(p for p in party3.party(h.runtime) if p.box == box)
    c = ob.cls("PC")
    at = c.base + c.public[name]
    ob.statics(p.obj)[at:at + len(data)] = bytes(data)


def clean(h):
    SEEN["clean"] = (dict(h.status), list(h.hires._badges) if h.hires else [])


def hurt(h):
    rt = h.runtime
    ob = rt.objects
    put(h, 0, "B:PCstat", 2 | 4 | 8)
    put(h, 1, "B:lost_levels", 1)
    put(h, 1, "W:food", 0, 0)
    put(h, 2, "B:spell_cnt", *([0] * 4 + [0] * 6 + [2, 0, 0, 0, 2]))      # (Armor, Shield)
    me = next(p for p in party3.party(rt) if p.box == 2)
    acts3.cast(h, me, 14)
    put(h, 2, "B:m_stat", 0)
    speed = next(i for i in range(len(ob.list)) if iteminfo3.alive(rt, i) and ob.class_of(i) == "potion/speed")
    ob.send(speed, acts3.msg(rt, "use"), [me.obj])
    sword = next(i for i in range(len(ob.list)) if iteminfo3.alive(rt, i) and ob.class_of(i) == "maggot")
    SEEN["sword"] = sword
    put(h, 3, "W:hpts", 0xFE, 0xFF)


def icons(name):
    def fn(h):
        SEEN[name] = ({b: n for b, n in h.status.items()}, [(n, r[:2]) for n, r in h.hires._badges])
    return fn


def rules(h):
    rt = h.runtime
    ob = rt.objects
    p = next(p for p in party3.party(rt) if p.box == 3)
    put(h, 3, "W:hpts", 20, 0)
    p = next(p for p in party3.party(rt) if p.box == 3)
    on = lambda *r: status3.icons_for(rt, p, [Running(*x) for x in r])
    spells = {s.name.lower(): (s.cleric, s.number - (110 if s.cleric else 10)) for s in gambits3.spells(rt)}
    SEEN["kinds"] = {n: on(spells[n] + (p.obj,)) for n in ("armor", "shield", "magical vestment", "aid", "haste", "bless", "prayer",
                                                          "protection/evil 10' radius", "resist fire")}
    SEEN["evil"] = on((True, spells["protection from evil"][1], p.obj))
    SEEN["party, another's"] = (on(spells["bless"] + (-1,)), on(spells["aid"] + (p.obj + 1,)))
    c = ob.cls("PC").base + party3.INVENTORY + 2 * acts3.HAND_SLOT[0]
    S = ob.statics(p.obj)
    was = bytes(S[c:c + 2])
    S[c:c + 2] = SEEN["sword"].to_bytes(2, "little")
    SEEN["cursed"] = on()
    S[c:c + 2] = was
    put(h, 3, "W:hpts", 0xF6, 0xFF)
    SEEN["dead"] = status3.icons_for(rt, next(p for p in party3.party(rt) if p.box == 3), [Running(*spells["bless"], -1)])
    put(h, 3, "W:hpts", 20, 0)
    t = time.perf_counter()
    for _ in range(20):
        status3.icons(rt)
    SEEN["ms"] = (time.perf_counter() - t) * 50


x, y = eob3_pad.centre(eob3_pad.PORTRAITS[0])
for layout in ("wide", "original"):
    run(layout, [(200, ("click", x, y))], {100: clean, 110: hurt, 180: icons("hurt"), 190: rules, 240: icons("inventory")}, layout)
    expect(layout + ": nobody affected: no icons", SEEN["clean"], ({0: [], 1: [], 2: [], 3: []}, []))
    expect("... debuffs first, then buffs", SEEN["hurt"][0],
           {0: ["poisoned", "paralyzed", "petrified"], 1: ["starving", "energy_drain"], 2: ["ac", "haste"], 3: ["unconscious"]})
    expect("... along the portraits' feet", SEEN["hurt"][1],
           [("poisoned", (185, 37)), ("paralyzed", (192, 37)), ("petrified", (199, 37)), ("starving", (257, 37)),
            ("energy_drain", (264, 37)), ("ac", (185, 89)), ("haste", (192, 89)), ("unconscious", (257, 89))])
    expect("... none over the inventory", SEEN["inventory"][1], [])
expect("the kinds of bonus", SEEN["kinds"], {
    "armor": ["ac"], "shield": ["ac"], "magical vestment": ["ac"], "aid": ["hit_roll"], "haste": ["haste"], "bless": ["hit_roll"],
    "prayer": ["hit_roll"], "protection/evil 10' radius": ["ac"], "resist fire": []})
expect("protection from evil", SEEN["evil"], ["ac"])
expect("the whole party's shows, another's doesn't", SEEN["party, another's"], (["hit_roll"], []))
expect("a cursed weapon in hand", SEEN["cursed"], ["cursed"])
expect("the dead: none", SEEN["dead"], [])
print(f"   ({SEEN['ms']:.1f} ms a look, five a second)")
expect("quick enough", SEEN["ms"] < 30, True)
run("plain", [], {110: hurt, 180: lambda h: SEEN.update(plain=dict(h.status))}, "original", "original")
expect("the original graphics: none", SEEN["plain"], {})
print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
