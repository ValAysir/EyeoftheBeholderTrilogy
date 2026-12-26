#!/usr/bin/env python3
# Eye of the Beholder clone in Python - tools (our addition)
"""
wall_variants.py - make the smaller and side views of walls, wall
decorations and doors from the biggest, front-on ones.

NOT NEEDED FOR PLAYING any more: the game makes these views itself from the
front pictures (wallview.py) and leaves the ones this tool writes alone.
Still here to get a starting picture for one you want to paint yourself:
save that with _own after its name (set04_d1_side_own.png).

Folder mode (a wall look's hi-res folder):

    python tools/wall_variants.py hires/eob1/walls/BRICK

  * walls:        every setNN_d1_front.png -> its d0_side, d1_side,
                  d2_front, d2_side_inner/outer, d3_front, d3_side_inner/outer
  * decorations:  decorations/<FILE>/spriteNNN.png - for each decoration,
                  its biggest front view -> its distant and side views
  * doors:        doors/doorN_size0.png -> size1, size2 (and the buttons)

  By default only missing pictures are made; existing ones are kept.
      --overwrite       replace what's there
      --out DIR         write everything to DIR instead (same layout; DIR's
                        own files are replaced)
      --parts walls,decorations,doors   choose what to make
      --dry-run         say what would be written
      --sheet FILE      a preview: the originals (top) over the new (bottom)
      -v                list every picture

File mode (one wall set, as before):

    python tools/wall_variants.py hires/eob1/walls/BRICK/set01_d1_front.png
      --set NAME / --name NAME / --only d1_side,d2_front

How it works
------------
The original pictures of the same look are the "template" (default:
<EOB>/Assets/eob_walls/walls/<LOOK>, found from this file's place or the
input's; --template to point elsewhere). Nothing from them is copied; they
give the shapes, positions and shading.

Walls: each original piece's outline (straight top and bottom edges) is
read, and the texture is mapped into it - fronts resized, sides in
perspective (screen height taken as 1/depth, the planes' depths from the
original front walls).

Decorations: doors_decorations.json gives each sprite's place in the
176x120 view. The front view is put on the wall where the original has it,
and each other view is drawn from that wall seen from where the game shows
it - so a decoration on a side wall is in perspective and in the same spot
as the original's. Floor and ceiling holes (and anything not on a wall)
are fitted box to box instead. A sprite that is some decoration's biggest
view is never replaced.

Doors and their buttons: the big picture is fitted into each smaller
original's opaque box.

Shading: the tool makes each picture from the template's own big picture
too, and compares that with the template's real one, channel by channel
(brightness and contrast, near and far end on side walls). That change is
applied to yours, so distant pictures darken and shift colour like the
original's. Decorations are shaded by kind of view, all of a
file's decorations measured together (one small picture is too freely
drawn to go by).
      --shade 0.0-1.0+  strength (default 1.0); --no-shade for none
      --no-flip         run side walls' texture the other way

Output sizes are the originals' times your picture's scale (a 768x576
front over a 128x96 original is 6x), so everything fits 1:1 in hires.py.

Needs Pillow and numpy (pip install pillow numpy).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

SS = 3  # supersampling: smooth edges and less shimmer in the distance

# Which depth planes each picture spans (near, far). Plane 1 is the near
# front wall, 2 and 3 the distant ones; 0 and 4 are extrapolated.
SIDES = {
    "d0_side": (0, 1),
    "d1_side": (1, 2),
    "d2_side_inner": (2, 3),
    "d2_side_outer": (2, 3),
    "d3_side_inner": (3, 4),
    "d3_side_outer": (3, 4),
}
FRONTS = ("d2_front", "d3_front")
ALL = ("d0_side", "d1_side", "d2_front", "d2_side_inner", "d2_side_outer",
       "d3_front", "d3_side_inner", "d3_side_outer")


# --------------------------------------------------------------- pictures

def load_rgba(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGBA")).astype(np.float32)


def save_rgba(arr: np.ndarray, path: Path) -> None:
    Image.fromarray(np.clip(arr + 0.5, 0, 255).astype(np.uint8), "RGBA").save(path)


def resized(tex: np.ndarray, w: int, h: int) -> np.ndarray:
    """High-quality resize of a float RGBA array (premultiplied for alpha)."""
    w, h = max(1, int(w)), max(1, int(h))
    if (w, h) == (tex.shape[1], tex.shape[0]):
        return tex
    chans = [Image.fromarray(tex[..., c], "F").resize((w, h), Image.LANCZOS)
             for c in range(tex.shape[2])]
    return np.stack([np.asarray(c) for c in chans], -1)


def bilinear(tex: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Sample tex at u,v in 0..1 (u across, v down), clamped at the edges."""
    h, w = tex.shape[:2]
    x = np.clip(u * w - 0.5, 0, w - 1.0001)
    y = np.clip(v * h - 0.5, 0, h - 1.0001)
    x0, y0 = x.astype(np.int32), y.astype(np.int32)
    x1, y1 = np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]
    return (tex[y0, x0] * (1 - fx) * (1 - fy) + tex[y0, x1] * fx * (1 - fy)
            + tex[y1, x0] * (1 - fx) * fy + tex[y1, x1] * fx * fy)


