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

import copy
from pathlib import Path

W, H = 320, 200
VIEW_W, VIEW_H = 176, 120                    # EOB3's 3D view: (0, 0) - (175, 119)


# (step 110) EOB3's UI in the common pieces EOB1/2's enhanced view uses (hires/common/ui), where
# no EOB3 redraw of its own is found: a party box is "Character display" 0; the arrow pad and
# CAMP are painted into "Backdrop" 0 - its replacement is see-through but for them, at their
# places (measured from the backdrop), so the composer shows them only through the backdrop's
# pixels still on screen.
COMMON_UI = {("Character display", 0): "ui/hud/box",
             ("Auxiliary display", 4): "ui/layout/inventory",     # (the inventory, 144 x 168 at (176, 0))
             ("Auxiliary display", 11): "ui/layout/window",       # (the spell panel: _stone_book)
             ("Character display", 1): "ui/hud/dead_face",
             ("Character display", 6): "ui/hud/green_splat",      # (a hand's miss, hack or damage)
             ("Character display", 7): "ui/hud/hand_slot",        # (its "can't reach", "no ammo")
             ("Character display", 10): "ui/hud/red_splat"}       # (damage taken, on the face)
SPLATS = (6, 10)                                 # (see-through: the original taken out, as an icon's)
# The spell panel in the common stone (our addition; EOB1/2's book has no redraw either): the
# window behind, buttons for the tabs, ABORT SPELL and the page's arrows, the list darker.
BOOK_PICTURE, BOOK_AT, BOOK_SIZE = ("Auxiliary display", 11), (0, 120), (117, 56)
BOOK_TAB_W, BOOK_LIST, BOOK_ABORT = 13, (1, 9, 115, 38), (0, 47, 90, 9)
BOOK_ARROWS = ((91, 47, 12, 9), (104, 47, 12, 9))
BOOK_CHOSEN, BOOK_REST = 4, 10                   # (the chosen tab's number; the hatching while resting)
# (our addition, as EOB1/2's camp and conversations) EOB3's pages of text in stone: `ui` (the host's
# _stone_ui) says which are up and where the menu's lines are; each choice gets a button.
CAMP_AREA, TALK_AREA = (0, 0, 176, 120), (0, 119, 320, 81)
CAMP_ART, TALK_ART, BUTTON_ART = ("ui/layout/window", 0.06), ("ui/layout/npc_box", 0.06), ("ui/layout/button", 0.08)
PADDED = 1920, 1088
# The title redrawn without its menu's lines (ui/menu_shapes): EOB3 prints them from y 103, 8 apart; on
# the redrawn panel they're centred. Ours only on show: a click's put back where EOB3 has the line.
TITLE_ART, TITLE_LINES, TITLE_OURS, TITLE_X = "Menu shapes", (103, 8, 5), (108, 9), (70, 248)
TITLE_HITS = 107                                   # (EOB3's own places for the mouse: 4 below its words)
CHOSEN, PLAIN, TITLE = (255, 85, 85), (255, 255, 255), (85, 255, 255)
HATCH = 10                                        # (EOB3's hatching: every other pixel in this colour)
HATCHED = [(dx, dy, w, h) for dx, dy, w, h in ((33, 10, 31, 16), (33, 26, 31, 16), (2, 2, 62, 7))]  # (of a box)
SHADE = 150                                       # (as EOB1/2's hires.COOLDOWN_ALPHA)
# The stone inventory (as EOB1/2's wide layout): EOB3 draws its equipment page as one picture and
# its character page as a flat panel (colour PANEL) over it; our gambits page covers the same part.
INVENTORY_PICTURE = ("Auxiliary display", 4)
INVENTORY_RECT = (176, 0, 144, 168)
STATS, STATS_KEY = 1004, "ui/layout/stats"        # (our number for the plain page of the same picture)
PANEL, PANEL_AT = 183, ((200, 60), (190, 160), (300, 120))
STONE_ART = (614, 728)
FACE_TRIM = 0                                    # (a portrait's left edge under the box's frame)
STONE_FACE = (13, 13, 141, 138)                   # the portrait's opening in the art (x, y, w, h)
STONE_SLOTS = ([(49.5 + 80 * c, y) for y in (207, 286, 364, 442, 519, 598, 675) for c in range(2)]
               + [(239, 277), (235, 363), (239, 451), (261, 538), (234, 607), (286, 607), (463, 629), (469, 537),
                  (565, 441), (564, 521), (564, 598), (509, 360), (555, 273)])     # the slots' middles
STONE_QUIVER = (239, 277)
QUIVER_KEYS = ("eob1/items/icons/icon016", "eob2/items/icons/icon016")     # (the arrow item, as EOB1/2's)


def _stone_to_game(x: float, y: float) -> tuple:
    return (INVENTORY_RECT[0] + x * INVENTORY_RECT[2] / STONE_ART[0], INVENTORY_RECT[1] + y * INVENTORY_RECT[3] / STONE_ART[1])


def stone_slot(cx: float, cy: float):
    """The middle of the art's slot at a place on EOB3's screen (x, y), or None."""
    best = min((_stone_to_game(*s) for s in STONE_SLOTS), key=lambda p: (p[0] - cx) ** 2 + (p[1] - cy) ** 2)
    return best if abs(best[0] - cx) <= 13 and abs(best[1] - cy) <= 5 else None    # (13: the quiver's)
COMMON_OVERLAYS = {("Backdrop", 0): (("ui/playfield/arrows", (117, 125, 61, 36)),
                                     ("ui/playfield/camp_button", (289, 178, 31, 22)))}


# (step 111) EOB3's fonts drawn in the common ones in the enhanced views, as EOB1/2's FONT6 /
# FONT8 (the Temple font as it is; the Ornate one, the camp's, in FONT8 since its pages are stone)
TEXT_FONTS = {"6x8 font": "ui/fonts/FONT6", "8x8 font": "ui/fonts/FONT8", "Ornate font": "ui/fonts/FONT8"}
NAME_BOXES = [(183 + 72 * c, 1 + 52 * r, 65) for r in range(3) for c in range(2)]   # (x, y, width)
NAME_COLOUR = (0, 0, 0)                          # (black, centred: as EOB1/2's enhanced boxes)


def name_box(run):
    """The party box whose name a line is (printed in its name band), else None."""
    x0, y0, x1, y1 = run.win
    for bx, by, bw in NAME_BOXES:
        if x0 == bx + 2 and y0 == by + 2 and y1 - y0 <= 8:
            return bx, by, bw
    return None


