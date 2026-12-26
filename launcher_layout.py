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
launcher_layout.py - Where everything in the launcher is (no Pygame, no fonts).

One layout of the 1280x800 launcher screen: the drawing, the mouse and the
keyboard/pad focus all read these same rectangles.
"""

from __future__ import annotations
from dataclasses import dataclass

import games
import launcher_options

LOGICAL = (1280, 800)
VISIBLE = 8                      # rows a dropdown shows before it scrolls
ROW_H = 72                       # option rows: pitch
ROW_BOX = 60                     # ... height
CHOICE_H = 48
COL_X, COL_W = 660, 580          # the right-hand column
CARD_W, CARD_H, CARD_X, CARD_Y, CARD_PITCH = 170, 240, 40, 40, 190
LOGO_RECT = (40, 310, 560, 240)
FILES_RECT = (40, 600, 560, 90)
PLAY_RECT = (660, 700, 380, 64)
QUIT_RECT = (1060, 700, 180, 64)
BACK_RECT = (660, 700, 180, 64)
PLAY_RECT_BACK = (860, 700, 380, 64)


@dataclass
class Item:
    kind: str            # card | option | page | files | play | quit | back | choice
    key: str
    rect: tuple
    label: str = ""
    disabled: str = ""   # why it can't be picked (choices)


@dataclass
class Dropdown:
    key: str             # the option
    index: int           # the highlighted entry (into ui.all_choices(key))
    top: int = 0         # the first visible entry


def base_items(ui) -> list[Item]:
    out: list[Item] = []
    if ui.page == "front":
        for i, g in enumerate(games.REGISTRY.values()):
            out.append(Item("card", g.id, (CARD_X + i * CARD_PITCH, CARD_Y, CARD_W, CARD_H), g.short))
    row = 0
    for o in launcher_options.options_for(ui, ui.page):
        out.append(Item("option", o.key, (COL_X, 40 + row * ROW_H, COL_W, ROW_BOX), o.label))
        row += 1
    if ui.page == "front":
        for page, label in launcher_options.PAGES[1:]:
            out.append(Item("page", page, (COL_X, 40 + row * ROW_H, COL_W, ROW_BOX), label))
            row += 1
        out.append(Item("files", "files", FILES_RECT, "Files"))
        out.append(Item("play", "play", PLAY_RECT, "Play"))
        out.append(Item("quit", "quit", QUIT_RECT, "Quit"))
    else:
        out.append(Item("back", "back", BACK_RECT, "Back"))
        out.append(Item("play", "play", PLAY_RECT_BACK, "Play"))
    return out


def clamp_top(top: int, count: int) -> int:
    return max(0, min(top, count - VISIBLE))


def open_top(index: int, count: int) -> int:
    """The first visible row that shows entry `index` with a little before it."""
    return clamp_top(index - 2, count)


def dropdown_box(ui, anchor: Item, count: int) -> tuple:
    """The list's box: under its option, or above it when there's no room."""
    rows = min(VISIBLE, count)
    h = rows * CHOICE_H + 12
    x, y, w, ah = anchor.rect
    top = y + ah + 4
    if top + h > LOGICAL[1] - 10:
        top = y - 4 - h
    return (x, max(10, top), w, h)


def choice_items(ui) -> list[Item]:
    """The visible rows of the open dropdown."""
    d = ui.dropdown
    anchor = next(i for i in base_items(ui) if i.kind == "option" and i.key == d.key)
    entries = ui.all_choices(d.key)
    bx, by, bw, bh = dropdown_box(ui, anchor, len(entries))
    out = []
    for k, idx in enumerate(range(d.top, min(len(entries), d.top + VISIBLE))):
        out.append(Item("choice", str(idx), (bx + 6, by + 6 + k * CHOICE_H, bw - 12, CHOICE_H),
                        entries[idx][1], ui.unavailable(d.key, entries[idx][0])))
    return out


def layout(ui) -> list[Item]:
    """Everything on screen: the page's items, then an open dropdown's rows."""
    out = base_items(ui)
    if ui.dropdown is not None:
        out += choice_items(ui)
    return out


def hit(items, x, y):
    """The index of the (topmost) item at a point, or None."""
    for i in range(len(items) - 1, -1, -1):
        rx, ry, rw, rh = items[i].rect
        if rx <= x < rx + rw and ry <= y < ry + rh:
            return i
    return None