def downsample(arr: np.ndarray, f: int) -> np.ndarray:
    h, w = arr.shape[0] // f, arr.shape[1] // f
    return arr[:h * f, :w * f].reshape(h, f, w, f, -1).mean((1, 3))


# --------------------------------------------------------------- geometry

class Outline:
    """The shape of one template picture: straight top and bottom edges."""

    def __init__(self, rgba: np.ndarray):
        mask = rgba[..., 3] > 0
        self.h, self.w = mask.shape
        rows = np.arange(self.h)
        cols = mask.any(0)
        if not cols.any():
            raise ValueError("template picture is empty")
        top = np.where(mask, rows[:, None], self.h).min(0).astype(float)
        bot = np.where(mask, rows[:, None] + 1, 0).max(0).astype(float)
        xs = np.arange(self.w) + 0.5
        self.x0, self.x1 = np.where(cols)[0][[0, -1]]
        self.top = self._fit(xs[cols], top[cols], 0)
        self.bot = self._fit(xs[cols], bot[cols], self.h)
        self.box = (self.x0, top[cols].min(), self.x1 + 1, bot[cols].max())

    @staticmethod
    def _fit(xs, ys, clamp):
        """A straight line through the edge, ignoring columns cut off by the
        top or bottom of the picture."""
        ok = ys != clamp
        if ok.sum() >= 2 and np.ptp(xs[ok]) > 0:
            xs, ys = xs[ok], ys[ok]
        if len(xs) < 2 or np.ptp(xs) == 0:
            return np.array([0.0, float(np.mean(ys))])
        return np.polyfit(xs, ys, 1)

    def height_at(self, x):
        return np.polyval(self.bot, x) - np.polyval(self.top, x)


def plane_heights(outlines: dict) -> list:
    """Screen height of a wall at each depth plane 0..4 (template pixels)."""
    H = [None] * 5
    H[1] = outlines["d1_front"].box[3] - outlines["d1_front"].box[1]
    if "d2_front" in outlines:
        b = outlines["d2_front"].box
        H[2] = b[3] - b[1]
    elif "d1_side" in outlines:
        H[2] = float(outlines["d1_side"].height_at(outlines["d1_side"].w - 0.5))
    if "d3_front" in outlines:
        b = outlines["d3_front"].box
        H[3] = b[3] - b[1]
    elif "d2_side_inner" in outlines:
        o = outlines["d2_side_inner"]
        H[3] = float(o.height_at(o.w - 0.5))
    # missing planes: carry on the spacing of 1/height (it grows each step)
    inv = [None if h is None else 1.0 / h for h in H]
    if inv[2] is None:
        inv[2] = inv[1] * 1.6
    if inv[3] is None:
        inv[3] = inv[2] + (inv[2] - inv[1]) * 1.6
    ratio = (inv[3] - inv[2]) / (inv[2] - inv[1])
    inv[0] = inv[1] - (inv[2] - inv[1]) / ratio
    if "d3_side_inner" in outlines:
        o = outlines["d3_side_inner"]
        inv[4] = 1.0 / float(o.height_at(o.w - 0.5))
    else:
        inv[4] = inv[3] + (inv[3] - inv[2]) * ratio
    return [1.0 / i for i in inv]


def project(tex: np.ndarray, kind: str, outline: Outline, planes, scale: float,
            flip: bool, ss: int = SS):
    """Project tex into outline's shape at `scale`. Returns (rgba, u map)
    at output size; u is the depth position 0 (near) .. 1 (far), or None."""
    ow, oh = int(round(outline.w * scale)), int(round(outline.h * scale))
    k = scale * ss
    W, H = ow * ss, oh * ss
    xs = (np.arange(W) + 0.5) / k  # template pixel coordinates
    ys = (np.arange(H) + 0.5) / k

    if kind in SIDES:
        n, f = SIDES[kind]
        top = np.polyval(outline.top, xs)
        h = np.maximum(np.polyval(outline.bot, xs) - top, 1e-3)
        u = (1.0 / h - 1.0 / planes[n]) / (1.0 / planes[f] - 1.0 / planes[n])
        u = np.clip(u, 0, 1)
        v = (ys[:, None] - top[None, :]) / h[None, :]
        inside = ((v >= 0) & (v <= 1)
                  & (xs[None, :] >= outline.x0) & (xs[None, :] <= outline.x1 + 1))
        # prefilter: a texture about as tall as the near end needs
        need = max(8, int(h.max() * k))
        th = min(tex.shape[0], need)
        t = resized(tex, tex.shape[1] * th / tex.shape[0], th)
        tu = 1 - u if flip else u
        out = bilinear(t, np.broadcast_to(tu[None, :], v.shape), np.clip(v, 0, 1))
        depth = np.broadcast_to(u[None, :], v.shape)
    else:  # front: the whole texture, resized into the opaque box
        x0, y0, x1, y1 = outline.box
        bw, bh = (x1 - x0) * k, (y1 - y0) * k
        t = resized(tex, bw, bh)
        u = (xs - x0) / (x1 - x0)
        v = (ys - y0) / (y1 - y0)
        inside = (v[:, None] >= 0) & (v[:, None] <= 1) & (u[None, :] >= 0) & (u[None, :] <= 1)
        out = bilinear(t, np.broadcast_to(u[None, :], inside.shape),
                       np.broadcast_to(v[:, None], inside.shape))
        depth = None

    out = out.copy()
    out[..., 3] *= inside
    out[..., :3] *= out[..., 3:4] / 255.0  # premultiply for averaging
    out = downsample(out, ss)
    a = out[..., 3:4]
    out[..., :3] = np.where(a > 0, out[..., :3] * 255.0 / np.maximum(a, 1e-6), 0)
    if depth is not None:
        depth = downsample(depth[..., None], ss)[..., 0]
    return out, depth


