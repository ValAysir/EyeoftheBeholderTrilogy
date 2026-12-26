"""(EOB3 step E3-8b, task 3) aesop.wide.WideView: EOB3's frame composed into the wide layout
at the window's size (the pieces where widescreen.py puts them, the whole frame centred,
the message history, the left column kept while the inventory's open, pictures from the
hi-res folders), and quick enough for the Deck."""
import os
import sys
import tempfile
import time
from pathlib import Path
from _env import SRC  # (paths: see _env.py)
sys.path.insert(0, SRC)
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame
import widescreen as W
from aesop.wide import WideView

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL") + " " + label, got, "" if ok else f"(wanted {want!r})")


pygame.init()
pygame.display.set_mode((1280, 800))
SIZE = (1280, 800)
PAL = [(0, 0, 0), (250, 10, 10), (10, 250, 10), (10, 10, 250)] + [(i, i, i) for i in range(4, 256)]


def frame_with(spots):
    f = pygame.Surface((320, 200), depth=8)
    f.set_palette(PAL)
    f.fill(0)
    for (x, y), c in spots.items():
        f.fill(c, (x - 2, y - 2, 5, 5))
    return f


def at(canvas, pt, k=2 / 3, crop=0):
    return tuple(canvas.get_at((int(pt[0] * k), int((pt[1] - crop) * k))))[:3]


def centre(r):
    return r[0] + r[2] // 2, r[1] + r[3] // 2


box1 = centre(W.SRC_BOX[1])
f = frame_with({(88, 60): 1, box1: 2})
wv = WideView(pygame, SIZE, "16:10", "sharp", [])
canvas = pygame.Surface(SIZE)
wv.compose(canvas, f, W.State3(), [])
expect("view pixel lands in VIEW", at(canvas, centre(W.VIEW)), PAL[1])
expect("box 1 lands in BOXES[1]", at(canvas, centre(W.BOXES[1])), PAL[2])

f2 = frame_with({(1, 1): 3})
wv.compose(canvas, f2, W.State3(whole=True), [])
x, y, w, h = W.fit((0, 0, 320, 200), (0, 0, 1920, 1200))
expect("whole: the frame's corner at the fitted rect's", at(canvas, (x + 9, y + 9)), PAL[3])

wv.compose(canvas, f, W.State3(), [])
plain = canvas.copy()
wv.compose(canvas, f, W.State3(), ["Hello there"])
mx, my, mw, mh = W.MESSAGE_BOX
k = 2 / 3
diff = any(canvas.get_at((int(xx * k), int(yy * k))) != plain.get_at((int(xx * k), int(yy * k)))
           for xx in range(mx, mx + mw, 3) for yy in range(my, my + mh, 3))
expect("text drawn in the message box", diff, True)

b0 = centre(W.SRC_BOX[0])
wv.compose(canvas, frame_with({b0: 1}), W.State3(), [])
wv.compose(canvas, frame_with({b0: 2}), W.State3(inventory=True), [])
expect("inventory open: box 0 as last seen", at(canvas, centre(W.BOXES[0])), PAL[1])

wv9 = WideView(pygame, (1280, 720), "16:9", "sharp", [])
c9 = pygame.Surface((1280, 720))
wv9.compose(c9, f, W.State3(), [])
expect("16:9: the view pixel 60 rows up", at(c9, centre(W.VIEW), crop=60), PAL[1])
wv9.compose(c9, frame_with({(2, 2): 3, (317, 197): 2}), W.State3(whole=True), [])
x9, y9, w9_, h9 = W.fit((0, 0, 320, 200), (0, 0, 1920, 1080))
kk = 1280 / 1920
expect("16:9 whole: the frame's corners on the canvas",
       (tuple(c9.get_at((int((x9 + 12) * kk), int((y9 + 12) * kk))))[:3],
        tuple(c9.get_at((int((x9 + w9_ - 15) * kk), int((y9 + h9 - 15) * kk))))[:3]), (PAL[3], PAL[2]))
expect("mapping: (88, 60) onto the window and back, 16:10 and 16:9",
       (wv.to_game(wv.to_screen((88, 60), W.State3()), W.State3()),
        wv9.to_game(wv9.to_screen((88, 60), W.State3()), W.State3())),
       ((88, 60), (88, 60)))
expect("to_screen: a game rect onto the window", wv.to_screen((88, 60), W.State3()),
       (round(W.to_screen_in((88, 60), W.pieces3(W.State3()))[0] * k), round(W.to_screen_in((88, 60), W.pieces3(W.State3()))[1] * k)))

