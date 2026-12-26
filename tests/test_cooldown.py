"""The cooldown sweep (our addition, enhanced graphics): a used hand's rest
as a darkness that sweeps away clockwise, in step with the hand's timers;
the spellbook hand while the book rests; the original look keeps the
dithered grey; unconscious characters keep it too."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import os
import sys
sys.path.insert(0, (STUBS + '/fakepg')); sys.path.insert(0, SRC)
import pygame
import actions
import drawlist
import hires
import hud as H
import renderer
import rules
import spells
from hires_pillow import PillowBackend
from game import Game, Player
from assets import load_level

D = DATA
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


g = Game(load_level(D, 1), Player(10, 15, 0), data_dir=D, load_graphics=True)
g.monsters.monsters.clear()
c = g.party[0]
expect("not used: no rest", rules.hand_cooldown(c, 0), None)
actions.use_hand(g, 0, 0)
expect("just used: all of it to go", rules.hand_cooldown(c, 0), 1.0)
for _ in range(18):
    g.update(55)
expect("result shown, now greyed: two thirds to go", round(rules.hand_cooldown(c, 0), 2), 0.67)
for _ in range(18):
    g.update(55)
expect("halfway through the grey: a third", round(rules.hand_cooldown(c, 0), 2), 0.33)


def frame_ops(layout):
    H.layout = dict(H.ORIGINAL_LAYOUT, **layout)
    buf = bytearray(64000)
    rec = drawlist.begin(buf)
    H.draw_party(buf, g.hud if hasattr(g, "hud") else hud, g.party, g.items, g.item_gfx, None, lambda i: (True, True))
    drawlist.end()
    H.layout = dict(H.ORIGINAL_LAYOUT)
    return rec.ops, buf


hud = H.load_hud_graphics(D)
ops, _ = frame_ops(renderer.EnhancedRenderer.LAYOUT)
cool = [o for o in ops if o[0] == "cooldown"]
expect("enhanced: one sweep, on the fighter's top hand", [(o[1], o[2], o[3], o[4]) for o in cool],
       [(H.BOX_X[0] + H.SLOT_DX, H.BOX_Y[0] + H.SLOT_DY[0], 31, 16)])
expect("... a third to go", round(cool[0][5], 2), 0.33)
grid_key = getattr(hud.slot_grid, "key", None)
ops0, buf0 = frame_ops({})
expect("original look: no sweep", [o for o in ops0 if o[0] == "cooldown"], [])
gx, gy = H.BOX_X[0] + H.SLOT_DX, H.BOX_Y[0] + H.SLOT_DY[0]
_, buf1 = frame_ops(renderer.EnhancedRenderer.LAYOUT)
expect("original look: the dithered grey there (the enhanced frame doesn't have it)",
       buf0[gy * 320 + gx:gy * 320 + gx + 31] != buf1[gy * 320 + gx:gy * 320 + gx + 31], True)

# Unconscious: the plain grey, not a sweep.
c.hp = 0
ops, _ = frame_ops(renderer.EnhancedRenderer.LAYOUT)
expect("unconscious: both hands all dark, no sweep", [o[5] for o in ops if o[0] == "cooldown"][:2], [1.0, 1.0])
c.hp = c.hp_max

# Not usable (the off hand behind a two-handed weapon): all dark.
two = next(i for i, it in enumerate(g.items.items)
           if 0 <= it.type < len(g.items.types) and g.items.types[it.type].hands == 2)
saved_hands = list(g.party[1].inventory[:2])
g.party[1].inventory[0] = g.items.duplicate(two)
H.layout = dict(H.ORIGINAL_LAYOUT, **renderer.EnhancedRenderer.LAYOUT)
buf = bytearray(64000)
rec = drawlist.begin(buf)
import inventory
H.draw_party(buf, hud, g.party, g.items, g.item_gfx, None, lambda i: (inventory.hand_usable(g, i, 0),
                                                                   inventory.hand_usable(g, i, 1)))
drawlist.end()
H.layout = dict(H.ORIGINAL_LAYOUT)
ox, oy = H.BOX_X[1] + H.SLOT_DX, H.BOX_Y[0] + H.SLOT_DY[1]
expect("two-handed: the off hand all dark", [o[5] for o in rec.ops if o[0] == "cooldown" and o[1:3] == (ox, oy)],
       [1.0])
g.party[1].inventory[:2] = saved_hands

# The faces: their left 15 pixels (at 6x) hidden, so the box's frame shows.
fx, fy = H.BOX_X[0] + H.FACE_DX, H.BOX_Y[0] + H.FACE_DY
faces = [o for o in rec.ops if o[0] == "image" and o[3:5] == (fx, fy)]
expect("enhanced: the face clipped at the left", faces[0][6], (fx + 15 / 6, fy, fx + 32, fy + 32))
expect("... 15 pixels at 6x", hires._clip_rect(faces[0][6], 6, (1920, 1200))[0] - fx * 6, 15)
ops0, _ = frame_ops({})
expect("original look: not clipped", [o[6] for o in ops0 if o[0] == "image" and o[3:5] == (fx, fy)][0], None)

# The spellbook's rest after a cast: the mage's book hand.
mage = next(i for i, ch in enumerate(g.party[:4]) if ch.name == "MAGE")
m = g.party[mage]
m.mage_spells[:3] = [4, 0, 0]
book_hand = next(h for h in (0, 1) if m.inventory[h] and actions.kind_of(g, m.inventory[h]) == actions.KIND_BOOK)
spells.cast_memorised(g, mage, 4, 0, mage)
expect("cast: the book rests", round(rules.book_cooldown(m), 2), 1.0)
ops, _ = frame_ops(renderer.EnhancedRenderer.LAYOUT)
bx, by = H.BOX_X[mage & 1] + H.SLOT_DX, H.BOX_Y[mage >> 1] + H.SLOT_DY[book_hand]
expect("... its hand swept", any(o[0] == "cooldown" and o[1:3] == (bx, by) for o in ops), True)


def book_ops(layout):
    import spells as SP
    H.layout = dict(H.ORIGINAL_LAYOUT, **layout)
    buf = bytearray(64000)
    rec = drawlist.begin(buf)
    bk = SP.SpellBook() if hasattr(SP, "SpellBook") else type("B", (), dict(level=0, offset=0, selected=0))()
    H.draw_spellbook(buf, hud, bk, m.mage_slots if hasattr(m, "mage_slots") else [-1] * 50, True, SP.MAGE_LIST,
                     caster=m)
    drawlist.end()
    H.layout = dict(H.ORIGINAL_LAYOUT)
    return rec.ops


expect("the open book: swept too, not greyed",
       [o[1:5] for o in book_ops(renderer.EnhancedRenderer.LAYOUT) if o[0] == "cooldown"], [H.BOOK_AREA])
expect("... the original look: the grey", any(o[0] == "cooldown" for o in book_ops({})), False)

# The wedge itself.
expect("all to go: the whole box", len(hires.cooldown_polygon(0, 0, 186, 96, 1.0)) > 100, True)
q = hires.cooldown_polygon(0, 0, 100, 100, 0.25)
expect("a quarter: the top-left quarter", tuple(round(v, 6) for v in (min(p[0] for p in q), max(p[0] for p in q),
                                                                    min(p[1] for p in q), max(p[1] for p in q))),
       (0, 50, 0, 50))
expect("nothing left: nothing", hires.cooldown_polygon(0, 0, 10, 10, 0), [])

# Drawn: the enhanced frame redraws as the sweep moves.
r = renderer.EnhancedRenderer(g, backend=PillowBackend(), pack=hires.Pack([]), scale=6)
k1 = r._cooldown_key(g)
for _ in range(6):
    g.update(55)
expect("the key moves on with the rest", r._cooldown_key(g) != k1, True)
r.draw(pygame.display.set_mode(r.size), g)
os.makedirs(os.path.join(OUT, "cooldown"), exist_ok=True)
r.last_picture.crop((176 * 6, 0, 320 * 6, 100 * 6)).save(os.path.join(OUT, "cooldown", "boxes.png"))
sys.exit(1 if fails else 0)
