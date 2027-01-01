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
aesop.todo3 - (our addition, as EOB1/2's) EOB3's "something left to do" on the automap, blue: a locked lock and the
door it holds, a stuck button or lever, a puzzle not solved yet, a key or another item the way on needs, still lying
about. EOB1/2 read theirs from their level scripts (Game.map_marks); EOB3's puzzles are listed in
games/eob3/map_todo, and whether one is solved is read from the game itself - so an old save is right too.

Only what the party has been beside is marked: a thing in a wall on the square it's seen from. Hidden things (behind a
secret wall, in a closed drawer, carried by a monster) aren't.
"""
from __future__ import annotations

from aesop import automap3
from games.eob3 import map_todo as D

OFF = 32768                                      # (a feature's flags: taken away, or stuck)
SIDES = ((1, 0, -1), (2, 1, 0), (4, 0, 1), (8, -1, 0))
KEY_KIND = 2006                                  # (rules3: a key's and its lock's "report")
SORTS = (("lock", "locks"), ("door", "doors"), ("switch", "buttons"), ("switch", "levers"), ("niche", "niches"))
LEVEL_CLASSES = ("mauslvl1", "mauslvl2", "graveyrd", "frstrail", "ghqrtr", "magelvl1", "magelvl2", "magelvl3", "magelvl4",
                 "tmplqrtr", "templvl1", "templvl2", "templvl3", "templvl4")


class Look:
    """One look at the level the party is on."""

    def __init__(self, rt, level: int, level_map: bytes, marks: dict, walked, events) -> None:
        self.rt, self.ob, self.level = rt, rt.objects, level
        self.map, self.marks, self.walked, self.events = level_map, marks, walked, events
        self.out: set = set()

    # -- where --
    def open(self, x: int, y: int) -> bool:
        b = y * 32 + x
        return 0 <= x < 32 and 0 <= y < 32 and self.map[b] == automap3.OPEN and self.marks.get(b) != automap3.SOLID

    def seen(self, x: int, y: int) -> bool:
        return self.open(x, y) and self.walked.has(self.level, y * 32 + x)

    def mark(self, x: int, y: int, side: int = 0) -> None:
        if self.seen(x, y):
            self.out.add(y * 32 + x)
            return
        if not side and not self.open(x, y):
            return                               # (shut in: nothing of it is seen)
        for bit, dx, dy in SIDES:
            if (not side or side & bit) and self.seen(x + dx, y + dy):
                self.out.add((y + dy) * 32 + x + dx)

    # -- what --
    def sort(self, n: int) -> str:
        """What a thing is to us, kept by its class: "lock", "door", "switch", "niche", "feature", "key", "wanted" or ""."""
        ob = self.ob
        known = self.rt.__dict__.setdefault("_todo_sorts", {})
        c = ob.class_of(n)
        if c not in known:
            if ob.is_a(c, "features"):
                known[c] = next((k for k, of in SORTS if ob.has_class(of) and ob.is_a(c, of)), "feature")
            else:
                known[c] = "key" if c.endswith(" key") else "wanted" if c in D.KEY_CLASSES else ""
        return known[c]

    def flags(self, n: int):
        ob = self.ob
        return None if ob.lookup(n) < 0 else int.from_bytes(ob.statics(n)[10:12], "little")

    def byte(self, name: str) -> int:
        ob, cls = self.ob, LEVEL_CLASSES[self.level - 1]
        if ob.lookup(self.level) < 0 or ob.class_of(self.level) != cls:
            return 0
        c = ob.cls(cls)
        return ob.statics(self.level)[c.base + c.public[name]]

    def is_done(self, test) -> bool:
        kind, *a = test
        if kind == "event":
            return a[0] in self.events
        if kind == "walked":
            return self.walked.has(self.level, a[1] * 32 + a[0])
        if kind == "byte":
            return bool(self.byte(a[0]))
        if kind == "any on":
            return any(not (self.flags(n) or 0) & OFF for n in a)
        if kind == "placed":                     # (an item the script makes: nowhere until then)
            return self.ob.lookup(a[0]) < 0 or bytes(self.ob.statics(a[0])[0:4]) != b"\xff\xff\xff\xff"
        f = self.flags(a[0])
        if f is None:
            return True                          # (not there any more)
        if kind == "off":
            return bool(f & OFF)
        if kind == "on":
            return not f & OFF
        return f & 15 != (a[1] if kind == "not" else 0)

    def locks(self) -> dict:
        """The locks still locked: {object: its key's kind}; every kind on the level, open or not, in `kinds`."""
        from aesop import acts3
        ob, out, self.kinds = self.ob, {}, set()
        report = acts3.msg(self.rt, "report")
        known = self.rt.__dict__.setdefault("_key_kinds", {})
        for n in self.features:
            c = ob.class_of(n)
            if self.sort(n) == "lock":
                if c not in known:
                    known[c] = ob.send(n, report, [KEY_KIND])
                self.kinds.add(known[c])
                if not self.flags(n) & 15:
                    out[n] = known[c]
        return out

    def blocks(self) -> set:
        """The squares to mark."""
        ob = self.ob
        self.features = [n for n in range(1000, min(1750, len(ob.list))) if ob.lookup(n) >= 0
                         and self.sort(n) in ("lock", "door", "switch") and ob.statics(n)[4] == self.level]
        locked = self.locks()
        for n in self.features:
            S, sort = ob.statics(n), self.sort(n)
            if n in locked:
                self.mark(S[2], S[3], S[5] & 15 if S[5] & 15 != 15 else 0)
            elif sort == "door":
                k = ob.cls("doors")
                at = k.base + k.public["W:lock_num"]
                if int.from_bytes(S[at:at + 2], "little") in locked and not self.flags(n) & 15:
                    self.mark(S[2], S[3])
            elif sort == "switch" and [self.level, n] in STUCK and self.flags(n) & OFF:
                self.mark(S[2], S[3], S[5])
        served, homes = set(), set()
        for p in D.PUZZLES.get(self.level, ()):
            if all(self.is_done(t) for t in p.done):
                served.update(p.items)
            else:
                for spot in p.spots:
                    self.mark(*spot)
        for p in D.PUZZLES.get(self.level, ()):  # (one ember or symbol serves several: until the last is done)
            if not all(self.is_done(t) for t in p.done):
                served.difference_update(p.items)
            homes.update(spot[:2] for spot in p.spots if p.items)
        for spot, n in D.GIVERS.get(self.level, ()):
            if not (self.flags(n) or 0) & OFF:
                self.mark(*spot)
        self.items(set(locked.values()), served, homes)
        return self.out

    def items(self, kinds: set, served: set, homes: set) -> None:
        from aesop import acts3
        ob = self.ob
        known = self.rt.__dict__.setdefault("_key_kinds", {})
        for n in range(100, 1000):
            if ob.lookup(n) < 0:
                continue
            sort = self.sort(n)
            if not sort and n not in D.KEY_ITEMS:
                continue
            S, c, key = ob.statics(n), ob.class_of(n), sort == "key"
            if S[4] != self.level or n in served or D.SERVED.get(n) in self.events or automap3.taken(ob, n):
                continue
            if key and not any(n in p.items for p in D.PUZZLES.get(self.level, ())):
                if c not in known:
                    known[c] = ob.send(n, acts3.msg(self.rt, "report"), [KEY_KIND])
                if known[c] in self.kinds and known[c] not in kinds:
                    continue                     # (every lock of its kind here is open)
            place = int.from_bytes(S[0:2], "little")
            if place >= 0x8000:
                if S[2] < 32 and S[3] < 32:
                    self.mark(S[2], S[3])
            elif ob.lookup(place) >= 0 and self.sort(place) == "niche":
                N = ob.statics(place)
                if (N[2], N[3]) not in homes or not any(n in p.items for p in D.PUZZLES.get(self.level, ())):
                    self.mark(N[2], N[3], N[5] & 15)         # (laid where it belongs: the puzzle's own mark says)


# Buttons and levers that are stuck from the start (others the scripts stop for good once they've done their part)
STUCK = ([1, 1067], [1, 1279], [9, 1028], [9, 1029])


def blocks(rt, level: int, level_map: bytes, marks: dict, walked, events) -> set:
    return Look(rt, level, level_map, marks, walked, events).blocks()
