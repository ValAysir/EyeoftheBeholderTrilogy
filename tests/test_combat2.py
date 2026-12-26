from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys; sys.path.insert(0, SRC)
import actions, rules
from game import Game, Player, block_of, DELTAS
from assets import load_level
from hud import strip_codes
D = DATA

def find(g, typ, value=None):
    for i, it in enumerate(g.items.items):
        if i and it.block != -1 and it.type == typ and (value is None or it.value == value):
            return g.items.duplicate(i)

# 1. Darts thrown at kobolds two squares away (level 1, kobolds at (20,13), party at (20,15)? need open line)
g = Game(load_level(D, 1), Player(20, 15, 0), data_dir=D); g.rng.seed(2)
print("open line:", g.level.passable(20, 14, 2), g.level.passable(20, 13, 2))
g.player.x, g.player.y = 20, 15
hp0 = [(m.pos, m.hp) for m in g.monsters.monsters if m.block == block_of(20, 13)]
c = g.party[0]
for k in range(6):
    c.inventory[0] = find(g, 15, 0); c.disabled_slots = 0; c.slot_status = [0]*5
    actions.use_hand(g, 0, 0)
    for _ in range(30): g.update(55)
print("dart hits on kobolds:", hp0, "->", [(m.pos, m.hp) for m in g.monsters.monsters if m.block == block_of(20, 13)],
      "exp", g.party[0].experience[0] - 5000)

# 2. Visible attack animation: monster straight ahead
g = Game(load_level(D, 1), Player(20, 14, 0), data_dir=D); g.rng.seed(3)
g.move_party(block_of(20, 14))
frames = []
for t in range(200):
    g.update(55)
    fr = tuple(m.attack_frame for m in g.monsters.monsters if m.block == block_of(20, 13))
    if any(fr) and (not frames or frames[-1][1] != fr): frames.append((t, fr))
print("attack frames seen (tick, frames):", frames[:6])
print("party hp after 11 s of kobolds:", [c.hp for c in g.party[:4]], [strip_codes(m) for m in g.messages[-2:]])

# 3. Giant spider poison (level 4)
g = Game(load_level(D, 4), Player(0, 0, 0), data_dir=D); g.rng.seed(4)
sp = next(m for m in g.monsters.monsters if m.block and m.type == 6)
from monsters import new_block
for d in range(4):
    b = new_block(sp.block, d)
    if g.level.passable(b % 32, b // 32, d ^ 2) is not None and not g.monsters.count(b) and g.level.in_bounds(b%32, b//32) \
       and any(g.level.wall_flags[w] & 1 for w in g.level.faces[b>>5][b&31]):
        g.player.x, g.player.y, g.player.facing = b % 32, b // 32, d ^ 2; break
g.move_party(block_of(g.player.x, g.player.y))
for t in range(18 * 40):
    g.update(55)
print("spider fight 40 s:", [(c.name, c.hp, "poisoned" if c.flags & 2 else "") for c in g.party[:4]])
print("  messages:", [strip_codes(m) for m in g.messages[-4:]])
