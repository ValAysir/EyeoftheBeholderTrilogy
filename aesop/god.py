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
aesop.god - (EOB3 step E3-8c) the launcher's god mode: the party takes no damage, nobody
dies, nobody starves. Guarded where the scripts write, not mended afterwards:
- a PC's hit points (`hpts`) and food (`food`) can't drop - a store that would lower them is
  dropped (raising them - healing, eating, a new level - goes through);
- "die" sent to a PC does nothing (it would set hit points -10, food 0 and the status 0).
Installed per launch on the VM (its static stores) and the object system (its sends); a
game without god mode pays nothing.
"""
from __future__ import annotations

import struct

PC_CLASS = "PC"
DIE = 55                        # EOB3's message "die"
HPTS, FOOD = 171, 177           # the PC class's own statics (words): hit points, food
_S16 = struct.Struct("<h")


def install(vm, objects) -> bool:
    """God mode on this launch's VM and objects; False when EOB3's PC class isn't there."""
    if not objects.has_class(PC_CLASS):
        return False
    pc = objects.cls(PC_CLASS)
    pc_num = pc.number
    size = objects.static_size(PC_CLASS)
    guarded = (pc.base + HPTS, pc.base + FOOD)
    plain_store = type(vm)._sstore
    plain_send = objects.send
    known: dict[int, int] = {}                  # id(statics) -> its object index (verified on use)

    def is_pc(S) -> bool:
        if S is None or len(S) != size:
            return False
        i = known.get(id(S))
        if i is not None and i < len(objects.list) and objects._statics[i] is S \
                and objects.list[i] == pc_num:
            return True
        for i, n in enumerate(objects.list):
            if n == pc_num and objects._statics[i] is S:
                known[id(S)] = i
                return True
        return False

    def store(S, off, kind, value):
        width = (1, 2, 4)[kind]
        hit = [g for g in guarded if off < g + 2 and g < off + width]
        if not hit or not is_pc(S):
            return plain_store(S, off, kind, value)
        keep = [(g, bytes(S[g:g + 2]), _S16.unpack_from(S, g)[0]) for g in hit]
        plain_store(S, off, kind, value)
        for g, raw, old in keep:
            if _S16.unpack_from(S, g)[0] < old:
                S[g:g + 2] = raw                # (a drop: not taken)

    def send(index, message, args):
        if message == DIE and 0 <= index < len(objects.list) and objects.list[index] == pc_num:
            return 0
        return plain_send(index, message, args)

    vm._sstore = store
    objects.send = send
    return True


def uninstall(vm, objects) -> None:
    """God mode off again (the camp's Preferences)."""
    vm.__dict__.pop("_sstore", None)
    objects.__dict__.pop("send", None)
