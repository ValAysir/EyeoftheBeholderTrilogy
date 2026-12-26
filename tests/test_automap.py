from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys
sys.path.insert(0, (STUBS + '/fakepg')); sys.path.insert(0, SRC)
import pygame
from game import Game, Player, block_of
from assets import load_level
import saveload, renderer
from PIL import Image
D = DATA
g = Game(load_level(D, 1), Player(10, 15, 0), data_dir=D)
g.monsters.monsters.clear()
p = g.player
print("start marked:", g.visited_here()[15 * 32 + 10])
moves = 0
for turn_, steps in ((1, 6), (0, 3), (3, 4), (2, 2)):
    p.facing = turn_
    for _ in range(steps):
        if g.can_move(p.x, p.y, p.facing):
            g.move_forward(); moves += 1
            for _ in range(10): g.update(55)
print("moved", moves, "visited squares on level 1:", sum(g.visited_here()))
g.change_level(2, 400, 0)
print("level 2 visited:", sum(g.visited_here()), "level 1 kept:", sum(g.visited[1]))
data = saveload.build_save(g); extras = saveload.extras_of(g)
print("saved visited levels:", {k: len(v) for k, v in extras["visited"].items()})
g2 = saveload.load_save(D, data, extras)
print("after load:", {n: sum(v) for n, v in g2.visited.items()}, "same:", g2.visited[1] == g.visited[1])
# what the panel draws: on vs auto
r = renderer.Renderer.__new__(renderer.Renderer)
for auto in (False, True):
    renderer.Renderer.AUTO_MAP = auto
    pygame.DRAWN.clear()
    r._draw_minimap(pygame.Surface((400, 400)), g2.level, g2.player, (0, 0), r._visited(g2))
    print("auto" if auto else "on", "cells drawn:", len(pygame.DRAWN) - 1)
# a picture of level 1's automap
g.change_level(1, block_of(10, 15), 0)
v = g.visited[1]; lvl = g.level
img = Image.new('RGB', (32 * 8, 32 * 8), (12, 12, 16))
from assets import FaceKind
for y in range(32):
    for x in range(32):
        solid = all(lvl.face_kind(x, y, s) == FaceKind.WALL for s in range(4))
        col = (36, 36, 44) if v[y * 32 + x] else ((40, 40, 40) if not solid else (20, 20, 20))
        if v[y * 32 + x]: col = (120, 180, 120)
        for dy in range(7):
            for dx in range(7): img.putpixel((x * 8 + dx, y * 8 + dy), col)
img.resize((512, 512)).save((OUT + '/automap.png'))
