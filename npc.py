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
npc.py - Meeting the people of the dungeon (the script's "sequence" command
with an NPC number).

The eight encounters are hard-coded in the original (EoBEngine::
runNpcDialogue); the level script starts one and waits for it, then looks
at the global flags the conversation set:

    0  level 4   Taghor, the injured dwarf: tend his wounds, talk, leave
    1  level 5   Armun, the dwarves' spokesman: his offer, Dorhum joining,
                 Prince Keirgar's return, the potion that wakes the king
    2  level 5   the dwarven cleric: heal the party, raise the dead
    3  level 7   the drow patrol: attack, or bribe with kenku eggs
    4  level 10  Shindia: kill her, hear her out, let her go
    5  level 12  Xanathar: surrender (and drop what you hold) or attack
    6  level 6   the dark-robed figure's speech
    7  level 10  Prince Keirgar in his bonds: free him, kill him, leave

What's on screen follows npcSequence: the 3D view with the NPC drawn from
OUTTAKE.CPS, and the dialogue box over the bottom of the screen with the
text (screen area 9), the choice buttons below it, and MORE at the bottom
right whenever the text waits.

The text layout is the original's TextDisplayer_rpg (displayText and
printLine): 6x6 characters, words wrapped at spaces, and when the area is
full, MORE before the next page.

Characters who join come from the original's presets (initNpc). Joining
when the party has six asks which one to drop (prepareForNewPartyMember),
and anyone dropped leaves everything they carry on the floor
(removeCharacterFromParty). The cleric can also raise the remains
("bones") of six adventurers found in the dungeon, who then ask to join.
"""

from __future__ import annotations

import struct

import hud as H
import drawlist
from assets import read_game_file
from camp import Event
from menus import Dialog

# --- The original's data (EOB1 DOS, English) ----------------------------------------------

S_MORE = "MORE"
S_YES_NO = ("yes", "no")
S_CANCEL = "CANCEL"
S_REPEAT = "Repeat"                        # (our addition: Sega CD scenes play again)
S_NPC_MAX = "You may only have six characters in your party.  Select the one you wish to drop."
S_NPC_JOIN = "{} joins the party.\r"

# _npcStrings: [0] the cleric's lines, then the button sets.
NPC_STRINGS = (
    ("\r     I wish you luck in your travels.", "Which should be resurrected?"),
    ("Tend his wounds", "Talk", "Leave"),
    ("Tend his wounds", "Leave"),
    ("Hear proposal", "Leave"),
    ("Help him", "Leave"),
    ("Heal Party", "Leave"),
    ("Heal Party", "Resurrect Dead", "Leave"),
    ("Attack", "Bribe"),
    ("Kill her", "Hear her out", "Let her go"),
    ("Surrender", "Attack"),
    ("Free Him", "Kill Him", "Leave"),
)

# (trilogy build) The NPC tables are each game's (games/<game>/tables.py):
# NPC_NAMES, NPC_PRESETS, NPC_SHP_DATA, NPC_FACES, HORN_STRINGS, HORN_SOUNDS.
_TABLE_NAMES = ("NPC_NAMES", "NPC_PRESETS", "NPC_SHP_DATA", "NPC_FACES", "HORN_STRINGS", "HORN_SOUNDS")


def __getattr__(name):
    """The old table names, for the game selected."""
    if name in _TABLE_NAMES:
        from games import T
        return getattr(T, name)
    raise AttributeError(f"module 'npc' has no attribute {name!r}")


# A raised adventurer beside the cleric: body, head, and the head's height.
NPC_SUB_SHP_INDEX1 = (0x09, 0x08, 0x08, 0x09, 0x09, 0x0A)
NPC_SUB_SHP_INDEX2 = (0x0D, 0x0B, 0x0C, 0x0E, 0x0F, 0x10)
NPC_SUB_SHP_Y = (0x34, 0x31, 0x31, 0x34, 0x34, 0x45)

# The dialogue box and its text (gui settings and screen area 9, VGA).
BOX = (0, 121, 320, 79)
FIELD = (8, 125, 304, 64)
CHAR_W, LINE_H = 6, 6                      # FONT6
BUTTON_W, BUTTON_H, BUTTON_TEXT_Y = 95, 9, 2
BUTTON_X = (59, 166, 4, 112, 220, 4, 112, 220, 4, 112, 220, 4, 112, 220)
BUTTON_Y = (0, 0, 0, 0, 0, 12, 12, 12, 24, 24, 24, 36, 36, 36)
WAIT_BUTTON = (285, 189, 31)              # MORE (wait button mode 0)
WAIT_RESERVE = 7
LABEL_HIGHLIGHT, LABEL_NORMAL = 9, 15     # light blue, white
SCENE = (0, 0, 176, 120)
# (our addition, the enhanced graphics) A redrawn picture of each encounter, in place of its sprite:
# hires/eob1/screens/<name>.webp (any picture format), stretched over the whole scene. EOB1 only.
NPC_SCENE_PICTURES = ("screens/Taghor", "screens/Armun", "screens/DwarfCleric", "screens/DrowPatrol",
                      "screens/Shindia", "screens/Xanathar", "screens/DarkRobedFigure", "screens/Keirgar")
DWARF_KING_PICTURE = "screens/DwarfKing"          # Armun's scene with the king woken (sub-scene 0)
# the six raised beside the cleric (NPC_NAMES' first six, spelt as a file name), by sub-scene
RAISED_PICTURES = ("screens/Anya", "screens/Beohram", "screens/Kirath", "screens/Ileria", "screens/Tyrra",
                   "screens/TodUphill")
PRINCE_RETURNED_PICTURE = "screens/KeirgarReturned"   # Armun's scene as the prince is given back


def scene_picture(index: int, sub: int = -1):
    """The redrawn picture's name for encounter `index` (and its sub-scene), or None."""
    if index == 1 and sub == 0:
        return DWARF_KING_PICTURE
    if index == 2 and 0 <= sub < len(RAISED_PICTURES):
        return RAISED_PICTURES[sub]
    return NPC_SCENE_PICTURES[index] if 0 <= index < len(NPC_SCENE_PICTURES) else None

ITEM_KIND_BONES = 8                        # item type "extra" (low 7 bits) of remains
TYPE_BONES = 33
FLAG_PARALYZED = 4

