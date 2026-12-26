# Eye of the Beholder clone in Python
# Copyright (C) 2026 The EOB Python clone authors
#
# Portions of this file are based on ScummVM's kyra engine
# (https://www.scummvm.org), Copyright (C) the ScummVM Team, licensed
# under the GNU General Public License version 3 or later.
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
items.py - Every item in the game: its data and where it is.

Data files (inside the EOBDATA*.PAK archives):

    ITEM.DAT       u16 count, then 14 bytes per item:
                     u8 unidentified name, u8 identified name, u8 flags,
                     s8 icon, s8 type, s8 position, s16 square,
                     s16 next, s16 prev, u8 level, s8 value
                   then u16 count and 35-byte item names.
    ITEMTYPE.DAT   u16 count, then 16 bytes per type: inventory and hand
                   slot flags, armour class, allowed classes, hands needed,
                   damage dice vs small / large, extra properties.

The item table is global: an item is "somewhere" (level + square +
position) or carried. Positions within a square: 0-3 = the four floor
quadrants (0 NW, 1 NE, 2 SW, 3 SE), 4-7 = the same while flying, 8 = in a
wall niche. Free table entries have square -1.

Like the original, each square's items form a ring (next/prev links); the
ring's entry point decides what you pick up first and what's drawn on top.
The ring functions below follow the original's exactly, so scripts that
count or move items behave the same.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field

FREE = -1                 # square value of an unused table entry
MAX_ITEMS = 500           # EOB1's item table (what its saves hold)
POS_NICHE = 8
FLAG_IDENTIFIED = 0x40

# English strings from the original.
TAKEN = " taken."
MSG_CANT_PUT = "You can't put that item there."
MSG_TOO_LARGE = "The item is too large to fit."
_CURSED = "Cursed {} {}"
# (our addition) The spells' temporary weapons (items 11-16) have no name of their own (name 0:
# EOB2's "Mouse Pointer"): named after the spell, by their icon (spells._create_magic_weapon).
SPELL_WEAPON_NAMES = {82: "Shocking Grasp", 83: "Vampiric Touch", 84: "Flame Blade"}
_MAGIC = ("Mage Scroll", "Cleric Scroll", "Ring", "Potion", "Wand")
_RINGS = ("Adornment", "Wizardry", "Sustenance", "Feather Fall")
_POTIONS = ("Giant Strength", "Healing", "Extra Healing", "Poison", "Vitality",
            "Speed", "Invisibility", "Cure Poison")
_WANDS = ("Stick", "Lightning", "Frost", "Curing", "Fireball", "Silvias", "Magic Missile")


@dataclass
class Item:
    name_unid: int
    name_id: int
    flags: int
    icon: int
    type: int
    pos: int
    block: int
    next: int
    prev: int
    level: int
    value: int


@dataclass
class ItemType:
    inv_flags: int
    hand_flags: int
    armor_class: int
    allowed_classes: int
    hands: int
    dmg_small: tuple[int, int, int]      # dice, sides, bonus
    dmg_large: tuple[int, int, int]
    unk: int
    extra: int                           # low 7 bits: kind (potion, ring, wand...)


