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
drawlist.py - A record of what was drawn where, for the enhanced
(high-resolution) graphics. (our addition)

The game draws everything into 320x200 buffers of palette indices, exactly
like the original. While a DrawList is `current`, the drawing primitives
(scene.py's wall pieces and sprites, hud.py's pictures, boxes and text)
also note each thing they draw here, in order, by the name its picture has
in export_assets.py's export (e.g. "walls/BRICK/set01_d1_front",
"monsters/KOBOLD/frame1", "ui/hud/box_top"). hires.py then draws the same
list again at a higher resolution, using a redrawn picture wherever one
exists under that name. Nothing here changes the 320x200 picture.

Pure Python, no Pygame. Coordinates are the original screen's (320x200);
the 3D view sits at (0, 0), so its coordinates are the screen's too.

Ops (tuples, first item the kind):
    ("image", keys, src, x, y, mirrored, clip, fx)
        keys: names to try in order (a name, or (sheet name, (x, y, w, h)) for
        a piece of a 320x200 sheet, or (name, (x, y, w, h), (w, h)) for a piece
        of a picture of another original size); src: (width, height, pixels, alpha)
        the original picture (alpha None: colour 0 is see-through; True:
        all of it shows; else a bytes mask, 0 = see-through); clip: (x1, y1, x2, y2) or None;
        fx: None, ("shade", steps) or ("flash", colour), both maybe with a third
            item, the sprite's real width (Shape.real_w); (our addition)
            ("nudge", dx, dy): the enhanced picture moved by a fraction of a
            pixel (the original's stays where it is);
            ("wall", view): the enhanced picture made from another, front-on
            one, if that's redrawn (wallview.py).
    ("fill", x1, y1, x2, y2, colour)            inclusive corners
    ("text", font, text, x, y, colour, back, max_width, centre, nudge, shadow, clip)
        (shadow: (dx, dy) of a drop shadow; clip: (x1, y1, x2, y2) or None -
        a piece of text copied over only in part)
    ("raw", x, y, w, h)       copy that area from the finished 320x200 frame
    ("pixels", [(x, y, colour), ...], clip)
    ("cooldown", x, y, w, h, frac)    a darkness sweeping away (hud: a resting hand)
"""

from __future__ import annotations

VIEW_CLIP = (0, 0, 176, 120)

current: "DrawList | None" = None


class DrawList:
    """`target`: the 320x200 buffer being recorded (the hud primitives only
    record what they draw into it); `scene`: the SceneBuilder whose view
    goes into it at (0, 0)."""

    def __init__(self, target=None, scene=None):
        self.ops: list[tuple] = []
        self.target = target
        self.scene = scene

    # -- recording ------------------------------------------------------------------

    def image(self, keys, width, height, pixels, x, y, mirrored=False, clip=None, alpha=None, fx=None):
        if isinstance(keys, str) or _is_sheet_key(keys):
            keys = (keys,)
        self.ops.append(("image", tuple(k for k in (keys or ()) if k), (width, height, pixels, alpha),
                         x, y, mirrored, clip, fx))

    def shape(self, shape, x, y, mirrored=False, clip=None, fx=None):
        """A Shape (colour 0 see-through), named by its `key`."""
        fx = fx or getattr(shape, "fx", None)
        real_w = getattr(shape, "real_w", None)
        if real_w and (fx is None or fx[0] in ("shade", "flash")):
            fx = (fx or ("shade", 0))[:2] + (real_w,)
        self.image(_shape_keys(shape), shape.width, shape.height, shape.pixels, x, y, mirrored, clip, None, fx)

    def fill(self, x1, y1, x2, y2, colour):
        if x2 >= x1 and y2 >= y1:
            self.ops.append(("fill", x1, y1, x2, y2, colour))

    def text(self, font, text, x, y, colour, back=None, max_width=None, centre=None, nudge=0.0, shadow=None):
        """`centre`: (x, width) of an area the text is centred in (so a
        font of other widths can be centred the same); `nudge`: move it down
        this much (original pixels, fractions allowed) in the enhanced look;
        `shadow`: (dx, dy) if this is a drop shadow drawn that far off the
        text (a TrueType font draws it closer: hires.SHADOW_PX)."""
        if text:
            self.ops.append(("text", font, text, x, y, colour, back, max_width, centre, nudge, shadow))

    def raw(self, x, y, w, h):
        if w > 0 and h > 0:
            self.ops.append(("raw", x, y, w, h))

    def cooldown(self, x, y, w, h, frac):
        """(our addition) A box darkened for `frac` (0..1) of the way round,
        clockwise from the top: a hand still resting (the enhanced look only;
        nothing in the 320x200 picture)."""
        if frac and frac > 0:
            self.ops.append(("cooldown", x, y, w, h, frac))

    def pixels(self, points, clip=None):
        if points:
            self.ops.append(("pixels", list(points), clip))


def _is_sheet_key(k) -> bool:
    """(sheet name, (x, y, w, h)[, (sheet w, sheet h)]) - one name for a
    piece of a sheet (320x200 unless its size is given)."""
    return (isinstance(k, tuple) and len(k) in (2, 3) and isinstance(k[0], str) and isinstance(k[1], tuple)
            and len(k[1]) == 4 and all(isinstance(v, int) for v in k[1]))


def _shape_keys(shape):
    key = getattr(shape, "key", None)
    if not key:
        return ()
    alt = getattr(shape, "alt_keys", None) or ()
    return (key,) + tuple(alt)


# -- helpers the drawing code calls (they do nothing unless recording) -------------------

def begin(target=None, scene=None) -> DrawList:
    global current
    current = DrawList(target, scene)
    return current


def end() -> "DrawList | None":
    global current
    out, current = current, None
    return out


def raw(x, y, w, h):
    """Something was written straight into the 320x200 frame (not through
    a recorded primitive): the enhanced picture copies that area as is."""
    if current is not None:
        current.raw(x, y, w, h)


def tag(shape, key, *alt_keys):
    """Name a sprite (as export_assets.py names its file); returns it."""
    if shape is not None:
        shape.key = key
        if alt_keys:
            shape.alt_keys = tuple(alt_keys)
    return shape


# --- Buffers drawn on bit by bit (our addition) ----------------------------------------------
# Character creation's screen and an NPC dialogue's box aren't redrawn each
# frame: things are drawn into them as they happen and stay. A History keeps
# the ops for such a buffer (registered with attach(); the hud primitives
# find it through recorder()), dropping any op a later opaque one covers, so
# the list stays about as long as what's on the screen. Copies between such
# buffers (copy_region) carry the ops along; verify() finds what was written
# without a recorded primitive, so it can be shown as it is (exact, if not
# redrawn).

_histories: dict = {}


def _rect(op):
    """(x1, y1, x2, y2) inclusive that an op draws in, and whether it covers
    all of it; None for an op with no area."""
    kind = op[0]
    if kind == "image":
        _, _k, (w, h, _p, alpha), x, y, _m, clip, fx = op
        r = (x, y, x + w - 1, y + h - 1)
        if clip is not None:
            r = (max(r[0], clip[0]), max(r[1], clip[1]), min(r[2], clip[2] - 1), min(r[3], clip[3] - 1))
        return r, alpha is True and fx is None
    if kind == "fill":
        return op[1:5], True
    if kind == "raw":
        _, x, y, w, h = op
        return (x, y, x + w - 1, y + h - 1), True
    if kind == "text":
        font, text, x, y, back = op[1], op[2], op[3], op[4], op[6]
        r = (x, y, x + len(text) * font.width - 1, y + font.height - 1)
        clip = op[11] if len(op) > 11 else None
        if clip is not None:                   # (cut: only as far as it shows)
            r = (max(r[0], clip[0]), max(r[1], clip[1]), min(r[2], clip[2] - 1), min(r[3], clip[3] - 1))
        return r, back is not None
    if kind == "pixels":
        pts = op[1]
        if not pts:
            return None
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return (min(xs), min(ys), max(xs), max(ys)), False
    return None


def _parts(op) -> list:
    """A text op's pieces as drawn: [(text, x, clip)]."""
    if len(op) > 12 and op[12]:
        return list(op[12])
    return [(op[2], op[3], op[11] if len(op) > 11 else None)]


def _ends(op) -> tuple:
    """Where text that follows a text op on the line would start: at the
    original's fixed widths, or (enhanced graphics) its TrueType font's."""
    import math
    import hud
    font = op[1]
    text, x, _c = _parts(op)[-1]
    out = (x + len(text) * font.width,)
    if hud.TEXT_WIDTH is not None:
        out += (x + math.ceil(hud.text_width(font, text)),)
    return out


def _inside(a, b) -> bool:
    return b[0] <= a[0] and b[1] <= a[1] and a[2] <= b[2] and a[3] <= b[3]


class _Ops(list):
    """A history's ops: appending an opaque op drops the earlier ones it covers."""

    def append(self, op):
        if op[0] == "text":
            # (a line printed in pieces: one piece, so a font of other widths reads on - stepping
            # over the background drawn just for the new piece)
            r = _rect(op)[0]
            j = len(self) - 1
            while j >= 0 and self[j][0] in ("image", "fill") and _rect(self[j]) is not None \
                    and _inside(_rect(self[j])[0], r):
                j -= 1
            last = self[j] if j >= 0 else None
            if (last is not None and last[0] == "text" and last[1] is op[1] and last[4] == op[4]
                    and last[5:7] == op[5:7] and op[3] in _ends(last)
                    and last[8:11] == op[8:11] and last[8] is None):
                c1 = last[11] if len(last) > 11 else None
                c2 = op[11] if len(op) > 11 else None
                merged = last[:2] + (last[2] + op[2],) + last[3:11]
                merged = merged + (None,) * (11 - len(merged))
                clip = None
                if c1 is not None or c2 is not None:     # (cut at the box's edge: the two together)
                    r1 = c1 or _rect(last)[0][:2] + (_rect(last)[0][2] + 1, _rect(last)[0][3] + 1)
                    r2 = c2 or _rect(op)[0][:2] + (_rect(op)[0][2] + 1, _rect(op)[0][3] + 1)
                    clip = (min(r1[0], r2[0]), min(r1[1], r2[1]), max(r1[2], r2[2]), max(r1[3], r2[3]))
                # (the pieces, each where it was drawn with the original's font: replay() draws those)
                parts = _parts(last) + _parts(op)
                op = merged + (clip, parts)
                del self[j]
            if (op[11] if len(op) > 11 else None) is None:
                same = op[1:5]                 # the same letters again (another colour): drawn over exactly
                self[:] = [o for o in self if not (o[0] == "text" and o[1:5] == same)]
        rr = _rect(op)
        if rr is not None and rr[1] and rr[0][2] >= rr[0][0] and rr[0][3] >= rr[0][1]:
            cover = rr[0]
            keep = []
            for o in self:
                r = _rect(o)
                if r is None or not _inside(r[0], cover):
                    keep.append(o)
            self[:] = keep
        list.append(self, op)


class History(DrawList):
    def __init__(self, target):
        super().__init__(target)
        self.ops = _Ops()

    def raw(self, x, y, w, h):
        """(in a history "raw" can't wait for a frame: the pixels are taken now)"""
        self.snapshot(x, y, w, h)

    def snapshot(self, x, y, w, h, key=None):
        x2, y2 = min(320, x + w), min(200, y + h)
        x, y = max(0, x), max(0, y)
        if x2 > x and y2 > y:
            t = self.target
            pix = b"".join(bytes(t[(y + r) * 320 + x:(y + r) * 320 + x2]) for r in range(y2 - y))
            self.image(key, x2 - x, y2 - y, pix, x, y, alpha=True)


def attach(buf, key=None) -> History:
    """Start keeping the ops for a buffer drawn on bit by bit; it starts as
    a picture of what's in it now (named `key`, if it's a sheet to redraw)."""
    h = History(buf)
    _histories[id(buf)] = h
    h.snapshot(0, 0, 320, 200, key)
    return h


def detach(buf) -> None:
    _histories.pop(id(buf), None)


def history(buf) -> "History | None":
    h = _histories.get(id(buf))
    return h if h is not None and h.target is buf else None


def recorder(buf) -> "DrawList | None":
    """Whatever's noting what's drawn into `buf`: the frame being recorded,
    or the buffer's history - or None."""
    if current is not None and buf is current.target:
        return current
    return history(buf) if _histories else None


def _shift(op, dx, dy, clip):
    """An op moved by (dx, dy) and kept inside clip (x1, y1, x2, y2 exclusive);
    None if it can't be (then the caller copies the pixels)."""
    kind = op[0]
    if kind == "image":
        _, keys, src, x, y, mirrored, c, fx = op
        if c is not None:
            c = (max(c[0] + dx, clip[0]), max(c[1] + dy, clip[1]), min(c[2] + dx, clip[2]), min(c[3] + dy, clip[3]))
        else:
            c = clip
        return ("image", keys, src, x + dx, y + dy, mirrored, c, fx)
    if kind == "fill":
        _, x1, y1, x2, y2, col = op
        x1, y1 = max(x1 + dx, clip[0]), max(y1 + dy, clip[1])
        x2, y2 = min(x2 + dx, clip[2] - 1), min(y2 + dy, clip[3] - 1)
        return ("fill", x1, y1, x2, y2, col) if x2 >= x1 and y2 >= y1 else ()
    if kind == "text":
        r = _rect(op)[0]
        r = (r[0] + dx, r[1] + dy, r[2] + dx, r[3] + dy)
        op = tuple(op) + (None,) * (13 - len(op))
        c = op[11]
        if c is not None:
            c = (c[0] + dx, c[1] + dy, c[2] + dx, c[3] + dy)
        if not _inside(r, (clip[0], clip[1], clip[2] - 1, clip[3] - 1)) or c is not None:
            base = c if c is not None else (r[0], r[1], r[2] + 1, r[3] + 1)
            c = (max(base[0], clip[0]), max(base[1], clip[1]), min(base[2], clip[2]), min(base[3], clip[3]))
            if c[2] <= c[0] or c[3] <= c[1]:
                return ()
        centre = op[8]
        if centre is not None:
            centre = (centre[0] + dx, centre[1])
        parts = op[12] if len(op) > 12 else None
        if parts:
            parts = [(t, px + dx, None if pc is None else (pc[0] + dx, pc[1] + dy, pc[2] + dx, pc[3] + dy))
                     for t, px, pc in parts]
        return op[:3] + (op[3] + dx, op[4] + dy) + op[5:8] + (centre,) + op[9:11] + (c, parts)
    if kind == "pixels":
        pts = [(x + dx, y + dy, c) for x, y, c in op[1]
               if clip[0] <= x + dx < clip[2] and clip[1] <= y + dy < clip[3]]
        return ("pixels", pts, None) if pts else ()
    return None


def copy_region(src, sx, sy, dst, dx, dy, w, h) -> None:
    """Note a copy of (sx, sy, w, h) of `src` to (dx, dy) in `dst` (call it
    before or after copying the pixels - with the source as it was). The
    source's ops carry over if it has a history and they show it exactly
    there; otherwise the pixels go over as a picture."""
    hd = recorder(dst)
    if hd is None or w <= 0 or h <= 0:
        return
    w, h = min(w, 320 - sx, 320 - dx), min(h, 200 - sy, 200 - dy)
    hs = history(src) if not (current is not None and src is current.target) else None
    region = (sx, sy, sx + w - 1, sy + h - 1)
    moved = None
    if hs is not None and verify(hs.ops, src, region) == []:
        moved = []
        clip = (dx, dy, dx + w, dy + h)
        for op in list(hs.ops):
            r = _rect(op)
            if r is None or r[0][2] < region[0] or r[0][0] > region[2] or r[0][3] < region[1] or r[0][1] > region[3]:
                continue
            o = _shift(op, dx - sx, dy - sy, clip)
            if o is None:
                moved = None
                break
            if o:
                moved.append(o)
    if moved is None:
        pix = b"".join(bytes(src[(sy + r) * 320 + sx:(sy + r) * 320 + sx + w]) for r in range(h))
        hd.image(None, w, h, pix, dx, dy, alpha=True)
        return
    hd.fill(dx, dy, dx + w - 1, dy + h - 1, 0)        # (the area's cleared first, as the copy does)
    for o in moved:
        hd.ops.append(o)


# --- Checking a list against the picture -----------------------------------------------------

def replay(ops, frame, size=(320, 200), region=None) -> bytearray:
    """The ops drawn at the original size (palette indices): what the
    enhanced picture shows, before redrawn pictures and fonts. `region`
    (x1, y1, x2, y2 inclusive): only that part need be right (quicker)."""
    W, H = size
    out = bytearray(W * H)
    rx1, ry1, rx2, ry2 = (0, 0, W, H) if region is None else (region[0], region[1], region[2] + 1, region[3] + 1)
    for op in ops:
        kind = op[0]
        if kind == "image":
            _, _k, (w, h, pix, alpha), x, y, mirrored, clip, _fx = op
            cx1, cy1, cx2, cy2 = clip if clip is not None else (0, 0, W, H)
            cx1, cy1 = max(round(cx1), 0, rx1, x), max(round(cy1), 0, ry1)
            cx2, cy2 = min(round(cx2), W, rx2, x + w), min(round(cy2), H, ry2)
            if cx2 <= cx1 or cy2 <= cy1:
                continue
            for r in range(max(0, cy1 - y), min(h, cy2 - y)):
                yy = y + r
                row = pix[r * w:(r + 1) * w]
                if mirrored:
                    row = row[::-1]
                m = None
                if isinstance(alpha, (bytes, bytearray)):
                    m = alpha[r * w:(r + 1) * w]
                    if mirrored:
                        m = m[::-1]
                o = yy * W
                if alpha is True:                    # (fast: a whole row at once)
                    a, b = max(x, cx1), min(x + w, cx2)
                    if b > a:
                        out[o + a:o + b] = row[a - x:b - x]
                    continue
                for col in range(cx1 - x, cx2 - x):
                    xx = x + col
                    c = row[col]
                    if alpha is True or (m is not None and m[col]) or (alpha is None and c):
                        out[o + xx] = c
        elif kind == "fill":
            _, x1, y1, x2, y2, c = op
            x1, y1, x2, y2 = max(0, x1, rx1), max(0, y1, ry1), min(W - 1, x2, rx2 - 1), min(H - 1, y2, ry2 - 1)
            for yy in range(y1, y2 + 1):
                out[yy * W + x1:yy * W + x2 + 1] = bytes([c]) * (x2 - x1 + 1)
        elif kind == "text":
            font, y, colour, back = op[1], op[4], op[5], op[6]
            whole = op[11] if len(op) > 11 else None
            saved = globals()["current"]
            globals()["current"] = None
            try:
                for text, x, clip in _parts(op):
                    clip = clip if clip is not None else whole
                    target = bytearray(out) if clip is not None else out
                    font.draw(target, text, x, y, colour, back)
                    if clip is not None:
                        cx1, cy1, cx2, cy2 = max(0, clip[0]), max(0, clip[1]), min(W, clip[2]), min(H, clip[3])
                        for yy in range(cy1, cy2):
                            out[yy * W + cx1:yy * W + cx2] = target[yy * W + cx1:yy * W + cx2]
            finally:
                globals()["current"] = saved
        elif kind == "raw":
            _, x, y, w, h = op
            for r in range(max(0, y), min(H, y + h)):
                a, b = r * W + max(0, x), r * W + min(W, x + w)
                out[a:b] = frame[a:b]
        elif kind == "pixels":
            _, pts, clip = op
            for x, y, c in pts:
                if 0 <= x < W and 0 <= y < H:
                    out[y * W + x] = c
    return out


TILE = 8


def verify(ops, frame, region=None, size=(320, 200)) -> list:
    """The TILE x TILE squares (x, y, w, h) inside `region` (x1, y1, x2, y2
    inclusive; default all) where the ops don't give the frame's pixels."""
    W, H = size
    got = replay(ops, frame, size, region)
    x1, y1, x2, y2 = region if region is not None else (0, 0, W - 1, H - 1)
    bad = []
    for ty in range(y1 - y1 % TILE, y2 + 1, TILE):
        for tx in range(x1 - x1 % TILE, x2 + 1, TILE):
            ax, ay = max(tx, x1), max(ty, y1)
            bx, by = min(tx + TILE - 1, x2), min(ty + TILE - 1, y2)
            for yy in range(ay, by + 1):
                a, b = yy * W + ax, yy * W + bx + 1
                if got[a:b] != frame[a:b]:
                    bad.append((ax, ay, bx - ax + 1, by - ay + 1))
                    break
    return bad
