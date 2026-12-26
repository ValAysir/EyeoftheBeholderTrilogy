from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys, tempfile
from pathlib import Path
sys.path.insert(0, (STUBS + '/fakepg')); sys.path.insert(0, SRC)
import pygame, renderer
renderer.Renderer._draw_minimap = lambda *a, **k: None
import saveload, menus, game as G
from camp import Event
saveload.SAVE_DIR = Path(tempfile.mkdtemp())
D = DATA
g = G.Game(G.load_level(D, 1), G.Player(10, 15, 0), data_dir=D, load_graphics=True)
print("quick save before:", saveload.has_quick_save())
def key(k): return pygame.Event(pygame.KEYDOWN, key=k, mod=0, unicode="")
def run(events, quit_after=8):
    pygame.QUEUE[:] = events; pygame.FLIPS[0] = 0; pygame.QUIT_AFTER[0] = quit_after
    return G.play(g, pygame.Surface((960, 600)), pygame.time.Clock(), None)
# F8 with nothing saved: a warning, play goes on (then the window closes)
print("F8 first:", run([key(pygame.K_F8)]), g.messages[-1])
# F5 saves; the slot is separate from the six
print("F5:", run([key(pygame.K_F5)]), g.messages[-1], "has quick:", saveload.has_quick_save(),
      "file:", saveload.slot_file(saveload.QUICK_SLOT).name, "six slots:", saveload.slot_names())
print("latest slot:", saveload.latest_slot())
# Esc opens the camp instead of quitting
r = run([key(pygame.K_ESCAPE)]); print("Esc:", r, "camp open:", type(g.camp).__name__)
# F5 while the camp is open: refused quietly; F8 loads even from the camp
r = run([key(pygame.K_F5), key(pygame.K_F8)]); print("F8 from camp ->", r)
g2 = saveload.load_slot(D, saveload.QUICK_SLOT); print("quick load works:", g2 is not None, g2.player.x, g2.player.y)
# the Load menu shows the Quick Save button; clicking it or picking it by keys returns the quick slot
gen = menus.load_menu(); view = next(gen)
print("load menu buttons:", view.buttons())
x, y, w, h = view.slot_rect(menus.QUICK_BUTTON)
try:
    view = gen.send(Event("click", x + 3, y + 3))
    while True: view = gen.send(Event("tick", dt=55))
except StopIteration as e: print("clicked quick ->", e.value)
gen = menus.load_menu(); view = next(gen)
for k in ["down"] * 6:
    view = gen.send(Event("key", key=k))
print("6 downs highlight:", view.highlight)
try:
    gen.send(Event("key", key="enter"))
    while True: gen.send(Event("tick", dt=55))
except StopIteration as e: print("enter ->", e.value)
# the save menu has no quick button
gen = menus.save_menu(g); view = next(gen); print("save menu buttons:", view.buttons())
