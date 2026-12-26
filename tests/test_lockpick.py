"""(our addition) Clicking a lock with nothing in hand, with a thief in the
party and lock picks in anyone's pack: a pickable lock is tried as if the
picks were in hand (picked / failed / broken, as the original's script
does; unbroken picks go back where they were); a lock picks can't open says
so at once and nothing's tried or broken; without a thief or picks, the
click goes on as before."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import random
import sys
sys.path.insert(0, SRC)
import game as GM
from game import Game, Player
from assets import load_level

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


def fresh():
    g = Game(load_level(DATA, 2), Player(10, 15, 0), data_dir=DATA)
    g.monsters.monsters.clear()
    return g


g = fresh()
expect("level 2's locks", (sorted(b for b in g.level.info.triggers if g.lock_of(b) == "pickable"),
                           sorted(b for b in g.level.info.triggers if g.lock_of(b) == "unpickable")),
       ([722, 724, 788], [187, 437]))
ci, slot = g.find_lockpicks()
picks = g.party[ci].inventory[slot]
expect("the thief's picks found", g.items.items[picks].type, GM.TYPE_LOCKPICKS)

real = random.randint
random.randint = lambda a, b: a                          # (every roll its lowest: picked)
g.messages.clear()
expect("a pickable lock: tried", g.pick_lock(788), True)
expect("... picked", any("picked" in m for m in g.messages), True)
expect("... the picks back in the pack, hand empty", (g.party[ci].inventory[slot], g.hand), (picks, 0))

random.randint = lambda a, b: b                          # (every roll its highest)
g = fresh()
g.messages.clear()
g.pick_lock(788)
expect("a failed attempt", [m for m in g.messages if "fail" in m or "break" in m][:1],
       ["failed lock pick attempt."])
random.randint = real

g = fresh()
g.messages.clear()
expect("an unpickable lock: said at once", (g.pick_lock(437), g.messages[-1:]), (True, [GM.MSG_CANT_PICK]))
expect("... the picks untouched", (g.party[ci].inventory[slot], g.hand), (picks, 0))

g = fresh()
g.party[ci].inventory[slot] = 0
expect("no picks: an ordinary click", g.pick_lock(788), False)
g = fresh()
for c in g.party:
    c.cls = 0                                            # (all fighters: no thief)
expect("no thief: an ordinary click", g.pick_lock(788), False)
expect("not a lock: an ordinary click", fresh().pick_lock(0), False)
sys.exit(1 if fails else 0)
