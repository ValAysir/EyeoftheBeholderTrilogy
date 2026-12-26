"""(EOB3 step 110) EOB3's party boxes, arrow pad and camp sign in the user's common pieces
(hires/common/ui: hud/box, playfield/arrows, playfield/camp_button) in the Enhanced views, as
EOB1/2's are - through the replacements (aesop.hires)."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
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
    print(("ok  " if ok else "FAIL") + " " + label, got, "" if ok else f"(wanted {want!r})")


if not DATA3:
    print("skip: EOB3_DATA not set")
    sys.exit(0)

import pygame
pygame.init()
pygame.display.set_mode((64, 64))
from aesop import hires
from aesop.res import ResFile
from aesop.bench import find_res

MAGENTA, GREEN, BLUE = (255, 0, 255), (0, 255, 0), (0, 0, 255)
d = Path(OUT) / "eob3_common_ui"
shutil.rmtree(d, ignore_errors=True)
for rel, colour, size in (("ui/hud/box.png", MAGENTA, (384, 300)), ("ui/playfield/arrows.png", GREEN, (390, 210)),
                          ("ui/playfield/camp_button.png", BLUE, (190, 141))):
    f = d / "common" / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    s = pygame.Surface(size)
    s.fill(colour)
    pygame.image.save(s, str(f))

res = ResFile(find_res(DATA3))
box, backdrop = res.find("Character display"), res.find("Backdrop")
reps = hires.Replacements(res, [d / "eob3", d / "common"])
expect("a party box (Character display 0): the common box", reps.path(box, 0) == d / "common" / "ui/hud/box.png", True)
expect("... the box's other pictures: not", reps.has(box, 9), False)
expect("the backdrop: replaced (its arrows and CAMP)", reps.has(backdrop, 0), True)
pic = reps.picture(pygame, backdrop, 0, (640, 400))
at = lambda x, y: tuple(pic.get_at((x * 2, y * 2)))


def near(c):
    """The test colour a pixel is (the pictures are smooth-scaled: a step or two off), else c."""
    for want in (MAGENTA, GREEN, BLUE):
        if all(abs(a - b) <= 6 for a, b in zip(c[:3], want)):
            return want
    return tuple(c[:3])
expect("... see-through elsewhere (the view, the compass)", (at(80, 60)[3], at(50, 150)[3]), (0, 0))
expect("... the arrows at the pad (117, 125)-(177, 160)", (near(at(118, 126)), near(at(147, 142)), near(at(176, 159))),
       (GREEN, GREEN, GREEN))
expect("... CAMP at (289, 178)-(319, 199)", (near(at(290, 179)), near(at(318, 198))), (BLUE, BLUE))
expect("... just outside them: see-through", (at(116, 142)[3], at(147, 162)[3], at(288, 188)[3]), (0, 0, 0))

# an EOB3 redraw of its own still wins
own = d / "eob3" / (reps.key(box, 0) + ".png")
own.parent.mkdir(parents=True, exist_ok=True)
s = pygame.Surface((65, 51))
s.fill((10, 20, 30))
pygame.image.save(s, str(own))
reps2 = hires.Replacements(res, [d / "eob3", d / "common"])
expect("an EOB3 redraw of the box wins over the common one", reps2.path(box, 0), own)
own.unlink()

# --- in play, Enhanced, both layouts: the pieces on screen
import paths
from aesop import host
paths.hires_dirs = lambda chosen=None, game_id="eob1": [d / game_id, d / "common"]
G = {}


def grab(self):
    c = self.canvas
    w, h = c.get_size()
    cols = {}
    for y in range(0, h, 4):
        for x in range(0, w, 4):
            col = near(tuple(c.get_at((x, y))))
            if col in (MAGENTA, GREEN, BLUE):
                cols[col] = cols.get(col, 0) + 1
    G[self.wide is not None] = cols


orig = host.Host._pad_tick


def tick(self, ms):
    orig(self, ms)
    if self.frames == 120:
        grab(self)
        if self.wide is None:      # (review) a portrait spot showing the backdrop / the box, not a face
            import eob3_pad
            scr = self.runtime.screen
            x0, y0, x1, y1 = eob3_pad.PORTRAITS[0]
            at0 = ((y0 + y1) // 2) * 320 + (x0 + x1) // 2
            names = {sid: self.hires.reps.res.name(st[0]) for sid, st in scr.stamps.items()}
            got = []
            for name in ("Backdrop", "Character display"):
                sid = next((i for i, n in names.items() if n == name), None)
                if sid is None:
                    got.append((name, "no stamp"))
                    continue
                keep = scr.owner[at0]
                scr.owner[at0] = sid
                self._chat_faces(force=True)
                scr.owner[at0] = keep
                face, sharp = self._faces.get(0, (None, False))
                got.append((name, sharp, face.get_size() if face else None))
            G["faces"] = got


host.Host._pad_tick = tick
b = Path(OUT) / "eob3_common_ui_play"
for layout in ("original", "wide"):
    shutil.rmtree(b, ignore_errors=True)
    host.run(DATA3, input_script=[(125, ("close",))], window=(1280, 800), save_base=b, layout=layout, start="quick",
             graphics="enhanced", map_panel=False)
    cols = G.get(layout == "wide", {})
    expect(f"{layout}: the boxes, the arrows and CAMP in the common pieces",
           (cols.get(MAGENTA, 0) > 100, cols.get(GREEN, 0) > 50, cols.get(BLUE, 0) > 10), (True, True, True))
host.Host._pad_tick = orig
w, h = eob3_pad_size = (31, 32)
expect("(review) a chat face over the backdrop / the box: the pixels shown, not the common pieces",
       G.get("faces"), [("Backdrop", True, (w, h)), ("Character display", True, (w, h))])

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
