"""tools/wall_templates.py: every door, button and decoration stands on its template where the game itself draws it; a
painting made on a template is cut to the piece the game loads. Needs opencv (a tool's own need): else skipped."""
from _env import SRC, DATA, OUT  # (paths: see _env.py)
import os
import shutil
import sys
from pathlib import Path
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path[:0] = [SRC, os.path.join(SRC, "tools")]
try:
    import cv2                                              # noqa: F401
except ImportError:
    print("skip: no opencv")
    sys.exit(0)
import numpy as np
from PIL import Image
import games
import wall_templates as wt

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


games.select("eob1")
from games import T
total = 0
for look, levels in wt.LOOKS.items():
    walls, things = wt.pieces(DATA, look)
    expect(f"{look}: six walls", sorted(walls), [1, 2, 3, 4, 5, 6])
    wrong = []
    for key, t in things.items():
        sh, (x, y), st = t["shape"], t["at"], t["stage"]
        lv, pal = st.level, st.gfx.palette
        if t["kind"] == "decoration":
            if t["size"] > 1:
                continue                                    # (seen further off only)
            seen = st.picture(0, t["wall"], bare=False) if t["size"] == 0 else st.picture(t["wall"], bare=False)
        else:
            seen = None
            shut = [st.picture(w, bare=False) for w in range(3, 30) if lv.vmp_map[w] == 3 and w - T.DOOR_SCALE_OFFS[w] == 0]
        pix = np.frombuffer(bytes(sh.pixels), np.uint8).reshape(sh.height, sh.width)
        rgb = wt.rgb_of(sh.pixels, sh.width, sh.height, pal)
        if t["flips"] == {1}:                               # (mirrored as the game shows it)
            pix, rgb, x = pix[:, ::-1], rgb[:, ::-1], 176 - x - sh.width
        y0, y1 = t.get("clip", (0, 120))

        def agrees(seen):
            same = n = 0
            for j in range(sh.height):
                for i in range(sh.width):
                    if pix[j, i] and 0 <= x + i < 176 and max(0, y0) <= y + j < min(120, y1):
                        n += 1
                        same += bool((seen[y + j, x + i] == rgb[j, i]).all())
            return same / max(1, n)
        how = max(agrees(v) for v in ([seen] if seen is not None else shut))
        total += 1
        if how < .85:
            wrong.append((key.split("/", 2)[2], round(how, 2)))
    expect(f"{look}: all of {len(things)} stand where the game draws them", wrong, [])
print("    ", total, "looked at")

# a painting, cut
o = Path(OUT) / "wall_templates"
shutil.rmtree(o, ignore_errors=True)
sys.argv = ["x", "make", "--out", str(o / "t"), "--looks", "BRICK"]
wt.main()
psd = Image.open(o / "t" / "BRICK" / "walls" / "set03_d1_front.psd")
expect("the layered file opens, with a place to paste", (psd.size, any("PASTE" in l[0] for l in psd.layers)), ((768, 576), True))
p = o / "BRICK"
p.mkdir()
Image.new("RGB", (768, 576), (200, 100, 50)).save(p / "set03_d1_front.png")
Image.new("RGB", (1056 * 2, 720 * 2), (10, 200, 50)).save(p / "BRICK1_sprite012.png")
a = Image.new("RGBA", (1056, 720), (0, 0, 0, 0))
a.paste((255, 0, 0, 255), (456, 230, 500, 260))
a.save(p / "BRICK1_sprite028.png")
Image.new("RGB", (500, 500)).save(p / "door0_size0.png")
sys.argv = ["x", "cut", str(p), "--out", str(o / "hires"), "--templates", str(o / "t")]
expect("the one of the wrong proportions is refused", wt.main(), 1)
w = Image.open(o / "hires" / "BRICK" / "set03_d1_front.png")
expect("a wall: the doorway cut out, the pillars kept", (w.size, w.getpixel((384, 300))[3], w.getpixel((40, 300))), ((768, 576), 0, (200, 100, 50, 255)))
d = Image.open(o / "hires" / "BRICK" / "decorations" / "BRICK1" / "sprite012.png")
expect("a decoration: its box, at the painting's own size", d.size, (40 * 12, 19 * 12))
d = Image.open(o / "hires" / "BRICK" / "decorations" / "BRICK1" / "sprite028.png")
expect("... its own see-through kept", (d.size, d.getpixel((0, 0))[3], d.getpixel((20, 20))), ((192, 96), 0, (255, 0, 0, 255)))
print("FAILS:", fails)
sys.exit(1 if fails else 0)
