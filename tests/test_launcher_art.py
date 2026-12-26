"""Launcher art: shrunk covers/logos/backdrops and the font are shipped."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame
import paths

fails = 0
def ok(name, cond):
    global fails
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails += 1

pygame.init(); pygame.display.set_mode((64, 64))
d = paths.launcher_art_dir()
ART = any(d.glob("*_cover.jpg"))        # (the public source leaves the covers and logos out: the launcher does without)
for g in ("eob1", "eob2", "eob3") if ART else ():
    for suffix in ("cover.jpg", "logo.png", "backdrop.jpg"):
        ok(f"{g}_{suffix} exists", (d / f"{g}_{suffix}").exists())
ok("launcher.ttf exists", (d / "launcher.ttf").exists())
for g in ("eob1", "eob2", "eob3") if ART else ():
    try:
        c = pygame.image.load(str(d / f"{g}_cover.jpg"))
        l = pygame.image.load(str(d / f"{g}_logo.png"))
        b = pygame.image.load(str(d / f"{g}_backdrop.jpg"))
        ok(f"{g} cover 480 tall", c.get_height() == 480)
        ok(f"{g} logo 800 wide with alpha", l.get_width() == 800 and l.get_masks()[3] != 0)
        ok(f"{g} backdrop 1280x800", b.get_size() == (1280, 800))
    except Exception as e:
        ok(f"{g} art loads ({e})", False)
try:
    f = pygame.font.Font(str(d / "launcher.ttf"), 26)
    ok("font renders", f.render("Start", True, (255, 255, 255)).get_width() > 20)
except Exception as e:
    ok(f"font loads ({e})", False)
total = sum(p.stat().st_size for p in d.glob("*")) if d.exists() else 10**9
ok(f"folder under 1.5 MB ({total})", total < 1_500_000)
spec = open(os.path.join(os.path.dirname(__file__), "..", "EOB.spec")).read()
ok("EOB.spec bundles launcher_art", "launcher_art" in spec)
print(f"{fails} failed")
sys.exit(1 if fails else 0)
