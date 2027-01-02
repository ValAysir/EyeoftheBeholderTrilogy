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
               right click - attack, cast -, hold a left click held - take, put); L2 / R2
               the next / previous row with someone in it; Start the chosen character's inventory; Back
               CAMP; the right stick flicked into the view's areas
    inventory  stick / D-pad between the slots, the plate, the arrows and the page corner;
               X / Y / A: a tap uses a book, symbol, potion, wand or food where it lies and
               takes or puts anything else, a hold takes or puts; L2 / R2 the previous / next
               character; L1 / R1 the page; B, Start or Back closes it
    target     (EOB3 asks which character: a spell, the camp) stick / D-pad the frame, A
               chooses, B or Back cancels
    menu       (the game's own "a menu or dialog is up": spells, the camp, dialogs, the
               save / restore list, the title - they take keys) stick / D-pad the arrow
               keys, A (or Start) Enter, B or Back Esc; the game highlights the choice

Which screen is up comes from the host: the inventory when its header region is live
(the scripts listen to it only then), a menu when the game says so (aesop.eye.ui_screen),
else the dungeon; which party rows hold someone from what's drawn.

Pure Python (no pygame): rectangles are (x0, y0, x1, y1) on the 320x200 screen.
"""
from __future__ import annotations

import math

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
VIEW = (0, 0, 175, 119)
AHEAD = (24, 151)                            # the wall ahead's sides (what's further out is on other walls)
FLICK_ORIGIN = (88, 60)                      # as gamepad.py's (EOB1/2): a flick goes for what's nearest its way from here
FLICK_ANGLES = {"right": 0, "up_right": 45, "up": 90, "up_left": 135, "left": 180}
FLICK_SPREAD, FLICK_NEAR = 50, 16
LOW, UNDERFOOT = 80, 104                     # lower than these: on the floor ahead, on the party's own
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
SPELL_SCROLL = [(87, 167, 100, 174), (102, 167, 115, 174)]        # (its up / down arrows: past six spells)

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


SPELL_PLUS_X, SPELL_MINUS_X = 10, 26        # the memorise page's [+] and [-] columns
MENU_KEYS = {"move_forward": "up", "move_backward": "down", "turn_left": "left", "turn_right": "right"}


USE_IN_PLACE = ("spellbook", "holy symbol", "potion", "wand", "rations")   # (as gamepad.USE_IN_PLACE)


class Look:
    """What the pad needs to know about the game (the host answers; these: nothing known)."""

    def holding(self) -> bool:
        """An item on the pointer?"""
        return False

    def usable(self, rect) -> bool:
        """The inventory slot holds something a tap uses where it lies (USE_IN_PLACE)?"""
        return False

    def floor(self, ahead: bool, side: int) -> bool:
        """An item on the floor: this square or the one ahead, its left (0) / right (1) half?"""
        return False

    def features(self) -> list:
        """What's drawn on the walls and the floor and can be clicked: [(its rectangle, "lock", "door" or "")]."""
        return []

    def open_ahead(self) -> bool:
        """The square ahead can take an item (no wall, door or the like)?"""
        return False

    def camp_menu(self) -> bool:
        """The camp's own menu is up (nothing over it)?"""
        return False

    def save_name(self) -> str | None:
        """A name for the save being named, when none is typed yet."""
        return None

    def spell_page(self) -> bool:
        """The camp's memorise / pray page is up?"""
        return False

    def spells(self) -> tuple:
        """(the spell panel's level tab, how many spells it lists from this page on, its tabs,
        the page)"""
        return 0, 0, 9, 0


