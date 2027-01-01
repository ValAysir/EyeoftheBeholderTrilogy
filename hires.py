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
hires.py - The enhanced graphics: the play screen drawn again at a higher
resolution, with redrawn pictures where there are any. (our addition)

How it works
------------
While the game builds a frame, drawlist.py notes everything drawn, in
order, by the name each picture has in export_assets.py's export. The
Compositor here draws that list again, `scale` times bigger (6: 1920x1200):

  * a picture is looked for in the hi-res folder under its name, e.g.
    walls/BRICK/set01_d1_front.png (also .webp, .jpg). Any size works: it
    is stretched to fill the original's place (draw at 6x the original's
    size for a 1:1 fit). A picture can also come from a redrawn sheet
    (ui/sheets/INVENT_CPS.png is cut where the original is).
  * otherwise the original picture is enlarged: "sharp" (big square
    pixels) or "smooth" (Scale2x, which rounds off the stairs, then
    resized smoothly the rest of the way);
  * boxes and bars are filled at full resolution, text is drawn with the
    original font's letters enlarged (or with a redrawn font sheet,
    ui/fonts/FONT6_glyphs_16_per_row.png);
  * distant monsters are shaded and hit monsters flash as in the original,
    on redrawn pictures too.

With no hi-res folder, scale 1 and "sharp", the result is the original
frame pixel for pixel (tests/test_hires.py checks that).

The drawing itself goes through a small Backend (hires_pygame.py for the
game, hires_pillow.py for tools and tests), so this file needs neither.
"""

from __future__ import annotations

import os
from pathlib import Path

EXTENSIONS = (".png", ".webp", ".jpg", ".jpeg", ".bmp", ".tga")
FONT_EXTENSIONS = (".ttf", ".otf")
# A hand resting after it's been used (enhanced graphics, our addition): a
# darkness over it that sweeps away clockwise from twelve o'clock as the
# hand gets ready, in place of the original's dithered grey.
COOLDOWN_RGB, COOLDOWN_ALPHA = (0, 0, 0), 150


def cooldown_polygon(x, y, w, h, frac, step_deg: float = 3.0):
    """The part of the box (x, y, w, h) still dark with `frac` (0..1) of the
    rest to go: a wedge from the centre, from (1 - frac) of the way round
    (clockwise from the top) back to the top; [] if nothing's left."""
    import math
    if frac <= 0:
        return []
    frac = min(1.0, frac)
    cx, cy = x + w / 2, y + h / 2
    hw, hh = w / 2, h / 2

    def edge(deg):                     # where a ray from the centre leaves the box
        a = math.radians(deg)
        dx, dy = math.sin(a), -math.cos(a)
        k = min(hw / abs(dx) if abs(dx) > 1e-12 else float("inf"),
                hh / abs(dy) if abs(dy) > 1e-12 else float("inf"))
        return cx + dx * k, cy + dy * k

    corner = math.degrees(math.atan2(hw, hh))          # the top-right corner's angle
    corners = (corner, 180 - corner, 180 + corner, 360 - corner)
    start = (1 - frac) * 360
    angles = {start, 360.0}
    angles.update(a for a in corners if a > start)     # (so the box's edges stay straight)
    a = math.ceil(start / step_deg) * step_deg
    while a < 360:
        angles.add(a)
        a += step_deg
    return [(cx, cy)] + [edge(a) for a in sorted(angles)]


# A drop shadow under TrueType text sits this many screen pixels off the
# letters (the original's is one of its pixels - a gap at 6x with a smooth font).
SHADOW_PX = 2

# A TrueType replacement for a font (ui/fonts/FONT6.ttf) is drawn this many
# times the original's cell height (em size), its capitals centred on where
# the original's are; text wider than the original's is squeezed to fit.
TTF_EM = 0.8
SHADE_COLOUR = 12           # distant monsters fade towards this colour (grey_fade_table)
SHADE_STEP = 85 // 2 * 2 / 256   # ... about a third of the way per step


