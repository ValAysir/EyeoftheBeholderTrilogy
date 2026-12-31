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
aesop.party3 - (EOB3 step E3-8d) EOB3's party, monsters and items, read from the VM for the
gambits. Nothing here writes.

- The party: class "PC" objects whose PC_num is 0-5 (the panel's box: 0-3 the party, 4-5 the
  NPC row; 255 = not with the party). Its statics (the PC class's own block):
  PC_num 0, h_stat 67 (2 bytes: a hand busy while & 3), inventory 81 (26 words; the hands
  are slots 16 and 20 (17 and 18 are the rings) - "use/attack request" takes the slot), quiver 133, arrows 135, name 137 (20), classes 158 (EOB2's class numbering),
  PCstat 161 (2 poisoned, 4 paralysed, 8 petrified - EOB3's unpoison / unparalyze / unpetrify),
  levels 163 (3), hpts 171, hmax 173, food 177 (0-100), magiceffects 199 (dword),
  spell_cnt 209 (200: memorised, by spell).
  At 0 hit points or below unconscious; at -10 or below dead ("die" sets -10).
- Monsters: "NPC" subclasses (entities: x 2, y 3, lvl 4); NPC's own block: NPCstat 0 (word;
  0x10 = turn undead tried), hitpts 3; a private dword at 16 whose 0x80 marks the undead
  (NPC "turn attempt" refuses the rest).
- The party's place: the kernel (object 0) statics 243-246: x, y, facing, level.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# PC's statics (from its own block)
PC_NUM, H_STAT, INVENTORY, QUIVER, ARROWS, NAME = 0, 67, 81, 133, 135, 137
CLASSES, PCSTAT, LEVELS, HPTS, HMAX, FOOD, EFFECTS, SPELL_CNT = 158, 161, 163, 171, 173, 177, 199, 209
INVENTORY_SLOTS, NAME_LEN, SPELLS = 26, 20, 200
HAND_SLOTS = (16, 20)                   # (our fix: was 17, a ring's - the off hand never acted)
POISONED, PARALYSED, PETRIFIED = 2, 4, 8
NOT_IN_PARTY = 255
BOXES = 6
# NPC's
NPCSTAT, HITPTS, NPC_FLAGS = 0, 3, 16
TURN_TRIED, UNDEAD = 0x10, 0x80
# entities'
EX, EY, ELVL, EREGION = 2, 3, 4, 5      # (region: 0-3 the square's quarters, bit 0 east, bit 1 south; 4+ all)
KERNEL_PLACE = 243


def _w(S, o, signed=True):
    return int.from_bytes(S[o:o + 2], "little", signed=signed)


@dataclass
class PC3:
    obj: int
    box: int
    name: str
    cls: int
    levels: tuple
    hp: int
    hp_max: int
    food: int
    status: int
    effects: int
    hands: tuple
    carried: list
    busy_hands: tuple                     # (a hand recovering: h_stat & 3)
    # the gambits (kept by the host between reads, by obj)
    gambits: list = field(default_factory=list)
    gambits_on: bool = True
    gambit_rest: int = 0

    @property
    def poisoned(self) -> bool:
        return bool(self.status & POISONED)

    @property
    def paralysed(self) -> bool:
        return bool(self.status & PARALYSED)

    @property
    def petrified(self) -> bool:
        return bool(self.status & PETRIFIED)

    @property
    def dead(self) -> bool:
        return self.hp <= -10

    @property
    def unconscious(self) -> bool:
        return self.hp <= 0

    @property
    def front(self) -> bool:
        return self.box < 2

    @property
    def flags(self) -> int:
        """(as EOB1/2's character: 1 = present)"""
        return 1


@dataclass
class Mon3:
    obj: int
    cls: str
    x: int
    y: int
    level: int
    hp: int
    undead: bool
    turn_tried: bool
    region: int = 4                       # (step 105: where in the square; 4+ the whole square)


def party_place(rt) -> tuple:
    """(level, x, y, facing) - the kernel's."""
    k = rt.objects.statics(0)
    x, y, facing, level = k[KERNEL_PLACE:KERNEL_PLACE + 4]
    return level, x, y, facing


HAND_TIMERS = 1                              # (dwords: a hand's recovery counted down, -1 none; 3, 4: magic's)
M_STAT = 65                                  # (bytes: resting after a cast - mage's, cleric's)


def free_stuck_hands(rt) -> int:
    """(our fix) A hand "recovering" with no time left to run stays so for ever: saves from before the
    interpreter's JSR fix hold the off hand like that. Freed; how many were."""
    ob = rt.objects
    freed, b = 0, ob.cls("PC").base
    for p in party(rt):
        S = ob.statics(p.obj)
        for h in (0, 1):
            at = b + HAND_TIMERS + 4 * h
            if S[b + H_STAT + h] & 5 and int.from_bytes(S[at:at + 4], "little", signed=True) < 0:
                S[b + H_STAT + h] &= ~5 & 0xFF
                freed += 1
    return freed


def party(rt) -> list[PC3]:
    """The party and the NPC row, in box order."""
    ob = rt.objects
    if not ob.has_class("PC"):
        return []
    base = ob.cls("PC").base
    out = []
    for i in range(len(ob.list)):
        if ob.class_of(i) != "PC":
            continue
        S = ob.statics(i)
        if S is None:
            continue
        box = S[base + PC_NUM]
        if box >= BOXES:
            continue
        inv = [_w(S, base + INVENTORY + 2 * k) for k in range(INVENTORY_SLOTS)]
        out.append(PC3(
            obj=i, box=box,
            name=bytes(S[base + NAME:base + NAME + NAME_LEN]).split(b"\0", 1)[0].decode("latin-1"),
            cls=S[base + CLASSES], levels=tuple(S[base + LEVELS:base + LEVELS + 3]),
            hp=_w(S, base + HPTS), hp_max=_w(S, base + HMAX), food=_w(S, base + FOOD),
            status=S[base + PCSTAT], effects=int.from_bytes(S[base + EFFECTS:base + EFFECTS + 4], "little"),
            hands=tuple(max(0, inv[k]) for k in HAND_SLOTS), carried=[v for v in inv if v > 0],
            busy_hands=tuple(bool(S[base + H_STAT + h] & 3) for h in (0, 1))))
    out.sort(key=lambda c: c.box)
    return out


def memorised(rt, pc: PC3, spell: int) -> int:
    """How many of EOB3 spell `spell` the character has memorised."""
    if not 0 <= spell < SPELLS:
        return 0
    S = rt.objects.statics(pc.obj)
    return S[rt.objects.cls("PC").base + SPELL_CNT + spell]


def monsters(rt, level: int | None = None) -> list[Mon3]:
    """The monsters (NPC subclasses) alive on `level` (the party's when None)."""
    ob = rt.objects
    if not ob.has_class("NPC"):
        return []
    if level is None:
        level = party_place(rt)[0]
    nb = ob.cls("NPC").base
    npc_num = ob.cls("NPC").number
    out = []
    for i in range(len(ob.list)):
        name = ob.class_of(i)
        if not name or not _is_npc(ob, ob.list[i], npc_num):
            continue
        S = ob.statics(i)
        if S is None or S[ELVL] != level:
            continue
        hp = _w(S, nb + HITPTS)
        if hp <= 0:
            continue
        flags = int.from_bytes(S[nb + NPC_FLAGS:nb + NPC_FLAGS + 4], "little")
        out.append(Mon3(obj=i, cls=name, x=S[EX], y=S[EY], level=S[ELVL], hp=hp,
                        undead=bool(flags & UNDEAD), turn_tried=bool(_w(S, nb + NPCSTAT, False) & TURN_TRIED),
                        region=S[EREGION]))
    return out


_NPC_KIN: dict = {}


def _is_npc(ob, num, npc_num) -> bool:
    """Is class `num` NPC or one of its subclasses?"""
    hit = _NPC_KIN.get((id(ob), num))
    if hit is None:
        k, hit = num, False
        while k is not None:
            if k == npc_num:
                hit = True
                break
            try:
                k = ob.cls(k).parent
            except KeyError:
                k = None
        _NPC_KIN[(id(ob), num)] = hit
    return hit


def side(pc) -> int:
    """(step 105) The character's side of the party: 0 left (even boxes), 1 right."""
    return pc.box & 1


def weapon_flags(rt, item: int) -> int:
    """(step 105) A weapon's flags as its "hand-to-hand attack" reads them (its "report" 1):
    2 or 4096 let the middle row strike ahead, 4096 the back row. 0 for no item."""
    if item <= 0 or rt.objects.lookup(item) < 0:
        return 0
    from aesop import acts3
    return rt.objects.send(item, acts3.msg(rt, "report"), [1]) & 0xFFFFFFFF


def item_kind(rt, obj: int) -> str:
    """An item's class name ("rations", "potion/extra healing"...), "" for none."""
    if obj <= 0:
        return ""
    return rt.objects.class_of(obj) or ""
