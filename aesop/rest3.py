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
aesop.rest3 - (our addition, as EOB1/2's camp) "Rest Until Healed" in EOB3's camp, and its
Rest for spells only; and the line that opens the journal (aesop.journal3).

EOB3's own rest asks "Shall your healers aid the injured?" and "Do you wish to rest until all
wounds are healed?", and does whatever the answers say. Rest Until Healed is that rest with both
answered yes and the hours passing REST_FAST times as quickly; Rest is it with both answered no,
so it ends once the spells are learnt. EOB3's other questions (poison, starving) still ask;
monsters, a key or a click still end it; food goes and wounds heal as EOB3 has it.

The camp's menu is one of EOB3's "menu" objects, its lines in its statics: ours go in
(the arrays hold 16), and the scripts are told the line's old number when one is chosen.
"""
from __future__ import annotations

from aesop import acts3, journal3, party3

REST_FAST = 8                                    # (camp.REST_FAST)
TITLE, S_REST_HEALED = 0x7E01, "Rest Until Healed"      # (a string number EYE.RES doesn't have)
S_NO_SPELLS = "Nobody has spells to regain."
S_SPELLS_BACK = "All spells have been regained."
Q_HEAL, Q_KEEP_ON = 625, 626                     # EOB3's two questions
CAMP_MENU = 151                                  # (word) the camp's statics: its menu object
THEIRS, REST = 11, 604                           # its lines; "Rest"'s string number
AT, JOURNAL = 1, 5                               # where ours go: Rest Until Healed, the journal (after Scribe Scroll)
OURS = ((AT, TITLE), (JOURNAL, journal3.TITLE))
LINES = THEIRS + len(OURS)
SELECT, NCHOICES, CHOICE_Y, COLOUR, JUSTIFY, TITLES = 0, 5, 6, 38, 70, 102      # menu's statics
LINES_Y = (1, 10, 19, 27, 36, 45, 53, 62, 73, 82, 91, 99, 108)  # (EOB3's: 6, 15 ... 51, 69 ... 105)
SPELL_STAT = 409                                 # PC's: how many of each spell it studies (-1: none)


class Rest3:
    def __init__(self, host) -> None:
        self.host = host
        self.mode = None                         # "healed" / "spells" while a rest of ours is on
        self.chosen = None                       # the line picked, while the scripts do it
        self._accel = False
        self._owed = 0.0
        self._on = None

    def install(self) -> None:
        """Watch the running program (each program start has its own objects)."""
        rt = self.host.runtime
        ob = rt.objects
        if self._on is ob or not ob.has_class("camp"):
            return
        self._on = ob
        rt.extra_strings[TITLE] = S_REST_HEALED
        rt.extra_strings[journal3.TITLE] = journal3.S_JOURNAL
        for name, fn in (("show", self._show), ("register", self._show), ("camp accelerators", self._letters),
                         ("camp option selected", self._selected), ("rest", self._rest),
                         ("decision", self._decision), ("sleep", self._sleep)):
            ob.wrap(acts3.msg(rt, name), fn)       # (aesop.slides3 watches "show" too)

    # ---- the menu ----
    def _menu(self):
        """The camp's menu's statics (its own block), or None."""
        got = acts3._camp(self.host.runtime)
        if got is None:
            return None, None
        ob = self.host.runtime.objects
        m = party3._w(got[0], got[1] + CAMP_MENU)
        if m <= 0 or ob.class_of(m) != "menu":
            return None, None
        return m, memoryview(ob.statics(m))[ob.cls("menu").base:]

    def _add(self, S) -> bool:
        """Our line put in, if the scripts have (again) made the menu theirs."""
        if S[NCHOICES] != THEIRS or int.from_bytes(S[TITLES:TITLES + 4], "little") != self._rest_title():
            return False
        for n, (line, title) in enumerate(OURS, THEIRS):          # (n: the lines there so far)
            for at, size, value in ((CHOICE_Y, 2, None), (JUSTIFY, 2, None), (TITLES, 4, title)):
                ours = bytes(S[at:at + size]) if value is None else value.to_bytes(size, "little")    # (as "Rest"'s)
                a, b = at + line * size, at + n * size
                S[a + size:b + size] = bytes(S[a:b])
                S[a:a + size] = ours
            last = COLOUR + 2 * n                # (the colours go by how far a line is from the chosen one)
            S[last:last + 2] = bytes(S[last - 2:last])
        for i, y in enumerate(LINES_Y):
            S[CHOICE_Y + 2 * i:CHOICE_Y + 2 * i + 2] = y.to_bytes(2, "little")
        S[NCHOICES] = LINES
        return True

    def _rest_title(self) -> int:
        return REST

    def _show(self, index, args, proceed):
        m, S = self._menu()
        if index != m:
            return proceed()
        if self._accel:                          # (a letter chose one of theirs by its old number)
            self._accel = False
            if S[NCHOICES] > THEIRS:
                for line, _title in OURS:
                    S[SELECT] += S[SELECT] >= line
        else:
            self._add(S)
            if self.chosen is not None and S[NCHOICES] == LINES:
                S[SELECT] = self.chosen
        return proceed()

    def _letters(self, index, args, proceed):
        self._accel = True
        try:
            return proceed()
        finally:
            self._accel = False

    def _selected(self, index, args, proceed):
        _m, S = self._menu()
        if S is None or S[NCHOICES] != LINES:
            return proceed()
        line = S[SELECT]
        self.chosen, self.mode = line, None
        if line == AT:
            self.mode, S[SELECT] = "healed", 0
        elif line == 0:
            self.mode = "spells"
        elif line == JOURNAL:
            self.chosen = None
            del S
            self.host.journal.show()
            rt = self.host.runtime
            rt.objects.send(index, acts3.msg(rt, "set focus"), [1])       # (as EOB3's own choices that stay)
            return 0
        else:
            S[SELECT] = line - sum(line > ours for ours, _title in OURS)
        del S
        try:
            return proceed()
        finally:
            self.mode = self.chosen = None
            _m, S = self._menu()                 # (the scripts left our menu as it was: its line again)
            if S is not None and S[NCHOICES] == LINES:
                S[SELECT] = line

    # ---- the rest ----
    def _spells_waiting(self) -> bool:
        """Has anyone awake a spell chosen but not yet learnt?"""
        ob = self.host.runtime.objects
        for p in party3.party(self.host.runtime):
            if p.hp <= 0:
                continue
            S, b = ob.statics(p.obj), ob.cls("PC").base
            for k in range(party3.SPELLS):
                stat = S[b + SPELL_STAT + k]
                if stat < 128 and S[b + party3.SPELL_CNT + k] < stat:
                    return True
        return False

    def _rest(self, camp, args, proceed):
        rt = self.host.runtime
        if self.mode == "spells" and not self._spells_waiting():
            self.host._log(S_NO_SPELLS)
            rt.objects.send(camp, acts3.msg(rt, "set focus"), [1])        # (as EOB3's own refusals)
            return 0
        spells = self.mode == "spells"
        self._owed = 0.0
        self.host.rest_begin()
        try:
            return proceed()
        finally:
            self.host.rest_end()
            if spells and not self._spells_waiting() and self._injured():
                self.host._log(S_SPELLS_BACK)

    def _injured(self) -> bool:
        return any(0 < p.hp < p.hp_max for p in party3.party(self.host.runtime))

    def _decision(self, camp, args, proceed):
        if self.mode is not None and args and args[0] in (Q_HEAL, Q_KEEP_ON):
            return 1 if self.mode == "healed" else 0
        return proceed()

    def _sleep(self, camp, args, proceed):
        """The rest's waits, in the game's ticks: shorter for Rest Until Healed."""
        if self.mode != "healed" or not args:
            return proceed()
        self._owed += args[0] / REST_FAST
        n = int(self._owed)
        self._owed -= n
        rt = self.host.runtime
        if n <= 0:
            return 0
        return rt.objects._send(camp, acts3.msg(rt, "sleep"), [n])
