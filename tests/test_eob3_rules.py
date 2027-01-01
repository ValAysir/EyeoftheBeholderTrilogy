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

"""EOB1/2's rule changes in EOB3 (aesop.rules3): locks picked with thieves' tools - by a real click, the door opening -
which locks can be, the experience for that and for a stuck button freed (once, kept with the save); a magic bow's bonus
on what it shoots, and on the pages; the cone of cold's vortex, the cone striking after it."""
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
    base = Path(OUT) / f"eob3_rules_{name}"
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


def xp(h):
    ob = h.runtime.objects
    c = ob.cls("PC")
    at = c.base + 179
    return sum(int.from_bytes(ob.statics(p.obj)[at:at + 4], "little") for p in party3.party(h.runtime)[:1])


def rolls(*v):
    left = list(v)
    return lambda sides: left.pop(0)


def in_hand(h, item):
    ob = h.runtime.objects
    c = ob.cls("kernel")
    at = c.base + c.public["W:in_hand"]
    ob.statics(0)[at:at + 2] = (item & 0xFFFF).to_bytes(2, "little")


def before(h):
    """In front of the temple's copper lock (level 13), the door it opens behind."""
    ob = h.runtime.objects
    SEEN["lock"] = lock = next(i for i in things(h, "locks") if tuple(ob.statics(i)[2:4]) == (17, 6))
    c = ob.cls("doors")
    SEEN["door"] = next(i for i in things(h, "doors")
                        if party3._w(ob.statics(i), c.base + c.public["W:lock_num"]) == lock)
    SEEN["kinds 13"] = [(ob.class_of(i), h.rules3.pickable(i)) for i in things(h, "locks")]
    h.rules3._roll = rolls(2, 1)
    SEEN["xp"] = [xp(h)]
    SAID.clear()


def after(name):
    def go(h):
        SEEN[name] = (send(h, SEEN["lock"], "get state"), send(h, SEEN["door"], "get state") != 0,
                      [s for s in SAID if "lock" in s or "gains" in s])
        SEEN["xp"].append(xp(h))
        SAID.clear()
        h.present()
        h.pg.image.save(h.canvas, str(Path(OUT) / f"eob3_rules_{name}.png"))
    return go


def by_hand(h):
    """The rest of the picking, by messages: each of the ways it says no."""
    rt = h.runtime
    ob = rt.objects
    lock = next(i for i in things(h, "locks") if tuple(ob.statics(i)[2:4]) == (26, 17))
    r = h.rules3
    tools = r.tools()
    SEEN["whole"] = tools > 0
    said = {}

    def click(name, *roll):
        SAID.clear()
        r._roll = rolls(*roll)
        send(h, lock, "user click")
        said[name] = (send(h, lock, "get state"), " ".join(s for s in SAID if s))
    kept = r.tools, r.thief
    r.tools = lambda: 0
    click("no tools")
    r.tools = kept[0]
    r.thief = lambda: False
    click("no thief")
    r.thief = kept[1]
    in_hand(h, next(i for i in range(len(ob.list)) if iteminfo3.alive(rt, i) and ob.class_of(i) == "gold key"))
    click("another key in hand")
    in_hand(h, tools)
    click("tools in hand", 3)
    c = ob.cls("PC")
    was = {p.obj: ob.statics(p.obj)[c.base + c.public["B:classes"]] for p in party3.party(rt)}
    for o in was:
        ob.statics(o)[c.base + c.public["B:classes"]] = 0         # (all fighters)
    click("tools in hand, no thief")
    for o, v in was.items():
        ob.statics(o)[c.base + c.public["B:classes"]] = v
    in_hand(h, next(i for i in range(len(ob.list)) if iteminfo3.alive(rt, i) and ob.class_of(i) == "copper key"))
    click("its key")
    in_hand(h, -1)
    click("open already")
    SEEN["said"] = said


def kinds(name):
    def go(h):
        ob = h.runtime.objects
        SEEN[name] = sorted({(ob.class_of(i), h.rules3.pickable(i)) for i in things(h, "locks")})
    return go


def crystal(h):
    lock = things(h, "locks")[0]
    SAID.clear()
    h.rules3._roll = rolls()
    send(h, lock, "user click")
    SEEN["crystal"] = (send(h, lock, "get state"), [s for s in SAID if s])


