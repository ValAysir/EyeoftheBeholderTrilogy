from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys; sys.path.insert(0, SRC)
import rules
from game import Game, Player, block_of
from assets import load_level
D = DATA
from hud import strip_codes

g = Game(load_level(D, 1), Player(10, 15, 0), data_dir=D)
g.rng.seed(3)
print("start:", [(c.name, c.class_name, c.levels, c.experience, c.hp, c.hp_max) for c in g.party if c.present])
g.runner.run(block_of(10, 13), 1)   # the 10000 xp award
print("after 10000xp:", [(c.levels, c.experience, c.hp, c.hp_max) for c in g.party if c.present])
print("msgs:", [strip_codes(m) for m in g.messages[-6:]])

# Pit on level 2: 1d6 to everyone, feather fall protects
g2 = Game(load_level(D, 2), Player(23, 23, 0), data_dir=D); g2.rng.seed(5)
before = [c.hp for c in g2.party]
# give character 0 a ring of feather fall
ring = next(i for i, it in enumerate(g2.items.items) if it.type == 47 and it.value == 3)
g2.party[0].inventory[25] = ring
g2.runner.run(block_of(23, 23), 1)
print("pit:", before, "->", [c.hp for c in g2.party], "taken", [c.damage_taken for c in g2.party], "timers", [c.timers[:2] for c in g2.party[:4]])
for _ in range(25): g2.update(50)
print("after 1.25 s splats:", [c.damage_taken for c in g2.party])

# Flying object from a trap: launch a dagger at the party from 2 squares north
g3 = Game(load_level(D, 1), Player(10, 15, 0), data_dir=D); g3.rng.seed(2)
dagger = next(i for i, it in enumerate(g3.items.items) if i and it.block == 0 and g3.items.types[it.type].extra & 0x7F in (2,3)) 
print("missile item", g3.item_name(dagger), g3.items.types[g3.items.items[dagger].type].dmg_small)
g3.launch(dagger, block_of(10, 13), 2, 2, by_party=False)  # flying south towards party (facing N)
hp0 = [c.hp for c in g3.party]
for _ in range(60): g3.update(55)
print("flying hit:", hp0, "->", [c.hp for c in g3.party], "flying left:", len(g3.flying))

# Death and defeat
for i in range(4): rules.inflict_damage(g3, i, 100)
print("dead:", [(c.hp, c.flags, c.food) for c in g3.party[:4]], "defeated:", g3.defeated, strip_codes(g3.messages[-1]))

# Food timer
g4 = Game(load_level(D, 1), Player(10, 15, 0), data_dir=D)
f0 = [c.food for c in g4.party]
for _ in range(1080 * 55 // 500 + 1): g4.update(500)
print("food:", f0, "->", [c.food for c in g4.party])
