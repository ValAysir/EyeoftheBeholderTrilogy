"""The user's spell changes (2026-12-21) in EOB3 (aesop.spells3), in play: each spell's own script run by EOB3 with our
rules around its messages."""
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
    print(("ok  " if ok else "FAIL") + " " + label, got, "" if ok else f"(wanted {want!r})")


if not DATA3:
    print("skip: EOB3_DATA not set")
    sys.exit(0)

from aesop import host, party3, acts3, spells3
from aesop.runtime import Quit
from aesop.gambits3 import DELTAS
G, LOG = {}, []


def hp(ob, i):
    return party3._w(ob.statics(i), ob.cls("NPC").base + party3.HITPTS)


def set_hp(ob, i, v):
    b = ob.cls("NPC").base + party3.HITPTS
    ob.statics(i)[b:b + 2] = v.to_bytes(2, "little")


def stat(ob, i):
    return party3._w(ob.statics(i), ob.cls("NPC").base, False)


def troll(self, x, y):
    """A troll of our own on that square, as EOB3 places its monsters."""
    rt = self.runtime
    ob = rt.objects
    slot = next(i for i in range(1750, len(ob.list)) if ob.list[i] is None)
    i = ob.create_program(slot, "troll")
    ob.send(i, acts3.msg(rt, "place"), [x, y, party3.party_place(rt)[0], 4])
    ob.statics(i)[party3.EREGION] = 4                  # (the whole square)
    return i


def cure(n):
    """One of EOB3's cures at level 9, by its own "cast cleric spell" on a spell object, on the first character."""
    def go(self):
        rt = self.runtime
        ob = rt.objects
        me = party3.party(rt)[0]
        sp = ob.create_program(99, 2391)
        S, b = ob.statics(sp), ob.cls("spell").base
        P, pb = ob.statics(me.obj), ob.cls("PC").base
        old = bytes(P[pb + party3.HPTS:pb + party3.HPTS + 4])
        P[pb + party3.HPTS:pb + party3.HPTS + 4] = (10).to_bytes(2, "little") + (900).to_bytes(2, "little")
        S[b + 1], S[b + 2], S[b + 5], S[b + 6] = 1, n, 3, 9
        S[b + 3:b + 5] = me.obj.to_bytes(2, "little")
        self.gambit_target = me.box                     # (the answer to EOB3's "on which character?")
        ob.send(sp, acts3.msg(rt, "cast cleric spell"), [])
        self.gambit_target = None
        G.setdefault("cures", []).append(party3.party(rt)[0].hp - 10)
        P[pb + party3.HPTS:pb + party3.HPTS + 4] = old
        rt.rt_destroy_object([sp])
    return go