def stuck(h):
    """A button stuck, freed with the tools; stuck again behind the party, freed again."""
    button = things(h, "buttons")[0]
    level = h._party()[0]
    h.freed3.clear()
    got = []
    send(h, button, "disable")
    in_hand(h, -1)
    SAID.clear()
    for hand in (h.rules3.tools(), h.rules3.tools()):
        send(h, button, "disable")
        in_hand(h, hand)
        x0 = xp(h)
        SAID.clear()
        send(h, button, "user click")
        got.append((send(h, button, "disabled") != 0, [s for s in SAID if "gains" in s], xp(h) > x0))
    in_hand(h, -1)
    SEEN["stuck"] = got
    SEEN["freed"] = [h.freed3 == [[level, button]]]
    from aesop import savefiles
    savefiles.save_returning(h.save_dir, 1, {"5": [1, 2, "dart"], "freed": h.freed3})
    marks, freed = h.thrown.marks, h.freed3
    h.freed3, state = [], (h.gambit_state, h.walked)
    h._restored(1)
    SEEN["freed"] += [h.freed3 == freed, h.thrown.marks]
    h._restored(0)
    SEEN["freed"].append(h.freed3)
    h.thrown.marks, h.freed3 = marks, freed
    h.gambit_state, h.walked = state


def bow(h):
    """What a +2 long bow shoots does 2 more; the same arrow thrown after doesn't."""
    rt = h.runtime
    ob = rt.objects
    p = party3.party(rt)[0]
    long_bow = next(i for i in range(len(ob.list)) if iteminfo3.alive(rt, i) and ob.class_of(i) == "long bow")
    arrow = next(i for i in range(len(ob.list)) if iteminfo3.alive(rt, i) and ob.class_of(i) == "arrow"
                 and not iteminfo3.bonus(rt, i))
    a, c = ob.cls("arms"), ob.cls("PC")
    at = a.base + a.public["B:bonus"]
    S = ob.statics(p.obj)
    q, n = c.base + c.public["W:quiver"], c.base + c.public["W:arrows"]
    rt_dice = rt._dice.randint
    plus = lambda v: ob.statics(long_bow).__setitem__(at, v)
    rt._dice.randint = lambda lo, hi: 1

    def shoot(v):
        plus(v)
        ob.statics(arrow)[0:2] = p.obj.to_bytes(2, "little")
        ob.statics(arrow)[6:8] = b"\xff\xff"
        S[q:q + 2], S[n:n + 2] = arrow.to_bytes(2, "little"), (1).to_bytes(2, "little")
        pages = iteminfo3.damage(rt, p, long_bow), [s for s in iteminfo3.describe(rt, p, long_bow) if "Fires" in s]
        send(h, long_bow, "use", p.obj)
        return send(h, arrow, "weapon damage", 0, 0), pages
    mons = shoot(0), shoot(2), shoot(254)
    SEEN["bow"] = mons
    send(h, arrow, "throw", h._party()[1], h._party()[2], 0, 0, 4)
    SEEN["thrown"] = send(h, arrow, "weapon damage", 0, 0)
    send(h, arrow, "remove")
    plus(0)
    rt._dice.randint = rt_dice


def cone(h):
    """EOB3's own cone of cold: the vortex whole before anything is rolled for it."""
    rt = h.runtime
    ob = rt.objects
    me = next(p for p in party3.party(rt) if p.name == "Salina")
    log = SEEN["cone"] = []
    vortex, damage = h.vortex, acts3.msg(rt, "find hitable monsters")

    def watched(*a):
        log.append(("vortex", a[:4], a[4][-1], h.frames))
        vortex(*a)
        log.append(("over", h.frames))
    h.vortex = watched
    ob.wrap(damage, lambda i, a, go: (log.append(("strikes", h.frames)), go())[1])
    real = h.present
    lit = SEEN["lit"] = []

    def present():
        real()
        v = next((e for e in getattr(h, "bursts", ()) if isinstance(e, magic.Vortex)), None)
        if v is not None:
            lit.append(len(list(v.pixels())))
            SEEN["black"] = max(SEEN.get("black", 0), sum(1 for y in range(0, 120, 4) for x in range(0, 176, 4)
                                                          if not any(rt.screen.palette[rt.screen.pixels[y * 320 + x]][:3])))
            if len(lit) == 15:
                h.pg.image.save(h.canvas, str(Path(OUT) / "eob3_rules_vortex.png"))
    h.present = present
    send(h, acts3.magic_object(rt), "cast spell", 0, 40, me.obj)
    h.present, h.vortex = real, vortex


