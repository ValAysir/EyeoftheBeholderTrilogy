from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys; sys.path.insert(0, SRC)
import actions, rules
from game import Game, Player, block_of
from assets import load_level
from hud import strip_codes
D = DATA
g = Game(load_level(D, 1), Player(20, 14, 0), data_dir=D); g.rng.seed(7)
g.move_party(block_of(20, 14))          # kobold guards at (20,13) face N; party stands south of them
kob = [m for m in g.monsters.monsters if m.block == block_of(20, 13)]
print("kobolds:", [(m.pos, m.hp, m.mode) for m in kob], "items on square:", len(g.items.ring_items(g.items.queues.get(block_of(20,13), 0))))
exp0 = [c.experience[0] for c in g.party[:4]]
msgs = len(g.messages)
for t in range(400):                     # ~22 s of game time
    for ci in (0, 1):
        c = g.party[ci]
        if not c.disabled_slots & 1:
            actions.use_hand(g, ci, 0)
    g.update(55)
    if not any(m.block == block_of(20, 13) for m in g.monsters.monsters): break
print("after", t + 1, "ticks; kobolds left:", [(m.pos, m.hp) for m in g.monsters.monsters if m.block == block_of(20, 13)])
print("party hp:", [(c.name, c.hp, c.hp_max) for c in g.party[:4]])
print("exp gained:", [c.experience[0] - e for c, e in zip(g.party, exp0)])
print("dropped items:", [g.item_name(i) for i in g.items.ring_items(g.items.queues.get(block_of(20,13), 0))])
print("messages:", [strip_codes(m) for m in g.messages[msgs:]][:10])
