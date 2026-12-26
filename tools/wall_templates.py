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

"""
wall_templates.py - (a tool, our addition) templates to paint EOB1's walls, doors and wall decorations on, and the
cutting of what's painted to the game's own shapes and places.

    python tools/wall_templates.py make [--out DIR] [--looks BRICK,BLUE] [--walls DIR]
    python tools/wall_templates.py cut PAINTED [PAINTED ...] --out hires/eob1/walls [--templates DIR]

make (needs opencv, and EOB_DATA or the game's own folder setting) writes, for each look, only the pictures that
wall_variants.py starts from: every wall set's d1_front, each door and button's size 0, each decoration's biggest front
view. For each: a layered .psd to paint in, the same guide as a .png, and in masks/ the shape kept.

  walls        the canvas is the picture itself: 768x576, 6 times the original
  the others   the canvas is the whole 3D view, 1056x720, with the wall one square ahead where the game shows it

cut takes a painting made on such a canvas (any size of the same proportions; png or webp; named as its template, e.g.
BRICK1_sprite012.png) and saves the piece the game wants. A wall gets the template's shape always. A door or decoration
keeps its own see-through parts if it has any, else gets the original's shape.
"""
from __future__ import annotations

import argparse
import json
import os
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import numpy as np
from PIL import Image

K = 6                                      # canvas pixels to one of the original's
VIEW = (176, 120)
WALL_AT, WALL = (24, 8), (128, 96)         # the front wall one square ahead, in the view
LOOKS = {"BRICK": (1, 2, 3), "BLUE": (4, 5, 6), "DROW": (7, 8, 9), "GREEN": (10, 11), "XANATHA": (12,)}
SEE = (255, 0, 200)
WIRE, DIM, BOX, SHAPE, GROUND = (90, 255, 140), (44, 110, 70), (0, 210, 255), (255, 225, 60), (14, 18, 16)


# --- PSD (layers): enough of the format for a paint program to open ----------------------------------------

def packed(plane: np.ndarray) -> tuple:
    """A channel's rows in PackBits: (their lengths, the bytes)."""
    lens, out = [], bytearray()
    for row in plane:
        n, at = len(row), len(out)
        cut = np.flatnonzero(np.diff(row)) + 1
        if len(cut) > n // 3:                              # (a photograph: as it is)
            b = row.tobytes()
            for i in range(0, n, 128):
                out += bytes([len(b[i:i + 128]) - 1]) + b[i:i + 128]
        else:
            for a, z in zip([0, *cut.tolist()], [*cut.tolist(), n]):
                v = int(row[a])
                while z - a > 0:
                    k = min(z - a, 128)
                    out += bytes([257 - k, v]) if k > 1 else bytes([0, v])
                    a += k
        lens.append(len(out) - at)
    return struct.pack(f">{len(lens)}H", *lens), bytes(out)



def write_psd(path: Path, size, layers, merged) -> None:
    """`layers`: [(name, RGBA array or None (empty), opacity 0-255, visible)], bottom first."""
    w, h = size
    recs, datas = b"", b""
    for name, im, opacity, visible in layers:
        x0 = y0 = x1 = y1 = 0
        if im is not None and im[..., 3].any():
            ys, xs = np.where(im[..., 3].any(1))[0], np.where(im[..., 3].any(0))[0]
            y0, y1, x0, x1 = int(ys[0]), int(ys[-1]) + 1, int(xs[0]), int(xs[-1]) + 1
        n = (x1 - x0) * (y1 - y0)
        recs += struct.pack(">4iH", y0, x0, y1, x1, 4)
        for cid, c in ((-1, 3), (0, 0), (1, 1), (2, 2)):
            body = b"\0\0" if not n else b"\0\1" + b"".join(packed(im[y0:y1, x0:x1, c]))
            recs += struct.pack(">hI", cid, len(body))
            datas += body
        nm = name.encode("ascii", "replace")[:255]
        pascal = bytes([len(nm)]) + nm
        pascal += b"\0" * (-len(pascal) % 4)
        extra = struct.pack(">II", 0, 0) + pascal
        recs += b"8BIMnorm" + bytes([opacity, 0, 0 if visible else 2, 0]) + struct.pack(">I", len(extra)) + extra
    info = struct.pack(">h", len(layers)) + recs + datas
    info += b"\0" * (-len(info) % 4)
    section = struct.pack(">I", len(info)) + info + struct.pack(">I", 0)
    out = b"8BPS" + struct.pack(">H6xHIIHH", 1, 3, h, w, 8, 3) + struct.pack(">II", 0, 0)
    planes = [packed(merged[..., c]) for c in range(3)]
    out += struct.pack(">I", len(section)) + section + b"\0\1" + b"".join(p[0] for p in planes) + b"".join(p[1] for p in planes)
    path.write_bytes(out)


