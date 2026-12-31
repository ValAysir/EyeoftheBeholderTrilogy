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
Rest for spells only (the menu itself: aesop.camp3).

EOB3's own rest asks "Shall your healers aid the injured?" and "Do you wish to rest until all
wounds are healed?", and does whatever the answers say. Rest Until Healed is that rest with both
answered yes and the hours passing REST_FAST times as quickly; Rest is it with both answered no,
so it ends once the spells are learnt. EOB3's other questions (poison, starving) still ask;
monsters, a key or a click still end it; food goes and wounds heal as EOB3 has it.
"""
from __future__ import annotations

from aesop import acts3, party3

REST_FAST = 8                                    # (camp.REST_FAST)
S_NO_SPELLS = "Nobody has spells to regain."
S_SPELLS_BACK = "All spells have been regained."
Q_HEAL, Q_KEEP_ON = 625, 626                     # EOB3's two questions
SPELL_STAT = 409                                 # PC's: how many of each spell it studies (-1: none)


class Rest3:
    def __init__(self, host) -> None:
        self.host = host
        self.mode = None                         # "healed" / "spells" while a rest of ours is on
        self._owed = 0.0
        self._on = None

    def install(self) -> None:
        """Watch the running program (each program start has its own objects)."""
        rt = self.host.runtime
        ob = rt.objects
        if self._on is ob or not ob.has_class("camp"):
            return
        self._on = ob
        for name, fn in (("rest", self._rest), ("decision", self._decision), ("sleep", self._sleep)):
            ob.wrap(acts3.msg(rt, name), fn)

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
