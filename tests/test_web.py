from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys; sys.path.insert(0, SRC)
from PIL import Image
import actions
from game import Game, Player, DELTAS
from assets import load_level
from scene import SceneBuilder, VIEW_W, VIEW_H
from hud import load_hud_graphics, draw_party, draw_compass, draw_messages, draw_parchment, strip_codes
from inventory import hand_usable
D = DATA; OUT = (OUT + '/')
g = Game(load_level(D, 4), Player(0, 0, 0), data_dir=D, load_graphics=True)
L = g.level
spot = None
for y in range(32):
    for x in range(32):
        for side in range(4):
            if L.special_types[L.face(x, y, side)] == 0xFF:
                dx, dy = DELTAS[side]
                px, py = x + dx, y + dy
                if L.in_bounds(px, py) and g.level.passable(px, py, side ^ 2) is not None:
                    spot = (px, py, side ^ 2, x, y); break
        if spot: break
    if spot: break
px, py, facing, wx, wy = spot
g.player.x, g.player.y, g.player.facing = px, py, facing
print("web at", (wx, wy), "party at", (px, py), "facing", "NESW"[facing], "can move:", g.can_move(px, py, facing))
hud = load_hud_graphics(D)
def shot(name, extra=None):
    sc = SceneBuilder(g.level, g.gfx, g.item_gfx, g)
    view = sc.render(g.player.x, g.player.y, g.player.facing)
    frame = bytearray(g.gfx.playfield)
    for r in range(VIEW_H): frame[r*320:r*320+VIEW_W] = view[r*VIEW_W:(r+1)*VIEW_W]
    draw_party(frame, hud, g.party, g.items, g.item_gfx, g.swapping, lambda i: (hand_usable(g, i, 0), hand_usable(g, i, 1)))
    draw_compass(frame, hud, g.player.facing); draw_messages(frame, hud, g.messages)
    if g.parchment: draw_parchment(frame, hud, g.parchment)
    img = Image.frombytes("P", (320, 200), bytes(frame)); img.putpalette([v for rgb in g.gfx.palette for v in rgb])
    img.convert("RGB").resize((960, 600), Image.NEAREST).save(OUT + name)
shot("web_before.png")
actions.use_hand(g, 0, 0)       # fighter hacks the web
actions.use_hand(g, 1, 1)       # thief punches: MISS (wall now gone? -> miss)
actions.use_hand(g, 3, 0)       # cleric: can't reach
c = g.party[2]; c.inventory[0] = g.items.duplicate(next(i for i, it in enumerate(g.items.items) if i and it.block != -1 and it.type == 7))
actions.use_hand(g, 2, 0)       # mage with bow: no ammo
g.party[1].effect_flags |= 0x40
g.swapping = 2
print("after:", [c.slot_status[:2] for c in g.party[:4]], "can move now:", g.can_move(px, py, facing))
shot("web_after.png")
g.parchment = actions.parchment_text(g, 46)
shot("parchment.png")