# --- drawing -------------------------------------------------------------------------------------------------

def big(a, how=Image.NEAREST):
    return np.asarray(Image.fromarray(a).resize((a.shape[1] * K, a.shape[0] * K), how))


def smooth_shape(alpha: np.ndarray, tidy: bool = False) -> np.ndarray:
    """The original's see-through shape at 6x: its stair-steps turned into lines (0-255, soft edge). `tidy` (walls):
    specks and hairlines - a few dark pixels at a border that happen to be colour 0 - count as wall."""
    import cv2
    m = (alpha > 0).astype(np.uint8)
    if tidy:
        n, lab, st, _c = cv2.connectedComponentsWithStats(1 - m, connectivity=4)
        for i in range(1, n):
            if min(st[i][2], st[i][3]) <= 2 or st[i][4] < 24:
                m[lab == i] = 1
    pad = 4
    b = np.pad(m, pad, mode="edge")
    f = 4                                                # (worked out finer, then averaged: a soft edge)
    g = cv2.resize(b * 255, None, fx=K * f, fy=K * f, interpolation=cv2.INTER_NEAREST)
    out = np.zeros_like(g)
    cs, _h = cv2.findContours(g, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    polys = [cv2.approxPolyDP(c, (1.6 if tidy else .75) * K * f, True) for c in cs if cv2.contourArea(c) > 0]
    polys = [p for p in polys if len(p) >= 3]
    if polys:
        cv2.fillPoly(out, polys, 255)                    # (even-odd: holes stay holes)
    p = pad * K * f
    out = out[p:-p, p:-p]
    return cv2.resize(out, (m.shape[1] * K, m.shape[0] * K), interpolation=cv2.INTER_AREA)


def wires(rgb: np.ndarray, colour, mask=None) -> np.ndarray:
    """A picture's joints and edges as lines (RGBA, 6x)."""
    import cv2
    L = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)[..., 0].astype(np.float32)
    up = cv2.resize(L, None, fx=K, fy=K, interpolation=cv2.INTER_CUBIC)
    s = cv2.GaussianBlur(up, (0, 0), K * .75)
    dark = cv2.GaussianBlur(up, (0, 0), K * 3.2) - s       # the joints: darker than what's round them
    xx, yy, xy = (cv2.Sobel(s, cv2.CV_32F, *o, ksize=5) for o in ((2, 0), (0, 2), (1, 1)))
    ridge = (xx + yy) / 2 + np.sqrt(((xx - yy) / 2) ** 2 + xy ** 2)     # how much of a valley, across it
    lim = np.percentile(ridge, 93)
    seed = (ridge > lim) & (dark > 5)
    weak = ((ridge > lim * .45) & (dark > 1.5)).astype(np.uint8)
    n, lab, st, _c = cv2.connectedComponentsWithStats(weak, connectivity=8)
    keep = np.zeros(n, bool)
    keep[np.unique(lab[seed])] = True
    keep[0] = False
    for i in range(1, n):
        if max(st[i][2], st[i][3]) < 7 * K:                # (a grain of the stone, not a joint)
            keep[i] = False
    line = pruned(thin(keep[lab].astype(np.uint8)))
    line = cv2.dilate(line, np.ones((2, 2), np.uint8))
    a = cv2.GaussianBlur(line * 255, (0, 0), .6)
    if mask is not None:
        a = np.minimum(a, mask)
    return np.dstack([np.full(a.shape, c, np.uint8) for c in colour] + [np.clip(a.astype(int) * 3 // 2, 0, 255).astype(np.uint8)])


def thin(m: np.ndarray) -> np.ndarray:
    """Zhang-Suen thinning."""
    m = np.pad(m, 1)
    while True:
        gone = 0
        for step in (0, 1):
            p = [m[:-2, 1:-1], m[:-2, 2:], m[1:-1, 2:], m[2:, 2:], m[2:, 1:-1], m[2:, :-2], m[1:-1, :-2], m[:-2, :-2]]
            B = sum(x.astype(int) for x in p)
            A = sum(((p[i] == 0) & (p[(i + 1) % 8] == 1)).astype(int) for i in range(8))
            c1, c2 = (p[0] * p[2] * p[4], p[2] * p[4] * p[6]) if step == 0 else (p[0] * p[2] * p[6], p[0] * p[4] * p[6])
            off = (m[1:-1, 1:-1] == 1) & (B >= 2) & (B <= 6) & (A == 1) & (c1 == 0) & (c2 == 0)
            gone += int(off.sum())
            m[1:-1, 1:-1][off] = 0
        if not gone:
            return m[1:-1, 1:-1]


def pruned(line: np.ndarray) -> np.ndarray:
    """Without the short twigs a rough stone's joints grow, and the crumbs."""
    import cv2
    near = np.ones((3, 3), np.float32)
    near[1, 1] = 0
    count = lambda m: cv2.filter2D(m.astype(np.float32), -1, near, borderType=cv2.BORDER_CONSTANT) * m
    H, W = line.shape
    for _ in range(2):
        knots = cv2.dilate(((count(line) >= 3)).astype(np.uint8), np.ones((3, 3), np.uint8)) & line
        ends = (count(line) == 1)
        n, lab, st, _c = cv2.connectedComponentsWithStats(line & (1 - knots), connectivity=8)
        touch = cv2.dilate(knots, np.ones((3, 3), np.uint8))
        loose, joined = set(np.unique(lab[ends])), set(np.unique(lab[touch > 0]))
        for i in range(1, n):
            x, y, w, h, size = st[i]
            rim = x <= 1 or y <= 1 or x + w >= W - 1 or y + h >= H - 1
            if i in loose and i in joined and size < 5 * K and not rim:
                line = np.where(lab == i, 0, line).astype(np.uint8)
        line = thin(line)
    n, lab, st, _c = cv2.connectedComponentsWithStats(line, connectivity=8)
    small = [i for i in range(1, n) if max(st[i][2], st[i][3]) < 8 * K]
    return np.where(np.isin(lab, small), 0, line).astype(np.uint8)


def flat(alpha: np.ndarray, colour, strength=255) -> np.ndarray:
    a = (alpha.astype(int) * strength // 255).astype(np.uint8)
    return np.dstack([np.full(a.shape, c, np.uint8) for c in colour] + [a])


def outline(mask: np.ndarray, colour, width=2) -> np.ndarray:
    import cv2
    m = (np.pad(mask, width) > 127).astype(np.uint8)
    e = (cv2.dilate(m, np.ones((3, 3), np.uint8), iterations=width) - m)[width:-width, width:-width]
    return flat(e * 255, colour)


def stack(size, layers) -> np.ndarray:
    im = Image.new("RGBA", size, GROUND + (255,))
    for a in layers:
        if a is not None:
            im.alpha_composite(Image.fromarray(a))
    return np.asarray(im)


def notes(size, lines) -> np.ndarray:
    from PIL import ImageDraw, ImageFont
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    font = ImageFont.load_default(20)
    y = size[1] - 8 - 26 * len(lines)
    for t in lines:
        d.text((10, y), t, fill=(255, 255, 255, 255), font=font, stroke_width=3, stroke_fill=(0, 0, 0, 255))
        y += 26
    return np.asarray(im)


# --- make ------------------------------------------------------------------------------------------------------

def rgb_of(pixels, w, h, palette) -> np.ndarray:
    return np.array(palette, np.uint8)[np.frombuffer(bytes(pixels), np.uint8)].reshape(h, w, 3)


class Stage:
    """The game's own 3D view of one wall, one square ahead, in a hall of nothing."""

    def __init__(self, data_dir, number):
        from assets import load_level
        from game import Game, Player
        from scene import SceneBuilder
        self.level = lv = load_level(data_dir, number)
        self.game = Game(lv, Player(10, 10, 0), data_dir=data_dir, load_graphics=True)
        self.gfx = self.game.gfx
        self.used = {v for row in lv.faces for cell in row for v in cell}
        lv.faces = [[(0, 0, 0, 0)] * 32 for _ in range(32)]
        self.scene = SceneBuilder(lv, self.gfx)

    def picture(self, wall: int, here: int = 0, bare: bool = True) -> np.ndarray:
        """`bare`: without its decoration or door."""
        f = self.level.faces
        f[9][10], f[10][10] = (wall,) * 4, (here,) * 4
        out = self.scene.render(10, 10, 0, 0 if bare else 0xFF)
        f[9][10] = f[10][10] = (0, 0, 0, 0)
        return rgb_of(out, *VIEW, self.gfx.palette)


def pieces(data_dir, look):
    """What there is to paint: walls {set: (pixels, alpha)}, and the placed things."""
    from games import T
    from scene import VMP_OFFSETS, WALL_SET_SIZE, BACKDROP
    walls, things, stages = {}, {}, []
    for number in LOOKS[look]:
        st = Stage(data_dir, number)
        stages.append(st)
        g, lv = st.gfx, st.level
        if not walls:
            for s in range(1, 7):
                base = (s - 1) * WALL_SET_SIZE + VMP_OFFSETS[7] + BACKDROP
                pix, alpha = st.scene.piece_picture(base, 16, 12, 16)
                walls[s] = (rgb_of(pix, 128, 96, g.palette), np.frombuffer(alpha, np.uint8).reshape(96, 128))
        for w in sorted(range(256), key=lambda w: w not in st.used):      # (those the level has, first: the same picture
            #                                                                 may stand elsewhere on one it hasn't)
            link, part = g.wall_decoration[w], 0
            while link > 0:
                d = g.decorations[link - 1]
                have = [k for k in (1, 0, 2, 3) if d.shapes[k] >= 0 and g.deco_shapes.get(d.shapes[k])]
                area = lambda k: g.deco_shapes[d.shapes[k]].width * g.deco_shapes[d.shapes[k]].height
                sizes = [max(have, key=area)] if have else []
                if d.flags & 4 and 1 in have:              # (floor and ceiling: a square ahead, and the party's own)
                    sizes = [k for k in have if k < 2]
                for size in sizes:
                    sh = g.deco_shapes[d.shapes[size]]
                    t = things.get(sh.key)
                    if t is None or (w in st.used and not t["used"]):
                        t = things[sh.key] = dict(shape=sh, at=(d.xs[size], d.ys[size]), size=size, wall=w,
                                                  under=w if lv.vmp_map[w] else 0, stage=st, flips=set(), levels=set(),
                                                  others=set(), used=w in st.used, kind="decoration")
                    if w == t["wall"]:
                        t["flips"].add(d.flags & 1)
                    if w in st.used and (d.xs[size], d.ys[size]) != t["at"]:
                        t["others"].add((d.xs[size], d.ys[size]))
                    t["levels"].add(number)
                link, part = d.next, part + 1
        frame = next((w for w in range(1, 256) if lv.vmp_map[w] == 3), 0)
        for slot, sh in g.door_shapes.items():
            if slot % 3 or sh is None:
                continue
            second = slot == 3
            x, dist = 88 - sh.width // 2, 2
            if 4 <= number <= 6:
                x, y = 88 - sh.width, T.DOOR_Y7[dist] - sh.height
            elif 7 <= number <= 9:
                y = T.DOOR_Y3[dist]                         # (the second: a door of its own, a strip under the lintel)
            elif 10 <= number <= 11:
                y = T.DOOR_Y5[dist] if second else T.DOOR_Y4[dist]
            else:
                y = (T.DOOR_Y6 if number == 12 else T.DOOR_Y1)[dist] - sh.height
            clip = (T.DOOR_FRAME_Y1[dist + T.DOOR_FRAME_INDEX1[number - 1]], T.DOOR_FRAME_Y2[dist + T.DOOR_FRAME_INDEX2[number - 1]])
            t = things.setdefault(sh.key, dict(shape=sh, at=(x, y), size=1, wall=3, under=frame, stage=st, flips={0, 1} if 4 <= number <= 6 else {0},
                                               levels=set(), kind="door", clip=clip))
            t["levels"].add(number)
        for slot, (sh, x, y) in g.door_switches.items():
            if slot % 3 or sh is None or not (x or y):
                continue
            t = things.setdefault(sh.key, dict(shape=sh, at=(x, y), size=1, wall=3, under=frame, stage=st, flips={0}, levels=set(), kind="button"))
            t["levels"].add(number)
    def even(at, turned=False):                              # (as the game draws them; a mirrored one from its other side)
        return at if not T.EVEN_COLUMNS or not at[0] & 1 else (at[0] + (1 if turned else -1), at[1])
    for t in things.values():
        t["at"] = even(t["at"], t["flips"] == {1})
        t["others"] = {even(a) for a in t.get("others", ())} - {t["at"]}
    return walls, {k: t for k, t in things.items() if any(t["shape"].pixels)}


def find(folder: Path | None, stem: str):
    if folder is not None:
        for ext in (".webp", ".png", ".jpg"):
            if (folder / (stem + ext)).is_file():
                return folder / (stem + ext)
    return None


def make(args) -> None:
    import games
    games.select("eob1")
    data = os.environ.get("EOB_DATA")
    if not data:
        import settings
        data = settings.data_dir_for(settings.load(), "eob1")
    out = args.out
    index = {}
    for look in [v for v in args.looks.upper().split(",") if v]:
        walls, things = pieces(data, look)
        yours = args.walls / look if args.walls else None
        for sub in ("walls", "doors", "decorations", "masks"):
            (out / look / sub).mkdir(parents=True, exist_ok=True)
        size = (WALL[0] * K, WALL[1] * K)
        wired = {}
        for s, (rgb, alpha) in walls.items():
            stem = f"set{s:02d}_d1_front"
            mask = smooth_shape(alpha, tidy=True)
            see = 255 - mask
            line = wired[s] = wires(rgb, WIRE, mask)
            edge = outline(see, SHAPE) if see.any() else None
            orig = np.dstack([big(rgb), mask])
            layers = [("ORIGINAL (hidden)", orig, 255, False), ("GROUND", flat(np.full(mask.shape, 255, np.uint8), GROUND), 255, True),
                      ("--- PASTE YOUR ART ABOVE THIS ---", None, 255, True),
                      ("SEE-THROUGH: nothing here is shown", flat(see, SEE), 255, True),
                      ("LINES", stack_clear(size, [line, edge]), 255, True)]
            guide = stack(size, [flat(see, SEE), line, edge])
            write_psd(out / look / "walls" / f"{stem}.psd", size, layers, guide)
            Image.fromarray(guide).convert("RGB").save(out / look / "walls" / f"{stem}.png")
            Image.fromarray(mask).save(out / look / "masks" / f"{stem}.png")
            index[f"{look}/{stem}"] = {"file": f"{look}/{stem}", "canvas": "wall"}
        # how the two plain walls run on, each into the other
        run = np.concatenate([stack(size, [wired[s]]) for s in (1, 2, 1)], 1)
        Image.fromarray(run).convert("RGB").resize((1536, 384), Image.LANCZOS).save(out / look / "walls" / "joins_set01_set02_set01.png")
        vsize = (VIEW[0] * K, VIEW[1] * K)
        sheet = []
        for key, t in sorted(things.items()):
            sh, (x, y), st = t["shape"], t["at"], t["stage"]
            pal = st.gfx.palette
            pix = np.frombuffer(bytes(sh.pixels), np.uint8).reshape(sh.height, sh.width)
            rgb = rgb_of(sh.pixels, sh.width, sh.height, pal)
            stem = Path(key).name if t["kind"] != "decoration" else f"{key.split('/')[-2]}_{Path(key).name}"
            small = smooth_shape((pix > 0).astype(np.uint8))
            mask = np.zeros((vsize[1], vsize[0]), np.uint8)
            X0, Y0, X1, Y1 = (v * K for v in (x, y, x + sh.width, y + sh.height))
            cx0, cy0, cx1, cy1 = max(X0, 0), max(Y0, 0), min(X1, vsize[0]), min(Y1, vsize[1])
            mask[cy0:cy1, cx0:cx1] = small[cy0 - Y0:cy1 - Y0, cx0 - X0:cx1 - X0]
            under = st.picture(t["under"])
            context = under.copy()
            context[max(y, 0):y + sh.height, max(x, 0):x + sh.width][pix[max(-y, 0):, max(-x, 0):][:VIEW[1] - max(y, 0), :VIEW[0] - max(x, 0)] > 0] = \
                rgb[max(-y, 0):, max(-x, 0):][:VIEW[1] - max(y, 0), :VIEW[0] - max(x, 0)][pix[max(-y, 0):, max(-x, 0):][:VIEW[1] - max(y, 0), :VIEW[0] - max(x, 0)] > 0]
            box = np.zeros_like(mask)
            box[cy0:cy1, cx0:cx1] = 255
            dim = flat(255 - box, (0, 0, 0), 120)
            wall_lines = wires(under, DIM)
            inner = wires(context, WIRE, mask)
            shade = flat(np.minimum(box, 255 - mask), SEE, 110)
            frame = outline(box, BOX)
            says = [f"{stem}   {sh.width * K} x {sh.height * K} at {X0}, {Y0}   level{'s' if len(t['levels']) > 1 else ''} {', '.join(map(str, sorted(t['levels'])))}"]
            if t["flips"] == {0, 1}:
                says.append("LEFT HALF ONLY: the game draws it again, mirrored, for the right half")
            elif t["flips"] == {1}:
                says.append("THE GAME MIRRORS THIS ONE: paint it as here, it shows flipped")
            if t["size"] != 1:
                says.append({0: "FLOOR OR CEILING of the party's own square (may be left out: made from the one a square ahead)", 2: "seen two squares off (its biggest view)",
                             3: "seen three squares off (its biggest view)"}[t["size"]])
            if t.get("others"):
                says.append("also used at " + ", ".join(f"{a * K}, {b * K}" for a, b in sorted(t["others"])))
            if (pix > 0).sum() < 12:
                says.append("only a speck: it can be left as it is")
            clip = None
            if "clip" in t and (t["clip"][0] > 0 or t["clip"][1] < VIEW[1]):
                says.append(f"shown only from y {t['clip'][0] * K} to {t['clip'][1] * K} (the white lines)")
                c = np.zeros_like(mask)
                for yy in t["clip"]:
                    c[max(yy * K - 1, 0):yy * K + 1, cx0:cx1] = 255
                clip = flat(c, (255, 255, 255))
            art = None
            path = find(yours, f"set{st.level.vmp_map[t['under']]:02d}_d1_front") if t["under"] else None
            if path is not None:
                art = Image.new("RGBA", vsize, (0, 0, 0, 0))
                art.paste(Image.open(path).convert("RGBA").resize(size, Image.LANCZOS), (WALL_AT[0] * K, WALL_AT[1] * K))
                art = np.asarray(art)
            text = notes(vsize, says)
            full = np.full(mask.shape, 255, np.uint8)
            lines = stack_clear(vsize, [wall_lines])
            layers = [("ORIGINAL (hidden)", np.dstack([big(context), full]), 255, False), ("GROUND", flat(full, GROUND), 255, True)]
            if art is not None:
                layers.append(("YOUR WALL", art, 255, True))
            layers += [("WALL LINES", lines, 255, True), ("--- PASTE YOUR ART ABOVE THIS ---", None, 255, True),
                       ("OUTSIDE THE BOX: cut off", dim, 255, True), ("SEE-THROUGH in the original", shade, 255, True),
                       ("SHAPE AND BOX", stack_clear(vsize, [inner, outline(mask, SHAPE, 1), frame, clip]), 255, True), ("NOTES", text, 255, True)]
            guide = stack(vsize, [wall_lines, dim, shade, inner, outline(mask, SHAPE, 1), frame, clip, text])
            folder = out / look / ("decorations" if t["kind"] == "decoration" else "doors")
            write_psd(folder / f"{stem}.psd", vsize, layers, guide)
            Image.fromarray(guide).convert("RGB").save(folder / f"{stem}.png")
            Image.fromarray(mask).save(out / look / "masks" / f"{stem}.png")
            index[f"{look}/{stem}"] = {"file": key.split("/", 1)[1], "canvas": "view", "box": [x, y, sh.width, sh.height]}
            sheet.append((guide, np.dstack([big(context), full]), stem))
        contact(sheet, out / look / "all_placements.png")
        print(f"{look}: {len(walls)} walls, {len(things)} doors, buttons and decorations")
    old = out / "templates.json"
    if old.is_file():
        index = {**json.loads(old.read_text()), **index}
    old.write_text(json.dumps(index, indent=1))


def stack_clear(size, layers) -> np.ndarray:
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    for a in layers:
        if a is not None:
            im.alpha_composite(Image.fromarray(a))
    return np.asarray(im)


def contact(sheet, path: Path) -> None:
    """Every placed thing on one page: the original in its place, by name."""
    from PIL import ImageDraw, ImageFont
    w, h, n = 264, 180, 6
    im = Image.new("RGB", (n * (w + 8) + 8, ((len(sheet) + n - 1) // n) * (h + 30) + 8), (40, 44, 42))
    d = ImageDraw.Draw(im)
    for i, (_guide, orig, stem) in enumerate(sheet):
        x, y = 8 + i % n * (w + 8), 8 + i // n * (h + 30)
        im.paste(Image.fromarray(orig).convert("RGB").resize((w, h), Image.LANCZOS), (x, y))
        d.text((x + 2, y + h + 3), stem, fill=(255, 255, 255), font=ImageFont.load_default(15))
    im.save(path)


# --- cut -------------------------------------------------------------------------------------------------------

def cut(args) -> int:
    index = json.loads((args.templates / "templates.json").read_text())
    failed = 0
    files = [f for p in args.painted for f in (sorted(p.rglob("*")) if p.is_dir() else [p]) if f.suffix.lower() in (".png", ".webp")]
    for f in files:
        # the look: a folder named after it on the way, or --look
        names = [f"{look}/{f.stem}" for look in LOOKS if (args.look or "").upper() == look or look in [p.name.upper() for p in f.resolve().parents]]
        names = [n for n in names if n in index] or [n for n in index if n.split("/")[1] == f.stem]
        if len(names) != 1:
            print(f"{f.name}: " + ("no such template" if not names else "which look? (--look " + "/".join(n.split("/")[0] for n in names) + ")"))
            failed += 1
            continue
        t = index[names[0]]
        im = np.asarray(Image.open(f).convert("RGBA")).copy()
        cw, ch = WALL if t["canvas"] == "wall" else VIEW
        k = im.shape[1] / cw
        if abs(im.shape[0] / ch - k) > .01 * k:
            print(f"{f.name}: {im.shape[1]}x{im.shape[0]} isn't the template's proportions ({cw * K}x{ch * K}): not cut")
            failed += 1
            continue
        mask = np.asarray(Image.open(args.templates / names[0].split("/")[0] / "masks" / f"{f.stem}.png").resize((im.shape[1], im.shape[0]), Image.LANCZOS))
        if t["canvas"] == "view":
            x, y, w, h = t["box"]
            x0, y0, x1, y1 = (int(round(v * k)) for v in (x, y, x + w, y + h))
            piece = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
            sx0, sy0, sx1, sy1 = max(x0, 0), max(y0, 0), min(x1, im.shape[1]), min(y1, im.shape[0])
            part = im[sy0:sy1, sx0:sx1]
            if (part[..., 3] > 250).all():
                part[..., 3] = mask[sy0:sy1, sx0:sx1]
            piece[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0] = part
            im = piece
        else:
            im[..., 3] = (im[..., 3].astype(int) * mask // 255).astype(np.uint8)
        dest = args.out / (t["file"] + ".png")
        dest.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(im).save(dest)
        print(f"{f.name} -> {dest}  {im.shape[1]}x{im.shape[0]}")
    return failed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="what", required=True)
    m = sub.add_parser("make")
    m.add_argument("--out", type=Path, default=ROOT.parent / "Assets" / "wall_templates")
    m.add_argument("--looks", default=",".join(LOOKS))
    m.add_argument("--walls", type=Path, help="your own walls (LOOK/setNN_d1_front.*), put behind the decorations' templates")
    c = sub.add_parser("cut")
    c.add_argument("painted", type=Path, nargs="+")
    c.add_argument("--out", type=Path, required=True)
    c.add_argument("--look")
    c.add_argument("--templates", type=Path, default=ROOT.parent / "Assets" / "wall_templates")
    args = ap.parse_args()
    return cut(args) if args.what == "cut" else make(args) or 0


if __name__ == "__main__":
    sys.exit(main())
