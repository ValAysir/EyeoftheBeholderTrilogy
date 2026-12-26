"""Enhanced graphics (hires.py): drawn again at scale 1 with no redrawn
pictures, the frame must come out exactly as the classic renderer draws
it - on every level, from many squares, with the inventory, the stats
page, the spellbook, the camp, a letter, monsters and flying things.
Then a small hi-res folder is tried at 6x and the pictures saved to look at."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys
sys.path.insert(0, (STUBS + '/fakepg')); sys.path.insert(0, SRC)
import os
import random
import pygame
from PIL import Image
from game import Game, Player
from assets import load_level
import renderer, hires, drawlist
from hires_pillow import PillowBackend

D = DATA
B = PillowBackend()


def rgb_of(frame, palette):
    pal = [bytes(c[:3]) for c in palette] + [b"\0\0\0"] * (256 - len(palette))
    return b"".join(pal[p] for p in frame)


def check(r, g, label):
    r._last_key = None
    r.draw(pygame.display.set_mode(r.size), g)
    want = rgb_of(r.last_frame, r.gfx.palette)
    got = B.rgb_bytes(r.last_picture)
    if got != want:
        bad = [i for i in range(0, len(want), 3) if got[i:i + 3] != want[i:i + 3]]
        xs = [(i // 3) % 320 for i in bad]
        ys = [(i // 3) // 320 for i in bad]
        Image.frombytes("RGB", (320, 200), got).save(f"{OUT}/hires_bad_{label}.png")
        Image.frombytes("RGB", (320, 200), want).save(f"{OUT}/hires_want_{label}.png")
        print("MISMATCH", label, len(bad), "pixels in", (min(xs), min(ys), max(xs), max(ys)))
        return False
    return True


fails = 0
frames = 0
rng = random.Random(5)
for lv in range(1, 13):
    level = load_level(D, lv)
    g = Game(level, Player(10, 15, 0), data_dir=D, load_graphics=True)
    r = renderer.EnhancedRenderer(g, backend=B, pack=hires.Pack(), scale=1, layout={})
    open_squares = [(x, y) for y in range(32) for x in range(32)
                    if any(level.faces[y][x][s] == 0 for s in range(4))]
    rng.shuffle(open_squares)
    for x, y in open_squares[:14]:
        for f in range(4):
            g.player.x, g.player.y, g.player.facing = x, y, f
            frames += 1
            if not check(r, g, f"L{lv}_{x}_{y}_{f}"):
                fails += 1
print("views checked", frames, "mismatches", fails)

# The HUD's pages and dialogs, on level 1.
g = Game(load_level(D, 1), Player(10, 15, 0), data_dir=D, load_graphics=True)
r = renderer.EnhancedRenderer(g, backend=B, pack=hires.Pack(), scale=1, layout={})
for i, c in enumerate(g.party):
    if c.present:
        c.damage_taken = 3 + i
        c.slot_status[0] = (-1, -2, -3, -4, 7, 0)[i]
g.party[1].hp = 0
g.messages += ["You hit the kobold.", "\x06\x08A red message, long enough to wrap onto a second line of the box."]
ok = check(r, g, "party")
g.open_inventory(0); ok &= check(r, g, "inventory")
g.inventory_page = 2; ok &= check(r, g, "stats")
g.close_inventory()
g.parchment = "A letter.\nIt has two lines and then a much longer one that has to be wrapped somewhere."
ok &= check(r, g, "parchment")
g.parchment = None
g.party_effects |= 2; ok &= check(r, g, "detect_magic"); g.party_effects &= ~2
g.open_camp(); ok &= check(r, g, "camp")
for key in ("down", "enter"):
    g.camp_event("key", key=key)
ok &= check(r, g, "camp_menu2")
print("hud pages identical:", bool(ok))
fails += 0 if ok else 1

# A tiny hi-res folder: a redrawn compass needle, box top and the font sheet,
# drawn at 6x - saved to look at.
pack_dir = os.path.join(OUT, "hires_pack")
import shutil
shutil.rmtree(pack_dir, ignore_errors=True)
os.makedirs(os.path.join(pack_dir, "ui/compass"), exist_ok=True)
os.makedirs(os.path.join(pack_dir, "ui/hud"), exist_ok=True)
img = Image.new("RGBA", (24 * 6, 17 * 6), (0, 0, 0, 0))
from PIL import ImageDraw
d = ImageDraw.Draw(img)
d.ellipse((4, 4, 24 * 6 - 4, 17 * 6 - 4), fill=(200, 160, 60, 255), outline=(255, 240, 200, 255), width=4)
img.save(os.path.join(pack_dir, "ui/compass/piece0_facingN.png"))
Image.new("RGB", (64 * 6, 24 * 6), (90, 70, 120)).save(os.path.join(pack_dir, "ui/hud/box_top.png"))
g = Game(load_level(D, 1), Player(10, 15, 0), data_dir=D, load_graphics=True)
r = renderer.EnhancedRenderer(g, backend=B, pack=hires.Pack([pack_dir]), scale=6, smooth=True)
r.draw(pygame.display.set_mode(r.size), g)
B.save(r.last_picture, os.path.join(OUT, "hires_6x_smooth.png"))
used = sorted(r.compositor.used)
print("6x picture", B.size(r.last_picture), "used", used)
fails += 0 if used == ["ui/compass/piece0_facingN", "ui/hud/box_top"] else 1
print("redraws still missing for this frame:", len(r.compositor.missing))

# A monster that has just been hit flashes in one colour (white) - redrawn ones too.
red = Image.new("RGBA", (56 * 6, 96 * 6), (200, 30, 30, 255))
os.makedirs(os.path.join(pack_dir, "monsters/KOBOLD"), exist_ok=True)
red.save(os.path.join(pack_dir, "monsters/KOBOLD/frame1.png"))
c = hires.Compositor(B, hires.Pack([pack_dir]), 6)
from assets import Shape
pal = g.gfx.palette
hit = Shape(56, 96, bytes([15]) * (56 * 96), key="monsters/KOBOLD/frame1", fx=("flash", 15))
pic = c._fit(("monsters/KOBOLD/frame1",), 56, 96, False, hit.fx, pal)
print("flash colour", pic.getpixel((10, 10)), "palette 15", tuple(pal[15][:3]))
fails += pic.getpixel((10, 10))[:3] != tuple(pal[15][:3])

# A shrunk monster isn't stretched over the blank its sprite is padded with: the same
# proportions (and the same side blank) at every distance, mirrored or not.
from monsters import scale_step
full = Shape(56, 96, bytes([15]) * (56 * 96), key="monsters/KOBOLD/frame1")
shp = full
for steps in (1, 2):
    shp = scale_step(shp)
    shp.key = full.key
    for mirrored in (False, True):
        rec = drawlist.DrawList()
        rec.shape(shp, 0, 0, mirrored)
        out = c.compose(rec.ops, bytes(320 * 200), pal, clear=True)
        x1, y1, x2, y2 = out.getchannel("A").getbbox()
        ratio = (x2 - x1) / (y2 - y1)
        good = abs(ratio - 56 / 96) < 0.01 and (x2 == shp.width * 6 if mirrored else x1 == 0)
        print("shrunk", steps, "mirrored" if mirrored else "", (x1, y1, x2, y2), round(ratio, 3), "ok" if good else "BAD")
        fails += not good

# The enhanced boxes: names centred, no "HP"; and a TrueType FONT6.
os.makedirs(os.path.join(pack_dir, "ui/fonts"), exist_ok=True)
import shutil
ttf = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
if os.path.exists(ttf):
    shutil.copy(ttf, os.path.join(pack_dir, "ui/fonts/FONT6.ttf"))
g = Game(load_level(D, 1), Player(10, 15, 0), data_dir=D, load_graphics=True)
g.messages += ["Welcome to the sewers of Waterdeep. A long message that wraps onto the next line."]
r = renderer.EnhancedRenderer(g, backend=B, pack=hires.Pack([pack_dir]), scale=6, smooth=True)
r.draw(pygame.display.set_mode(r.size), g)
B.save(r.last_picture, os.path.join(OUT, "hires_6x_layout.png"))
import hud as H
print("layout after drawing:", H.layout)
fails += H.layout != H.ORIGINAL_LAYOUT
if os.path.exists(ttf):
    print("font used:", "ui/fonts/FONT6" in r.compositor.used)
    fails += "ui/fonts/FONT6" not in r.compositor.used
sys.exit(1 if fails else 0)