# Parts of the play screen (PLAYFLD.CPS) that can be redrawn on their own,
# drawn over the (redrawn or original) whole: name -> places (x, y, w, h).
PLAYFIELD_PARTS = {
    "ui/playfield/arrows": ((2, 127, 65, 35),),
    "ui/playfield/compass": ((72, 122, 100, 46),),
    "ui/playfield/message_bar": ((2, 176, 287, 24),),
    "ui/playfield/camp_button": ((288, 176, 32, 24),),
    "ui/playfield/info_bar": ((2, 176, 318, 24),),          # message bar and CAMP together
    "ui/playfield/empty_box": ((184, 2, 64, 50), (256, 2, 64, 50), (184, 54, 64, 50), (256, 54, 64, 50)),
}
# Drawn over the 3D view (its size; see-through in the middle).
VIEW_FRAME = "ui/playfield/view_frame"


# --- The hi-res folder ----------------------------------------------------------------------

DYNAMIC: dict = {}      # (our addition) pictures made while playing, by key: a Sega CD scene's last picture (segacut.py)


# (our addition) Places a picture may also be put in: character creation's backdrop among the other whole screens
ALSO = {f"screens/{n}_cps": f"ui/sheets/{n}_cps" for n in ("chargen", "chargenb")}


class Pack:
    """Redrawn pictures, found by name: the path under the folder, without
    its extension, in any case, with / between folders. Several folders
    can be given; the first that has a picture wins."""

    def __init__(self, folders=(), reserved=None):
        if reserved is None:                           # (trilogy build) hires/eob1, hires/common ...
            import games
            reserved = set(games.REGISTRY) | {games.HIRES_COMMON}
        self.folders = [Path(f) for f in folders if f]
        self.files: dict[str, Path] = {}
        import games
        borrowed: list[Path] = []                      # (E12) a later game's folder borrows EOB1's beside it:
        for folder in self.folders:                    # its pictures under "eob1/..." - only a picture tagged
            name = folder.name.lower()                 # with such a name (drawlist.tag's alt keys: an icon
            other = folder.parent / "eob1"             # both games share) uses them
            if name in games.REGISTRY and name != "eob1" and other.is_dir() and other not in borrowed:
                borrowed.append(other)
        for other in reversed(borrowed):
            self.files.update({f"{other.name.lower()}/{k}": v for k, v in self._walk(other, reserved).items()})
        for folder in reversed(self.folders):          # (earlier folders win)
            if not folder.is_dir():
                continue
            self.files.update(self._walk(folder, reserved))

    @staticmethod
    def _walk(folder: Path, reserved) -> dict:
        """A folder's pictures and fonts: {name: path} (a game's own folders under it left out)."""
        found: dict[str, tuple[float, Path]] = {}
        for root, dirs, names in os.walk(folder):
            if Path(root) == folder:                   # (the games' own folders aren't pictures of this one)
                dirs[:] = [d for d in dirs if d.lower() not in reserved]
            for n in names:
                stem, ext = os.path.splitext(n)
                if ext.lower() not in EXTENSIONS + FONT_EXTENSIONS:
                    continue
                if ext.lower() in FONT_EXTENSIONS:
                    stem += "#font"
                path = Path(root) / n
                rel = (Path(root) / stem).relative_to(folder).as_posix().lower()
                try:
                    when = path.stat().st_mtime
                except OSError:
                    continue
                if rel not in found or when > found[rel][0]:   # the same name twice: the newest
                    found[rel] = (when, path)
        for other, key in ALSO.items():                # (our addition) a picture under its other name
            if other in found:
                found.setdefault(key, found[other])
        return {k: v[1] for k, v in found.items()}

    def find(self, key: str) -> Path | None:
        return (self.files.get(key.lower()) or DYNAMIC.get(key.lower())) if key else None

    def find_font(self, key: str) -> Path | None:
        """A .ttf/.otf under that name (e.g. "ui/fonts/FONT6")."""
        return self.files.get(key.lower() + "#font") if key else None

    def __len__(self):
        return len(self.files)


# --- Enlarging the original pictures ---------------------------------------------------------

def scale2x(px: list, w: int, h: int) -> list:
    """Scale2x (EPX) on a list of pixel values (anything comparable):
    doubles the size, rounding off diagonal stairs. (Pygame has it built
    in; hires_pillow.py uses this.)"""
    out = [0] * (w * h * 4)
    W = w * 2
    for y in range(h):
        row = y * w
        up = row - w if y else row
        down = row + w if y < h - 1 else row
        for x in range(w):
            e = px[row + x]
            b = px[up + x]
            hh = px[down + x]
            d = px[row + x - 1] if x else e
            f = px[row + x + 1] if x < w - 1 else e
            o = (y * 2) * W + x * 2
            if b != hh and d != f:
                out[o] = d if d == b else e
                out[o + 1] = f if b == f else e
                out[o + W] = d if d == hh else e
                out[o + W + 1] = f if hh == f else e
            else:
                out[o] = out[o + 1] = out[o + W] = out[o + W + 1] = e
    return out


