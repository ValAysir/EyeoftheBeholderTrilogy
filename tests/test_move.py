from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys; sys.path.insert(0, SRC)
from game import Game, Player, block_of
from assets import load_level
D = DATA
g = Game(load_level(D, 1), Player(20, 16, 0), data_dir=D); g.rng.seed(3)
def show(tag):
    print(tag, [(i, m.block % 32, m.block // 32, m.pos, "NESW"[m.dir], m.mode) for i, m in enumerate(g.monsters.monsters) if m.block and abs(m.block%32-20)<=3 and 10 <= m.block//32 <= 18])
show("start")
for t in range(8):
    for _ in range(20): g.update(55)
    show(f"t={t+1}")
# whole-level soak: 5 minutes of game time, check invariants
import collections
for lv in range(1, 13):
    g = Game(load_level(D, lv), Player(10, 15, 0), data_dir=D); g.rng.seed(lv)
    for _ in range(5 * 60 * 18): g.update(55)
    over = [b for b, n in collections.Counter(m.block for m in g.monsters.monsters if m.block).items() if n > 4]
    walls = 0
    for m in g.monsters.monsters:
        if m.block and not any(g.level.wall_flags[w] & 4 for w in g.level.faces[m.block >> 5][m.block & 31]):
            walls += 1
    moved = sum(1 for m in g.monsters.monsters if m.block)
    print(lv, "alive", moved, "overfull squares", over, "inside walls", walls, "modes", sorted(collections.Counter(m.mode for m in g.monsters.monsters if m.block).items()))
