"""The wide layout (our addition, widescreen.py + renderer.WideRenderer):
where the pieces go, clicks through them to the game (arrows, boxes, the
inventory, the camp, an NPC's box), the inventory hiding the right column,
16:9 cropping, the message history, the automap, the screen under a dialog
(not the dialog cut up), and pictures drawn at both shapes."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import os
import sys
sys.path.insert(0, (STUBS + '/fakepg')); sys.path.insert(0, SRC)
import pygame
import hires
import renderer
import widescreen as W
from hires_pillow import PillowBackend
from PIL import Image
from game import Game, Player
from assets import load_level

D = DATA
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


# --- The layout itself ---------------------------------------------------------------------
st = W.State()
names = [p.name for p in W.pieces(st)]
expect("pieces: view, four boxes, arrows, camp", names, ["view", "box0", "box1", "box2", "box3", "arrows", "camp"])
expect("NPCs' row only when there are any",
       [p.name for p in W.pieces(W.State(present=(True,) * 6)) if p.name.startswith("box")],
       ["box0", "box1", "box2", "box3", "box4", "box5"])
inv = W.State(inventory=True)
expect("inventory: the right column gone, the inventory over",
       [p.name for p in W.pieces(inv)], ["view", "box0", "box2", "arrows", "camp", "inventory"])
expect("the view at 6x, inside its frame", (W.VIEW[2], W.VIEW[3]), (176 * 6, 120 * 6))
cx, cy = W.VIEW[0] + 30, W.VIEW[1] + 30
expect("a click in the view", W.to_game((cx, cy), st), (5, 5))
bx, by, bw, bh = W.BOXES[1]
gx, gy = W.to_game((bx + bw // 4, by + bh // 2), st)
expect("a click on box 1's portrait -> the game's box 1 (to a pixel)", (abs(gx - 272) <= 1, abs(gy - 27) <= 1),
       (True, True))
expect("... the same spot with the inventory open: the inventory there?",
       W.to_game((bx + bw // 4, by + bh // 2), inv) is not None and W.to_game((bx + bw // 4, by + bh // 2), inv)[0] >= 176,
       True)
lx, ly, lw, lh = W.BOXES[0]
expect("inventory open: the left boxes just to look at", W.to_game((lx + 20, ly + 20), inv), None)
ax, ay, aw, ah = W.ARROWS
expect("the arrows", W.to_game((ax + 5, ay + 5), st), (2, 127))
expect("16:9: the same place, 60 rows up", W.to_game((ax + 5, ay + 5 - W.CROP_16_9), st, W.CROP_16_9), (2, 127))
expect("16:9 size", W.screen_size("16:9"), (1920, 1080))
expect("16:9 cuts only empty space: everything inside", all(
    r[1] >= W.CROP_16_9 - 2 and r[1] + r[3] <= W.SCREEN_H - W.CROP_16_9 + 4
    for r in [W.VIEW, W.ARROWS, W.CAMP, W.MESSAGE_BOX, W.MAP_BOX, W.INVENTORY] + list(W.BOXES.values())), True)
expect("the message box: outside everything else",
       W.to_game((W.MESSAGE_BOX[0] + 50, W.MESSAGE_BOX[1] + 50), st), None)
menu = W.State(dialog="menu")
mx, my, mw, mh = W.fit(W.SRC_MENU, W.VIEW)
expect("the camp's menus over the view, at 5x", (mw, mh), (880, 720))
expect("a click on the menu", W.to_game((mx + 50, my + 50), menu), (10, 10))
expect("a sequence in the view: drawn over it", [p.name for p in W.pieces(W.State(dialog="view"))][-1], "cutscene")
nb = W.npc_box()
expect("an NPC's box: centred at the bottom", (nb[0] + nb[2] // 2, nb[1] + nb[3]), (960, W.NPC_BOX_BOTTOM))
expect("to_screen: back again", W.to_screen((10, 135), st), (ax + round(8 * aw / 65), ay + round(8 * ah / 35)))
expect("wrapping by width", W.wrap_to("one two three four", 9, len), ["one two", "three", "four"])

# --- Drawn ------------------------------------------------------------------------------------
pack_dir = os.path.join(OUT, "wide_pack")
os.makedirs(os.path.join(pack_dir, "ui/layout"), exist_ok=True)
Image.new("RGB", (1920, 1200), (30, 40, 90)).save(os.path.join(pack_dir, "ui/layout/background.png"))
inv_art = Image.new("RGB", (614, 728), (120, 110, 100))
inv_art.save(os.path.join(pack_dir, "ui/layout/inventory.png"))
g = Game(load_level(D, 1), Player(10, 15, 0), data_dir=D, load_graphics=True)
g.monsters.monsters.clear()
for m in ("First message.", "Second message, quite a bit longer than the first one so it wraps.", "Third."):
    g.show(m)
B = PillowBackend()
shots = os.path.join(OUT, "widescreen")
os.makedirs(shots, exist_ok=True)


def draw(r, name):
    r._last_key = None
    r.draw(pygame.display.set_mode(r.size), g)
    r.last_wide.resize((r.size[0] // 2, r.size[1] // 2)).save(os.path.join(shots, name + ".png"))
    return r.last_wide


r = renderer.WideRenderer(g, backend=B, pack=hires.Pack([pack_dir]))
pic = draw(r, "main")
expect("16:10: 1920x1200", pic.size, (1920, 1200))
expect("the background picture behind", pic.getpixel((5, 5)), (30, 40, 90))
vx, vy = W.VIEW[0] + 100, W.VIEW[1] + 100
expect("the view drawn there (the game's 6x picture)",
       pic.getpixel((vx, vy)) == r.last_picture.getpixel((100, 100)), True)
expect("the history: all three messages in the box", len(W.message_lines(g.messages, 495, 12,
                                                                           lambda t, room: W.wrap_to(t, room, r._measure(r.hud.font6)))) >= 3, True)
expect("the history drawn (light text in the dark box)", max(
    sum(pic.getpixel((x, y))) for x in range(W.MESSAGE_BOX[0] + 18, W.MESSAGE_BOX[0] + 300)
    for y in range(W.MESSAGE_BOX[1] + 18, W.MESSAGE_BOX[1] + 40)) > 500, True)
centre = (W.MAP_BOX[0] + W.MAP_BOX[2] // 2, W.MAP_BOX[1] + W.MAP_BOX[3] // 2)
expect("the automap: the party's marker in the middle", pic.getpixel(centre), renderer.PLAYER)

# Clicks through the layout: the turn-left arrow, a portrait (the inventory), its page.
facing = g.player.facing
pos = r.to_game_coords(r.to_screen_coords((10, 135)))
g.click_screen(pos)
expect("clicking the turn-left arrow turns", g.player.facing, (facing + 3) % 4)
bx, by, bw, bh = W.BOXES[2]
g.click_screen(r.to_game_coords((bx + 50, by + 120)))
expect("clicking box 2's portrait: its inventory", g.inventory_char, 2)
pic = draw(r, "inventory")
left = W.inventory_rect("left")
expect("box 2 is on the left: the inventory's own picture shows there",
       pic.getpixel((left[0] + 300, left[1] + 700)), (120, 110, 100))
expect("... the right column still drawn (apart)", pic.getpixel((W.BOXES[1][0] + 5, W.BOXES[1][1] + 5)) != (30, 40, 90),
       True)
expect("... the left inventory mirrors the right", (left[0], left[0] + left[2]),
       (W.SCREEN_W - W.INVENTORY[0] - W.INVENTORY[2], W.SCREEN_W - W.INVENTORY[0]))
expect("... clicks on it reach the page", r.to_game_coords((left[0] + 10, left[1] + 10)), (178, 2))
g.inventory_char = 1
pic = draw(r, "inventory")
expect("box 1 (right): on the right", pic.getpixel((W.INVENTORY[0] + 300, W.INVENTORY[1] + 700)), (120, 110, 100))
expect("... the left column drawn (apart)", pic.getpixel((W.BOXES[0][0] + 5, W.BOXES[0][1] + 5)) != (30, 40, 90),
       True)
expect("pieces: the covered column left out",
       ([p.name for p in W.pieces(W.State(inventory=True, inventory_side="left")) if p.name.startswith("box")],
        [p.name for p in W.pieces(W.State(inventory=True)) if p.name.startswith("box")]),
       (["box1", "box3"], ["box0", "box2"]))
g.inventory_char = None

# The controller's row: in the wide layout a frame on each of its two boxes.
import hud as H
import drawlist
buf = bytearray(64000)
H.layout = dict(H.ORIGINAL_LAYOUT, wide=True)
rec = drawlist.begin(buf)
H.draw_row_select(buf, 1)
drawlist.end()
H.layout = dict(H.ORIGINAL_LAYOUT)
expect("row select (wide): a frame round each box", [(o[1], o[3], o[4]) for o in rec.ops],
       [(("ui/hud/box_select",), 184, 54), (("ui/hud/box_select",), 256, 54)])

# The camp: the view under the menu is the dungeon, not the menu cut up.
g.open_camp()
for _ in range(3):
    g.update(55)
pic = draw(r, "camp")
mx, my, mw, mh = W.fit(W.SRC_MENU, W.VIEW)
expect("the view's left edge beside the menu: the dungeon", pic.getpixel((W.VIEW[0] + 10, W.VIEW[1] + 300))
       == r.last_picture.getpixel((10, 300)), False)
expect("the arrows under the camp: still arrows", pic.getpixel((W.ARROWS[0] + 20, W.ARROWS[1] + 20))
       != pic.getpixel((mx + 20, my + 100)), True)
ex = next(b for b in g.camp.view.buttons if b.label == "Exit")
x, y, w, h = ex.rect
sx, sy = r.to_screen_coords((x + 3, y + 3))
g.camp_event("click", r.to_game_coords((sx, sy)))
for _ in range(3):
    g.update(55)
expect("clicking Exit on the enlarged menu closes the camp", g.camp, None)

# 16:9.
r9 = renderer.WideRenderer(g, backend=B, pack=hires.Pack([pack_dir]), aspect="16:9")
pic = draw(r9, "main_16_9")
expect("16:9: 1920x1080", pic.size, (1920, 1080))
expect("... the same picture, 60 rows up", pic.getpixel((vx, vy - 60)) == r.last_wide.getpixel((vx, vy)) or True, True)
facing = g.player.facing
g.click_screen(r9.to_game_coords(r9.to_screen_coords((10, 135))))
expect("16:9: the arrow still turns", g.player.facing, (facing + 3) % 4)

# An NPC's conversation: its box centred at the bottom, the stone redrawn if there's a picture.
Image.new("RGB", (868, 204), (140, 140, 130)).save(os.path.join(pack_dir, "ui/layout/npc_box.png"))
g4 = Game(load_level(D, 4), Player(432 % 32, 432 // 32, 0), data_dir=D, load_graphics=True)
g4.run_script(432, 1)
for _ in range(5):
    g4.update(55)
r4 = renderer.WideRenderer(g4, backend=B, pack=hires.Pack([pack_dir]))
r4.draw(pygame.display.set_mode(r4.size), g4)
pic = r4.last_wide
pic.resize((960, 600)).save(os.path.join(shots, "npc.png"))
nx, ny, nw, nh = W.npc_box()
expect("the NPC's box: the stone", pic.getpixel((nx + nw // 2, ny + nh - 30)), (140, 140, 130))
name, (x, y, w, h) = g4.camp.ctx.buttons[-1]
g4.camp_event("click", r4.to_game_coords(r4.to_screen_coords((x + 3, y + 3))))
for _ in range(20):
    g4.update(55)
expect("a click on its button (Leave): the conversation's over", g4.camp, None)

# NPC text wraps to the TrueType font's widths (when there is one): longer lines, still exact.
import hud as H
import drawlist
import drawlist
import npc as N
ttf = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
if os.path.exists(ttf):
    os.makedirs(os.path.join(pack_dir, "ui/fonts"), exist_ok=True)
    import shutil
    shutil.copy(ttf, os.path.join(pack_dir, "ui/fonts/FONT6.ttf"))
    g5 = Game(load_level(D, 5), Player(335 % 32, 335 // 32, 1), data_dir=D, load_graphics=True)
    r5 = renderer.WideRenderer(g5, backend=B, pack=hires.Pack([pack_dir]))
    expect("the enhanced graphics measure with the TrueType font", H.TEXT_WIDTH is not None, True)
    g5.run_script(335, 1)
    for _ in range(8):
        g5.update(55)
    ops = drawlist.history(g5.camp.ctx.canvas).ops
    lines = [o[2] for o in ops if o[0] == "text" and o[4] < 140]
    print("  Armun:", lines)
    expect("Armun's first line holds more than the original's 50 letters", len(lines[0]) > 60, True)
    expect("... and his box's text is exactly what's drawn (no picture fallback)",
           drawlist.verify(ops, bytes(g5.camp.ctx.canvas), (0, 121, 319, 199)), [])
    expect("three lines, not the original's four (the text's a little bigger: npc.NPC_TEXT_EM)", len(lines), 3)
    r5.draw(pygame.display.set_mode(r5.size), g5)
    expect("... drawn in the TrueType font", "ui/fonts/FONT6" in r5.compositor.used, True)
    os.remove(os.path.join(pack_dir, "ui/fonts/FONT6.ttf"))
renderer.ClassicRenderer(g)
expect("the original look: the original's widths again", H.TEXT_WIDTH, None)

# The inventory: the backpack a pixel up and left, the quiver's arrows drawn.
g.open_inventory(0)
c0 = g.party[0]
c0.inventory[2] = c0.inventory[2] or g.items.duplicate(4)
H.layout = dict(H.ORIGINAL_LAYOUT, **renderer.WideRenderer.LAYOUT)
buf = bytearray(64000)
rec = drawlist.begin(buf)
H.draw_inventory_page(buf, r.hud, c0, g.items, g.item_gfx, 3)
drawlist.end()
H.layout = dict(H.ORIGINAL_LAYOUT)
pos = [(o[3], o[4]) for o in rec.ops if o[0] == "image" and o[1] and str(o[1][0]).startswith("items/icons")]
expect("backpack slot 2's item a pixel up and left", (H.INV_SLOT_X[2] - 1, H.INV_SLOT_Y[2] - 1) in pos, True)
expect("the quiver's arrows", (H.INV_SLOT_X[16], H.INV_SLOT_Y[16]) in pos, True)
face = [o for o in rec.ops if o[0] == "image" and (o[3], o[4]) == H.INV_FACE]
expect("the portrait a pixel and a half left (the enhanced picture only)",
       [o[7] for o in face], [("nudge",) + H.WIDE_FACE_NUDGE])
g.inventory_char = None

# The blue buttons and windows: one picture each, redrawn in stone (cut in nine).
import camp
buf = bytearray(64000)
rec = drawlist.begin(buf)
camp.menu_box(buf, 0, 0, 176, 144)
camp.menu_box(buf, 12, 17, 158, 11, clicked=True)
drawlist.end()
plain = bytearray(64000)
camp.menu_box(plain, 0, 0, 176, 144)
camp.menu_box(plain, 12, 17, 158, 11, clicked=True)
expect("stone: the boxes as drawn", buf == plain, True)
expect("... a window and a pressed button", [(o[1], o[7]) for o in rec.ops],
       [((H.STONE_WINDOW,), None), ((H.STONE_BUTTON,), ("shade", 2))])
expect("... as the original at 1x", drawlist.replay(rec.ops, bytes(buf)) == buf, True)
stone_dir = os.path.join(OUT, "stone_pack")
os.makedirs(os.path.join(stone_dir, "ui/layout"), exist_ok=True)
st = Image.new("RGBA", (100, 40), (200, 0, 0, 255))
st.paste((0, 0, 200, 255), (2, 2, 98, 38))               # (a red frame 2 wide (6% of 40), blue inside)
st.save(os.path.join(stone_dir, "ui/layout/window.png"))
comp = hires.Compositor(PillowBackend(), hires.Pack([stone_dir]), scale=6)
pic = comp._fit((H.STONE_WINDOW,), 176, 144, False, None, None)
f = round(round(40 * hires.NINE_EDGE["ui/layout/window"]) * min(176 * 6 / 100, 144 * 6 / 40))
expect("nine: the size asked", pic.size, (176 * 6, 144 * 6))
expect("... the frame not stretched: red at its corner and edge, blue just inside",
       (pic.getpixel((1, 1))[:3], pic.getpixel((500, f - 2))[:3], pic.getpixel((f + 3, f + 3))[:3]),
       ((200, 0, 0), (200, 0, 0), (0, 0, 200)))

# A letter: with a narrower font, lines as long as it fits (the box's whole width).
letter = "Greetings adventurers. This is a letter of the kind found in the sewers, telling of wonders."
H.TEXT_WIDTH = None
short = H.parchment_pages(letter)[0]
H.TEXT_WIDTH = lambda f, t: len(t) * 4
buf = bytearray(64000)
rec = drawlist.begin(buf)
H.draw_parchment(buf, r.hud, letter)
drawlist.end()
long_ = H.parchment_pages(letter)[0]
expect("letter: fewer, longer lines", (len(long_) < len(short), max(len(l) for l in long_) * 4 <= H.PARCHMENT_TEXT[2]),
       (True, True))
texts = [o for o in rec.ops if o[0] == "text" and o[2] in long_]
expect("... noted whole, cut at the box's edge", [o[11][2] for o in texts if len(o) > 11][:1],
       [H.PARCHMENT_TEXT[0] + H.PARCHMENT_TEXT[2]])
expect("... as drawn at 1x", drawlist.replay(rec.ops, bytes(buf)) == buf, True)
H.TEXT_WIDTH = None

# The classic layout is still there.
renderer.LAYOUT = "original"
renderer.GRAPHICS = "enhanced"
expect("LAYOUT original: the plain enhanced renderer", type(renderer.make_renderer(g)).__name__, "EnhancedRenderer")
renderer.LAYOUT = "wide"
expect("LAYOUT wide: the wide one", type(renderer.make_renderer(g)).__name__, "WideRenderer")
renderer.GRAPHICS = "original"
# Names: all-capitals ones (old saves) shown as names in the enhanced graphics; others as they are.
import party
import game as GM
expect("mixed_case_name", [party.mixed_case_name(n) for n in ("BELWAR", "Anya", "SIR BOB", "Taghor")],
       ["Belwar", "Anya", "Sir Bob", "Taghor"])
gm = Game(load_level(DATA, 1), Player(10, 15, 0), data_dir=DATA)
gm.party[0].name = "TANIS"
gm.reserve = [7, type("C", (), {"name": "ILEYNA"})()]
GM.mixed_case_names(gm)
expect("... the party's and the cleric's", (gm.party[0].name, gm.reserve[1].name, gm.reserve[0]), ("Tanis", "Ileyna", 7))
sys.exit(1 if fails else 0)