def smooth_steps(factor: int) -> int:
    """How many Scale2x passes "smooth" enlarging uses before resizing the
    rest of the way (6 -> 2 passes = 4x, then smoothly to 6x)."""
    n = 0
    while 2 ** (n + 1) <= factor:
        n += 1
    return n


# --- The compositor --------------------------------------------------------------------------

def _clip_rect(clip, scale, size):
    w, h = size
    if clip is None:
        return (0, 0, w, h)
    x1, y1, x2, y2 = clip
    return (max(0, round(x1 * scale)), max(0, round(y1 * scale)), min(w, round(x2 * scale)),
            min(h, round(y2 * scale)))


# (our addition) How wide the frame of a picture cut in nine is (a fraction of its
# shorter side): the stone of the blue buttons and windows (hud.STONE_*).
NINE_EDGE = {"ui/layout/button": 0.08, "ui/layout/window": 0.06}
NINE_EDGE_DEFAULT = 0.07


# (our addition) View -> Enhanced UI: the 3D view's pictures - these families of names, only
# ever drawn there (the item icons excepted: the inventory's) - drawn from the original.
ORIGINAL_VIEW = False                     # (set by game.py for Enhanced UI)
VIEW_FAMILIES = ("walls/", "monsters/", "items/")
NOT_VIEW = ("items/icons",)


def in_view(keys) -> bool:
    """Is a picture (its names) one of the 3D view's?"""
    k = keys[0] if keys else None
    return isinstance(k, str) and k.startswith(VIEW_FAMILIES) and not k.startswith(NOT_VIEW)


