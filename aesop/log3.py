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
aesop.log3 - (our addition, as EOB1/2's combat log: combat.py) what blows, missiles and spells do in
EOB3, told in its message lines in the same words.

EOB3's own scripts fight; this listens to what they send each other (ObjectSystem.wrap), and never
rolls or changes anything:
  weapons "hand-to-hand attack" (the character): "roll to hit" [PC], "weapon damage", the
    monster's "adjust damage" (what it resists) and "take damage" or "die"
  NPC "missile collision" (the missile; who threw it is in its flags): the same
  NPC "contact": the monster's blows, a "roll to hit" [NPC] each, then the character's "take damage"
  NPC "take damage" outside all these: a spell's, or something else's; "die", "experience" (the
    share each character gets).
"""
from __future__ import annotations

import combat
from aesop import acts3, party3
NAMES = {"big evil bad guy": "Bhaalspawn", "flar": "Flar", "lich": "Acwellen", "lich image": "Acwellen's image"}
WHITE = 15
SPELL_ITEMS, OWNER = "spell missiles", 0         # (their statics: whose, first: aesop.spells3)


class Log3:
    def __init__(self, host) -> None:
        self.host = host
        self._on = None
        self._acts: list = []                    # what's under way: dicts, the innermost last
        self.caster = None                       # the character whose spell was cast last
        self._weighed = None                     # the last "adjust damage" [NPC]: (monster, before, after)

    def install(self) -> None:
        """Watch the running program (each program start has its own objects)."""
        rt = self.host.runtime
        ob = rt.objects
        if self._on is ob or not ob.has_class("NPC") or not ob.has_class("PC"):
            return
        self._on, self._acts, self.caster, self._weighed = ob, [], None, None
        for name, fn in (("hand-to-hand attack", self._melee), ("missile collision", self._missile),
                         ("contact", self._contact), ("roll to hit", self._roll), ("adjust damage", self._adjust),
                         ("take damage", self._damage), ("die", self._die), ("experience", self._experience),
                         ("cast spell", self._cast), ("roll for damage", self._rolled)):
            ob.wrap(acts3.msg(rt, name), fn)

    # ---- words ----
    def _is(self, obj, cls: str) -> bool:
        ob = self.host.runtime.objects
        if not isinstance(obj, int) or obj < 0 or ob.lookup(obj) < 0 or not ob.has_class(cls):
            return False
        c = ob.class_of(obj)
        return bool(c) and ob.is_a(c, cls)

    def _pc(self, obj) -> str:
        return next((p.name for p in party3.party(self.host.runtime) if p.obj == obj), "")

    def _monster(self, obj) -> str:
        kind = self.host.runtime.objects.class_of(obj) or "monster"
        return NAMES.get(kind, kind.title())

    def _here(self, obj) -> bool:
        place = self.host._party()
        S = self.host.runtime.objects.statics(obj)
        return place is not None and S[party3.ELVL] == place[0]

    def say(self, text: str) -> None:
        if not self.host.combat_log or self.host._party() is None:
            return
        t = self.host.runtime.screen.text.get(0)
        fg = t.fg if t is not None else None
        if t is not None:
            t.fg = WHITE
        try:
            self.host._log(text)
        finally:
            if t is not None:
                t.fg = fg

    # ---- what happens ----
    def _act(self, proceed, **act):
        self._acts.append(act)
        try:
            return proceed()
        finally:
            self._acts.pop()

    def _now(self, kind=None):
        act = self._acts[-1] if self._acts else None
        return act if act is not None and (kind is None or act["kind"] in kind) else None

    def _melee(self, index, args, proceed):
        act = {"kind": "melee", "pc": args[0] if args else -1, "foe": None, "hit": None, "told": False, "weapon": index}
        self._acts.append(act)
        try:
            out = proceed()
        finally:
            self._acts.pop()
        name = self._pc(act["pc"])
        if name and act["foe"] is None and out in (-1, -5, -6):     # (our addition: hitfx - at nothing, or a thing)
            self.host.hits.swing(index, act["pc"], None)
        if name and act["foe"] is not None and not act["told"]:
            if act["hit"]:
                self.say(combat.MSG_NO_DAMAGE.format(name, act["name"]))
            else:
                self.say(combat.MSG_MELEE_MISS.format(name))
        return out

    def _missile(self, index, args, proceed):
        rt = self.host.runtime
        if not args or not self._is(index, "NPC") or not self._is(args[0], "items"):
            return proceed()
        item = args[0]
        S = rt.objects.statics(item)
        b = rt.objects.cls("items").base
        box = ((S[b] >> 2) & 7) - 1
        pc = next((p for p in party3.party(rt) if p.box == box), None)
        spell = self._is(item, SPELL_ITEMS)
        if spell:                                # (a spell's: who cast it is in it)
            owner = party3._w(S, rt.objects.cls(SPELL_ITEMS).base + OWNER)
            pc = next((p for p in party3.party(rt) if p.obj == owner), None)
        act = {"kind": "spell" if spell else "missile", "pc": pc.obj if pc is not None else -1, "foe": index,
               "name": self._monster(index), "hit": None, "told": False}
        if pc is None and not spell:
            return self._act(proceed, kind="other", pc=-1)           # (a trap's, a monster's)
        if not spell:
            from aesop import iteminfo3
            act["item"] = iteminfo3.name(rt, item).lower()
        self._acts.append(act)
        try:
            out = proceed()
        finally:
            self._acts.pop()
        if act["told"] or pc is None or spell:
            return out
        if act["hit"] is False:
            self.say(combat.MSG_MISSILE_MISS.format(pc.name, act["item"], act["name"]))
        elif act["hit"]:
            self.say(combat.MSG_NO_DAMAGE.format(f"{pc.name}'s {act['item']}", act["name"]))
        return out

    def _contact(self, index, args, proceed):
        act = {"kind": "contact", "npc": index, "rolled": {}, "hurt": set()}
        name = self._monster(index)
        self._acts.append(act)
        try:
            out = proceed()
        finally:
            self._acts.pop()
        for pc, landed in act["rolled"].items():
            if pc not in act["hurt"] and not landed and self._pc(pc):
                self.say(combat.MSG_MONSTER_MISSES.format(name, self._pc(pc)))
        return out

    def _roll(self, index, args, proceed):
        out = proceed()
        act = self._now()
        if act is None:
            return out
        if act["kind"] in ("melee", "missile") and args and self._is(args[0], "NPC"):
            act["foe"], act["hit"], act["name"] = args[0], bool(out), self._monster(args[0])
            if act["kind"] == "melee" and self._pc(act["pc"]):
                self.host.hits.swing(act["weapon"], act["pc"], args[0])
        elif act["kind"] == "contact" and index == act["npc"] and args:
            act["rolled"][args[0]] = act["rolled"].get(args[0], False) or bool(out)
        return out

    def _adjust(self, index, args, proceed):
        out = proceed()
        if self._is(index, "NPC") and args:
            self._weighed = (index, args[0], out)
        return out

    def _rolled(self, index, args, proceed):
        """(a spell's damage: what's rolled, weighed, then taken if there's any left)"""
        if not self._is(index, "NPC"):
            return proceed()
        outer = self._now(("spell",))
        act = {"kind": "spell", "pc": outer["pc"] if outer else -1, "foe": index, "name": self._monster(index),
               "hit": None, "told": False}
        self._weighed = None
        self._acts.append(act)
        try:
            out = proceed()
        finally:
            self._acts.pop()
        if not act["told"] and self._weighed is not None and self._weighed[0] == index and self._weighed[1] > 0 \
                and self._weighed[2] <= 0 and self._here(index):
            self.say(combat.MSG_SPELL_RESISTED.format(act["name"]))
        return out

    def _less(self, foe) -> bool:
        w, self._weighed = self._weighed, None
        return w is not None and w[0] == foe and 0 < w[2] < w[1]

    def _damage(self, index, args, proceed):
        n = args[0] if args and isinstance(args[0], int) else 0
        act = self._now()
        if self._is(index, "NPC"):
            if not self._here(index) or n <= 0:
                return proceed()
            name, less = self._monster(index), self._less(index)
            who = self._pc(act["pc"]) if act is not None and "pc" in act else ""
            kind = act["kind"] if act is not None else None
            if kind in ("melee", "missile"):
                act["told"] = True
                self.host.hits.fx.hit(index, n, kind == "missile")
                more = combat.MSG_RESISTS_WEAPONS if less else ""
                line = combat.MSG_MELEE_HIT.format(who, name, n) if kind == "melee" else \
                    combat.MSG_MISSILE_HIT.format(who, act["item"], name, n)
                self.say(line + more)
            elif kind != "contact":
                if act is not None:
                    act["told"] = True
                self.say((combat.MSG_SPELL_HALF if less else combat.MSG_SPELL_HIT).format(name, n))
            return proceed()
        if act is not None and act["kind"] == "contact" and self._is(index, "PC") and self._pc(index) and n > 0:
            act["hurt"].add(index)
            self.say(combat.MSG_MONSTER_HITS.format(self._monster(act["npc"]), self._pc(index), n))
        return proceed()

    def _cast(self, index, args, proceed):
        self.caster = next((a for a in args if isinstance(a, int) and self._pc(a)), self.caster)
        return proceed()

    def _die(self, index, args, proceed):
        if not self._is(index, "NPC") or not self._here(index):
            return proceed()
        act = self._now()
        by = act["pc"] if act is not None and act.get("pc", -1) > 0 else self.caster
        if act is not None and "told" in act:
            act["told"] = True
        end = {"kind": "death", "pc": by, "name": self._monster(index), "told": False}
        self._acts.append(end)
        try:
            out = proceed()
        finally:
            self._acts.pop()
        if not end["told"]:
            self.say(combat.MSG_DIES.format(end["name"]))
        return out

    def _experience(self, index, args, proceed):
        """The first character's share tells it: before EOB3 says who gained a level."""
        act = self._now(("death",))
        if act is not None and not act["told"] and self._is(index, "PC") and args:
            act["told"] = True
            who = self._pc(act["pc"]) if act["pc"] is not None else ""
            self.say(combat.MSG_KILLS.format(who, act["name"], args[0]) if who else
                     combat.MSG_DIES.format(act["name"]) + f" {args[0]} xp")
        return proceed()