# Global flags (game.flags[17]) the conversations use.
F_TAGHOR_TALKED, F_TAGHOR_JOINED = 0x2000, 0x4000
F_ARMUN_ASKED, F_ARMUN_HELPED = 0x8000, 0x10000
F_CLERIC_USED = 0x20000
F_PRINCE_RETURNED, F_KING_AWAKE = 0x80000, 0x100000
F_SHINDIA_KILLED, F_DROW_BRIBED, F_SHINDIA_MET = 0x200000, 0x400000, 0x800000
F_SPEECH_HEARD, F_XANATHAR_MET, F_KEIRGAR_MET = 0x1000000, 0x2000000, 0x4000000
F_DROW_ATTACKED = 0x8400000


def text_dat(game, number: int) -> str:
    """TEXT.DAT string `number` (1-based), as the original stores it."""
    data = getattr(game, "_text_dat", None)
    if data is None and game.data_dir:
        data = read_game_file(game.data_dir, "TEXT.DAT") or b""
        game._text_dat = data
    if not data or number < 1 or number * 2 > struct.unpack_from("<H", data, 0)[0]:
        return ""
    (offset,) = struct.unpack_from("<H", data, (number - 1) * 2)
    return data[offset:data.index(b"\0", offset)].decode("latin-1")


# --- The screen: a canvas for the box, and the NPC scene --------------------------------

NPC_BOX_KEY = "ui/layout/npc_box"     # (our addition) the enhanced graphics' picture for the box
NPC_TEXT_EM = 1.25                     # (our addition) the conversation's TrueType text this much bigger


