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
aesop.hires - (EOB3 step E3-8c) View → Enhanced for EOB3: a redrawn picture where EOB3's own
shows, wherever the player has made one.

- Replacements: the pictures in the hi-res folders (hires/eob3, hires/common), found by the
  EOB3 export's names (export_eob3.key_for: eob3/monsters/sword_wraith/00, a shared face
  under common/...); loaded once, scaled once per size.
- track(screen, reps): the screen keeps, for each pixel, which picture with a replacement
  drew it (Screen.owner / stamps); whatever draws over it later takes it back. With no
  replacement files nothing is kept and nothing extra runs.
- Composer: after the frame is on the canvas, each picture's replacement scaled to the
  picture's place and drawn through the pixels that picture still owns - a part another
  drawing covers stays covered. draw(target, src, dst) maps a part of the game's screen
  (src, in 320x200) onto a rectangle of the target (dst): the whole frame in the classic
  layout, each piece in the wide one.
"""
from __future__ import annotations

from pathlib import Path

W, H = 320, 200
VIEW_W, VIEW_H = 176, 120                    # EOB3's 3D view: (0, 0) - (175, 119)


# (step 110) EOB3's UI in the common pieces EOB1/2's enhanced view uses (hires/common/ui), where
# no EOB3 redraw of its own is found: a party box is "Character display" 0; the arrow pad and
# CAMP are painted into "Backdrop" 0 - its replacement is see-through but for them, at their
# places (measured from the backdrop), so the composer shows them only through the backdrop's
# pixels still on screen.
COMMON_UI = {("Character display", 0): "ui/hud/box"}
COMMON_OVERLAYS = {("Backdrop", 0): (("ui/playfield/arrows", (117, 125, 61, 36)),
                                     ("ui/playfield/camp_button", (289, 178, 31, 22)))}


# (step 111) EOB3's fonts drawn in the common ones in the enhanced views, as EOB1/2's FONT6 /
# FONT8 (the Ornate and Temple fonts as they are)
TEXT_FONTS = {"6x8 font": "ui/fonts/FONT6", "8x8 font": "ui/fonts/FONT8"}
NAME_BOXES = [(183 + 72 * c, 1 + 52 * r, 65) for r in range(3) for c in range(2)]   # (x, y, width)
NAME_COLOUR = (0, 0, 0)                          # (black, centred: as EOB1/2's enhanced boxes)


def name_box(run):
    """The party box whose name a line is (printed in its name band), else None."""
    x0, y0, x1, y1 = run.win
    for bx, by, bw in NAME_BOXES:
        if x0 == bx + 2 and y0 == by + 2 and y1 - y0 <= 8:
            return bx, by, bw
    return None


def hp_label(run) -> bool:
    """A party box's "HP" (not drawn: the bar is enough, as EOB1/2's enhanced boxes)."""
    return run.text.strip() == "HP" and any(run.win[0] == bx + 2 and by + 30 <= run.win[1] <= by + 40
                                             for bx, by, _ in NAME_BOXES)


class Replacements:
    def __init__(self, res, dirs, smooth: bool = False) -> None:
        import hires as pictures                      # (the EOB1/2 enhanced view's finder)
        self.res = res
        self.pack = pictures.Pack([Path(d) for d in dirs], reserved=set())
        for d in dirs:                            # (step 111) EOB1's and EOB2's pictures beside EOB3's,
            d = Path(d)                           # for the icons EOB3 shares with them (aesop.icons3)
            if d.name.lower() != "eob3":
                continue
            for game in ("eob2", "eob1"):
                other = d.parent / game
                if other.is_dir():
                    for k, v in pictures.Pack._walk(other, set()).items():
                        self.pack.files.setdefault(f"{game}/{k}", v)
        self.active = len(self.pack) > 0
        self.smooth = smooth
        self.original_view = False                # (Enhanced UI: none inside the 3D view)
        self.faces = True                         # (Portraits: Original - no redrawn faces)
        self._has: dict[tuple, Path | None] = {}
        self._pals = None
        self._loaded: dict[Path, object] = {}
        self._scaled: dict[tuple, object] = {}
        self.text_fonts: dict = {}                # (step 111) font resource -> common .ttf (track)

    def key(self, num: int, index: int) -> str | None:
        """The export's name for shape `index` of resource `num` (without eob3/ or common/,
        as the folders are searched)."""
        import export_eob3
        from aesop.bitmap import Shapes
        if self._pals is None:
            self._pals = export_eob3._pals(self.res)
        try:
            name = self.res.name(num) or f"resource {num}"
            count = Shapes(self.res.entry(num).data).count
        except Exception:                          # noqa: BLE001 (not a shape table)
            return None
        k = export_eob3.key_for(name, count, index, self._pals)
        return k.split("/", 1)[1]

    def path(self, num: int, index: int) -> Path | None:
        if not self.active:
            return None
        k = (num, index)
        if k not in self._has:
            key = self.key(num, index)
            if key and not self.faces and key.startswith("portraits/"):
                key = None
            found = self.pack.find(key) if key else None
            if found is None:                      # (step 110) the common piece for EOB3's own UI
                alias = COMMON_UI.get((self.res.name(num), index))
                found = self.pack.find(alias) if alias else None
            if found is None and self.res.name(num) == "Icons":    # (step 111) EOB1/2's look-alike
                from aesop import icons3
                alias = icons3.key(index)
                found = self.pack.find(alias) if alias else None
            self._has[k] = found
        return self._has[k]

    def overlays(self, num: int, index: int) -> list:
        """(step 110) [(path, (x, y, w, h) in the picture)] - common pieces painted at places in
        one of EOB3's own pictures (its own redraw: none)."""
        if not self.active:
            return []
        k = ("overlays", num, index)
        if k not in self._has:
            found = []
            if self.path(num, index) is None:
                for key, rect in COMMON_OVERLAYS.get((self.res.name(num), index), ()):
                    f = self.pack.find(key)
                    if f is not None:
                        found.append((f, rect))
            self._has[k] = found
        return self._has[k]

    VIEW_FAMILIES = ("walls/", "decorations/", "monsters/", "items/", "spells/")

    def in_view(self, num: int, index: int) -> bool:
        """(Enhanced UI) One of the 3D view's pictures (by the export's folder; ui/, portraits,
        scenes and the rest aren't, even drawn over the view)."""
        k = self.key(num, index) or ""
        return k.startswith(self.VIEW_FAMILIES)

    def has(self, num: int, index: int) -> bool:
        return self.path(num, index) is not None or bool(self.overlays(num, index))

    def picture(self, pg, num: int, index: int, size, mirror: int = 0):
        """The replacement scaled to `size` (w, h) and mirrored as drawn, or None."""
        ck = (num, index, size, mirror, self.smooth)
        pic = self._scaled.get(ck)
        if pic is None and ck not in self._scaled and self.path(num, index) is None and self.overlays(num, index):
            pic = self._overlaid(pg, num, index, size)
            self._scaled[ck] = pic
            return pic
        if pic is None and ck not in self._scaled:
            path = self.path(num, index)
            img = self._loaded.get(path)
            if img is None and path is not None:
                try:
                    img = pg.image.load(str(path)).convert_alpha()
                except Exception as exc:              # noqa: BLE001 (a bad file: EOB3's own picture)
                    print(f"[eob3] replacement picture {path}: {exc}")
                    img = False
                self._loaded[path] = img
            if img:
                pic = pg.transform.smoothscale(img, size)   # (step 108: redrawn art always smoothly, as
                                                            #  EOB1/2's - the View choice is for the originals)
                if mirror:
                    pic = pg.transform.flip(pic, bool(mirror & 1), bool(mirror & 2))
            self._scaled[ck] = pic
        return pic

    def _overlaid(self, pg, num: int, index: int, size):
        """(step 110) A see-through picture of `size` with the common pieces at their places."""
        from aesop.bitmap import Shapes
        try:
            w0, h0 = Shapes(self.res.entry(num).data).size(index)
        except Exception:                              # noqa: BLE001
            w0, h0 = W, H
        out = pg.Surface(size, pg.SRCALPHA)
        out.fill((0, 0, 0, 0))
        kx, ky = size[0] / w0, size[1] / h0
        for path, (x, y, w, h) in self.overlays(num, index):
            img = self._loaded.get(path)
            if img is None:
                try:
                    img = pg.image.load(str(path)).convert_alpha()
                except Exception as exc:              # noqa: BLE001
                    print(f"[eob3] replacement picture {path}: {exc}")
                    img = False
                self._loaded[path] = img
            if img:
                x0, y0 = round(x * kx), round(y * ky)
                out.blit(pg.transform.smoothscale(img, (round((x + w) * kx) - x0, round((y + h) * ky) - y0)), (x0, y0))
        return out