with tempfile.TemporaryDirectory() as d:
    (Path(d) / "ui" / "layout").mkdir(parents=True)
    pic = pygame.Surface((64, 40))
    pic.fill((200, 100, 50))
    pygame.image.save(pic, str(Path(d) / "ui" / "layout" / "background.png"))
    wvp = WideView(pygame, SIZE, "16:10", "smooth", [Path(d)])
    wvp.compose(canvas, f, W.State3(), [])
    expect("background picture used", tuple(canvas.get_at((5, 5)))[:3], (200, 100, 50))

t0 = time.perf_counter()
for i in range(30):
    wv.compose(canvas, f, W.State3(), ["a message", "and another one"])
ms = (time.perf_counter() - t0) * 1000 / 30
expect(f"compose under 8 ms ({ms:.2f})", ms < 8, True)
# (16 Dec) The launcher's Scaling smooth: the original look smoothed; with the enhanced view the
# View choice decides (Enhanced sharp, Enh. smooth smooth), as EOB1/2's
class _Reps:
    def __init__(self, smooth):
        self.smooth, self.active = smooth, True


class _Comp:
    def __init__(self, smooth):
        self.reps = _Reps(smooth)

    def draw(self, *a):
        pass


def colours(view_kind):
    f = frame_with({})
    for x in range(0, 176, 2):                     # (a fine pattern: smoothing makes in-between colours)
        f.fill(1 if (x // 2) % 2 else 2, (x, 0, 2, 120))
    v = WideView(pygame, SIZE, "16:10", "smooth", [])
    v.hires = _Comp(view_kind == "enhanced_smooth") if view_kind else None
    c = pygame.Surface(SIZE)
    v.compose(c, f, W.State3(), [])
    vx, vy, vw, vh = v._dst(W.VIEW)
    return {tuple(c.get_at((x, vy + vh // 2)))[:3] for x in range(vx + 10, vx + vw - 10)}


expect("Scaling smooth, the original look: smoothed (in-between colours)", len(colours(None)) > 2, True)
expect("... Enhanced: sharp (only the two colours)", colours("enhanced") <= {PAL[1], PAL[2]}, True)
expect("... Enh. smooth: smoothed", len(colours("enhanced_smooth")) > 2, True)
# (step 108 review) the slides scale as the still view does: one rule (Host._view_smooth)
from aesop import host as H


class _Stub:
    pass


def view_smooth(wide_smooth, reps_smooth, wide=True):
    st = _Stub()
    st.hires = _Comp(reps_smooth) if reps_smooth is not None else None
    st.wide = WideView(pygame, SIZE, "16:10", "smooth" if wide_smooth else "sharp", []) if wide else None
    st.mode_size = SIZE if wide else (640, 400)
    return H.Host._view_smooth(st)


expect("the view's smoothing: original look, wide, Scaling smooth / sharp; classic layout",
       (view_smooth(True, None), view_smooth(False, None), view_smooth(True, None, wide=False)), (True, False, False))
expect("... Enhanced sharp, Enh. smooth smooth (whatever the Scaling)",
       (view_smooth(True, False), view_smooth(False, True)), (False, True))
from aesop import slides3
got = {}
real_layers = slides3.layers
slides3.layers = lambda pg, res, scr, passed, size, reps=None, smooth=False: [got.setdefault("smooth", smooth)][:0]
sl = slides3.Slides.__new__(slides3.Slides)
sl._prepared = {}
st = _Stub()
st.hires, st.pg, st.runtime = None, pygame, _Stub()
st.runtime.res = st.runtime.screen = None
st._view_smooth = lambda: True
sl.host = st
sl._layers(([], b"", []), (10, 10))
slides3.layers = real_layers
expect("the slides' layers made with the view's smoothing", got.get("smooth"), True)

# (step 108 review) the redrawn pictures themselves always smooth-scaled (as EOB1/2's): plain Enhanced
# shrinks a 6x picture without dropping its pixels
from aesop import hires as AH
with tempfile.TemporaryDirectory() as d:
    pic = pygame.Surface((60, 60))
    for x in range(60):
        pygame.draw.line(pic, (255, 255, 255) if x % 2 else (0, 0, 0), (x, 0), (x, 59))
    pygame.image.save(pic, str(Path(d) / "x.png"))
    reps = AH.Replacements.__new__(AH.Replacements)
    reps.smooth, reps._scaled, reps._loaded = False, {}, {}
    reps.path = lambda num, index: Path(d) / "x.png"
    small = reps.picture(pygame, 1, 0, (40, 40))
    greys = {tuple(small.get_at((x, 20)))[:3] for x in range(40)}
    expect("plain Enhanced: a redrawn picture shrunk smoothly (greys between, not just black and white)",
           bool(greys - {(0, 0, 0), (255, 255, 255)}), True)
print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
