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
display.py - The window: its size, full screen, and scaling.

Every screen of the game (intro, menus, character creation, the dungeon)
draws onto a surface the size it asks pygame.display.set_mode() for - the
original 320x200 picture at a whole-number scale, with the map panel beside
it if that's on. Display.install() puts itself between those screens and
pygame, so none of them need to know about the real window:

  * set_mode() returns that surface (the "canvas") and opens the window the
    settings ask for (a window of a chosen size, or full screen);
  * flip() scales the canvas into the window, centred, keeping its shape:
    "sharp" by the largest whole number that fits (crisp pixels, maybe a
    border), "smooth" to fill as much as it can; optionally stretched to the
    4:3 shape the original's 320x200 had on a monitor;
  * mouse events and pygame.mouse.get_pos() come back in canvas pixels.

F11 or Alt+Enter switches between the window and full screen at any time.
The window can also be resized by dragging its edge.
"""

from __future__ import annotations

import math

ASPECT_4_3 = 1.2                 # 320x200 shown on a 4:3 screen: pixels 1.2 times as tall

# Window sizes offered (those that fit the desktop).
WINDOW_SIZES = ((960, 600), (1280, 720), (1280, 800), (1366, 768), (1600, 900), (1600, 1000),
                (1920, 1080), (1920, 1200), (2560, 1440), (2560, 1600), (3840, 2160))


def desktop_size() -> tuple[int, int]:
    """The (first) monitor's size, whatever window is open."""
    import pygame
    try:
        sizes = pygame.display.get_desktop_sizes()
        if sizes:
            return tuple(sizes[0])
    except Exception:
        pass
    info = pygame.display.Info()
    return info.current_w or 1920, info.current_h or 1080


def window_sizes(desktop: tuple[int, int]) -> list[tuple[int, int]]:
    dw, dh = desktop
    sizes = [s for s in WINDOW_SIZES if s[0] <= dw and s[1] <= dh - 60] or [WINDOW_SIZES[0]]
    return sizes


