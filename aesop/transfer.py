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
aesop.transfer - (EOB3 step E3-6) the party transfer file, as EYE.C's player_attrib /
item_attrib read it.

EYE.RES's `xfer` object (class 1380) builds the party - four PC objects and their items -
from one file in Eye of the Beholder II's save layout (46,891 bytes): the original
CHGEN.EXE's CHARGEN\\CREATE.SAV ("Gather a New Party") or an EOB2 save CHARCOPY.EXE put
in place as TRANSFER.SAV ("Summon the Heroes of Darkmoon"). There's no source for those
functions; the offsets, the EOB item type -> EOB3 item class table and where each item
goes on the body are Thirdeye's (apps/thirdeye/savegame/transfer.cpp, GPLv3), whose
reverse engineering they are.

  player_attrib(pc, attr, size): `size` bytes at 20 + pc * 345 + attr (attr 2 is the name)
  item_attrib(pc, slot, attr):   the item worn in EOB3 body slot `slot` - attr 0 its flags,
                                 1 its EOB item type (-1 for none), 2 its value (signed)

The character's own inventory is 27 words at record offset 219 (item ids); an item's
14-byte record is at ITEMS_OFFSET + id * 14 (the EOB2 save's item table).
"""
from __future__ import annotations

import struct

PC_BASE = 0x16 - 2          # a character record's byte 0 is attr 0 (the name is at attr 2)
PC_STRIDE = 345
INV_OFFSET = 219            # the inventory's words, after the record's 2-byte lead
INV_SLOTS = 26              # EOB3's body slots (item_attrib's `slot`)
EOB_SLOTS = 27              # EOB1/2's inventory: 0-1 hands, 2-15 pack, 16 quiver, ... 25-26 rings
QUIVER = 16                 # EOB's quiver: its arrows come over by arrow_count, not as an item
CARRIED_TYPES = (34, 35, 39, 46, 47, 48)     # (final review) types xfer's own CASE table makes -
                                             # scrolls, potions, wands... - carried, the script decides
ITEM_SIZE = 14
ITEMS_OFFSET = 20 + 6 * PC_STRIDE + 18 + 74    # after six records, the party block and the script flags

# Thirdeye's table123Lookup: EOB item type -> EOB3 item class (the xfer object's own
# table123 maps the same types to the objects it creates).
ITEM_CLASSES = {
    0: 1323, 1: 1324, 2: 1325, 5: 1326, 7: 1327, 9: 1328, 10: 1329, 11: 1330, 12: 1331,
    13: 1332, 14: 1333, 15: 1334, 16: 1335, 18: 1336, 19: 1337, 20: 1338, 21: 1339,
    22: 1340, 24: 1341, 25: 1342, 27: 1343, 28: 1344, 29: 1345, 30: 1346, 31: 1347,
    32: 1348, 41: 1349, 42: 1350, 43: 1351, 44: 1352, 45: 1353, 50: 1354, 59: 1355, 60: 1356,
}

# Thirdeye's categoryForClass -> the EOB3 body slots tried, in order (rebuildPlacement)
_WEAPON = (1323, 1324, 1325, 1326, 1328, 1329, 1330, 1331, 1332, 1354, 1356, 1327, 1333)
_PLACES = {
    **{c: (16, 20) for c in _WEAPON},
    1353: (16,),                                     # two-handed: blocks the other hand too
    **{c: (14,) for c in (1337, 1338, 1340, 1341, 1342, 1349)},
    1339: (25,), 1343: (20, 16), 1348: (19,), 1350: (17, 18), 1351: (15,),
    1352: (24,), 1355: (24,),
}
_CARRIED = (21, 22, 23)
_BLOCKED = 99               # a slot held by a two-handed weapon's other hand (no inventory slot)


class TransferFile:
    def __init__(self, data: bytes) -> None:
        self.data = bytes(data)
        present = [i for i in range(6) if len(self.data) > PC_BASE + i * PC_STRIDE + 1
                   and self.data[PC_BASE + i * PC_STRIDE + 1] & 1]
        self._order = (present[:4] + [-1] * 4)[:4]   # the first four present (a dropped one skipped)
        self._places = [self._placement(pc) for pc in range(4)]

    # ---- reading ----
    def player_attrib(self, pc: int, attr: int, size: int) -> int:
        if not 0 <= pc < 4 or attr < 0 or size not in (1, 2, 4) or self._order[pc] < 0:
            return 0
        off = PC_BASE + self._order[pc] * PC_STRIDE + attr
        raw = self.data[off:off + size].ljust(size, b"\0")
        return struct.unpack("<i", raw)[0] if size == 4 else int.from_bytes(raw, "little")

    def _item_id(self, pc: int, inv: int) -> int:
        if not 0 <= pc < 4 or self._order[pc] < 0:
            return 0
        off = PC_BASE + 2 + self._order[pc] * PC_STRIDE + INV_OFFSET + inv * 2
        if off + 2 > len(self.data):
            return 0
        return struct.unpack_from("<H", self.data, off)[0]

    def _item_record(self, item_id: int) -> bytes | None:
        if item_id <= 0:
            return None
        r = ITEMS_OFFSET + item_id * ITEM_SIZE
        return self.data[r:r + ITEM_SIZE] if r + ITEM_SIZE <= len(self.data) else None

    def _placement(self, pc: int) -> list[int]:
        """EOB3 body slot -> the character's inventory slot (-1 none; _BLOCKED: the
        other hand of a two-handed weapon) - Thirdeye's rebuildPlacement."""
        at = [-1] * INV_SLOTS
        if not self.data:
            return at
        for inv in range(EOB_SLOTS):
            if inv == QUIVER:
                continue
            rec = self._item_record(self._item_id(pc, inv))
            if rec is None:
                continue
            cls = ITEM_CLASSES.get(rec[4])
            if cls is None and rec[4] not in CARRIED_TYPES:
                continue
            target = next((s for s in _PLACES.get(cls, _CARRIED) if at[s] < 0), -1)
            if cls == 1353 and target == 16:
                at[20] = _BLOCKED
            if target < 0:
                target = next((s for s in range(14) if at[s] < 0), -1)
            if target >= 0:
                at[target] = inv
        return at

    def arrow_count(self, pc: int) -> int:
        """The arrows in the character's quiver: its item and the ring its next links make."""
        first = self._item_id(pc, QUIVER)
        n, cur = 0, first
        while cur > 0 and n < 600:
            rec = self._item_record(cur)
            if rec is None:
                break
            n += 1
            cur = struct.unpack_from("<h", rec, 8)[0]
            if cur == first:
                break
        return n

    def placement(self, pc: int) -> list[int]:
        return list(self._places[pc]) if 0 <= pc < 4 else [-1] * INV_SLOTS

    def item_attrib(self, pc: int, slot: int, attr: int) -> int:
        none = -1 if attr == 1 else 0
        if not 0 <= pc < 4 or not 0 <= slot < INV_SLOTS:
            return none
        inv = self._places[pc][slot]
        if inv < 0 or inv == _BLOCKED:
            return none
        rec = self._item_record(self._item_id(pc, inv))
        if rec is None:
            return none
        if attr == 0:
            return rec[2]
        if attr == 1:
            return rec[4]
        if attr == 2:
            return struct.unpack("<b", rec[13:14])[0]
        return 0
