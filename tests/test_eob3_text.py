"""(EOB3 step 111) EOB3's text in the common fonts in the enhanced views, as EOB1/2's: what it
prints in its 6x8 and 8x8 fonts is kept out of the picture and remembered as lines (where,
what, colour) - anything drawn over a line forgets it - and drawn by the composer in the common
font (ui/fonts/font6, font8). Party names centred and black; "HP" not drawn. Other fonts, and
the original graphics, as before."""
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
from aesop.res import ResFile
from aesop.bench import find_res
from aesop.screen import Screen

res = ResFile(find_res(DATA3))
F6, ORNATE = res.find("6x8 font"), res.find("Ornate font")


def fresh(runs=True):
    s = Screen(res)
    s.pixels[:] = bytes([7]) * len(s.pixels)
    if runs:
        s.text_runs = []
        s.run_fonts = {F6}
    s.text_window(1, (10, 10, 120, 40))
    s.text_style(1, F6)
    s.text_color(1, 15)
    s.text_xy(1, 10, 10)
    return s


lines = lambda s: [(r.text, r.x0, r.y, r.fg) for r in s.text_runs]

s = fresh()
s.print_text(1, "Hello")
expect("a 6x8 line: not drawn into the picture", s.pixels.count(7), len(s.pixels))
expect("... remembered: what, where, colour", lines(s), [("Hello", 10, 10, 15)])
s.fill_rect(60, 10, 70, 20, 3)
expect("a fill beside it: kept", len(s.text_runs), 1)
s.fill_rect(12, 12, 13, 13, 3)
expect("a fill over it: forgotten", s.text_runs, [])

s = fresh()
s.text_color(1, 10)
s.print_text(1, "Name")
s.text_color(1, 11)
s.text_xy(1, 11, 11)
s.print_text(1, "Name")
expect("a shadow printed under a line again (+1, +1): only the line kept", lines(s), [("Name", 11, 11, 11)])

s = fresh()
s.text_window(2, (10, 50, 120, 65))              # (two 8-high lines)
s.text_style(2, F6)
s.text_xy(2, 10, 50)
s.print_text(2, "one\ntwo\nthree")
got = sorted((r.text, r.y) for r in s.text_runs)
h = s.font_height(2)
expect("a window scrolled: its lines move up, the top one gone", got, sorted([("two", 50), ("three", 50 + h)]))

s = fresh()
icons = res.find("Icons")
s.draw_bitmap(icons, 1, 200, 100)
s.print_text(1, "Kept")
s.draw_bitmap(icons, 1, 100, 100)
expect("a picture drawn elsewhere: kept", len(s.text_runs), 1)
s.draw_bitmap(icons, 144, 8, 8)                  # (a picture covering it)
w, hh, px, mask = s.shape(icons, 144)
covered = any(mask[(y - 8) * w + (x - 8)] for y in range(10, 18) for x in range(10, 30)
              if 0 <= y - 8 < hh and 0 <= x - 8 < w)
expect("a picture drawn over it: forgotten", (covered, s.text_runs == []), (True, True))

s = fresh()
s.text_style(1, ORNATE)
s.print_text(1, "Old")
expect("the Ornate font: drawn as before, nothing remembered", (s.pixels.count(7) < len(s.pixels), s.text_runs), (True, []))
s = fresh(runs=False)
s.print_text(1, "Old")
expect("off (the original graphics): drawn as before", s.pixels.count(7) < len(s.pixels), True)

# a line printed in pieces (EOB3's quotes, its "..."): each piece follows on from the last as
# drawn in the common font - no gaps where the original letters were wider
from aesop import hires as H
pygame.init()
s = fresh()
s.print_text(1, "Restoring \"")
s.text_color(1, 14)
s.print_text(1, "Quick")
s.text_color(1, 15)
s.print_text(1, "\" Done.")
ttf = Path(pygame.__file__).parent / pygame.font.get_default_font()


class FakeReps:
    text_fonts = {F6: ttf}
    active = False


