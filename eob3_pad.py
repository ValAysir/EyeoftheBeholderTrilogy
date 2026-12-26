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
eob3_pad - (EOB3 step E3-8a) a game controller on EOB3's screens, as EOB1/2's pad
(gamepad.py) plays: gamepad.Pad's actions turned into the keys and clicks a player would
make. EOB3's scripts own the screen, so nothing here touches the game: it only knows where
things are (EOB3's layout, read from the scripts' own click regions) and which regions the
scripts are listening to right now (aesop.events.EventSystem.live_regions).

    dungeon    left stick / D-pad walk and turn; L1/R1 sidestep; the party a row at a time
               (X/Y the row's first character's bottom/top hand, A/B the second's: tap a
               right click - attack, cast -, hold a left click held - take, put); L2 the
               next row with someone in it; Start the chosen character's inventory; Back
               CAMP; the right stick flicked into the view's areas
    inventory  stick / D-pad between the slots, the plate, the arrows and the page corner;
               a face button tap / hold on the slot; L2 / R2 the previous / next character;
               L1 / R1 the page; Start or Back closes it
    menu       (the game's own "a menu or dialog is up": spells, the camp, dialogs, the
               save / restore list, the title - they take keys) stick / D-pad the arrow
               keys, A (or Start) Enter, B or Back Esc; the game highlights the choice

Which screen is up comes from the host: the inventory when its header region is live
(the scripts listen to it only then), a menu when the game says so (aesop.eye.ui_screen),
else the dungeon; which party rows hold someone from what's drawn.

