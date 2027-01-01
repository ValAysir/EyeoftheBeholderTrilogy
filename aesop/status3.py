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
aesop.status3 - (our addition, as EOB1/2's statusicons.py) which status icons an EOB3 character has on
the portrait: the same pictures, order and kinds (Spells.xlsx), from EOB3's own state.

Debuffs: poisoned, paralyzed, petrified (the character's status), starving, unconscious, cursed (an item
in hand or worn that can't be let go: W:itmflags 1024), energy_drain (levels or strength lost; EOB3 only -
EOB1/2 have the picture but no such thing). Buffs: the spells running on the character or the party,
potions too (EOB3 casts them as spells of its own, numbered past the cleric's list).
No Pygame here.
"""
from __future__ import annotations

from aesop import gambits3, iteminfo3, party3
from statusicons import layout  # noqa: F401 (the row along the portrait's foot: the same)

CURSED, FREE = 1024, 0x20000                     # (an item's own flags; its "report" 1: EOB3 lets it go anyway)
IN_USE = 14                                      # the inventory's slots from here on: hands and body
# a running spell, (cleric's, its number in the list) -> its icon
MAGE, CLERIC = False, True
BUFFS = {
    (MAGE, 0): "ac", (MAGE, 4): "ac",                                    # Armor, Shield
    (CLERIC, 4): "ac", (CLERIC, 36): "ac", (CLERIC, 22): "ac",           # Protection from Evil, its 10', Vestment
    (CLERIC, 0): "hit_roll", (CLERIC, 24): "hit_roll", (CLERIC, 10): "hit_roll",     # Bless, Prayer, Aid
    (MAGE, 22): "haste", (CLERIC, 72): "haste",                          # Haste, the potion of speed
}
BUFF_ORDER = ("ac", "hit_roll", "haste")


def _cursed(rt, pc) -> bool:
    ob = rt.objects
    b = ob.cls("items").base
    return any(iteminfo3.alive(rt, i) and int.from_bytes(ob.statics(i)[b:b + 2], "little") & CURSED
               and not iteminfo3.ask(rt, i, iteminfo3.FLAGS) & FREE for i in iteminfo3.inventory(rt, pc)[IN_USE:])


def _drained(rt, pc) -> bool:
    S, c = rt.objects.statics(pc.obj), rt.objects.cls("PC")
    levels, strength = c.base + c.public["B:lost_levels"], c.base + c.public["B:lost_str"]
    return any(S[levels:levels + 3]) or bool(S[strength])


def icons_for(rt, pc, running) -> list:
    """The icon names for a character, debuffs then buffs (none for the dead)."""
    if pc.dead:
        return []
    out = [name for name, on in (
        ("poisoned", pc.poisoned), ("paralyzed", pc.paralysed), ("petrified", pc.petrified),
        ("starving", pc.food <= 0), ("unconscious", pc.unconscious), ("cursed", _cursed(rt, pc)),
        ("energy_drain", _drained(rt, pc))) if on]
    buffs = {BUFFS.get((r.cleric, r.index)) for r in running if r.recipient in (-1, pc.obj)}
    return out + [name for name in BUFF_ORDER if name in buffs]


def icons(rt) -> dict:
    """The party's: {box: [names]}"""
    running = gambits3.running(rt)
    return {p.box: icons_for(rt, p, running) for p in party3.party(rt)}
