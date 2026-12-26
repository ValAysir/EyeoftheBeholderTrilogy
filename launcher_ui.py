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
launcher_ui.py - Draws the launcher (1280x800) with Pygame.

The covers, logos and font come from launcher_art/ (paths.launcher_art_dir);
any that's missing is replaced by plain text, so the launcher always opens.
Where things go is launcher_layout.py's business; this only paints it.
Arrows and ticks are drawn as shapes: the font has no glyphs for them.
"""

from __future__ import annotations
from pathlib import Path

import pygame

import games
import launcher_layout as LL
import launcher_options

BG = (12, 14, 26)
PANEL = (22, 26, 44)
PANEL_HI = (36, 42, 70)
GOLD = (222, 178, 70)
CREAM = (238, 230, 208)
DIM = (152, 156, 180)
RED = (230, 110, 100)
LINE = (70, 76, 108)

TITLE_SIZE, TEXT_SIZE, HINT_SIZE = 40, 26, 20


def fit(text: str, font, width: int) -> str:
    """The text, cut with "..." so it's no wider than `width`."""
    if font.size(text)[0] <= width:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if font.size(text[:mid] + "...")[0] <= width:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo] + "..."


def fit_end(text: str, font, width: int) -> str:
    """Like fit, but keeps the end (a folder's last part matters most)."""
    if font.size(text)[0] <= width:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if font.size("..." + text[len(text) - mid:])[0] <= width:
            lo = mid
        else:
            hi = mid - 1
    return "..." + text[len(text) - lo:]


def display_path(p) -> str:
    """Paths are shown with / (the font draws a backslash like a bar)."""
    return str(p).replace("\\", "/")