CLICK = ("click", 88, 56)
run("lock", {100: to(13, 16, 6, 1), 130: before, 150: after("failed"), 200: after("picked"), 210: by_hand,
             220: stuck, 230: bow}, [(140, CLICK), (160, CLICK)])
metal = {"temple copper lock", "temple iron lock", "temple gold lock"}
expect("level 13's locks can be picked", SEEN["kinds 13"], [("temple copper lock", True)] * 4 + [("temple iron lock", True)])
expect("a click, a roll of 2: failed", SEEN["failed"], (0, False, ["You fail to pick the lock."]))
state, door, lines = SEEN["picked"]
expect("a click, a roll of 1: picked, the door open", (state, door, lines[:1]), (1, True, ["The lock has been picked!"]))
expect("... experience, 200 a level shared by four", (lines[1:], SEEN["xp"][2] > SEEN["xp"][1] == SEEN["xp"][0]),
       (["Each gains 650 xp."], True))
expect("... the tools whole", SEEN["whole"], True)
s = SEEN["said"]
key = "Like most locks, this one requires a key."
expect("no tools, or no thief: as EOB3 has it", (s["no tools"], s["no thief"]), ((0, key), (0, key)))
expect("a wrong key", s["another key in hand"], (0, "The key does not fit this lock."))
expect("the tools in hand", s["tools in hand"], (0, "You fail to pick the lock."))
expect("the tools in hand, no thief", (s["tools in hand, no thief"][0], "never a thief" in s["tools in hand, no thief"][1]), (0, True))
expect("its key", s["its key"], (1, "The lock clicks open!"))
expect("open already", s["open already"], (1, "The lock is open."))
expect("a stuck button freed: 30 a level, once", SEEN["stuck"], [(False, ["Each gains 97 xp."], True), (False, [], False)])
expect("... remembered, and with the save", SEEN["freed"], [True, True, {5: (1, 2, "dart")}, []])
b0, b2, b_2 = SEEN["bow"]
expect("a long bow's arrow on its lowest roll: +0, +2, -2", (b0[0], b2[0], b_2[0]), (1, 3, 0))
expect("... on the character's page", (b0[1][0], b2[1][0]), ((1, 6), (3, 8)))
print("    ", b0[1][1], b2[1][1])
expect("... the arrow thrown after", SEEN["thrown"], 1)

run("kinds", {100: to(8, 16, 9, 1), 120: kinds("8"), 130: to(1, 19, 1, 0), 150: kinds("1"), 160: to(14, 8, 25, 2), 180: kinds("14"),
              185: crystal, 190: to(12, 18, 27, 2), 210: kinds("12"), 220: to(9, 4, 20, 2), 240: kinds("9"),
              250: to(10, 17, 17, 3), 270: kinds("10")})
expect("the mage guild's: brass and silver grates, not the four keyholes", SEEN["8"],
       [("marble brass grate lock", True), ("marble brass keyhole", False), ("marble copper keyhole", False),
        ("marble crystal grate lock", False), ("marble crystal keyhole", False), ("marble silver grate lock", True),
        ("marble silver keyhole", False)])
expect("its second level's own keyhole", SEEN["9"], [("marble copper keyhole", True)])
expect("holy, crystal, frost: not; gold: yes", (SEEN["1"], SEEN["14"], SEEN["10"], SEEN["12"]),
       ([("mausoleum holy lock", False)], [("temple crystal lock", False)], [("ruins lock", False)],
        [("temple frost lock", False), ("temple gold lock", True)]))
expect("said at once", SEEN["crystal"], (0, ["This lock cannot be picked."]))

run("cone", {130: cone, 220: lambda h: None})
c = SEEN["cone"]
expect("the cone's vortex: EOB3's own numbers", [x[:3] for x in c[:1]], [("vortex", (150, 50, 10, 100), 0)])
expect("... then it strikes", [x[0] for x in c[:3]], ["vortex", "over", "strikes"])
print("     frames:", c[1][1] - c[0][3], "most points:", max(SEEN["lit"]))
expect("... about a second, and seen", (20 <= c[1][1] - c[0][3] <= 60, max(SEEN["lit"]) > 50), (True, True))
expect("... over the view, not a black one (squares of 1320)", SEEN["black"] < 400, True)
print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
