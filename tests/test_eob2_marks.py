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

"""(our change, 2026-12-30) EOB2's added journal steps and the blue marks on
key items and the places they're used. Skips without EOB2_DATA."""
from _env import SRC, DATA, OUT, DATA2  # (paths: see _env.py)
import sys

import games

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
games.select("eob2")
import assets as A
import journal as J
from game import Game, find_start, block_of

TODO, ITEM = Game.MAP_TODO, Game.MAP_ITEM


def mk(n, sub=0):
    lv = A.load_level(DATA2, n, sub)
    g = Game(lv, find_start(lv, n), data_dir=DATA2)
    g.monsters.monsters.clear()
    g.items.enter_level(n)
    return g


def see(g, *blocks):
    g.visited_here()[:] = bytes(1024)
    for x, y in blocks:
        g.visited_here()[y * 32 + x] = 1


def steps(g):
    """{key: (text, done)} of every objective written down."""
    g.update_journal()
    return {o.key: (o.text, d) for _q, _done, objs in g.journal.quests(g.flags) for o, d in objs}


def item_of(g, type_, value=None):
    return next(i for i, it in enumerate(g.items.items)
                if i and it.type == type_ and (value is None or it.value == value))


def beside(x, y):
    return [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]


def marked(g, x, y):
    """A blue mark on (x, y) or a square beside it."""
    m = g.map_marks()
    return any(m.get(by * 32 + bx, 0) & TODO for bx, by in [(x, y)] + beside(x, y))


# -- the key items: blue, once the party has been next to them
g = mk(2)                                   # (the east wind's niche at 15, 7)
see(g)
expect("unexplored: no mark for the horn", marked(g, 15, 7), False)
see(g, *beside(15, 7))
expect("beside the niche: the horn is marked blue", marked(g, 15, 7), True)

g = mk(1)                                   # (the north wind on the floor at 5, 22)
see(g, (5, 22))
m = g.map_marks()[22 * 32 + 5]
expect("a horn on the floor: blue", bool(m & TODO), True)
i = item_of(g, 17, 1)
it = g.items.items[i]
_taken, head = g.items.ring_take(g.items.queues[22 * 32 + 5], it.pos, i)
g.items.queues[22 * 32 + 5] = head
expect("... gone once picked up", bool(g.map_marks().get(22 * 32 + 5, 0) & TODO), False)

# -- the journal: found, counted, and ticked
g = mk(1)
g.journal.note("level:5")
s = steps(g)
expect("in the catacombs: the horns to find, none yet",
       s.get("horns"), ("Find four horns, the key to the first tower (0/4)", False))
g.hand = item_of(g, 17, 1)
expect("one in hand: counted", steps(g)["horns"], ("Find four horns, the key to the first tower (1/4)", False))
g.flags[5] |= 1 << 3 | 1 << 4 | 1 << 5 | 1 << 6 | 1 << 8
g.hand = 0
s = steps(g)
expect("all four blown: both ticked", (s["horns"][1], s["blow"][1]), (True, True))
g.flags[17] |= 1 << 31
expect("the mark of Darkmoon: the test of faith ticked", steps(g)["faith"][1], True)

# -- places the things are used: blue until used
g = mk(5)
see(g, *beside(12, 7))
expect("the horn seal is marked", marked(g, 12, 7), True)

g = mk(6)
see(g, *beside(10, 16), *beside(9, 19))
expect("the crimson lock and the talon's seal are marked", (marked(g, 10, 16), marked(g, 9, 19)), (True, True))

g = mk(15)
see(g, *beside(13, 1), *beside(17, 23), *beside(8, 20))
expect("a fire niche, a ring hole and the banner are marked",
       (marked(g, 13, 1), marked(g, 17, 23), marked(g, 8, 20)), (True, True, True))
g.note_used(23 * 32 + 17)
g.flags[15] |= 1 << 2
g.level.faces[1] = list(g.level.faces[1])
g.level.faces[1][13] = (1, 1, 70, 2)
from games.eob2 import journal_data as D
left = D.places(g)
expect("... each unmarked once used",
       [y * 32 + x in left for x, y in ((13, 1), (17, 23), (8, 20), (18, 23))], [False, False, False, True])

# -- the rest of the list
g = mk(9)
g.journal.note("level:5")
g.journal.note("level:7")
g.hand = item_of(g, 60)
s = steps(g)
expect("the crystal hammer found", (s["hammer"][1], s["seal"][1]), (True, False))
g.hand = 0
g.saved_levels[6] = [list(r) for r in A.load_level(DATA2, 6, 0).faces]
g.saved_levels[6][13][22] = (0, 0, 0, 0)
expect("the seal broken", steps(g)["seal"][1], True)
g.saved_levels[8] = [list(r) for r in A.load_level(DATA2, 8, 0).faces]
g.saved_levels[8][10][5] = (0, 0, 0, 0)
expect("the mouths' door open", steps(g)["mouths"][1], True)

g = mk(11)
g.journal.note("level:10")
shields = [i for i, it in enumerate(g.items.items) if i and it.type == 57 and it.level > 0]
expect("six mirror shields in the game", len(shields), 6)
for i in shields[:2]:
    g.hand = i
    g.update_journal()
g.hand = 0
expect("two seen: 2/6, still counted when put down", steps(g)["shields"], ("Find the 6 mirror shields (2/6)", False))

g = mk(13)
g.journal.note("level:10")
s = steps(g)
expect("on Azure 4: the labyrinth and the hilt written",
       (s["medusa"], s["hilt"]), (("Conquer the Medusa's Labyrinth", False), ("Find the Hilt of Talon", False)))
g.journal.note("level:14")
s = steps(g)
expect("in the frost giants' prison: the labyrinth done, escape to do",
       (s["medusa"][1], s["shields"][1], s["escape"][1]), (True, True, False))

g = mk(6)
g.journal.note("level:10")
g.journal.note("level:14")
expect("back in the temple from it: escaped", steps(g)["escape"][1], True)

g = mk(16)
g.journal.note("level:5")
g.journal.note("level:15")
g.journal.note("level:10")
s = steps(g)
expect("at Dran's door: everything before it ticked",
       [k for k in ("horns", "blow", "hammer", "key", "eye", "tongue", "hilt", "forge", "rings", "orbs")
        if not s.get(k, ("", False))[1]], [])

g = mk(6)
g.hand = g.items.duplicate(next(i for i, it in enumerate(g.items.items)
                                if i and it.type == 1 and g.items.names[it.name_unid].lower() != "talon"))
g.items.items[g.hand].value = 4
g.update_journal()
expect("a +4 sword is not the Talon", "got:talon" in g.journal.events or "got:eye" in g.journal.events, False)
g.hand = next(i for i, it in enumerate(g.items.items) if i and g.items.names[it.name_unid].lower() == "talon")
g.update_journal()
expect("the Talon itself is", "got:talon" in g.journal.events, True)

games.select("eob1")
expect("EOB1 has no added marks", getattr(J._content(), "key_item", None), None)
print("FAILS:", fails)