# ---------------------------------------------------------------- shading

class Shade:
    """Per-channel gain and offset, at the near and far end of a picture."""

    def __init__(self, near, far):
        self.near, self.far = near, far  # each: (gain[3], offset[3])

    @staticmethod
    def _match(ref, new):
        g = ref.std(0) / np.maximum(new.std(0), 1e-3)
        g = np.clip(g, 0.05, 3.0)
        return g, ref.mean(0) - g * new.mean(0)

    @classmethod
    def measure(cls, template_pic, projected, depth):
        m = (template_pic[..., 3] > 0) & (projected[..., 3] > 127)
        ref, new = template_pic[..., :3], projected[..., :3]
        if depth is None:
            s = cls._match(ref[m], new[m])
            return cls(s, s)
        mid = np.median(depth[m])
        mn, mf = m & (depth <= mid), m & (depth > mid)
        if mn.sum() < 8 or mf.sum() < 8:
            s = cls._match(ref[m], new[m])
            return cls(s, s)
        near = cls._match(ref[mn], new[mn])
        far = cls._match(ref[mf], new[mf])
        # those were measured at the middles of the halves; stretch to 0..1
        dn, df = np.mean(depth[mn]), np.mean(depth[mf])
        if df - dn > 1e-3:
            def at(t):
                w = (t - dn) / (df - dn)
                return tuple(near[i] + (far[i] - near[i]) * w for i in range(2))
            return cls(at(0.0), at(1.0))
        return cls(near, far)

    def apply(self, pic, depth, strength=1.0):
        out = pic.copy()
        t = 0.0 if depth is None else depth[..., None]
        g = self.near[0] + (self.far[0] - self.near[0]) * t
        o = self.near[1] + (self.far[1] - self.near[1]) * t
        if strength != 1.0:
            g = 1 + (g - 1) * strength
            o = o * strength
        out[..., :3] = np.clip(pic[..., :3] * g + o, 0, 255)
        return out


# ------------------------------------------------- decorations and doors
#
# Where each wall piece sits in the 176x120 view (left-hand pieces, as
# scene.py places them), and which piece each decoration size is drawn on
# (games/eob1/tables.py DECO_SHAPE_INDEX: size = |index| - 1).
PIECE_ORIGIN = {
    "d0_side": (0, 0), "d1_side": (24, 8), "d1_front": (24, 8),
    "d2_side_outer": (0, 24), "d2_side_inner": (48, 16), "d2_front": (48, 16),
    "d3_side_outer": (16, 24), "d3_side_inner": (64, 24), "d3_front": (64, 24),
}
DECO_PIECE = {1: "d1_front", 2: "d2_front", 3: "d3_front", 4: "d0_side", 5: "d1_side",
              6: "d2_side_inner", 7: "d3_side_inner", 8: "d2_side_outer", 9: "d3_side_outer"}
MIN_SHADE_PIXELS = 40   # fewer opaque pixels than this: use the wall's shading


def premultiplied(tex: np.ndarray) -> np.ndarray:
    out = tex.copy()
    out[..., :3] *= out[..., 3:4] / 255.0
    return out


def unpremultiplied(arr: np.ndarray) -> np.ndarray:
    a = arr[..., 3:4]
    arr[..., :3] = np.where(a > 0.5, arr[..., :3] * 255.0 / np.maximum(a, 1e-6), 0)
    return arr


def alpha_box(img: np.ndarray):
    """The opaque part of a picture as fractions (x0, y0, x1, y1), or None."""
    m = img[..., 3] > 0
    if not m.any():
        return None
    ys, xs = np.where(m)
    h, w = m.shape
    return (xs.min() / w, ys.min() / h, (xs.max() + 1) / w, (ys.max() + 1) / h)


