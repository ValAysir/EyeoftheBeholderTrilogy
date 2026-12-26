# Eye of the Beholder clone in Python
# Copyright (C) 2026 The EOB Python clone authors
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""(our addition, 14 Dec) View -> Enhanced UI: Enhanced's replacement art everywhere but the
3D view, whose pictures stay the original's - EOB1/2 by the view's families of names (walls/,
monsters/, items/ but not the item icons), EOB3 by the view's area."""
from _env import SRC, DATA, DATA3, OUT  # (paths: see _env.py)
import os
import shutil
import sys
from pathlib import Path
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


import pygame
pygame.init()
pygame.display.set_mode((1, 1))
import games
import launcher

# the launcher's View row: EOB1 and EOB3
for gid in ("eob1", "eob3"):
    games.select(gid)
    L = launcher.Launcher.__new__(launcher.Launcher)
    L.cfg = {"graphics": "enhanced_ui"}
    vals = [v for v, _ in L.choices("graphics")]
    expect(f"{gid}: Enhanced UI after Enh. smooth", vals[vals.index("enhanced_smooth") + 1], "enhanced_ui")
    expect(f"{gid}: its label, and a stored one read back", (dict(L.choices("graphics"))["enhanced_ui"], L.value("graphics")),
           ("Enhanced UI", "enhanced_ui"))
games.select("eob1")

# EOB1/2: the compositor keeps the view's pictures original
import drawlist
import hires
from hires_pygame import PygameBackend
root = Path(OUT) / "enhanced_ui"
shutil.rmtree(root, ignore_errors=True)
for key in ("walls/BRICK/front", "monsters/KOBOLD/frame1", "items/axe/size0/sprite00", "items/icons/icon005",
            "ui/hud/box_top"):
    f = root / (key + ".png")
    f.parent.mkdir(parents=True, exist_ok=True)
    red = pygame.Surface((2, 2))
    red.fill((255, 0, 0))
    pygame.image.save(red, str(f))
palette = [(i, i, i) for i in range(256)]


def drawn(key, original_view):
    c = hires.Compositor(PygameBackend(), hires.Pack([root], reserved=set()), 2, False)
    c.original_view = original_view
    rec = drawlist.DrawList()
    rec.image(key, 2, 2, bytes([7] * 4), 0, 0)
    pic = c.compose(rec.ops, bytes(16), palette, size=(4, 4))
    return tuple(pic.get_at((1, 1)))[:3]


for key in ("walls/BRICK/front", "monsters/KOBOLD/frame1", "items/axe/size0/sprite00"):
    expect(f"{key}: replaced in Enhanced, the original in Enhanced UI",
           (drawn(key, False), drawn(key, True)), ((255, 0, 0), (7, 7, 7)))
for key in ("items/icons/icon005", "ui/hud/box_top"):
    expect(f"{key}: replaced in both", (drawn(key, False), drawn(key, True)), ((255, 0, 0), (255, 0, 0)))
import renderer as R
R.GRAPHICS = "enhanced_ui"
expect("(review) R.GRAPHICS enhanced_ui alone: the screens' compositor keeps the view original",
       R.ScreenPresenter(pygame.display.set_mode((320, 200)), 1).compositor.original_view, True)
R.GRAPHICS = "enhanced"
expect("... Enhanced: not", R.ScreenPresenter(pygame.display.set_mode((320, 200)), 1).compositor.original_view, False)
R.GRAPHICS = "original"
hires.ORIGINAL_VIEW = True
expect("Enhanced UI's compositors keep the view original (the flag game.py sets)",
       hires.Compositor(PygameBackend()).original_view, True)
hires.ORIGINAL_VIEW = False
expect("... Enhanced's don't", hires.Compositor(PygameBackend()).original_view, False)

# EOB3: pictures in the view's area kept original
if DATA3:
    from aesop import hires as ah
    from aesop.bench import find_res
    from aesop.res import ResFile
    from aesop.screen import Screen
    import export_eob3
    res = ResFile(find_res(DATA3))
    WRAITH = res.find("Sword wraith")
    r3 = Path(OUT) / "enhanced_ui3"
    shutil.rmtree(r3, ignore_errors=True)
    (r3 / "eob3" / "monsters" / "sword_wraith").mkdir(parents=True)
    red = pygame.Surface((1, 1))
    red.fill((255, 0, 0))
    pygame.image.save(red, str(r3 / "eob3" / "monsters" / "sword_wraith" / "00.png"))
    reps = ah.Replacements(res, [r3 / "eob3", r3 / "common"])
    reps.original_view = True
    w, h, px, mask = Screen(res).shape(WRAITH, 0)
    spot = next((x, y) for y in range(h) for x in range(w) if mask[y * w + x])

    def shown(x0, y0):
        scr = Screen(res)
        scr.palette = [(i, i, i) for i in range(256)]
        ah.track(scr, reps)
        scr.fill_rect(0, 0, 319, 199, 3)
        scr.draw_bitmap(WRAITH, 0, x0, y0)
        frame = pygame.Surface((320, 200), depth=8)
        frame.set_palette(scr.palette)
        frame.get_buffer().write(bytes(scr.pixels))
        canvas = pygame.Surface((640, 400))
        pygame.transform.scale(frame.convert(canvas), (640, 400), canvas)
        comp = ah.Composer(pygame, reps)
        comp.begin(scr)
        comp.draw(canvas, (0, 0, 320, 200), (0, 0, 640, 400))
        return tuple(canvas.get_at((2 * (x0 + spot[0]), 2 * (y0 + spot[1]))))[:3]

    expect("EOB3: a picture in the 3D view - the original", shown(40, 20) != (255, 0, 0), True)
    expect("EOB3: one outside it (the panel) - replaced", shown(200, 110), (255, 0, 0))
    expect("EOB3: one across the view's edge - the original", shown(150, 20) != (255, 0, 0), True)
    reps.original_view = False
    expect("EOB3 Enhanced: the view's replaced", shown(40, 20), (255, 0, 0))
    # (review) EOB3's UI pictures drawn from (0, 0) - the play screen's backdrop, the menus - stay
    # replaced: only the view's own families (walls, decorations, monsters, items, spells) kept
    BACKDROP = res.find("Backdrop")
    k = reps.key(BACKDROP, 0)
    f = r3 / "eob3" / (k + ".png")
    f.parent.mkdir(parents=True, exist_ok=True)
    blue = pygame.Surface((1, 1))
    blue.fill((0, 0, 255))
    pygame.image.save(blue, str(f))
    reps2 = ah.Replacements(res, [r3 / "eob3", r3 / "common"])
    reps2.original_view = True
    scr = Screen(res)
    scr.palette = [(i, i, i) for i in range(256)]
    ah.track(scr, reps2)
    scr.draw_bitmap(BACKDROP, 0, 0, 0)
    canvas = pygame.Surface((640, 400))
    comp = ah.Composer(pygame, reps2)
    comp.begin(scr)
    comp.draw(canvas, (0, 0, 320, 200), (0, 0, 640, 400))
    expect(f"EOB3 Enhanced UI: the backdrop ({k}) from (0,0) still replaced (below the view, the panel)",
           (tuple(canvas.get_at((200, 330)))[:3], tuple(canvas.get_at((500, 100)))[:3]), ((0, 0, 255), (0, 0, 255)))

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
