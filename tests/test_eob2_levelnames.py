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

"""(our change) EOB2's saves and journal name the places ("Azure Tower Level 3"),
not the level numbers. EOB1 keeps "Level N"."""
from _env import SRC, DATA, OUT, DATA2, STUBS  # (paths: see _env.py)
import datetime

import games

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, repr(got), "" if ok else f"(wanted {want!r})")


import camp
import menus
import saveload

now = datetime.datetime(2026, 11, 28, 11, 12)


def game_at(level, sub=0):
    return type("G", (), {"level_number": level, "level": type("L", (), {"sub": sub})()})()


games.select("eob2")
want = {(1, 0): "Catacomb Level 1", (1, 1): "Catacomb Level 1", (2, 0): "Catacomb Level 2",
        (3, 0): "Catacomb Level 3", (3, 1): "Catacomb Level 4", (4, 0): "Forest",
        (5, 0): "Temple Level 1", (6, 0): "Temple Level 2", (7, 1): "Silver Tower Level 1",
        (8, 0): "Silver Tower Level 2", (9, 0): "Silver Tower Level 3", (10, 0): "Azure Tower Level 1",
        (11, 0): "Azure Tower Level 2", (12, 0): "Azure Tower Level 3", (13, 0): "Azure Tower Level 4",
        (14, 0): "Frost Giant Prison", (15, 0): "Crimson Tower Level 1", (16, 1): "Crimson Tower Level 2"}
for (lv, sub), name in want.items():
    expect(f"place {lv}/{sub}", games.place_name(lv, sub), name)
    d = menus.default_name(game_at(lv, sub), now)
    expect(f"  save name {lv}/{sub} fits", len(d) <= menus.NAME_MAX, True)

expect("azure save", menus.default_name(game_at(12), now), "Azure Tower Level 3")
expect("silver save", menus.default_name(game_at(7), now), "Silver Tower Lvl 1")
expect("crimson save", menus.default_name(game_at(16), now), "Crimson Tower Lvl 2")

# (saves made before this carry the old default names)
expect("old name", saveload.shown_name("Level 4 8 Nov 11:12", None), "Forest")
expect("old long name", saveload.shown_name("Lv12 28 Nov 11:12", None), "Azure Tower Level 3")
expect("old Cat 4", saveload.shown_name("Level 3 8 Nov 11:12", 1), "Catacomb Level 4")
expect("the player's own name", saveload.shown_name("Level 4 boss", None), "Level 4 boss")

import journal
j = journal.Journal(side_found=["tooth"])
g = type("G", (), {"journal": j, "flags": [0] * 32})()
j.side_quests = lambda flags: [(journal.BY_KEY["tooth"], False)]
page = camp.JournalView(g)
expect("journal heading", page.entries(1)[0][0], "Azure Tower Level 3: The Tooth")

games.select("eob1")
expect("eob1 place", games.place_name(3), "Level 3")
expect("eob1 save", menus.default_name(game_at(3), now), "Lv3 28 Nov 11:12")
expect("eob1 old name kept", saveload.shown_name("Level 3 8 Nov 11:12", None), "Level 3 8 Nov 11:12")

print("FAILS:", fails)