class View:
    """Screen (view) coordinates -> place on a wall (u across, v down,
    0..1 over one block's face), using the template's wall outlines."""

    def __init__(self, outlines: dict, planes, flip: bool):
        self.outlines, self.planes, self.flip = outlines, planes, flip

    def has(self, piece):
        return piece in self.outlines

    def wall_uv(self, piece, X, Y):
        ox, oy = PIECE_ORIGIN[piece]
        o = self.outlines[piece]
        x, y = X - ox, Y - oy
        if piece.endswith("front"):
            bx0, by0, bx1, by1 = o.box
            return (x - bx0) / (bx1 - bx0), (y - by0) / (by1 - by0)
        n, f = SIDES[piece]
        top = np.polyval(o.top, x)
        h = np.maximum(np.polyval(o.bot, x) - top, 1e-3)
        t = (1.0 / h - 1.0 / self.planes[n]) / (1.0 / self.planes[f] - 1.0 / self.planes[n])
        return (1 - t if self.flip else t), (Y - oy - top) / h


def render(sample, w: float, h: float, scale: float, ss: int = SS):
    """Draw a w x h (template pixels) picture `scale` times bigger;
    sample(X, Y) gives RGBA (premultiplied) at template coordinates
    relative to the picture's top left."""
    ow, oh = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
    k = scale * ss
    X = ((np.arange(ow * ss) + 0.5) / k)[None, :]
    Y = ((np.arange(oh * ss) + 0.5) / k)[:, None]
    X, Y = np.broadcast_arrays(X, Y)
    out = downsample(sample(X, Y), ss)
    return unpremultiplied(out)


def sampler(src: np.ndarray, need_w: float, need_h: float):
    """Returns sample(u, v) over src (0..1 each way), see-through outside,
    with src prefiltered to about the size it is drawn at."""
    tw = int(min(src.shape[1], max(4, need_w)))
    th = int(min(src.shape[0], max(4, need_h)))
    tex = resized(premultiplied(src), tw, th)

    def sample(u, v):
        inside = (u >= 0) & (u <= 1) & (v >= 0) & (v <= 1)
        out = bilinear(tex, np.clip(u, 0, 1), np.clip(v, 0, 1))
        return out * inside[..., None]
    return sample


def deco_picture(src, src_rect, dst_piece, dst_rect, view: View, scale, adjust=None):
    """A decoration seen on another piece. src is the picture of the front
    (d1) view at src_rect (x, y, w, h in the view); dst_rect is where the
    wanted size is drawn. adjust = (ax, bx, ay, by) moves and stretches the
    result inside its picture (X' = ax*X + bx)."""
    sx, sy, sw, sh = src_rect
    su0, sv0 = view.wall_uv("d1_front", sx, sy)
    su1, sv1 = view.wall_uv("d1_front", sx + sw, sy + sh)
    dx, dy, dw, dh = dst_rect
    # how big the source needs to be: the drawn size over its share of it
    span_u = max(1e-3, su1 - su0)
    span_v = max(1e-3, sv1 - sv0)
    tex_need = max(dw, dh) * scale * SS * 2
    sample = sampler(src, tex_need, tex_need * src.shape[0] / max(1, src.shape[1]))

    ax, bx, ay, by = adjust or (1.0, 0.0, 1.0, 0.0)

    def at(X, Y):
        u, v = view.wall_uv(dst_piece, ax * X + bx + dx, ay * Y + by + dy)
        return sample((u - su0) / span_u, (v - sv0) / span_v)
    return render(at, dw, dh, scale)


def deco_depth(dst_piece, dst_rect, view: View, scale, adjust=None):
    """How far along a side wall (0 near .. 1 far) each output pixel is."""
    if dst_piece.endswith("front"):
        return None
    dx, dy, dw, dh = dst_rect
    ax, bx, ay, by = adjust or (1.0, 0.0, 1.0, 0.0)
    ow, oh = max(1, int(round(dw * scale))), max(1, int(round(dh * scale)))
    X = ((np.arange(ow) + 0.5) / scale)[None, :]
    Y = ((np.arange(oh) + 0.5) / scale)[:, None]
    X, Y = np.broadcast_arrays(X, Y)
    u, _ = view.wall_uv(dst_piece, ax * X + bx + dx, ay * Y + by + dy)
    t = 1 - u if view.flip else u
    return np.clip(t, 0, 1)


def box_of(pic, threshold=64):
    m = pic[..., 3] > threshold
    if not m.any():
        return None
    ys, xs = np.where(m)
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def fit_adjust(t_src, src_rect, piece, dst_rect, view, t_dst):
    """The original artists placed each view by eye, so the projected
    decoration is lined up with the original small picture's opaque box:
    returns the adjust for deco_picture (None: leave it as projected)."""
    k = 4.0
    m = 2 * max(dst_rect[2], dst_rect[3])      # look past the picture's edges too
    x, y, w, h = dst_rect
    ours = box_of(deco_picture(t_src, src_rect, piece, (x - m, y - m, w + 2 * m, h + 2 * m), view, k))
    theirs = box_of(t_dst)
    if ours is None or theirs is None:
        return None
    sx = t_dst.shape[1] / dst_rect[2]          # template picture's own scale
    o = [c / k - m for c in ours]
    t = [c / sx for c in theirs]
    ow, oh, tw, th = o[2] - o[0], o[3] - o[1], t[2] - t[0], t[3] - t[1]
    if min(ow, oh, tw, th) <= 0:
        return None
    ax, ay = ow / tw, oh / th
    if not (0.2 <= ax <= 5.0 and 0.25 <= ay <= 4.0):   # (some originals are odd)
        return None
    return ax, o[0] - ax * t[0], ay, o[1] - ay * t[1]