Pure Python (no pygame): rectangles are (x0, y0, x1, y1) on the 320x200 screen.
"""
from __future__ import annotations

# ---- EOB3's layout (the scripts' regions) ----
PORTRAITS = [(185 + 72 * c, 11 + 52 * r, 215 + 72 * c, 42 + 52 * r) for r in range(3) for c in range(2)]
HANDS = []                                   # per character: top, bottom
for _r in range(3):
    for _c in range(2):
        HANDS.append((216 + 72 * _c, 11 + 52 * _r, 246 + 72 * _c, 26 + 52 * _r))
        HANDS.append((216 + 72 * _c, 27 + 52 * _r, 246 + 72 * _c, 42 + 52 * _r))
NAMES = [(185 + 72 * c, 2 + 52 * r, 246 + 72 * c, 9 + 52 * r) for r in range(3) for c in range(2)]
ROWS = [(185, 2 + 52 * r, 318, 42 + 52 * r) for r in range(3)]
BOXES3 = [(185 + 72 * c, 2 + 52 * r, 246 + 72 * c, 50 + 52 * r) for r in range(3) for c in range(2)]  # (the swap's frame)
CAMP = (289, 178, 319, 198)
WALL, WALL_LEFT, WALL_RIGHT = (68, 48, 109, 103), (24, 48, 67, 103), (110, 48, 151, 103)
NEAR_LEFT, NEAR_RIGHT = (0, 102, 87, 119), (88, 102, 175, 119)
FAR_LEFT, FAR_RIGHT = (0, 74, 87, 101), (88, 74, 175, 101)
UP_LEFT, UP_RIGHT = (0, 0, 87, 59), (88, 0, 175, 59)
VIEW_AREAS = [WALL, WALL_LEFT, WALL_RIGHT, NEAR_LEFT, NEAR_RIGHT, FAR_LEFT, FAR_RIGHT, UP_LEFT, UP_RIGHT]
FLICK_AREAS = {"up": WALL, "left": WALL_LEFT, "right": WALL_RIGHT, "up_left": UP_LEFT,
               "up_right": UP_RIGHT, "down_left": NEAR_LEFT, "down_right": NEAR_RIGHT, "down": NEAR_LEFT}
ARROWS = [(117, 125, 136, 142), (137, 125, 156, 142), (157, 125, 176, 142), (117, 143, 136, 160),
          (137, 143, 156, 160), (157, 143, 176, 160), (117, 161, 176, 173)]
# the inventory (over the party panel)
HEADER = (181, 3, 316, 34)
PREV, NEXT = (274, 35, 293, 49), (297, 35, 316, 49)
PLATE = (236, 38, 265, 51)
CORNER = (302, 148, 319, 166)
PACK = [(180 + 18 * c, 39 + 18 * k, 197 + 18 * c, 56 + 18 * k) for k in range(7) for c in range(2)]
BODY = [(223, 75, 240, 92), (224, 95, 241, 112), (229, 115, 246, 132), (227, 135, 236, 144),
        (239, 135, 248, 144), (276, 136, 293, 153), (277, 115, 294, 132), (299, 93, 316, 110),
        (299, 111, 316, 128), (299, 129, 316, 146), (286, 74, 303, 91), (297, 54, 314, 71),
        (234, 57, 253, 73)]
INVENTORY_TARGETS = PACK + BODY + [PLATE, PREV, NEXT, CORNER]
# the spell panel (a book or holy symbol tapped): one region the game listens to; nine level
# tabs, six spell lines, ABORT SPELL
SPELLS = (0, 120, 116, 175)
SPELL_TABS = [(1 + 128 * i // 10, 120, 128 * (i + 1) // 10, 127) for i in range(9)]
SPELL_LINES = [(1, 130 + 6 * i, 115, 135 + 6 * i) for i in range(6)]
SPELL_ABORT = (1, 167, 79, 174)
SPELL_TARGETS = SPELL_TABS + SPELL_LINES + [SPELL_ABORT]

STICK = {"move_forward": "up", "move_backward": "down", "turn_left": "left", "turn_right": "right"}
# EOB3's keypad layout: the left/right arrows sidestep, Home / PgUp turn
WALK = {"move_forward": "up", "move_backward": "down", "turn_left": "home", "turn_right": "page up"}
DPAD_WALK = {"up": "up", "down": "down", "left": "home", "right": "page up"}
DIRS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}


def centre(r) -> tuple[int, int]:
    return (r[0] + r[2]) // 2, (r[1] + r[3]) // 2


def neighbour(current, targets, direction):
    """The target nearest `current` that way (by centres), or current."""
    dx, dy = DIRS[direction]
    cx, cy = centre(current)
    best, score = current, None
    for t in targets:
        if t == current:
            continue
        tx, ty = centre(t)
        along = (tx - cx) * dx + (ty - cy) * dy
        if along <= 0:
            continue
        across = abs((tx - cx) * dy) + abs((ty - cy) * dx)
        s = along + 2 * across
        if score is None or s < score:
            best, score = t, s
    return best


MENU_KEYS = {"move_forward": "up", "move_backward": "down", "turn_left": "left", "turn_right": "right"}


class Mapper:
    def __init__(self) -> None:
        self.row = 0
        self.chosen = 0
        self.slot = PACK[0]
        self.pressed = False
        self.spell = SPELL_LINES[0]
        self.swap = False              # (pad swap) picking characters to change places
        self.swap_at = 0               # ... the box framed (0-5)
        self.swap_first = None         # ... the box picked first

    # ---- what's up ----
    @staticmethod
    def screen(live, in_menu: bool = False) -> str:
        """"inventory" (its header listened to), "menu" (the game says a menu is up) or
        "dungeon"."""
        live = set(live)
        if HEADER in live:
            return "inventory"
        if SPELLS in live:
            return "spells"
        return "menu" if in_menu else "dungeon"

    def frame(self, screen: str, rows=(0, 1)):
        """The rectangle to outline: the row in the dungeon, the slot in the inventory;
        None in a menu (the game highlights its own choice)."""
        if screen == "inventory":
            return self.slot
        if screen == "spells":
            return self.spell
        if screen == "dungeon" and self.swap:
            return BOXES3[self.swap_at]
        if screen == "dungeon" and self.row in rows:
            return ROWS[self.row]
        return None

    # ---- input ----
    def release(self) -> list[tuple]:
        if self.pressed:
            self.pressed = False
            return [("release",)]
        return []

    def _click(self, rect, button="left") -> list[tuple]:
        x, y = centre(rect)
        return [("click", x, y, button)]

    def _press(self, rect) -> list[tuple]:
        x, y = centre(rect)
        self.pressed = True
        return [("press", x, y)]

    def apply(self, action: tuple, screen: str, rows=(0, 1)) -> list[tuple]:
        """The inputs for one gamepad.Pad action on `screen`, `rows` the party rows that
        hold someone."""
        if screen != "dungeon":
            self.swap, self.swap_first = False, None       # (swap mode is the dungeon's only)
        if screen == "menu":
            return self._menu(action)
        if screen == "inventory":
            return self._inventory(action)
        if screen == "spells":
            return self._spells(action)
        return self._dungeon(action, list(rows) or [0])

    def _dungeon(self, action, rows):
        kind = action[0]
        if self.row not in rows:
            self.row, self.chosen = rows[0], 0
        if self.swap:
            return self._swap(action, rows)        # (the chord again while picking: ignored there)
        if kind == "swap":
            self.swap, self.swap_first = True, None
            self.swap_at = 2 * self.row + self.chosen
            return []
        if kind in WALK:
            return [("key", WALK[kind])]
        if kind == "dpad":
            return [("key", DPAD_WALK[action[1]])]
        if kind == "strafe_left":
            return [("key", "left")]
        if kind == "strafe_right":
            return [("key", "right")]
        if kind in ("face_tap", "face_hold"):
            who, hand = action[1], action[2]
            self.chosen = who
            rect = HANDS[2 * (2 * self.row + who) + hand]
            return self._click(rect, "right") if kind == "face_tap" else self._press(rect)
        if kind == "l2":
            later = [r for r in rows if r > self.row]
            self.row = later[0] if later else rows[0]
            return []
        if kind == "inventory":
            return self._click(PORTRAITS[2 * self.row + self.chosen])
        if kind == "escape":
            return self._click(CAMP)
        if kind == "flick":
            area = FLICK_AREAS.get(action[1])
            return self._click(area) if area else []
        return []

    def _swap(self, action, rows):
        """(pad swap) The frame between the drawn rows' boxes; A right-clicks the name (EOB3's
        own swap: "Swapping. . ." then the second name); B / Back lets go (the first name
        right-clicked again); Start ends it too (then the inventory)."""
        kind = action[0]
        boxes = [BOXES3[2 * r + c] for r in rows for c in range(2)]
        if kind == "dpad" or kind in ("move_forward", "move_backward", "turn_left", "turn_right"):
            d = action[1] if kind == "dpad" else STICK[kind]
            self.swap_at = BOXES3.index(neighbour(BOXES3[self.swap_at], boxes, d))
            return []
        name_click = lambda i: self._click(NAMES[i], "right")
        if kind == "face_tap" and action[3] == "a":
            out = name_click(self.swap_at)
            if self.swap_first is None:
                self.swap_first = self.swap_at
            else:
                self.swap, self.swap_first = False, None
            return out
        if (kind == "face_tap" and action[3] == "b") or kind in ("escape", "inventory"):
            out = name_click(self.swap_first) if self.swap_first is not None else []
            self.swap, self.swap_first = False, None
            if kind == "inventory":
                out += self._dungeon(action, rows)
            return out
        return []

    def _inventory(self, action):
        kind = action[0]
        if kind in STICK or kind == "dpad":
            d = STICK.get(kind) or action[1]
            self.slot = neighbour(self.slot, INVENTORY_TARGETS, d)
            return []
        if kind == "face_tap":
            return self._click(self.slot, "right")
        if kind == "face_hold":
            return self._press(self.slot)
        if kind == "l2":
            return self._click(PREV)
        if kind == "r2":
            return self._click(NEXT)
        if kind in ("strafe_left", "strafe_right"):
            return self._click(CORNER)
        if kind in ("inventory", "escape"):
            return self._click(HEADER)
        return []

    def _spells(self, action):
        kind = action[0]
        if kind == "dpad":
            self.spell = neighbour(self.spell, SPELL_TARGETS, action[1])
            return []
        if kind in ("move_forward", "move_backward"):
            self.spell = neighbour(self.spell, SPELL_TARGETS, STICK[kind])
            return []
        if (kind == "face_tap" and action[3] == "b") or kind == "escape":
            return self._click(SPELL_ABORT)
        if kind in ("face_tap", "inventory"):
            return self._click(self.spell)
        return []

    @staticmethod
    def _menu(action):
        kind = action[0]
        if kind in MENU_KEYS:
            return [("key", MENU_KEYS[kind])]
        if kind == "dpad":
            return [("key", action[1])]
        if (kind == "face_tap" and action[3] == "a") or kind == "inventory":
            return [("key", "return")]
        if (kind == "face_tap" and action[3] == "b") or kind == "escape":
            return [("key", "escape")]
        return []