class LauncherUI:
    def __init__(self, art_dir: Path | None = None):
        if art_dir is None:
            import paths
            art_dir = paths.launcher_art_dir()
        if not pygame.font.get_init():
            pygame.font.init()
        self.art_dir = Path(art_dir)
        self.pad = False                       # a controller is in use: show its buttons in the hint
        self.font_path = None
        ttf = self.art_dir / "launcher.ttf"
        try:
            if ttf.exists():
                pygame.font.Font(str(ttf), TEXT_SIZE).render("Aa", True, (255, 255, 255))
                self.font_path = str(ttf)
        except Exception:
            self.font_path = None
        self.fonts = {n: self._font(n) for n in (TITLE_SIZE, TEXT_SIZE, HINT_SIZE)}
        self.covers, self.logos, self.backdrops = {}, {}, {}
        for g in games.REGISTRY:
            for store, name in ((self.covers, "cover.jpg"), (self.logos, "logo.png"),
                                (self.backdrops, "backdrop.jpg")):
                img = self._load(self.art_dir / f"{g}_{name}")
                if img is not None:
                    store[g] = img
        self._scaled = {}

    def _font(self, size):
        try:
            return pygame.font.Font(self.font_path, size) if self.font_path \
                else pygame.font.Font(None, size + 6)
        except Exception:
            return pygame.font.Font(None, size + 6)

    @staticmethod
    def _load(path):
        try:
            if path.exists():
                img = pygame.image.load(str(path))
                return img.convert_alpha() if pygame.display.get_surface() else img
        except Exception:
            pass
        return None

    def _fitted(self, store, game, box, cover=False):
        """The game's image scaled to fit in a box (cached), or None."""
        img = store.get(game)
        if img is None:
            return None
        key = (id(store), game, box[0], box[1])
        if key not in self._scaled:
            w, h = img.get_size()
            s = min(box[0] / w, box[1] / h)
            self._scaled[key] = pygame.transform.smoothscale(img, (max(1, round(w * s)), max(1, round(h * s))))
        return self._scaled[key]

    # -- text --
    def text(self, surf, s, size, colour, x, y, width=None, align="left", end=False):
        font = self.fonts[size]
        if width is not None:
            s = (fit_end if end else fit)(s, font, width)
        img = font.render(s, True, colour)
        if align == "right":
            x -= img.get_width()
        elif align == "centre":
            x -= img.get_width() // 2
        surf.blit(img, (x, y))
        return img.get_width()

    def value_text(self, ui, key, width) -> str:
        """An option's current value, cut to fit `width`."""
        return fit(self._label_for(ui, key), self.fonts[TEXT_SIZE], width)

    @staticmethod
    def _label_for(ui, key) -> str:
        v = ui.value(key)
        for val, label in ui.all_choices(key):
            if val == v:
                return label
        if key == "size" and v:
            return f"{v[0]}x{v[1]}"
        return "?"

    # -- shapes --
    @staticmethod
    def chevron(surf, cx, cy, direction, colour, size=8):
        pts = {"down": [(cx - size, cy - size // 2), (cx + size, cy - size // 2), (cx, cy + size // 2 + 2)],
               "right": [(cx - size // 2, cy - size), (cx - size // 2, cy + size), (cx + size // 2 + 2, cy)],
               "left": [(cx + size // 2, cy - size), (cx + size // 2, cy + size), (cx - size // 2 - 2, cy)]}[direction]
        pygame.draw.polygon(surf, colour, pts)

    @staticmethod
    def tick(surf, cx, cy, colour):
        pygame.draw.lines(surf, colour, False, [(cx - 9, cy), (cx - 3, cy + 7), (cx + 9, cy - 8)], 4)

    def _box(self, surf, rect, fill, border=None, width=2, radius=10):
        pygame.draw.rect(surf, fill, rect, border_radius=radius)
        if border:
            pygame.draw.rect(surf, border, rect, width, border_radius=radius)

    # -- the screen --
    def draw(self, ui, surf) -> None:
        game = ui.cfg["game"]
        items = ui.items()
        surf.fill(BG)
        bd = self.backdrops.get(game)
        if bd is not None:
            surf.blit(self._fitted(self.backdrops, game, (1280, 800)) if bd.get_size() != (1280, 800) else bd, (0, 0))
        focus = ui.focus if ui.dropdown is None else None
        for n, it in enumerate(items):
            if it.kind == "choice":
                continue
            hot = n == focus
            getattr(self, "_draw_" + it.kind)(ui, surf, it, hot)
        if ui.page != "front":
            self.text(surf, dict(launcher_options.PAGES)[ui.page] if ui.page != "front" else "", TITLE_SIZE,
                      GOLD, 40, 40)
        self._draw_logo(ui, surf)
        if ui.dropdown is not None:
            self._draw_list(ui, surf, items)
        self._draw_hint(ui, surf)

    def _draw_logo(self, ui, surf):
        game = ui.cfg["game"]
        rect = LL.LOGO_RECT if ui.page == "front" else (40, 110, 560, 240)
        img = self._fitted(self.logos, game, rect[2:])
        if img is not None:
            surf.blit(img, (rect[0] + (rect[2] - img.get_width()) // 2, rect[1] + (rect[3] - img.get_height()) // 2))
        else:
            title = games.REGISTRY[game].title.split(":")[0]
            self.text(surf, title, TITLE_SIZE, GOLD, rect[0] + rect[2] // 2, rect[1] + rect[3] // 2 - 20,
                      width=rect[2], align="centre")
        if ui.page != "front":                       # the cover beside it, bigger
            cov = self._fitted(self.covers, game, (200, 280))
            if cov is not None:
                surf.blit(cov, (40 + (560 - cov.get_width()) // 2, 380))

    def _draw_card(self, ui, surf, it, hot):
        selected = it.key == ui.cfg["game"]
        x, y, w, h = it.rect
        if selected:
            y -= 8
        rect = pygame.Rect(x, y, w, h)
        self._box(surf, rect, PANEL, radius=8)
        cov = self._fitted(self.covers, it.key, (w, h))
        if cov is not None:
            surf.blit(cov, (x + (w - cov.get_width()) // 2, y + (h - cov.get_height()) // 2))
        else:
            self.text(surf, it.label, TEXT_SIZE, CREAM, x + w // 2, y + h // 2 - 12, width=w - 12, align="centre")
        if not selected:
            shade = pygame.Surface((w, h), pygame.SRCALPHA)
            shade.fill((8, 10, 20, 150))
            surf.blit(shade, (x, y))
        if selected or hot:
            pygame.draw.rect(surf, GOLD if (selected or hot) else LINE, rect, 4 if hot else 3, border_radius=8)
        if hot and not selected:
            pygame.draw.rect(surf, CREAM, rect, 2, border_radius=8)

    def _row(self, surf, rect, hot):
        self._box(surf, rect, PANEL_HI if hot else PANEL, GOLD if hot else LINE, 3 if hot else 1)

    def _draw_option(self, ui, surf, it, hot):
        x, y, w, h = it.rect
        self._row(surf, it.rect, hot)
        o = launcher_options.option(it.key)
        dim = o is not None and o.testing and not hot
        self.text(surf, it.label, TEXT_SIZE, DIM if dim else (GOLD if hot else CREAM), x + 22, y + 18)
        vw = w - 200
        toggle = ui._is_toggle(it.key)
        value = self.value_text(ui, it.key, vw - 50)
        vx = x + w - 56
        self.text(surf, value, TEXT_SIZE, GOLD if hot else (DIM if dim else CREAM), vx, y + 18, align="right")
        cy = y + h // 2
        if toggle:
            self.chevron(surf, x + w - 24, cy, "right", GOLD if hot else DIM)
        else:
            self.chevron(surf, x + w - 28, cy, "down", GOLD if hot else DIM)

    def _draw_page(self, ui, surf, it, hot):
        x, y, w, h = it.rect
        self._row(surf, it.rect, hot)
        self.text(surf, it.label, TEXT_SIZE, GOLD if hot else CREAM, x + 22, y + 18)
        self.chevron(surf, x + w - 28, y + h // 2, "right", GOLD if hot else DIM)

    def _draw_files(self, ui, surf, it, hot):
        x, y, w, h = it.rect
        self._row(surf, it.rect, hot)
        self.text(surf, "Files", HINT_SIZE, DIM, x + 18, y + 10)
        self.text(surf, "Change", HINT_SIZE, GOLD if hot else CREAM, x + w - 18, y + 10, align="right")
        if ui.editing is not None:
            self.text(surf, display_path(ui.editing) + "_", TEXT_SIZE, CREAM, x + 18, y + 38, width=w - 36, end=True)
            self.text(surf, "Type the folder, then Enter", HINT_SIZE, GOLD, x + 90, y + 10)
        else:
            path = display_path(ui.data_dir() or "(none)")
            self.text(surf, path, TEXT_SIZE, CREAM, x + 18, y + 38, width=w - 36, end=True)
        if ui.message:
            self.text(surf, ui.message, HINT_SIZE, RED, x + 90, y + 10, width=w - 220)

    def _button(self, surf, it, hot, primary):
        x, y, w, h = it.rect
        if primary:
            self._box(surf, it.rect, (255, 214, 96) if hot else GOLD, CREAM if hot else None, 3)
            colour = BG
        else:
            self._box(surf, it.rect, PANEL_HI if hot else PANEL, GOLD if hot else LINE, 3 if hot else 1)
            colour = GOLD if hot else CREAM
        font = self.fonts[TEXT_SIZE]
        self.text(surf, it.label, TEXT_SIZE, colour, x + w // 2, y + (h - font.get_height()) // 2, align="centre")

    def _draw_play(self, ui, surf, it, hot):
        self._button(surf, it, hot, True)

    def _draw_quit(self, ui, surf, it, hot):
        self._button(surf, it, hot, False)

    def _draw_back(self, ui, surf, it, hot):
        self._button(surf, it, hot, False)

    def _draw_list(self, ui, surf, items):
        d = ui.dropdown
        dim = pygame.Surface(LL.LOGICAL, pygame.SRCALPHA)
        dim.fill((0, 0, 0, 90))
        surf.blit(dim, (0, 0))
        anchor = next(i for i in items if i.kind == "option" and i.key == d.key)
        entries = ui.all_choices(d.key)
        bx, by, bw, bh = LL.dropdown_box(ui, anchor, len(entries))
        self._box(surf, (bx, by, bw, bh), (16, 19, 34), GOLD, 3)
        cur = ui.value(d.key)
        for it in items:
            if it.kind != "choice":
                continue
            idx = int(it.key)
            x, y, w, h = it.rect
            val, label = entries[idx]
            hot = idx == d.index
            if hot:
                self._box(surf, (x, y, w, h), PANEL_HI, None, radius=6)
            colour = DIM if it.disabled else (GOLD if hot else CREAM)
            self.text(surf, label, TEXT_SIZE, colour, x + 46, y + 10, width=w - 70)
            if val == cur:
                self.tick(surf, x + 22, y + h // 2, GOLD if not it.disabled else DIM)
        if len(entries) > LL.VISIBLE:                                   # a scroll bar
            track = (bx + bw - 10, by + 8, 5, bh - 16)
            pygame.draw.rect(surf, LINE, track, border_radius=3)
            th = max(24, track[3] * LL.VISIBLE // len(entries))
            ty = track[1] + (track[3] - th) * d.top // max(1, len(entries) - LL.VISIBLE)
            pygame.draw.rect(surf, GOLD, (track[0], ty, track[2], th), border_radius=3)

    # -- the hint bar --
    def hint_text(self, ui) -> str:
        """What the bar says now: why a choice is greyed, a note about the
        focused option, else the controls."""
        if ui.dropdown is not None:
            entries = ui.all_choices(ui.dropdown.key)
            if 0 <= ui.dropdown.index < len(entries):
                why = ui.unavailable(ui.dropdown.key, entries[ui.dropdown.index][0])
                if why:
                    return why
            controls = "A Pick   B Close" if self.pad else "Enter Pick   Esc Close   Wheel Scroll"
            return controls
        items = ui.items()
        it = items[ui.focus] if 0 <= ui.focus < len(items) else None
        if it is not None and it.kind == "option":
            o = launcher_options.option(it.key)
            if o is not None:
                h = o.hint(ui)
                if h:
                    return h
        if self.pad:
            return "A Select   B Back   Start Play"
        return ("Enter Select   Esc Quit   F11 Full screen" if ui.page == "front"
                else "Enter Select   Esc Back   F11 Full screen")

    def _draw_hint(self, ui, surf):
        text = self.hint_text(ui)
        bad = ui.dropdown is not None and text and ("Needs" in text or "No " in text)
        self.text(surf, text, HINT_SIZE, RED if bad else DIM, 40, 770, width=1200)

    # -- the first-run page: where are the game's files? --
    def draw_first_run(self, surf, path: str, message: str) -> list:
        """The "where are the files" page; returns its clickable items (Browse, Quit)."""
        surf.fill(BG)
        game = games.current()
        logo = self._fitted(self.logos, game.id, (560, 240))
        if logo is not None:
            surf.blit(logo, (360, 60))
        else:
            self.text(surf, game.title.split(":")[0], TITLE_SIZE, GOLD, 640, 120, width=900, align="centre")
        self.text(surf, f"Where are the original {game.short} files?", TEXT_SIZE, CREAM, 640, 330, align="centre")
        self.text(surf, f"The folder with {game.marker_file}. Type it, or press Browse.", HINT_SIZE, DIM, 640, 372,
                  width=1100, align="centre")
        box = (140, 430, 1000, 64)
        self._box(surf, box, PANEL, GOLD, 3)
        self.text(surf, display_path(path) + "_", TEXT_SIZE, CREAM, box[0] + 20, box[1] + 18, width=box[2] - 40, end=True)
        if message:
            self.text(surf, message, TEXT_SIZE, RED, 640, 516, width=1100, align="centre")
        items = [LL.Item("play", "browse", (390, 600, 240, 64), "Browse"),
                 LL.Item("quit", "quit", (650, 600, 240, 64), "Quit")]
        self._button(surf, items[0], False, True)
        self._button(surf, items[1], False, False)
        self.text(surf, "Enter Use this folder   Esc Quit", HINT_SIZE, DIM, 640, 740, align="centre")
        return items