comp = H.Composer(pygame, FakeReps())
comp.begin(s)
spots = []
real_blit = pygame.Surface.blit
canvas = pygame.Surface((1280, 800))


class Spy:
    def __init__(self, c):
        self.c = c

    def blit(self, pic, at):
        spots.append((at[0], at[0] + pic.get_width()))
        return self.c.blit(pic, at)

    def __getattr__(self, n):
        return getattr(self.c, n)


comp.draw(Spy(canvas), (0, 0, 320, 200), (0, 0, 1280, 800))
expect("three pieces drawn", len(spots), 3)
expect("each piece starts where the one before it ended (no gaps)",
       [abs(spots[i + 1][0] - spots[i][1]) <= 2 for i in range(len(spots) - 1)], [True, True])

# (review) the 6x8 font sized as EOB1/2's FONT6: its own height (6) x scale x TTF_EM, not 8
import hires as EOB12
r6 = next(iter(s.text_runs))
expect("a 6x8 line's letters: 6 x scale x TTF_EM, as EOB1/2's", comp.text_px(r6, 4.0),
       round(s.font_height(1) * 4.0 * EOB12.TTF_EM))
expect("... the font's height is 6", s.font_height(1), 6)

# (review) the gambits page drawn over the character page: the lines under it not drawn
s = fresh()
s.text_window(3, (180, 40, 316, 60))
s.text_style(3, F6)
s.text_xy(3, 190, 50)
s.print_text(3, "STRENGTH")
s.text_xy(1, 10, 10)
s.print_text(1, "Outside")
comp.begin(s, hide=(178, 36, 317, 169))
spots.clear()
comp.draw(Spy(canvas), (0, 0, 320, 200), (0, 0, 1280, 800))
expect("lines under a hidden area (the gambits page) not drawn, others are", len(spots), 1)

# --- in play: the names in the common font, black; "HP" not drawn
import paths
from aesop import host
d = Path(OUT) / "eob3_text"
shutil.rmtree(d, ignore_errors=True)
fonts = d / "common" / "ui" / "fonts"
fonts.mkdir(parents=True)
ttf = Path(pygame.__file__).parent / pygame.font.get_default_font()     # (a stand-in for the common font)
shutil.copy(ttf, fonts / "font6.ttf")
shutil.copy(ttf, fonts / "font8.ttf")
(d / "eob3").mkdir()
paths.hires_dirs = lambda chosen=None, game_id="eob1": [d / game_id, d / "common"]
G = {}
orig = host.Host._pad_tick


def tick(self, ms):
    orig(self, ms)
    if self.frames == 120:
        scr = self.runtime.screen
        G["runs"] = sorted(r.text for r in (scr.text_runs or []) if r.text.strip())
        c, k = self.canvas, self.game_size[0] / 320
        if self.wide is not None:
            return
        band = [tuple(c.get_at((int(x * k), int(y * k))))[:3] for x in range(184, 247) for y in range(2, 10)]
        hp = [tuple(c.get_at((int(x * k), int(y * k))))[:3] for x in range(185, 197) for y in range(44, 51)]
        G["band"] = (any(sum(p) < 60 for p in band), any(min(p) > 200 for p in band))
        G["hp"] = any(min(p) > 200 for p in hp)


host.Host._pad_tick = tick
b = Path(OUT) / "eob3_text_play"
for layout in ("original", "wide"):
    shutil.rmtree(b, ignore_errors=True)
    G.clear()
    host.run(DATA3, input_script=[(125, ("close",))], window=(1280, 800), save_base=b, layout=layout, start="quick",
             graphics="enhanced", map_panel=False)
    expect(f"{layout}: the names and HP kept out of the picture, remembered",
           [t for t in G.get("runs", []) if t != "HP"][:4] and "HP" in G.get("runs", []), True)
    if layout == "original":
        expect("the first name: black letters, no white ones (EOB3's)", G.get("band"), (True, False))
        expect("'HP' not drawn", G.get("hp"), False)
host.Host._pad_tick = orig

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
