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
aesop.thrown3 - (our addition, as EOB1/2's inventory.return_thrown_items) thrown items coming
back in EOB3: what a character throws or shoots as an attack goes back to them when the party
walks onto the square it lies on - to the hand it left, arrows to the quiver, else the belt or
the pack. Things thrown by clicking the view stay where they fall, and so does everything that
was never thrown.

EOB3 sends "launch from inventory" to an item leaving a hand or the quiver for an attack (its
`place` is still the character then) - that's what marks it here. Coming back is what EOB3 does
when an item is taken from the floor and put in a slot. The marks are kept beside a save
(savefiles.save_returning).
"""
from __future__ import annotations

from aesop import acts3, party3

PLACE, NEXT, PREV = 0, 6, 8                  # entities' statics (words): owner or -1, the floor's list
LYING, HELD = -1, -2                          # place: on a square, on the pointer (-3: in flight)
QUIVER_SLOT = -1
BELT, PACK = (21, 22, 23), tuple(range(14))
TAKEN_EVENT = 41                              # (EOB3 posts it when an item is taken off the floor)
S_RETURNED = "{} gets the {} back."
S_RETURNED_MANY = "{} gets {} {}s back."


def _put(S, at: int, value: int) -> None:
    S[at:at + 2] = (value & 0xFFFF).to_bytes(2, "little")


class Thrown:
    def __init__(self, host) -> None:
        self.host = host
        self.marks: dict[int, tuple] = {}     # item -> (PC object, slot or QUIVER_SLOT, its class)
        self.square = None                    # where the party stood when last looked at
        self._on = None

    def install(self) -> None:
        """Watch the running program's launches (each program start has its own objects)."""
        ob = self.host.runtime.objects
        if self._on is ob:
            return
        self._on = ob
        ob.around[acts3.msg(self.host.runtime, "launch from inventory")] = self._launched

    def _launched(self, item, args, proceed):
        rt = self.host.runtime
        ob = rt.objects
        owner = party3._w(ob.statics(item), PLACE)
        slot = QUIVER_SLOT
        if owner >= 0 and ob.class_of(owner) == "PC":
            S, base = ob.statics(owner), ob.cls("PC").base + party3.INVENTORY
            slot = next((k for k in range(party3.INVENTORY_SLOTS) if party3._w(S, base + 2 * k) == item), QUIVER_SLOT)
            self.marks[item] = (owner, slot, ob.class_of(item))
        return proceed()

    # ---- coming back ----
    def tick(self) -> None:
        h = self.host
        place = h._party()
        if place is None:
            return
        self.install()
        square = place[:3]
        if not self.marks or self.square is None:
            self.square = square
            return
        if square == self.square:
            return
        from aesop import gambits3
        if gambits3.busy(h):
            return                                # (looked at once the step's scripts are done)
        self.square = square
        self._arrive(square)

    def _arrive(self, square) -> None:
        rt = self.host.runtime
        ob = rt.objects
        party = {p.obj: p for p in party3.party(rt)}
        got: dict = {}
        for item, (owner, slot, cls) in list(self.marks.items()):
            if ob.lookup(item) < 0 or ob.class_of(item) != cls:
                del self.marks[item]              # (broken, used up)
                continue
            S = ob.statics(item)
            at = party3._w(S, PLACE)
            if at == HELD or (at >= 0 and ob.class_of(at) == "PC") or owner not in party:
                del self.marks[item]              # (taken by hand; its owner has left)
                continue
            if at != LYING or (S[party3.ELVL], S[party3.EX], S[party3.EY]) != tuple(square):
                continue
            to = self._slot_for(owner, slot, item)
            if to is None:
                continue                          # (no room: it waits there)
            self._give(owner, to, item)
            del self.marks[item]
            key = (party[owner].name, cls)
            got[key] = got.get(key, 0) + 1
        if not got:
            return
        kernel, base = ob.statics(0), ob.cls("kernel").base
        for obj in {o.obj for o in party.values()}:
            ob.send(obj, acts3.msg(rt, "reset hand flags"), [])
        for p in party.values():
            kernel[base + 250] |= 1 << p.box      # (plr_update: every box drawn again)
        ob.send(0, acts3.msg(rt, "refresh players"), [])
        ob.send(0, acts3.msg(rt, "draw view"), [])
        for (name, cls), n in got.items():
            self.host._log(S_RETURNED.format(name, cls) if n == 1 else S_RETURNED_MANY.format(name, n, cls))
        rt.screen.dirty = True

    def _inventory(self, owner: int) -> list[int]:
        ob = self.host.runtime.objects
        S, base = ob.statics(owner), ob.cls("PC").base + party3.INVENTORY
        return [party3._w(S, base + 2 * k) for k in range(party3.INVENTORY_SLOTS)]

    def _slot_for(self, owner: int, slot: int, item: int) -> int | None:
        """The place it left if that's free and still allowed, else the belt, else the pack."""
        if slot == QUIVER_SLOT:
            return QUIVER_SLOT
        inv = self._inventory(owner)
        for k in (slot,) + BELT + PACK:
            if inv[k] < 0 and (k in PACK or self._allowed(item, owner, k)):
                return k
        return None

    def _allowed(self, item: int, owner: int, slot: int) -> bool:
        """EOB3's own rule for the slot ("qualify inventory slot"), its complaint not shown."""
        rt = self.host.runtime
        scr = rt.screen
        shown, scr.print_text = scr.print_text, lambda *a, **k: None
        sound, rt.rt_sound_effect = rt.rt_sound_effect, lambda *a, **k: 0
        try:
            return bool(rt.objects.send(2004, acts3.msg(rt, "qualify inventory slot"), [item, owner, slot]))
        finally:
            scr.print_text, rt.rt_sound_effect = shown, sound

    def _give(self, owner: int, slot: int, item: int) -> None:
        rt = self.host.runtime
        ob = rt.objects
        ob.send(item, acts3.msg(rt, "remove"), [])             # (off the square: its plates and scripts told)
        rt.rt_post_event([item, TAKEN_EVENT, item])
        S, I, base = ob.statics(owner), ob.statics(item), ob.cls("PC").base
        _put(I, PLACE, owner)
        if slot == QUIVER_SLOT:
            _put(I, PREV, -1)
            _put(I, NEXT, party3._w(S, base + party3.QUIVER))
            _put(S, base + party3.QUIVER, item)
            _put(S, base + party3.ARROWS, party3._w(S, base + party3.ARROWS) + 1)
        else:
            _put(S, base + party3.INVENTORY + 2 * slot, item)

    # ---- saves ----
    def to_json(self) -> dict:
        return {str(k): list(v) for k, v in self.marks.items()}

    def restore(self, data) -> None:
        self.marks, self.square = {}, None
        for k, v in (data or {}).items():
            try:
                self.marks[int(k)] = (int(v[0]), int(v[1]), str(v[2]))
            except (ValueError, TypeError, IndexError):
                continue
