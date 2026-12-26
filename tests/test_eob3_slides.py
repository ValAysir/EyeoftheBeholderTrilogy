"""(EOB3 step 107) EOB1/2's smooth movement for EOB3: the view's pictures tagged by depth as
EOB3 draws them (aesop.slides3), the layers made from them, and the slides in the host."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
import os
import shutil
import struct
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
    print(("ok  " if ok else "FAIL") + " " + label, got if len(repr(got)) < 200 else repr(got)[:200],
          "" if ok else f"(wanted {want!r})"[:300])


if not DATA3:
    print("skip: EOB3_DATA not set")
    sys.exit(0)

from aesop import slides3
from aesop.res import ResFile
from aesop.code import CodeResource

# --- the tables, as EYE.RES's dungeon class has them
code = CodeResource(ResFile(Path(DATA3) / "EYE.RES"), "dungeon").code
expect("wall cells' x (table 66)", list(struct.unpack_from("<25h", code, 66)), list(slides3.WALL_X))
expect("wall cells' y (table 14)", list(struct.unpack_from("<25h", code, 14)), list(slides3.WALL_Y))
expect("wall cells' squares ahead (- table 374, facing north)", [-v for v in struct.unpack_from("25b", code, 374)],
       list(slides3.WALL_AHEAD))
order = list(struct.unpack_from("18b", code, 802))
expect("the objects' squares, visited in groups of 7 / 5 / 3 / 3",
       [sorted(order[0:7]), sorted(order[7:12]), sorted(order[12:15]), sorted(order[15:18])],
       [list(range(0, 7)), list(range(7, 12)), list(range(12, 15)), list(range(15, 18))])

# --- in play: level 5 (walls and a monster), a turn: the passes tagged, the layers make the view
from aesop import host

G = {}


def at_250(self):
    rec = slides3.Recorder(self)
    rec.install()
    G["rec"] = rec
    G["pose0"] = self._party()


def at_260(self):
    self._key("page up")


def at_280(self):
    rec = G["rec"]
    G["passes"] = dict(rec.passes)
    G["res"], G["screen"] = self.runtime.res, self.runtime.screen


HOOKS = {250: at_250, 260: at_260, 280: at_280}
orig = host.Host._pad_tick


def tick(self, ms):
    orig(self, ms)
    hook = HOOKS.pop(self.frames, None)
    if hook:
        hook(self)


host.Host._pad_tick = tick
b = Path(OUT) / "eob3_slides"
shutil.rmtree(b, ignore_errors=True)
host.run(DATA3, input_script=[(290, ("close",))], window=(640, 400), save_base=b, layout="original", start="quick",
         start_level=5)
host.Host._pad_tick = orig

passes = G.get("passes", {})
p0 = G["pose0"]
turned = (p0[0], p0[1], p0[2], (p0[3] + 1) % 4)
expect("a pass for the pose turned to", turned in passes, True)
ops, shown, _pal = passes[turned]
tags = {t for t, _ in ops}
print("     layers drawn:", sorted(map(str, tags)), len(ops), "pictures")
expect("the backdrop and walls at depths tagged", {"back", 3, 2, 1} <= tags, True)
expect("every picture in a layer", tags <= set(slides3.LAYERS), True)
res, scr = G["res"], G["screen"]
view = bytearray(slides3.layer_index(res, scr, ops, "back")[0])
for d in (3, 2, 1, 0):
    px, mask = slides3.layer_index(res, scr, ops, d)
    for i, m in enumerate(mask):
        if m:
            view[i] = px[i]
diff = sum(1 for a, c in zip(view, shown) if a != c)
expect("the layers laid over each other (back, 3, 2, 1, 0) make the view as shown", diff, 0)
for pose, (o, s, _p) in passes.items():
    v = bytearray(slides3.layer_index(res, scr, o, "back")[0])
    for d in (3, 2, 1, 0):
        px, mask = slides3.layer_index(res, scr, o, d)
        for i, m in enumerate(mask):
            if m:
                v[i] = px[i]
    expect(f"... and for {pose}", sum(1 for a, c in zip(v, s) if a != c), 0)

# --- the slides in the host: a turn right and back left, Movement Smooth (and Instant: none)
def run_moves(smooth, layout="original", graphics=None, window=(640, 400)):
    F = {"slid": [], "kinds": []}
    real = host.Host._slide_draw

    def slide_draw(self, view):
        got = real(self, view)
        if got:
            F["slid"].append(self.frames)
            F["kinds"].append(self.slides.anim[0] if self.slides.anim else None)
        return got

    def watch(self, ms):
        orig(self, ms)
        if self.frames == 255:
            F["pose0"] = self._party()
            self._key("page up")                   # (a turn right)
        if self.frames == 290:
            F["pose1"] = self._party()
            self._key("home")                      # (and back: a turn left)
        if self.frames == 325:
            F["pose2"] = self._party()
            F["anim"] = self.slides.anim

    host.Host._pad_tick = watch
    host.Host._slide_draw = slide_draw
    shutil.rmtree(b, ignore_errors=True)
    host.run(DATA3, input_script=[(330, ("close",))], window=window, save_base=b, layout=layout, start="quick",
             start_level=5, graphics=graphics, smooth=smooth)
    host.Host._pad_tick = orig
    host.Host._slide_draw = real
    return F


for smooth, layout, graphics, window in ((True, "original", None, (640, 400)), (False, "original", None, (640, 400)),
                                         (True, "wide", "enhanced", (1280, 800))):
    F = run_moves(smooth, layout, graphics, window)
    tag = f"{'Smooth' if smooth else 'Instant'}, {layout}{', ' + graphics if graphics else ''}"
    print(f"     {tag}: slide frames {F['slid']}")
    p0, p1, p2 = F["pose0"], F["pose1"], F["pose2"]
    expect(f"{tag}: turned right and back", (p1[3] == (p0[3] + 1) % 4, p2 == p0), (True, True))
    first = [f for f in F["slid"] if f < 290]
    second = [f for f in F["slid"] if f >= 290]
    if smooth:
        expect(f"{tag}: each turn slides for a few frames, then stops",
               (2 <= len(first) <= 8, 2 <= len(second) <= 8, F["anim"]), (True, True, None))
        expect(f"{tag}: ... the turns' kinds", sorted(set(F["kinds"])), ["turn_left", "turn_right"])
    else:
        expect(f"{tag}: no slides", F["slid"], [])

# --- (review) EOB3's own depth rectangles: its front walls' places (the tall wall sets)
import transitions
expect("EOB3's front walls at 3, 2, 1 squares ahead", [slides3.FRONT3[d] for d in (3, 2, 1)],
       [(64, 27, 112, 64), (48, 20, 128, 80), (24, 8, 152, 104)])
expect("... EOB1/2's left as they were", transitions.FRONT[3], (64, 24, 112, 64))
import inspect
expect("transitions.draw takes the rectangles", "front" in inspect.signature(transitions.draw).parameters, True)

# --- (review) no flash of the new view before a slide; its layers made before its clock; the chat box
#     on every frame (EOB3 presents mid-script, in "show")
import paths
from PIL import Image
tmp = Path(OUT) / "eob3_slides_hires"
shutil.rmtree(tmp, ignore_errors=True)
(tmp / "ui" / "playfield").mkdir(parents=True)
Image.new("RGB", (868, 204), (255, 0, 255)).save(tmp / "ui" / "playfield" / "Chat_box.png")
real_dirs = paths.hires_dirs
paths.hires_dirs = lambda chosen=None, game_id="eob1": [tmp]
R = {"presents": [], "built_in_draw": 0}
real_present, real_sd, real_layers = host.Host.present, host.Host._slide_draw, slides3.Slides._layers
in_draw = [False]


def present(self):
    in_draw[0] = False
    R["slid"] = False
    real_present(self)
    sl = getattr(self, "slides", None)
    w, h = self.canvas.get_size()
    box = self.chat is not None and self._chat_view_clear(mid_script=bool(sl and sl.rec.in_show))
    mag = sum(1 for y in range(h // 2, h, 9) for x in range(0, w // 2, 9)
              if (lambda c: c[0] > 200 and c[1] < 60 and c[2] > 200)(tuple(self.canvas.get_at((x, y)))))
    R["presents"].append((self.frames, sl.pose if sl else None, R["slid"], box, mag))


def slide_draw(self, view):
    in_draw[0] = True
    got = real_sd(self, view)
    in_draw[0] = False
    R["slid"] = R["slid"] or got
    return got


def layers_spy(self, passed, size):
    if in_draw[0] and (id(passed[0]), size, self.host.hires is not None) not in self._prepared:
        R["built_in_draw"] += 1
    return real_layers(self, passed, size)


def watch(self, ms):
    orig(self, ms)
    if self.frames == 250:
        who = {p.box: p.name for p in __import__("aesop.party3", fromlist=["x"]).party(self.runtime)}[0]
        self._on_print((0, 177, 319, 199), f'\n{who} says, "Steady now."')
    if self.frames == 255:
        R["pose0"] = self._party()
        self._key("page up")


host.Host.present, host.Host._slide_draw, slides3.Slides._layers = present, slide_draw, layers_spy
host.Host._pad_tick = watch
shutil.rmtree(b, ignore_errors=True)
host.run(DATA3, input_script=[(300, ("close",))], window=(640, 400), save_base=b, layout="original", start="quick",
         start_level=5, graphics="enhanced", smooth=True)
host.Host.present, host.Host._slide_draw, slides3.Slides._layers = real_present, real_sd, real_layers
host.Host._pad_tick = orig
paths.hires_dirs = real_dirs
p0 = R["pose0"]
new_pose = (p0[0], p0[1], p0[2], (p0[3] + 1) % 4)
after = [p for p in R["presents"] if p[1] == new_pose]
expect("the first frame shown at the new pose is the slide's (no flash of the new view first)",
       after[0][2] if after else None, True)
expect("the layers made before the slide's clock starts (none while drawing it)", R["built_in_draw"], 0)
missing = [p[0] for p in R["presents"] if p[3] and p[4] == 0]
expect("the chat box on every frame it's up, the slide's and EOB3's mid-script ones too", missing, [])

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
