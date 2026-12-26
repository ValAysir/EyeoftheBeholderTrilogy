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
aesop.reach3 - (EOB3 step 105, our addition) the ranks behind strike beside and behind, as
EOB1/2's actions.melee_reach.

EOB3's own melee (the weapon's "hand-to-hand attack" [PC]): the middle row (boxes 2-3) strikes
only with a weapon flagged 2 or 4096, the back row (4-5) only with 4096, and only the square
ahead (the PC's "acquire NPC target" [weapon]). Added here: a character in row 2+ whom that
leaves with nothing ahead strikes a monster beside the party (own side first: even boxes left),
the last row one behind; the middle row with a reach weapon ahead (EOB3's own), beside, behind.

Done around those two messages: for such an attack the row check sees the character as the
front row of its side, and "acquire NPC target" answers with the chosen monster (the real box
put back there, before anything is hit or shown). To-hit, damage, recovery, sounds: EOB3's.
"""
from __future__ import annotations

from aesop import party3

DELTAS = ((0, -1), (1, 0), (0, 1), (-1, 0))     # by facing: north, east, south, west
MIDDLE_REACH, BACK_REACH = 2 | 4096, 4096         # the weapon flags EOB3's row check takes


def _reach_ahead(row: int, flags: int) -> bool:
    return bool(flags & (MIDDLE_REACH if row == 1 else BACK_REACH))


def target(world, pc, hand: int):
    """(monster obj, turns from the facing: 0 ahead, 1 right, 2 behind, 3 left) the character
    strikes with that hand, or None (the front row, an empty hand, or no foe in reach). Ahead
    is only EOB3's own (a reach weapon); the caller lets EOB3 do that one."""
    if pc.box < 2:
        return None
    item = pc.hands[hand]
    if not item:
        return None
    row = pc.box // 2
    last_row = max((a.box // 2 for a in world.party if a.box < 6), default=0)
    sides = [3, 1] if pc.box % 2 == 0 else [1, 3]
    if _reach_ahead(row, world.flags(item)):
        turns = [0] + sides + [2]
    else:
        turns = ([2] if row == last_row else []) + sides
    _lv, x, y, facing = world.place
    for t in turns:
        dx, dy = DELTAS[(facing + t) % 4]
        foes = [m for m in world.monsters if (m.x, m.y) == (x + dx, y + dy) and m.hp > 0]
        if foes:
            return foes[0].obj, t
    return None


class Reach:
    """The two hooks, on a host's object system."""

    def __init__(self, host):
        self.host = host
        self.pending = None                        # (PC obj, monster obj, real box) during one attack

    def install(self) -> None:
        from aesop import acts3
        rt = self.host.runtime
        ob = rt.objects
        if not ob.has_class("PC"):
            return
        ob.around[acts3.msg(rt, "hand-to-hand attack")] = self.hand_to_hand
        ob.around[acts3.msg(rt, "acquire NPC target")] = self.acquire

    def _box_offset(self) -> int:
        return self.host.runtime.objects.cls("PC").base + party3.PC_NUM

    def hand_to_hand(self, weapon, args, proceed):
        if self.pending is not None or not args:
            return proceed()
        rt = self.host.runtime
        ob = rt.objects
        who = args[0]
        if ob.class_of(who) != "PC":
            return proceed()
        from aesop import gambits3
        world = gambits3.World.of(self.host)
        pc = next((a for a in world.party if a.obj == who), None)
        if pc is None or weapon not in pc.hands:
            return proceed()
        hit = target(world, pc, pc.hands.index(weapon))
        if hit is None or hit[1] == 0:
            return proceed()                       # (EOB3's own: the front, or ahead with a reach weapon)
        S = ob.statics(who)
        at = self._box_offset()
        real = S[at]
        self.pending = (who, hit[0], real)
        S[at] = real & 1                           # (the front row of its side, for the row check)
        try:
            return proceed()
        finally:
            S[at] = real
            self.pending = None

    def acquire(self, index, args, proceed):
        p = self.pending
        if p is None or index != p[0]:
            return proceed()
        self.host.runtime.objects.statics(index)[self._box_offset()] = p[2]   # (the real box, from here on)
        return p[1]


def install(host) -> Reach:
    r = Reach(host)
    r.install()
    return r
