"""(EOB3 step 105) Back-row reach for EOB3 as EOB1/2's (actions.melee_reach): the reads it needs
(a monster's region, a weapon's flags), the object system's message hook, the rule
(aesop.reach3.target) and, in play, a back-row character striking a monster beside the party."""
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

from aesop import host, party3, gambits3, acts3

# --- Task 2: the rule (aesop.reach3.target) on a world built by hand: facing north at (10, 10)
from aesop import reach3
from aesop.gambits3 import World
SWORD, SPEAR, PIKE = 101, 102, 103
FLAGS = {SWORD: 0x41, SPEAR: 2, PIKE: 4096}


def pc(box, hand=SWORD, hp=30):
    return party3.PC3(obj=30 + box, box=box, name=f"P{box}", cls=0, levels=(5, 0, 0), hp=hp, hp_max=30,
                      food=100, status=0, effects=0, hands=(hand, 0), carried=[hand], busy_hands=(False, False))


def mon(x, y, region=4):
    return party3.Mon3(obj=900 + x * 32 + y, cls="m", x=x, y=y, level=1, hp=10, undead=False, turn_tried=False,
                       region=region)


AHEAD, LEFT, RIGHT, BEHIND = (10, 9), (9, 10), (11, 10), (10, 11)


def w(party, monsters):
    return World(party=list(party), monsters=list(monsters), place=(1, 10, 10, 0), flags=lambda i: FLAGS.get(i, 0))


def t(world, who):
    hit = reach3.target(world, who, 0)
    return None if hit is None else (hit[0] - 900, hit[1])


six = [pc(b) for b in range(6)]
four = [pc(b) for b in range(4)]
at = lambda xy: xy[0] * 32 + xy[1]
expect("front row: EOB3's own (None)", t(w(six, [mon(*LEFT)]), six[0]), None)
expect("middle row, left: a foe beside on the left", t(w(six, [mon(*LEFT), mon(*RIGHT)]), six[2]), (at(LEFT), 3))
expect("middle row, right: its own side first", t(w(six, [mon(*LEFT), mon(*RIGHT)]), six[3]), (at(RIGHT), 1))
expect("middle row, left: the other side if its own is empty", t(w(six, [mon(*RIGHT)]), six[2]), (at(RIGHT), 1))
expect("middle row (not last): not behind", t(w(six, [mon(*BEHIND)]), six[2]), None)
expect("middle row is the last row (four in the party): behind first", t(w(four, [mon(*BEHIND), mon(*LEFT)]), four[2]),
       (at(BEHIND), 2))
expect("back row: behind first, then beside", (t(w(six, [mon(*BEHIND), mon(*LEFT)]), six[4]),
                                                t(w(six, [mon(*RIGHT)]), six[5])), ((at(BEHIND), 2), (at(RIGHT), 1)))
expect("nothing ahead counts without a reach weapon (EOB3's rule)", t(w(six, [mon(*AHEAD)]), six[4]), None)
spear = pc(2, SPEAR)
expect("middle row with a spear: ahead first (EOB3's own), then beside, then behind",
       (t(w([six[0], six[1], spear, six[3], six[4]], [mon(*AHEAD), mon(*LEFT)]), spear),
        t(w([six[0], six[1], spear, six[3], six[4]], [mon(*LEFT), mon(*BEHIND)]), spear),
        t(w([six[0], six[1], spear, six[3], six[4]], [mon(*BEHIND)]), spear)),
       ((at(AHEAD), 0), (at(LEFT), 3), (at(BEHIND), 2)))
expect("back row with a spear: no further than without (EOB3: 4096 only)",
       t(w(six[:4] + [pc(4, SPEAR)], [mon(*AHEAD)]), pc(4, SPEAR)), None)
pike = pc(4, PIKE)
expect("back row with a pike: ahead (EOB3's own)", t(w(six[:4] + [pike], [mon(*AHEAD)]), pike), (at(AHEAD), 0))
expect("an empty hand: nothing", t(w(six[:4] + [pc(4, 0)], [mon(*LEFT)]), pc(4, 0)), None)
expect("a dead monster isn't a target", t(w(six, [party3.Mon3(1, "m", 9, 10, 1, 0, False, False)]), six[2]), None)

GOT = {}


