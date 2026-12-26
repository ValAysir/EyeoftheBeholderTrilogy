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
gamepad.py - Playing with a game controller (XInput / any pad SDL knows
as a "game controller"). (our addition)

Not a mouse pointer on a stick: the pad drives the game's own actions.

    left stick up / down      step forward / back
    left stick left / right   turn left / right
    Start                     inventory (open / close)
    Back (Select)             camp - or, like Esc, first closes a letter,
                              the spellbook or a swap; in the camp it backs out

    L1 / R1                   step sideways left / right (held: keeps going)

  The party, a row at a time (a dim yellow frame shows the row):
    X / Y                     the row's first character: bottom / top hand
    A / B                     the row's second character: bottom / top hand
      tap                     use the hand (attack, cast...) - a right click
      hold                    pick the item up from that hand, or (holding an
                              item) put it there, swapping - a left click
    L2                        the next row (the third is for joined NPCs)

  The inventory (a yellow frame shows the chosen slot):
    left stick                move between the item slots and the plate
    face button, tap          use the item (read a letter, drink a potion,
                              read a scroll... - not weapons); on the plate
                              with food held: eat it
    face button, hold         take the item, or put the held one in
                              (swapping); on the plate: eat
    L2 / R2                   the previous / next character
    L1 / R1                   the previous / next page: items, stats, gambits
  The gambit page: up / down move between ON/OFF, the conditions and the
  actions; a face button opens a choice list (up / down, left / right a
  page; a face button takes the line, Back leaves it as it was).
  A letter being read: a face button turns the page (MORE / OK).
  The held item shows on the chosen slot and moves with it.
    D-pad                     the same as the stick there

  The spellbook (opened by tapping the hand holding the book or symbol):
    D-pad up / down           choose the spell (or ABORT SPELL)
    D-pad left / right        the spell level
    the same face button      cast it (or close the book on ABORT SPELL)
    "on which character?"     a face button picks that character (X/Y the
                              row's first, A/B its second; L2: another row);
                              Back gives up

  The camp's menus:
    D-pad                     move (as the arrow keys)
    A                         choose (Enter)
    B, Back                   back out (Esc)
    X / Y                     memorising: one fewer / one more of a spell

  The title, main menu and character creation (menu_keys):
    left stick or D-pad       move (as the arrow keys)
    A (or Start)              accept (Enter)        B, Back   cancel (Esc)
    Y                         character creation: DELETE the character shown
  Names: up / down change the letter, left / right move along, A accepts.

  The right stick, flicked, reaches into the view like the mouse would:
    down-left / down-right    the party's own square, left / right side
    left / right              a switch, button or lever on the wall ahead
                              that way (e.g. a door's button); else the
                              square ahead, left / right side
    up-left / up / up-right   what's on the wall ahead that way (niches,
                              levers...); else throw from the left / right
                              side (up: right)
    down                      drop on the own square (left side) - or with
                              nothing held, pick up from either side
  With nothing held, a flick picks up what lies there; holding something,
  it puts it down there (or throws it, upwards).

Holding the left stick keeps going: the first step at once, then one
every REPEAT_MS (walking) or TURN_REPEAT_MS (turning). A stick has to be
pushed past PUSH to count and come back below RELEASE before it counts
again, so it doesn't flicker on the edge; the left stick's direction is
the axis pushed furthest, a flick's the nearest of eight.

Pure Python: controllers.py turns Pygame's controller events into the
calls here (axis(), button(), button_up(), tick()), and apply() does the
actions.
"""

from __future__ import annotations

import math

PUSH = 0.55                 # how far (0..1) a stick must go to count
RELEASE = 0.35              # ... and back below this to let go
FLICK = 0.75                # the right stick: this far counts as a flick
REPEAT_MS = 330             # held forward/back: a step this often
TURN_REPEAT_MS = 450        # held left/right: a turn this often
HOLD_MS = 350               # a face button held this long is a "hold", not a tap
DPAD_DELAY_MS = 400         # a D-pad direction held: repeats after this long ...
DPAD_REPEAT_MS = 150        # ... this often
TRIGGER = 0.5               # L2 pulled this far
SWAP_HOLD_MS = 2000         # (our addition) L2 and R2 held together this long: swap places
# (sticks are read once a frame, in tick(): a pad reports x and y separately,
# and halfway between them a stick can seem to point somewhere it never did)

STICK_ACTIONS = {"up": "move_forward", "down": "move_backward",
                 "left": "turn_left", "right": "turn_right"}
BUTTON_ACTIONS = {"start": "inventory", "back": "escape"}
# Face buttons -> (character in the row: 0 first / 1 second, hand: 0 top / 1 bottom)
FACE_BUTTONS = {"x": (0, 1), "y": (0, 0), "a": (1, 1), "b": (1, 0)}
DPAD = {"dpad_up": "up", "dpad_down": "down", "dpad_left": "left", "dpad_right": "right"}
# The face buttons in the camp's menus (as keys).
CAMP_KEYS = {"a": "enter", "b": "esc", "x": "minus", "y": "plus"}
SHOULDERS = {"lb": "strafe_left", "rb": "strafe_right"}

# Flick directions (eight, by angle; 0 = right, counting anticlockwise).
FLICKS = ("right", "up_right", "up", "up_left", "left", "down_left", "down", "down_right")


class Pad:
    """The controllers' state (several pads together act as one)."""

    def __init__(self):
        self.x = self.y = 0.0          # left stick, -1..1 (y down)
        self.rx = self.ry = 0.0        # right stick
        self.trigger = 0.0             # L2, 0..1
        self.trigger_r = 0.0           # R2
        self.trigger_r_armed = True
        self.shoulders: dict[str, int] = {}  # L1/R1 held -> ms until it repeats
        self.dpad: dict[str, int] = {}       # D-pad held -> ms until it repeats
        self.held: str | None = None   # left stick direction being held
        self.wait = 0                  # ms until it repeats
        self.flick_armed = True
        self.trigger_armed = True
        self.chord_ms = 0              # (our addition) L2 and R2 both held: for this long (-1: swap sent)
        self.chord_seen = False        # both were down together since one last was: no l2/r2
        self.faces: dict[str, list] = {}   # face button -> [ms held, hold done]
        self.pending: list[tuple] = []
        self.used = False              # (any input yet: the row frame shows)

    # -- input --
    def axis(self, name: str, value: float) -> None:
        """'leftx' / 'lefty' / 'rightx' / 'righty' -1..1 (up is negative),
        'lefttrigger' 0..1."""
        if name == "leftx":
            self.x = value
        elif name == "lefty":
            self.y = value
        elif name == "rightx":
            self.rx = value
        elif name == "righty":
            self.ry = value
        elif name == "lefttrigger":
            self.trigger = value
        elif name == "righttrigger":
            self.trigger_r = value
        else:
            return
        if abs(value) >= RELEASE:
            self.used = True

    def button(self, name: str) -> None:
        """A button pressed: 'start', 'back', 'a', ..."""
        self.used = True
        if name in FACE_BUTTONS:
            self.faces[name] = [0, False]
            return
        if name in SHOULDERS:
            self.shoulders[name] = REPEAT_MS
            self.pending.append((SHOULDERS[name],))
            return
        if name in DPAD:
            self.dpad[name] = DPAD_DELAY_MS
            self.pending.append(("dpad", DPAD[name]))
            return
        action = BUTTON_ACTIONS.get(name)
        if action:
            self.pending.append((action,))

    def button_up(self, name: str) -> None:
        self.shoulders.pop(name, None)
        self.dpad.pop(name, None)
        state = self.faces.pop(name, None)
        if state is not None and not state[1]:
            self.pending.append(("face_tap",) + FACE_BUTTONS[name] + (name,))

    def release_all(self) -> None:
        """The pad was unplugged: nothing is held any more."""
        self.x = self.y = self.rx = self.ry = self.trigger = self.trigger_r = 0.0
        self.held = None
        self.faces.clear()
        self.shoulders.clear()
        self.dpad.clear()
        self.flick_armed = self.trigger_armed = self.trigger_r_armed = True
        self.chord_ms, self.chord_seen = 0, False

    # -- the sticks --
    def _direction(self, threshold: float) -> str | None:
        ax, ay = abs(self.x), abs(self.y)
        if max(ax, ay) < threshold:
            return None
        if ay >= ax:
            return "up" if self.y < 0 else "down"
        return "left" if self.x < 0 else "right"

    def _stick(self) -> None:
        if self.held is not None:
            if self._direction(RELEASE) == self.held:
                return
            self.held = None
        d = self._direction(PUSH)
        if d is not None:
            self.held = d
            self.pending.append((STICK_ACTIONS[d],))
            self.wait = TURN_REPEAT_MS if d in ("left", "right") else REPEAT_MS

    def _flick(self) -> None:
        r = math.hypot(self.rx, self.ry)
        if not self.flick_armed:
            if r < RELEASE:
                self.flick_armed = True
            return
        if r >= FLICK:
            angle = math.degrees(math.atan2(-self.ry, self.rx)) % 360
            self.pending.append(("flick", FLICKS[int((angle + 22.5) // 45) % 8]))
            self.flick_armed = False

    def _trigger(self, dt: int = 0) -> None:
        """L2 / R2 act when let go (our change: so both can be held for the swap). Both held
        together: SWAP_HOLD_MS from the second going down gives ("swap",) once, and neither
        acts when let go (a chord, finished or not)."""
        if self.trigger_armed and self.trigger >= TRIGGER:
            self.trigger_armed = False                 # (L2 down)
        if self.trigger_r_armed and self.trigger_r >= TRIGGER:
            self.trigger_r_armed = False               # (R2 down)
        if not self.trigger_armed and not self.trigger_r_armed:
            if self.chord_ms >= 0:                     # (both down: counting)
                self.chord_ms += dt
                if self.chord_ms >= SWAP_HOLD_MS:
                    self.pending.append(("swap",))
                    self.chord_ms = -1                 # (done: once)
            self.chord_seen = True
        if not self.trigger_armed and self.trigger < TRIGGER / 2:
            self.trigger_armed = True                  # (L2 up)
            if not self.chord_seen:
                self.pending.append(("l2",))
        if not self.trigger_r_armed and self.trigger_r < TRIGGER / 2:
            self.trigger_r_armed = True                # (R2 up)
            if not self.chord_seen:
                self.pending.append(("r2",))
        if self.trigger_armed and self.trigger_r_armed:     # (both up: start afresh)
            self.chord_ms, self.chord_seen = 0, False
        elif self.trigger_armed or self.trigger_r_armed:
            self.chord_ms = 0 if self.chord_ms >= 0 else -1      # (one let go: the count restarts)

    # -- time --
    def tick(self, dt: int) -> list[tuple]:
        """Advance the clock; returns the actions due now (and clears them)."""
        held = self.held
        self._stick()
        if self.held is not None and self.held == held:
            self.wait -= dt
            if self.wait <= 0:
                self.pending.append((STICK_ACTIONS[self.held],))
                self.wait += TURN_REPEAT_MS if self.held in ("left", "right") else REPEAT_MS
                self.wait = max(self.wait, 1)
        self._flick()
        self._trigger(dt)
        for name in self.shoulders:
            self.shoulders[name] -= dt
            if self.shoulders[name] <= 0:
                self.pending.append((SHOULDERS[name],))
                self.shoulders[name] = max(1, self.shoulders[name] + REPEAT_MS)
        for name in self.dpad:
            self.dpad[name] -= dt
            if self.dpad[name] <= 0:
                self.pending.append(("dpad", DPAD[name]))
                self.dpad[name] = max(1, self.dpad[name] + DPAD_REPEAT_MS)
        for name, state in self.faces.items():
            state[0] += dt
            if not state[1] and state[0] >= HOLD_MS:
                state[1] = True
                self.pending.append(("face_hold",) + FACE_BUTTONS[name] + (name,))
        out, self.pending = self.pending, []
        return out


# --- Menus outside the game (main menu, character creation, title) -------------------------

# Pad actions -> the keys those screens take: the left stick and D-pad move,
# A accepts, B (and Back) cancels; Y = "delete" (character creation's DELETE).
_MENU_STICK = {"move_forward": "up", "move_backward": "down", "turn_left": "left", "turn_right": "right"}
MENU_FACE_KEYS = {"a": "enter", "b": "esc", "y": "delete"}


def menu_keys(actions) -> list[str]:
    out = []
    for a in actions:
        if a[0] in _MENU_STICK:
            out.append(_MENU_STICK[a[0]])
        elif a[0] == "dpad":
            out.append(a[1])
        elif a[0] == "face_tap" and len(a) > 3 and a[3] in MENU_FACE_KEYS:
            out.append(MENU_FACE_KEYS[a[3]])
        elif a[0] == "escape":
            out.append("esc")
        elif a[0] == "inventory":                 # (Start: as A)
            out.append("enter")
    return out


# --- Doing it ------------------------------------------------------------------------------

def rows(game) -> list[int]:
    """The rows (0-2) with someone in them."""
    return [r for r in range(3) if any(ci < len(game.party) and game.party[ci].present
                                       for ci in (r * 2, r * 2 + 1))]


def next_row(game, step: int = 1) -> None:
    """The controller's row: the next one down with anyone in it (step 1,
    L2), or up (step -1, R2 - our addition); round from the end."""
    have = rows(game) or [0]
    if step < 0:
        row = game.pad_row if game.pad_row is not None else len(game.party)
        earlier = [r for r in have if r < row]
        game.pad_row = earlier[-1] if earlier else have[-1]
        return
    row = game.pad_row if game.pad_row is not None else -1
    later = [r for r in have if r > row]
    game.pad_row = later[0] if later else have[0]


# --- The inventory ------------------------------------------------------------------------

FIRST_SLOT = 2                       # (the top of the backpack)
SLOT_EAT = 27                        # (not a slot: the plate, the eat button)
NUM_STOPS = 28
_STICK_MOVES = {"move_forward": (0, -1), "move_backward": (0, 1), "turn_left": (-1, 0), "turn_right": (1, 0)}


def slot_rect(slot: int) -> tuple[int, int, int, int]:
    """An inventory slot's box (x, y, w, h), original screen coordinates."""
    import hud as H
    if slot == SLOT_EAT:
        x, y, w, h = H.INV_BUTTON_EAT
        return x - 1, y - 1, w + 2, h + 2
    x, y = H.INV_SLOT_X[slot], H.INV_SLOT_Y[slot]
    if slot in (25, 26):                       # the rings' small boxes
        return x - 1, y - 1, 11, 11
    return x - 1, y - 1, 18, 18


def slot_neighbour(slot: int, dx: int, dy: int) -> int:
    """The nearest slot from `slot` in a direction (or `slot` if none):
    only slots roughly that way; distance along the way counts once,
    sideways two and a half times."""
    import hud as H
    def centre(s):
        x, y, w, h = slot_rect(s)
        return x + w / 2, y + h / 2
    cx, cy = centre(slot)
    best, best_score = slot, None
    for s in range(NUM_STOPS):
        if s == slot:
            continue
        sx, sy = centre(s)
        along = (sx - cx) * dx + (sy - cy) * dy
        side = abs((sx - cx) * dy) + abs((sy - cy) * dx)
        if along < 4 or along < 0.6 * side:     # (only slots within ~60 degrees of the way)
            continue
        score = along + 2.5 * side
        if best_score is None or score < best_score:
            best, best_score = s, score
    return best


def inventory_action(game, action) -> None:
    """The pad on the inventory screen: the stick moves the chosen slot, the
    face buttons take and put items, L2/R2 change character."""
    name = action[0]
    if name in ("face_tap", "face_hold") and len(action) > 3 and action[3] == "b":
        # (our addition) B backs out: a gambit's open list first, else the inventory
        if not (game.inventory_page == 3 and game.gambit_sheet.cancel()):
            game.close_inventory()
        return
    if name == "l2":
        game.inventory_step(-1)
        return
    if name == "r2":
        game.inventory_step(+1)
        return
    if name in ("strafe_left", "strafe_right"):   # L1 / R1: items, stats, gambits
        game.inventory_page_step(-1 if name == "strafe_left" else 1)
        return
    if game.inventory_page == 3:
        gambit_action(game, action)
        return
    if game.inventory_page != 1:              # (the stats page has no slots)
        return
    if game.pad_slot is None:
        game.pad_slot = FIRST_SLOT
    if name == "dpad":
        name = {"up": "move_forward", "down": "move_backward", "left": "turn_left", "right": "turn_right"}[action[1]]
    if name in _STICK_MOVES:
        game.pad_slot = slot_neighbour(game.pad_slot, *_STICK_MOVES[name])
    elif game.pad_slot == SLOT_EAT:
        if name in ("face_tap", "face_hold"):
            game.eat()
    elif name == "face_hold":
        game.inventory_slot(game.pad_slot)
    elif name == "face_tap":
        # (a tap uses an item that can be used where it lies; otherwise - holding
        #  an item, an empty slot, armour, a weapon - it takes / puts like a hold)
        if game.hand or not use_slot_item(game, game.inventory_char, game.pad_slot):
            game.inventory_slot(game.pad_slot)


def gambit_action(game, action) -> None:
    """The pad on the gambit page: up / down move between the ON/OFF switch,
    conditions and actions (or along an open list), left / right a page of
    the list, a face button opens the list / takes the line; Back closes
    the list (game.escape)."""
    c = game.party[game.inventory_char]
    sheet = game.gambit_sheet
    name = action[0]
    if name == "dpad":
        name = {"up": "move_forward", "down": "move_backward", "left": "turn_left", "right": "turn_right"}[action[1]]
    if name in ("move_forward", "move_backward"):
        sheet.move(c, -1 if name == "move_forward" else 1)
    elif name in ("turn_left", "turn_right"):
        if sheet.picking is not None:
            import gambits
            sheet.move(c, (-1 if name == "turn_left" else 1) * gambits.PICK_ROWS)
        else:
            sheet.move(c, -1 if name == "turn_left" else 1)
    elif name in ("face_tap", "face_hold"):
        if sheet.picking is not None:
            sheet.choose(c)
        elif sheet.cursor >= sheet.all_field(c):   # (the whole party's switch)
            sheet.toggle_all(game.party)
        else:
            sheet.activate(c)


# Items a tap uses where they lie (the rest a tap takes): books, symbols, food,
# letters, potions, wands. (Not scrolls: the original reads them from a hand,
# where the spell's target and cooldown belong - a tap takes them.)
USE_IN_PLACE = (5, 6, 7, 11, 14, 18)


def use_slot_item(game, ci: int, slot: int) -> bool:
    """Use an item where it lies in the inventory, as if in a hand (our
    addition: the original only uses items from the hands). Only those that
    can be used (USE_IN_PLACE) - swinging a weapon from the backpack, or
    "using" armour, would make no sense. True if it was used."""
    import actions
    item = game.party[ci].inventory[slot]
    if not item or game.items is None:
        return False
    if actions.kind_of(game, item) not in USE_IN_PLACE:
        return False
    actions.use_hand(game, ci, slot)
    return True


# --- The spellbook ------------------------------------------------------------------------

def target_neighbour(ci: int, direction: str, present) -> int:
    """The box next to ci the D-pad way (two columns, three rows), skipping
    empty places; ci itself at an edge."""
    col, row = ci & 1, ci >> 1
    if direction in ("left", "right"):
        other = (row << 1) | (1 if direction == "right" else 0)
        return other if other in present else ci
    step = 1 if direction == "down" else -1
    r = row + step
    while 0 <= r <= 2:
        for cand in ((r << 1) | col, (r << 1) | (col ^ 1)):
            if cand in present:
                return cand
        r += step
    return ci


def book_action(game, action) -> bool:
    """The pad while the spellbook is open (or a spell wants a target).
    Returns True if the action was used up here."""
    import spells
    b = game.book
    name = action[0]
    if b.casting:                              # "Cast spell on which character?"
        # (our addition) a frame on one box: the D-pad moves it, A casts, B aborts
        present = [i for i, c in enumerate(game.party[:6]) if c.present]
        if getattr(game, "pad_target", None) not in present:
            game.pad_target = b.char if b.char in present else (present[0] if present else None)
        if name == "dpad" and game.pad_target is not None:
            game.pad_target = target_neighbour(game.pad_target, action[1], present)
            return True
        if name in ("face_tap", "face_hold"):
            button = action[3] if len(action) > 3 else "a"
            if button == "b":
                game.pad_target = None
                spells.choose_target(game, None)
            elif button == "a" and game.pad_target is not None:
                ci, game.pad_target = game.pad_target, None
                spells.choose_target(game, ci)
            return True
        return False
    if b.scroll_slot or not b.open:
        return False
    if game.inventory_char is not None:        # (the inventory's open over it: the pad is the inventory's -
        return False                           #  in the wide layout the book shows beside it)
    if name == "dpad":
        d = action[1]
        if d in ("left", "right"):
            spells.click_tab(game, (b.level + (1 if d == "right" else -1)) % 5)
        else:
            book_move(game, 1 if d == "down" else -1)
        return True
    if name in ("face_tap", "face_hold") and game.inventory_char is None:
        # (our addition) The face button that opened the book is the book's
        # while it's open, whichever row is chosen now: a tap casts the
        # chosen spell (or, on ABORT SPELL, closes the book), a hold closes it.
        # (Opened with the mouse: the caster's own hands work it, as before.)
        ci = (game.pad_row or 0) * 2 + action[1]
        opener = getattr(game, "pad_book", None)
        button = action[3] if len(action) > 3 else None
        if (opener is not None and button == opener[2]) or (opener is None and ci == b.char and name == "face_tap"):
            if name == "face_hold" or b.selected == 6:
                spells.close_book(game)
            else:
                spells.click_line(game, b.selected)
            return True
    return False


def book_move(game, step: int) -> None:
    """Choose the next / previous memorised spell of the level (then ABORT
    SPELL, then round again); the list scrolls to show it."""
    b = game.book
    avail = b.slots(game)
    base = b.level * 10
    entries = [i for i in range(9) if avail[base + i] > 0] + [None]       # None: ABORT SPELL
    cur = None if b.selected == 6 else b.offset + b.selected
    i = entries.index(cur) if cur in entries else -1 if step > 0 else 0
    new = entries[(i + step) % len(entries)]
    if new is None:
        b.selected = 6
    else:
        b.offset = 0 if new < 6 else 6
        b.selected = new - b.offset
    import spells
    spells._remember(game, b)


def held_item_at(game) -> tuple[int, int]:
    """Where an item held with the pad shows (original screen coordinates):
    on the chosen inventory slot, else the bottom middle of the view."""
    if game.inventory_char is not None and game.inventory_page == 1 and game.pad_slot is not None:
        x, y, w, h = slot_rect(game.pad_slot)
        return x + w // 2 + 4, y + h // 2 + 4
    return PAD_ITEM_AT


PAD_ITEM_AT = (88, 104)              # the bottom middle of the view


# Flick -> the view's click areas (original screen coordinates; see Game.click_view).
_UP_POINTS = {"up_left": (40, 30), "up": (100, 50), "up_right": (136, 30)}
_FLOOR = {"down_left": 0, "down_right": 1, "left": 2, "right": 3}


FLICK_ORIGIN = (88, 60)              # (the view's middle: wall targets are aimed at from here)
FLICK_ANGLES = {"right": 0, "up_right": 45, "up": 90, "up_left": 135, "left": 180}
FLICK_SPREAD = 50                    # a target counts if within this many degrees of the flick


def wall_target(game, direction: str):
    """The point on the wall ahead (a lever, a door's button, a niche...)
    that lies the way of the flick, or None."""
    if direction not in FLICK_ANGLES:
        return None
    if direction in ("left", "right") and _floor_spot_ahead(game):
        if not game.hand and _floor_item(game, _FLOOR[direction]):
            return None                       # (something lying there: picked up first)
        # (our addition) a floor spot (the tropelet seed's soil): left / right reach its halves
        side = [t for t in game.wall_targets() if (t[0] < FLICK_ORIGIN[0]) == (direction == "left")]
        if side:
            return min(side, key=lambda t: abs(t[0] - FLICK_ORIGIN[0]))
    best, best_diff = None, None
    for tx, ty in game.wall_targets():
        # (things low on the wall count as level with the middle: near it "up",
        # further out "left" / "right" - down flicks are for the floor)
        vx, vy = tx - FLICK_ORIGIN[0], max(0, FLICK_ORIGIN[1] - ty)
        angle = 90.0 if math.hypot(vx, vy) < 16 else math.degrees(math.atan2(vy, vx)) % 360
        diff = abs((angle - FLICK_ANGLES[direction] + 180) % 360 - 180)
        if diff <= FLICK_SPREAD and (best_diff is None or diff < best_diff):
            best, best_diff = (tx, ty), diff
    return best


def _floor_item(game, area: int) -> bool:
    """Something lying on the floor area a flick reaches (2 / 3: the square ahead's halves)."""
    from games import T
    p = game.player
    ax, ay = game.level.ahead(p.x, p.y, p.facing)
    spot = T.DROP_POS_INDEX[(p.facing << 2) + area]
    return any(game.items.items[i].pos == spot for i in game.items.ring(ay * 32 + ax))


def _floor_spot_ahead(game) -> bool:
    spot = getattr(game, "floor_spot", None)
    if spot is None or game.level is None:
        return False
    p = game.player
    ax, ay = game.level.ahead(p.x, p.y, p.facing)
    return game.level.in_bounds(ax, ay) and spot(ay * 32 + ax)


def flick(game, direction: str) -> None:
    """Reach into the view: use what's on the wall that way, pick up, put
    down, throw."""
    if game.items is None:
        return
    target = wall_target(game, direction)
    if target is not None and game.click_wall(target):
        return
    if direction in _FLOOR:
        game.floor_click(_FLOOR[direction])
    elif direction == "down":
        if game.hand:
            game.floor_click(0)
        else:                                    # whichever side has something
            game.floor_click(0)
            if not game.hand:
                game.floor_click(1)
    else:
        had = game.hand
        if not game.click_view(_UP_POINTS[direction]) and not had:
            # nothing on the wall: the items ahead on that side (both, straight up)
            for area in {"up_left": (2,), "up": (2, 3), "up_right": (3,)}[direction]:
                game.floor_click(area)
                if game.hand:
                    break


BUTTON_STYLES = ("xbox", "playstation", "off")     # (Preferences: which symbols, or none)


def hand_buttons(game) -> dict:
    """(our addition) Which face button uses which hand right now: {(character,
    hand): "a" / "b" / "x" / "y"} for the controller's row - drawn as small
    symbols on those hands (hud.draw_button). Empty when the controller isn't
    in use, the party's boxes aren't what the buttons work on (a camp menu,
    a letter, choosing a spell's target), or Preferences has them off."""
    if getattr(game, "pref_buttons", "xbox") == "off" or game.pad_row is None \
            or not getattr(game, "pad_cursor", False) or game.camp is not None or game.defeated \
            or game.parchment is not None or game.inventory_char is not None:
        return {}
    book = game.book
    if book is not None and book.casting:
        return {}
    out = {}
    opener = getattr(game, "pad_book", None) if book is not None and book.open else None
    for button, (col, hand) in FACE_BUTTONS.items():
        if opener is not None and button == opener[2]:
            continue                           # (the book's while it's open: shown by ABORT SPELL)
        ci = game.pad_row * 2 + col
        if ci < len(game.party) and game.party[ci].flags & 1:
            out[(ci, hand)] = button
    return out


def swap_present(game) -> list[int]:
    return [i for i, c in enumerate(game.party) if c.present]


def target_shown(game):
    """(our addition) The character the target highlight is on: a spell's target being
    chosen, or the pad's swap; else None."""
    target = getattr(game, "pad_target", None)
    if target is None:
        return None
    book = getattr(game, "book", None)
    if getattr(game, "pad_swap", False) or (book is not None and book.casting):
        return target
    return None


def swap_action(game, action) -> bool:
    """(our addition) The pad's swap mode: the D-pad / stick move the highlight, A picks (as
    a right-click on the name: actions.name_clicked), B / Back lets go. True: handled."""
    import actions
    name = action[0]
    present = swap_present(game)
    if game.pad_target not in present:
        game.pad_target = present[0] if present else None
    if game.pad_target is None:
        game.end_pad_swap()
        return False
    moves = {"move_forward": "up", "move_backward": "down", "turn_left": "left", "turn_right": "right"}
    if name == "dpad" or name in moves:
        game.pad_target = target_neighbour(game.pad_target, action[1] if name == "dpad" else moves[name], present)
        return True
    if name == "escape" or (name == "face_tap" and len(action) > 3 and action[3] == "b"):
        game.end_pad_swap()
        return True
    if name == "face_tap" and len(action) > 3 and action[3] == "a":
        actions.name_clicked(game, game.pad_target)
        if game.swapping is None:
            game.end_pad_swap()
        return True
    if name in ("face_tap", "face_hold", "swap", "l2", "r2", "strafe_left", "strafe_right", "flick"):
        return True                            # (the rest wait while picking)
    return False                               # (Start: the inventory, which ends the mode)


def apply(game, action) -> None:
    """Do a pad action in the game (what the matching key or click would do)."""
    if isinstance(action, str):
        action = (action,)
    name = action[0]
    if game.book is None:                      # (the book's closed: its button is free again)
        game.pad_book = None
    if game.pad_row is None:                   # the pad is in use: show the row
        game.pad_row = (rows(game) or [0])[0]
    game.pad_cursor = True                     # (a held item shows in the view, not at the mouse)
    if game.camp is not None:                  # a dialog has the input: the pad as keys
        key = None
        if name == "escape":
            key = "esc"
        elif name == "dpad":
            key = action[1]
        elif name == "face_tap" and len(action) > 3:
            key = CAMP_KEYS.get(action[3])
        if key:
            game.camp_event("key", key=key)
        return
    if getattr(game, "pad_swap", False) and swap_action(game, action):
        return
    if name == "escape":
        game.escape()
        return
    if game.parchment is not None:
        if name == "face_tap":
            game.parchment_next()              # MORE / OK
        return
    if game.defeated:
        return
    if name == "inventory":
        if game.inventory_char is not None:
            game.close_inventory()
        else:
            game.open_inventory(0)
            if game.pad_slot is None:
                game.pad_slot = FIRST_SLOT
        return
    if game.book is not None and book_action(game, action):
        return
    if game.inventory_char is not None and name != "flick":
        inventory_action(game, action)
        return
    if name == "swap":                         # (our addition) L2+R2 held: pick two to swap
        present = swap_present(game)
        if present and game.book is None:      # (not over the spellbook, nor a spell's target)
            game.pad_swap = True
            row_first = [i for i in present if i >> 1 == game.pad_row]
            game.pad_target = (row_first or present)[0]
            game.swapping = None
        return
    if name == "dpad":
        return                                 # (nothing in the field yet)
    if name == "l2":
        next_row(game)
    elif name == "r2":
        next_row(game, -1)                     # (our addition: the row above)
    elif name in ("face_tap", "face_hold"):
        ci = game.pad_row * 2 + action[1]
        if ci >= len(game.party) or not game.party[ci].present:
            return
        if name == "face_tap":
            import actions
            before = game.book
            actions.use_hand(game, ci, action[2])
            if game.book is not None and game.book is not before and game.book.open:
                # this button now works the book (book_action), on any row
                game.pad_book = (ci, action[2], action[3] if len(action) > 3 else None)
        else:
            game.hand_slot(ci, action[2])
    elif name == "flick":
        flick(game, action[1])
    else:
        getattr(game, name)()
