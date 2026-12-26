"""(our addition) Rear and flank: the ranks behind the front strike with
melee weapons at a monster beside the party (middle and back ranks, their
own side first) or behind it (the back rank only); the front rank only
ahead; nothing near: "can't reach" as before. Gambits too."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys
sys.path.insert(0, SRC)
import actions as A
import gambits as G
from game import DELTAS, Game, Player, block_of, turn
from assets import load_level
from monsters import MODE_HUNT

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


X, Y, F = 10, 15, 0


def fresh(six=False):
    g = Game(load_level(DATA, 1), Player(X, Y, F), data_dir=DATA)
    if six:                                          # (a party of six: copies of the four)
        import copy
        g.party[4], g.party[5] = copy.deepcopy(g.party[0]), copy.deepcopy(g.party[1])
        g.party[4].flags |= 1
        g.party[5].flags |= 1
    for m in g.monsters.monsters:
        m.block = 0
    return g


def put(g, turns):
    d = turn(F, turns)
    m = g.monsters.monsters[0]
    m.block, m.mode, m.hp, m.hp_max = block_of(X + DELTAS[d][0], Y + DELTAS[d][1]), MODE_HUNT, 50, 50
    return m, d


g = fresh()
expect("nothing near: the back of four can't reach", A.melee_attack(g, 2, 0), (A.STATUS_CANT_REACH, None))
m, d = put(g, 2)
expect("behind a party of four: its back rank (2, 3) reaches", (A.melee_reach(g, 2), A.melee_reach(g, 3)),
       ((m.block, d), (m.block, d)))
expect("... not the front", A.melee_reach(g, 0), None)
res, target = A.melee_attack(g, 2, 0)
expect("... and strikes it", (res != A.STATUS_CANT_REACH, target), (True, m))

g = fresh(six=True)
m, d = put(g, 2)
expect("six, one behind: the back rank (4, 5), not the middle (2, 3)",
       [A.melee_reach(g, i) is not None for i in range(6)], [False, False, False, False, True, True])
g = fresh(six=True)
m, d = put(g, -1)
expect("six, one on the left: middle and back", [A.melee_reach(g, i) is not None for i in range(6)],
       [False, False, True, True, True, True])
expect("... the way to it", A.melee_reach(g, 3), (m.block, turn(F, -1)))

# Gambits: a back-rank cleric with a mace, "Any enemy -> left hand attack", a foe behind.
g = fresh()
put(g, 2)
c = g.party[3]
mace = next(i for i in range(1, len(g.items.items)) if g.items.items[i].type == 11)
c.inventory[0] = g.items.duplicate(mace)
c.disabled_slots = 0
expect("gambit: any enemy holds for the back rank", G.condition_target(g, 3, "any"), "flank:0")
expect("... a sword swings", G.try_action(g, 3, "hand0", "flank:0", do=False), True)
expect("... no spell at nothing ahead", G.try_action(g, 3, "spell:26", "flank:0", do=False), False)
c.gambits = [["any", "hand0"]]

sys.exit(1 if fails else 0)