def fit_picture(src, src_box, dst_box, w, h, scale):
    """Fit src's opaque box into the opaque box dst_box (fractions of the
    w x h picture): for doors, buttons and floor/ceiling holes."""
    sample = sampler(src, w * scale * SS, h * scale * SS)
    sx0, sy0, sx1, sy1 = src_box
    dx0, dy0, dx1, dy1 = dst_box

    def at(X, Y):
        fx = (X / w - dx0) / max(1e-6, dx1 - dx0)
        fy = (Y / h - dy0) / max(1e-6, dy1 - dy0)
        return sample(sx0 + fx * (sx1 - sx0), sy0 + fy * (sy1 - sy0))
    return render(at, w, h, scale)


def same_size(img, like):
    if img.shape[:2] == like.shape[:2]:
        return img
    return unpremultiplied(resized(premultiplied(img), like.shape[1], like.shape[0]))


def shaded(pic, made_from_template, template_target, fallback, strength, depth=None):
    """Shade pic as the template's own small picture differs from what this
    tool makes out of the template's big one; `fallback` (a Shade or None)
    when there's too little to measure."""
    if strength <= 0:
        return pic
    ref = same_size(made_from_template, template_target)
    m = (template_target[..., 3] > 0) & (ref[..., 3] > 127)
    if m.sum() >= MIN_SHADE_PIXELS:
        shade = Shade.measure(template_target, ref, None)
    elif fallback is not None:
        shade = fallback
    else:
        return pic
    return shade.apply(pic, depth, strength)


# ---------------------------------------------------------------- the jobs

class Job:
    """What one run does: where things come from and go."""

    def __init__(self, args):
        self.args = args
        self.written = self.kept = self.skipped = 0
        self.notes = []

    def dest(self, src_dir: Path, rel: str) -> Path:
        base = self.args.out if self.args.out else src_dir
        return base / rel

    def save(self, pic, path: Path, label: str):
        exists = path.exists()
        if exists and not (self.args.overwrite or self.args.out):
            self.kept += 1
            if self.args.verbose:
                print(f"    {label:34s} kept (exists)")
            return
        if self.args.dry_run:
            print(f"    {label:34s} {pic.shape[1]}x{pic.shape[0]}  (dry run)")
            self.written += 1
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        save_rgba(pic, path)
        self.written += 1
        if self.args.verbose:
            print(f"    {label:34s} {pic.shape[1]}x{pic.shape[0]}" + ("  replaced" if exists else ""))


def load_wall_template(template: Path, set_name: str):
    t_front = find(template, f"{set_name}_d1_front")
    if not t_front:
        return None
    pics = {"d1_front": load_rgba(t_front)}
    for kind in ALL:
        p = find(template, f"{set_name}_{kind}")
        if p:
            pics[kind] = load_rgba(p)
    outlines = {k: Outline(v) for k, v in pics.items()}
    return pics, outlines, plane_heights(outlines)


def walls_job(job: Job, src: Path, template: Path, set_name: str, prefix: str,
              out_dir: Path, wanted, flip: bool, sheet_rows=None):
    """One wall set from its d1_front. Returns {piece: Shade} (the shading
    measured, for decorations to fall back on)."""
    t = load_wall_template(template, set_name)
    if t is None:
        print(f"  {src.name}: no {set_name}_d1_front in {template}, skipped")
        job.skipped += 1
        return {}
    templates, outlines, planes = t
    tex = load_rgba(src)
    scale = tex.shape[1] / templates["d1_front"].shape[1]
    if abs(tex.shape[0] / templates["d1_front"].shape[0] - scale) > 0.02 * scale:
        print(f"  note: {src.name} is {tex.shape[1]}x{tex.shape[0]}, not the original's shape; "
              "it will be stretched to fit.")
    print(f"  {src.name}: {tex.shape[1]}x{tex.shape[0]} ({scale:g}x)")
    shades = {}
    for kind in ALL:
        if kind not in templates or kind not in wanted:
            continue
        outline = outlines[kind]
        pic, depth = project(tex, kind, outline, planes, scale, flip)
        if job.args.shade > 0:
            ref, rdepth = project(templates["d1_front"], kind, outline, planes, 1.0, flip)
            shade = Shade.measure(templates[kind], ref, rdepth)
            shades[kind] = shade
            pic = shade.apply(pic, depth, job.args.shade)
        job.save(pic, out_dir / f"{prefix}_{kind}.png", f"{prefix}_{kind}")
        if sheet_rows is not None:
            big = np.asarray(Image.fromarray(templates[kind].astype(np.uint8), "RGBA").resize(
                (pic.shape[1], pic.shape[0]), Image.NEAREST)).astype(np.float32)
            sheet_rows.append((kind, big, pic))
    return shades


