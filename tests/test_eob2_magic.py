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

"""(trilogy build) Step E5: EOB2's spells cast the way a player casts them, as
test_magic.py does for EOB1 - memorised, the book opened from the hand, the
level's tab, the spell's line, a character for those that ask - every spell
on the six pages, by a 12th-level mage or cleric beside level 4's first
monster group. Skips without EOB2_DATA."""
from _env import SRC, DATA, OUT, DATA2  # (paths: see _env.py)
import sys

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


if not DATA2:
    print("skipped: EOB2_DATA isn't set")
    print("FAILS:", fails)
    sys.exit(0)

import games
import actions
import spells
import stress
from party import CLASS_TYPES

games.select("eob2")
try:
    T = games.T
    cast, missing, used = [], [], []
    for book_type, names, levels in ((0, T.MAGE_LIST, T.MAGE_LEVELS), (1, T.CLERIC_LIST, T.CLERIC_LEVELS)):
        for n in range(1, len(names)):
            page = levels[n - 1] - 1
            if (book_type, n) == (1, 29):
                page = 0                            # (Turn Undead: level 0, always in slot 0)
            if not names[n] or not 0 <= page < T.BOOK_PAGES:
                continue
            g, group = stress.fight_setup(DATA2, 4, 0, 0)
            kind = 2 if book_type else 1
            ci = next(i for i, c in enumerate(g.party) if c.present and kind in CLASS_TYPES[c.cls])
            c = g.party[ci]
            c.levels[CLASS_TYPES[c.cls].index(kind)] = 12
            c.disabled_slots = 0
            slots = c.cleric_spells if book_type else c.mage_spells
            slots[:] = [0] * 80
            slots[page * 10] = n
            hand = next(i for i, it in enumerate(g.items.items)
                        if i and it.block != -1 and g.items.types[it.type].extra & 0x7F == (6 if book_type else 5))
            c.inventory[1] = g.items.duplicate(hand)
            c.inventory[0] = 0                      # (a free hand: shocking grasp and the like need one)
            actions.use_hand(g, ci, 1)
            spells.click_tab(g, page)
            before = len(g.messages)
            spells.click_line(g, 0)
            if g.book is not None and g.book.casting:
                spells.choose_target(g, ci)
            for _ in range(20):
                g.update(55)
            said = [m for m in g.messages[before:] if " casts " in m]
            (cast if said else missing).append(names[n])
            if slots[page * 10] != n:
                used.append((book_type, n))
    print("   cast:", len(cast), "| not cast:", missing, "| used up:", len(used))
    expect("every spell on the six pages is cast from the book", missing, [])
    expect("... each uses up its place, but Turn Undead (cleric 29)",
           ((1, 29) not in used, len(used)), (True, len(cast) - 1))
finally:
    games.select("eob1")

print("FAILS:", fails)
sys.exit(1 if fails else 0)