def _joined(runs) -> str:
    """The pieces of a line, in order, a space where one was left between them."""
    out, end = "", None
    for r in runs:
        if end is not None and r.x0 - end >= 2 and not out.endswith(" "):
            out += " "
        out, end = out + r.text, r.x1
    return out.strip()


def splat_middle(run):
    """The middle (x) of the hand or the red splat a line is printed on ("HACK", the damage), else None."""
    x0, y0, x1, y1 = run.win
    for bx, by, _bw in NAME_BOXES:
        if x0 == bx + 33 and y0 in (by + 10, by + 26) and (x1 - x0, y1 - y0) == (29, 15):
            return bx + 33 + 15.5
        if run.text.strip().isdigit() and bx + 2 <= x0 <= bx + 16 and by + 28 <= y0 <= by + 40 and x1 - x0 <= 40:
            return bx + 13 + 19.5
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
        self.other_faces: dict[int, str] = {}     # (EOB2's joined characters) resource -> its picture's name
        self._has: dict[tuple, Path | None] = {}
        self._pals = None
        self._loaded: dict[Path, object] = {}
        self._scaled: dict[tuple, object] = {}
        self.text_fonts: dict = {}                # (step 111) font resource -> common .ttf (track)

    def key(self, num: int, index: int) -> str | None:
        """The export's name for shape `index` of resource `num` (without eob3/ or common/,
        as the folders are searched). (our addition: `index` a letter - a portrait's other face, portrait38b)"""
        if isinstance(index, str):
            k = self.key(num, 0)
            return k + index if k else None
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
        if index == STATS and k not in self._has:
            self._has[k] = self.pack.find(STATS_KEY)
        if k not in self._has:
            key = self.key(num, index)
            if num in self.other_faces and key and key.startswith("portraits/"):
                key = self.other_faces[num]
            if key and not self.faces and "portraits/" in key:
                key = None
            found = self.pack.find(key) if key else None
            if found is None and isinstance(index, str):      # (that face's picture is gone: the portrait's own)
                found = self.path(num, 0)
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

    def is_icon(self, num: int, index: int = 0) -> bool:
        """An item icon (or a splat): its redraw takes the original's place (not laid over it)."""
        name = self.res.name(num)
        return name == "Icons" or (name == "Character display" and index in SPLATS)

    # ---- the spell panel ----
    def book_ready(self, num: int, index: int) -> bool:
        """The panel to be put together from the common stone (no EOB3 picture of its own)."""
        return self.path(num, index) == self.pack.find("ui/layout/window") \
            and self.pack.find("ui/layout/button") is not None

    def _art(self, pg, key: str):
        path = self.pack.find(key)
        img = self._loaded.get(path)
        if img is None and path is not None:
            try:
                img = pg.image.load(str(path)).convert_alpha()
            except Exception as exc:                  # noqa: BLE001 (a bad file)
                print(f"[eob3] replacement picture {path}: {exc}")
                img = False
            self._loaded[path] = img
        return img or None

    def _nine(self, pg, key: str, edge: float, size, shade: int = 255):
        """The stone `key` at `size`: its edge kept, its middle covering the rest; `shade` darker."""
        w, h = max(1, size[0]), max(1, size[1])
        img = self._art(pg, key)
        out = pg.Surface((w, h), pg.SRCALPHA)
        if img is None:
            return out
        iw, ih = img.get_size()
        b = max(1, round(edge * min(iw, ih)))
        t = max(1, min(round(b * max(0.35, min(1.0, h / ih))), w // 3, h // 3))
        k = max((w - 2 * t) / (iw - 2 * b), (h - 2 * t) / (ih - 2 * b))
        mw, mh = min(iw - 2 * b, round((w - 2 * t) / k)), min(ih - 2 * b, round((h - 2 * t) / k))
        cols = ((0, b, 0, t), (b, mw, t, w - 2 * t), (iw - b, b, w - t, t))
        rows = ((0, b, 0, t), (b, mh, t, h - 2 * t), (ih - b, b, h - t, t))
        for i, (sx, sw, dx, dw) in enumerate(cols):
            for j, (sy, sh, dy, dh) in enumerate(rows):
                if i == 1 and j != 1:
                    sw = iw - 2 * b
                if j == 1 and i != 1:
                    sh = ih - 2 * b
                if sw > 0 and sh > 0 and dw > 0 and dh > 0:
                    out.blit(pg.transform.smoothscale(img.subsurface((sx, sy, sw, sh)), (dw, dh)), (dx, dy))
        if shade < 255:
            out.fill((shade, shade, shade, 255), special_flags=pg.BLEND_RGBA_MULT)
        return out

    def book(self, pg, size, state):
        """The spell panel at `size`: (the chosen level, how many tabs, a page before, after)."""
        chosen, tabs, before, after = state
        kx, ky = size[0] / BOOK_SIZE[0], size[1] / BOOK_SIZE[1]

        def place(x, y, w, h):
            a, b = round(x * kx), round(y * ky)
            return pg.Rect(a, b, round((x + w) * kx) - a, round((y + h) * ky) - b)

        def button(rect, shade=255):
            r = place(*rect)
            out.blit(self._nine(pg, "ui/layout/button", 0.08, r.size, shade), r)
            return r

        def dark(rect, alpha):
            r = place(*rect)
            s = pg.Surface(r.size, pg.SRCALPHA)
            s.fill((0, 0, 0, alpha))
            out.blit(s, r)

        out = self._nine(pg, "ui/layout/window", 0.06, size)
        for t in range(tabs):
            button((t * BOOK_TAB_W, 0, BOOK_TAB_W, 9), 255 if t + 1 == chosen else 150)
        dark(BOOK_LIST, 130)
        r = button(BOOK_ABORT)
        path = self.pack.find_font("ui/fonts/FONT6")
        if path is not None:
            try:
                pg.font.init()
                text = pg.font.Font(str(path), max(8, round(7.2 * ky))).render("ABORT SPELL", True, PLAIN)
                out.blit(text, text.get_rect(center=r.center))
            except Exception as exc:                  # noqa: BLE001 (a bad font: a plain button)
                print(f"[eob3] font {path}: {exc}")
        for rect, on, up in zip(BOOK_ARROWS, (before, after), (True, False)):
            r = button(rect, 255 if on else 130)
            w, h = r.w * 0.28, r.h * 0.25 * (-1 if up else 1)
            pg.draw.polygon(out, (0, 0, 0) if on else (45, 45, 45), [
                (r.centerx - w, r.centery - h), (r.centerx + w, r.centery - h), (r.centerx, r.centery + h)])
        return out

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
        if isinstance(index, tuple):                  # (the spell panel as it stands: Composer._stone_book)
            if pic is None:
                pic = self._scaled[ck] = self.book(pg, size, index)
            return pic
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
                    if img.get_size() == PADDED:      # (a 1080 picture filled up to 16s: not its last rows)
                        img = img.subsurface((0, 0, 1920, 1080)).copy()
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
        screen.overlay = reps.is_icon              # (our fix: a redrawn icon instead of the original)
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
        screen.overlay = None
        screen.overlay_at.clear()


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
        self._stone = self._face = self._count = None    # (the stone inventory: _stone_inventory)
        self._pieces: dict = {}
        self._runs: list = []
        self._palette = None
        self._ttf: dict = {}
        self._texts: dict = {}
        self._icons: dict = {}                     # id -> the pixels of an icon drawn this frame
        self.ui: dict = {}                         # (what the host says is up: _stone_pages)
        self._panels: list = []                    # (art, its edge, (x, y, w, h), shade), under the text
        self._style: dict = {}                     # id(run) -> (colour, middle x or None, room, hidden)
        self._words: list = []                     # (lines of our own: _draw_words)
        self.spots: list = []                      # (a reply's button, the game's place to click for it)
        self._shades: list = []                    # ((x, y, w, h), how much of it is still dark)
        self._over: list = []                      # (as _shades, but over the lines: a resting book)
        self._real_owner = None
        self._fonts: dict = {}                     # font resource -> EOB3's own font (_without_lines)

    KEEP_HIDDEN = 16                             # (stamps past this: the hidden ones dropped each frame)

    def begin(self, screen, hide=None, page=None) -> None:
        """A new frame: what each pixel shows now (`hide`: (x0, y0, x1, y1), drawn over by us - the
        gambits page: no lines under it; `page()`: that page's own lines, for the stone page)."""
        self._panels, self._style, self._shades, self._over = [], {}, [], []
        self._badges = []                            # the portraits' status icons: (name, (x, y, w, h))
        self._words, self.spots, self._marks = [], [], []     # (_marks: the journal's: (box, up))
        self._stone = None                           # "equipment" / "plain": the stone inventory showing
        self._face = None
        self._shown = []
        self._icons = {}
        self._runs = [r for r in (getattr(screen, "text_runs", None) or [])
                      if r.text.strip() and not (hide and r.hits(*hide))]
        if self.ui.get("look"):                      # (an item's words over the message strip: Host._look_draw)
            area, lines = self.ui["look"]
            self._runs = [r for r in self._runs if not r.hits(*area)] + lines
        self._palette = screen.palette
        if self.reps is None or not self.reps.active or screen.owner is None:
            return
        if not screen.stamps:                                # (a journey's page: no picture of ours, but its words)
            self._stone_pages()
            return
        pg = self.pg
        if self._owners is None:
            self._owners = pg.Surface((W, H), depth=8)
        if len(screen.stamps) > self.KEEP_HIDDEN:
            screen.drop_hidden_stamps()                     # (pictures no pixel shows: forgotten)
            for ck in [ck for ck in self._pieces if ck[0] not in screen.stamps]:
                del self._pieces[ck]
        self._live = self._unhatched(screen)                # (the owners, hatched parts given back)
        self._owner = self._live
        self._owners_fresh = False
        self._shown = list(screen.stamps.items())
        self._full = screen.stamp_pixels
        self._take_out_icons(screen, hide)
        self._stone_inventory(screen, hide, page)
        self._stone_book(screen)
        self._stone_pages()

    # ---- the camp's pages and the conversations ----
    def pages_ready(self) -> bool:
        """The stone and the common fonts are there (else EOB3's own pages stay)."""
        reps = self.reps
        return reps is not None and reps.active and len(reps.text_fonts) == len(TEXT_FONTS) \
            and all(reps.pack.find(k) is not None for k, _edge in (CAMP_ART, TALK_ART, BUTTON_ART))

    def _stone_pages(self) -> None:
        ui = self.ui
        if ui.get("journal") and self.pages_ready():
            self._journal(ui["journal"])
            return
        if ui.get("title"):                                    # (the title's menu: a line on its own middle)
            art = self.title_art()
            self._runs = [copy.copy(r) for r in self._runs]    # (the screen's own stay where they are)
            for r in self._runs:
                self._style[id(r)] = (tuple(self._palette[r.fg])[:3], (r.x0 + r.x1) / 2, r.x1 - r.x0, False)
                line, off = divmod(r.y - TITLE_LINES[0], TITLE_LINES[1])
                if art and not off and 0 <= line < TITLE_LINES[2]:
                    r.y = TITLE_OURS[0] + line * TITLE_OURS[1]
        if not (ui.get("camp") or ui.get("talk")) or not self.pages_ready():
            return
        areas = []
        if ui.get("camp"):
            areas.append((CAMP_AREA, CAMP_ART))
        if ui.get("talk"):
            areas.append((TALK_AREA, TALK_ART))
        for area, (art, edge) in areas:
            self._panels.append((art, edge, area, 255))
            x, y, w, h = area
            runs = sorted((r for r in self._runs if x <= r.x0 < x + w and y <= r.y < y + h
                           and r.x1 <= x + w + 8), key=lambda r: (r.y, r.x0))
            ys = {r.y for r in runs}
            menu = next(((at, sel) for at, sel in ui.get("menus") or [] if at and any(v in ys for v in at)
                         and all(y <= v < y + h for v in at)), None)
            if area is TALK_AREA:
                self._talk(runs, menu)
            else:
                self._camp_page(runs, menu, ui)

    def _journal(self, page) -> None:
        """The journal's page (aesop.journal3.view) over the camp's."""
        from aesop import journal3
        x, y, w, h = CAMP_AREA
        self._hide([r for r in self._runs if x <= r.x0 < x + w and y <= r.y < y + h])
        self._panels.append(CAMP_ART + (CAMP_AREA, 255))
        for box, pressed in page["boxes"]:
            self._panels.append(BUTTON_ART + (box, 150 if pressed else 255))
        fonts = {name: self.reps.res.find(name) for name in (journal3.FONT, journal3.HEAD_FONT)}
        for text, tx, ty, kind, mid, font in page["words"]:
            tall = 8 if font == journal3.HEAD_FONT else 6
            self._words.append((text, tx, ty, tall, 1.0, journal3.COLOURS[kind], mid, 168, fonts[font]))
        for on, box, up in zip(page["arrows"], (journal3.UP, journal3.DOWN), (True, False)):
            if on:
                self._marks.append((box, up))

    def _hide(self, runs) -> None:
        for r in runs:
            self._style[id(r)] = (PLAIN, None, 0, True)

    @staticmethod
    def _rows(runs) -> list:
        """The lines printed in pieces, whole: [(y, x0, x1, words, runs)]"""
        rows: dict = {}
        for r in runs:
            rows.setdefault(r.y, []).append(r)
        return [(y, rs[0].x0, rs[-1].x1, _joined(rs), rs) for y, rs in sorted(rows.items())]

    def _camp_page(self, runs, menu, ui) -> None:
        """The camp's pages: a heading, and a menu's choices on buttons (the spells to learn: lines),
        the chosen one red."""
        at, sel = menu or ([], -1)
        first = min(at) if at else 1000
        ours = bool(at) and at == ui.get("lines")               # (the camp's menu: aesop.camp3)
        buttons = ui.get("slots") or []                         # (the Restore list's last line: aesop.saves3)
        if buttons:
            last = [r for r in runs if r.y >= buttons[0][1][1] and not r.text.strip().isdigit()]
            font = next((r.font for r in last), None)
            self._hide(last)
            runs = [r for r in runs if r not in last]
            for words, (x0, y0, x1, y1), lit in buttons:
                lit = sel == len(at) - 1 if lit is None else lit
                self._panels.append(BUTTON_ART + ((x0, y0 - 1, x1 - x0, y1 - y0 + 1), 255))
                if font is not None:
                    self._words.append((words, (x0 + x1) / 2, y0 + 1, 6, 1.0, CHOSEN if lit else PLAIN, True,
                                        x1 - x0 - 4, font))
        for y, x0, x1, words, rs in self._rows([r for r in runs if r.y < first - 1]):
            self._hide(rs)
            mid = abs((x0 + x1) / 2 - 88) <= 8
            self._words.append((words, 88 if mid else x0, y, rs[0].h, 1.0, TITLE if at else PLAIN, mid, 168, rs[0].font))
        slots = any(r.text.startswith("____") for r in runs)
        order = sorted(set(at))
        for n, v in enumerate(at):
            line = [r for r in runs if r.y == v and not (slots and r.x0 < 14)]
            if slots and not line and v < order[-1]:            # (the one being named, still empty)
                self._panels.append(BUTTON_ART + ((14, v - 1, 158, 7), 255))
            if not line:
                continue
            colour, tall = CHOSEN if n == sel else PLAIN, line[0].h
            words = _joined(line)
            if slots and words != "CANCEL":                     # (the saved games)
                self._hide(line)
                self._panels.append(BUTTON_ART + ((14, v - 1, 158, 7), 255))
                typed = ui.get("typed") if n == sel else None
                if typed is not None:                           # (being named: as typed, and the cursor)
                    words = typed[0]
                    if typed[1] is not None:
                        at_x = 17 + self._width(line[0].font, words[:typed[1]], tall)
                        self._words.append(("_", at_x, v, tall, 1.0, PLAIN, False, 10, line[0].font))
                if not words.startswith("____"):
                    self._words.append((words, 17, v, tall, 1.0, colour, False, 152, line[0].font))
                continue
            if line[0].x0 <= 6 and tall < 8:                    # (the spells)
                for r in line:
                    self._style[id(r)] = (colour, None, 0, False)
                continue
            self._hide(line)
            after = next((o for o in order if o > v), 200)
            wide = 148 if tall >= 8 else 126 if ours else 76
            box = (v - 2, min(after - v - 1, tall + 4)) if ours else (v - 1, min(after - v, tall + 1))
            self._panels.append(BUTTON_ART + ((88 - wide // 2, box[0], wide, box[1]), 255))
            self._words.append((words, 88, v, tall, 1.0, colour, True, wide - 4, line[0].font))
        for r in runs:                                          # (the slots' numbers, anything else)
            self._style.setdefault(id(r), (PLAIN, None, 0, False))

    # ---- a conversation's words ----
    MEASURE = 64                                 # (the size the common font's widths are taken at)

    def _width(self, font: int, text: str, size: float) -> float:
        """`text`'s width in game pixels, `size` game pixels of letters high."""
        import hires
        path = self.reps.text_fonts[font]
        f = self._ttf.get((path, self.MEASURE))
        if f is None:
            self.pg.font.init()
            f = self._ttf[(path, self.MEASURE)] = self.pg.font.Font(str(path), self.MEASURE)
        return f.size(text)[0] * size * hires.TTF_EM / self.MEASURE

    def _talk(self, runs, menu) -> None:
        """A conversation in its box: the words printed so far as big as fits, a reply on a button
        each (`spots`: where to click for it)."""
        import widescreen
        at, sel = menu or ([], -1)
        rows = self._rows(runs)
        if not rows:
            return
        first = min(at) if at else 1000
        said, replies = [], [""] * len(at)
        last = None
        for y, x0, x1, words, rs in rows:
            if y >= first:
                n = max((k for k, v in enumerate(at) if v <= y), key=lambda k: at[k])
                replies[n] = f"{replies[n]} {words}".strip()
                continue
            opens = last is None or y - last[0] > rs[0].h * 1.5 \
                or last[1] + 5 * (len(words.split(" ", 1)[0]) + 1) < 312        # (the word had room: a new line)
            if opens:
                said.append(words)
            else:
                said[-1] = f"{said[-1]} {words}"
            last = (y, x1)
        font, tall = rows[0][4][0].font, rows[0][4][0].h
        self._hide(runs)
        x, y, w, h = TALK_AREA
        for big in (1.5, 1.4, 1.3, 1.2, 1.1, 1.0, 0.9, 0.8):
            size, pitch = tall * big, tall * big + 1
            lines = [ln for part in said
                     for ln in widescreen.wrap_to(part, w - 18, lambda t: self._width(font, t, size))]
            asked = [widescreen.wrap_to(t, w - 34, lambda s: self._width(font, s, size)) for t in replies]
            foot = sum(len(ls) * size + 4 for ls in asked)
            if 5 + len(lines) * pitch + 2 + foot + 3 <= h:
                break
        top = y + 5
        for ln in lines:
            self._words.append((ln, x + 9, top, tall, big, PLAIN, False, w - 16, font))
            top += pitch
        top = y + h - 3 - foot
        for n, ls in enumerate(asked):
            box = (x + 12, top, w - 24, len(ls) * size + 3)
            if len(asked) == 1 and len(ls) == 1 and self._width(font, ls[0], size) < 50:      # ("More", "OK")
                box = (x + w / 2 - 35, top, 70, size + 3)
            self._panels.append(BUTTON_ART + (box, 255))
            self.spots.append((box, (160, at[n] + 2)))
            for k, ln in enumerate(ls):
                self._words.append((ln, x + w / 2, top + 1.5 + k * size, tall, big, CHOSEN if n == sel else PLAIN, True,
                                    w - 30, font))
            top += len(ls) * size + 4

    def _draw_words(self, target, src, dst) -> None:
        """Our own lines (self._words): (words, x or the middle, y, letters' height, times bigger, colour,
        centred, the room, font)."""
        import hires
        pg = self.pg
        kx, ky = dst[2] / src[2], dst[3] / src[3]
        for words, x, y, tall, big, colour, mid, room, font in self._words:
            if not words or not (src[1] <= y < src[1] + src[3] and src[0] <= x < src[0] + src[2]):
                continue
            path, px = self.reps.text_fonts[font], max(4, round(tall * big * ky * hires.TTF_EM))
            f = self._ttf.get((path, px))
            if f is None:
                pg.font.init()
                f = self._ttf[(path, px)] = pg.font.Font(str(path), px)
            pic = f.render(words, True, colour)
            dark = f.render(words, True, (0, 0, 0))
            if pic.get_width() > room * kx:
                size = (max(1, int(room * kx)), pic.get_height())
                pic, dark = pg.transform.smoothscale(pic, size), pg.transform.smoothscale(dark, size)
            m = f.metrics("H")
            top, cap = (f.get_ascent() - m[0][3], m[0][3] - m[0][2]) if m and m[0] else (0, f.get_height())
            ax = dst[0] + (x - src[0]) * kx - (pic.get_width() / 2 if mid else 0)
            ay = dst[1] + (y - src[1]) * ky + (tall * big * ky - cap) / 2 - top
            off = max(1, round(ky / 4))
            target.blit(dark, (round(ax) + off, round(ay) + off))
            target.blit(pic, (round(ax), round(ay)))

    # ---- the hatching ----
    def _unhatched(self, screen):
        """EOB3 hatches a hand that rests or can't be used, and the names of those who can't be
        chosen. Here: the picture whole again, darkened (a resting hand: swept, as EOB1/2's)."""
        own, pixels = screen.owner, screen.pixels
        out = None
        box = next((st[0] for st in screen.stamps.values()
                    if st[1] == 0 and screen.res.name(st[0]) == "Character display"), None)
        if box is None:
            return own
        kept = getattr(screen, "overlay_at", None) or {}
        rests = self.ui.get("rests") or {}
        for b, (bx, by, _bw) in enumerate(NAME_BOXES):
            sid = next((s for s, st in screen.stamps.items() if st[0] == box and st[1] == 0
                        and abs(st[2] - bx) <= 2 and abs(st[3] - by) <= 2), None)
            if sid is None:
                continue
            names = (self.ui.get("status") or {}).get(b)
            if names and self._face_seen(screen, own, sid, bx + 2, by + 10):
                from statusicons import SIZE, layout
                self._badges += [(name, (x, y, SIZE, SIZE)) for name, (x, y) in
                                 zip(names, layout(len(names), bx + 2, by + 10, 31, 32, trim=FACE_TRIM))]
            if b in (self.ui.get("out") or ()):                 # (unconscious: the face in the dark)
                self._shades.append(((bx + 2, by + 10, 31, 32), 1.0))
            for part, (dx, dy, w, h) in enumerate(HATCHED):
                x0, y0 = bx + dx, by + dy
                spots = [y * W + x for y in range(y0, y0 + h) for x in range(x0 + ((x0 ^ y) & 1), x0 + w, 2)]
                if any(pixels[p] != HATCH or own[p] for p in spots[:12] + spots[-12:]) \
                        or sum(pixels[p] == HATCH and not own[p] for p in spots) < len(spots) * 9 // 10:
                    if part < 2 and (b, part) in rests.get("books", {}) and own[(y0 + 1) * W + x0 + 1] == sid:
                        # (the book or symbol held rests after a cast: EOB3 shows it only on the panel)
                        self._shades.append(((x0, y0, w, h), rests["books"][b, part]))
                    continue
                if out is None:
                    out = bytearray(own)
                for p in spots:
                    out[p] = sid
                over = set(spots)
                for icon, at in kept.items():
                    for p in at:
                        if p in over:
                            out[p] = icon
                left = rests.get("hands", {}).get((b, part)) if part < 2 else None
                self._shades.append(((x0, y0, w, h), 1.0 if left is None else left))
        return own if out is None else out

    @staticmethod
    def _face_seen(screen, own, sid, x, y) -> bool:
        """Nothing lies over the portrait at (x, y): its foot is the box's own or a picture's put there."""
        for px in (x + 3, x + 27):
            at = own[(y + 28) * W + px]
            st = screen.stamps.get(at)
            if at != sid and (st is None or abs(st[2] - x) > 2 or abs(st[3] - y) > 2):
                return False
        return True

    def _draw_badges(self, target, src, dst) -> None:
        """(our addition) The status icons along the portraits' feet: EOB1/2's pictures."""
        import statusicons
        pg = self.pg
        sx, sy, sw, sh = src
        kx, ky = dst[2] / sw, dst[3] / sh
        for name, (x, y, w, h) in self._badges:
            if x >= sx + sw or x + w <= sx or y >= sy + sh or y + h <= sy:
                continue
            a, b = round((x - sx) * kx), round((y - sy) * ky)
            size = (round((x + w - sx) * kx) - a, round((y + h - sy) * ky) - b)
            ck = ("badge", name, size)
            if ck not in self._texts:
                path = self.reps.pack.find(statusicons.KEY.format(name))
                self._texts[ck] = None if path is None else pg.transform.smoothscale(
                    pg.image.load(str(path)).convert_alpha(), size)
            if self._texts[ck] is not None:
                target.blit(self._texts[ck], (dst[0] + a, dst[1] + b))

    def _draw_panels(self, target, src, dst) -> None:
        pg = self.pg
        sx, sy, sw, sh = src
        kx, ky = dst[2] / sw, dst[3] / sh
        for art, edge, (x, y, w, h), shade in self._panels:
            if x >= sx + sw or x + w <= sx or y >= sy + sh or y + h <= sy:
                continue
            a, b = round((x - sx) * kx), round((y - sy) * ky)
            size = (round((x + w - sx) * kx) - a, round((y + h - sy) * ky) - b)
            ck = ("panel", art, size, shade)
            pic = self._texts.get(ck)
            if pic is None:
                pic = self._texts[ck] = self.reps._nine(pg, art, edge, size, shade)
            clip = target.get_clip()
            target.set_clip(pg.Rect(dst).clip(clip))
            target.blit(pic, (dst[0] + a, dst[1] + b))
            target.set_clip(clip)

    def _draw_marks(self, target, src, dst) -> None:
        kx, ky = dst[2] / src[2], dst[3] / src[3]
        for (x, y, w, h), up in self._marks:
            if not (src[0] <= x < src[0] + src[2] and src[1] <= y < src[1] + src[3]):
                continue
            cx, cy = dst[0] + (x + w / 2 - src[0]) * kx, dst[1] + (y + h / 2 - src[1]) * ky
            a, b = w * kx * 0.32, h * ky * 0.28 * (-1 if up else 1)
            self.pg.draw.polygon(target, PLAIN, [(cx - a, cy - b), (cx + a, cy - b), (cx, cy + b)])

    def _draw_shades(self, target, src, dst, shades) -> None:
        import hires
        pg = self.pg
        sx, sy, sw, sh = src
        kx, ky = dst[2] / sw, dst[3] / sh
        for (x, y, w, h), left in shades:
            if x >= sx + sw or x + w <= sx or y >= sy + sh or y + h <= sy:
                continue
            a, b = round((x - sx) * kx), round((y - sy) * ky)
            size = (round((x + w - sx) * kx) - a, round((y + h - sy) * ky) - b)
            pts = hires.cooldown_polygon(0, 0, size[0], size[1], left)
            if not pts:
                continue
            dark = pg.Surface(size, pg.SRCALPHA)
            pg.draw.polygon(dark, (0, 0, 0, SHADE), pts)
            target.blit(dark, (dst[0] + a, dst[1] + b))

    def _stone_book(self, screen) -> None:
        """(our addition) EOB3's spell panel in the common stone, by how it stands on the screen."""
        found = next(((sid, st) for sid, st in reversed(self._shown)
                      if st[1] == BOOK_PICTURE[1] and st[2:4] == BOOK_AT
                      and screen.res.name(st[0]) == BOOK_PICTURE[0]), None)
        if found is None or not self.reps.book_ready(found[1][0], found[1][1]):
            return
        sid, stamp = found
        (x0, y0), (w, h) = BOOK_AT, BOOK_SIZE
        if sid not in self._owner[(y0 + 50) * W + 4:(y0 + 50) * W + 80]:
            return                                               # (shut: something else is there)
        pixels = screen.pixels

        def greyed(shape, bx, by):                               # (EOB3 draws a grey arrow over its own)
            sw, sh, px, mask = screen.shape(screen.res.find("Character display"), shape)
            return all(pixels[(y0 + by + r) * W + x0 + bx + c] == px[r * sw + c]
                       for r in range(sh) for c in range(sw) if mask[r * sw + c])

        digits = [r for r in self._runs if r.y == y0 + 2 and r.x0 < w and r.text.strip().isdigit()]
        chosen = next((int(r.text) for r in digits if r.fg == BOOK_CHOSEN), 0)
        tabs = 7 if len({pixels[(y0 + y) * W + x] for y in (1, 4, 7) for x in range(92, 116)}) == 1 else 9
        y = y0 + 9
        resting = all(pixels[y * W + x] == BOOK_REST for x in range(1 + ((1 ^ y) & 1), 116, 2))
        state = (chosen, tabs, not greyed(13, 91, 48), not greyed(14, 104, 48))
        own = bytearray(self._owner)
        for y in range(y0, y0 + h):
            own[y * W + x0:y * W + x0 + w] = bytes((sid,)) * w
        self._owner = own
        self._shown = [(s, (st[0], state) + st[2:]) if s == sid else (s, st) for s, st in self._shown]
        if resting:                                          # (after a cast: swept, over its lines - as EOB1/2's)
            left = (self.ui.get("rests") or {}).get("panel")
            self._over.append(((x0, y0, w, h), 1.0 if left is None else left))
        for r in digits:                                     # (white, the chosen one red: as EOB1/2's)
            self._style[id(r)] = (CHOSEN if int(r.text) == chosen else PLAIN, None, 0, False)
        if tabs == 7:
            self._runs = [r for r in self._runs if r not in digits or int(r.text) <= 7]

    def _stone_inventory(self, screen, hide, page) -> None:
        """(our addition, as EOB1/2's) EOB3's inventory in the common stone art: the equipment page's
        picture replaced whole, the character page's (and our gambits page's) panel by the plain one."""
        found = next(((i, sid, st) for i, (sid, st) in enumerate(self._shown)
                      if st[1] == INVENTORY_PICTURE[1] and st[2:4] == INVENTORY_RECT[:2]
                      and screen.res.name(st[0]) == INVENTORY_PICTURE[0]), None)
        if found is None:
            return
        at, sid, stamp = found
        num = stamp[0]
        if sid not in self._owner[8 * W + 220:8 * W + 316] or self.reps.path(num, stamp[1]) is None:
            return                                               # (the inventory's shut)
        pixels = screen.pixels
        plain = bool(page) or all(pixels[y * W + x] == PANEL for x, y in PANEL_AT)
        if plain and self.reps.path(num, STATS) is None:
            return
        own = bytearray(self._owner)
        x0, y0, w, h = INVENTORY_RECT
        for p in self._gaps(screen, num, stamp[1]):
            own[p] = sid
        if plain and not page:
            shown = b"".join(bytes(pixels[y * W + x0:y * W + x0 + w]) for y in range(y0, y0 + h))
            if getattr(self, "_panel", (None,))[0] != shown:     # (worked out once while it stays the same)
                self._panel = (shown, [(y0 + i // w) * W + x0 + i % w for i, c in enumerate(shown) if c == PANEL])
            for p in self._panel[1]:
                if own[p] == 0:
                    own[p] = sid
        if page:
            from aesop import gambits_page as gp
            for y in range(hide[1], hide[3] + 1):
                left, right = hide[0], hide[2]
                if y < gp.ARROWS_TOP[1]:
                    right = gp.ARROWS_TOP[0] - 1
                elif y >= gp.CORNER[1]:
                    right = gp.CORNER[0] - 1
                own[y * W + left:y * W + right + 1] = bytes((sid,)) * (right - left + 1)
            self._runs = self._runs + page()
        for s, st in self._shown:                                # the face in the art's opening
            if st[2:4] == (182, 3) and (screen.res.name(st[0]) or "").startswith("Portrait") \
                    and own.count(bytes((s,))) == self._full.get(s) and self.reps.path(st[0], st[1]) is not None:
                self._face = st
                own = bytearray(own.replace(bytes((s,)), bytes((sid,))))
                self._shown = [e for e in self._shown if e[0] != s]
                break
        if plain:
            self._shown = [(s, (st[0], STATS) + st[2:]) if s == sid else (s, st) for s, st in self._shown]
        self._owner = own
        self._runs = [r for r in self._runs                      # ("HP" and "FOOD" are cut in the stone)
                      if not (r.text.strip() in ("HP", "FOOD") and 214 <= r.x0 < 240 and r.y < 34)]
        self._count = None
        if not plain:                                            # the quiver's count, in the art's slot
            count = next((r for r in self._runs if 240 <= r.x0 <= 256 and 64 <= r.y <= 70), None)
            if count is not None:
                from aesop.screen import Run
                cx, cy = _stone_to_game(*STONE_QUIVER)
                moved = Run(cx + 0.5 - (count.x1 - count.x0) / 2, cy, count.h, count.fg, count.font, count.win)
                moved.text, moved.x1 = count.text, moved.x0 + count.x1 - count.x0
                self._runs = [r for r in self._runs if r is not count] + [moved]
                self._count = moved
        self._stone = "plain" if plain else "equipment"

    def _gaps(self, screen, num: int, index: int) -> frozenset:
        """The pixels of the inventory's place EOB3's own picture leaves out (its edge)."""
        if getattr(self, "_gaps_kept", None) is None:
            _w, _h, _px, mask = screen.shape(num, index)
            w, h = INVENTORY_RECT[2:]
            x0, y0 = INVENTORY_RECT[:2]
            self._gaps_kept = frozenset((y0 + y) * W + x0 + x for y in range(h) for x in range(w)
                                        if y >= _h or x >= _w or not mask[y * _w + x])
        return self._gaps_kept

    QUIVER = (234, 57, 253, 73)                   # EOB3's quiver: right of the art's

    def to_theirs(self, at):
        """A place clicked on the stone page -> EOB3's: the art's quiver is a little to the left. On the
        redrawn title: the line ours shows there -> where EOB3 has it."""
        if at is not None and self.title_art() and TITLE_X[0] <= at[0] <= TITLE_X[1]:
            line = (at[1] - TITLE_OURS[0] + 1) // TITLE_OURS[1]
            if 0 <= line < TITLE_LINES[2]:
                return at[0], TITLE_HITS + line * TITLE_LINES[1] + 3
            return at if at[1] < TITLE_LINES[0] - 3 or at[1] > 155 else (at[0], TITLE_LINES[0] - 6)
        if at is not None and self._words and self.ui.get("talk") and at[1] >= TALK_AREA[1]:
            return next((to for (x, y, w, h), to in self.spots if x <= at[0] < x + w and y <= at[1] < y + h),
                        (at[0], TALK_AREA[1] + 1))        # (a reply's button; elsewhere: none of them)
        cx, cy = _stone_to_game(*STONE_QUIVER)
        if at is not None and self._stone == "equipment" and abs(at[0] - cx) <= 9 and abs(at[1] - cy) <= 9:
            return (self.QUIVER[0] + self.QUIVER[2]) // 2, (self.QUIVER[1] + self.QUIVER[3]) // 2
        return at

    def stone_slot(self, rect):
        """An inventory slot's box moved onto the art's slot (None: not one, or no stone page)."""
        if self._stone != "equipment" or rect[0] < INVENTORY_RECT[0] or rect[2] - rect[0] > 20 or rect[1] < 38:
            return None
        cx, cy = (rect[0] + rect[2] + 1) / 2, (rect[1] + rect[3] + 1) / 2
        to = stone_slot(cx, cy)
        if to is None:
            return None
        dx, dy = to[0] - cx, to[1] - cy
        return rect[0] + dx, rect[1] + dy, rect[2] + dx, rect[3] + dy

    def _draw_stone(self, target, src, dst) -> None:
        """What goes on the stone before the icons: the face, the quiver's arrows and count."""
        if self._stone is None or src[0] + src[2] <= INVENTORY_RECT[0]:
            return
        pg = self.pg
        kx, ky = dst[2] / src[2], dst[3] / src[3]

        def place(x, y, w, h):
            a, b = round(dst[0] + (x - src[0]) * kx), round(dst[1] + (y - src[1]) * ky)
            return a, b, max(1, round(dst[0] + (x + w - src[0]) * kx) - a), max(1, round(dst[1] + (y + h - src[1]) * ky) - b)

        if self._face is not None:
            fx, fy, fw, fh = STONE_FACE
            gx, gy = _stone_to_game(fx, fy)
            r = place(gx, gy, fw * INVENTORY_RECT[2] / STONE_ART[0], fh * INVENTORY_RECT[3] / STONE_ART[1])
            pic = self.reps.picture(pg, self._face[0], self._face[1], r[2:], self._face[6])
            if pic is not None:
                target.blit(pic, r[:2])
        if self._stone == "equipment" and self._count is not None:
            cx, cy = _stone_to_game(*STONE_QUIVER)
            r = place(cx - 8, cy - 8, 16, 16)
            pic = self._arrows(r[2:])
            if pic is not None:
                target.blit(pic, r[:2])
            target.fill((0, 0, 0), place(cx - 6, cy + 1, 13, 6))

    def _arrows(self, size):
        ck = ("quiver", size)
        if ck not in self._texts:
            path = next((f for f in map(self.reps.pack.find, QUIVER_KEYS) if f is not None), None)
            pic = None
            if path is not None:
                try:
                    pic = self.pg.transform.smoothscale(self.pg.image.load(str(path)).convert_alpha(), size)
                except Exception as exc:                 # noqa: BLE001 (a bad file: no arrows)
                    print(f"[eob3] replacement picture {path}: {exc}")
            self._texts[ck] = pic
        return self._texts[ck]

    def _take_out_icons(self, screen, hide) -> None:
        """(our fix) For the icons with a redraw that will be drawn: the original's pixels are
        given back to what they covered (base() for the picture, the owners here), and the
        redraws go on last - so a redraw shows the slot behind it, not the old icon."""
        kept = getattr(screen, "overlay_at", None)
        if not kept:
            return
        owner = self._live
        for sid, stamp in self._shown:
            at = kept.get(sid)
            if not at:
                continue
            num, index, x, y, w, h, mirror, bx0, by0, bx1, by1 = stamp
            if not any(owner[p] == sid for p in at):
                continue
            if self.reps.original_view and bx0 < VIEW_W and by0 < VIEW_H and self.reps.in_view(num, index):
                continue                                     # (not replaced there: the original stays)
            if hide and bx0 <= hide[2] and hide[0] < bx1 and by0 <= hide[3] and hide[1] < by1:
                continue
            if self.reps.picture(self.pg, num, index, (w * 2, h * 2), mirror) is None:
                continue                                     # (a bad file: the original stays)
            self._icons[sid] = at
        if not self._icons:
            return
        self._real_owner = bytes(owner)
        beneath = bytearray(owner)
        for sid, at in self._icons.items():
            for p in at:
                if owner[p] == sid:
                    beneath[p] = screen.under_owner[p]
        self._owner = beneath
        self._under = screen.under_pixels
        self._shown.sort(key=lambda s: s[0] in self._icons)  # (stable: the icons after the rest)

    def base(self, pixels):
        """The frame to put on the canvas: `pixels` without the icons drawn over by a redraw."""
        if self.ui.get("title") and self._runs and not self.title_art():
            pixels = self._without_lines(pixels)
        if not self._icons:
            return pixels
        out = bytearray(pixels)
        for sid, at in self._icons.items():
            for p in at:
                if self._real_owner[p] == sid:
                    out[p] = self._under[p]
        return out

    def title_art(self) -> bool:
        """The title is up, and its picture redrawn."""
        if not self.ui.get("title"):
            return False
        num = self.reps.res.find(TITLE_ART)
        return num is not None and self.reps.path(num, 0) is not None

    def _without_lines(self, pixels):
        """The title's picture has its menu's lines painted in, and EOB3 prints the same letters over
        them; ours are other letters, so the painted ones go: each dot from the picture round it."""
        from aesop.font import Font
        out = bytearray(pixels)
        gone = set()
        for r in self._runs:
            if r.font not in self._fonts:
                self._fonts[r.font] = Font(self.reps.res.entry(r.font).data)
            font, x = self._fonts[r.font], r.x0
            for ch in r.text:
                w, h, dots = font.glyph(ord(ch)) or (0, 0, b"")
                gone.update((r.y + k // w) * W + x + k % w for k in range(w * h) if dots[k])
                x += w
        near = [dy * W + dx for d in range(1, 7) for dy in range(-d, d + 1) for dx in range(-d, d + 1)
                if max(abs(dx), abs(dy)) == d]
        for p in gone:
            at = next((p + n for n in near if 0 <= p + n < len(out) and p + n not in gone), None)
            if at is not None:
                out[p] = pixels[at]
        return out

    def _draw_icon(self, target, sid, stamp, src, dst, k) -> None:
        """An icon's redraw, whole, but for the pixels something drawn later covers (a
        greyed hand's hatching, say)."""
        pg = self.pg
        num, index, x, y, w, h, mirror, bx0, by0, bx1, by1 = stamp
        if self._stone == "equipment" and x >= INVENTORY_RECT[0] and w <= 19:     # (onto the art's slot)
            to = stone_slot(x + w / 2, y + h / 2)
            if to is not None:
                x, y = to[0] - w / 2, to[1] - h / 2
                bx0, by0, bx1, by1 = x, y, x + w, y + h
        sx, sy, sw, sh = src
        kx, ky = k
        covered = tuple(p for p in self._icons[sid] if self._real_owner[p] != sid)
        if len(covered) == len(self._icons[sid]):
            return
        x0, y0, x1, y1 = max(bx0, sx), max(by0, sy), min(bx1, sx + sw), min(by1, sy + sh)
        if x0 >= x1 or y0 >= y1:
            return
        px0, py0 = round((x - sx) * kx), round((y - sy) * ky)
        full = (max(1, round((x + w - sx) * kx) - px0), max(1, round((y + h - sy) * ky) - py0))
        pic = self.reps.picture(pg, num, index, full, mirror)
        if pic is None:
            return
        if covered:
            pic = pic.copy()
            for p in covered:
                cy, cx = divmod(p, W)
                hx, hy = round((cx - sx) * kx) - px0, round((cy - sy) * ky) - py0
                pic.fill((0, 0, 0, 0), (hx, hy, round((cx + 1 - sx) * kx) - px0 - hx,
                                        round((cy + 1 - sy) * ky) - py0 - hy))
        ox0, oy0 = round((x0 - sx) * kx), round((y0 - sy) * ky)
        area = pg.Rect(ox0 - px0, oy0 - py0, round((x1 - sx) * kx) - ox0, round((y1 - sy) * ky) - oy0)
        target.blit(pic, (dst[0] + ox0, dst[1] + oy0), area)

    def showing(self) -> bool:
        """Any picture with a replacement in this frame (or a line in the common font)."""
        return bool(self._shown or self._runs)


    def draw(self, target, src, dst) -> None:
        """The replacements in the game's rectangle `src` (x, y, w, h) onto `dst` of target."""
        try:
            self._draw_stamps(target, src, dst)
            self._draw_shades(target, src, dst, self._shades)
            self._draw_panels(target, src, dst)
        finally:
            if self._runs:
                self._draw_text(target, src, dst)
            if self._words:
                self._draw_words(target, src, dst)
            self._draw_marks(target, src, dst)
            self._draw_shades(target, src, dst, self._over)
            self._draw_badges(target, src, dst)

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
            style = self._style.get(id(r))
            if style is not None:
                if style[3]:
                    continue
                colour = style[0]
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
            elif splat_middle(r) is not None:
                room = 31 * kx
                x0 = splat_middle(r) * kx - min(pic.get_width(), room) / 2
                line_y, line_h = r.y * ky, r.h * ky
            elif style is not None and style[1] is not None:    # (a choice, on its button's middle)
                room = style[2] * kx
                x0, line_y, line_h = style[1] * kx - min(pic.get_width(), room) / 2, r.y * ky, r.h * ky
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
        stone = False
        for sid, stamp in self._shown:
            if sid in self._icons:
                if not stone:                      # (the icons are last: the face and arrows before them)
                    stone = True
                    self._draw_stone(target, src, dst)
                self._draw_icon(target, sid, stamp, src, dst, (kx, ky))
                continue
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
        if not stone:
            self._draw_stone(target, src, dst)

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