def decorations_job(job: Job, hires_dir: Path, template: Path, meta: dict, view: View,
                    sheet_rows=None):
    """Each decoration's smaller and side views from its biggest front view."""
    for cps, info in meta.get("decorations", {}).items():
        src_dir = hires_dir / "decorations" / cps
        tmpl_dir = template / "decorations" / cps
        if not src_dir.is_dir():
            continue
        if not tmpl_dir.is_dir():
            print(f"  decorations/{cps}: no originals in {tmpl_dir}, skipped")
            job.skipped += 1
            continue
        rects = [(r[0] * 8, r[1], r[2] * 8, r[3]) for r in info["sprite_rects"]]
        decos = info["decorations"]

        # The source of each decoration: its biggest front view (size 1 on a
        # tie). No sprite that is some decoration's source gets replaced.
        plan, sources, pooled = [], set(), {}
        for d in decos:
            s = d["sprites"]
            fronts = [k for k in (1, 0, 2, 3) if s[k] >= 0]
            if not fronts:
                continue
            best = max(fronts, key=lambda k: rects[s[k]][2] * rects[s[k]][3])
            sources.add(s[best])
            plan.append((d, best))
        print(f"  decorations/{cps}: {len(plan)} decorations")

        # 1. what to make, and the same made from the originals (for shading)
        tasks, done = [], set()
        for d, best in plan:
            s = d["sprites"]
            sid = s[best]
            src_path = find(src_dir, f"sprite{sid:03d}")
            t_src_path = find(tmpl_dir, f"sprite{sid:03d}")
            if not src_path or not t_src_path:
                continue
            t_src = load_rgba(t_src_path)
            sr = rects[sid]
            wall_plane = best == 1 and not d["flags"] & 4   # on a wall (not floor/ceiling)
            src_rect = (d["x"][best], d["y"][best], sr[2], sr[3])
            for size in range(10):
                tid = s[size]
                if size == best or tid < 0 or tid in sources or tid in done:
                    continue
                t_path = find(tmpl_dir, f"sprite{tid:03d}")
                if not t_path:
                    continue
                t_dst = load_rgba(t_path)
                if alpha_box(t_dst) is None:      # the original is empty there
                    continue
                dr = rects[tid]
                dst_rect = (d["x"][size], d["y"][size], dr[2], dr[3])
                piece = DECO_PIECE.get(size)
                if wall_plane and piece and view.has(piece) and view.has("d1_front"):
                    adj = fit_adjust(t_src, src_rect, piece, dst_rect, view, t_dst)
                    ref = deco_picture(t_src, src_rect, piece, dst_rect, view, 1.0, adj)
                    how = ("wall", piece, adj)
                else:   # floor or ceiling hole, or no wall to go by: fit the boxes
                    sb, db = alpha_box(t_src), alpha_box(t_dst)
                    if sb is None:
                        continue
                    ref = fit_picture(t_src, sb, db, dr[2], dr[3], 1.0)
                    how = ("fit", sb, db)
                done.add(tid)
                tasks.append((sid, src_path, src_rect, tid, dst_rect, size, piece, how, t_dst))
                acc = pooled.setdefault(piece or "floor", [np.zeros(3), np.zeros(3)])
                ref = same_size(ref, t_dst)
                m = (t_dst[..., 3] > 0) & (ref[..., 3] > 127)
                acc[0] += t_dst[..., :3][m].sum(0)
                acc[1] += ref[..., :3][m].sum(0)

        # 2. the shading: per kind of view, all decorations pooled (one small
        # picture is too freely drawn to go by), as a gain per channel
        gains = {}
        for k, (orig, made) in pooled.items():
            g = orig / np.maximum(made, 1.0)
            gains[k] = np.clip(g, 0.1, 1.5) if made.min() > 255 * MIN_SHADE_PIXELS else None

        # 3. the pictures
        made, cache, empty = 0, {}, set()
        for sid, src_path, src_rect, tid, dst_rect, size, piece, how, t_dst in tasks:
            if sid not in cache:
                cache = {sid: load_rgba(src_path)}
            src = cache[sid]
            if src[..., 3].max() < 1:
                if sid not in empty:
                    print(f"    sprite{sid:03d} (a biggest view) is see-through: its smaller views skipped")
                    empty.add(sid)
                continue
            scale = src.shape[1] / rects[sid][2]
            if how[0] == "wall":
                pic = deco_picture(src, src_rect, piece, dst_rect, view, scale, how[2])
            else:
                pic = fit_picture(src, alpha_box(src) or how[1], how[2], dst_rect[2], dst_rect[3], scale)
            if pic[..., 3].max() < 1:
                continue
            g = gains.get(piece or "floor")
            if g is not None and job.args.shade > 0:
                g = 1 + (g - 1) * job.args.shade
                pic[..., :3] = np.clip(pic[..., :3] * g, 0, 255)
            rel = f"decorations/{cps}/sprite{tid:03d}.png"
            job.save(pic, job.dest(hires_dir, rel), rel)
            made += 1
            if sheet_rows is not None and len(sheet_rows) < 40:
                big = np.asarray(Image.fromarray(t_dst.astype(np.uint8), "RGBA").resize(
                    (pic.shape[1], pic.shape[0]), Image.NEAREST)).astype(np.float32)
                sheet_rows.append((rel, big, pic))
        print(f"    {made} pictures from {len(sources)} biggest views")