class Mapper:
    def __init__(self) -> None:
        self.look = Look()
        self.target = 0                # the box framed while EOB3 asks "which character?"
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
        if screen == "target":
            return BOXES3[self.target]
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
        if screen == "target":
            return self._target(action, list(rows) or [0])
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
        if kind == "r2":                           # (as EOB1/2: the row above, round to the last)
            before = [r for r in rows if r < self.row]
            self.row = before[-1] if before else rows[-1]
            return []
        if kind == "inventory":
            return self._click(PORTRAITS[2 * self.row + self.chosen])
        if kind == "escape":
            return self._click(CAMP)
        if kind == "flick":
            area = self._flick(action[1])
            return self._click(area) if area else []
        return []

    def _flick(self, way):
        """The view's area a flick reaches, as EOB1/2's: what lies on the floor that way, a
        held item put down there, else the wall ahead."""
        look = self.look
        if way in ("left", "right"):
            side = way == "right"
            if (look.holding() and look.open_ahead()) or (not look.holding() and look.floor(True, side)):
                return (FAR_LEFT, FAR_RIGHT)[side]
        elif way == "down" and not look.holding() and not look.floor(False, 0) and look.floor(False, 1):
            return NEAR_RIGHT                      # (whichever side has something)
        elif way == "up":
            if look.holding() and look.open_ahead():
                return UP_RIGHT                    # (thrown, from the right side)
            if not look.holding():
                for side in (0, 1):
                    if look.open_ahead() and look.floor(True, side):
                        return (FAR_LEFT, FAR_RIGHT)[side]
        elif way in ("up_left", "up_right") and not look.holding() and look.open_ahead():
            side = way == "up_right"
            if look.floor(True, side):
                return (FAR_LEFT, FAR_RIGHT)[side]
        return self._aim(way) or FLICK_AREAS.get(way)

    def _aim(self, way):
        """(our fix, as EOB1/2's gamepad.wall_target) The thing on the wall ahead - a plaque, button, lever, lock ... -
        that lies the way of the flick, as a rectangle to click the middle of. EOB3 listens to each thing's own
        rectangle only, and the middle of the wall is beside nearly all of them. Two in a row (a lever under a plaque):
        up is the one nearer the middle, up and to a side the higher. Down: a lock in the floor underfoot."""
        found = []
        for (x0, y0, x1, y1), kind in self.look.features():
            r = max(x0, VIEW[0]), max(y0, VIEW[1]), min(x1, VIEW[2]), min(y1, VIEW[3])
            if r[0] <= r[2] and r[1] <= r[3] and AHEAD[0] <= centre(r)[0] <= AHEAD[1]:
                found.append((r, kind))
        if way == "down":
            under = [r for r, kind in found if centre(r)[1] >= UNDERFOOT and (kind == "lock" or not self.look.holding())]
            return under[0] if under else None
        if way not in FLICK_ANGLES:
            return None
        best = None
        for r, kind in found:
            x, y = centre(r)
            if y >= UNDERFOOT:
                continue
            vx, vy = x - FLICK_ORIGIN[0], max(0, FLICK_ORIGIN[1] - y)
            away = math.hypot(vx, vy)
            angle = 90.0 if away < FLICK_NEAR else math.degrees(math.atan2(vy, vx))
            off = abs(angle - FLICK_ANGLES[way])
            if off <= FLICK_SPREAD:
                rank = (y >= LOW, kind == "door", round(off), away if way == "up" else y)
                if best is None or rank < best[0]:
                    best = rank, r
        if best is None:
            return None
        r, (x, y) = best[1], centre(FLICK_AREAS[way])
        return FLICK_AREAS[way] if r[0] <= x <= r[2] and r[1] <= y <= r[3] else r     # (drawers: each its own place)

    def _target(self, action, rows):
        """EOB3 asks for a character (a spell's target, the camp's "which mage?"): the frame
        moves between the boxes, A chooses, B / Back cancels (its own Esc)."""
        kind = action[0]
        boxes = [BOXES3[2 * r + c] for r in rows for c in range(2)]
        if BOXES3[self.target] not in boxes:
            self.target = 0
        if kind == "dpad" or kind in STICK:
            d = action[1] if kind == "dpad" else STICK[kind]
            self.target = BOXES3.index(neighbour(BOXES3[self.target], boxes, d))
            return []
        if (kind == "face_tap" and action[3] == "a") or kind == "inventory":
            return self._click(PORTRAITS[self.target])
        if (kind == "face_tap" and action[3] == "b") or kind == "escape":
            return [("key", "escape")]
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
        if kind in ("face_tap", "face_hold") and len(action) > 3 and action[3] == "b":
            return self._click(HEADER)             # (as EOB1/2: B leaves)
        if kind == "face_tap":                     # (as EOB1/2: a book, potion... used where it lies;
            use = self.slot in PACK + BODY and not self.look.holding() and self.look.usable(self.slot)
            return self._click(self.slot, "right" if use else "left")      # the rest taken / put)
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
        if kind == "flick":                        # (our fix, as EOB1/2's: the view is still there beside it)
            area = self._flick(action[1])
            return self._click(area) if area else []
        return []

    def _spells(self, action):
        """As EOB1/2's book: up / down the level's spells and ABORT SPELL, left / right the level."""
        kind = action[0]
        d = action[1] if kind == "dpad" else STICK.get(kind)
        tab, count, tabs, page = self.look.spells()
        if d in ("left", "right"):
            self.spell = SPELL_LINES[0]
            return self._click(SPELL_TABS[(tab + (1 if d == "right" else -1)) % tabs])
        if d:
            stops = SPELL_LINES[:count] + [SPELL_ABORT] + SPELL_SCROLL[0 if page else 1:2 if count > len(SPELL_LINES) else 1]
            at = stops.index(self.spell) if self.spell in stops else (-1 if d == "down" else 0)
            self.spell = stops[(at + (1 if d == "down" else -1)) % len(stops)]
            return []
        if (kind == "face_tap" and action[3] == "b") or kind == "escape":
            return self._click(SPELL_ABORT)
        if kind in ("face_tap", "inventory"):
            at = self.spell
            if at in SPELL_SCROLL:
                self.spell = SPELL_LINES[0]        # (the page turned: its first spell)
            return self._click(at)
        return []

    def _menu(self, action):
        kind = action[0]
        if kind == "inventory" or (kind == "face_tap" and action[3] == "a"):
            name = self.look.save_name()
            if name:                               # (as EOB1/2: a save given no name gets one)
                return [("text", name), ("key", "return")]
        if self.look.spell_page() and (kind == "inventory" or (kind == "face_tap" and action[3] in "axy")):
            # (memorise / pray: EOB3 takes a spell away when the pointer is over the [-] column,
            #  else adds one. As EOB1/2: X takes away, A / Y adds; below the page: no line lit)
            x = SPELL_MINUS_X if kind == "face_tap" and action[3] == "x" else SPELL_PLUS_X
            return [("move", x, 199), ("key", "return")]
        if kind in MENU_KEYS:
            return [("key", MENU_KEYS[kind])]
        if kind == "dpad":
            return [("key", action[1])]
        if (kind == "face_tap" and action[3] == "a") or kind == "inventory":
            return [("key", "return")]
        if (kind == "face_tap" and action[3] == "b") or kind == "escape":
            if self.look.camp_menu():
                return [("text", "b")]             # (Break Camp: EOB3's Esc only goes to Exit Game)
            return [("key", "escape")]
        return []
