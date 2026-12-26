"""The ending when Xanathar falls in a fight (killMonsterExtra ->
seq_playFinale); (our addition) spears and halberds reach every way from
the middle rank."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys
sys.path.insert(0, SRC)
import actions
import gambits
from game import Game, Player, DELTAS, block_of, turn
from assets import load_level

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


# --- the ending ---------------------------------------------------------------------------
import pathlib
import shutil
import saveload
saveload.SAVE_DIR = pathlib.Path(OUT) / "saves_final"
shutil.rmtree(saveload.SAVE_DIR, ignore_errors=True)
g = Game(load_level(DATA, 12), Player(10, 15, 0), data_dir=DATA)
g.hand = g.items.duplicate(next(i for i in range(1, len(g.items.items)) if g.items.items[i].type == 5))
held = g.hand
x = next((m for m in g.monsters.monsters if m.type == 21), None)
if x is None:                                    # (placed by the level's script: stand one in)
    x = g.monsters.monsters[0]
    x.type, x.block, x.hp = 21, 300, 5
g.combat.kill(x, True)
expect("killed: the ending is due", g.finale_due, True)
g.update(55)
expect("the ending: Piergeiron's letter", (g.ending, g.parchment is not None), (True, True))
expect("... the original's text 51", g.parchment.startswith(actions.parchment_text(g, 51)[:40]), True)
expect("no 'not in yet'", any("not in yet" in m for m in g.messages), False)
final = saveload.SAVE_DIR / "EOBDATA.SAV"
expect("the final save for Eye of the Beholder 2", (final.exists(), final.stat().st_size if final.exists() else 0),
       (True, 33101))
import party
data = final.read_bytes()
names = [data[i * 243 + 2:i * 243 + 12].split(b"\0")[0].decode("cp437") for i in range(4)]
expect("... the party in it", names, [c.name for c in g.party[:4]])
expect("the item in hand packed, not lost", (g.hand, any(held in c.inventory for c in g.party)), (0, True))
expect("... said on the message lines", g.messages[-1], __import__("game").MSG_FINAL_SAVE)
while g.parchment is not None:
    g.parchment_next()
g.update(55)
expect("read: back to the main menu", g.menu_request, True)
g2 = Game(load_level(DATA, 12), Player(10, 15, 0), data_dir=DATA)
g2._finale()
text = g2.parchment
g2._finale()
expect("the ending only once (a script's death scene too)", g2.parchment is text, True)

# --- reach --------------------------------------------------------------------------------
g = Game(load_level(DATA, 1), Player(10, 15, 0), data_dir=DATA)
items = g.items


def first_of_type(t):
    return items.duplicate(next(i for i in range(1, len(items.items)) if items.items[i].type == t))


spear, halberd, mace = first_of_type(9), first_of_type(10), first_of_type(11)
p = g.player
for m in g.monsters.monsters:
    m.block = 0
kobold = g.monsters.monsters[0]
kobold.hp, kobold.mode = 20, 0


def put(t):
    """The monster in the square `t` turns from facing (0 ahead, 2 behind, -1 left, 1 right)."""
    d = turn(p.facing, t)
    kobold.block = block_of(p.x + DELTAS[d][0], p.y + DELTAS[d][1])
    return kobold.block, d


g.party[2].flags |= 1
for t, name in ((0, "ahead"), (-1, "beside (left)"), (1, "beside (right)"), (2, "behind")):
    want = put(t)
    if not g.level.in_bounds(want[0] % 32, want[0] // 32):
        continue
    expect(f"middle rank, halberd: {name}", actions.melee_reach(g, 2, halberd), want)
    expect(f"middle rank, spear: {name}", actions.melee_reach(g, 2, spear), want)
want = put(0)
expect("middle rank, mace: not ahead", actions.melee_reach(g, 2, mace), None)
expect("back rank, halberd: not ahead", actions.melee_reach(g, 4, halberd), None)
want = put(2)
g.party[4].flags &= ~1
g.party[5].flags &= ~1
expect("middle rank is the last: a mace reaches behind (as before)", actions.melee_reach(g, 2, mace), want)

# The spear thrusts rather than flies, from the middle rank, with a foe in reach.
put(0)
c = g.party[2]
c.inventory[0] = spear
before = len(g.flying)
actions.use_weapon(g, 2, 0, spear)
expect("middle rank spear, foe ahead: thrust (kept, not thrown)", (c.inventory[0], len(g.flying)), (spear, before))
kobold.block = 0
c.inventory[0] = spear
actions.use_weapon(g, 2, 0, spear)
expect("no foe in reach: thrown as before", c.inventory[0] != spear or len(g.flying) > before, True)

# Gambits: the middle rank with a halberd, a foe ahead.
put(0)
c.inventory[0], c.inventory[1] = halberd, 0
expect("a gambit can use it", gambits._melee_only(g, 2, halberd), True)

print("FAILS:", fails)
sys.exit(1 if fails else 0)