def doors_job(job: Job, hires_dir: Path, template: Path, meta: dict):
    """Each door's and button's smaller sizes from its size 0."""
    doors = meta.get("doors")
    if not isinstance(doors, list) or not (hires_dir / "doors").is_dir():
        if doors and not isinstance(doors, list):
            print("  doors: this game's door list isn't EOB1's; skipped")
        return
    by_type = {}
    for d in doors:
        by_type.setdefault(d["type"], {})[d["size"]] = d
    made = 0
    for dtype, sizes in sorted(by_type.items()):
        for part, key in (("", "door_rect"), ("_button", "button_rect")):
            name0 = f"door{dtype}{part}_size0"
            src_path = find(hires_dir / "doors", name0)
            t_src_path = find(template / "doors", name0)
            if not src_path or not t_src_path or 0 not in sizes:
                continue
            src, t_src = load_rgba(src_path), load_rgba(t_src_path)
            r0 = sizes[0][key]
            w0 = r0[2] * 8
            scale, t_scale = src.shape[1] / w0, t_src.shape[1] / w0
            sb, tsb = alpha_box(src), alpha_box(t_src)
            if sb is None or tsb is None:
                continue
            for size in (1, 2):
                if size not in sizes:
                    continue
                t_path = find(template / "doors", f"door{dtype}{part}_size{size}")
                if not t_path:
                    continue
                t_dst = load_rgba(t_path)
                db = alpha_box(t_dst)
                if db is None:
                    continue
                r = sizes[size][key]
                w, h = r[2] * 8, r[3]
                pic = fit_picture(src, sb, db, w, h, scale)
                ref = fit_picture(t_src, tsb, db, w, h, t_scale)
                pic = shaded(pic, ref, t_dst, None, job.args.shade)
                rel = f"doors/door{dtype}{part}_size{size}.png"
                job.save(pic, job.dest(hires_dir, rel), rel)
                made += 1
    if made:
        print(f"  doors: {made} pictures")


# -------------------------------------------------------------------- main

def guess_template(path: Path) -> Path | None:
    """hires/<game>/walls/<LOOK>[/file] -> <EOB>/Assets/eob_walls/walls/<LOOK>."""
    p = path.resolve()
    look_dir = p if p.is_dir() else p.parent
    wall = look_dir.name
    here = Path(__file__).resolve().parent
    bases = [here.parent.parent / "Assets", here.parent / "Assets"]
    bases += [q / "Assets" for q in look_dir.parents]
    for base in bases:
        cand = base / "eob_walls" / "walls" / wall
        if cand.is_dir():
            return cand
    return None


def find(folder: Path, stem: str) -> Path | None:
    for ext in (".png", ".webp", ".bmp", ".tga", ".jpg", ".jpeg"):
        p = folder / (stem + ext)
        if p.exists():
            return p
    return None


def make_sheet(rows, path: Path):
    """rows: list of (name, template_scaled_rgba, new_rgba)."""
    pad, bg = 12, (255, 0, 255, 255)
    width = pad + sum(r[2].shape[1] + pad for r in rows)
    top = max(r[2].shape[0] for r in rows)
    sheet = Image.new("RGBA", (width, pad * 3 + 2 * top), bg)
    x = pad
    for _, tmpl, new in rows:
        for y, arr in ((pad, tmpl), (pad * 2 + top, new)):
            im = Image.fromarray(np.clip(arr + 0.5, 0, 255).astype(np.uint8), "RGBA")
            sheet.alpha_composite(im, (x, y))
        x += new.shape[1] + pad
    sheet.save(path)


def front_files(folder: Path):
    """The setNN_d1_front pictures in a folder, one per set."""
    found = {}
    for p in sorted(folder.iterdir()):
        m = re.match(r"(set\d+)_d1_front$", p.stem, re.I)
        if m and p.suffix.lower() in (".png", ".webp", ".bmp", ".tga", ".jpg", ".jpeg"):
            found.setdefault(m.group(1), p)   # .png sorts before .webp
    return found


def wall_view(template: Path, flip: bool):
    """Wall geometry for decorations: from the template set with the most pieces."""
    best = None
    for p in sorted(template.glob("set*_d1_front.*")):
        set_name = p.stem[:-len("_d1_front")]
        t = load_wall_template(template, set_name)
        if t and (best is None or len(t[1]) > len(best[1])):
            best = t
    if best is None:
        return None
    return View(best[1], best[2], flip)


