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
wallview.py - Redrawn walls seen from the side and from far off, made from
the one front-on picture while playing. (our addition)

The original has a separate little picture of every wall, switch and door for
each distance and angle. A redrawn one only needs its biggest, front-on
picture (setNN_d1_front, a decoration's biggest sprite, a door's size0):
scene.py notes with each smaller piece where on which wall it is (a "view",
below) and hires.Compositor asks make() for the picture. The walls, and
what's on them, go through the same perspective and the same light, so a
switch keeps its place on its bricks from everywhere, bricks run on round
corners, and the light fades evenly into the distance.

Without a redrawn front the piece is drawn as it always was. A smaller
picture of your own is used if its name ends in _own
(e.g. set04_d1_side_own.png); other smaller pictures are left alone
whenever the front is there.

The view's perspective, measured from the original walls: a wall h pixels
tall on the screen is 4/3 h wide, its top h/3 above the horizon (y 40).
PLANES holds h at each square's edge: 1 is the near front wall, 0 behind
the party's back.

Views (tuples, so they can be kept by value):
    ("flat", key, crop, slices, (x, y, w, h), mirrored, light)
        the picture (or its part crop: x0, y0, x1, y1 as fractions) fitted
        to a rectangle of the view. slices: None, or ((source xs), (xs),
        (source ys), (ys)), fractions: cut there and each part fitted on its
        own (door frames: the opening keeps the original's place).
    ("under", key, (x, y, w, h), mirrored)
        a hole in the floor or ceiling of the party's own square, from the
        picture of one a square ahead (its rectangle in the view).
    ("side", key, side, lateral, plane, (u0, v0, u1, v1), mirrored, recess)
        on a wall running away from the party: side -1 left, 1 right;
        lateral 1 (beside the party's own row), 2, 3; from PLANES[plane] to
        the next; the picture covers u0..u1 across the wall as seen facing
        it, v0..v1 down it. recess: None or one of RECESSES.
"""

from __future__ import annotations

CENTRE_X, HORIZON = 88, 40
PLANES = (240.0, 96.0, 60.0, 36.0, 24.0)
VIEW_W, VIEW_H = 176, 120

# The light: fronts by plane, walls running away by their height there.
FRONT_LIGHT = {0: 1.0, 1: 1.0, 2: 0.74, 3: 0.38}
SIDE_LIGHT = ((24, 0.0), (36, 0.17), (60, 0.52), (96, 0.86), (132, 1.0))
RECESS_LIGHT = 0.7             # the inside of a recess, against the wall there

# Walls with a hollow (the ladders' shafts): where it is across the front
# (fractions), and whether its top and bottom are closed (how much of the
# picture's edge is its ceiling or sill; None: open, a hole).
RECESSES = {
    ("BRICK", 4): (40 / 128, 88 / 128, 0.035, None),
    ("BRICK", 5): (40 / 128, 88 / 128, None, 0.085),
}
# Walls whose sides aren't their fronts' (stairs: their sides are plain wall).
SIDE_SET = {("BLUE", 4): 1, ("BLUE", 5): 1, ("DROW", 4): 1, ("DROW", 5): 1, ("GREEN", 4): 1, ("GREEN", 5): 1}

AA = 2                         # drawn this many times taller, for smooth slanting edges


def front_rect(lateral: int, plane: int):
    """A front wall's rectangle in the view (x, y, w, h)."""
    h = PLANES[plane]
    w = h * 4 / 3
    return CENTRE_X + lateral * w - w / 2, HORIZON - h / 3, w, h


def on_front(rect, lateral, plane):
    """A rectangle in the near front wall's view, on a wall further off."""
    fx, fy, fw, fh = front_rect(0, 1)
    gx, gy, gw, gh = front_rect(lateral, plane)
    x, y, w, h = rect
    k = gh / fh
    return gx + (x - fx) * k, gy + (y - fy) * k, w * k, h * k


def on_wall(rect):
    """A rectangle in the near front wall's view as (u0, v0, u1, v1) of it."""
    fx, fy, fw, fh = front_rect(0, 1)
    x, y, w, h = rect
    return (x - fx) / fw, (y - fy) / fh, (x + w - fx) / fw, (y + h - fy) / fh


def side_light(h: float) -> float:
    pts = SIDE_LIGHT
    if h <= pts[0][0]:
        return pts[0][1]
    for (h0, l0), (h1, l1) in zip(pts, pts[1:]):
        if h <= h1:
            return l0 + (l1 - l0) * (h - h0) / (h1 - h0)
    return pts[-1][1]


def opening(alpha, w, h):
    """The see-through opening in a door frame's picture (original pixels), as
    fractions (x0, x1, y0, y1); an edge it runs out at is None."""
    def run(cells):
        best, start = (0, 0), None
        for i, c in enumerate(list(cells) + [1]):
            if not c and start is None:
                start = i
            elif c and start is not None:
                if i - start > best[1] - best[0]:
                    best = (start, i)
                start = None
        n = len(cells)
        return (best[0] / n if best[0] else None, best[1] / n if best[1] < n else None)
    return run([alpha[(h // 2) * w + x] for x in range(w)]) + run([alpha[y * w + w // 2] for y in range(h)])


def slices(src, dst):
    """The cuts that bring one frame's opening (opening()) to another's."""
    out = []
    for i in (0, 2):
        a, b = [0.0], [0.0]
        for s, d in zip(src[i:i + 2], dst[i:i + 2]):
            if s is not None and d is not None and s > a[-1] and d > b[-1]:
                a.append(s)
                b.append(d)
        out += [tuple(a + [1.0]), tuple(b + [1.0])]
    return tuple(out)


def _dark(b, pic, light):
    return pic if light >= 0.999 else b.blend_towards(pic, (0, 0, 0), 1 - light)


def make(b, pic, view, s: int):
    """The picture for a view: (picture, x, y) in screen pixels, s to one of
    the original's; None if nothing of it shows. b: a hires.py backend."""
    return {"flat": _flat, "side": _side, "under": _under}[view[0]](b, pic, view, s)


def _flat(b, pic, view, s):
    _, _key, crop, cuts, (x, y, w, h), mirrored, light = view
    x1, y1 = round(x * s), round(y * s)
    pw, ph = max(1, round((x + w) * s) - x1), max(1, round((y + h) * s) - y1)
    sw, sh = b.size(pic)
    if crop is not None:
        a, c = min(sw - 1, round(crop[0] * sw)), min(sh - 1, round(crop[1] * sh))
        pic = b.crop(pic, (a, c, max(1, round(crop[2] * sw) - a), max(1, round(crop[3] * sh) - c)))
        sw, sh = b.size(pic)
    if cuts is not None:
        sxs, dxs, sys_, dys = cuts
        out = b.new_clear(pw, ph)
        for i in range(len(sxs) - 1):
            for j in range(len(sys_) - 1):
                sx, sy, dx, dy = round(sxs[i] * sw), round(sys_[j] * sh), round(dxs[i] * pw), round(dys[j] * ph)
                a, c = round(sxs[i + 1] * sw) - sx, round(sys_[j + 1] * sh) - sy
                d, e = round(dxs[i + 1] * pw) - dx, round(dys[j + 1] * ph) - dy
                if min(a, c, d, e) > 0:
                    b.blit(out, b.scale(b.crop(pic, (sx, sy, a, c)), d, e, True), dx, dy, (0, 0, pw, ph))
        pic = out
    else:
        pic = b.scale(pic, pw, ph, True)
    if mirrored:
        pic = b.flip(pic)
    return _dark(b, pic, light), x1, y1


def _under(b, pic, view, s):
    _, _key, (x, y, w, h), mirrored = view
    if mirrored:
        pic = b.flip(pic)
    sw, sh = b.size(pic)
    floor = y > HORIZON
    # a row of the floor (or ceiling) belongs to a depth: how tall a wall there is
    tall = (lambda r: (r - HORIZON) * 1.5) if floor else (lambda r: (HORIZON - r) * 3)
    row = (lambda t: HORIZON + t / 1.5) if floor else (lambda t: HORIZON - t / 3)
    far = 1 / PLANES[1] - 1 / PLANES[2]                     # (one square nearer)

    def there(r):
        """The same spot of the square ahead: its row, and how much smaller it is."""
        t = 1 / (1 / tall(r) - far)
        return row(t), t / tall(r)

    def put(r0, r1):
        (ya, _), (yb, _), (_, k) = there(r0), there(r1), there((r0 + r1) / 2)
        a, c = (ya - y) / h * sh, (yb - y) / h * sh
        if c <= 0 or a >= sh:
            return
        a = min(sh - 1, max(0, int(a)))
        x0 = CENTRE_X + (x - CENTRE_X) / k
        px, pw = round(x0 * s), max(1, round(w / k * s))
        part = b.scale(b.crop(pic, (0, a, sw, max(1, min(sh, int(c + 0.5)) - a))), pw, 1, True)
        b.blit(out, part, px, round(r0 * s) - top, (0, 0) + size)

    top, bottom = (round((HORIZON + PLANES[1] / 1.5) * s), VIEW_H * s) if floor \
        else (0, round((HORIZON - PLANES[1] / 3) * s))
    size = (VIEW_W * s, bottom - top)
    out = b.new_clear(*size)
    for r in range(top, bottom):
        put(r / s, (r + 1) / s)
    return out, 0, top


def _side(b, pic, view, s):
    _, _key, side, lateral, plane, (u0, v0, u1, v1), mirrored, recess = view
    hn, hf = PLANES[plane], PLANES[plane + 1]
    inv_n, step = 1 / hn, 1 / hf - 1 / hn
    per_h = side * (2 * lateral - 1) * 2 / 3            # a wall this tall is so far from the middle

    def along(x):
        """(how far along the wall 0..1, its height) at a view column."""
        h = min(hn, max(hf, (x - CENTRE_X) / per_h))
        return (1 / h - inv_n) / step, h

    def at(t):
        """The view column of a place along the wall."""
        return CENTRE_X + per_h / (inv_n + t * step)

    t0, t1 = (u0, u1) if side < 0 else (1 - u1, 1 - u0)  # (facing the right wall, far is on the left)
    t0, t1 = max(0.0, t0), min(1.0, t1)
    if t1 <= t0:
        return None
    xa, xb = sorted((at(t0), at(t1)))
    xa, xb = max(0.0, xa), min(float(VIEW_W), xb)
    left, right = int(xa * s + 0.5), int(xb * s + 0.5)
    if right <= left:
        return None
    hmax = max(along((left + 0.5) / s)[1], along((right - 0.5) / s)[1])
    ytop = max(0.0, min(HORIZON - hmax / 3 + v0 * hmax, HORIZON - hf / 3 + v0 * hf))
    ybot = min(float(VIEW_H), max(HORIZON - hmax / 3 + v1 * hmax, HORIZON - hf / 3 + v1 * hf))
    top, bottom = int(ytop * s), int(ybot * s) + 1
    if bottom <= top:
        return None
    if mirrored:
        pic = b.flip(pic)
    sw, sh = b.size(pic)
    k = s * AA
    big = (right - left, (bottom - top) * AA)
    out, clip = b.new_clear(*big), (0, 0) + big

    def strip(X, ua, ub, y1, y2, light, r0=0.0, r1=1.0):
        """Column X: the picture from ua to ub across (and r0 to r1 down), from y1 to y2."""
        ya, yb = round((y1 * s - top) * AA), round((y2 * s - top) * AA)
        if yb <= ya:
            return
        a, c = sorted(((ua - u0) / (u1 - u0) * sw, (ub - u0) / (u1 - u0) * sw))
        a = min(sw - 1, max(0, int(a + 0.5)))
        c = min(sw, max(a + 1, int(c + 0.5)))
        ra, rb = int(r0 * sh), max(int(r0 * sh) + 1, round(r1 * sh))
        part = b.scale(b.crop(pic, (a, ra, c - a, rb - ra)), 1, yb - ya, True)
        b.blit(out, _dark(b, part, light), X - left, ya, clip)

    for X in range(left, right):
        ta, _ = along(X / s)
        tb, _ = along((X + 1) / s)
        t, h = along((X + 0.5) / s)
        if side > 0:
            ta, tb = 1 - ta, 1 - tb
        y = HORIZON - h / 3
        if recess is not None:
            r0, r1, ceiling, sill = recess
            near, far = (r0, r1) if side < 0 else (1 - r1, 1 - r0)
            if near < t < far:
                # Looking into the hollow past its near edge: its far side, square to
                # the party, so all of it as tall as the wall is there.
                h1 = 1 / (inv_n + far * step)
                y1, light = HORIZON - h1 / 3, side_light(h1) * RECESS_LIGHT

                def deep(q):              # how deep in the ray through q meets the far side
                    return (far - q) * (lateral - 0.5) / (q + inv_n / step)
                edge = r1 if side < 0 else r0
                d1, d2 = deep(along(X / s)[0]), deep(along((X + 1) / s)[0])
                strip(X, edge - side * d1, edge - side * d2, y1, y1 + h1, light)
                mid = (r0 + r1) / 2
                if ceiling:
                    strip(X, mid, mid, y, y1, light * 0.6, 0.0, ceiling)
                if sill:
                    strip(X, ta, tb, y1 + h1, y + h, side_light(h) * 0.85, 1 - sill, 1.0)
                continue
        strip(X, ta, tb, y + v0 * h, y + v1 * h, side_light(h))
    return b.scale(out, right - left, bottom - top, True), left, top
