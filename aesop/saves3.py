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
aesop.saves3 - (our addition, as EOB1/2's) EOB3's quick save and autosave.

F5 saves to a slot of its own, F8 loads it again; arriving at another level saves to the
autosave slot. Both are ordinary EOB3 saves (SAVEGAME/ITEMS_90, LVLxx_90... and _91) outside
EOB3's own twelve, with their gambits and automap beside them, and count for the launcher's
Continue. EOB3's Restore Game list gets a QUICK and an AUTO choice left and right of CANCEL.

Saving is EOB3's save_game built-in, made only while the scripts sit in the dungeon's own loop
(never halfway through one: a key pressed then waits up to WAIT_FRAMES). Loading puts the
slot's files in place as the live game's and starts the program again in the mode EOB3 itself
uses after a film (MODE_CINE: straight into the dungeon from the live files), so it works
from anywhere - the dungeon, the camp, the title menu, a dead party.
"""
from __future__ import annotations

from aesop import savefiles

QUICK, AUTO = 90, 91
NAMES = {QUICK: "Quick Save", AUTO: "Autosave"}
AUTOSAVE = True
WAIT_FRAMES = 30                # (a second) how long F5 waits for a script to finish
MSG_SAVED = "Game saved (quick save)."
MSG_NONE = "There is no quick save yet (F5 saves)."
MSG_CANT = "You can't save right now."
MSG_FAILED = "The game couldn't be saved."
MSG_NOT_LOADED = "That save couldn't be loaded."
MSG_LOADED = {QUICK: "Quick save loaded.", AUTO: "Autosave loaded."}

# the Restore Game list's two choices: slot -> (text, its box on EOB3's screen)
LIST = (16, 10, 175, 119)
CHOICES = {QUICK: ("QUICK", (12, 108, 60, 117)), AUTO: ("AUTO", (116, 108, 164, 117))}
CANCEL = "CANCEL", (64, 108, 112, 117)          # (EOB3's own, between them)
LIST_WINDOW, OUR_WINDOW = 3, 99        # EOB3's text window for the list; one of our own
DIM, LIT = 21, 144              # (EOB3's own colours for its lines)


class LoadSave(Exception):
    """Start the program again in the slot whose files are now the live ones."""

    def __init__(self, slot: int) -> None:
        super().__init__(slot)
        self.slot = slot


class Saves3:
    def __init__(self, host) -> None:
        self.host = host
        self.level = None              # the level the party was last seen on
        self.auto_due = False
        self.quick_due = 0             # frames F5 still waits
        self.focus = None              # the list's choice picked out (QUICK / AUTO), or None
        self._drawn = None
        self._swallow = False
        self._have: list[int] = []
        self._theirs = ([], [])        # EOB3's lit line, dark meanwhile: its Runs, or its pixels
        self.note = None               # a line to log once the loaded game is up

    # ---- when ----
    def safe(self) -> bool:
        """The scripts in the dungeon's own loop, nothing of theirs or ours half done, somebody alive."""
        h = self.host
        if h._party() is None or h.gambits_page or h.gambit_queue or h.starting_spells or h.summon_gambits:
            return False
        from aesop import gambits3, party3
        return not gambits3.busy(h) and any(p.hp > 0 for p in party3.party(h.runtime))

    def restored(self) -> None:
        self.level, self.auto_due, self.quick_due = None, False, 0

    def tick(self) -> None:
        """Each frame: a new level noticed, a save that's due made, the list's choices shown."""
        h = self.host
        place = h._party()
        if place is not None and 1 <= place[0] <= 14:
            if self.level is not None and place[0] != self.level:
                self.auto_due = AUTOSAVE
            self.level = place[0]
        self._list_tick()
        if self.note is not None and place is not None and not h._in_menu():
            h._log(self.note)
            self.note = None
        if not (self.quick_due or self.auto_due):
            return
        if self.safe():
            if self.quick_due:
                self.quick_due = 0
                h._log(MSG_SAVED if self.save(QUICK) else MSG_FAILED)
            elif self.auto_due:
                self.auto_due = False
                if not self.save(AUTO):
                    print("[eob3] the autosave wasn't made")
        elif self.quick_due:
            self.quick_due -= 1
            if not self.quick_due:
                h._log(MSG_CANT)

    # ---- F5 / F8 ----
    def key(self, name: str) -> bool:
        """F5 / F8 (True: taken)."""
        h = self.host
        if name == "f5":
            if h._party() is None or h._pad_screen() not in ("dungeon", "inventory"):
                return True                                # (as EOB1/2: nothing in a menu)
            self.quick_due = WAIT_FRAMES
            return True
        if name == "f8":
            if self.has(QUICK):
                self.load(QUICK)
            elif h._party() is not None:
                h._log(MSG_NONE)
            return True
        return False

    def save(self, slot: int) -> bool:
        rt = self.host.runtime
        return bool(rt.rt_save_game([slot, self.host._party()[0]]))

    def has(self, slot: int) -> bool:
        d = self.host.save_dir
        return d is not None and savefiles.has_slot(d, slot)

    def load(self, slot: int) -> None:
        """The slot's files in place and the program started again (raises LoadSave); if they
        can't be put in place, a line and the game goes on as it was."""
        if not savefiles.slot_to_live(self.host.save_dir, slot):
            self.host._log(MSG_NOT_LOADED)
            return
        raise LoadSave(slot)

    # ---- the Restore Game list ----
    def list_up(self) -> bool:
        """EOB3's Restore Game list is up and listening (the Save Game list isn't it)."""
        from aesop import acts3
        rt = self.host.runtime
        if getattr(rt, "objects", None) is None or LIST not in rt.events.live_regions():
            return False
        want = acts3.msg(rt, "load directory entry selected")
        return any(r.client >= 0 and r.message == want for r in rt.events.nr)

    def choices(self) -> list[int]:
        return [s for s in CHOICES if self.has(s)]

    def buttons(self) -> list:
        """For the stone page (aesop.hires): the list's last line, [(words, its box, picked out: True,
        False, None as EOB3 has it)]."""
        if not self.list_up():
            return []
        ours = [CHOICES[s] + (s == self.focus,) for s in self.choices()]
        return ours + [CANCEL + (False if self.focus is not None else None,)]

    def _list_tick(self) -> None:
        if not self.list_up():
            self.focus = self._drawn = None
            return
        if self._drawn is None:
            self._have = self.choices()
        shown = (self.focus, tuple(self._have))
        if shown == self._drawn:
            return
        self._drawn = shown
        scr = self.host.runtime.screen
        t = scr.text.get(LIST_WINDOW)
        if t is None or t.font is None:
            return
        for s in self._have:
            text, box = CHOICES[s]
            scr.text_window(OUR_WINDOW, box)
            scr.text_style(OUR_WINDOW, t.font_num, 2)
            scr.text_color(OUR_WINDOW, LIT if s == self.focus else DIM)
            scr.text_xy(OUR_WINDOW, box[0], box[1] + 2)
            scr.print_text(OUR_WINDOW, text)
        scr.dirty = True

    def _at(self, at):
        if at is None:
            return None
        return next((s for s in self.choices() if CHOICES[s][1][0] <= at[0] <= CHOICES[s][1][2]
                     and CHOICES[s][1][1] <= at[1] <= CHOICES[s][1][3]), None)

    def _pick_out(self, slot) -> None:
        if slot is not None and self.focus is None:
            self._dim_theirs()
        elif slot is None and self.focus is not None:
            self._light_theirs()
        self.focus = slot

    def _dim_theirs(self) -> None:
        """EOB3's own lit line dark while one of ours is picked out."""
        scr = self.host.runtime.screen
        x0, y0, x1, y1 = LIST
        runs = [r for r in (scr.text_runs or []) if r.fg == LIT and r.win == LIST]
        dots = [p for y in range(y0 + 7, y1 + 1) for p in range(y * 320 + x0, y * 320 + x1 + 1)
                if scr.pixels[p] == LIT] if not runs else []
        for r in runs:
            r.fg = DIM
        for p in dots:
            scr.pixels[p] = DIM
        self._theirs = (runs, dots)

    def _light_theirs(self) -> None:
        scr = self.host.runtime.screen
        runs, dots = self._theirs
        for r in runs:
            r.fg = LIT
        for p in dots:
            if scr.pixels[p] == DIM:
                scr.pixels[p] = LIT
        self._theirs = ([], [])

    def mouse(self, kind: str, at, button: int = 1) -> bool:
        """The mouse on the list's two choices (True: EOB3 isn't told)."""
        if kind == "up" and self._swallow:
            self._swallow = False
            return True
        if not self.list_up():
            return False
        slot = self._at(at)
        if slot is None:
            if kind == "move":
                self._pick_out(None)
            return False
        self._pick_out(slot)
        if kind == "down" and button == 1:
            self._swallow = True
            self.load(slot)
        return True

    def step(self, way: str) -> bool:
        """The keys / the pad on the list: left QUICK, right AUTO, up / down back to EOB3's
        lines, "enter" loads the one picked out. True: taken."""
        if not self.list_up():
            return False
        have = self.choices()
        if way in ("left", "right") and have:
            self._pick_out(have[0] if way == "left" else have[-1])
            return True
        if way == "enter" and self.focus is not None:
            self.load(self.focus)
            return True
        if way in ("up", "down"):
            self._pick_out(None)
        return False
