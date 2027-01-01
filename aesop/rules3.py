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
aesop.rules3 - (our addition, as EOB1/2's) locks picked, experience for it, and what a bow adds, in EOB3:

- A lock clicked with thieves' tools in hand - or with nothing in hand, the tools in anyone's pack and a thief able
  to use them - is picked one time in three, as EOB1/2's scripts roll it; the tools stay whole. (EOB3 has the tools,
  and a line for failing that nothing uses: in the original they only free stuck buttons and levers.)
- Which locks: those of plain metal keys (brass, copper, silver, gold, iron). Not the holy, crystal, fire and frost
  ones, nor the four keyholes side by side in the mage guild: "This lock cannot be picked."
- Experience for a lock picked (XP_PICK_LOCK) and for a stuck button or lever freed (EOB3 has no doors to force:
  EOB1/2's XP_FORCE_DOOR), times the level's number, shared by the party. Each once.
- What's shot from a magic bow or sling does its bonus more. (The dice are EOB1/2's already: an arrow 1d6, a rock 1d4.)

Done around EOB3's messages, as spells3.
"""
from __future__ import annotations

from aesop import acts3, party3
from game import MSG_AWARD, MSG_CANT_PICK, XP_FORCE_DOOR

XP_PICK_LOCK = 200                             # times the level's number (EOB1/2's 60 is little among EOB3's numbers)
PICK_SIDES = 3                                 # picked on a 1 of this many
KEY_KIND = 2006                                # a lock's or a key's "report": which go together
METAL = (4, 5, 7, 8, 9)                        # gold, iron, silver, brass, copper
TOOLS, THIEF = "thieves' tools", 3
TABLES, UTILS = 2003, 2004
UNLOCKED_EVENT = 37                            # (EOB3 posts it: the lock's door opens)
GOOD, BAD = 3, 4                               # EOB3's colours for the two kinds of news
S_PICKED = "\nThe lock has been picked!"
S_FAILED = "\nYou fail to pick the lock."       # (EOB3's own, number 867)


class Rules3:
    def __init__(self, host):
        self.host = host
        self.shots: dict = {}                   # an arrow or rock in the air -> its bow's bonus
        self.launcher = None                    # the one being shot

    def install(self) -> None:
        ob = self.ob
        for name, fn in (("user click", self._click), ("use", self._use), ("launch from inventory", self._launch),
                         ("throw", self._throw), ("weapon damage", self._damage)):
            ob.wrap(self._msg(name), fn)

    @property
    def ob(self):
        return self.host.runtime.objects

    def _msg(self, name: str) -> int:
        return acts3.msg(self.host.runtime, name)

    def _roll(self, sides: int) -> int:
        return self.host.runtime._dice.randint(1, sides)

    def _is(self, index, cls: str) -> bool:
        ob = self.ob
        return index >= 0 and ob.lookup(index) >= 0 and ob.has_class(cls) and ob.is_a(ob.class_of(index), cls)

    def _in_hand(self) -> int:
        ob = self.ob
        c = ob.cls("kernel")
        return party3._w(ob.statics(0), c.base + c.public["W:in_hand"])

    # -- locks --
    def _click(self, index, args, proceed):
        if self._is(index, "locks"):
            if self.pick(index):
                return 0
        elif self._is(index, "buttons") or self._is(index, "levers"):
            return self._stuck(index, proceed)
        return proceed()

    def thief(self) -> bool:
        """EOB3's own look for one fit to work (as its thieves' tools ask)."""
        ob = self.ob
        who = ob.send(UTILS, self._msg("qualified class"), [THIEF, 2])
        if who <= 0 or ob.class_of(who) != "PC":
            return False
        c = ob.cls("PC")
        return ob.send(TABLES, self._msg("is given class"), [THIEF, ob.statics(who)[c.base + c.public["B:classes"]]]) >= 0

    def tools(self) -> int:
        """Thieves' tools in anyone's pack; 0 for none."""
        rt = self.host.runtime
        ob = rt.objects
        base = ob.cls("PC").base + party3.INVENTORY
        for p in party3.party(rt):
            S = ob.statics(p.obj)
            for k in range(party3.INVENTORY_SLOTS):
                item = party3._w(S, base + 2 * k)
                if item > 0 and ob.lookup(item) >= 0 and ob.class_of(item) == TOOLS:
                    return item
        return 0

    def pickable(self, lock: int) -> bool:
        ob = self.ob
        if ob.send(lock, self._msg("report"), [KEY_KIND]) not in METAL:
            return False
        if "keyhole" not in ob.class_of(lock):
            return True
        square = lambda i: bytes(ob.statics(i)[party3.EX:party3.EX + 3])       # (x, y, level)
        return not any(i != lock and ob.lookup(i) >= 0 and "keyhole" in (ob.class_of(i) or "") and square(i) == square(lock)
                       for i in range(1000, min(2000, len(ob.list))))

    def pick(self, lock: int) -> bool:
        """A click on a lock: True if the tools had their say; False, EOB3 goes on as it does (open already, a key in
        hand, no tools or no thief)."""
        ob = self.ob
        if ob.send(lock, self._msg("get state"), []):
            return False
        held = self._in_hand()
        if held >= 0:
            if ob.class_of(held) != TOOLS:
                return False
        elif not self.tools() or not self.thief():
            return False
        ob.send(0, self._msg("clear feature list"), [])        # (as its own click on a lock begins)
        ob.send(lock, self._msg("update"), [])
        if held >= 0 and ob.send(held, self._msg("fix machinery"), []) < 0:
            return True                         # ("There's never a thief around when you need one.")
        if not self.pickable(lock):
            self._say("\n" + MSG_CANT_PICK, BAD)
        elif self._roll(PICK_SIDES) != 1:
            self._say(S_FAILED, BAD)
        else:
            self._say(S_PICKED, GOOD)           # (then as a key that fits does it, but for the key)
            ob.send(lock, self._msg("set state"), [1])
            self.host.runtime.rt_post_event([lock, UNLOCKED_EVENT, lock])
            ob.send(lock, self._msg("sound effect request"), [])
            self.award(XP_PICK_LOCK)
        return True

    def _say(self, text: str, colour: int) -> None:
        scr = self.host.runtime.screen
        scr.text_color(0, colour)
        scr.print_text(0, text)
        scr.dirty = True

    # -- experience --
    def award(self, per_level: int) -> None:
        rt = self.host.runtime
        ob = rt.objects
        points = per_level * max(1, party3.party_place(rt)[0])
        living = sum(1 for box in range(6) if ob.send(0, self._msg("qualify"), [box, 2]) > 0)
        if not living:
            return
        self._say("\n" + MSG_AWARD.format(points // living), GOOD)
        ob.send(0, self._msg("experience"), [points])

    def _stuck(self, index, proceed):
        """A button or lever that was stuck and now isn't: the party forced it."""
        ob = self.ob
        stuck = ob.send(index, self._msg("disabled"), [])
        did = proceed()
        key = [party3.party_place(self.host.runtime)[0], index]
        if stuck and self._is(index, "features") and not ob.send(index, self._msg("disabled"), []) \
                and key not in self.host.freed3:
            self.host.freed3.append(key)        # (some lock again behind the party: paid once)
            self.award(XP_FORCE_DOOR)
        return did

    # -- bows and slings --
    def _use(self, index, args, proceed):
        from aesop import iteminfo3
        rt = self.host.runtime
        if not iteminfo3.alive(rt, index) or not iteminfo3.is_launcher(rt, index):
            return proceed()
        was, self.launcher = self.launcher, index
        try:
            return proceed()
        finally:
            self.launcher = was

    def _launch(self, index, args, proceed):
        from aesop import iteminfo3
        bow = self.launcher
        did = proceed()                         # (it goes by "throw", which forgets what it was shot from before)
        if bow is not None:
            self.shots[index] = iteminfo3.bonus(self.host.runtime, bow)
        return did

    def _throw(self, index, args, proceed):
        self.shots.pop(index, None)
        return proceed()

    def _damage(self, index, args, proceed):
        did = proceed()
        more = self.shots.get(index, 0)
        return max(0, did + more) if more and did > 0 else did


def install(host) -> Rules3:
    r = Rules3(host)
    r.install()
    return r
