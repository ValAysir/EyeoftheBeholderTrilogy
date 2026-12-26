# Eye of the Beholder clone in Python
# Copyright (C) 2026 The EOB Python clone authors
#
# Portions of this file are based on ScummVM's kyra engine
# (https://www.scummvm.org), Copyright (C) the ScummVM Team, licensed
# under the GNU General Public License version 3 or later.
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
chargen.py - Making a new party: the original's character generation screen.

Follows ScummVM's CharacterGenerator (engines/kyra/engine/chargen.cpp):

  * the party screen: four boxes; click one (or pick it with the arrow keys
    and press Enter) to create a character there, or to view or delete the
    one already there; PLAY when all four are made;
  * creating a character: race and sex, class, alignment (Esc or BACK goes
    a menu back), then the rolled stats with REROLL, MODIFY, FACES and KEEP,
    a portrait, and a name;
  * MODIFY lets each stat be set by hand within the limits of race and
    class (+/- or the arrow keys; click a stat to pick it; OK when done).

Like the original, everything is drawn straight onto the screen as things
change (`screen`), with a second page (`page2`) holding the button art from
CHARGENB.CPS and a clean copy of the right-hand panel.

The dialogs are generators, driven by camp.Event values (clicks, mouse
moves, keys and ticks) the same way the camp menus are. A key is either a
name ("enter", "esc", "left", "backspace", ...) or the typed character.
"""

from __future__ import annotations

import random

import audio
import hud as H
import rules
from assets import cut_shape, load_image
from camp import Event, TICK
from inventory import DEX_AC_MOD
from party import ALIGNMENT_NAMES, CLASS_NAMES, CLASS_TYPES, RACE_SEX_NAMES, Character

# --- Text (EOB1 DOS English) -------------------------------------------------------

S_PARTY_COMPLETE = "Your party is\rcomplete. Select\rthe PLAY button\ror press 'P' to\rstart the game."
S_AC_HP_LVL = "AC\rHP\rLVL"
S_SELECT_BOX = "Select the box of\rthe character you\rwish to create or\rview."
S_SELECT_RACE = "SELECT RACE:"
S_SELECT_CLASS = "SELECT CLASS:"
S_SELECT_ALIGNMENT = "SELECT ALIGNMENT:"
S_NAME = "Name:"
S_ENTERING = "  Entering game.\r  Please wait."
STAT_SHORT = ("STR", "INT", "WIS", "DEX", "CON", "CHA")

# GUI colours (EOB1 VGA)
WHITE, LIGHT_RED, DARK_RED, LIGHT_BLUE, BLUE, BLACK = 15, 6, 8, 9, 2, 12

ESC = -2                 # what a menu returns when Esc / BACK was chosen

# --- Rules tables (eob1_dos.h and chargen.cpp) ----------------------------------------

# Lowest stat each class allows (Str, Int, Wis, Dex, Con, Cha), per class code.
CLASS_MIN_STATS = (
    9, 0, 0, 0, 0, 0, 13, 0, 14, 13, 14, 0, 12, 0, 13, 0, 9, 17, 0, 9, 0, 0, 0, 0,
    0, 0, 9, 0, 0, 0, 0, 0, 0, 9, 0, 0, 9, 0, 9, 0, 0, 0, 9, 0, 0, 9, 0, 0,
    9, 9, 0, 0, 0, 0, 9, 9, 0, 9, 0, 0, 0, 9, 0, 9, 0, 0, 0, 0, 9, 9, 0, 0,
    9, 9, 9, 0, 0, 0, 13, 0, 14, 13, 14, 0, 0, 9, 9, 0, 0, 0)
# Lowest and highest stats each race allows. A highest strength of 0x6412
# means 18 with exceptional strength up to 18/00.
RACE_MIN_STATS = (
    3, 3, 3, 3, 3, 3, 3, 8, 3, 7, 6, 8, 3, 4, 3, 6, 6, 3, 8, 3, 3, 3, 12, 2,
    6, 7, 2, 3, 8, 3, 7, 6, 3, 8, 10, 6)
RACE_MAX_STATS = (
    0x6412, 18, 18, 18, 18, 18, 0x6412, 18, 18, 19, 17, 18, 0x6412, 18, 18, 18, 18, 18,
    0x6412, 18, 18, 17, 19, 16, 0x6412, 19, 17, 18, 18, 18, 17, 18, 17, 19, 18, 18)
# Racial adjustments to the rolled stats.
RACE_MODIFIERS = (
    0, 0, 0, 0, 0, 0, 0, 0, 0, 1, -1, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 1, -1, 0, 1, -1, 0, 0, 0, -1, 0, 0, 1, 0, 0)
# Which classes each race may be (bit = class code), and which alignments
# each class may be (bit = alignment).
CLASS_MENU_MASKS = (0x003F, 0x07BB, 0x77FB, 0x00F1, 0x08F1, 0x00B1)
ALIGNMENT_MENU_MASKS = (0x01FF, 0x0007, 0x0001, 0x01FF, 0x01FF, 0x01FE, 0x01FF, 0x01FE,
                        0x01FF, 0x01FE, 0x01FE, 0x01FE, 0x01FF, 0x0007, 0x01FF)
NO_EVIL_PALADINS = 0xFFFB      # an evil character in the party: no paladins
NO_EVIL = 0xFE3F               # a paladin in the party: nobody evil

# --- Screen layout ----------------------------------------------------------------------

BOX_X = (0x10, 0x50, 0x10, 0x50)
BOX_Y = (0x3F, 0x3F, 0x7F, 0x7F)
NAME_X = (0x02, 0x42, 0x02, 0x42)
NAME_Y = (0x6B, 0x6B, 0xAB, 0xAB)

# Clickable areas (_chargenButtonDefsDOS): x, y, w, h and the key that
# presses it. Lists used: 0-4 party screen (boxes, PLAY), 0-6 view/delete
# (OK, DELETE), 21-26 portraits, 27-30 stats menu, 31-40 modify, 41 BACK.
BUTTON_DEFS = (
    (8, 55, 49, 50, None), (72, 55, 49, 50, None), (8, 119, 49, 50, None), (72, 119, 49, 50, None),
    (24, 181, 83, 16, "p"), (264, 172, 38, 16, "o"), (224, 172, 38, 16, "d"), (264, 172, 38, 16, "b"),
    *((152, 80 + 8 * i, 154, 8, None) for i in range(13)),
    (144, 66, 32, 16, None), (144, 82, 32, 16, None),
    (176, 66, 32, 32, None), (208, 66, 32, 32, None), (240, 66, 32, 32, None), (272, 66, 32, 32, None),
    (224, 156, 38, 16, "r"), (264, 156, 38, 16, "m"), (224, 172, 38, 16, "f"), (264, 172, 38, 16, "k"),
    *((144, 128 + 8 * i, 53, 8, None) for i in range(6)),
    (232, 136, 53, 8, None),
    (216, 172, 21, 16, "="), (240, 172, 21, 16, "-"), (264, 172, 37, 16, "o"),
    (264, 171, 39, 16, None),
)
# Button pictures (_chargenModButtons): label cut from CHARGENB at
# (x8, y, w8, h), drawn at (lx, ly) on the body; body picture number (the
# pressed look is the next one); where it goes on screen (x8, y).
MOD_BUTTONS = (
    (0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x02, 0x40),    # 0-3 empty character boxes
    (0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01, 0x0A, 0x40),
    (0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x02, 0x02, 0x80),
    (0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x03, 0x0A, 0x80),
    (0x00, 0xC0, 0x04, 0x05, 0x07, 0x05, 0x08, 0x1C, 0x9C),    # 4 REROLL
    (0x04, 0xC0, 0x03, 0x05, 0x0A, 0x05, 0x08, 0x21, 0xAC),    # 5 BACK
    (0x07, 0xC0, 0x03, 0x05, 0x0B, 0x05, 0x08, 0x21, 0xAC),    # 6 KEEP
    (0x0A, 0xC0, 0x04, 0x05, 0x06, 0x05, 0x08, 0x21, 0x9C),    # 7 MODIFY
    (0x18, 0xC0, 0x03, 0x05, 0x09, 0x05, 0x08, 0x1C, 0xAC),    # 8 FACES
    (0x0E, 0xC0, 0x02, 0x05, 0x0F, 0x05, 0x08, 0x21, 0xAC),    # 9 OK
    (0x10, 0xC0, 0x01, 0x05, 0x09, 0x05, 0x04, 0x1B, 0xAC),    # 10 +
    (0x11, 0xC0, 0x01, 0x01, 0x09, 0x07, 0x04, 0x1E, 0xAC),    # 11 -
    (0x12, 0xC0, 0x03, 0x07, 0x07, 0x04, 0x06, 0x12, 0x42),    # 12 previous faces
    (0x15, 0xC0, 0x03, 0x07, 0x07, 0x04, 0x06, 0x12, 0x52),    # 13 next faces
    (0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x0C, 0x03, 0xB5),    # 14 no PLAY yet
    (0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x0D, 0x03, 0xB5),    # 15 PLAY
    (0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x0A, 0x1C, 0xAC),    # 16 DELETE
)
# Button bodies in CHARGENB (_chargenButtonBodyCoords): x8, y, w8, h.
BODY_COORDS = (
    (0x00, 0x80, 0x04, 0x20), (0x04, 0x80, 0x04, 0x20), (0x08, 0x80, 0x04, 0x20),
    (0x0C, 0x80, 0x04, 0x20), (0x0E, 0xA0, 0x03, 0x10), (0x0B, 0xA0, 0x03, 0x10),
    (0x10, 0x80, 0x04, 0x10), (0x10, 0x90, 0x04, 0x10), (0x11, 0xA0, 0x05, 0x10),
    (0x11, 0xB0, 0x05, 0x10), (0x16, 0xA0, 0x05, 0x10), (0x16, 0xB0, 0x05, 0x10),
    (0x00, 0xA0, 0x0B, 0x10), (0x14, 0x80, 0x0B, 0x10), (0x14, 0x90, 0x0B, 0x10),
)
# Blinking frames (the GUI's highlight frames 6-13): the four boxes, then
# the four portraits on offer.
FRAMES = {6: (0x10, 0x3F, 0x30, 0x60), 7: (0x50, 0x3F, 0x70, 0x60), 8: (0x10, 0x7F, 0x30, 0xA0),
          9: (0x50, 0x7F, 0x70, 0xA0), 10: (0xB0, 0x42, 0xD0, 0x61), 11: (0xD0, 0x42, 0xF0, 0x61),
          12: (0xF0, 0x42, 0x110, 0x61), 13: (0x110, 0x42, 0x130, 0x61)}
# (our addition: arrow keys / a game controller) frames round buttons, which
# get redrawn instead of blacked out when the frame moves on:
# frame -> the button (MOD_BUTTONS index).
BUTTON_FRAMES = {20: 15, 21: 4, 22: 7, 23: 8, 24: 6}       # PLAY, REROLL, MODIFY, FACES, KEEP
STATS_BUTTON_FRAMES = (21, 22, 23, 24)                     # 2 x 2: REROLL MODIFY / FACES KEEP
BUTTON_FRAME_COLOURS = (5, 5, 5, 44, 15, 44)                  # (the blue buttons: a yellow pulse)
NAME_LETTERS = " ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-'"   # up / down in a name (our addition)
FRAME_COLOURS = (0x0F, 0xB0, 0xB2, 0xB4, 0xB6, 0xB8, 0xBA, 0xBC, 0x0C, 0xBC, 0xBA, 0xB8,
                 0xB6, 0xB4, 0xB2, 0xB0)
# The race, class and alignment menus (screen dims 20-22): items start at
# (152, 80), one per 8 pixels; how wide a line is for the mouse.
MENU_X, MENU_Y, MENU_LINE = 152, 80, 8
MENU_WIDTH = {1: 128, 2: 184, 3: 128}
MENU_ITEMS = {1: 12}


def strength_text(strength: int, ext: int) -> str:
    """"18/57", "18/00" for 18/100, or just the number (getCharStrength)."""
    if ext:
        return f"{strength}/{0 if ext == 100 else ext:02d}"
    return str(strength)


def hp_limits(class_type: int, con_mod: int, level: int, lowest: bool) -> int:
    """Highest (or lowest) hit points a class type can have at a level
    (getModifiedHpLimits)."""
    inc = rules.HP_INCREMENT
    s = min(level, inc[6 + class_type])
    res = s
    if not lowest:
        res *= inc[class_type]
    if level > s:
        res += (level - s) * inc[12 + class_type]
    if not lowest or con_mod > 0:
        res += level * con_mod
    return res


def hp_range(c) -> tuple[int, int]:
    """(lowest, highest) hit points MODIFY allows (getMinHp / getMaxHp)."""
    con = rules.con_hp_modifier(c.cls, c.constitution)
    lo = hi = 0
    for k in range(3):
        t = CLASS_TYPES[c.cls][k]
        if t != -1:
            lo += hp_limits(t, con, c.levels[k], True)
            hi += hp_limits(t, con, c.levels[k], False)
    n = rules.NUM_CLASSES[c.cls]
    return rules._div(lo, n), rules._div(hi, n)


# (our addition) names the enhanced graphics give the two sheets (export_assets.py)
CHARGEN_KEY = "ui/sheets/CHARGEN_CPS"
CHARGENB_KEY = "ui/sheets/CHARGENB_CPS"


def _copy(src, sx, sy, dst, dx, dy, w, h) -> None:
    """copyRegion between two 320x200 pages."""
    import drawlist
    drawlist.copy_region(src, sx, sy, dst, dx, dy, w, h)    # (enhanced graphics: what's in it goes too)
    w = min(w, 320 - sx, 320 - dx)
    rows = [bytes(src[(sy + r) * 320 + sx:(sy + r) * 320 + sx + w]) for r in range(h)]
    for r, row in enumerate(rows):
        o = (dy + r) * 320 + dx
        dst[o:o + w] = row


def _text(buf, font, s, x, y, colour, back=None) -> None:
    """printText: plain text, "\\r" starts a new line."""
    for i, line in enumerate(s.split("\r")):
        font.draw(buf, line, x, y + i * font.height, colour, back)


def _shaded(buf, font, s, x, y, colour) -> None:
    """printShadedText."""
    for i, line in enumerate(s.split("\r")):
        H._shaded_text(buf, font, line, x, y + i * font.height, colour)


def _rect(buf, x1, y1, x2, y2, colour) -> None:
    """Screen::drawBox: an outline."""
    H._hline(buf, x1, x2, y1, colour)
    H._hline(buf, x1, x2, y2, colour)
    H._vline(buf, x1, y1, y2, colour)
    H._vline(buf, x2, y1, y2, colour)


def _inside(pos, rect) -> bool:
    x, y, w, h = rect[:4]
    return x <= pos[0] < x + w and y <= pos[1] < y + h


class CharGen:
    """The character generation screen. Feed it events with send(); when
    `done`, `result` is the four new characters (or None if the player
    backed out with Esc before making anyone)."""

    def __init__(self, data_dir, hud, rng=None, record: bool = False, start_level: int | None = None,
                 experience=None):
        """`record`: note what's drawn, for the enhanced graphics (our addition).
        `start_level` (E3-6, an EOB3 party): every class starts at that level, with
        `experience(cls, index, level)`'s experience (default rules.required_experience)."""
        import drawlist
        self.record = record
        self.start_level = start_level
        self.experience = experience or rules.required_experience
        self._attached = []
        self.hud = hud
        self.font = hud.font8
        self.rng = rng or random.Random()
        from games import T
        bg = load_image(data_dir, "CHARGEN.CPS", T.CHARGEN_PALETTE)
        self.palette = bg.palette
        self.screen = bytearray(bg.pixels)
        self._attach(self.screen, CHARGEN_KEY)
        sheet = load_image(data_dir, "CHARGENB.CPS", T.CHARGEN_PALETTE).pixels
        self.magic_shapes = [cut_shape(sheet, i * 4, 0, 4, 32) for i in range(10)]
        self.labels = [cut_shape(sheet, b[0], b[1], b[2], b[3]) if b[2] else None for b in MOD_BUTTONS]
        self.page2 = bytearray(sheet)
        self._attach(self.page2, CHARGENB_KEY)
        _copy(self.screen, 144, 64, self.page2, 0, 0, 180, 128)   # a clean right-hand panel
        self.chars = [Character(id=i) for i in range(4)]
        self.portraits = [-1] * 4          # portrait chosen for each box
        self.min_stats = [0] * 7           # limits for MODIFY (6 = hit points)
        self.max_stats = [0] * 7
        self.active = 0
        self.clock = 0
        self.mouse = (0, 0)
        # blinking frame
        self.frame = -1
        self.frame_colour = 0
        self.frame_timer = 0
        # sparkles in the box being made
        self.magic_box = 6
        self.magic_timer = 0
        self.magic_index = 0
        self.magic_last = 0
        # the race / class / alignment menu
        self.menu = None
        self.done = False
        self.result = None
        self._gen = self._run()
        next(self._gen)

    # -- the enhanced graphics (our addition) -------------------------------------------
    def _attach(self, buf, key=None) -> None:
        if self.record:
            import drawlist
            drawlist.attach(buf, key)
            self._attached.append(buf)

    def ops(self):
        """What's on the screen, as drawn (None when not recording)."""
        import drawlist
        h = drawlist.history(self.screen) if self.record else None
        return list(h.ops) if h is not None else None

    def close(self) -> None:
        import drawlist
        for buf in self._attached:
            drawlist.detach(buf)
        self._attached.clear()

    # -- driving -------------------------------------------------------------------
    def send(self, ev: Event) -> None:
        if self.done:
            return
        if ev.kind == "tick":
            self.clock += ev.dt
        if ev.kind in ("click", "rclick", "move"):
            self.mouse = (ev.x, ev.y)
        try:
            self._gen.send(ev)
        except StopIteration:
            self.done = True

    def tick(self, dt: int) -> None:
        self.send(Event("tick", dt=dt))

    def _input(self, ev, first, count):
        """getInput: 0x8001 + n for button n of the list (clicked or its key
        pressed), the key itself for other keys, else 0."""
        if ev.kind == "click":
            for i in range(count):
                if _inside((ev.x, ev.y), BUTTON_DEFS[first + i]):
                    return 0x8001 + i
            return 0
        if ev.kind == "key":
            key = ev.key.lower() if len(ev.key) == 1 else ev.key
            if key in ("plus", "+"):
                key = "="
            elif key == "minus":
                key = "-"
            for i in range(count):
                if BUTTON_DEFS[first + i][4] == key:
                    return 0x8001 + i
            return ev.key
        return 0

    def _delay(self, ms):
        while ms > 0:
            ev = yield
            if ev.kind == "tick":
                ms -= ev.dt

    # -- drawing helpers --------------------------------------------------------------
    def draw_button(self, index: int, state: int) -> None:
        """A button's picture, normal (0) or pressed (1)."""
        if index >= 17:
            return
        lx8, ly, lw, lh, tx, ty, body, dx8, dy = MOD_BUTTONS[index]
        bx8, by, bw8, bh = BODY_COORDS[body + state]
        _copy(self.page2, bx8 * 8, by, self.page2, 160, 0, bw8 * 8, bh)
        if lw:
            H._blit(self.page2, self.labels[index], 160 + tx, ty)
        _copy(self.page2, 160, 0, self.screen, dx8 * 8, dy, bw8 * 8, bh)

    def click_button(self, index: int):
        """processButtonClick: the button shown pressed for a moment."""
        self.draw_button(index, 1)
        audio.play(76)
        yield from self._delay(80)
        self.draw_button(index, 0)

    def _frame_rect(self, box: int):
        if box in BUTTON_FRAMES:                       # (our addition) round a button
            _lx, _ly, _lw, _lh, _tx, _ty, body, dx8, dy = MOD_BUTTONS[BUTTON_FRAMES[box]]
            _bx, _by, bw8, bh = BODY_COORDS[body]
            return dx8 * 8, dy, dx8 * 8 + bw8 * 8 - 1, dy + bh - 1
        return FRAMES[box]

    def highlight(self, box: int) -> None:
        """updateBoxFrameHighLight: blink frame `box` (-1 = none)."""
        if self.frame == box:
            if box == -1 or self.clock <= self.frame_timer:
                return
            colours = BUTTON_FRAME_COLOURS if box in BUTTON_FRAMES else FRAME_COLOURS
            self.frame_colour %= len(colours)
            _rect(self.screen, *self._frame_rect(box), colours[self.frame_colour])
            self.frame_colour = (self.frame_colour + 1) % len(colours)
            self.frame_timer = self.clock + TICK
        else:
            if self.frame in BUTTON_FRAMES:
                self.draw_button(BUTTON_FRAMES[self.frame], 0)
            elif self.frame != -1:
                _rect(self.screen, *FRAMES[self.frame], BLACK)
            self.frame_colour = 0
            self.frame = box
            self.frame_timer = self.clock

    def update_magic(self) -> None:
        """The sparkles in the box of the character being made."""
        if self.magic_box != self.active:
            self.magic_timer = 0
            self.magic_box = self.active
        if self.magic_timer < self.clock:
            self.magic_index = (self.magic_index + 1) % 10
            self.magic_timer = self.clock + 2 * TICK
        if self.magic_index == self.magic_last:
            return
        _copy(self.page2, self.active << 5, 128, self.page2, 288, 128, 32, 32)
        H._blit(self.page2, self.magic_shapes[self.magic_index], 288, 128)
        _copy(self.page2, 288, 128, self.screen, BOX_X[self.active], BOX_Y[self.active] + 1, 32, 32)
        self.magic_last = self.magic_index

    def _face(self, portrait: int, alt: str = ""):
        return H.face_shape(self.hud, portrait, alt)

    @staticmethod
    def face_list() -> list:
        """Every face on offer, in order: (portrait, letter) - the original's
        44, each followed by its extra portraits (our addition: portrait38b
        etc. in the hi-res folder; hud.PORTRAIT_VARIANTS)."""
        import eob3_faces
        import faces as FP
        out = []
        have_eob3 = eob3_faces.find_eye_res() is not None
        for p in FP.OFFERED:                       # (E3-6: 0-43 and EOB3's 53-68, faces.py)
            if p in FP.NEW_FACES and not have_eob3:
                continue                           # (no EOB3 folder: only the game's own faces)
            out.append((p, ""))
            out += [(p, a) for a in H.PORTRAIT_VARIANTS.get(p, [])]
        return out

    def draw_name(self, index: int, colour: int) -> None:
        """processNameInput: the name under a box."""
        x, y = NAME_X[index], NAME_Y[index]
        H._fill(self.screen, x, y, x + 59, y + 5, BLACK)
        name = self.chars[index].name
        f = self.hud.font6
        f.draw(self.screen, name, x + ((60 - f.text_width(name)) >> 1), y, colour)

    def draw_box_face(self) -> None:
        """processFaceMenuSelection: the chosen portrait in its box."""
        self.highlight(-1)
        H._blit(self.screen, self._face(self.chars[self.active].portrait, self.chars[self.active].portrait_alt),
                BOX_X[self.active], BOX_Y[self.active] + 1)

    def print_stats(self, index: int, mode: int) -> None:
        """The right-hand panel for a character. Modes pick the buttons:
        1 REROLL/MODIFY/FACES/KEEP, 2 DELETE/OK, 3 +/-/OK, 4 no portrait."""
        c = self.chars[index]
        p, f = self.page2, self.font
        _copy(p, 0, 0, p, 160, 0, 160, 128)
        if mode != 4:
            H._blit(p, self._face(c.portrait, c.portrait_alt), 224, 2)
        for s, y in ((c.name, 35), (RACE_SEX_NAMES[c.race_sex], 45), (CLASS_NAMES[c.cls], 54)):
            _shaded(p, f, s, 160 + ((160 - f.text_width(s)) // 2), y, WHITE)
        for i in range(6):
            _shaded(p, f, STAT_SHORT[i], 163, (i + 8) << 3, WHITE)
        _shaded(p, f, S_AC_HP_LVL, 248, 64, WHITE)
        stats = "\r".join([strength_text(c.strength, c.strength_ext)] +
                          [str(v) for v in (c.intelligence, c.wisdom, c.dexterity, c.constitution, c.charisma)])
        _shaded(p, f, stats, 192, 64, WHITE)
        _shaded(p, f, f"{c.armor_class}\r{c.hp_max}", 280, 64, WHITE)
        lv = c.levels
        level = f"{lv[0]}/{lv[1]}/{lv[2]}" if lv[2] else (f"{lv[0]}/{lv[1]}" if lv[1] else str(lv[0]))
        _shaded(p, f, level, 280, 80, WHITE)
        _copy(p, 160, 0, self.screen, 144, 64, 160, 128)
        for b in {1: (4, 7, 8, 6), 2: (16, 9), 3: (10, 11, 9)}.get(mode, ()):
            self.draw_button(b, 0)

    def check_complete(self) -> None:
        """The party screen's panel: what to do, and PLAY once all four exist."""
        p = self.page2
        _copy(p, 0, 0, p, 160, 0, 160, 128)
        _shaded(p, self.font, S_SELECT_BOX, 168, 16, WHITE)
        _copy(p, 160, 0, self.screen, 144, 64, 160, 128)
        if all(c.name for c in self.chars):
            _shaded(p, self.font, S_PARTY_COMPLETE, 168, 61, WHITE)
            _copy(p, 168, 61, self.screen, 152, 125, 152, 40)
            self.draw_button(15, 0)
        else:
            self.draw_button(14, 0)

    # -- the simple menus (race, class, alignment) ------------------------------------------
    def _menu_item(self, n: int) -> int:
        """simpleMenu_getMenuItem: line n -> item number."""
        mask = self.menu["mask"]
        if mask == -1:
            return n
        res = 0
        while n:
            if mask & (1 << res):
                n -= 1
            res += 1
        while not mask & (1 << res):
            res += 1
        return res

    def _menu_line(self, n: int, highlight: bool) -> None:
        s = self.menu["strings"][self._menu_item(n)]
        y = MENU_Y + n * MENU_LINE
        _shaded(self.screen, self.font, s, MENU_X, y, WHITE)
        if highlight:
            _text(self.screen, self.font, s, MENU_X, y, LIGHT_RED)

    def menu_setup(self, sd: int, max_item: int, strings, mask: int) -> None:
        if mask == -1:
            count = MENU_ITEMS[sd]
        else:
            count = sum(1 for i in range(max_item) if mask & (1 << i))
        self.menu = {"sd": sd, "strings": strings, "mask": mask, "count": count, "cur": 0}
        for n in range(count):
            self._menu_line(n, n == 0)

    def _menu_mouse_item(self) -> int:
        m = self.menu
        xrel, yrel = self.mouse[0] - MENU_X, self.mouse[1] - MENU_Y
        if xrel < 0 or xrel >= MENU_WIDTH[m["sd"]] or yrel < 0 or yrel >= m["count"] * MENU_LINE:
            return -1
        return yrel // MENU_LINE

    def menu_process(self, ev):
        """simpleMenu_process (a generator: a choice flashes). Returns the
        item chosen, or -1."""
        m = self.menu
        cur = m["cur"] % m["count"]
        new = cur
        result = -1
        mouse = self._menu_mouse_item()
        if mouse >= 0:
            new = mouse
        key = ev.key if ev.kind == "key" else None
        if ev.kind == "click":
            if mouse >= 0:
                result = new = mouse
        elif key in ("enter", " ", "kp5"):
            result = new
        elif key in ("home", "pageup"):
            new = 0
        elif key in ("end", "pagedown"):
            new = m["count"] - 1
        elif key == "up":
            new = new - 1 if new > 0 else m["count"] - 1
        elif key == "down":
            new = new + 1 if new < m["count"] - 1 else 0
        if new != cur:
            self._menu_line(cur, False)
            self._menu_line(new, True)
        m["cur"] = new
        if result != -1:
            s = m["strings"][self._menu_item(result)]
            y = MENU_Y + new * MENU_LINE
            for _ in range(3):
                _text(self.screen, self.font, s, MENU_X, y, LIGHT_RED)
                yield from self._delay(32)
                _text(self.screen, self.font, s, MENU_X, y, WHITE)
                yield from self._delay(32)
            result = self._menu_item(result)
        return result

    # -- the flow ----------------------------------------------------------------------------
    def _run(self):
        self.check_complete()
        self.active = 0
        on_play = False                     # (our addition) the arrows can reach PLAY
        while True:
            ev = yield
            self.highlight(20 if on_play else self.active + 6)
            inp = self._input(ev, 0, 5)
            go = play = False
            if inp:
                complete = all(c.name for c in self.chars)
                if on_play:
                    if inp in ("up", "left", "right"):
                        on_play = False
                    elif inp in ("enter", " ", "kp5"):
                        inp = 0x8005                  # PLAY
                elif inp == "down" and complete and self.active >= 2:
                    on_play = True
                elif inp in ("left", "right"):
                    self.active ^= 1
                elif inp in ("up", "down"):
                    self.active ^= 2
                elif inp == "esc" and not any(c.name for c in self.chars):
                    # (ScummVM's addition: back to the start before anyone is made)
                    self.highlight(-1)
                    self.result = None
                    return
                self.highlight(-1)
            if isinstance(inp, int) and inp & 0x8000:
                b = (inp & 0x0F) - 1
                if b == 4:
                    play = True
                else:
                    self.active = b
                    go = True
            if inp in ("enter", " ", "kp5") and not on_play:
                go = True
            if go:
                self.highlight(-1)
                if self.chars[self.active].name:
                    b = self.active
                    if (yield from self.view_delete()):
                        play = True
                    if b != self.active and not self.chars[self.active].name:
                        yield from self.create_member()
                else:
                    yield from self.create_member()
                self.check_complete()
            if play and all(c.name for c in self.chars):
                break
        self.highlight(-1)
        yield from self.click_button(15)
        self.finish()

    def finish(self) -> None:
        p = self.page2
        _copy(p, 0, 0, p, 160, 0, 160, 128)
        _shaded(p, self.font, S_ENTERING, 168, 32, WHITE)
        _copy(p, 160, 0, self.screen, 144, 64, 160, 128)
        for i, c in enumerate(self.chars):
            c.id = i
        self.result = self.chars

    def view_delete(self):
        """viewDeleteCharacter: show a made character; DELETE or OK. Returns
        True if PLAY was pressed meanwhile."""
        self.highlight(-1)
        self.print_stats(self.active, 2)
        res = False
        loop = True
        while loop and self.chars[self.active].name:
            ev = yield
            self.highlight(self.active + 6)
            inp = self._input(ev, 0, 7)
            box = self.active
            if inp == "delete":                 # (our addition: a controller's Y)
                inp = 0x8007
            if inp in ("enter", " ", "kp5", "esc"):
                yield from self.click_button(9)
                loop = False
            elif inp in ("left", "right"):
                box ^= 1
            elif inp in ("up", "down"):
                box ^= 2
            if isinstance(inp, int) and inp & 0x8000:
                b = (inp & 0x0F) - 1
                if b == 4:
                    res, loop = True, False
                elif b == 5:
                    yield from self.click_button(9)
                    loop = False
                elif b == 6:
                    yield from self.click_button(16)
                    self.chars[self.active].name = ""
                    self.draw_name(self.active, BLACK)
                    self.highlight(-1)
                    self.draw_button(self.active, 0)     # the empty box again
                else:
                    box = b
            if not loop:
                self.highlight(-1)
            if not self.chars[box].name:
                loop = False
            if box != self.active:
                self.active = box
                self.highlight(-1)
                if loop:
                    self.print_stats(self.active, 2)
        return res

    def create_member(self):
        """createPartyMember: race, class, alignment, stats, portrait, name."""
        c = self.chars[self.active]
        step = 0
        while step != 3:
            back = False
            if step == 0:
                c.race_sex = yield from self.race_sex_menu()
            elif step == 1:
                r = yield from self.class_menu(c.race_sex)
                back = r == ESC
                if not back:
                    c.cls = r
            else:
                r = yield from self.alignment_menu(c.cls)
                back = r == ESC
                if not back:
                    c.alignment = r
            step += -1 if back else 1
        self.generate_stats(self.active)
        yield from self.stats_and_faces_menu()
        c.name = ""
        while not c.name:
            self.draw_box_face()
            self.print_stats(self.active, 0)
            _shaded(self.screen, self.font, S_NAME, 149, 100, LIGHT_BLUE)
            yield from self.text_input(c, 24, 100, 10)
            self.draw_name(self.active, BLUE)

    def race_sex_menu(self):
        bx, by = BOX_X[self.active], BOX_Y[self.active]
        _rect(self.screen, bx, by, bx + 32, by + 33, BLACK)
        _copy(self.page2, 0, 0, self.screen, 144, 64, 160, 128)
        _shaded(self.screen, self.font, S_SELECT_RACE, 147, 67, LIGHT_BLUE)
        self.menu_setup(1, 0, RACE_SEX_NAMES, -1)
        res = -1
        while res == -1:
            ev = yield
            res = yield from self.menu_process(ev)
            self.update_magic()
        return res

    def _choice_menu(self, sd, max_item, title, strings, mask):
        """The class and alignment menus, which have a BACK button."""
        self.update_magic()
        _copy(self.page2, 0, 0, self.screen, 144, 64, 160, 128)
        _shaded(self.screen, self.font, title, 147, 67, LIGHT_BLUE)
        self.draw_button(5, 0)
        self.menu_setup(sd, max_item, strings, mask)
        self.mouse = (0, 0)
        res = -1
        while res == -1:
            ev = yield
            self.update_magic()
            if ev.kind == "key" and ev.key in ("esc", "b", "B"):
                res = ESC
            elif _inside(self.mouse, BUTTON_DEFS[41]):
                if ev.kind == "click":
                    res = ESC
            else:
                res = yield from self.menu_process(ev)
        if res == ESC:
            yield from self.click_button(5)
        return res

    def class_menu(self, race_sex: int):
        mask = -1
        if any(c.name and c.alignment > 5 for c in self.chars):
            mask = NO_EVIL_PALADINS
        mask &= CLASS_MENU_MASKS[race_sex // 2]
        return (yield from self._choice_menu(2, 15, S_SELECT_CLASS, CLASS_NAMES, mask))

    def alignment_menu(self, cls: int):
        mask = -1
        if any(c.name and c.cls == 2 for c in self.chars):
            mask = NO_EVIL
        mask &= ALIGNMENT_MENU_MASKS[cls]
        return (yield from self._choice_menu(3, 9, S_SELECT_ALIGNMENT, ALIGNMENT_NAMES, mask))

    # -- stats -----------------------------------------------------------------------------
    def _roll(self) -> int:
        """4d6, the lowest die dropped."""
        dice = [rules.roll_dice(self.rng, 1, 6) for _ in range(4)]
        return sum(dice) - min(dice)

    def generate_stats(self, index: int) -> None:
        """Roll a character's stats and hit points (generateStats)."""
        c = self.chars[index]
        from games import T
        start = T.START_LEVELS[c.cls]
        c.levels = list(start[:3])
        c.experience = [T.START_EXPERIENCE // start[3]] * 3
        if self.start_level:                       # (E3-6) an EOB3 party: this level in every class
            has = [CLASS_TYPES[c.cls][k] >= 0 for k in range(3)]
            c.levels = [self.start_level if h else 0 for h in has]
            c.experience = [(self.experience(c.cls, k, self.start_level) or 0) if h else -1
                            for k, h in enumerate(has)]
        rc = c.race_sex >> 1
        for i in range(6):
            self.min_stats[i] = max(CLASS_MIN_STATS[c.cls * 6 + i], RACE_MIN_STATS[rc * 6 + i])
            self.max_stats[i] = RACE_MAX_STATS[rc * 6 + i]
        if rules.CLASS_SAVE_GROUP[c.cls]:          # only warriors get exceptional strength
            self.max_stats[0] = 18
        sv = []
        for i in range(6):
            v = max(self._roll() + RACE_MODIFIERS[rc * 6 + i], self.min_stats[i])
            if i == 0 and v == 18:
                v |= rules.roll_dice(self.rng, 1, 100) << 8
            sv.append(min(v, self.max_stats[i]))
        c.strength, c.strength_ext = sv[0] & 0xFF, sv[0] >> 8
        c.intelligence, c.wisdom, c.dexterity, c.constitution, c.charisma = sv[1:]
        c.armor_class = 10 + DEX_AC_MOD[c.dexterity]
        c.hp = 0
        for k in range(3):
            t = CLASS_TYPES[c.cls][k]
            top = c.levels[k]
            for lvl in range(1, top + 1):          # (E3-6) level by level: a hit die up to the
                c.levels[k] = lvl                  # class's name level, the fixed amount after
                roll = rules.roll_dice(self.rng, 1, rules.HP_INCREMENT[t] if t >= 0 else 1)
                c.hp += rules.level_hit_points(c, k, roll)
            c.levels[k] = top
        c.hp_max = c.hp

    def stats_and_faces_menu(self):
        yield from self.face_select_menu()
        self.print_stats(self.active, 1)
        focus = 0                           # (our addition) the arrows pick a button, Enter presses it
        while True:
            ev = yield
            self.update_magic()
            self.highlight(STATS_BUTTON_FRAMES[focus])
            inp = self._input(ev, 27, 4)
            if inp in ("left", "right"):
                focus ^= 1
                continue
            if inp in ("up", "down"):
                focus ^= 2
                continue
            if inp in ("enter", " "):
                inp = 0x8001 + focus
            if isinstance(inp, int) and inp & 0x8000:
                self.highlight(-1)
            if inp == 0x8001:
                yield from self.click_button(4)
                self.update_magic()
                self.generate_stats(self.active)
            elif inp == 0x8002:
                yield from self.click_button(7)
                yield from self.modify_menu()
            elif inp == 0x8003:
                yield from self.click_button(8)
                yield from self.face_select_menu()
            elif inp in (0x8004, "kp5"):
                yield from self.click_button(6)
                break
            else:
                continue
            self.print_stats(self.active, 1)
        self.highlight(6 + self.active)
        self.highlight(-1)

    def next_free_face(self, shp: int, female: int, step: int) -> int:
        """getNextFreeFaceShape: the next portrait (in `step` direction) that
        no one else has - (E3-6) any face for any character, no sex filter. (Ours counts in face_list():
        the extra portraits come after their original.)"""
        faces = self.face_list()
        n = len(faces)
        cur = (n - 1 if shp < 0 else shp) % n
        for _ in range(n):
            p, alt = faces[cur]
            used = any(c.name and (c.portrait, c.portrait_alt) == (p, alt)
                       for i, c in enumerate(self.chars))
            if used:
                cur += step
                cur = (n - 1 if cur < 0 else cur) % n
                continue
            return cur
        return cur

    def face_select_menu(self):
        c = self.chars[self.active]
        female = c.race_sex % 2
        self.print_stats(self.active, 4)
        self.draw_button(12, 0)
        self.draw_button(13, 0)
        self.highlight(-1)
        faces = self.face_list()
        shp = self.next_free_face(0, female, 1)    # (E3-6: the next free face, for anyone)
        res = -1
        box = 1
        while res == -1:
            on_offer = []
            s = shp
            for i in range(4):
                on_offer.append(s)
                H._blit(self.screen, self._face(*faces[s]), 176 + (i << 5), 66)
                s = self.next_free_face(s + 1, female, 1)
            inp = 0
            while not inp:
                ev = yield
                self.update_magic()
                inp = self._input(ev, 21, 6)
                self.highlight(box + 10)
                if inp == 0x8002 or inp == "right":
                    yield from self.click_button(13)
                    inp = 2
                elif isinstance(inp, int) and 0x8002 < inp < 0x8007:
                    box = (inp & 7) - 3
                    inp = 3
                elif inp == 0x8001 or inp == "left":
                    yield from self.click_button(12)
                    inp = 1
                elif inp in ("enter", "kp5"):
                    inp = 3
                else:
                    inp = 0
            self.highlight(-1)
            if inp == 1:
                shp = self.next_free_face(shp - 1, female, -1)
            elif inp == 2:
                shp = self.next_free_face(shp + 1, female, 1)
            else:
                res = box
        self.highlight(-1)
        self.update_magic()
        c.portrait, c.portrait_alt = faces[on_offer[res]]
        self.portraits[self.active] = c.portrait
        self.print_stats(self.active, 1)

    _STAT_ATTRS = ("strength", "intelligence", "wisdom", "dexterity", "constitution", "charisma", "hp")

    def modify_menu(self):
        """MODIFY: walk through the stats (and hit points), changing them."""
        _copy(self.page2, 0, 0, self.screen, 144, 64, 160, 128)
        self.print_stats(self.active, 3)
        i = 0
        while 0 <= i < 7:
            i = yield from self.modify_stat(i)
            if i == -2:
                break
            if i < 0:
                i = 6
            i %= 7
            self.print_stats(self.active, 3)
        self.print_stats(self.active, 1)

    def _stat_text(self, c, index) -> str:
        if index == 0:
            return strength_text(c.strength, c.strength_ext)
        return str(getattr(c, self._STAT_ATTRS[index]))

    def _show_stat(self, b, s, colour) -> None:
        bx, by, bw, bh = b[:4]
        _copy(self.page2, bx - 112, by - 64, self.screen, bx + 32, by, 40, bh)
        _shaded(self.screen, self.font, s, bx + 32, by, colour)

    def modify_stat(self, index: int):
        """modifyStat: change one stat. Returns the stat to go to next
        (-1 = the one before the first, -2 = finished)."""
        b = BUTTON_DEFS[31 + index]
        c = self.chars[self.active]
        attr = self._STAT_ATTRS[index]
        self.print_stats(self.active, 3)
        self._show_stat(b, self._stat_text(c, index), LIGHT_RED)
        ci = index
        if index == 6:
            self.min_stats[6], self.max_stats[6] = hp_range(c)
        loop = True
        while loop:
            ev = yield
            v1 = old = getattr(c, attr)
            v2 = c.strength_ext if index == 0 else 0
            self.update_magic()
            inp = self._input(ev, 31, 10)
            if inp in ("left", "minus") or inp == 0x8009:
                yield from self.click_button(11)
                v1 -= 1
            elif inp in ("right", "plus") or inp == 0x8008:
                yield from self.click_button(10)
                v1 += 1
            elif inp == "up":
                ci, loop = ci - 1, False
            elif inp == "down":
                ci, loop = (ci + 1) % 7, False
            elif inp in ("o", "O", "kp5", "esc", "enter") or inp == 0x800A:
                yield from self.click_button(9)
                ci, loop = -2, False
            elif isinstance(inp, int) and inp & 0x8000:
                t = (inp & 0x0F) - 1
                if t != index:
                    ci, loop = t, False
            if v1 == old:
                continue
            if index == 0:
                while v1 > 18:
                    v1, v2 = v1 - 1, v2 + 1
                while v2 > 0 and v1 < 18:
                    v1, v2 = v1 + 1, v2 - 1
                v1 = max(self.min_stats[0], min(v1, self.max_stats[0] & 0xFF))
                v2 = max(0, min(v2, 100)) if v1 == 18 and self.max_stats[0] >= 19 else 0
                c.strength_ext = v2
            else:
                v1 = max(self.min_stats[index], min(v1, self.max_stats[index]))
            setattr(c, attr, v1)
            if index == 6:
                c.hp_max = v1
            hp_changed = ac_changed = False
            if index == 4:            # constitution moves the hit point limits
                before = c.hp
                self.min_stats[6], self.max_stats[6] = hp_range(c)
                c.hp = c.hp_max = max(self.min_stats[6], min(c.hp, self.max_stats[6]))
                hp_changed = c.hp != before
            elif index == 3:          # dexterity moves the armour class
                before = c.armor_class
                c.armor_class = 10 + DEX_AC_MOD[v1]
                ac_changed = c.armor_class != before
            self._show_stat(b, self._stat_text(c, index), LIGHT_RED)
            if hp_changed:
                _copy(self.page2, 120, 72, self.screen, 264, 136, 40, 8)
                _shaded(self.screen, self.font, str(c.hp), 264, 136, WHITE)
            elif ac_changed:
                _copy(self.page2, 120, 64, self.screen, 264, 128, 40, 8)
                _shaded(self.screen, self.font, str(c.armor_class), 264, 128, WHITE)
            if not loop:
                _text(self.screen, self.font, self._stat_text(c, index), b[0] + 32, b[1], WHITE)
        return ci

    # -- typing a name -------------------------------------------------------------------------
    def text_input(self, c, x8: int, y: int, max_len: int):
        """getTextInput: type the name (upper case), with a blinking cursor;
        Enter or Esc ends it."""
        f = self.font
        dest = list(c.name[:max_len])
        pos = len(dest) - 1 if len(dest) >= max_len else len(dest)
        saved = bytearray(320 * 200)
        self._attach(saved)
        _copy(self.screen, (x8 - 1) << 3, y, saved, 0, 0, (max_len + 2) << 3, 9)

        def restore():
            _copy(saved, 0, 0, self.screen, (x8 - 1) << 3, y, (max_len + 2) << 3, 9)

        def cursor_char():
            return dest[pos] if pos < len(dest) else " "

        _shaded(self.screen, f, "".join(dest), x8 << 3, y, WHITE)
        _text(self.screen, f, cursor_char(), (x8 + pos) << 3, y, WHITE, DARK_RED)
        blink_at = self.clock + 2 * TICK
        cursor = 1
        while True:
            key = None
            while key is None:
                ev = yield
                if blink_at <= self.clock:
                    cx = (x8 + pos) << 3
                    if cursor:
                        _copy(saved, (pos + 1) << 3, 0, self.screen, cx, y, 8, 9)
                        _shaded(self.screen, f, cursor_char(), cx, y, WHITE)
                    else:
                        H._fill(self.screen, cx, y, cx + 7, y + 7, DARK_RED)
                        _text(self.screen, f, cursor_char(), cx, y, WHITE, DARK_RED)
                    cursor ^= 1
                    blink_at = self.clock + 4 * TICK
                if ev.kind == "key":
                    key = ev.key
            if key in ("up", "down"):             # (our addition) pick the letter
                cur = dest[pos] if pos < len(dest) else " "
                i = NAME_LETTERS.find(cur)
                ch = NAME_LETTERS[(i + (1 if key == "up" else -1)) % len(NAME_LETTERS)]
                if pos == 0 and ch == " ":
                    ch = NAME_LETTERS[(NAME_LETTERS.find(ch) + (1 if key == "up" else -1)) % len(NAME_LETTERS)]
                if pos < len(dest):
                    dest[pos] = ch
                else:
                    dest.append(ch)
            elif key == "backspace":
                if pos > 0:
                    del dest[pos - 1]
                    pos -= 1
            elif key == "left":
                if pos > 0:
                    pos -= 1
            elif key == "right":
                if pos < len(dest) and pos < max_len - 1:
                    pos += 1
            elif key == "delete":
                pass                                # (a controller's Y: not a letter)
            elif len(key) == 1 and 31 < ord(key) < 126 and not (key == " " and pos == 0):
                # (the original's names are capitals; the enhanced graphics' font
                #  has small letters too, so there they're kept as typed: our addition)
                ch = key if self.record else key.upper()
                if pos < len(dest):
                    dest.insert(pos, ch)
                    del dest[max_len:]
                else:
                    dest = dest[:pos] + [ch]
                pos = min(pos + 1, max_len - 1)
            restore()
            _shaded(self.screen, f, "".join(dest), x8 << 3, y, WHITE)
            if cursor:
                _text(self.screen, f, cursor_char(), (x8 + pos) << 3, y, WHITE, DARK_RED)
            else:
                _shaded(self.screen, f, cursor_char(), (x8 + pos) << 3, y, WHITE)
            if key in ("enter", "esc"):
                break
        c.name = "".join(dest).rstrip()


# --- Running it in a window ------------------------------------------------------------------

def run(screen, clock, data_dir, hud, scale: int = 3, song: bool = True, start_level: int | None = None,
        experience=None):
    """Show character generation in a Pygame window. Returns the four new
    characters, None if the player pressed Esc before making anyone (back
    to the title), or False if the window was closed. (E3-6, an EOB3 party:
    `song` False - the caller plays its own; `start_level` / `experience` as CharGen's.)"""
    import pygame
    from renderer import ScreenPresenter

    presenter = ScreenPresenter(screen, scale)
    gen = CharGen(data_dir, hud, record=presenter.enhanced, start_level=start_level, experience=experience)
    names = {pygame.K_ESCAPE: "esc", pygame.K_UP: "up", pygame.K_DOWN: "down", pygame.K_LEFT: "left",
             pygame.K_RIGHT: "right", pygame.K_RETURN: "enter", pygame.K_KP_ENTER: "enter",
             pygame.K_KP5: "kp5", pygame.K_BACKSPACE: "backspace", pygame.K_HOME: "home",
             pygame.K_END: "end", pygame.K_PAGEUP: "pageup", pygame.K_PAGEDOWN: "pagedown",
             pygame.K_KP_PLUS: "plus", pygame.K_KP_MINUS: "minus", pygame.K_KP8: "up",
             pygame.K_KP2: "down", pygame.K_KP4: "left", pygame.K_KP6: "right"}
    pygame.mouse.set_visible(True)
    if song:
        audio.stop()
        audio.song("chargen")     # (AdLib: the song starts again when it ends; Amiga: once)

    game_pos = presenter.to_game
    from controllers import MenuPad
    pad = MenuPad()                    # (our addition) a game controller as keys
    try:
        return _run_loop(gen, presenter, clock, names, game_pos, pad)
    finally:
        gen.close()
        presenter.close()


def _run_loop(gen, presenter, clock, names, game_pos, pad):
    import pygame
    while not gen.done:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                audio.stop_music()
                return False
            if pad.handle(event):
                continue
            if event.type == pygame.KEYDOWN:
                if event.key in names:
                    gen.send(Event("key", key=names[event.key]))
                elif event.unicode and event.unicode.isprintable():
                    gen.send(Event("key", key=event.unicode))
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 3):
                pos = game_pos(event.pos)
                if pos:
                    gen.send(Event("click" if event.button == 1 else "rclick", *pos))
            elif event.type == pygame.MOUSEMOTION:
                pos = game_pos(event.pos)
                if pos:
                    gen.send(Event("move", *pos))
        dt = clock.tick(30)
        for key in pad.keys(dt):
            if not gen.done:
                gen.send(Event("key", key=key))
        gen.tick(dt)
        audio.update()
        presenter.show(gen.screen, gen.palette, gen.ops())
    if gen.result is not None:                 # "Entering game. Please wait."
        presenter.show(gen.screen, gen.palette, gen.ops())
    audio.stop_music()
    return gen.result
