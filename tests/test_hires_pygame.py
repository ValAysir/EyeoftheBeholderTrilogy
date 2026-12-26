"""The enhanced graphics with the real Pygame backend (hires_pygame.py) -
skipped where Pygame isn't installed. At scale 1 with no redraws it must
match the classic frame exactly (like test_hires does with Pillow); at 6x
with redrawn pictures, a TrueType font, a shaded and a flashing monster it
must agree with the Pillow backend closely."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import importlib.util
import os
import sys
sys.path.insert(0, SRC)
spec = importlib.util.find_spec("pygame")
if spec is None or "stubs" in (spec.origin or ""):
    print("(no real pygame here: skipped)")
    sys.exit(0)
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame
pygame.init()
pygame.display.set_mode((320, 200))
import random
import shutil
from PIL import Image, ImageChops, ImageStat
from game import Game, Player
from assets import load_level
import renderer, hires
from hires_pygame import PygameBackend
from hires_pillow import PillowBackend

D = DATA
PG, PIL_B = PygameBackend(), PillowBackend()
fails = 0


def rgb_of(frame, palette):
    pal = [bytes(c[:3]) for c in palette] + [b"\0\0\0"] * (256 - len(palette))
    return b"".join(pal[p] for p in frame)


screen = pygame.display.set_mode((2600, 1300))
rng = random.Random(3)
checked = bad = 0
for lv in (1, 5, 8, 11):
    level = load_level(D, lv)
    g = Game(level, Player(10, 15, 0), data_dir=D, load_graphics=True)
    r = renderer.EnhancedRenderer(g, backend=PG, pack=hires.Pack(), scale=1, layout={})
    squares = [(x, y) for y in range(32) for x in range(32) if any(level.faces[y][x][s] == 0 for s in range(4))]
    rng.shuffle(squares)
    for x, y in squares[:6]:
        for f in range(4):
            g.player.x, g.player.y, g.player.facing = x, y, f
            r._last_key = None
            r.draw(screen, g)
            checked += 1
            if PG.rgb_bytes(r.last_picture) != rgb_of(r.last_frame, r.gfx.palette):
                bad += 1
print("pygame backend, scale 1:", checked, "views,", bad, "differ")
fails += bad != 0

# 6x with redraws: pygame and Pillow should agree (up to resampling details).
pack_dir = os.path.join(OUT, "hires_pack_pg")
shutil.rmtree(pack_dir, ignore_errors=True)
for sub in ("ui/hud", "ui/fonts", "monsters/KOBOLD"):
    os.makedirs(os.path.join(pack_dir, sub), exist_ok=True)
Image.new("RGB", (64 * 6, 24 * 6), (90, 70, 120)).save(os.path.join(pack_dir, "ui/hud/box_top.png"))
Image.new("RGBA", (56 * 6, 96 * 6), (200, 30, 30, 255)).save(os.path.join(pack_dir, "monsters/KOBOLD/frame1.png"))
ttf = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
if os.path.exists(ttf):
    shutil.copy(ttf, os.path.join(pack_dir, "ui/fonts/FONT6.ttf"))
pics = {}
for name, b in (("pygame", PG), ("pillow", PIL_B)):
    g = Game(load_level(D, 1), Player(10, 15, 0), data_dir=D, load_graphics=True)
    g.messages += ["Welcome to the sewers of Waterdeep."]
    g.party[0].damage_taken = 7
    r = renderer.EnhancedRenderer(g, backend=b, pack=hires.Pack([pack_dir]), scale=6, smooth=True)
    if b is PIL_B:                    # (the window takes pygame surfaces; keep Pillow's result aside)
        compose = r._finish_frame
        r._finish_frame = lambda frame, f=compose: (f(frame), pygame.Surface((1, 1)))[1]
    r.draw(screen, g)
    pics[name] = Image.frombytes("RGB", b.size(r.last_picture), b.rgb_bytes(r.last_picture))
    used = sorted(r.compositor.used)
    print(name, "used", used)
pics["pygame"].save(os.path.join(OUT, "hires_6x_pygame.png"))
diff = ImageStat.Stat(ImageChops.difference(pics["pygame"], pics["pillow"]).convert("L")).mean[0]
print("pygame vs pillow at 6x: mean difference", round(diff, 2), "(of 255)")
fails += diff > 6           # (edges differ: the two resample and draw fonts a little differently)

# Effects on a redrawn monster.
c = hires.Compositor(PG, hires.Pack([pack_dir]), 6)
pal = g.gfx.palette
flash = c._fit(("monsters/KOBOLD/frame1",), 56, 96, False, ("flash", 15), pal)
shade = c._fit(("monsters/KOBOLD/frame1",), 56, 96, False, ("shade", 2), pal)
print("flash", tuple(flash.get_at((10, 10))), "shade", tuple(shade.get_at((10, 10))))
fails += tuple(flash.get_at((10, 10)))[:3] != tuple(pal[15][:3])
fails += not (tuple(shade.get_at((10, 10)))[0] < 200)
pygame.quit()
sys.exit(1 if fails else 0)
