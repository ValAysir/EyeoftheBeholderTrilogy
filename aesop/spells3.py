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
aesop.spells3 - (our change, 2026-12-21) the spell changes made in EOB1/2, for EOB3:

- Cure Light / Serious / Critical Wounds heal the caster's level x the spell's level (1, 4, 5) more.
- Ice Storm hits only the square it reaches, not the four around; the party's own stays there for STORM_TURNS turns:
  whoever is in it, or comes in, is hit (EOB3's own 3d10, a save for half), then once a turn while they stay - the
  party too. Its burst goes on all the while. (Cast at a wall right ahead it strikes once, as EOB3 has it.)
- Cone of Cold: a monster it hurts is frozen, one time in four, for FREEZE_TURNS of its own turns (held, as EOB3's
  Hold Monster holds: not one that can't be).
- Melf's Acid Arrow: a monster the party's arrow hurts takes 1d4 more on each of its next ACID_TURNS turns.

Done around EOB3's messages (ObjectSystem.around, as reach3). Not kept in a save (seconds long).
"""
from __future__ import annotations

from aesop import party3

FREEZE_CHANCE, FREEZE_TURNS = 25, 5             # (as spells.py's, magic.py's for EOB1/2)
ACID_TURNS = 3
STORM_TURNS, STORM_TURN_MS = 5, 25 * 55
STORM_BURST_MS = 450                             # a new burst this often: it's there all the time

CURES = {2: 1, 32: 4, 41: 5}                    # "cast cleric spell": sp -> the spell's level
CONE_OF_COLD = 40                               # "cast mage spell"'s sp
SP, CASTLVL = 2, 6                              # the spell object's statics
OWNER = 0                                       # a spell missile's: who cast it (a word; -1 nobody)
HELD, STONED = 8, 64                            # NPCstat
IMMUNE_HOLD = 4                                 # in an NPC's "report" 1003
MSG_FROZEN = "The {} is frozen!"
CREDIT = 2048                                   # "take damage": the party's doing (experience)
STORM_DAMAGE = [3, 10, 0, 1 | 64, 4, 1]         # "roll for damage", as EOB3's ice storm sends it


class Spells3:
    def __init__(self, host):
        self.host = host
        self.cure = 0                           # what the cure being cast heals besides its dice
        self.cone = False                       # a cone of cold is striking
        self.acid_arrow = False                 # the party's acid arrow is striking
        self.ice = None                         # the square an ice storm is striking
        self.frozen: dict = {}                  # monster -> turns left
        self.acid: dict = {}
        self.storms: list = []                  # {"at": (level, x, y), "clock", "bursts", "due": {who: when}}

    # -- the hooks --
    def install(self) -> None:
        ob = self.ob
        if not ob.has_class("PC"):
            return
        for name, fn in (("cast cleric spell", self._cleric), ("cast mage spell", self._mage), ("heal", self._heal),
                         ("roll for damage", self._damage), ("missile spell damage", self._missile),
                         ("damage all in square", self._square), ("my turn", self._turn)):
            ob.wrap(self._msg(name), fn)

    @property
    def ob(self):
        return self.host.runtime.objects

    def _msg(self, name: str) -> int:
        from aesop import acts3
        return acts3.msg(self.host.runtime, name)

    def _roll(self, pips: int) -> int:
        return self.host.runtime._dice.randint(1, pips)

    def _spell(self, index):
        S, b = self.ob.statics(index), self.ob.cls("spell").base
        return S[b + SP], S[b + CASTLVL]

    def _cleric(self, index, args, proceed):
        sp, level = self._spell(index)
        self.cure = level * CURES.get(sp, 0)
        try:
            return proceed()
        finally:
            self.cure = 0

    def _heal(self, index, args, proceed):
        if not self.cure or not args:
            return proceed()
        more, self.cure = self.cure, 0
        return self.ob._send(index, self._msg("heal"), [args[0] + more] + list(args[1:]))

    def _mage(self, index, args, proceed):
        self.cone = self._spell(index)[0] == CONE_OF_COLD
        try:
            return proceed()
        finally:
            self.cone = False

    def _npc(self, index):
        """The monster's statics from NPC's block on, or None."""
        ob = self.ob
        if not ob.has_class("NPC") or ob.lookup(index) < 0 or not party3._is_npc(ob, ob.list[index], ob.cls("NPC").number):
            return None
        return ob.statics(index), ob.cls("NPC").base

    def _alive(self, index) -> bool:
        npc = self._npc(index)
        return npc is not None and party3._w(npc[0], npc[1] + party3.HITPTS) > 0

    def _damage(self, index, args, proceed):
        cone, acid = self.cone, self.acid_arrow
        did = proceed()
        if (cone or acid) and did > 0 and self._alive(index):
            if acid:
                self.acid[index] = ACID_TURNS
            elif self._roll(100) <= FREEZE_CHANCE:
                self.freeze(index)
        return did

    def freeze(self, index) -> bool:
        S, b = self._npc(index)
        stat = party3._w(S, b, False)
        if stat & STONED or (stat & HELD and index not in self.frozen) \
                or self.ob.send(index, self._msg("report"), [1003]) & IMMUNE_HOLD:
            return False                        # (held already by a spell of EOB3's: that goes on)
        self.frozen[index] = FREEZE_TURNS
        self._hold(index, True)
        log = getattr(self.host, "log3", None)
        if log is not None:
            log.say(MSG_FROZEN.format(log._monster(index)))     # (the combat log, as EOB1/2's)
        return True

    def _hold(self, index, on: bool) -> None:
        S, b = self._npc(index)
        stat = party3._w(S, b, False)
        S[b:b + 2] = ((stat | HELD) if on else (stat & ~HELD)).to_bytes(2, "little")

    def _turn(self, index, args, proceed):
        """A monster's turn: the acid burns; a frozen one spends it held (EOB3's own way: it may shake a hold off on a
        20 - not this one)."""
        if index in self.acid:
            if self._alive(index):
                self.acid[index] -= 1
                self.ob.send(index, self._msg("take damage"), [self._roll(4), CREDIT])
            if not self._alive(index) or self.acid[index] <= 0:
                self.acid.pop(index, None)
            if self._npc(index) is None:
                self.frozen.pop(index, None)
                return 0                        # (it died of it)
        if index not in self.frozen:
            return proceed()
        if not self._alive(index):
            del self.frozen[index]
            return proceed()
        self._hold(index, True)
        did = proceed()
        self.frozen[index] -= 1
        if self._npc(index) is None:
            del self.frozen[index]
        elif self.frozen[index] <= 0:
            del self.frozen[index]
            self._hold(index, False)
        else:
            self._hold(index, True)             # (EOB3's 20 may just have let it go)
        return did

    def _party_cast(self, missile) -> bool:
        ob = self.ob
        owner = party3._w(ob.statics(missile), ob.cls("spell missiles").base + OWNER)
        return owner >= 0 and ob.lookup(owner) >= 0 and ob.class_of(owner) == "PC"

    def _missile(self, index, args, proceed):
        kind = self.ob.class_of(index)
        if kind == "acid arrow" and self._party_cast(index):
            self.acid_arrow = True
            try:
                return proceed()
            finally:
                self.acid_arrow = False
        if kind != "ice storm" or len(args) < 2:
            return proceed()
        x, y = args[0], args[1]
        ours = self._party_cast(index)
        self.ice = (x, y)
        try:
            did = proceed()
        finally:
            self.ice = None
        level, px, py, _f = party3.party_place(self.host.runtime)
        if ours and (x, y) != (px, py):
            self.storms = [s for s in self.storms if s["at"] != (level, x, y)]
            due = {m.obj: STORM_TURN_MS for m in self._there(level, x, y)}
            self.storms.append({"at": (level, x, y), "clock": 0, "bursts": 1, "due": due})
        return did

    def _square(self, index, args, proceed):
        if self.ice is not None and (args[0], args[1]) != self.ice:
            return 0                            # (the squares around: not any more)
        return proceed()

    # -- the storms, as time passes --
    def _there(self, level, x, y) -> list:
        return [m for m in party3.monsters(self.host.runtime, level) if (m.x, m.y) == (x, y)]

    def tick(self, ms: int) -> None:
        if not self.storms:
            return
        rt = self.host.runtime
        level, px, py, _f = party3.party_place(rt)
        for s in list(self.storms):
            lv, x, y = s["at"]
            s["clock"] += ms
            if s["clock"] >= STORM_TURNS * STORM_TURN_MS or lv != level:
                self.storms.remove(s)
                continue
            who = [m.obj for m in self._there(level, x, y)]
            if (px, py) == (x, y):
                who = ["party"]
            for w in who:
                if s["clock"] < s["due"].get(w, 0):
                    continue
                s["due"][w] = s["clock"] + STORM_TURN_MS
                for obj in ([p.obj for p in party3.party(rt)] if w == "party" else [w]):
                    if self.ob.lookup(obj) >= 0:
                        self.ob.send(obj, self._msg("roll for damage"), list(STORM_DAMAGE))
            if s["clock"] // STORM_BURST_MS >= s["bursts"]:
                s["bursts"] = s["clock"] // STORM_BURST_MS + 1
                utils = next((i for i in range(len(self.ob.list)) if self.ob.class_of(i) == "utils"), None)
                if utils is not None:
                    self.ob.send(utils, self._msg("explosion effect"), [x, y, 1])
                    self.ob.send(0, self._msg("draw view"), [0])        # (its script leaves the view cleared)


def install(host) -> Spells3:
    r = Spells3(host)
    r.install()
    return r