class Compositor:
    """Draws a drawlist.DrawList `scale` times bigger with a Backend."""

    def __init__(self, backend, pack: Pack | None = None, scale: int = 6, smooth: bool = False):
        self.original_view = ORIGINAL_VIEW       # (Enhanced UI: the view's pictures the original's)
        self.b = backend
        self.pack = pack or Pack()
        self.scale = scale
        self.smooth = smooth
        self._loaded = {}        # path -> picture
        self._fitted = {}        # (key, w, h, mirrored, fx, palette) -> picture
        self._views = {}         # a wallview.py view -> (picture, x, y) or None
        self._enlarged = {}      # (pixels..., palette, mirrored) -> picture
        self._prepared = {}      # (performance) id(picture) -> (picture, prepared, dx, dy)
        self._glyphs = {}
        self.used: set[str] = set()       # names drawn from the hi-res folder
        self.missing: set[str] = set()    # names drawn from the original (no redraw yet)

    # -- pictures --
    def _load(self, path):
        pic = self._loaded.get(path)
        if pic is None:
            try:
                pic = self.b.load(path)
            except Exception as exc:                   # a broken file: use the original
                print(f"[hires] can't read {path}: {exc}")
                pic = False
            self._loaded[path] = pic
        return pic or None

    def _redrawn(self, keys, w, h):
        """The first redrawn picture for these names, fitted to w x h
        (original pixels; the result is scale times bigger) - or None."""
        for k in keys:
            if isinstance(k, tuple) and k[1:2] == ("9",):   # (our addition) a picture cut in nine
                path = self.pack.find(k[0])
                pic = self._load(path) if path is not None else None
                if pic is not None:
                    return k, pic
                continue
            if isinstance(k, tuple):                  # a piece of a sheet
                sheet, (sx, sy, sw, sh) = k[0], k[1]
                full_w, full_h = k[2] if len(k) > 2 else (320, 200)
                path = self.pack.find(sheet)
                if path is None:
                    continue
                pic = self._load(path)
                if pic is None:
                    continue
                pw, ph = self.b.size(pic)
                fx_, fy_ = pw / full_w, ph / full_h
                rect = (round(sx * fx_), round(sy * fy_), max(1, round(sw * fx_)), max(1, round(sh * fy_)))
                return k, self.b.crop(pic, rect)
            path = self.pack.find(k + "_own") or self.pack.find(k)     # (_own: wallview.py)
            if path is not None:
                pic = self._load(path)
                if pic is not None:
                    return k, pic
        return None, None

    def _fit(self, keys, w, h, mirrored, fx, palette):
        ck = (keys, w, h, mirrored, fx, id(palette))
        if ck in self._fitted:
            return self._fitted[ck]
        key, pic = self._redrawn(keys, w, h)
        if pic is not None:
            s = self.scale
            if isinstance(key, tuple) and key[1:2] == ("9",):
                pic = self._nine(pic, w * s, h * s, NINE_EDGE.get(key[0], NINE_EDGE_DEFAULT))
            elif fx and len(fx) > 2 and round(fx[2] * s) < w * s:   # (a shrunk sprite: not over its padding)
                part = self.b.scale(pic, max(1, round(fx[2] * s)), h * s, True)
                pic = self.b.new_clear(w * s, h * s)
                self.b.blit(pic, part, 0, 0, (0, 0, w * s, h * s))
            else:
                pic = self.b.scale(pic, w * s, h * s, True)
            if mirrored:
                pic = self.b.flip(pic)
            if fx:
                if fx[0] == "shade":
                    pic = self.b.blend_towards(pic, palette[SHADE_COLOUR],
                                               1 - (1 - SHADE_STEP) ** fx[1])
                elif fx[0] == "flash":                 # one flat colour, as the original
                    pic = self.b.silhouette(pic, palette[fx[1]])
            self.used.add(key if isinstance(key, str) else key[0])
        self._fitted[ck] = pic
        return pic

    def _wall_view(self, keys, view):
        """(our addition) A wall, decoration or door seen from further off or from
        the side, made from its redrawn front (wallview.py): (picture, x, y), or
        None: no such picture, or the piece has one of its own (NAME_own)."""
        if view in self._views:
            return self._views[view]
        got, key = None, view[1]
        path = self.pack.find(key) if not self.original_view else None
        if view[0] == "under" and keys and self.pack.find(keys[0]):
            path = None                            # (the party's own square: its own picture first)
        own = keys and isinstance(keys[0], str) and keys[0] != key and self.pack.find(keys[0] + "_own")
        if path is not None and not own:
            pic = self._load(path)
            if pic is not None:
                import wallview
                got = wallview.make(self.b, pic, view, self.scale) or (self.b.new_clear(1, 1), 0, 0)
                self.used.add(key)
        self._views[view] = got
        return got

    def _nine(self, pic, w, h, edge):
        """(our addition) pic made w x h without stretching its frame: cut in
        nine (`edge`: the frame's width, a fraction of its shorter side), its
        corners scaled as one, its edges stretched along, its middle scaled
        to cover the rest (cropped, not squashed)."""
        pw, ph = self.b.size(pic)
        e = max(1, round(min(pw, ph) * edge))
        k = min(w / pw, h / ph)
        f = max(1, min(round(e * k), w // 2, h // 2))     # the frame's width here
        out = self.b.new_clear(w, h)
        sx, sy = (0, e, pw - e, pw), (0, e, ph - e, ph)
        dx, dy = (0, f, w - f, w), (0, f, h - f, h)
        for j in range(3):
            for i in range(3):
                cw, chh = dx[i + 1] - dx[i], dy[j + 1] - dy[j]
                src = (sx[i], sy[j], sx[i + 1] - sx[i], sy[j + 1] - sy[j])
                if cw <= 0 or chh <= 0 or src[2] <= 0 or src[3] <= 0:
                    continue
                if i == 1 and j == 1:                  # the middle: covered, cropped centred
                    c = max(cw / src[2], chh / src[3])
                    tw, th = max(cw, round(src[2] * c)), max(chh, round(src[3] * c))
                    piece = self.b.scale(self.b.crop(pic, src), tw, th, True)
                    piece = self.b.crop(piece, ((tw - cw) // 2, (th - chh) // 2, cw, chh))
                else:
                    piece = self.b.scale(self.b.crop(pic, src), cw, chh, True)
                self.b.blit(out, piece, dx[i], dy[j], (0, 0, w, h))
        return out

    def _enlarge(self, src, mirrored, palette):
        w, h, pixels, alpha = src
        ck = (w, h, pixels, alpha if not isinstance(alpha, bytes) else hash(alpha), mirrored, id(palette))
        pic = self._enlarged.get(ck)
        if pic is None:
            pic = self.b.enlarge(self.b.from_indexed(pixels, w, h, palette, alpha), self.scale, self.smooth)
            if mirrored:
                pic = self.b.flip(pic)
            if len(self._enlarged) > 4000:
                self._enlarged.clear()
            self._enlarged[ck] = pic
        return pic

    def _put(self, out, pic, x, y, clip):
        """Blit a cached picture, drawn from its prepared form (the backend's
        prepare: only the part that shows, opaque ones copied straight)."""
        prep = getattr(self.b, "prepare", None)
        if prep is None:
            self.b.blit(out, pic, x, y, clip)
            return
        entry = self._prepared.get(id(pic))
        if entry is None or entry[0] is not pic:       # (the entry holds pic: its id can't be reused)
            if len(self._prepared) > 6000:
                self._prepared.clear()
            entry = self._prepared[id(pic)] = (pic, *prep(pic))
        if entry[1] is not None:
            self.b.blit(out, entry[1], x + entry[2], y + entry[3], clip)

    # -- the frame --
    def compose(self, ops, frame: bytes, palette, size=(320, 200), clear: bool = False):
        """Draw `ops` (a DrawList's) into a new picture `scale` times the
        size of the frame. `frame` (the finished 320x200 picture) supplies
        the "raw" areas. `clear`: on a see-through picture (a layer)."""
        s = self.scale
        out = self.b.new_clear(size[0] * s, size[1] * s) if clear else self.b.new(size[0] * s, size[1] * s)
        full = (0, 0, size[0] * s, size[1] * s)
        for op in ops:
            kind = op[0]
            if kind == "image":
                _, keys, src, x, y, mirrored, clip, fx = op
                w, h = src[0], src[1]
                if fx and fx[0] == "wall":             # (our addition) made from its wall's front picture
                    got = self._wall_view(keys, fx[1])
                    if got is not None:
                        self._put(out, got[0], got[1], got[2], _clip_rect(clip, s, (size[0] * s, size[1] * s)))
                        continue
                    if not w:
                        continue
                    fx = None
                if fx and fx[0] == "nudge":            # (our addition) moved by a fraction of a pixel
                    x, y, fx = x + fx[1], y + fx[2], None
                kept = self.original_view and in_view(keys)
                pic = self._fit(keys, w, h, mirrored, fx, palette) if keys and not kept else None
                if pic is None:
                    if keys and not kept:
                        self.missing.add(keys[0] if isinstance(keys[0], str) else keys[0][0])
                    pic = self._enlarge(src, mirrored, palette)
                self._put(out, pic, round(x * s), round(y * s), _clip_rect(clip, s, (size[0] * s, size[1] * s)))
            elif kind == "fill":
                _, x1, y1, x2, y2, c = op
                self.b.fill(out, (x1 * s, y1 * s, (x2 - x1 + 1) * s, (y2 - y1 + 1) * s), palette[c], full)
            elif kind == "text":
                self._text(out, op, palette)
            elif kind == "raw":
                _, x, y, w, h = op
                x2, y2 = min(x + w, size[0]), min(y + h, size[1])
                x, y = max(0, x), max(0, y)
                if x2 <= x or y2 <= y:
                    continue
                w, h = x2 - x, y2 - y
                pixels = b"".join(frame[(y + r) * size[0] + x:(y + r) * size[0] + x + w] for r in range(h))
                self._put(out, self._enlarge((w, h, pixels, True), False, palette), x * s, y * s, full)
            elif kind == "pixels":
                _, points, clip = op
                c = _clip_rect(clip, s, (size[0] * s, size[1] * s))
                for x, y, colour in points:
                    self.b.fill(out, (x * s, y * s, s, s), palette[colour], c)
            elif kind == "cooldown":
                _, x, y, w, h, frac = op
                pts = cooldown_polygon(x * s, y * s, w * s, h * s, frac)
                if pts:
                    self.b.shade_polygon(out, pts, COOLDOWN_RGB, COOLDOWN_ALPHA)
        return out

    def _text(self, out, op, palette):
        _, font, text, x, y, colour, back, _mw = op[:8]
        centre = op[8] if len(op) > 8 else None
        s = self.scale
        dy = round(op[9] * s) if len(op) > 9 else 0
        full = self.b.size(out)
        clip = op[11] if len(op) > 11 else None
        full = _clip_rect(clip, s, full) if clip is not None else (0, 0, full[0], full[1])
        if back is not None:
            self.b.fill(out, (x * s, y * s, len(text) * font.width * s, font.height * s), palette[back], full)
        ttf = self.pack.find_font(f"ui/fonts/{font.name}") if font.name else None
        if ttf is not None:
            pic = self._ttf_text(ttf, font, text, colour, palette)
            if pic is not None:
                pic, top = pic
                w = self.b.size(pic)[0]
                px = round((centre[0] + centre[1] / 2) * s - w / 2) if centre else x * s
                shadow = op[10] if len(op) > 10 else None
                if shadow:                         # a drop shadow: just off the letters, not a whole pixel
                    sx, sy = shadow
                    px += sx * (SHADOW_PX - s)
                    dy += sy * (SHADOW_PX - s)
                self.b.blit(out, pic, px, y * s - top + dy, full)
                self.used.add(f"ui/fonts/{font.name}")
                return
        for i, ch in enumerate(text):
            c = ord(ch)
            pic = self._glyph(font, c, colour, palette)
            if pic is not None:
                self.b.blit(out, pic, (x + i * font.width) * s, y * s + dy, full)

    def text_width(self, font, text):
        """(our addition) How wide a line comes out in the font's TrueType
        replacement, in the original's pixels; None without one."""
        path = self.pack.find_font(f"ui/fonts/{font.name}") if font.name else None
        if path is None:
            return None
        try:
            px = self.b.text_length(path, max(4, round(font.height * self.scale * TTF_EM * getattr(font, "em", 1.0))),
                                    text.rstrip())
        except Exception:
            return None
        return min(len(text) * font.width, px / self.scale + 1)

    def _ttf_text(self, path, font, text, colour, palette):
        """A whole line in the TrueType font: (picture, how far above the
        line's top it starts), squeezed if wider than the original's."""
        em = TTF_EM * getattr(font, "em", 1.0)
        ck = ("ttf", str(path), text, colour, id(palette), font.width, font.height, em)
        if ck not in self._glyphs:
            s = self.scale
            try:
                pic, cap_top, cap_h = self.b.text(path, max(4, round(font.height * s * em)), text.rstrip(),
                                                  palette[colour])
            except Exception as exc:
                print(f"[hires] font {path}: {exc}")
                self.pack.files.pop(f"ui/fonts/{font.name}#font".lower(), None)
                self._glyphs[ck] = None
                return None
            # centre the capitals on the original's (its "H" rows)
            rows = [i for i, bits in enumerate(font.glyph(ord("H"))) if bits]
            o_top, o_h = (rows[0], rows[-1] - rows[0] + 1) if rows else (0, font.height)
            cap_top -= round(o_top * s + (o_h * s - cap_h) / 2)
            w, h = self.b.size(pic)
            room = len(text) * font.width * s
            if w > room > 0:
                pic, w = self.b.scale(pic, room, h, True), room
            self._glyphs[ck] = (pic, cap_top) if w else None
        return self._glyphs[ck]

    def _glyph(self, font, c, colour, palette):
        ck = (font.name, id(font), c, colour, id(palette))
        if ck in self._glyphs:
            return self._glyphs[ck]
        pic = None
        rows = font.glyph(c)
        if rows and any(rows):
            sheet = f"ui/fonts/{font.name}_glyphs_16_per_row"
            cw, ch = font.width + 2, font.height + 2
            n = len(font.offsets)
            sheet_w, sheet_h = 16 * cw, ((n + 15) // 16) * ch
            path = self.pack.find(sheet)
            redrawn = self._load(path) if path is not None else None
            if redrawn is not None:
                pw, ph = self.b.size(redrawn)
                fx_, fy_ = pw / sheet_w, ph / sheet_h
                gx, gy = (c % 16) * cw + 1, (c // 16) * ch + 1
                piece = self.b.crop(redrawn, (round(gx * fx_), round(gy * fy_),
                                              max(1, round(font.width * fx_)), max(1, round(font.height * fy_))))
                pic = self.b.colorize(self.b.scale(piece, font.width * self.scale, font.height * self.scale, True),
                                      palette[colour])
                self.used.add(sheet)
            else:
                mask = bytes(1 if bits & (0x80 >> col) else 0 for bits in rows for col in range(font.width))
                pic = self._enlarge((font.width, len(rows), bytes([colour]) * len(mask), mask), False, palette)
        self._glyphs[ck] = pic
        return pic