def run(self):
    rt = self.runtime
    ob = rt.objects
    r = self.spell_rules
    m = lambda n: acts3.msg(rt, n)
    pcs = party3.party(rt)
    me = pcs[0].obj
    real = ob._send

    def spy(index, message, args):
        name = rt.res.message_names.get(message)
        if name in ("heal", "roll for damage", "explosion effect", "take damage"):
            LOG.append((name, index, list(args)))
        return real(index, message, args)
    ob._send = spy
    # a monster put in front, two squares off is where the storm goes
    lv, x, y, f = party3.party_place(rt)
    mons = party3.monsters(rt)
    mist = mons[0].obj
    a, c = troll(self, x + 6, y), troll(self, x + 7, y)
    G["mons"] = (ob.class_of(a), ob.class_of(c))
    r._roll = lambda pips: 1
    G["mist"] = (r.freeze(mist), r.frozen.get(mist))        # (immune to holding, as EOB3 has it)
    # the freeze and the acid, through "roll for damage" and "my turn"
    r._roll = lambda pips: 1
    set_hp(ob, a, 500)
    r.cone = True
    ob.send(a, m("roll for damage"), [1, 1, 5, 2048, 5, 32])
    r.cone = False
    G["frozen"] = (r.frozen.get(a), bool(stat(ob, a) & 8))
    held = []
    place = (ob.statics(a)[party3.EX], ob.statics(a)[party3.EY])
    for _ in range(6):
        ob.send(a, m("my turn"), [])
        held.append((r.frozen.get(a, 0), bool(stat(ob, a) & 8)))
        if len(held) == 5:
            G["stayed"] = (ob.statics(a)[party3.EX], ob.statics(a)[party3.EY]) == place
    G["held"] = held
    r._roll = lambda pips: 26 if pips == 100 else 4
    r.cone = True
    ob.send(a, m("roll for damage"), [1, 1, 5, 2048, 5, 32])
    r.cone = False
    G["26"] = r.frozen.get(a)
    r.acid_arrow = True
    ob.send(a, m("roll for damage"), [1, 1, 5, 2048, 5, 32])
    r.acid_arrow = False
    burn = []
    for _ in range(5):
        h = hp(ob, a)
        ob.send(a, m("my turn"), [])
        burn.append(h - hp(ob, a))
    G["burn"] = burn
    G["acid over"] = r.acid
    # the storm: an ice storm missile's own damage script
    dx, dy = DELTAS[f]
    sx, sy = x + 2 * dx, y + 2 * dy
    for obj, (mx, my) in ((a, (sx, sy)), (c, (sx + 1, sy))):
        S2 = ob.statics(obj)
        S2[party3.EX], S2[party3.EY] = mx, my
        set_hp(ob, obj, 500)
    LOG.clear()
    G["squares"] = []
    real_square = r._square

    r._party_cast = lambda missile: True
    r.ice = (sx, sy)
    G["beside"] = r._square(0, [sx + 1, sy, 3, 10, 0, 65, 4, 1], lambda: 77)
    G["centre"] = r._square(0, [sx, sy, 3, 10, 0, 65, 4, 1], lambda: 77)
    r.ice = None
    klass = ob.class_of
    ob.class_of = lambda i: "ice storm" if i == 1990 else klass(i)
    r._missile(1990, [sx, sy, 0], lambda: 1)
    ob.class_of = klass
    G["storm"] = [s["at"] for s in r.storms] == [(lv, sx, sy)]
    r._there = lambda level, xx, yy, _m=party3: [q for q in party3.monsters(rt, level) if (q.x, q.y) == (xx, yy)]
    LOG.clear()
    t = 0
    entered = None
    while r.storms and t < 20000:
        r.tick(100)
        t += 100
        if t == 4300:
            S2 = ob.statics(c)
            S2[party3.EX], S2[party3.EY] = sx, sy
            n0 = sum(1 for nm, i, a_ in LOG if nm == "roll for damage" and i == c)
            r.tick(100)
            t += 100
            entered = (n0, sum(1 for nm, i, a_ in LOG if nm == "roll for damage" and i == c))
    G["lasted"] = t
    G["hits a"] = sum(1 for nm, i, a_ in LOG if nm == "roll for damage" and i == a)
    G["entered"] = entered
    G["bursts"] = sum(1 for nm, i, a_ in LOG if nm == "explosion effect")
    self.bursts = []
    ob.send(0, m("draw view"), [0])
    was = bytes(rt.screen.pixels)
    r.storms.append({"at": (lv, x + dx, y + dy), "clock": spells3.STORM_BURST_MS, "bursts": 1, "due": {}})
    r.tick(10)
    r.storms.clear()
    under = bytes(rt.screen.pixels) == was
    for e in self.bursts:
        for _ in range(20):
            e.step()
    G["drawn"] = (sum(len(list(e.pixels())) for e in self.bursts) > 10, under)
    self.present()
    self.pg.image.save(self.canvas, os.path.join(OUT, "eob3_storm.png"))
    self.bursts = []
    LOG.clear()
    r.storms.append({"at": (lv, x, y), "clock": 0, "bursts": 1, "due": {}})
    r.tick(100)
    r.tick(100)
    G["party"] = sorted(i for nm, i, a_ in LOG if nm == "roll for damage") == sorted(p.obj for p in party3.party(rt))
    r.storms.clear()
    r.tick(100)
    ob._send = real
    del r._roll, r._party_cast, r._there


REAL, DMG = {}, []