def at_120(self):
    rt = self.runtime
    ob = rt.objects
    m = party3.monsters(rt)[0]
    GOT["region"] = (m.region, ob.statics(m.obj)[party3.EREGION])
    pcs = party3.party(rt)
    GOT["sides"] = [party3.side(p) for p in pcs]
    GOT["flags"] = {ob.class_of(p.hands[0]): party3.weapon_flags(rt, p.hands[0]) for p in pcs if p.hands[0]}
    report = acts3.msg(rt, "report")
    item = pcs[0].hands[0]
    seen = []

    def around(index, args, proceed):
        seen.append((index, list(args)))
        return 4242 if args and args[0] == 99 else proceed()
    ob.around[report] = around
    try:
        GOT["replaced"] = ob.send(item, report, [99])
        GOT["proceed"] = ob.send(item, report, [1]) == party3.weapon_flags(rt, item)
    finally:
        del ob.around[report]
    GOT["seen"] = seen
    GOT["after"] = ob.send(item, report, [99]) != 4242


def at_150(self):
    # a monster moved beside the party, on the left; Salina (box 2, a staff: no reach) attacks
    rt = self.runtime
    lv, x, y, f = party3.party_place(rt)
    dx, dy = gambits3.DELTAS[(f + 3) % 4]
    m = party3.monsters(rt)[0]
    S = rt.objects.statics(m.obj)
    S[party3.EX], S[party3.EY] = x + dx, y + dy
    GOT["mon"] = m.obj
    pcs = party3.party(rt)
    sal = next(p for p in pcs if p.box == 2)
    GOT["sal"] = sal.obj
    LOG.clear()
    GOT["sent"] = acts3.attack(self, sal, 0)
    GOT["log2"] = list(LOG)
    GOT["box after"] = rt.objects.statics(sal.obj)[rt.objects.cls("PC").base + party3.PC_NUM]
    LOG.clear()
    mik = next(p for p in pcs if p.box == 0)
    GOT["mik"] = mik.obj
    acts3.attack(self, mik, 0)
    GOT["log0"] = list(LOG)


LOG = []
import aesop.objects as O
real_send = O.ObjectSystem.send


def spy(self, index, message, args):
    name = self.res.message_names.get(message)
    if name in ("hand-to-hand attack", "acquire NPC target", "roll to hit", "attacked", "hand message"):
        LOG.append((index, name, list(args)[:3]))
    return real_send(self, index, message, args)


O.ObjectSystem.send = spy
HOOKS = {120: at_120, 150: at_150}
orig = host.Host._pad_tick


def tick(self, ms):
    orig(self, ms)
    hook = HOOKS.pop(self.frames, None)
    if hook:
        hook(self)


host.Host._pad_tick = tick
b = Path(OUT) / "eob3_reach"
shutil.rmtree(b, ignore_errors=True)
host.run(DATA3, input_script=[(170, ("close",))], window=(640, 400), save_base=b, layout="original", start="quick")
host.Host._pad_tick = orig
O.ObjectSystem.send = real_send

# --- Task 1: the reads and the hook
r, raw = GOT["region"]
expect("a monster's region read (entities' region, offset 5)", r, raw)
expect("the boxes' sides: even left (0), odd right (1)", GOT["sides"], [0, 1, 0, 1])
print("     weapon flags:", GOT["flags"])
expect("weapon flags read (a number for each weapon)", all(isinstance(v, int) for v in GOT["flags"].values()), True)
expect("the hook sees the message and can answer it", GOT["replaced"], 4242)
expect("... or let it run (proceed: EOB3's own answer)", GOT["proceed"], True)
expect("... with the args it was sent", [a[:1] for _, a in GOT["seen"]][:2], [[99], [1]])
expect("... and is gone once removed", GOT["after"], True)

# --- Task 2 in play: the back row strikes beside
log = GOT["log2"]
print("     box 2's attack:", log)
expect("box 2 attacks (EOB3's own command)", GOT["sent"], True)
expect("... EOB3 is told the monster beside is its target", ("acquire NPC target" in [n for _, n, _ in log]), True)
expect("... and the monster is attacked (rolled against / told)",
       any((n == "roll to hit" and a[:1] == [GOT["mon"]]) or (n == "attacked" and i == GOT["mon"]) for i, n, a in log), True)
expect("... Salina's box put back (2)", GOT["box after"], 2)
hm = [a for i, n, a in log if n == "hand message" and i == GOT["sal"]]
expect("... her hand's message shown in her own box (row 2: y 63)", [a[1] for a in hm][:1], [63])
log0 = GOT["log0"]
expect("the front row: EOB3's own (not the monster beside)",
       any(i == GOT["mon"] or a[:1] == [GOT["mon"]] for i, n, a in log0), False)

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
