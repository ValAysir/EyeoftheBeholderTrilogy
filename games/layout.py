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

"""(trilogy build, E9) SaveLayout: where everything sits in a game's
original save file (ScummVM's saveAsOriginalSaveFile / importOriginalSaveFile,
DOS, little-endian). Each game's tables hold one (T.SAVE_LAYOUT). No imports
from the rest of the game, so the tables can use it."""

from __future__ import annotations

from dataclasses import dataclass

ITEM_SIZE = 14                  # an item record (both games)


@dataclass(frozen=True)
class SaveLayout:
    header: int                 # bytes of save name at the start (EOB2 20)
    char_size: int              # a character record
    hp16: bool                  # hit points 16-bit (EOB2) or 8-bit (EOB1)
    spell_bytes: int            # bytes of each spell book (EOB1 5 x 6; EOB2 80)
    raw_effect_flags: bool      # effect flags written as they are (EOB2); EOB1 writes 0
    has_sub: bool               # the current sub-level after the level (EOB2)
    flags32: bool               # temp-data and party-effect flags 32-bit (EOB2); EOB1 16-bit + 16-bit 0
    script_pad: bool            # a zero byte and "prevent rest" before the flags (EOB2);
                                # without it, flag 17 follows the flags on its own (EOB1)
    num_flags: int              # script flags written in a row (EOB1 12, EOB2 18)
    items: int                  # item records
    levels: int                 # level records
    level_part: int             # a level record
    monster_size: int           # a monster record (EOB1 28, EOB2 30)
    walls_of_force: int         # wall-of-force records after the monsters, 6 bytes each (EOB2 5)
    tail: int                   # the preferences and item types 51-56 at the end (99)
    keep_unknown: bool = False  # (our addition) what we don't model - each character's 4 unused bytes,
                                # the original's packed walls of an unchanged level - written back as
                                # loaded, so an original file round-trips (EOB2; EOB1 keeps its bytes as before)

    def char_pad_offset(self) -> int:
        """The 4 bytes after a character's experience (ScummVM writes 0 there)."""
        return 51 + (2 if self.hp16 else 0)

    def party_size(self) -> int:
        """Level, (sub,) block, facing, hand; the temp-data and effect flags."""
        return (5 if self.has_sub else 4) * 2 + (8 if self.flags32 else 4)

    def script_size(self) -> int:
        return (2 if self.script_pad else 0) + 4 * self.num_flags + (0 if self.script_pad else 4)

    def size(self) -> int:
        return (self.header + 6 * self.char_size + self.party_size() + self.script_size()
                + self.items * ITEM_SIZE + self.levels * self.level_part + self.tail)