def run_folder(args, flip):
    folder = args.path
    template = args.template or guess_template(folder)
    if not template or not template.is_dir():
        sys.exit("can't find the original pictures; use --template <folder>")
    print(f"{folder}\n  originals: {template}")
    if args.out:
        print(f"  writing to: {args.out}")
    elif args.overwrite:
        print("  replacing pictures that are there")
    else:
        print("  only filling in missing pictures (--overwrite to replace, --out to write elsewhere)")
    job = Job(args)
    rows = [] if args.sheet else None
    wanted = set(ALL)

    if "walls" in args.parts:
        for set_name, src in front_files(folder).items():
            walls_job(job, src, template, set_name, set_name, args.out or folder, wanted, flip, rows)

    meta_path = template / "doors_decorations.json"
    if ("decorations" in args.parts or "doors" in args.parts) and not meta_path.exists():
        print(f"  no {meta_path.name} in the originals: no decorations or doors")
    elif "decorations" in args.parts or "doors" in args.parts:
        meta = json.loads(meta_path.read_text())
        if "decorations" in args.parts:
            view = wall_view(template, flip)
            if view is None:
                print("  decorations: no wall pictures in the originals to go by; skipped")
            else:
                decorations_job(job, folder, template, meta, view, rows)
        if "doors" in args.parts:
            doors_job(job, folder, template, meta)

    verb = "would be written" if args.dry_run else "written"
    print(f"done: {job.written} {verb}, {job.kept} kept" +
          (f", {job.skipped} skipped" if job.skipped else ""))
    if job.kept and not args.overwrite and not args.out:
        print("  (existing pictures were kept: --overwrite replaces them, --out writes elsewhere)")
    if rows:
        make_sheet(rows, args.sheet)
        print(f"preview: {args.sheet}")


def run_file(args, flip):
    src = args.path
    set_name = args.set_name
    if not set_name:
        m = re.match(r"(.+?)_d1_front$", src.stem)
        if not m:
            sys.exit("can't tell the set from the file name; use --set set01")
        set_name = m.group(1)
    template = args.template or guess_template(src)
    if not template or not template.is_dir():
        sys.exit("can't find the original pictures; use --template <folder>")
    wanted = set(ALL) if not args.only else {s.strip() for s in args.only.split(",")}
    bad = wanted - set(ALL)
    if bad:
        sys.exit(f"unknown picture(s): {', '.join(sorted(bad))}; choose from {', '.join(ALL)}")
    job = Job(args)
    job.args.verbose = True
    rows = [] if args.sheet else None
    walls_job(job, src, template, set_name, args.name or set_name, args.out or src.parent,
              wanted, flip, rows)
    print(f"done: {job.written} {'would be written' if args.dry_run else 'written'}, {job.kept} kept")
    if job.kept:
        print("  (existing pictures were kept: --overwrite replaces them, --out writes elsewhere)")
    if rows:
        make_sheet(rows, args.sheet)
        print(f"preview: {args.sheet}")


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Make side and distant wall, decoration and door pictures from the biggest ones.")
    ap.add_argument("path", type=Path,
                    help="a wall look's hi-res folder (e.g. hires/eob1/walls/BRICK), or one setNN_d1_front picture")
    ap.add_argument("--template", type=Path, help="folder of the original pictures for this look")
    ap.add_argument("--out", type=Path, help="write here instead (same layout as the input)")
    ap.add_argument("--overwrite", "--force", action="store_true",
                    help="replace pictures that are already there")
    ap.add_argument("--parts", default="walls,decorations,doors",
                    help="folder mode: what to make (default walls,decorations,doors)")
    ap.add_argument("--set", dest="set_name", help="file mode: template set (default: from the file name)")
    ap.add_argument("--name", help="file mode: output name prefix (default: the set name)")
    ap.add_argument("--only", help="file mode: comma list, e.g. d1_side,d2_front")
    ap.add_argument("--no-shade", action="store_true", help="no distance shading, just geometry")
    ap.add_argument("--shade", type=float, default=1.0, help="shading strength (default 1.0)")
    ap.add_argument("--no-flip", action="store_true", help="map side walls the other way round")
    ap.add_argument("--sheet", type=Path, help="also write a preview sheet (originals over new)")
    ap.add_argument("--dry-run", action="store_true", help="say what would be written, write nothing")
    ap.add_argument("-v", "--verbose", action="store_true", help="list every picture")
    args = ap.parse_args(argv)
    if args.no_shade:
        args.shade = 0.0
    flip = not args.no_flip
    if not args.path.exists():
        sys.exit(f"no such file or folder: {args.path}")
    if args.path.is_dir():
        args.parts = {p.strip() for p in args.parts.split(",") if p.strip()}
        bad = args.parts - {"walls", "decorations", "doors"}
        if bad:
            sys.exit(f"unknown --parts: {', '.join(sorted(bad))} (walls, decorations, doors)")
        run_folder(args, flip)
    else:
        run_file(args, flip)


if __name__ == "__main__":
    main()
