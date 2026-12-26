from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys, shutil, pathlib; sys.path.insert(0, SRC)
from PIL import Image
import camp as _camp; _camp.COMPACT = False   # (clicks at the original's button places)
import camp, saveload, rules
from game import Game, Player
from assets import load_level
import hud as H
from scene import SceneBuilder, VIEW_W, VIEW_H
from inventory import hand_usable
D = DATA; OUT = (OUT + '/sl/')
saveload.SAVE_DIR = pathlib.Path(OUT) / "saves2"
shutil.rmtree(saveload.SAVE_DIR, ignore_errors=True)
g = Game(load_level(D, 1), Player(10, 15, 0), data_dir=D, load_graphics=True); g.rng.seed(1)
hudg = H.load_hud_graphics(D)
def shot(g):
    view = SceneBuilder(g.level, g.gfx, g.item_gfx, g).render(g.player.x, g.player.y, g.player.facing)
    frame = bytearray(g.gfx.playfield)
    for r in range(VIEW_H): frame[r*320:r*320+VIEW_W] = view[r*VIEW_W:(r+1)*VIEW_W]
    H.draw_party(frame, hudg, g.party, g.items, g.item_gfx, None, lambda i: (hand_usable(g, i, 0), hand_usable(g, i, 1)))
    H.draw_compass(frame, hudg, g.player.facing); H.draw_messages(frame, hudg, g.messages)
    if g.camp: g.camp.draw(frame, hudg)
    img = Image.frombytes("P", (320, 200), bytes(frame)); img.putpalette([v for rgb in g.gfx.palette for v in rgb])
    return img.convert("RGB")
def ev(g, kind, pos=(0, 0), key=""):
    g.camp_event(kind, pos, key)
def ticks(g, n=5):
    for _ in range(n): g.update(33)
imgs = []
g.move_forward(); g.move_forward(); g.turn_right()
g.open_camp(); ev(g, "click", (20, 20 + 17 * 5 + 3))      # Game Options (6th button)
imgs.append(shot(g))
ev(g, "click", (20, 20 + 17 * 1 + 3)); ticks(g)            # Save Game
imgs.append(shot(g))
ev(g, "click", (20, 25)); ticks(g)                         # slot 1
for ch in "start": ev(g, "key", key=ch)
ticks(g, 2); imgs.append(shot(g))
ev(g, "key", key="enter"); ticks(g, 3); imgs.append(shot(g))
ticks(g, 50)
print("slots", saveload.slot_names(), "camp", g.camp is not None)
ev(g, "click", (20, 20 + 3)); ticks(g)                     # Load Game
imgs.append(shot(g))
ev(g, "click", (20, 25)); ticks(g, 4)
print("load request", g.load_request, "camp", g.camp)
g2 = saveload.load_slot(D, g.load_request, load_graphics=True)
print("loaded at", (g2.player.x, g2.player.y, g2.player.facing), "was", (g.player.x, g.player.y, g.player.facing))
# defeat
for ci in range(4): rules.inflict_damage(g2, ci, 200)
print("defeated", g2.defeated, type(g2.camp).__name__)
imgs.append(shot(g2))
ev(g2, "key", key="x"); ticks(g2, 2); imgs.append(shot(g2))
ev(g2, "click", (20, 25)); ticks(g2, 4)
print("after defeat load", g2.load_request, g2.menu_request)
sheet = Image.new("RGB", (640, 200 * ((len(imgs) + 1) // 2)))
for i, im in enumerate(imgs): sheet.paste(im, ((i % 2) * 320, (i // 2) * 200))
sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST).save(OUT + "ingame.png")
