from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys; sys.path.insert(0, SRC)
import actions, rules, spells, magic
from game import Game, Player, block_of
from assets import load_level
from hud import strip_codes
import hud as H
D = DATA
def setup(seed=1, lvl=7):
    g = Game(load_level(D, 1), Player(20, 16, 0), data_dir=D); g.rng.seed(seed)
    g.move_party(block_of(20, 16))
    g.party[2].levels[0] = lvl
    return g
def kobolds(g): return [(m.pos, m.hp) for m in g.monsters.monsters if m.block == block_of(20, 13)]
def cast(g, spell, ci=2):
    c = g.party[ci]
    c.mage_spells[0] = spell; c.disabled_slots = 0
    actions.use_hand(g, ci, 1)
    spells.click_tab(g, 0); spells.click_line(g, 0)
def run(g, ticks):
    seen = []
    for _ in range(ticks):
        g.update(55)
        for fo in g.flying:
            if fo.magic >= 0: seen.append((fo.block % 32, fo.block // 32, fo.pos))
    return seen
for spell, name in ((4, "magic missile"), (13, "fireball"), (14, "flame arrow"), (18, "lightning bolt"), (21, "ice storm"), (16, "hold person"), (10, "acid arrow")):
    g = setup(3)
    before = kobolds(g)
    n = len(g.messages)
    cast(g, spell)
    path = run(g, 40)
    print(f"{name:14s}", before, "->", kobolds(g), "| path", sorted(set(path))[:6], "| explosions seen", bool(g.explosions) or "done",
          "| modes", [m.mode for m in g.monsters.monsters if m.block == block_of(20, 13)], [strip_codes(x) for x in g.messages[n:]][:2])