class NpcView:
    """What the renderer draws over the play screen: the scene in the 3D
    view and the dialogue box at the bottom."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.version = 0

    def draw(self, buf, hud):
        import drawlist
        ctx = self.ctx
        if ctx.scene is not None:
            x, y, w, h = SCENE
            drawlist.raw(x, y, w, h)
            page = ctx.scene.pages[0]
            for r in range(y, y + h):
                buf[r * 320 + x:r * 320 + x + w] = page[r * 320 + x:r * 320 + x + w]
            rec = drawlist.current
            if rec is not None and ctx.scene_picture:
                # (the redrawn picture, if there is one, covers the original's: else it's the same pixels)
                pixels = b"".join(bytes(page[r * 320 + x:r * 320 + x + w]) for r in range(y, y + h))
                rec.image((ctx.scene_picture,), w, h, pixels, x, y, alpha=True)
        bx, by, bw, bh = BOX
        # (enhanced graphics: the box's text and frames go over as drawn, so
        # the redrawn fonts and boxes show; see drawlist.copy_region)
        drawlist.copy_region(ctx.canvas, 0, by, buf, 0, by, 320, bh)
        buf[by * 320:(by + bh) * 320] = ctx.canvas[by * 320:(by + bh) * 320]


class Context:
    """One NPC encounter: the game, the screen it draws on, and the text
    area's state (TextDisplayer_rpg for screen area 9)."""

    def __init__(self, game):
        self.game = game
        self.canvas = bytearray(64000)
        import drawlist
        drawlist.attach(self.canvas)           # (what's drawn in it, for the enhanced graphics)
        self.view = NpcView(self)
        self.scene_picture = None              # (the key of the encounter's redrawn picture)
        self.font = None
        if game.data_dir:
            data = read_game_file(game.data_dir, "FONT6.FNT")
            if data:
                self.font = H.Font.parse(bytes(data), "FONT6")
                self.font.em = NPC_TEXT_EM         # (our addition: a little bigger in the enhanced look)
        self.scene = None
        self.sub = -1                          # _npcSequenceSub
        # text area 9
        self.column = self.line = self.line_count = 0
        self.colour1, self.colour2 = H.WHITE, H.FILL
        self.allow_page_break = True
        self.print_flag = False
        self.cur = ""
        self.transcript: list[str] = []        # (what was shown, for tests)
        self.buttons: list = []                # (label, rect) of the buttons showing

    # -- drawing ----------------------------------------------------------------------
    def changed(self):
        self.view.version += 1

    def fill(self, x1, y1, x2, y2, colour):
        bx, by, bw, bh = BOX
        rec = drawlist.recorder(self.canvas)
        if rec is not None and colour == H.FILL and bx < x1 and x2 < bx + bw - 1 and by < y1 and y2 < by + bh - 1:
            # (the box's own colour: that piece of its picture, if it's redrawn - ui/layout/npc_box)
            w, h = x2 - x1 + 1, y2 - y1 + 1
            rec.image(((NPC_BOX_KEY, (x1 - bx, y1 - by, w, h), (bw, bh)),), w, h, bytes([colour]) * (w * h),
                      x1, y1, alpha=True)
            row = bytes([colour]) * w
            for y in range(y1, y2 + 1):
                self.canvas[y * 320 + x1:y * 320 + x2 + 1] = row
            return
        H._fill(self.canvas, x1, y1, x2, y2, colour)

    def _w(self, text: str) -> float:
        """How wide text comes out (the original's fixed widths, or - in the
        enhanced graphics with a TrueType font - that font's, so a line holds
        what fits in it; our addition)."""
        import math
        return math.ceil(H.text_width(self.font, text)) if self.font is not None else len(text) * CHAR_W

    def _back_from(self, x, y, s):
        """(our addition) Where a piece of a line's background clearing starts:
        not over the original-font letters of the piece before it on the line
        (with a narrower TrueType font, pieces overlap at the original's widths)."""
        ends = self.__dict__.setdefault("_line_ends", {})
        start = max(x, ends.get(y, x)) if ends.get(y, 0) > x else x
        ends[y] = x + len(s) * self.font.width
        return start

    def text(self, s, x, y, colour, back=None, room=None):
        if self.font is not None and s and room is not None and len(s) * self.font.width > room:
            # (more letters than the original's font fits - the TrueType font's narrower: the
            # line's drawn whole, its original-font pixels cut at the box's edge)
            f = self.font
            if back == H.FILL and drawlist.recorder(self.canvas) is not None:
                bx0 = self._back_from(x, y, s)
                if bx0 < x + room:
                    self.fill(bx0, y, x + room - 1, y + f.height - 1, back)
                back = None
            rec = drawlist.recorder(self.canvas)
            if rec is not None:
                cut = (x, y, x + (room // f.width) * f.width, y + f.height)   # (where the original's letters stop)
                rec.text(f, s, x, y, colour, back)
                op = rec.ops[-1] if rec.ops else None     # (this piece - or the line it joined)
                if op is not None and op[0] == "text":
                    op = tuple(op) + (None,) * (13 - len(op))
                    parts = list(op[12]) if op[12] else [(op[2], op[3], op[11])]
                    # (each piece cut where its own original-font letters stop; the line: all of them)
                    parts = [(t, px, pc if pc is not None else (px, y, px + len(t) * f.width, y + f.height))
                             for t, px, pc in parts[:-1]] + [(parts[-1][0], parts[-1][1], cut)]
                    clips = [pc for _t, _px, pc in parts]
                    # (the redrawn line: cut only at the box's edge; the pieces, for replay(), as drawn)
                    whole = (min(c[0] for c in clips), min(c[1] for c in clips), x + room,
                             max(c[3] for c in clips))
                    rec.ops[-1] = op[:11] + (whole, parts)
                saved, rec.target = rec.target, None
            try:
                f.draw(self.canvas, s, x, y, colour, back, max_width=room)
            finally:
                if rec is not None:
                    rec.target = saved
            return
        if self.font is not None and s:
            if back == H.FILL and drawlist.recorder(self.canvas) is not None:
                # (on the box's own colour: that piece of the box behind it, then the letters)
                f = self.font
                bx0 = self._back_from(x, y, s)
                if bx0 <= x + len(s) * f.width - 1:
                    self.fill(bx0, y, x + len(s) * f.width - 1, y + f.height - 1, back)
                back = None
            self.font.draw(self.canvas, s, x, y, colour, back)

    def box(self, x, y, w, h):
        # (the conversation's own box can be redrawn: ui/layout/npc_box, our addition)
        # (and its buttons the stone of the other buttons)
        H.draw_box(self.canvas, x, y, w, h, key=NPC_BOX_KEY if (x, y, w, h) == BOX else "stone")

    def dialogue_box(self):
        """gui_drawDialogueBox."""
        self.box(*BOX)
        self.clear_field()
        self.changed()

    def clear_field(self):
        """clearCurDim."""
        x, y, w, h = FIELD
        self.fill(x, y, x + w - 1, y + h - 1, self.colour2)
        self.line_count = self.column = self.line = 0

    # -- the text displayer -------------------------------------------------------------
    def display(self, s: str):
        """displayText (a generator: it waits at full pages)."""
        self.transcript.append(s)
        self.cur = ""
        i = 0
        while i < len(s):
            c = s[i]
            i += 1
            o = ord(c)
            if o == 1:
                yield from self._print_line()
                yield from self.page_break()
            elif o in (2, 6):
                yield from self._print_line()
                if i < len(s):
                    if o == 2:
                        self.colour2 = ord(s[i])
                    else:
                        self.colour1 = ord(s[i])
                    i += 1
            elif o == 9:
                yield from self._print_line()
                per_line = FIELD[2] // CHAR_W
                dv = ((self.column // CHAR_W + 8) & 0xFFF8) - 1
                self.column = CHAR_W * (0 if dv >= per_line else dv)
            elif o == 13:
                yield from self._print_line()
                self.line_count += 1
                self.column = 0
                self.line += 1
            elif o in (12, 19, 24, 25, 27, 29):
                pass
            else:
                self.cur += c
                if self.column + self._w(self.cur) > FIELD[2]:
                    yield from self._print_line()
        if self.cur:
            yield from self._print_line()
        self.changed()

    def _print_line(self):
        """printLine: wraps at the last space that fits; a new page (MORE)
        when the area is full, else the text scrolls."""
        fx, fy, fw, fh = FIELD
        lines = fh // LINE_H
        while self.line >= lines:
            if lines <= self.line_count and self.allow_page_break:
                self.line_count = 0
                yield from self.page_break()
            h1 = (fh // LINE_H - 1) * LINE_H
            h2 = fh - LINE_H
            if h2:
                import drawlist
                drawlist.copy_region(self.canvas, fx, fy + LINE_H, self.canvas, fx, fy, fw, h2)
                rows = [bytes(self.canvas[(fy + LINE_H + r) * 320 + fx:(fy + LINE_H + r) * 320 + fx + fw])
                        for r in range(h2)]
                for r, row in enumerate(rows):
                    self.canvas[(fy + r) * 320 + fx:(fy + r) * 320 + fx + fw] = row
            self.fill(fx, fy + h1, fx + fw - 1, fy + fh - 1, self.colour2)
            if self.line:
                self.line -= 1
        x1 = fx + self.column
        y = fy + LINE_H * self.line
        s = self.cur
        n = len(s)
        lw = self._w(s)
        if lw + self.column >= fw:
            w = fw
            if lines - 1 <= self.line_count and self.allow_page_break:
                w -= WAIT_RESERVE                # leave room for MORE
            w -= self.column
            last = 0
            pos = n - 1
            while pos > 0:
                lw = self._w(s[:pos])
                if not last and lw <= w:
                    last = pos
                if last and s[pos] == " ":
                    n = pos
                    self.print_flag = False
                    break
                pos -= 1
            if not pos:
                if self.column and not self.print_flag:
                    n = lw = 0
                    self.print_flag = True
                else:
                    n = last
                    lw = self._w(s[:n])
        self.text(s[:n], x1, y, self.colour1, self.colour2, room=fx + fw - x1)
        self.column += lw
        rest = s[n:]
        if rest[:1] == " ":
            rest = rest[1:]
        if rest[:1] == " ":
            rest = rest[1:]
        self.cur = rest
        if not rest and self.column <= fw:
            return
        self.column = 0
        self.line += 1
        self.line_count += 1
        yield from self._print_line()

    def page_break(self):
        """textPageBreak: MORE, then a clean area."""
        yield from self._wait_button(S_MORE)

    def _wait_button(self, label):
        """displayWaitButton / textPageBreak: wait for MORE to be clicked
        (or space / enter)."""
        x, y, w = WAIT_BUTTON
        self.box(x, y, w, BUTTON_H)
        self.text(label, x + (w >> 1) - len(label) * CHAR_W // 2, y + BUTTON_TEXT_Y, H.WHITE)
        self.changed()
        self.buttons = [(label, (x, y, w, BUTTON_H))]
        while True:
            ev = yield self.view
            if ev.kind == "click" and x <= ev.x <= x + w and y <= ev.y <= y + BUTTON_H:
                break
            if ev.kind == "key" and ev.key in (" ", "enter"):
                break
        self.buttons = []
        self.fill(x, y, x + w - 1, y + BUTTON_H - 1, H.FILL)
        self.clear_field()
        self.changed()

    # -- the original's dialogue calls ---------------------------------------------------
    def print_text(self, text: str, wait: bool = True, label: str = S_MORE):
        """printDialogueText: the text, then (usually) a button - MORE, or
        (trilogy build) another label, e.g. EOB2's "OK"."""
        yield from self.display(text)
        if wait:
            yield from self._wait_button(label)

    # -- (our addition) Sega CD scenes in place of the text (segacut.py): the scene numbered as the text --
    def sega_active(self, number=None) -> bool:
        """Does the disc's scene take the place of text `number` just now? (Movies: Sega CD; Enhanced Sega CD
        unless that text has a redrawn picture, hires/<game>/screens/<number>-<name>, to show with the disc's voice.)"""
        import segacut
        if not segacut.on():
            return False
        return not (number and segacut.prefers_enhanced() and segacut.numbered_picture(number))

    def pick_picture(self, number) -> bool:
        """(our addition) The redrawn picture for text `number` - hires/<game>/screens/<number>-<name>.* - in the
        view in place of the encounter's, if there is one (True). With Enhanced Sega CD the scene's voice plays too."""
        import segacut
        if not number or number < 1 or (segacut.on() and not segacut.prefers_enhanced()):
            return False
        key = segacut.numbered_picture(number)
        if key is None:
            return False
        if self.scene is not None:
            self.scene_picture = key
            self.changed()
        if segacut.on():
            segacut.play_voice(number)
        return True

    def sega_scene(self, number) -> bool:
        """Play the scene for text `number` if there is one (True), else False (the text then). Its last picture
        stays in the view for the buttons."""
        import segacut
        if number is None or number < 1 or not self.sega_active(number) or not segacut.has_scene(number):
            return False
        segacut.play_scene(self.game, number)
        self.hold_frame(segacut.last_frame())
        self.changed()
        return True

    def hold_frame(self, frame) -> None:
        """(our addition) A scene's last picture over the view (in place of the encounter's sprite)."""
        if frame is None or self.scene is None:
            return
        import segacut
        key = segacut.frame_key(frame)
        if key is not None:                    # (the enhanced view: the picture itself)
            self.scene_picture = key
            return
        import pygame                          # (else: in the page's colours)
        full = pygame.Surface(frame.get_size(), 0, 24)
        full.blit(frame, (0, 0))
        small = pygame.transform.smoothscale(full, (SCENE[2], SCENE[3]))
        data = pygame.image.tostring(small, "RGB")
        palette, cache, page = self.scene.palette, {}, self.scene.pages[0]
        for i in range(SCENE[2] * SCENE[3]):
            rgb = data[i * 3:i * 3 + 3]
            idx = cache.get(rgb)
            if idx is None:
                r, g, b = rgb
                idx = cache[rgb] = min(range(len(palette)), key=lambda k: (palette[k][0] - r) ** 2 + (palette[k][1] - g) ** 2 + (palette[k][2] - b) ** 2)
            page[(i // SCENE[2]) * 320 + i % SCENE[2]] = idx
        self.scene_picture = None

    def txt(self, number: int, wait: bool = True, label: str = S_MORE, nb: bool = False):
        """printDialogueText (nb: TXTNB, which on the Sega CD has no button)."""
        self.pick_picture(number)
        while self.sega_active(number) and number >= 1 and self.sega_scene(number):
            if nb or not wait:
                return
            self.dialogue_box()
            if (yield from self.run_dialogue(-1, [label, S_REPEAT])) != 2:
                return
        yield from self.print_text(text_dat(self.game, number), wait, label)

    def run_dialogue(self, number, labels, loop_button: int = -1, repeat: bool = False):
        """runDialogue: the text (a TEXT.DAT number, or -1 for none), the
        buttons below it; returns the button chosen, from 1. (Sega CD: the scene for the text,
        and with `repeat` a last button that plays it again.)"""
        if number != -1:
            self.pick_picture(number)
        if number != -1 and self.sega_active(number) and number >= 1:
            labels = [s for s in labels if s]
            if repeat:
                labels = labels + [S_REPEAT]
            while self.sega_scene(number):
                self.dialogue_box()
                res = yield from self.run_dialogue(-1, labels)
                if not (repeat and res == len(labels)):
                    return res
        while True:
            if number != -1:
                yield from self.display(text_dat(self.game, number))
            names = []
            for s in labels:
                if not s:
                    break
                names.append(s)
            first = 2 if len(names) > 2 else 0
            y0 = (self.line_count + 1) * LINE_H + FIELD[1] + 4
            rects = [(BUTTON_X[first + i], y0 + BUTTON_Y[first + i], BUTTON_W, BUTTON_H)
                     for i in range(len(names))]
            highlight = 0
            self.buttons = list(zip(names, rects))
            self._draw_buttons(names, rects, highlight)
            res = 0
            while not res:
                ev = yield self.view
                hit = next((i for i, (bx, by, bw, bh) in enumerate(rects)
                            if bx <= ev.x <= bx + bw and by <= ev.y <= by + bh), None) \
                    if ev.kind in ("move", "click") else None
                old = highlight
                if hit is not None:
                    highlight = hit
                    if ev.kind == "click":
                        res = hit + 1
                elif ev.kind == "key":
                    if ev.key in (" ", "enter"):
                        res = highlight + 1
                    elif ev.key in ("left", "down") and highlight > 0:
                        highlight -= 1
                    elif ev.key in ("right", "up") and highlight < len(names) - 1:
                        highlight += 1
                if highlight != old:
                    self._draw_buttons(names, rects, highlight)
            self.buttons = []
            if res != loop_button:
                break
        self.dialogue_box()
        return res

    def _draw_buttons(self, names, rects, highlight):
        for i, (name, (x, y, w, h)) in enumerate(zip(names, rects)):
            self.box(x, y, w, h)
            self.text(name, x + (w >> 1) - len(name) * CHAR_W // 2, y + BUTTON_TEXT_Y,
                      LABEL_HIGHLIGHT if i == highlight else LABEL_NORMAL)
        self.changed()

    def dlg2(self, number, strings, repeat: bool = False):
        return (yield from self.run_dialogue(number, NPC_STRINGS[strings][:2], repeat=repeat)) - 1

    def dlg3(self, number, strings, repeat: bool = False):
        return (yield from self.run_dialogue(number, NPC_STRINGS[strings][:3], repeat=repeat)) - 1

    def dlg2a3(self, cond, number, strings2, strings3):
        if cond:
            return 2 if (yield from self.dlg2(number, strings2)) else 0
        return (yield from self.dlg3(number, strings3))

    # -- the scene ------------------------------------------------------------------------
    def setup_scene(self):
        """npcSequence: the view as it is now (page 6), OUTTAKE.CPS (page 3)."""
        g = self.game
        if not getattr(g, "load_graphics", False) or g.gfx is None:
            return
        import sequences
        seq = sequences.view_screen(g)
        seq.copy(0, 0, 0, 0, 176, 120, 0, 6)
        seq.load_bitmap("OUTTAKE.CPS", 3)
        self.scene = seq

    def draw_scene(self, index: int):
        """drawNpcScene."""
        if self.scene is None:
            return
        from games import current
        if current().rules.npcs_v2:            # (trilogy build) EOB2's shape chains
            import npc_eob2
            npc_eob2.draw_scene(self, index)
            return
        self.scene.copy(0, 0, 0, 0, 176, 120, 6, 0)
        self.scene_picture = scene_picture(index, self.sub)
        if index == 0:
            self._shape(2, 88, 104)
        elif index == 1:
            if self.sub == -1:
                self._shape(0, 88, 104)
            else:
                self._shape(0, 60, 104)
                self._shape(5, 116, 104)
        elif index == 2:
            if not 0 <= self.sub < len(NPC_SUB_SHP_INDEX1):
                self._shape(3, 88, 104)
                self._shape(3, 88, 104)
            else:
                self._shape(3, 60, 104)
                self._shape(NPC_SUB_SHP_INDEX1[self.sub], 116, 104)
                self._shape(NPC_SUB_SHP_INDEX2[self.sub], 116, NPC_SUB_SHP_Y[self.sub])
        elif index == 3:
            self._shape(7, 88, 104)
        elif index == 4:
            self._shape(6, 88, 104)
        elif index == 5:
            self._shape(18, 88, 88)
        elif index == 6:
            self._shape(17, 88, 104)
        elif index == 7:
            self._shape(4, 88, 104)
        self.changed()

    def _shape(self, n, x, y):
        """encodeDrawNpcSeqShape: centred on x, standing on y."""
        from games import T
        x8, sy, w8, h = T.NPC_SHP_DATA[n * 4:n * 4 + 4]
        shp = self.scene.shape(x8, sy, w8, h, page=2)
        self.scene.draw(0, shp, x - (w8 << 2), y - h, clip=SCENE)


# --- What the conversations do to the game --------------------------------------------------

def _names():
    from games import T
    return T.NPC_NAMES


def check_flags(game, f: int) -> bool:
    return (game.flags[17] & f) == f


def set_flags(game, f: int) -> None:
    game.flags[17] |= f


def _drop_pos(game) -> int:
    from games import T
    import rules
    return T.DROP_POS_INDEX[(game.player.facing << 2) + rules.roll_dice(game.rng, 1, 2, -1)]


def _party_block(game) -> int:
    return game.player.y * 32 + game.player.x


def create_item_on_current_block(game, template: int) -> int:
    """createItemOnCurrentBlock."""
    if game.items is None:
        return 0
    item = game.items.duplicate(template)
    if item:
        game.items.place(item, _party_block(game), _drop_pos(game))
    return item


def _inventory_slot(game, ci, type_, value) -> int:
    """checkInventoryForItem."""
    items = game.items.items
    for i, it in enumerate(game.party[ci].inventory):
        if not 0 < it < len(items):
            continue
        if items[it].type != type_ and type_ != -1:
            continue
        if items[it].value == value or value == -1:
            return i
    return -1


def delete_party_items(game, type_: int, value: int) -> bool:
    """deletePartyItems: every such item the party carries (or holds) is gone."""
    if game.items is None:
        return False
    found = False
    for ci, c in enumerate(game.party[:6]):
        if not c.present:
            continue
        while True:
            slot = _inventory_slot(game, ci, type_, value)
            if slot < 0:
                break
            game.items.free(c.inventory[slot])
            c.inventory[slot] = 0
            found = True
    held = game.hand
    if held > 0:
        it = game.items.items[held]
        if (type_ == -1 or type_ == it.type) and (value == -1 or value == it.value):
            game.items.free(held)
            game.set_hand(0, announce=False)
            found = True
    if found:
        game.items.changes += 1
    return found


def strip_party_items(game, type_: int, value: int, mode: int, n: int, taken: list | None = None) -> int:
    """stripPartyItems: up to n items of that type taken from the living
    characters (the quiver, slot 16, excepted), their value <= (mode -1), ==
    (0) or >= (1) the value given; each taken item is gone. Returns how many."""
    if game.items is None:
        return 0
    from party import SLOT_QUIVER
    items = game.items.items
    left = n
    run = True
    while run and left:
        run = False
        for c in game.party[:6]:
            if not left:
                break
            if not c.present:
                continue
            for i in range(27):
                if not left:
                    break
                item = c.inventory[i]
                if i == SLOT_QUIVER or not 0 < item < len(items):
                    continue
                it = items[item]
                v = it.value
                if it.type == type_ and ((mode == -1 and v <= value) or (mode == 0 and v == value)
                                         or (mode == 1 and v >= value)):
                    if taken is not None:         # (our addition: the names, for the log)
                        taken.append(game.item_name(item))
                    c.inventory[i] = 0
                    game.items.free(item)
                    left -= 1
                    run = True
    return n - left


def remove_character_from_party(game, ci: int) -> None:
    """removeCharacterFromParty: everything the character carries falls
    to the floor. (our addition: then they go back to the dwarven cleric,
    to be asked back later - see others_select.)"""
    from party import SLOT_QUIVER
    c = game.party[ci]
    old_flags = c.flags
    c.flags = 0
    items = game.items
    if items is not None:
        block = _party_block(game) & 0x3FF
        for i in range(27):
            if i == SLOT_QUIVER or not c.inventory[i]:
                continue
            items.place(c.inventory[i], block, _drop_pos(game))
            c.inventory[i] = 0
        while c.inventory[SLOT_QUIVER]:
            item, c.inventory[SLOT_QUIVER] = items.ring_take(c.inventory[SLOT_QUIVER], 0)
            if not item:
                break
            items.place(item, block, _drop_pos(game))
        items.changes += 1
    c.inventory[SLOT_QUIVER] = 0
    import copy
    gone = copy.deepcopy(c)
    gone.flags = old_flags | 1
    send_to_cleric(game, gone)


def drop_character(game, ci: int) -> None:
    """dropCharacter (the camp's Drop Character): out of the party, and the
    places closed up."""
    if not game.party[ci].present:
        return
    remove_character_from_party(game, ci)
    if ci < 5:
        other = 5 if game.party[5].present else 4
        game.party[ci], game.party[other] = game.party[other], game.party[ci]


def init_npc(game, npc: int) -> int:
    """initNpc: the preset character takes the first free place."""
    from party import Character
    from games import T
    slot = next((i for i in range(6) if not game.party[i].flags & 1), 0)
    (st, st_ext, it, wi, dx, co, ch, hp, hp_max, ac, race_sex, cls, align, portrait, food, level,
     exp, mage_flags, inv) = T.NPC_PRESETS[npc]
    c = Character(id=0, flags=1, name=T.NPC_NAMES[npc],
                  strength=st, strength_max=st, strength_ext=st_ext, strength_ext_max=st_ext,
                  intelligence=it, intelligence_max=it, wisdom=wi, wisdom_max=wi,
                  dexterity=dx, dexterity_max=dx, constitution=co, constitution_max=co,
                  charisma=ch, charisma_max=ch, hp=hp, hp_max=hp_max, armor_class=ac,
                  race_sex=race_sex, cls=cls, alignment=align, portrait=portrait, food=food,
                  levels=list(level), experience=list(exp), mage_spells_known=mage_flags)
    if game.items is not None:
        for s, template in inv.items():
            c.inventory[s] = game.items.duplicate(template)
        game.items.changes += 1
    while len(game.party) < 6:
        from party import Character as C
        game.party.append(C(id=len(game.party)))
    game.party[slot] = c
    if game.items is not None:
        import inventory
        inventory.recalc_armor_class(game, slot)
    return slot


# --- (our addition) The others at the cleric's ------------------------------------------------
# Anyone dropped from the party, and the NPCs who were asked to join but
# didn't (the raised dead, Taghor, Dohrum, Keirgar), wait with the dwarven cleric;
# his menu gets an "Others" button to ask them back. game.reserve holds
# them: a Character as they left (their things stayed on the floor), or an
# NPC number for one who never joined (they come with their preset gear).

S_OTHERS = "Others"
S_OTHERS_PROMPT = "Who should rejoin the party?"
S_NEXT = "Next"
OTHERS_PAGE = 10                           # names a page (with Next and Cancel: 12 buttons)


def reserve_of(game) -> list:
    r = getattr(game, "reserve", None)
    if r is None:
        r = game.reserve = []
    return r


def send_to_cleric(game, who) -> None:
    """A Character (dropped) or an NPC number (never joined) waits with the cleric."""
    reserve_of(game).append(who)


def reserve_name(who) -> str:
    from games import T
    return T.NPC_NAMES[who] if isinstance(who, int) else who.name


def rejoin(game, who) -> int:
    """Someone from the cleric's takes the first free place."""
    if isinstance(who, int):
        return init_npc(game, who)
    from party import Character
    while len(game.party) < 6:
        game.party.append(Character(id=len(game.party)))
    slot = next((i for i in range(6) if not game.party[i].flags & 1), 0)
    who.flags |= 1
    game.party[slot] = who
    if game.items is not None:
        import inventory
        inventory.recalc_armor_class(game, slot)
    return slot


def heal_party(game) -> None:
    """healParty (the dwarven cleric)."""
    import rules
    cnt = rules.roll_dice(game.rng, 1, 3, 2)
    for ci, c in enumerate(game.party[:6]):
        if not cnt:
            break
        if not rules.test_character(c, 3):
            continue
        c.flags &= ~FLAG_PARALYZED
        rules.neutralize_poison(game, ci)
        if c.hp >= c.hp_max:
            continue
        cnt -= 1
        c.hp = min(c.hp_max, c.hp + rules.roll_dice(game.rng, 1, 8, 9))


def resurrection_candidates(game) -> list[tuple[str, int]]:
    """countResurrectionCandidates: the dead of the party, then remains
    carried (or held), as (name, id): id >= 0 a party place, < 0 an NPC."""
    out = []
    for ci, c in enumerate(game.party[:6]):
        if c.present and c.hp == -10:
            out.append((c.name, ci))
    if game.items is None:
        return out

    from games import current
    v2 = current().rules.npcs_v2

    def bones(item):
        it = game.items.items[item]
        if v2:                                 # EOB2: remains are item type 33 - (our fix) of one of the NPCs
            return it.type == TYPE_BONES and 1 <= it.value <= len(_names())
        return (game.items.types[it.type].extra & 0x7F) == ITEM_KIND_BONES

    for c in game.party[:6]:
        if not c.present:
            continue
        for item in c.inventory:
            if item and bones(item):
                value = game.items.items[item].value
                out.append((_names()[value - 1], -value))
    if game.hand > 0 and bones(game.hand):
        value = game.items.items[game.hand].value
        out.append((_names()[value - 1], -value))
    return out


# --- The conversations ----------------------------------------------------------------------------

def prepare_for_new_party_member(ctx, type_: int, value: int):
    """prepareForNewPartyMember: a sixth place, or someone to drop."""
    g = ctx.game
    if sum(1 for c in g.party[:6] if c.flags & 1) < 6:
        delete_party_items(g, type_, value)
    else:
        ctx.dialogue_box()
        yield from ctx.print_text(S_NPC_MAX, wait=False)
        r = (yield from ctx.run_dialogue(-1, [c.name for c in g.party[:6]] + [S_CANCEL])) - 1
        if r == 6:
            return False
        delete_party_items(g, type_, value)
        remove_character_from_party(g, r)
    return True


def npc_join_dialogue(ctx, npc, query, confirm, deny, plain: bool = False):
    """npcJoinDialogue: "Will you allow him to join you?" yes / no. (Sega CD: a Repeat button too, and with
    `plain` - the JOIN macro - no scenes for the answers.)"""
    ctx.dialogue_box()
    if plain and ctx.sega_active(query):
        confirm = deny = -1
    r = (yield from ctx.run_dialogue(query, S_YES_NO, repeat=True)) - 1
    joined = False
    if r == 0:
        if confirm == -1:
            yield from ctx.print_text(S_NPC_JOIN.format(_names()[npc]))
        else:
            yield from ctx.txt(confirm)
        if (yield from prepare_for_new_party_member(ctx, TYPE_BONES, npc + 1)):
            init_npc(ctx.game, npc)
            joined = True
    elif r == 1 and deny != -1:
        yield from ctx.txt(deny)
    if not joined:
        send_to_cleric(ctx.game, npc)          # (our addition) declined, or no room made
    return r ^ 1


def others_select(ctx):
    """(our addition) The cleric's Others: the names of those waiting with
    him, a page at a time; the one chosen rejoins (with someone dropped
    first if the party is full - who then waits here in turn)."""
    g = ctx.game
    page = 0
    while True:
        reserve = reserve_of(g)
        if not reserve:
            return 0
        names = [reserve_name(w) for w in reserve]
        paged = len(names) > OTHERS_PAGE + 1
        if paged:
            page %= (len(names) + OTHERS_PAGE - 1) // OTHERS_PAGE
            shown = list(range(page * OTHERS_PAGE, min(len(names), (page + 1) * OTHERS_PAGE)))
        else:
            shown = list(range(len(names)))
        labels = [names[i] for i in shown] + ([S_NEXT] if paged else []) + [S_CANCEL]
        ctx.dialogue_box()
        yield from ctx.print_text(S_OTHERS_PROMPT, wait=False)
        r = (yield from ctx.run_dialogue(-1, labels)) - 1
        if r >= len(shown):
            if paged and r == len(shown):
                page += 1
                continue
            return 0
        who = reserve[shown[r]]
        drop = -1
        if sum(1 for c in g.party[:6] if c.flags & 1) >= 6:
            ctx.dialogue_box()
            yield from ctx.print_text(S_NPC_MAX, wait=False)
            drop = (yield from ctx.run_dialogue(-1, [c.name for c in g.party[:6]] + [S_CANCEL])) - 1
            if drop == 6:
                continue
        reserve.remove(who)
        if drop >= 0:
            remove_character_from_party(g, drop)
        rejoin(g, who)
        ctx.dialogue_box()
        yield from ctx.print_text(S_NPC_JOIN.format(reserve_name(who)))
        return 1


def _others_or_leave(ctx, number):
    """(our addition) The cleric's text, then Others / Leave."""
    yield from ctx.txt(number, wait=False)
    if (yield from ctx.run_dialogue(-1, (S_OTHERS, NPC_STRINGS[5][1]))) == 1:
        yield from others_select(ctx)


def resurrection_select(ctx):
    """resurrectionSelectDialogue."""
    g = ctx.game
    ctx.dialogue_box()
    yield from ctx.print_text(NPC_STRINGS[0][1], wait=False)
    cands = resurrection_candidates(g)[:9]
    r = cands[(yield from ctx.run_dialogue(-1, [n for n, _ in cands])) - 1][1]
    if r < 0:
        r = -r
        delete_party_items(g, TYPE_BONES, r)
        ctx.sub = r - 1
        ctx.draw_scene(2)
        yield from npc_join_dialogue(ctx, ctx.sub, 32 + (ctx.sub << 1), -1, 33 + (ctx.sub << 1))
    else:
        g.party[r].hp = g.party[r].hp_max
    return 1


def _story(game, event: str) -> None:
    """(our addition) Something for the journal that no flag records."""
    journal = getattr(game, "journal", None)
    if journal is not None:
        journal.note(event)


MET_EVENTS = {0: "taghor_met", 1: "armun_met", 2: "cleric_met"}     # (our addition) the journal


def run_npc_dialogue(ctx, index: int):
    """runNpcDialogue: the eight conversations."""
    g = ctx.game
    r = 0
    if index == 0:                                         # Taghor
        r = 1
        while r == 1:
            ctx.dialogue_box()
            r = yield from ctx.dlg2a3(check_flags(g, F_TAGHOR_TALKED), 8, 2, 1)
            if r == 1:
                yield from ctx.txt(1, nb=True)
                set_flags(g, F_TAGHOR_TALKED)
            elif r == 0:
                yield from npc_join_dialogue(ctx, 6, 12, 23, 2)
                set_flags(g, F_TAGHOR_JOINED)

    elif index == 1:                                       # Armun
        if not check_flags(g, F_ARMUN_HELPED):
            if check_flags(g, F_ARMUN_ASKED):
                a = 13
            else:
                set_flags(g, F_ARMUN_ASKED)
                r = yield from ctx.dlg2(3, 3, True)
                a = 4
            if not r:
                r = yield from ctx.dlg2(a, 4, True)
            if not r:
                for _ in range(6):
                    create_item_on_current_block(g, 55)
                create_item_on_current_block(g, 62)
                set_flags(g, F_ARMUN_HELPED)
                yield from ctx.txt(6)
                yield from npc_join_dialogue(ctx, 7, 7, 29, 30, True)
            else:
                yield from ctx.txt(5, nb=True)
            r = 1
        if not check_flags(g, F_PRINCE_RETURNED):
            if any(c.present and c.portrait == -9 for c in g.party[:6]):
                ctx.scene_picture = PRINCE_RETURNED_PICTURE     # (the redrawn picture, if there is one)
                ctx.changed()
                yield from ctx.txt(25)
                if not ctx.sega_active(26):
                    yield from ctx.txt(26)
                set_flags(g, F_PRINCE_RETURNED)
                r = 1
        if not check_flags(g, F_KING_AWAKE):
            if delete_party_items(g, 6, -1):
                ctx.sub = 0
                if not ctx.sega_active(28):
                    ctx.draw_scene(index)
                yield from ctx.txt(28)
                create_item_on_current_block(g, 32)
                set_flags(g, F_KING_AWAKE)
                r = 1
        if not r:
            if not ctx.sega_scene(44):
                yield from ctx.print_text(NPC_STRINGS[0][0])

    elif index == 2:                                       # the dwarven cleric
        others = bool(reserve_of(g))                       # (our addition) someone waits here
        if others and not check_flags(g, F_ARMUN_HELPED):
            yield from _others_or_leave(ctx, 24)
        elif others and check_flags(g, F_CLERIC_USED):
            yield from _others_or_leave(ctx, 11)
        elif others:
            labels = list(NPC_STRINGS[6][:2] if resurrection_candidates(g) else NPC_STRINGS[5][:1])
            labels += [S_OTHERS, NPC_STRINGS[5][1]]
            choice = labels[(yield from ctx.run_dialogue(9, labels)) - 1]
            if choice == NPC_STRINGS[5][0]:
                heal_party(g)
                set_flags(g, F_CLERIC_USED)
            elif choice == NPC_STRINGS[6][1]:
                yield from resurrection_select(ctx)
                set_flags(g, F_CLERIC_USED)
            elif choice == S_OTHERS:
                yield from others_select(ctx)
        elif check_flags(g, F_ARMUN_HELPED):
            if check_flags(g, F_CLERIC_USED):
                yield from ctx.txt(11, nb=True)
            else:
                r = yield from ctx.dlg2a3(not resurrection_candidates(g), 9, 5, 6)
                if r < 2:
                    if r == 0:
                        heal_party(g)
                    else:
                        yield from resurrection_select(ctx)
                    set_flags(g, F_CLERIC_USED)
        else:
            yield from ctx.txt(24, nb=True)

    elif index == 3:                                       # the drow patrol
        if not (yield from ctx.dlg2(18, 7)):
            set_flags(g, F_DROW_ATTACKED)
            if g.monsters is not None:
                for m in g.monsters.monsters:
                    if m.mode == 8:
                        m.mode = 5
        elif delete_party_items(g, 49, -1):
            yield from ctx.txt(20)
            set_flags(g, F_DROW_BRIBED)
        else:
            yield from ctx.txt(19)

    elif index == 4:                                       # Shindia
        r = yield from ctx.dlg3(14, 8, True)
        if r == 0:
            set_flags(g, F_SHINDIA_KILLED)
        elif r == 1:
            yield from ctx.txt(15)
            _story(g, "potion_told")
        set_flags(g, F_SHINDIA_MET)

    elif index == 5:                                       # Xanathar
        if not (yield from ctx.dlg2(16, 9, True)):
            if not ctx.sega_active(17):
                yield from ctx.txt(17)
            items = g.items
            for c in g.party[:6]:
                for s in range(2):
                    item = c.inventory[s]
                    if item and items is not None and not 51 <= items.items[item].type <= 56:
                        c.inventory[s] = 0
                        items.place(item, _party_block(g), _drop_pos(g))
                        items.changes += 1
        set_flags(g, F_XANATHAR_MET)

    elif index == 6:                                       # the dark-robed figure
        yield from ctx.txt(21)
        set_flags(g, F_SPEECH_HEARD)

    elif index == 7:                                       # Prince Keirgar
        r = yield from ctx.dlg3(22, 10, True)
        if r < 2:
            if r == 0:
                _story(g, "prince_freed")
                yield from npc_join_dialogue(ctx, 8, 27, 44, 45, True)
            elif not ctx.sega_active(31):
                yield from ctx.txt(31)
            set_flags(g, F_KEIRGAR_MET)


def npc_sequence(ctx, index: int):
    """npcSequence: the scene, the box, the conversation."""
    from games import current
    ctx.sub = -1
    if index in MET_EVENTS and not current().rules.npcs_v2:     # (the journal: EOB1's, E11 for EOB2)
        _story(ctx.game, MET_EVENTS[index])
    ctx.setup_scene()
    ctx.draw_scene(index)
    ctx.box(*BOX)
    ctx.colour2 = H.FILL
    ctx.allow_page_break = True
    ctx.line_count = 0
    ctx.clear_field()
    ctx.changed()
    try:
        if current().rules.npcs_v2:            # (trilogy build) EOB2's conversations
            import npc_eob2
            yield from npc_eob2.run_npc_dialogue(ctx, index)
        else:
            yield from run_npc_dialogue(ctx, index)
    finally:
        drawlist.detach(ctx.canvas)
        import segacut
        segacut.end_voice(ctx.game)
    ctx.allow_page_break = False


class NpcDialog(Dialog):
    """An NPC encounter over the play screen (it sits in game.camp while
    the world waits). `then` is called when it's over."""

    def __init__(self, game, index: int, then=None):
        self.ctx = Context(game)
        self.index = index
        self.then = then
        super().__init__(npc_sequence(self.ctx, index))


def _over_view(ctx, body):
    """(our addition) A conversation over the view as it is: the box, then `body`."""
    ctx.box(*BOX)
    ctx.colour2 = H.FILL
    ctx.allow_page_break = True
    ctx.line_count = 0
    ctx.clear_field()
    ctx.changed()
    try:
        return (yield from body)
    finally:
        drawlist.detach(ctx.canvas)
        ctx.allow_page_break = False


class ReserveDialog(NpcDialog):
    """(our addition, trilogy build) EOB2's altar with its powers spent and
    someone waiting there: Others / Leave (npc_eob2.others_or_leave)."""

    def __init__(self, game, then=None):
        import npc_eob2
        self.ctx = Context(game)
        self.index = -1
        self.then = then
        Dialog.__init__(self, _over_view(self.ctx, npc_eob2.others_or_leave(self.ctx)))