@dataclass
class ItemWorld:
    items: list[Item]
    names: list[str]
    types: list[ItemType]
    queues: dict[int, int] = field(default_factory=dict)   # square -> ring entry (current level)
    level: int = 0
    changes: int = 0          # bumped on every change, so views know to redraw
    # Items a character threw or shot as an attack, waiting to be walked
    # over: item -> (the Character, where it came from). (Our addition; see
    # inventory.return_thrown_items.)
    returning: dict = field(default_factory=dict)
    # (our addition) An item's own names where this game's list hasn't got them (an EOB1 item
    # transferred: the Plate Mail of Great Beauty): item -> (unidentified, identified, either
    # None). The item's record keeps this game's names for its kind (the original's save
    # stays valid); our save's extras keep these (item_names).
    own_names: dict = field(default_factory=dict)

    # -- Loading ---------------------------------------------------------------------

    @classmethod
    def parse(cls, item_dat: bytes, type_dat: bytes) -> "ItemWorld":
        (n,) = struct.unpack_from("<H", item_dat, 0)
        items = [Item(*struct.unpack_from("<BBBbbbhhhBb", item_dat, 2 + i * 14)) for i in range(n)]
        p = 2 + n * 14
        (m,) = struct.unpack_from("<H", item_dat, p)
        names = [item_dat[p + 2 + i * 35:p + 2 + (i + 1) * 35].split(b"\0")[0].decode("cp437")
                 for i in range(m)]
        (k,) = struct.unpack_from("<H", type_dat, 0)
        types = []
        for i in range(k):
            v = struct.unpack_from("<HHbbbbbbbbbBH", type_dat, 2 + i * 16)
            types.append(ItemType(v[0], v[1], v[2], v[3], v[4], v[5:8], v[8:11], v[11], v[12]))
        return cls(items, names, types)

    def enter_level(self, level: int) -> None:
        """Build the square rings for a level from the table, as the original
        does on every level load (in table order)."""
        self.changes += 1
        self.level = level
        self.queues = {}
        for i, it in enumerate(self.items):
            if i and it.level == level and it.block > 0:
                self.place(i, it.block & 0x3FF, it.pos)

    # -- Rings ------------------------------------------------------------------------
    # A ring is identified by its entry item ("head"). Squares keep theirs in
    # self.queues; a character's quiver keeps its head in inventory slot 16.

    def ring_insert(self, head: int, item: int, block: int, pos: int) -> int:
        """Add an item to a ring; returns the new head (original setItemPosition)."""
        self.changes += 1
        if not item:
            return head
        it = self.items[item]
        it.pos, it.block = pos, block
        it.level = 0xFF if block < 0 else self.level
        if not head:
            it.next = it.prev = item
        else:
            h = self.items[head]
            hn = self.items[h.next]
            it.prev = hn.prev
            it.next = h.next
            hn.prev = item
            h.next = item
        return item

    def ring_take(self, head: int, pos: int, item: int = -1) -> tuple[int, int]:
        """Remove the first item at `pos` (or a specific item) from a ring.
        Returns (item taken or 0, new head) (original getQueuedItem)."""
        if not head:
            return 0, 0
        o = head
        while True:
            it = self.items[o]
            if (item == -1 and it.pos == pos) or item == o:
                self.changes += 1
                self.items[it.next].prev = it.prev
                self.items[it.prev].next = it.next
                new_head = head
                if o == new_head:
                    new_head = it.prev
                if o == new_head:                    # it was the only one
                    new_head = 0
                it.next = it.prev = it.block = 0
                it.level = 0
                return o, new_head
            o = it.prev
            if o == head:
                return 0, head

    def ring_items(self, head: int) -> list[int]:
        """Items of a ring from its head, in the original's (prev) order."""
        if not head:
            return []
        out, o = [], head
        while True:
            out.append(o)
            o = self.items[o].prev
            if o == head or len(out) > len(self.items):
                break
        return out

    # -- Squares of the current level -------------------------------------------------------

    def place(self, item: int, block: int, pos: int) -> None:
        """Put an item on a square of the current level."""
        if item:
            self.queues[block] = self.ring_insert(self.queues.get(block, 0), item, block, pos)

    def take(self, block: int, pos: int, item: int = -1) -> int:
        """Remove and return an item from a square: the first at `pos`, or a
        specific item id. 0 if none."""
        taken, self.queues[block] = self.ring_take(self.queues.get(block, 0), pos, item)
        return taken

    def ring(self, block: int, start_next: bool = False) -> list[int]:
        """Items on a square in ring order (prev direction from the entry,
        or next direction starting after it, as used for drawing)."""
        head = self.queues.get(block, 0)
        if not head:
            return []
        if not start_next:
            return self.ring_items(head)
        out = []
        if start_next:
            first = o = self.items[head].next
            while True:
                out.append(o)
                o = self.items[o].next
                if o == first:
                    break
        else:
            o = head
            while True:
                out.append(o)
                o = self.items[o].prev
                if o == head:
                    break
        return out

    def count(self, block: int, item_id: int = -1, type_: int = -1, count: bool = True,
              include_flying: bool = True) -> int:
        """Count matching items on a square, or (count=False) return the first
        match's id (original countQueuedItems)."""
        res = 0
        for o in self.ring(block):
            it = self.items[o]
            if item_id != -1 or type_ != -1:
                if ((item_id != -1) or type_ != it.type) and ((type_ != -1) or item_id != o):
                    continue
            if not include_flying and 3 < it.pos < 8:
                continue
            if not count:
                return o
            res += 1
        return res

    def delete_on_block(self, block: int, type_: int = -1) -> None:
        """Remove items (of a type, or all) from a square (original deleteBlockItem)."""
        keep = []
        for o in self.ring(block):
            it = self.items[o]
            if type_ == -1 or it.type == type_:
                it.block, it.level, it.next, it.prev = FREE, 0, 0, 0
            else:
                keep.append(o)
        self.queues[block] = 0
        for o in keep:                       # re-added in the order the original visits them
            it = self.items[o]
            it.next = it.prev = 0
            self.place(o, block, it.pos)

    def duplicate(self, item: int) -> int:
        """Copy a template item into a free table entry (original duplicateItem)."""
        if not 0 <= item < len(self.items) or self.items[item].block == FREE:
            return 0
        src = self.items[item]
        copy = Item(**vars(src))
        for i in range(1, len(self.items)):
            if self.items[i].block == FREE:
                self.items[i] = copy
                self.returning.pop(i, None)
                return i
        from games import T
        limit = getattr(T, "MAX_ITEMS", MAX_ITEMS)  # (trilogy build: each game's table - EOB2's holds 600)
        if len(self.items) >= limit:           # (the table is full: a save couldn't hold more)
            print(f"[items] the item table is full ({limit}); item {item} not copied")
            return 0
        self.items.append(copy)
        return len(self.items) - 1

    def free(self, item: int) -> None:
        self.changes += 1
        self.returning.pop(item, None)
        self.own_names.pop(item, None)          # (a freed number's next item isn't this one)
        it = self.items[item]
        it.block, it.level, it.next, it.prev = FREE, 0, 0, 0

    def identify_block(self, block: int) -> None:
        self.changes += 1
        for o in self.ring(block):
            self.items[o].flags |= FLAG_IDENTIFIED

    # -- Names ------------------------------------------------------------------------

    def name(self, item: int) -> str:
        """The item's name as the game shows it (identified items name
        their enchantment, potion, ring or wand)."""
        it = self.items[item]
        if 10 < item < 18 and it.name_unid == 0 and it.icon in SPELL_WEAPON_NAMES:
            return SPELL_WEAPON_NAMES[it.icon]
        unid = self.names[it.name_unid] if it.name_unid < len(self.names) else "?"
        ident = self.names[it.name_id] if it.name_id < len(self.names) else ""
        own = self.own_names.get(item)
        if own:
            unid, ident = own[0] or unid, own[1] or ident
        kind = self.types[it.type].extra & 0x7F if 0 <= it.type < len(self.types) else 0
        if kind in (9, 10) and not ident:    # (our addition: scrolls say what they hold)
            return self.scroll_name(item)
        if not it.flags & FLAG_IDENTIFIED:
            return unid
        if ident:
            return ident
        kind = self.types[it.type].extra & 0x7F if 0 <= it.type < len(self.types) else 0
        v = it.value
        if kind <= 3:
            return unid if v == 0 else (_CURSED.format(unid, v) if v < 0 else f"{unid} +{v}")
        if kind == 14 and 0 < v <= len(_POTIONS):
            return f"{_MAGIC[3]} of {_POTIONS[v - 1]}"
        if kind == 16 and 0 <= v < len(_RINGS):
            return f"{_MAGIC[2]} of {_RINGS[v]}"
        if kind == 18 and 0 <= v < len(_WANDS):
            return f"{_MAGIC[4]} of {_WANDS[v]}"
        if kind in (9, 10):                  # (our addition: a scroll names its spell, read or not)
            return self.scroll_name(item)
        return unid

    def scroll_name(self, item: int) -> str:
        """"Mage Scroll of Fireball" (as Eye of the Beholder 2 names them)."""
        import string
        import spells
        it = self.items[item]
        cleric = (self.types[it.type].extra & 0x7F) == 10
        import games
        index = it.value if games.current().rules.spells_v2 else it.value + (spells.CLERIC_OFFSET if cleric else 0)
        spell = spells.SPELLS[index].name if 0 < it.value and index < len(spells.SPELLS) else ""
        kind = _MAGIC[1 if cleric else 0]
        return f"{kind} of {string.capwords(spell)}" if spell else kind


def load_items(data_dir) -> ItemWorld:
    from assets import read_game_file
    item_dat = read_game_file(data_dir, "ITEM.DAT")
    type_dat = read_game_file(data_dir, "ITEMTYPE.DAT")
    if item_dat is None or type_dat is None:
        raise FileNotFoundError("ITEM.DAT / ITEMTYPE.DAT not found")
    return ItemWorld.parse(item_dat, type_dat)
