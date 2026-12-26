"""The enhanced graphics outside the game screen (our addition): the main
menu and character creation through renderer.ScreenPresenter, and an NPC
conversation's box - drawn from what was noted (TrueType FONT6 / FONT8
used, nothing left to copy as it is), exact at the original size; and the
original look still just scaled."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import os
import random
import shutil
import sys
sys.path.insert(0, (STUBS + '/fakepg')); sys.path.insert(0, SRC)
import pygame
import drawlist
import hires
import renderer
from hires_pillow import PillowBackend
from camp import Event
from hud import load_hud_graphics

D = DATA
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


B = PillowBackend()
pack = os.path.join(OUT, "screens_pack")
shutil.rmtree(pack, ignore_errors=True)
os.makedirs(os.path.join(pack, "ui/fonts"))
fonts = {"FONT6": "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
         "FONT8": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"}
have_ttf = all(os.path.exists(p) for p in fonts.values())
if have_ttf:
    for name, p in fonts.items():
        shutil.copy(p, os.path.join(pack, f"ui/fonts/{name}.ttf"))
renderer.GRAPHICS = "enhanced"
renderer.EnhancedRenderer.BACKEND = B
renderer.EnhancedRenderer.HIRES_DIRS = (pack,)
screen = pygame.display.set_mode((960, 600))
hud = load_hud_graphics(D)
shots = os.path.join(OUT, "hires_screens")
os.makedirs(shots, exist_ok=True)

# --- The main menu ---------------------------------------------------------------------------
import menus
p = renderer.ScreenPresenter(screen, 3)
expect("enhanced: the window at 6x", (p.scale, p.screen.get_size()), (6, (1920, 1200)))
expect("mouse: window -> screen", (p.to_game((600, 1020)), p.to_game((2000, 10))), ((100, 170), None))
intro, pal = menus.intro_picture(D)
background, pal = menus.main_menu_background(D)
view = menus.MainMenuView(background)
dialog = menus.Dialog(menus._main_menu(view))
buf = bytearray(background)
frame, pal, ops = menus.draw_main_menu(buf, intro, background, pal, dialog, hud, True)
expect("main menu: exact from what was noted", drawlist.verify(ops, bytes(frame)), [])
p.show(frame, pal, ops)
used = sorted(p.compositor.used)
if have_ttf:
    expect("main menu: the big font redrawn", "ui/fonts/FONT8" in used, True)
expect("main menu: the picture is asked for by name", "ui/menus/main_menu_background" in p.compositor.missing, True)
B.save(p.last_picture, os.path.join(shots, "main_menu.png"))
dialog.send(Event("key", key="enter"))                 # LOAD GAME: the load menu over it
for _ in range(10):
    dialog.tick(33)
frame, pal, ops = menus.draw_main_menu(buf, intro, background, pal, dialog, hud, True)
expect("load menu: exact", drawlist.verify(ops, bytes(frame)), [])
p.show(frame, pal, ops)
B.save(p.last_picture, os.path.join(shots, "main_menu_load.png"))
p.close()

# --- Character creation ---------------------------------------------------------------------
import chargen as CG
p = renderer.ScreenPresenter(screen, 3)
g = CG.CharGen(D, hud, random.Random(7), record=True)


def tick(n=1):
    for _ in range(n):
        g.tick(33)


def key(*ks):
    for k in ks:
        g.send(Event("key", key=k))
        tick(20)


def check(label, name):
    ops = g.ops()
    expect(f"{label}: exact", drawlist.verify(ops, bytes(g.screen)), [])
    p.show(g.screen, g.palette, ops)
    B.save(p.last_picture, os.path.join(shots, name + ".png"))


tick(10)
check("chargen start", "chargen_1_start")
key("enter")
check("race menu", "chargen_2_race")
key("enter", "enter", "enter", "enter")
tick(5)
check("stats", "chargen_3_stats")
key("right", "down", "enter")
for ch in "Anya":
    g.send(Event("key", key=ch))
    tick(3)
check("typing the name", "chargen_4_name")
key("enter")
tick(10)
check("one made", "chargen_5_made")
expect("enhanced: the name as typed, small letters too", [c.name for c in g.chars if c.name], ["Anya"])
if have_ttf:
    expect("chargen: the big font redrawn", "ui/fonts/FONT8" in p.compositor.used, True)
expect("chargen: its sheets asked for by name", {"ui/sheets/CHARGEN_CPS", "ui/sheets/CHARGENB_CPS"}
       <= p.compositor.missing, True)
g.close()
expect("closed: no buffers kept", drawlist._histories, {})
p.close()

# --- An NPC's conversation in the game ---------------------------------------------------------
import npc
from game import Game, Player
from assets import load_level
gm = Game(load_level(D, 4), Player(432 % 32, 432 // 32, 0), data_dir=D, load_graphics=True)
gm.run_script(432, 1)
for _ in range(5):
    gm.update(55)
r = renderer.EnhancedRenderer(gm, backend=B, pack=hires.Pack([pack]), scale=6, smooth=True)
r.draw(pygame.display.set_mode(r.size), gm)
if have_ttf:
    expect("Taghor: the small font redrawn in the box", "ui/fonts/FONT6" in r.compositor.used, True)
B.save(r.last_picture, os.path.join(shots, "npc_taghor.png"))
buf = bytearray(64000)
rec = drawlist.begin(buf)
gm.camp.view.draw(buf, hud)
drawlist.end()
expect("the box: its text as text", sum(1 for o in rec.ops if o[0] == "text") > 3, True)
expect("the box: exact", drawlist.verify(rec.ops, bytes(buf), (0, 121, 319, 199)), [])

# --- The original look: just scaled ---------------------------------------------------------------
renderer.GRAPHICS = "original"
p = renderer.ScreenPresenter(screen, 3)
p.show(frame, pal, None)
expect("original: no compositor, the caller's screen", (p.enhanced, p.screen is screen, p.scale), (False, True, 3))
sys.exit(1 if fails else 0)
