from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys; sys.path.insert(0, SRC)
from PIL import Image
import camp as _camp; _camp.COMPACT = False   # (clicks at the original's button places)
import camp, spells
from game import Game, Player, block_of
from assets import load_level
from hud import strip_codes
import hud as H
from scene import SceneBuilder, VIEW_W, VIEW_H
from inventory import hand_usable
D = DATA; OUT = (OUT + '/')
g = Game(load_level(D, 1), Player(10, 15, 0), data_dir=D, load_graphics=True); g.rng.seed(1)
hudg = H.load_hud_graphics(D)
def click(x, y, kind="click"): g.camp_event(kind, (x, y))
def shot(name):
    view = SceneBuilder(g.level, g.gfx, g.item_gfx, g).render(g.player.x, g.player.y, g.player.facing)
    frame = bytearray(g.gfx.playfield)
    for r in range(VIEW_H): frame[r*320:r*320+VIEW_W] = view[r*VIEW_W:(r+1)*VIEW_W]
    H.draw_party(frame, hudg, g.party, g.items, g.item_gfx, None, lambda i: (hand_usable(g, i, 0), hand_usable(g, i, 1)))
    H.draw_compass(frame, hudg, g.player.facing); H.draw_messages(frame, hudg, g.messages)
    if g.camp: g.camp.draw(frame, hudg)
    img = Image.frombytes("P", (320, 200), bytes(frame)); img.putpalette([v for rgb in g.gfx.palette for v in rgb])
    return img.convert("RGB")
imgs = []
g.open_camp(); g.camp_event("move", (30, 40)); imgs.append(shot("main"))
click(20, 40); click(20, 61); imgs.append(shot("memorize"))
click(140, 130)
# scribe: give the thief a mage scroll of a spell the mage lacks (armor = 1)
sc = next(i for i, it in enumerate(g.items.items) if i and it.block != -1 and it.type == 34 and it.value == 1)
g.party[1].inventory[5] = g.items.duplicate(sc)
click(20, 74)                         # Scribe Scrolls (y 71)
print("scribe view:", type(g.camp.view).__name__, getattr(g.camp.view, "lines", None))
imgs.append(shot("scribe"))
click(20, 52)
print("mage knows armor:", bool(g.party[2].mage_spells_known & 1), "scroll gone:", g.party[1].inventory[5] == 0, "view", type(g.camp.view).__name__)
click(20, 108)                        # Game Options (y 105)
print("options:", g.camp.view.title, [b.label for b in g.camp.view.buttons])
click(20, 57)                         # Drop character
print("drop ->", getattr(g.camp.view, "message", "").replace("\r", " ").strip())
for _ in range(40): g.update(50)
click(20, 91)                         # Preferences
print("prefs:", g.camp.view.title, [b.label for b in g.camp.view.buttons])
click(20, 23); print("  after toggle:", [b.label for b in g.camp.view.buttons][:2])
click(140, 125)                       # back
click(140, 125)                       # exit camp
print("needs-rest box?", type(g.camp.view).__name__ if g.camp else "closed")
for _ in range(40): g.update(50)
print("closed:", g.camp is None)
# monsters near: rest aborted
g2 = Game(load_level(D, 1), Player(20, 14, 0), data_dir=D); g2.rng.seed(2); g2.move_party(block_of(20, 14))
g2.open_camp(); g2.camp_event("click", (20, 23))
print("rest near kobolds -> camp open:", g2.camp is not None, strip_codes(g2.messages[-1]))
w = sum(i.width for i in imgs); out = Image.new("RGB", (w, 200)); x = 0
for i in imgs: out.paste(i, (x, 0)); x += i.width
out.resize((w * 2, 400), Image.NEAREST).save(OUT + "camp.png")