def cast_real(n, sp):
    """EOB3's own "cast spell" of the magic panel: the whole way, from the front mage's hand to the monster ahead."""
    def go(self):
        rt = self.runtime
        ob = rt.objects
        r = self.spell_rules
        r._roll = lambda pips: 1
        lv, x, y, f = party3.party_place(rt)
        for q in party3.monsters(rt):
            if q.cls == "troll":
                ob.send(q.obj, acts3.msg(rt, "place"), [-1, -1, lv, 0])
        a = troll(self, x + DELTAS[f][0], y + DELTAS[f][1])
        set_hp(ob, a, 900)
        r.frozen.clear(); r.acid.clear(); r.storms.clear()
        self.real_mon = a
        for p in party3.party(rt):                      # (nobody dies of the monster meanwhile)
            P, pb = ob.statics(p.obj), ob.cls("PC").base
            P[pb + party3.HPTS:pb + party3.HPTS + 4] = (900).to_bytes(2, "little") * 2
        ob.around[acts3.msg(rt, "take damage")] = lambda i, args, go_on: (DMG.append((n, ob.class_of(i), args[0])), go_on())[1]
        ob.send(acts3.magic_object(rt), acts3.msg(rt, "cast spell"), [0, sp, next(p.obj for p in party3.party(rt) if p.name == "Salina")])
    return go


def look(n):
    def go(self):
        ob = self.runtime.objects
        r = self.spell_rules
        a = self.real_mon
        old = REAL.get(n, (900, False, False, False))
        REAL[n] = (min(old[0], hp(ob, a)) if ob.lookup(a) >= 0 else -1, old[1] or a in r.frozen, old[2] or a in r.acid,
                   old[3] or bool(r.storms))
    return go


# (one after another, each once the one before is quite done: EOB3 runs frames of its own while it asks or animates)
STEPS = [(130, cure(2)), (30, cure(32)), (30, cure(41)), (30, run)]
for n, sp in (("cone", 40), *[("acid", 15)] * 8, ("ice", 31)):      # (an arrow can miss)
    STEPS += [(10, cast_real(n, sp))] + [(2, look(n))] * 25
STATE = {"next": 130, "in": False}
orig = host.Host._pad_tick


def tick(self, ms):
    orig(self, ms)
    if STATE["in"] or not STEPS or self.frames < STATE["next"]:
        return
    STATE["in"] = True
    STEPS.pop(0)[1](self)
    STATE["in"] = False
    if STEPS:
        STATE["next"] = self.frames + STEPS[0][0]
    else:
        raise Quit("done")


host.Host._pad_tick = tick
b = Path(OUT) / "eob3_spells"
shutil.rmtree(b, ignore_errors=True)
host.run(DATA3, input_script=[(2500, ("close",))], window=(640, 400), save_base=b, layout="original", start="quick")
host.Host._pad_tick = orig
print("     monsters:", G.get("mons"))
cures = G["cures"]
expect("cures at level 9: 1d8+9, 2d8+1+36, 3d8+3+45", [lo <= v <= hi for v, (lo, hi) in zip(cures, ((10, 17), (39, 53), (51, 72)))], [True] * 3)
print("    ", cures)
expect("cone of cold: frozen for five turns (held)", G["frozen"], (5, True))
expect("... not a monster that can't be held (the mist)", G["mist"], (False, None))
expect("... held through all five, then free", G["held"], [(4, True), (3, True), (2, True), (1, True), (0, False), (0, False)])
expect("... it didn't move", G["stayed"], True)
expect("... three times in four not", G["26"], None)
expect("acid arrow: 1d4 on each of three turns", G["burn"], [4, 4, 4, 0, 0])
expect("... then over", G["acid over"], {})
expect("ice storm: the squares beside aren't struck, its own is", (G["beside"], G["centre"]), (0, 77))
expect("... it stays", G["storm"], True)
expect("... five turns", abs(G["lasted"] - 5 * spells3.STORM_TURN_MS) <= 100, True)
expect("... four more hits after the first for one who stays", G["hits a"], 4)
expect("... one who comes in is hit at once", G["entered"], (0, 1))
expect("... its burst goes on all the while", G["bursts"], 5 * spells3.STORM_TURN_MS // spells3.STORM_BURST_MS)
expect("... drawn: particles over the view, the view under them as it was", G["drawn"], (True, True))
expect("... the party in it: everyone", G["party"], True)
print("     cast for real (lowest hp of 900, frozen, burning, storm):", REAL)
print("     damage:", [d for d in DMG if d[1] == "troll"])
expect("a real Cone of Cold: hurt and frozen", (REAL["cone"][0] < 900, REAL["cone"][1]), (True, True))
expect("a real Acid Arrow: hurt and burning", (REAL["acid"][0] < 900, REAL["acid"][2]), (True, True))
expect("a real Ice Storm: hurt, and it stays", (REAL["ice"][0] < 900, REAL["ice"][3]), (True, True))
print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