def canvas_scale(target: tuple[int, int], extra_w: int = 0, aspect: bool = False) -> int:
    """The whole-number scale for the 320x200 game picture that best fits
    `target` (with `extra_w` pixels beside it for the map panel)."""
    tw, th = target
    a = ASPECT_4_3 if aspect else 1.0
    return max(1, min((tw - extra_w) // 320, int(th // (200 * a))))


def fit(canvas: tuple[int, int], window: tuple[int, int], scaling: str = "sharp",
        aspect: bool = False) -> tuple[int, int, int, int]:
    """Where the canvas goes in the window: (x, y, w, h)."""
    cw, ch = canvas
    ww, wh = window
    a = ASPECT_4_3 if aspect else 1.0
    if scaling == "sharp":
        k = min(ww // cw, int(wh // (ch * a)))
        if k >= 1:
            w, h = cw * k, int(round(ch * a * k))
            return (ww - w) // 2, (wh - h) // 2, w, h
    f = min(ww / cw, wh / (ch * a))
    w, h = max(1, int(round(cw * f))), max(1, int(round(ch * a * f)))
    return (ww - w) // 2, (wh - h) // 2, w, h


class Display:
    def __init__(self, fullscreen: bool = False, window_size=None, fullscreen_size=None,
                 scaling: str = "sharp", aspect: bool = False, caption: str = "Eye of the Beholder"):
        import pygame
        self.pg = pygame
        self.fullscreen = fullscreen
        self.window_size = tuple(window_size) if window_size else None
        self.fullscreen_size = tuple(fullscreen_size) if fullscreen_size else None
        self.scaling = scaling
        self.aspect = aspect
        self.caption = caption
        self.desktop = desktop_size()
        self.canvas = None
        self.window = None
        self.rect = (0, 0, 1, 1)
        self._installed = False

    # -- what the game's picture should be scaled to --
    def target_size(self) -> tuple[int, int]:
        if self.fullscreen:
            return self.fullscreen_size or self.desktop
        # "Auto": as big as fits on the desktop, leaving room for the taskbar
        # and the window's title bar
        return self.window_size or (self.desktop[0] - 40, self.desktop[1] - 120)

    def scale_for(self, extra_w: int = 0) -> int:
        return canvas_scale(self.target_size(), extra_w, self.aspect)

    # -- standing in for pygame --
    def install(self) -> None:
        pg = self.pg
        if self._installed:
            return
        self._set_mode = pg.display.set_mode
        self._flip = pg.display.flip
        self._get = pg.event.get
        self._poll = pg.event.poll
        self._wait = pg.event.wait
        self._get_pos = pg.mouse.get_pos
        pg.display.set_mode = self.set_mode
        pg.display.flip = self.flip
        pg.display.update = lambda *a, **k: self.flip()
        pg.event.get = self.get
        pg.event.poll = lambda: self._fix(self._poll())
        pg.event.wait = lambda *a, **k: self._fix(self._wait(*a, **k))
        pg.mouse.get_pos = self.get_pos
        self._installed = True

    def uninstall(self) -> None:
        if not self._installed:
            return
        pg = self.pg
        pg.display.set_mode = self._set_mode
        pg.display.flip = self._flip
        pg.event.get = self._get
        pg.event.poll = self._poll
        pg.event.wait = self._wait
        pg.mouse.get_pos = self._get_pos
        self._installed = False

    def set_mode(self, size=(0, 0), flags=0, *args, **kwargs):
        pg = self.pg
        size = tuple(int(v) for v in size)
        if self.canvas is None or self.canvas.get_size() != size:
            self.canvas = pg.Surface(size)
        if self.window is None:
            self._open_window()
        self._place()
        return self.canvas

    def _open_window(self) -> None:
        pg = self.pg
        import paths
        paths.set_window_icon(pg)
        if self.fullscreen:
            self.window = self._set_mode(self.fullscreen_size or (0, 0), pg.FULLSCREEN)
        else:
            size = self.window_size or (self.canvas.get_size() if self.canvas else (960, 600))
            self.window = self._set_mode(size, pg.RESIZABLE)
        pg.display.set_caption(self.caption)
        self._place()

    def _place(self) -> None:
        if self.canvas is None:
            return
        win = self.pg.display.get_surface() or self.window
        self.rect = fit(self.canvas.get_size(), win.get_size(), self.scaling, self.aspect)

    def toggle_fullscreen(self) -> None:
        self.fullscreen = not self.fullscreen
        self._open_window()
        try:
            import settings
            settings.save(fullscreen=self.fullscreen)
        except Exception:
            pass

    def flip(self) -> None:
        pg = self.pg
        win = pg.display.get_surface()
        if win is None or self.canvas is None:
            self._flip()
            return
        self._place()
        x, y, w, h = self.rect
        cw, ch = self.canvas.get_size()
        win.fill((0, 0, 0))
        if (w, h) == (cw, ch):
            win.blit(self.canvas, (x, y))
        elif self.scaling == "smooth" or w < cw:      # (shrinking is always smooth)
            win.blit(pg.transform.smoothscale(self.canvas, (w, h)), (x, y))
        else:
            win.blit(pg.transform.scale(self.canvas, (w, h)), (x, y))
        self._flip()

    # -- the mouse, in canvas pixels --
    def to_canvas(self, pos) -> tuple[int, int]:
        if self.canvas is None:
            return tuple(pos)
        x, y, w, h = self.rect
        cw, ch = self.canvas.get_size()
        return (int(math.floor((pos[0] - x) * cw / w)), int(math.floor((pos[1] - y) * ch / h)))

    def get_pos(self):
        return self.to_canvas(self._get_pos())

    def _fix(self, e):
        pg = self.pg
        if e.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP, pg.MOUSEMOTION) and hasattr(e, "pos"):
            d = dict(e.dict)
            d["pos"] = self.to_canvas(e.pos)
            return pg.event.Event(e.type, d)
        return e

    def get(self, *args, **kwargs):
        pg = self.pg
        out = []
        for e in self._get(*args, **kwargs):
            if e.type == pg.KEYDOWN and (e.key == pg.K_F11 or
                                         (e.key in (pg.K_RETURN, pg.K_KP_ENTER) and e.mod & pg.KMOD_ALT)):
                self.toggle_fullscreen()
                continue
            if e.type == getattr(pg, "VIDEORESIZE", -1):
                self._place()
            out.append(self._fix(e))
        return out