def track(screen, reps) -> None:
    """Keep pixel ownership on `screen` for the pictures `reps` replaces (none: off)."""
    if reps is not None and reps.active:
        screen.owner = bytearray(W * H)
        screen.wants = reps.has
        fonts = {}                                 # (step 111) EOB3's text in the common fonts
        for name, key in TEXT_FONTS.items():
            num = screen.res.find(name)
            path = reps.pack.find_font(key)
            if num is not None and num >= 0 and path is not None:
                fonts[num] = path
        reps.text_fonts = fonts
        screen.run_fonts = set(fonts)
        screen.text_runs = [] if fonts else None
    else:
        screen.text_runs, screen.run_fonts = None, set()
        screen.owner, screen.wants = None, None
        screen.stamps.clear()
        screen._stamp_ids.clear()
        screen.stamp_pixels.clear()


class Composer:
    def __init__(self, pg, reps, smooth: bool | None = None) -> None:
        self.pg = pg
        self.reps = reps
        if smooth is not None and reps is not None:
            reps.smooth = smooth
        self._owners = None
        self._shown: list = []
        self._full: dict = {}
        self._owner = None
        self._owners_fresh = False
        self._pieces: dict = {}
        self._runs: list = []
        self._palette = None
        self._ttf: dict = {}
        self._texts: dict = {}

    KEEP_HIDDEN = 16                             # (stamps past this: the hidden ones dropped each frame)

    def begin(self, screen, hide=None) -> None:
        """A new frame: what each pixel shows now (`hide`: (x0, y0, x1, y1), drawn over by us - the
        gambits page: no lines under it)."""
        self._shown = []
        self._runs = [r for r in (getattr(screen, "text_runs", None) or [])
                      if r.text.strip() and not (hide and r.hits(*hide))]
        self._palette = screen.palette
        if self.reps is None or not self.reps.active or screen.owner is None or not screen.stamps:
            return
        pg = self.pg
        if self._owners is None:
            self._owners = pg.Surface((W, H), depth=8)
        if len(screen.stamps) > self.KEEP_HIDDEN:
            screen.drop_hidden_stamps()                     # (pictures no pixel shows: forgotten)
            for ck in [ck for ck in self._pieces if ck[0] not in screen.stamps]:
                del self._pieces[ck]
        self._owner = screen.owner
        self._owners_fresh = False
        self._shown = list(screen.stamps.items())
        self._full = screen.stamp_pixels

    def showing(self) -> bool:
        """Any picture with a replacement in this frame (or a line in the common font)."""
        return bool(self._shown or self._runs)


    def draw(self, target, src, dst) -> None:
        """The replacements in the game's rectangle `src` (x, y, w, h) onto `dst` of target."""
        if self._runs:
            try:
                self._draw_stamps(target, src, dst)
            finally:
                self._draw_text(target, src, dst)
            return
        self._draw_stamps(target, src, dst)

    def _draw_text(self, target, src, dst) -> None:
        """(step 111) The lines kept out of the picture, in the common fonts: each in its colour, as
        wide as the original at most; a party name black and centred; "HP" not drawn."""
        pg = self.pg
        sx, sy, sw, sh = src
        dx, dy, dw, dh = dst
        kx, ky = dw / sw, dh / sh
        fonts = self.reps.text_fonts if self.reps is not None else {}
        ends = {}                                     # (the line's original end, y) -> drawn end x
        for r in sorted(self._runs, key=lambda r: (r.y, r.x0)):
            if not r.hits(sx, sy, sx + sw - 1, sy + sh - 1) or hp_label(r):
                continue
            path = fonts.get(r.font)
            if path is None:
                continue
            box = name_box(r)
            text = r.text.strip() if box else r.text.rstrip()
            colour = NAME_COLOUR if box else tuple(self._palette[r.fg])[:3]
            px = self.text_px(r, ky)
            ck = (text, path, px, colour)
            pic = self._texts.get(ck)
            if pic is None:
                f = self._ttf.get((path, px))
                if f is None:
                    try:
                        pg.font.init()
                        f = self._ttf[(path, px)] = pg.font.Font(str(path), px)
                    except Exception as exc:         # noqa: BLE001 (a bad font: nothing drawn)
                        print(f"[eob3] font {path}: {exc}")
                        f = self._ttf[(path, px)] = False
                if not f:
                    continue
                m = f.metrics("H")
                top, cap = (f.get_ascent() - m[0][3], m[0][3] - m[0][2]) if m and m[0] else (0, f.get_height())
                pic = self._texts[ck] = (f.render(text, True, colour), top, cap)
                if len(self._texts) > 512:
                    self._texts.clear()
            pic, cap_top, cap_h = pic
            if box:
                bx, by, bw = box
                room = (bw - 4) * kx
                x0, line_y, line_h = bx * kx + (bw * kx - min(pic.get_width(), room)) / 2, (by + 1) * ky, 8 * ky
            else:
                room = (r.x1 - r.x0) * kx
                x0, line_y, line_h = r.x0 * kx, r.y * ky, r.h * ky
                follows = ends.get((r.x0, r.y))         # (a line printed in pieces: on from the last)
                if follows is not None:
                    room += x0 - follows
                    x0 = follows
            if pic.get_width() > room:                  # (kept to the original's width)
                pic = pg.transform.smoothscale(pic, (max(1, int(room)), pic.get_height()))
            if not box:
                tail = len(r.text) - len(r.text.rstrip())   # (its trailing spaces: kept as the original's)
                ends[(r.x1, r.y)] = x0 + pic.get_width() + tail * (r.x1 - r.x0) / max(1, len(r.text)) * kx
            if box:
                line_y, line_h = (by + 2) * ky, r.h * ky        # (the name's own line, as printed)
            # the capitals centred on the original's line (as EOB1/2's _ttf_text)
            at = (dx + round(x0 - sx * kx), dy + round(line_y - sy * ky + (line_h - cap_h) / 2 - cap_top))
            clip = target.get_clip()
            target.set_clip(pg.Rect(dx, dy, dw, dh).clip(clip))
            target.blit(pic, at)
            target.set_clip(clip)

    @staticmethod
    def text_px(run, ky: float) -> int:
        """(review) The common font's size for a line: its font's height x scale x TTF_EM, as
        EOB1/2's (hires.Compositor._ttf_text)."""
        return max(4, round(run.h * ky * __import__("hires").TTF_EM))

    def _draw_stamps(self, target, src, dst) -> None:
        if not self._shown:
            return
        pg = self.pg
        sx, sy, sw, sh = src
        dx, dy, dw, dh = dst
        kx, ky = dw / sw, dh / sh
        own = self._owner
        for sid, stamp in self._shown:
            num, index, x, y, w, h, mirror, bx0, by0, bx1, by1 = stamp
            if self.reps.original_view and bx0 < VIEW_W and by0 < VIEW_H and self.reps.in_view(num, index):
                continue                                     # (Enhanced UI: the 3D view's stays original)
            x0, y0 = max(bx0, sx), max(by0, sy)              # (inside its clip window too)
            x1, y1 = min(bx1, sx + sw), min(by1, sy + sh)
            if x0 >= x1 or y0 >= y1:
                continue
            region = b"".join(own[r * W + x0:r * W + x1] for r in range(y0, y1))
            ck = (sid, src, dw, dh)                          # (one piece per picture and place)
            shows = (stamp, x0, y0, x1, y1, self.reps.smooth, hash(region))
            kept = self._pieces.get(ck)
            if kept is not None and kept[0] == shows:
                hit = kept[1]
            else:
                hit = self._piece(sid, stamp, src, (kx, ky), (x0, y0, x1, y1), region)
                self._pieces[ck] = (shows, hit)
            if hit is not False:
                piece, at = hit
                target.blit(piece, (dx + at[0], dy + at[1]))

    def _piece(self, sid, stamp, src, k, box, region):
        """(surface, its place in dst) for one picture's showing part; False: nothing shows."""
        pg = self.pg
        num, index, x, y, w, h, mirror, bx0, by0, bx1, by1 = stamp
        sx, sy = src[0], src[1]
        kx, ky = k
        x0, y0, x1, y1 = box
        n = region.count(bytes((sid,)))
        if not n:
            return False
        # the picture's whole place at this scale, and the part of it showing here
        px0, py0 = round((x - sx) * kx), round((y - sy) * ky)
        full = (max(1, round((x + w - sx) * kx) - px0), max(1, round((y + h - sy) * ky) - py0))
        pic = self.reps.picture(pg, num, index, full, mirror)
        if pic is None:
            return False
        ox0, oy0 = round((x0 - sx) * kx), round((y0 - sy) * ky)
        out = (max(1, round((x1 - sx) * kx) - ox0), max(1, round((y1 - sy) * ky) - oy0))
        part = pic.subsurface((ox0 - px0, oy0 - py0,
                               min(out[0], full[0] - (ox0 - px0)), min(out[1], full[1] - (oy0 - py0))))
        whole = (x0, y0, x1, y1) == (bx0, by0, bx1, by1) \
            and n == self._full.get(sid)          # (nothing covers it: its own outline)
        if whole:
            return part, (ox0, oy0)
        owners = self._owners
        if not self._owners_fresh:                # (once a frame, on the first piece made)
            owners.get_buffer().write(bytes(self._owner))
            self._owners_fresh = True
        owners.set_colorkey(sid)
        mask = pg.mask.from_surface(owners.subsurface((x0, y0, x1 - x0, y1 - y0)))
        mask.invert()
        mask = mask.scale(part.get_size())
        piece = pg.Surface(part.get_size(), pg.SRCALPHA)
        mask.to_surface(piece, setsurface=part, unsetcolor=None, setcolor=None)
        return piece, (ox0, oy0)
