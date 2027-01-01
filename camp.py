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
camp.py - The camp menu: rest, memorise and pray for spells, scribe scrolls.

The CAMP button opens a menu over the view (the original's runCampMenu):

    Rest Party       heal and relearn spells, an hour at a time
    Memorize Spells  a mage chooses spells from the spellbook
    Pray for Spells  a cleric (or 9th+ level paladin) chooses spells
    Scribe Scrolls   copy mage scrolls into a spellbook
    Preferences      (sound options; there's no sound yet)
    Game Options     load / save, drop character, quit
    Exit

Choosing spells only says which ones to have; resting is what learns them
(one at a time, after about eight hours). Spells already memorised stay.

The original's menus are modal loops. Here each dialog is a generator:
it yields a view (something with draw()) and receives the next input
event - a click, a key, mouse movement or a timer tick - so the code
reads like the original while the game's window keeps running.
"""

from __future__ import annotations

from dataclasses import dataclass

import audio
import combat
import games
import hud as H
import rules
import spells
from games import T

# --- Strings (EOB1 English) ---------------------------------------------------------

MAIN = ("Rest Party", "Memorize Spells", "Pray for Spells", "Scribe Scrolls", "Preferences",
        "Game Options")
# (our addition) the journal: on the camp menu after Scribe Scrolls.
S_JOURNAL, TITLE_JOURNAL = "Journal", "Journal:"
JOURNAL_TABS = ("Quests", "Side Quests", "Log")      # (Log: the messages so far, newest last)
TAB_LOG = 2
S_NOTHING_YET = "Nothing written here yet."
S_DONE, S_OPEN = "[X]", "[ ]"
# (our addition) "Rest Until Healed": Rest Party without its questions - the
# healers heal, the rest goes on until nobody is hurt - and the hours pass
# REST_FAST times as quickly. (Poison and starving still ask; monsters, a key
# or a click still end it.)
S_REST_HEALED = "Rest Until Healed"
REST_FAST = 8
JOURNAL_AT = 4                      # its place in the list (0 = first)

# (our addition) the camp's menus in the small font with slimmer buttons, so
# more fit (the journal); False brings back the original's layout - and
# menu, without the journal.
COMPACT = True
OPTIONS = ("Load Game", "Save Game", "Drop Character", "Quit Game")
TITLE_CAMP, TITLE_PREFS, TITLE_OPTIONS = "Camp:", "Preferences:", "Game Options:"
S_SELECT_MAGE = "\r\r Select a character\r from your party who\r would like to learn\r spells."
S_PALADIN_LOW = "\r Your Paladin is \r too low a level\r for spells."
S_NO_BOOK = "\r\r The Mage has no\r Spell Book!"
S_SELECT_CLERIC = "\r\r\r Select a character\r from your party\r who would like to\r pray for spells."
S_NO_CLERIC = "\r You don't have\r any Cleric able\r to pray in your\r party."
S_NO_MAGE = "\r You don't have\r any Mage able to\r learn spells."
S_SPELLS_AVAILABLE = "Spells Available:"
S_HEALERS = "\rWill your healers\rheal the party?"
S_STILL_INJURED = " Someone is still\r injured. Rest\r until healed?"
S_RESTING = "Resting party."
S_RESTED = "\r All characters\r are fully\r rested."
S_NEED_REST = " Your party needs\r to rest to gain\r spells."
S_DROP_FOUR = " You cannot have\r less than four\r characters."
S_EXIT_GAME = " Are you sure you\r wish to exit the\r game?"
S_NO_SPELLS = " Nobody has\r spells to\r regain."          # (our messages: Rest Party is for spells)
S_SPELLS_BACK = " All spells\r have been\r regained."
S_STARVING = " Your party is\r starving. Do you\r wish to continue\r resting?"
S_SCRIBE_TITLE = "Select the scroll(s)\ryou wish to scribe."
S_SELECT_SCRIBE = "\r\r\r Select a Mage\r from your party\r who would like to\r scribe spells."
S_NO_SCROLLS = " You don't have\r any scolls to be\r scribed."           # (sic)
S_NO_NEEDED_SCROLLS = " You don't have\r any scrolls that\r this Mage needs."
S_NO_SCRIBE_MAGE = "\r You don't have\r any Mage able to\r scribe scrolls."
S_POISONED = "Poisoned party\rmembers will die!\rRest anyway?"
S_MONSTERS_NEAR = "You can't rest here, monsters are near."
S_GAINED, S_MEMORIZED, S_HEALS = "{} gained {}.", "{} memorized {}.", "{} casts healing on {}."
S_HOURS = "Hours rested: {:<4d}"
PREFS = ("Tunes are {}", "Sounds are {}", "God mode is {}",   # (god mode: for testing)
         "Sound is {}")                                       # (AdLib or Amiga, if its files are here)
S_COMBAT_LOG = "Combat log is {}"       # (our addition: combat.COMBAT_LOG, kept in the settings)
S_HIT_EFFECTS = "Hit effects are {}"     # (our addition: hitfx.ENABLED, kept in the settings)
S_RUMBLE = "Rumble is {}"               # (our addition: the controller shakes when a character is hurt)
S_BUTTONS = "Buttons: {}"                # (our addition: the controller's symbols on the hands they use)
S_MOVEMENT = "Movement: {}"               # (our addition: transitions.py - the view slides between squares)
BUTTON_STYLES = ("xbox", "playstation", "off")
BUTTON_NAMES = {"xbox": "Xbox", "playstation": "PlayStation", "off": "not shown"}
S_MUSIC_VOLUME = "Music volume: {}%"     # (our addition: click / right: louder, right click / left: softer)
VOLUME = "music_volume"                  # its button's value
STEPPED = (VOLUME,)                      # buttons that turn a setting up or down (see Camp.menu)

# --- Tables -------------------------------------------------------------------------

# (trilogy build, E5) Spells per spell level by caster level - NUM_SPELLS_MAGE,
# NUM_SPELLS_CLERIC (+ NUM_SPELLS_WIS_ADJ for wisdom 13-19), NUM_SPELLS_PAL, each
# T.NUM_SPELLS_STRIDE wide - and which cleric / paladin spells they may pray for
# (CLERIC_AVAILABLE, PALADIN_AVAILABLE) are each game's tables. The old names still
# answer (__getattr__ below).


def _permanent(spell_type: int, s: int) -> bool:
    """(trilogy build) EOB2's clerics always have Turn Undead (cleric list 29) in
    slot 0: never counted, never cleared (the memorise page, GI_EOB2)."""
    import games
    return bool(spell_type) and s == 29 and games.current().rules.spells_v2


def _level_row(table, lv: int) -> list:
    stride = T.NUM_SPELLS_STRIDE
    lv = max(0, min(lv, len(table) // stride - 1))
    return list(table[lv * stride:lv * stride + stride])


def spells_per_level(game, ci: int, spell_type: int) -> list:
    """How many spells of each spell level a character may memorise or pray
    for (the memorise page's np[]): T.NUM_SPELLS_STRIDE entries."""
    c = game.party[ci]
    per_level = [0] * T.NUM_SPELLS_STRIDE
    if spell_type:
        li = spells._level_index(c, 2)
        if li == -1:
            li = spells._level_index(c, 4)
            if li != -1:
                per_level = _level_row(T.NUM_SPELLS_PAL, c.levels[li] - 1)
        else:
            wis = _level_row(T.NUM_SPELLS_WIS_ADJ, c.wisdom - 12)
            per_level = [n + (wis[i] if n else 0) for i, n in enumerate(_level_row(T.NUM_SPELLS_CLERIC, c.levels[li] - 1))]
    else:
        li = spells._level_index(c, 1)
        if li != -1:
            per_level = _level_row(T.NUM_SPELLS_MAGE, c.levels[li] - 1)
        if game.items is not None and any(
                game.items.items[c.inventory[s]].type == TYPE_RING and game.items.items[c.inventory[s]].value == 1
                for s in (25, 26) if c.inventory[s]):
            per_level[3] <<= 1                     # ring of wizardry
            per_level[4] <<= 1
    return per_level


def _available_spells(game, ci: int, spell_type: int) -> int:
    """Which spells of the list the character may choose (bit n - 1 for spell n)."""
    c = game.party[ci]
    if spell_type:
        if spells._level_index(c, 2) != -1:
            return T.CLERIC_AVAILABLE
        return T.PALADIN_AVAILABLE if spells._level_index(c, 4) != -1 else 0
    if spells._level_index(c, 1) == -1:
        return 0
    return c.mage_spells_known | spells.IDENTIFY_KNOWN   # (our addition: every mage)


def write_memorised(game, ci: int, spell_type: int, assigned: dict) -> bool:
    """The memorise page's choice written to the character's slots: what is
    already memorised stays as far as it was chosen again, the rest waits to be
    learnt by resting (as a negative number). (EOB2: a cleric's slot 0 is Turn
    Undead.) True if anything waits for rest."""
    c = game.party[ci]
    levels = spells.CLERIC_LEVELS if spell_type else spells.MAGE_LEVELS
    slots = c.cleric_spells if spell_type else c.mage_spells
    top = max(33, len(levels) + 1)            # (our Identify: EOB2's mage list 33)
    known = [0] * top
    for s in slots:
        if 0 < s < top and not _permanent(spell_type, s):
            known[s] += 1
    for i in range(80):
        slots[i] = 0
    if _permanent(spell_type, 29):
        slots[0] = 29
    rest = False
    for s in range(1, top):
        want = assigned.get(s, 0)
        keep = min(known[s], want)
        extra = want - keep
        if not want or s > len(levels) or levels[s - 1] < 1:
            continue
        pg = levels[s - 1] - 1
        for value, count in ((s, keep), (-s, extra)):
            for _ in range(count):
                for k in range(10):
                    if not slots[pg * 10 + k]:
                        slots[pg * 10 + k] = value
                        break
        rest |= extra > 0
    return rest


def __getattr__(name):
    if name in ("NUM_SPELLS_MAGE", "NUM_SPELLS_CLERIC", "NUM_SPELLS_WIS_ADJ", "NUM_SPELLS_PAL",
                "CLERIC_AVAILABLE", "PALADIN_AVAILABLE", "HEAL_SPELLS", "LAY_ON_HANDS"):
        from games import T
        return getattr(T, name)
    raise AttributeError(f"module 'camp' has no attribute {name!r}")
STARTING_SPELLBOOK = 0x26C           # a new mage's book: detect magic, magic missile,
                                     # shield, shocking grasp, Melf's acid arrow
TYPE_SPELLBOOK, TYPE_HOLY_SYMBOL, TYPE_MAGE_SCROLL, TYPE_RING = 29, 30, 34, 47

# Screen areas (the original's screen dims 10 and 11) and highlight frames
MENU_AREA = (0, 0, 176, 144)
BOX_AREA = (8, 20, 160, 56)
_FRAMES = ((0xB7, 0x01, 0xF7, 0x34), (0xFF, 0x01, 0x13F, 0x34), (0xB7, 0x35, 0xF7, 0x68),
           (0xFF, 0x35, 0x13F, 0x68), (0xB7, 0x69, 0xF7, 0x9C), (0xFF, 0x69, 0x13F, 0x9C))
_FRAME_COLOURS = (0x0F, 0xB0, 0xB2, 0xB4, 0xB6, 0xB8, 0xBA, 0xBC, 0x0C, 0xBC, 0xBA, 0xB8,
                  0xB6, 0xB4, 0xB2, 0xB0)
LIGHT_BLUE = 9
TICK = 55


# --- Input -------------------------------------------------------------------------

@dataclass
class Event:
    kind: str                 # "click", "rclick", "move", "key", "tick"
    x: int = 0
    y: int = 0
    key: str = ""             # "esc", "up", "down", "left", "right", "enter", "plus", "minus"
    dt: int = 0


def _inside(ev, rect) -> bool:
    x, y, w, h = rect
    return x <= ev.x < x + w and y <= ev.y < y + h


# --- Drawing helpers ------------------------------------------------------------------

def menu_box(buf, x, y, w, h, clicked=False, fill=True):
    """The double-framed menu box (drawMenuButtonBox)."""
    c1, c2 = (H.FILL, H.FILL) if clicked else (H.FRAME_LIGHT, H.FRAME_DARK)

    def draw():
        H.draw_box(buf, x, y, w, h, c1, c2, None)
        H.draw_box(buf, x + 1, y + 1, w - 2, h - 2, H.FRAME_LIGHT, H.FRAME_DARK, H.FILL if fill else None)
    if fill:                                   # (our addition: the enhanced graphics' stone)
        H.stone(buf, x, y, w, h, draw, pressed=clicked)
    else:
        draw()


def text(buf, font, s, x, y, colour=H.WHITE, back=None):
    """Shaded text; "\\r" starts a new line."""
    for i, line in enumerate(s.split("\r")):
        if back is not None:
            H._fill(buf, x, y + i * font.height, x + len(line) * font.width - 1,
                    y + (i + 1) * font.height - 1, back)
        H._shaded_text(buf, font, line, x, y + i * font.height, colour)


@dataclass
class Button:
    label: str
    rect: tuple
    value: object
    flags: int = 3            # 1 boxed, 2 highlightable, 4 centred label

    def draw(self, buf, font, highlight=False, clicked=False):
        x, y, w, h = self.rect
        if self.flags & 1:
            menu_box(buf, x, y, w, h, clicked)
        if self.label:
            if font.height < 8:                 # (the compact layout: the small font, centred up/down)
                ty = y + ((h - font.height + 1) >> 1)
                tx = x + ((w - len(self.label) * font.width) >> 1) + 1 if self.flags & 4 else x + 4
            elif self.flags & 4:
                tx, ty = x + ((w - len(self.label) * font.width) >> 1) + 1, y + ((h - 7) >> 1)
            else:
                tx, ty = x + 4, y + 3
            text(buf, font, self.label, tx, ty, H.LIGHT_RED if highlight else H.WHITE)


def _main_buttons(labels, values=None):
    """A menu's buttons (values 1, 2, ... unless given) and Exit (0)."""
    values = values or list(range(1, len(labels) + 1))
    if COMPACT:
        step = 12 if len(labels) <= 9 else 11          # (ten lines still end above Exit)
        out = [Button(s, (12, 17 + step * i, 158, step - 1), v) for i, (s, v) in enumerate(zip(labels, values))]
        out.append(Button("Exit", (130, 128, 40, 11), 0, 7))
        return out
    out = [Button(s, (12, 20 + 17 * i, 158, 14), v) for i, (s, v) in enumerate(zip(labels, values))]
    out.append(Button("Exit", (128, 122, 40, 14), 0, 7))
    return out


def _camp_buttons():
    """The camp menu: the original's six, with the journal among them (only
    in the compact layout: the original's has no room for a seventh)."""
    if not COMPACT:
        return _main_buttons(MAIN)
    labels, values = list(MAIN), list(range(1, len(MAIN) + 1))
    labels.insert(JOURNAL_AT, S_JOURNAL)
    values.insert(JOURNAL_AT, "journal")
    labels.insert(1, S_REST_HEALED)            # (our addition) after Rest Party
    values.insert(1, "rest_healed")
    return _main_buttons(labels, values)


def menu_font(hud):
    """The camp's menus' font: the small one in the compact layout."""
    return hud.font6 if COMPACT else hud.font8


# --- Views (what's on screen while a dialog waits) -------------------------------------

class MenuView:
    def __init__(self, title, buttons, title_colour=LIGHT_BLUE, highlight=0):
        self.title, self.buttons, self.title_colour, self.highlight = title, buttons, title_colour, highlight
        self.frame_char = None

    def draw(self, buf, hud):
        x, y, w, h = MENU_AREA
        H._fill(buf, x, y, x + w - 1, y + h - 1, H.FILL)
        menu_box(buf, x, y, w, h)
        f = menu_font(hud) if getattr(self, "compact", True) else hud.font8
        if self.title:
            text(buf, f, self.title, 5, 5, self.title_colour)
        for i, b in enumerate(self.buttons):
            b.draw(buf, f, i == self.highlight)


def _triangle(buf, x, y, up, colour=H.WHITE):
    """A 5x3 arrowhead (the small font has no good one)."""
    for i in range(3):
        row = i if up else 2 - i
        H._fill(buf, x + 2 - row, y + i, x + 2 + row, y + i, colour)


class JournalView:
    """The journal (our addition): its sections as tabs (Quests, Side
    Quests), the chosen one's entries on a page that scrolls."""
    PAGE = (6, 27, 164, 98)               # the page's box (x, y, w, h)
    LINE_CHARS = 26                        # (FONT6: 6 pixels a letter, inside the page)
    COLOURS = {"title": H.WHITE, "done": H.YELLOW, "hint": LIGHT_BLUE, "note": H.WHITE}

    def __init__(self, game=None):
        self.game = game
        self.tabs = [Button(JOURNAL_TABS[0], (6, 14, 60, 11), 0, 7),
                     Button(JOURNAL_TABS[1], (68, 14, 76, 11), 1, 7),
                     Button(JOURNAL_TABS[2], (146, 14, 26, 11), TAB_LOG, 7)]
        self.buttons = [Button("Exit", (130, 128, 40, 11), "exit", 7)]
        self.highlight = 0
        self.tab = 1 if self.entries(0) == [] else 0     # (open on Side Quests while Quests is empty)
        self.top = 0
        self.font = None                   # (the page's font, once drawn: lines as long as it fits)

    # -- what's written --
    def entries(self, tab):
        """The entries of a section: [(title, done, hint)]."""
        g = self.game
        if g is None or getattr(g, "journal", None) is None:
            return []
        if tab == 1:
            return [(f"{games.place_name(q.level)}: {q.title}", d, q.hint)
                    for q, d in g.journal.side_quests(g.flags)]
        return g.journal.quests(g.flags)

    def lines(self):
        """The page's lines: (text, colour)."""
        out = []
        if self.tab == TAB_LOG:            # the log: everything the message lines have said
            for m in getattr(self.game, "messages", []) if self.game is not None else []:
                first, *more = self._wrap(m, self.LINE_CHARS)
                out.append((first, "note"))
                out += [("  " + line, "note") for line in self._wrap(" ".join(more), self.LINE_CHARS - 2)]
            return out or [(S_NOTHING_YET, "note")]
        if self.tab == 0:                  # quests: the title, then its objectives ticked off
            for q, d, objs in self.entries(0):
                if out:
                    out.append(("", "note"))
                out += [(line, "done" if d else "title") for line in self._wrap(q.title, self.LINE_CHARS)]
                for o, od in objs:
                    first, *more = self._wrap(f"{S_DONE if od else S_OPEN} {o.text}", self.LINE_CHARS - 1)
                    kind = "done" if od else "hint"
                    out.append((" " + first, kind))
                    out += [("     " + line, kind) for line in self._wrap(" ".join(more), self.LINE_CHARS - 5)]
            return out or [(S_NOTHING_YET, "note")]
        for title, d, hint in self.entries(self.tab):
            if out:
                out.append(("", "note"))
            kind = "done" if d else "title"
            first, *more = self._wrap(f"{S_DONE if d else S_OPEN} {title}", self.LINE_CHARS)
            out.append((first, kind))
            out += [("    " + line, kind) for line in self._wrap(" ".join(more), self.LINE_CHARS - 4)]
            out += [("  " + line, "hint") for line in self._wrap(hint, self.LINE_CHARS - 2)]
        return out or [(S_NOTHING_YET, "note")]

    def _wrap(self, text, chars):
        return H.wrap_room(text, chars, self.font)

    def rows(self, hud=None) -> int:
        return (self.PAGE[3] - 6) // (hud.font6.height if hud else 6)

    def scroll(self, step) -> None:
        self.top = max(0, min(self.top + step, max(0, len(self.lines()) - self.rows())))

    def show_tab(self, tab) -> None:
        """Another section: from its top - the log from its end (the newest)."""
        self.tab, self.top = tab, 0
        if tab == TAB_LOG:
            self.scroll(10 ** 6)

    def draw(self, buf, hud):
        x, y, w, h = MENU_AREA
        H._fill(buf, x, y, x + w - 1, y + h - 1, H.FILL)
        menu_box(buf, x, y, w, h)
        f = hud.font6
        if self.font is not f:
            self.font = f
            self.scroll(10 ** 6 if self.tab == TAB_LOG else 0)
        text(buf, f, TITLE_JOURNAL, 5, 5, LIGHT_BLUE)
        for t in self.tabs:
            t.draw(buf, f, t.value == self.tab, clicked=t.value == self.tab)
        px, py, pw, ph = self.PAGE
        # (the enhanced graphics: the page in a darker stone - our addition)
        H.stone(buf, px, py, pw, ph, lambda: H.draw_box(buf, px, py, pw, ph, H.FRAME_DARK, H.FRAME_LIGHT, H.FILL),
                pressed=True)
        lines = self.lines()
        rows = self.rows(hud)
        for i, (line, kind) in enumerate(lines[self.top:self.top + rows]):
            H.long_line(buf, f, line, px + 4, py + 3 + i * f.height, pw - 8, self.COLOURS[kind], shaded=True)
        if self.top > 0:                                   # more above / below: little triangles
            _triangle(buf, px + pw - 9, py + 3, True)
        if self.top + rows < len(lines):
            _triangle(buf, px + pw - 9, py + ph - 7, False)
        for b in self.buttons:
            b.draw(buf, f, True)


class TextBoxView:
    def __init__(self, message, under=None):
        self.message, self.under = message, under

    def draw(self, buf, hud):
        if self.under is not None:
            self.under.draw(buf, hud)
        x, y, w, h = BOX_AREA
        H._fill(buf, x, y, x + w - 1, y + h - 1, H.FILL)
        menu_box(buf, x, y, w, h)
        text(buf, hud.font8, self.message, x + 5, y + 5)


class ConfirmView(TextBoxView):
    def __init__(self, message, under=None):
        super().__init__(message, under)
        self.buttons = [Button("Yes", (16, 57, 32, 14), True, 7), Button("No", (128, 57, 32, 14), False, 7)]
        self.highlight = 0

    def draw(self, buf, hud):
        x, y, w, h = BOX_AREA
        if self.under is not None:
            self.under.draw(buf, hud)
        H._fill(buf, x, y, x + w - 1, y + h - 1, H.FILL)
        menu_box(buf, x, y, w, h)
        text(buf, hud.font8, self.message, x + 8, y + 4)
        for i, b in enumerate(self.buttons):
            b.draw(buf, hud.font8, i == self.highlight)


class RestView:
    def __init__(self):
        self.hours = 0

    def draw(self, buf, hud):
        x, y, w, h = MENU_AREA
        H._fill(buf, x, y, x + w - 1, y + h - 1, H.FILL)
        menu_box(buf, x, y, w, h)
        text(buf, hud.font8, S_RESTING, 8, 5, LIGHT_BLUE)
        text(buf, hud.font8, S_HOURS.format(self.hours), 8, 20)


class SelectView(MenuView):
    """Pick a character by clicking their box; others are greyed."""
    compact = False                       # (its messages are laid out for the big font)
    def __init__(self, title, eligible):
        super().__init__(title, [Button("Exit", (128, 122, 40, 14), None, 5)], H.WHITE, highlight=-1)
        self.eligible = eligible


class ListView(MenuView):
    """The memorise/pray menu and the scribe menu share this drawing."""
    def __init__(self, title, buttons, lines, highlight_line, info=None):
        super().__init__(title, buttons, LIGHT_BLUE, highlight=-1)
        self.lines, self.highlight_line, self.info = lines, highlight_line, info
        self.page = None

    def draw(self, buf, hud):
        super().draw(buf, hud)
        f = hud.font8
        if self.page is not None:
            self.buttons[2 + self.page].draw(buf, f, True)
        if self.info:
            text(buf, f, self.info, 8, 38, LIGHT_BLUE)
        for i, line in enumerate(self.lines):
            text(buf, f, line, 8, 50 + 9 * i, H.LIGHT_RED if i == self.highlight_line else H.WHITE)


# --- The camp ---------------------------------------------------------------------------

class Camp:
    def __init__(self, game):
        self.game = game
        self.view = None
        self.frame_char = None          # character box with the blinking frame
        self.grey: set = set()          # characters greyed out while choosing
        self.frame_clock = 0
        self.need_rest = False
        self.rest_ms = 0                # game time passed while resting
        self.done = False
        self.quit_game = False
        self.load_slot = None           # a saved game chosen in Load Game
        # As the original's clickedCamp: splats and hand statuses are cleared.
        for c in game.party:
            if c.present:
                c.damage_taken = 0
                c.slot_status[0] = c.slot_status[1] = 0
        game.book = None
        self._gen = self._run()
        self.view = next(self._gen)

    # -- driving the dialogs --
    def send(self, ev: Event) -> None:
        if self.done:
            return
        try:
            self.view = self._gen.send(ev)
        except StopIteration:
            self.done = True
            self._finish()

    def tick(self, dt: int) -> None:
        self.frame_clock += dt
        self.send(Event("tick", dt=dt))

    def draw(self, buf, hud, boxes: bool = True) -> None:
        if self.view is not None:
            self.view.draw(buf, hud)
        if boxes:
            self.draw_boxes(buf)

    def draw_boxes(self, buf) -> None:
        """The marks on the party's boxes: the greyed ones, the chosen one's frame. (Drawn
        before the dialog by the renderers, so the wide layout's boxes - taken from the
        picture before it - keep them.)"""
        for ci in self.grey:
            if ci < len(self.game.party) and self.game.party[ci].present:
                bx, by = H.BOX_X[ci & 1], H.BOX_Y[ci >> 1]
                for gx in range(4):
                    _grid(buf, bx + gx * 16, by)
        if self.frame_char is not None:
            # (our change: the original's blinking frame was drawn straight
            #  into the picture - lost in the enhanced graphics and in the
            #  wide layout's boxes. Now the target frame, its outer edge
            #  blinking in the original's colours)
            colour = _FRAME_COLOURS[(self.frame_clock // TICK) % len(_FRAME_COLOURS)]
            H.draw_target_select(buf, self.frame_char, colour)

    def _finish(self) -> None:
        g = self.game
        for c in g.party:
            sort_spell_list(c)
        self._apply_rest_time()
        self.view = None

    def _apply_rest_time(self) -> None:
        """Time passed while resting: spells run out, timers come due."""
        g = self.game
        if self.rest_ms:
            for c in g.party:
                for i in range(10):
                    if c.timers[i]:
                        c.timers[i] = max(1, c.timers[i] - self.rest_ms)
            g.timer_clock += self.rest_ms
            self.rest_ms = 0

    def _save_prep(self) -> None:
        for c in self.game.party:
            sort_spell_list(c)
        self._apply_rest_time()

    # -- small dialogs --
    def _wait(self, view, ms, interruptible=True):
        left = ms
        while left > 0:
            ev = yield view
            if ev.kind == "tick":
                left -= ev.dt
            elif interruptible and ev.kind in ("click", "rclick", "key"):
                return

    def textbox(self, message, under=None):
        yield from self._wait(TextBoxView(message, under or self.view), 1440)

    def confirm(self, message, under=None):
        view = ConfirmView(message, under or self.view)
        while True:
            ev = yield view
            if ev.kind == "click":
                for b in view.buttons:
                    if _inside(ev, b.rect):
                        return b.value
            elif ev.kind == "move":
                for i, b in enumerate(view.buttons):
                    if _inside(ev, b.rect):
                        view.highlight = i
            elif ev.kind == "key":
                if ev.key in ("left", "right"):
                    view.highlight ^= 1
                elif ev.key == "enter":
                    return view.highlight == 0
                elif ev.key == "esc":
                    return False

    def menu(self, title, buttons, title_colour=LIGHT_BLUE, highlight=0):
        """A list of buttons; returns the chosen one's value (Esc = 0).
        (our addition) A button whose value is a STEPPED one is a setting
        to turn up or down: click / Enter / right / plus return (value, +1),
        right click / left / minus (value, -1)."""
        view = MenuView(title, buttons, title_colour)
        view.highlight = max(0, min(highlight, len(buttons) - 1))
        while True:
            ev = yield view
            if ev.kind in ("click", "rclick"):
                for b in buttons:
                    if _inside(ev, b.rect):
                        if b.value in STEPPED:
                            return b.value, (1 if ev.kind == "click" else -1)
                        if ev.kind == "click":
                            return b.value
            elif ev.kind == "key" and buttons[view.highlight].value in STEPPED and \
                    ev.key in ("left", "right", "minus", "plus", "enter"):
                return buttons[view.highlight].value, (-1 if ev.key in ("left", "minus") else 1)
            elif ev.kind == "move":
                for i, b in enumerate(buttons):
                    if _inside(ev, b.rect):
                        view.highlight = i
            elif ev.kind == "key":
                if ev.key == "esc":
                    return 0
                if ev.key in ("up", "down"):
                    view.highlight = (view.highlight + (1 if ev.key == "down" else -1)) % len(buttons)
                elif ev.key == "enter":
                    return buttons[view.highlight].value

    def journal(self, tab=None):
        """The journal (our addition): left/right (or the tabs) change the
        section, up/down (or clicking the page's top or bottom half) scroll;
        Exit, Esc or Enter goes back to the camp menu."""
        if self.game is not None and hasattr(self.game, "update_journal"):
            self.game.update_journal()
        view = JournalView(self.game)
        if tab is not None:
            view.show_tab(tab)
        while True:
            ev = yield view
            if ev.kind == "click":
                if _inside(ev, view.buttons[0].rect):
                    return
                for t in view.tabs:
                    if _inside(ev, t.rect):
                        view.show_tab(t.value)
                px, py, pw, ph = view.PAGE
                if _inside(ev, view.PAGE):
                    view.scroll(-4 if ev.y < py + ph // 2 else 4)
            elif ev.kind == "key":
                if ev.key in ("esc", "enter"):
                    return
                if ev.key in ("left", "right"):
                    view.show_tab((view.tab + (1 if ev.key == "right" else -1)) % len(view.tabs))
                elif ev.key in ("up", "down"):
                    view.scroll(-1 if ev.key == "up" else 1)

    # -- the camp menu --
    def _run(self):
        menu = 0
        last = 0                       # (the preferences' last button, to stay on it)
        while True:
            if menu == 0:
                choice = yield from self.menu(TITLE_CAMP, _camp_buttons())
                if choice == 0:
                    if self.need_rest:
                        yield from self.textbox(S_NEED_REST)
                    return
                if choice in (1, "rest_healed"):
                    if (yield from self.rest_party(until_healed=choice == "rest_healed")):
                        return
                    # (the original clears it after any rest; ours only when
                    #  nothing is left to learn - a rest cut short still needs one)
                    self.need_rest = spells_to_learn(self.game)
                elif choice == 2:
                    ci = yield from self.select_character(S_SELECT_MAGE, 0x02)
                    if ci is not None:
                        yield from self.memorize(ci, 0)
                elif choice == 3:
                    from games import T
                    ci = yield from self.select_character(S_SELECT_CLERIC, T.PRAY_CLASS_FLAGS)
                    if ci is not None:
                        yield from self.memorize(ci, 1)
                elif choice == 4:
                    yield from self.scribe()
                elif choice == "journal":
                    yield from self.journal()
                elif choice == 5:
                    menu = 2
                elif choice == 6:
                    menu = 1
            elif menu == 1:
                choice = yield from self.menu(TITLE_OPTIONS, _main_buttons(OPTIONS))
                import menus
                if choice == 1:
                    slot = yield from menus.load_menu()
                    if slot is not None:
                        self.load_slot = slot
                        return
                elif choice == 2:
                    if (yield from menus.save_menu(self.game, before_save=self._save_prep)):
                        yield from self.textbox(menus.S_SAVED, MenuView(TITLE_OPTIONS, _main_buttons(OPTIONS), highlight=1))
                elif choice == 3:
                    if sum(1 for c in self.game.party if c.present) > 4:
                        ci = yield from self.select_character(" Select the\r character you\r wish to drop.", 0xFF)
                        if ci is not None:
                            import npc
                            npc.drop_character(self.game, ci)
                    else:
                        yield from self.textbox(S_DROP_FOUR)
                    menu = 0
                elif choice == 4:
                    if (yield from self.confirm(S_EXIT_GAME)):
                        # (back to the main menu - the camp closing on return used to
                        #  hide quit_game from the loop, so nothing happened: our fix)
                        self.game.menu_request = True
                        return
                    menu = 0
                else:
                    menu = 0
            elif menu == 2:
                g = self.game
                labels, values = zip(*preference_labels(g))
                buttons = _main_buttons(list(labels), list(values))
                at = next((i for i, b in enumerate(buttons) if b.value == last), 0)
                choice = yield from self.menu(TITLE_PREFS, buttons, highlight=at)
                last = choice[0] if isinstance(choice, tuple) else choice
                if isinstance(choice, tuple):        # (our addition) the music volume
                    v = audio.music_volume() + audio.MUSIC_VOLUME_STEP * choice[1]
                    audio.set_music_volume(0 if v > 100 else 100 if v < 0 else v)   # (round and round)
                    continue
                if not toggle_preference(g, choice):
                    menu = 0

    # -- choosing a character --
    def select_character(self, title, class_flags):
        """selectCharacterDialogue: 0x02 mages, 0x04 clerics (and paladins),
        0xFF anyone (dropping a character)."""
        from party import CLASS_FLAGS
        g = self.game
        eligible, starved = [], False
        for ci, c in enumerate(g.party):
            if not rules.test_character(c, 1):
                continue
            if class_flags != 0xFF and not CLASS_FLAGS[c.cls] & class_flags:
                continue
            if class_flags != 0xFF and (not c.food or not rules.test_character(c, 4)):
                starved = True
            else:
                eligible.append(ci)
        if not eligible:
            import games
            if class_flags == 0x02:               # (EOB2's own lines: menu 72 / 28)
                msg = (games.text("S_STARVED_MAGE", " An unconscious\r or dead Mage\r cannot memorize\r spells.")
                       if starved else games.text("S_NO_MAGE", S_NO_MAGE))
            elif class_flags & 0x04:              # (E12: EOB2's 0x14; its lines: menu 73 / 27)
                msg = (games.text("S_STARVED_CLERIC", " An unconscious\r or dead Cleric\r cannot pray for\r spells.")
                       if starved else games.text("S_NO_CLERIC", S_NO_CLERIC))
            else:
                msg = S_NO_SCRIBE_MAGE
            yield from self.textbox(msg)
            return None
        if len(eligible) == 1:
            result = eligible[0]
        else:
            self.grey = {ci for ci, c in enumerate(g.party) if c.present and ci not in eligible}
            self.frame_char = eligible[0]
            view = SelectView(title, eligible)
            result = None
            while True:
                ev = yield view
                if ev.kind == "click":
                    if _inside(ev, view.buttons[0].rect):
                        break
                    hit = next((ci for ci in eligible
                                if _inside(ev, (H.BOX_X[ci & 1], H.BOX_Y[ci >> 1], 64, 50))), None)
                    if hit is not None:
                        result = hit
                        break
                elif ev.kind == "key":
                    if ev.key == "esc":
                        break
                    if ev.key in ("left", "right", "up", "down"):
                        step = 1 if ev.key in ("right", "down") else -1
                        i = eligible.index(self.frame_char)
                        self.frame_char = eligible[(i + step) % len(eligible)]
                    elif ev.key == "enter":
                        result = self.frame_char
                        break
            self.grey, self.frame_char = set(), None
        if result is None or class_flags == 0xFF:
            return result
        c = g.party[result]
        if class_flags & 0x04:                    # (praying: EOB1 0x04, EOB2 0x14)
            li = spells._level_index(c, 4)
            if li != -1 and spells._level_index(c, 2) == -1 and c.levels[li] < 9:
                yield from self.textbox(S_PALADIN_LOW)
                return None
        elif not has_item(g, result, TYPE_SPELLBOOK):
            yield from self.textbox(S_NO_BOOK)
            return None
        return result

    # -- memorise / pray --
    def memorize(self, ci, spell_type):
        """runMemorizePrayMenu: choose how many of each spell, per level."""
        g = self.game
        c = g.party[ci]
        per_level = spells_per_level(g, ci, spell_type)
        avail_flags = _available_spells(g, ci, spell_type)
        levels = spells.CLERIC_LEVELS if spell_type else spells.MAGE_LEVELS
        names = spells.CLERIC_LIST if spell_type else spells.MAGE_LIST
        slots = c.cleric_spells if spell_type else c.mage_spells
        n_pages = T.BOOK_PAGES
        assigned = [0] * max(33, len(levels) + 1)          # spell -> how many chosen (our Identify: 33)
        on_page = [0] * len(per_level)
        for s in slots:
            if s == 0 or _permanent(spell_type, s):
                continue
            s = abs(s)
            if s >= len(assigned) or not 0 < s <= len(levels) or levels[s - 1] < 1:
                continue                               # (our fix: a slot from another game's list)
            assigned[s] += 1
            on_page[levels[s - 1] - 1] += 1
        pages = [[] for _ in range(len(per_level))]
        for i in range(max(32, len(levels))):          # (our Identify: EOB2's mage list 33, bit 32)
            if not avail_flags & (1 << i) or i >= len(levels):
                continue
            d = levels[i] - 1
            if d < 0:
                continue
            if not spell_type or per_level[d]:
                pages[d].append(i + 1)

        buttons = [Button("Clear", (8, 126, 48, 14), "clear", 5), Button("Exit", (128, 126, 40, 14), "exit", 5)]
        width = 32 if n_pages <= 5 else 27            # (EOB2: six levels - our narrower buttons)
        buttons += [Button(str(p + 1), (8 + width * p, 16, width - 8 + (3 if n_pages > 5 else 0), 20), p, 5)
                    for p in range(n_pages)]
        page, line = 0, 0
        self.frame_char = ci

        def build():
            lines = [f"{names[s]:<18s} {assigned[s]:1d}" for s in pages[page]]
            info = f"{per_level[page] - on_page[page]} of {per_level[page]} Remaining."
            v = ListView(S_SPELLS_AVAILABLE, buttons, lines, line, info)
            if line >= len(pages[page]):           # (our addition: keys/pad on the Clear button)
                v.highlight_line, v.highlight = -1, 0
            v.page = page
            return v

        def clear_page():
            for s in pages[page]:
                on_page[page] -= assigned[s]
                assigned[s] = 0

        while True:
            ev = yield build()
            spell_here = pages[page][line] if line < len(pages[page]) else None
            if ev.kind == "move" and 8 <= ev.x <= 168 and 50 <= ev.y <= 122:
                line = min((ev.y - 50) // 9, max(0, len(pages[page]) - 1))
            elif ev.kind in ("click", "rclick"):
                b = next((b for b in buttons if _inside(ev, b.rect)), None)
                if b is not None and ev.kind == "click":
                    if b.value == "exit":
                        break
                    if b.value == "clear":
                        clear_page()
                    else:
                        page, line = b.value, 0
                elif _inside(ev, (0, 50, 168, 72)) and spell_here is not None:
                    line = min((ev.y - 50) // 9, len(pages[page]) - 1)
                    spell_here = pages[page][line]
                    if ev.kind == "click":
                        if per_level[page] > on_page[page]:
                            assigned[spell_here] += 1
                            on_page[page] += 1
                    elif per_level[page] and assigned[spell_here]:
                        assigned[spell_here] -= 1
                        on_page[page] -= 1
            elif ev.kind == "key":
                if ev.key == "esc":
                    break
                # (our addition: down past the last spell is the Clear button -
                #  Enter there clears the page, as a click does)
                if ev.key == "up":
                    line = max(0, min(line, len(pages[page])) - 1)
                elif ev.key == "down":
                    line = min(len(pages[page]), line + 1)
                elif ev.key in ("left", "right"):
                    page, line = (page + (1 if ev.key == "right" else -1)) % n_pages, 0
                elif ev.key == "enter" and line >= len(pages[page]):
                    clear_page()
                elif ev.key in ("plus", "enter") and spell_here and per_level[page] > on_page[page]:
                    assigned[spell_here] += 1
                    on_page[page] += 1
                elif ev.key == "minus" and spell_here and per_level[page] and assigned[spell_here]:
                    assigned[spell_here] -= 1
                    on_page[page] -= 1
        self.frame_char = None

        # Write the choice back: what's already memorised stays (as far as it
        # was chosen again), the rest is to be learnt by resting.
        if write_memorised(g, ci, spell_type, {s: n for s, n in enumerate(assigned) if n}):
            self.need_rest = True

    # -- scribe --
    def scribe(self):
        """Copy mage scrolls into a mage's spellbook (scribeScrollDialogue)."""
        g = self.game
        where = {}                         # spell -> (character, slot) of a scroll
        for i in range(32):
            for ci in range(len(g.party)):
                slot = find_item(g, ci, TYPE_MAGE_SCROLL, i + 1)
                if slot >= 0:
                    where[i] = (ci, slot)
                    break
        if not where:
            yield from self.textbox(S_NO_SCROLLS)
            return
        ci = yield from self.select_character(S_SELECT_SCRIBE, 0x02)
        if ci is None:
            return
        c = g.party[ci]
        wanted = [i for i in sorted(where) if not c.mage_spells_known & (1 << i)][:6]
        if not wanted:
            yield from self.textbox(S_NO_NEEDED_SCROLLS)
            return
        line = 0
        exit_b = Button("Exit", (128, 126, 40, 14), "exit", 7)
        while wanted:
            view = ListView(S_SCRIBE_TITLE, [exit_b], [spells.MAGE_LIST[i + 1] for i in wanted], line)
            ev = yield view
            if ev.kind == "move" and 8 <= ev.x < 176 and 50 <= ev.y < 50 + 9 * len(wanted):
                line = (ev.y - 50) // 9
            elif ev.kind == "key" and ev.key in ("up", "down"):
                line = (line + (1 if ev.key == "down" else -1)) % len(wanted)
            elif (ev.kind == "click" and _inside(ev, exit_b.rect)) or (ev.kind == "key" and ev.key == "esc"):
                break
            elif (ev.kind == "click" and _inside(ev, (0, 50, 168, 72))) or (ev.kind == "key" and ev.key == "enter"):
                if ev.kind == "click":
                    line = (ev.y - 50) // 9
                if 0 <= line < len(wanted):
                    t = wanted.pop(line)
                    owner, slot = where.pop(t)
                    item = g.party[owner].inventory[slot]
                    c.mage_spells_known |= 1 << t
                    g.party[owner].inventory[slot] = 0
                    g.items.free(item)
                    line = 0

    # -- rest --
    def rest_party(self, until_healed=False):
        """(our addition) restParty, with the rest's own music and silence (audio.rest_begin)."""
        self._rest_audio = False
        try:
            return (yield from self._rest_party(until_healed))
        finally:
            if self._rest_audio:
                self._rest_audio = False
                if audio.rest_end():
                    self.game.update_music()      # (the level's music, if it has one, comes back)

    def _rest_party(self, until_healed=False):
        """Rest until spells are learnt and wounds healed, an hour at a time
        (restParty). Returns True if the camp should close (monsters came,
        or the party died).
        (our change) Rest Party (until_healed False) rests only until the
        spells are learnt - no healers, no "rest until healed?" - as Rest
        Until Healed does the healing. Nothing to learn: it says so."""
        g = self.game
        import games
        if getattr(g, "prevent_rest", 0):                  # (a script forbids it: restParty, _preventRest)
            g.show(games.text("MSG_REST_UNSAFE", "You do not feel it is safe to rest here."))
            return True
        if self._monsters_near():
            return True
        abort = games.current().rest_abort                 # (E8: restParty_extraAbortCondition, EOB2's nightmare)
        if abort is not None and abort(g):
            return True
        if not until_healed and not spells_to_learn(g):
            yield from self.textbox(S_NO_SPELLS)
            return False
        if any(rules.test_character(c, 1) and not rules.test_character(c, 0x10) for c in g.party):
            if not (yield from self.confirm(games.text("S_POISONED", S_POISONED))):
                return False
        injured = lowest_hp(g)
        use_healers = False
        audio.rest_begin()                                 # (our addition) the rest's music; no sound effects
        getattr(g, "ice_storms", []).clear()               # (long over by the time they've rested)
        import reflect
        reflect.clear(g)                                   # (and so is Reflect)
        self._rest_audio = True
        if injured and until_healed:
            for ci, c in enumerate(g.party):
                if not rules.test_character(c, 13) or not is_cleric_type(c) or not has_item(g, ci, TYPE_HOLY_SYMBOL):
                    continue
                if any(abs(s) in T.HEAL_SPELLS for s in c.cleric_spells):
                    use_healers = True
                    break
        view = RestView()
        crs = [0] * 6
        hours = 0
        res, rest_loop, rest_continue = False, True, until_healed
        l = 0
        stop_requested = False
        while not res and rest_loop:
            l += 1
            pause = 10
            # Relearn spells
            for ci, c in enumerate(g.party):
                crs[ci] += 1
                if not c.food or not rules.test_character(c, 5):
                    continue
                for slots, has, per_level, cleric in ((c.cleric_spells, has_item(g, ci, TYPE_HOLY_SYMBOL), 10, True),
                                                       (c.mage_spells, has_item(g, ci, TYPE_SPELLBOOK), 6, False)):
                    if not has:
                        continue
                    for ii in range(80):
                        if ii // per_level + 48 >= crs[ci]:
                            break
                        if slots[ii] >= 0:
                            continue
                        slots[ii] = -slots[ii]
                        crs[ci] = 48
                        name = spells.SPELLS[spells.spell_number(1 if cleric else 0, slots[ii])].name
                        g.show((S_GAINED if cleric else S_MEMORIZED).format(c.name, name))
                        pause += 80
                        break
            # Healers use their cure spells on the most hurt
            if use_healers:
                for ci, c in enumerate(g.party):
                    if not injured:
                        break
                    if not is_cleric_type(c) or not has_item(g, ci, TYPE_HOLY_SYMBOL):
                        continue
                    if crs[ci] >= 48 and any(-s in c.cleric_spells for s in T.HEAL_SPELLS):
                        break
                    for ii in range(80):
                        if not injured:
                            break
                        s = c.cleric_spells[ii]
                        # (the game's cure spells: EOB1 2/15/20, EOB2 3/16/20 - gui_eob restParty)
                        heal = dict(zip(T.HEAL_SPELLS, ((1, 8, 0), (2, 8, 1), (3, 8, 3)))).get(s)
                        if heal is None:
                            continue
                        c.cleric_spells[ii] = -s
                        crs[ci] = 0
                        target = g.party[injured - 1]
                        g.show(S_HEALS.format(c.name, target.name))
                        pause += 80
                        extra = spells.cure_bonus(spells.cleric_level(g, ci), s)       # (our change)
                        target.hp = min(target.hp_max, target.hp + rules.roll_dice(g.rng, *heal) + extra)
            if l == 6:
                l = 0
                hours += 1
                view.hours = hours
                pause += 160
                self.rest_ms += 32760 * TICK
                for ci, c in enumerate(g.party):           # poison works on
                    if rules.test_character(c, 1) and not rules.test_character(c, 16):
                        rules.inflict_damage(g, ci, 10)
                if hours % 8 == 0:
                    starving = False
                    for ci, c in enumerate(g.party):
                        if c.cls == 2:                     # paladins: lay on hands again
                            group = c.cleric_spells[:10]
                            loh = T.LAY_ON_HANDS
                            if loh in group:
                                pass
                            elif -loh in group:
                                c.cleric_spells[group.index(-loh)] = loh
                            elif 0 in group:
                                c.cleric_spells[group.index(0)] = loh
                        if not rules.test_character(c, 3):
                            continue
                        if c.food:
                            if c.hp < c.hp_max:
                                c.hp += 1
                            if not rules.has_ring(g, ci, rules.RING_SUSTENANCE):
                                if c.food <= 5:
                                    c.food = 0
                                    starving = True
                                else:
                                    c.food -= 5
                        else:
                            if hours % 24 or c.hp <= -10:
                                continue
                            rules.inflict_damage(g, ci, 1)
                            starving = True
                    if starving:
                        if not (yield from self.confirm(S_STARVING, view)):
                            rest_continue = rest_loop = False
                    injured = lowest_hp(g) if rest_loop else 0
            if until_healed and not spells_to_learn(g) and rest_loop and not rest_continue and injured:
                rest_continue = yield from self.confirm(S_STILL_INJURED, view)
                if not rest_continue:
                    rest_loop = False
            # Let time pass on screen; any key or click stops the rest.
            left = pause // REST_FAST if until_healed else pause
            while left > 0:
                ev = yield view
                if ev.kind == "tick":
                    left -= ev.dt
                elif ev.kind in ("click", "rclick", "key"):
                    stop_requested = True
            if stop_requested:
                rest_loop = False
            if rest_loop:
                res = self._monsters_near()
                if not res:
                    res = rules.party_defeated(g)
            if not spells_to_learn(g):
                if not rest_continue and not use_healers:
                    rest_loop = False
                if not injured or not until_healed:
                    rest_loop = False
        if not res and not injured:
            yield from self.textbox(S_RESTED, view)
        elif not res and not until_healed and not spells_to_learn(g):
            yield from self.textbox(S_SPELLS_BACK, view)
        import games
        rest_npc = games.current().rest_npc
        if not res and hours > 4 and rest_npc is not None:     # (trilogy build) restParty_npc
            for message in rest_npc(g):
                yield from self.textbox(message, view)
        return res

    def _monsters_near(self) -> bool:
        """Monsters get five moves while the party settles; if any is then
        within a square, the rest is off (restParty_updateMonsters)."""
        g = self.game
        if g.mover is None:
            return False
        from monsters import block_distance
        for _ in range(5):
            g.mover.update_unit(0)
            g.mover.update_unit(1)
            g._step_flights()
            if g.combat is not None:
                g.combat.update(10000)            # finish any swings
            for m in g.monsters.monsters:
                if not m.block or m.hp <= 0 or m.mode == 8:
                    continue
                if block_distance(g.mover.party_block, m.block) < 2:
                    g.show(S_MONSTERS_NEAR)
                    return True
        return False


def _grid(buf, x, y):
    """A 16x8 dotted grid over a box that can't be chosen."""
    rec = H._recording(buf)
    if rec:
        rec.image((), 16, 8, bytes(H.BLACK if (lx + ly + y) % 2 == 0 else 0
                                   for ly in range(8) for lx in range(16)), x, y)
    for yy in range(y, y + 8):
        for xx in range(x + (yy & 1), x + 16, 2):
            buf[yy * 320 + xx] = H.BLACK


# --- Helpers ---------------------------------------------------------------------------

def find_item(game, ci: int, item_type: int, value: int = -1) -> int:
    """Inventory slot with an item of that type (and value), or -1
    (checkInventoryForItem)."""
    c = game.party[ci]
    for slot, item in enumerate(c.inventory):
        if item and slot != 16:
            it = game.items.items[item]
            if it.type == item_type and (value == -1 or it.value == value):
                return slot
    return -1


def has_item(game, ci: int, item_type: int) -> bool:
    return find_item(game, ci, item_type) >= 0


def is_cleric_type(c) -> bool:
    return spells._level_index(c, 2) != -1 or spells._level_index(c, 4) != -1


def lowest_hp(game) -> int:
    """1 + the place of the living character with the fewest hit points
    who isn't at full health; 0 if nobody is hurt."""
    best, res = 900, -1
    for ci, c in enumerate(game.party):
        if rules.test_character(c, 3) and c.hp < c.hp_max and c.hp < best:
            best, res = c.hp, ci
    return res + 1


def spells_to_learn(game) -> bool:
    for ci, c in enumerate(game.party):
        if not rules.test_character(c, 0x43):
            continue
        if is_cleric_type(c) and has_item(game, ci, TYPE_HOLY_SYMBOL) and any(s < 0 for s in c.cleric_spells):
            return True
        if spells._level_index(c, 1) != -1 and has_item(game, ci, TYPE_SPELLBOOK) and any(s < 0 for s in c.mage_spells):
            return True
    return False


def sort_spell_list(c) -> None:
    """Order each level's spells: memorised first, then ones still to be
    learnt, then empty slots (sortCharacterSpellList)."""
    def key(s):
        return 80 if s == 0 else (-s + 40 if s < 0 else s)
    for slots in (c.mage_spells, c.cleric_spells):
        for lv in range(8):
            slots[lv * 10:lv * 10 + 10] = sorted(slots[lv * 10:lv * 10 + 10], key=key)


def _transitions():
    import transitions
    return transitions


def _hitfx():
    import hitfx
    return hitfx


def preference_labels(g) -> list[tuple[str, object]]:
    """The Preferences menu's lines: (label, value). The original's, and ours."""
    out = [(PREFS[0].format("ON" if g.pref_music else "OFF"), 1),
           (S_MUSIC_VOLUME.format(audio.music_volume()), VOLUME),
           (PREFS[1].format("ON" if g.pref_sounds else "OFF"), 2),
           (S_COMBAT_LOG.format("ON" if combat.COMBAT_LOG else "OFF"), 5),
           (S_HIT_EFFECTS.format("ON" if _hitfx().ENABLED else "OFF"), 9),
           (S_RUMBLE.format("ON" if getattr(g, "pref_rumble", True) else "OFF"), 6),
           (S_BUTTONS.format(BUTTON_NAMES.get(getattr(g, "pref_buttons", "xbox"), "Xbox")), 7),
           (S_MOVEMENT.format("Smooth" if _transitions().ENABLED else "Instant"), 8),
           (PREFS[2].format("ON" if g.god_mode else "OFF"), 3)]
    if audio.amiga_available():
        out.append((PREFS[3].format(audio.backend().upper()), 4))
    return out


def toggle_preference(g, choice) -> bool:
    """A Preferences line chosen: change it (and keep it in the settings where
    it's ours). False: not a preference (leave the menu)."""
    if choice == 1:
        g.pref_music = not g.pref_music
        audio.set_enabled(music_on=g.pref_music)
    elif choice == 2:
        g.pref_sounds = not g.pref_sounds
        audio.set_enabled(sounds_on=g.pref_sounds)
    elif choice == 3:
        g.god_mode = not g.god_mode
    elif choice == 5:
        combat.COMBAT_LOG = not combat.COMBAT_LOG
        audio.save_settings(combat_log=combat.COMBAT_LOG)
    elif choice == 6:
        type(g).pref_rumble = not getattr(g, "pref_rumble", True)
        audio.save_settings(rumble=g.pref_rumble)
    elif choice == 7:
        now = getattr(g, "pref_buttons", "xbox")
        type(g).pref_buttons = BUTTON_STYLES[(BUTTON_STYLES.index(now) + 1) % 3 if now in BUTTON_STYLES else 0]
        audio.save_settings(buttons=g.pref_buttons)
    elif choice == 8:
        T = _transitions()
        T.ENABLED = not T.ENABLED
        audio.save_settings(smooth_moves=T.ENABLED)
    elif choice == 9:
        H = _hitfx()
        H.ENABLED = not H.ENABLED
        audio.save_settings(hit_effects=H.ENABLED)
    elif choice == 4 and audio.amiga_available():
        audio.set_backend("adlib" if audio.backend() == "amiga" else "amiga")
        audio.save_settings(sound=audio.backend())
    else:
        return False
    return True
