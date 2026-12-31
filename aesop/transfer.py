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
functions; the offsets and the EOB item type -> EOB3 item class table are Thirdeye's (apps/thirdeye/savegame/transfer.cpp, GPLv3), whose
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

# (our fix) Every item keeps its place: EOB's inventory slot -> EOB3's body slot (16 and 20 the
# hands, 0-13 the pack, 21-23 the belt, 17-18 the rings). Thirdeye's rebuildPlacement sorts them
# by kind instead: a spell book or holy symbol in hand went to the belt, a spare dagger took the
# hand, and with the pack and belt full the last things were dropped.
PLACE_OF = {0: 16, 1: 20, **{i: i - 2 for i in range(2, 16)}, 17: 14, 18: 15, 19: 25, 20: 24, 21: 19,
            22: 21, 23: 22, 24: 23, 25: 17, 26: 18}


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
        """EOB3 body slot -> the character's inventory slot (-1 none). Only items xfer's
        scripts can make: EOB2's own (keys, gems, the Medusa Shield...) stay behind."""
        at = [-1] * INV_SLOTS
        for inv, slot in PLACE_OF.items():
            rec = self._item_record(self._item_id(pc, inv))
            if rec is not None and (rec[4] in ITEM_CLASSES or rec[4] in CARRIED_TYPES):
                at[slot] = inv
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
        if inv < 0:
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
