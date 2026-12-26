from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys; sys.path.insert(0, SRC)
from game import Game, Player, block_of
from assets import load_level
import actions, saveload
from party import SLOT_QUIVER
D = DATA
g = Game(load_level(D, 1), Player(10, 15, 0), data_dir=D)
g.monsters.monsters.clear()                       # (nobody to hit or get in the way)
it = g.items
p = g.player
# find a straight corridor: walk north until blocked, note squares
start = block_of(p.x, p.y)
print("start", p.x, p.y, "facing", p.facing, "can move:", g.can_move(p.x, p.y, p.facing))
c0, c1 = g.party[0], g.party[1]
dagger, dart, dart2 = it.duplicate(4), it.duplicate(38), it.duplicate(38)
c0.inventory[0] = dagger; c0.inventory[22] = dart; c0.inventory[23] = dart2
bow, arrows = it.duplicate(85), [it.duplicate(73) for _ in range(3)]
c1.inventory[0] = bow
for a in arrows[:2]:
    c1.inventory[SLOT_QUIVER] = it.ring_insert(c1.inventory[SLOT_QUIVER], a, -2, 0)
c1.inventory[1] = arrows[2]                      # one arrow in a hand
manual = it.duplicate(4)
def fly_out():
    for _ in range(200):
        if not g.flying: break
        g.update(55)
actions.use_weapon(g, 0, 0, dagger); fly_out()     # throw the dagger (belt dart moves to the hand)
print("after throw: hand", it.name(c0.inventory[0]), "belt", [c0.inventory[s] for s in (22, 23, 24)])
actions.use_weapon(g, 0, 0, c0.inventory[0]); fly_out()     # throw a dart
actions.use_weapon(g, 1, 0, bow); fly_out()        # arrow from the hand first
actions.use_weapon(g, 1, 0, bow); fly_out()        # then from the quiver
g.set_hand(manual); g.throw_hand(0); fly_out()      # a dagger thrown by hand (not returning)
where = {i: (it.items[i].block, it.items[i].pos) for i in [dagger, dart, arrows[2], arrows[0], arrows[1], manual]}
print("landed:", where, "waiting:", sorted(it.returning))
# save / load keeps the marks
data = saveload.build_save(g); extras = saveload.extras_of(g)
g2 = saveload.load_save(D, data, extras); print("marks after load:", sorted(g2.items.returning), "owners ok:",
      all(o is g2.party[0] or o is g2.party[1] for o, _ in g2.items.returning.values()))
# walk over each landing square
for b in sorted({blk for blk, pos in where.values()}):
    g.move_party(b)
print("messages:", g.messages[-4:])
print("c0 hand", it.name(c0.inventory[0]), "c0 belt", [it.name(c0.inventory[s]) if c0.inventory[s] else None for s in (22, 23, 24)])
print("c1 hand1", it.name(c1.inventory[1]) if c1.inventory[1] else None, "quiver", len(it.ring_items(c1.inventory[SLOT_QUIVER])))
print("manual dagger still on floor:", it.items[manual].block, "waiting:", sorted(it.returning))
# a marked item picked up by hand loses its mark
d3 = it.duplicate(4); c0.inventory[1] = 0; c0.inventory[0] = d3
actions.use_weapon(g, 0, 0, d3); fly_out(); b3 = it.items[d3].block
g.move_party(start); taken = it.take(b3, it.items[d3].pos, d3); g.set_hand(taken)
print("picked up by hand -> marked:", d3 in it.returning)
