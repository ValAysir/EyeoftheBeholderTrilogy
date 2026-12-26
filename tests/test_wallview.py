"""(our addition) Redrawn walls made from their front pictures (wallview.py):
the original's own look is untouched; with only fronts in the hi-res folder
every wall, switch and door further off or side-on comes from them; walls
meet at corners in height and light; a switch keeps its place on its bricks;
the ladders' shafts, door frames and NAME_own pictures."""
from _env import SRC, DATA, OUT, STUBS
import sys
sys.path.insert(0, SRC)
import os
import shutil
from PIL import Image, ImageDraw
import drawlist, hires, wallview as W
from assets import load_level, load_level_graphics
from hires_pillow import PillowBackend
from scene import SceneBuilder, VIEW_W, VIEW_H

fails = 0


def check(name, ok, extra=""):
    global fails
    if not ok:
        fails += 1
    print("ok  " if ok else "FAIL", name, extra)


B, S = PillowBackend(), 4
pack_dir = os.path.join(OUT, "wallview_pack")
shutil.rmtree(pack_dir, ignore_errors=True)


def put(name, size, colour, draw=None):
    im = Image.new("RGBA", size, colour)
    if draw:
        draw(ImageDraw.Draw(im), *size)
    p = os.path.join(pack_dir, name + ".png")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    im.save(p)


WHITE, RED = (200, 200, 200, 255), (255, 0, 0, 255)
put("walls/BRICK/set01_d1_front", (512, 384), WHITE)
put("walls/BRICK/set02_d1_front", (512, 384), WHITE)
put("walls/BRICK/set05_d1_front", (512, 384), WHITE)
put("walls/BRICK/set03_d1_front", (512, 384), WHITE,
    lambda d, w, h: d.rectangle((w // 4, 0, w * 3 // 4 - 1, h), fill=(0, 0, 0, 0)))
put("walls/BRICK/decorations/BRICK1/sprite024", (32, 28), RED)     # the round button
put("walls/BRICK/decorations/BRICK1/sprite168", (128, 128), RED)   # half a drain
put("walls/BRICK/doors/door0_size0", (320, 288), RED)
pack = hires.Pack([pack_dir])
scenes = {}


def view(level, x, y, f, pack=pack, scale=S):
    if level not in scenes:
        lv = load_level(DATA, level)
        g = load_level_graphics(DATA, lv.info)
        scenes[level] = SceneBuilder(lv, g), g
    s, g = scenes[level]
    rec = drawlist.begin(bytearray(64000), s)
    pix = s.render(x, y, f)
    drawlist.end()
    c = hires.Compositor(B, pack, scale)
    return c.compose(rec.ops, pix, g.palette, (VIEW_W, VIEW_H)), c, rec.ops, pix, g.palette


# 1. with nothing redrawn the view is the original's
bad = 0
for lv, squares in ((1, ((1, 4), (17, 15), (16, 24), (22, 15))), (2, ((20, 14), (2, 3), (25, 19), (19, 24)))):
    for x, y in squares:
        for f in range(4):
            pic, _c, _o, pix, pal = view(lv, x, y, f, hires.Pack(), 1)
            bad += B.rgb_bytes(pic) != b"".join(bytes(pal[p][:3]) for p in pix)
check("nothing redrawn: the original's view", bad == 0, bad)

# 2. walls meet: heights and light run on from one piece to the next
check("fronts are where the original's are", W.front_rect(0, 1) == (24, 8, 128, 96)
      and W.front_rect(0, 2) == (48, 20, 80, 60) and W.front_rect(0, 3) == (64, 28, 48, 36))
for side in (-1, 1):
    ends = []
    for plane in range(4):
        pic, x, y = W.make(B, Image.new("RGBA", (512, 384), WHITE),
                           ("side", "k", side, 1, plane, (0.0, 0.0, 1.0, 1.0), False, None), 6)
        a, b = (0, pic.width - 1) if side < 0 else (pic.width - 1, 0)       # near, far
        cols = []
        for cx in (a, b):
            rows = [r for r in range(pic.height) if pic.getpixel((cx, r))[3] > 127]
            cols.append((y + rows[0], y + rows[-1], pic.getpixel((cx, (rows[0] + rows[-1]) // 2))[0]))
        ends.append(cols)
    gaps = [(abs(ends[i][1][k] - ends[i + 1][0][k])) for i in range(3) for k in range(3)]
    check(f"side {side}: no step from piece to piece", max(gaps) <= 6, gaps)
    lights = [v[2] for e in ends for v in e]
    check(f"side {side}: darker and darker, to nothing", all(p >= q - 1 for p, q in zip(lights, lights[1:]))
          and lights[-1] < 12, lights)


# 3. a switch is on the same spot of its wall, near and further off
spots = []
for (x, y, f), plane in (((16, 24, 1), 1), ((15, 24, 1), 2)):
    _p, _c, ops, _x, _pal = view(1, x, y, f)
    v = [o[7][1] for o in ops if o[0] == "image" and o[7] and o[7][0] == "wall" and o[7][1][1].endswith("sprite024")]
    rect = v[0][4] if v else None
    if rect is None:                                    # (the near one is drawn as it is)
        o = [o for o in ops if o[0] == "image" and o[1] and str(o[1][0]).endswith("sprite024")][0]
        rect = (o[3], o[4], o[2][0], o[2][1])
    fx, fy, fw, fh = W.front_rect(0, plane)
    spots.append(((rect[0] - fx) / fw, (rect[1] - fy) / fh, rect[2] / fw, rect[3] / fh))
check("the round button keeps its place and size", all(abs(a - b) < 1e-6 for a, b in zip(*spots)), spots)

# 4. a drain made of a half and its mirror image: both, from the side
_p, c, ops, _x, _pal = view(1, 17, 16, 2)
v = [o[7][1] for o in ops if o[0] == "image" and o[7] and o[7][0] == "wall" and o[7][1][1].endswith("sprite168")]
check("the whole drain from the side", len(v) == 2 and {a[6] for a in v} == {False, True}
      and abs(min(a[5][0] for a in v) + max(a[5][2] for a in v) - 1) < 0.02, [(a[5], a[6]) for a in v])

# 5. everything further off comes from the fronts
used = set(c.used)
check("made from the fronts", "walls/BRICK/set01_d1_front" in used, sorted(used))
_p, c, ops, _x, _pal = view(2, 20, 14, 0)
pic = _p
check("a door further off, from its size 0", "walls/BRICK/doors/door0_size0" in c.used
      or not any("door0" in str(o[1]) for o in ops if o[0] == "image"), sorted(c.used))
cuts = [o[7][1][3] for o in ops if o[0] == "image" and o[7] and o[7][0] == "wall" and o[7][1][1].endswith("set03_d1_front")]
check("its frame keeps the original's opening", bool(cuts) and cuts[0][0] == (0.0, 0.25, 0.75, 1.0)
      and all(abs(a - b) < 1e-6 for a, b in zip(cuts[0][1], (0, 0.2, 0.8, 1))), cuts[:1])

# 6. the ladder's shaft from the side: a step in the wall, not a flat picture of it
flat = W.make(B, Image.new("RGBA", (512, 384), WHITE), ("side", "k", -1, 1, 1, (0.0, 0.0, 1.0, 1.0), False, None), 6)
deep = W.make(B, Image.new("RGBA", (512, 384), WHITE),
              ("side", "k", -1, 1, 1, (0.0, 0.0, 1.0, 1.0), False, W.RECESSES["BRICK", 4]), 6)


def foot(p, x):
    return max(r for r in range(p.height) if p.getpixel((x, r))[3] > 127)


mid = round(((88 - 2 / 3 / (1 / 96 + 0.5 * (1 / 60 - 1 / 96))) - 24) * 6)       # (halfway along)
check("a hollow open below ends higher up", foot(deep[0], mid) < foot(flat[0], mid) - 12
      and foot(deep[0], 5) == foot(flat[0], 5), (foot(deep[0], mid), foot(flat[0], mid)))

# 6b. pits: further off from the one a square ahead (sprite 114, not the bigger 113); in the
# party's own square its far edge, or a picture of its own
put("walls/BRICK/decorations/BRICK2/sprite114", (192, 96), (0, 255, 255, 255))
p3 = hires.Pack([pack_dir])
view(2, 20, 14, 0)
s2, g2 = scenes[2]
pit, plain = 27, s2.level.faces[14][20]
faces = s2.level.faces
keep = [row[:] for row in faces]


def pit_at(d, pack):
    for i in range(4):
        faces[14 - i][20] = (0,) * 4
    faces[14 - d][20] = (pit,) * 4
    pic, c, _o, _x, _p = view(2, 20, 14, 0, pack)
    px = pic.convert("RGB")
    pts = [(i, j) for j in range(px.height) for i in range(px.width)
           if (lambda q: q[1] > 60 and q[0] < 20 and abs(q[1] - q[2]) < 5)(px.getpixel((i, j)))]
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    return ((min(xs), min(ys), max(xs) + 1, max(ys) + 1) if pts else None), c.used


KEY = "walls/BRICK/decorations/BRICK2/sprite114"
near, mid2, far = (pit_at(d, p3) for d in (1, 2, 3))
check("a pit at every distance, from sprite 114", all(KEY in u for _b, u in (near, mid2, far)))
here, used = pit_at(0, p3)
check("in the party's own square: at the view's foot", KEY in used and here is not None and here[3] >= VIEW_H * S - 1
      and here[1] >= 104 * S - 1 and here[2] - here[0] > near[0][2] - near[0][0], (here, near[0]))
put("walls/BRICK/decorations/BRICK2/sprite113", (288, 64), (0, 255, 255, 255))
_b, used = pit_at(0, hires.Pack([pack_dir]))
check("... its own picture first", KEY not in used and KEY.replace("114", "113") in used)
faces[:] = keep

# 7. a smaller picture of one's own
put("walls/BRICK/set01_d2_front", (320, 256), (0, 255, 0, 255))
put("walls/BRICK/set02_d2_front_own", (320, 256), (0, 0, 255, 255))
p2 = hires.Pack([pack_dir])
used = set()
for f in range(4):
    for x, y in ((17, 15), (17, 17), (15, 24), (20, 10)):
        used |= view(1, x, y, f, p2)[1].used
check("an ordinary smaller picture gives way to the front", "walls/BRICK/set01_d2_front" not in used)
check("one named _own is used", "walls/BRICK/set02_d2_front" in used
      or "walls/BRICK/set02_d2_front_own" in used, sorted(used))

print("fails:", fails)
sys.exit(1 if fails else 0)
