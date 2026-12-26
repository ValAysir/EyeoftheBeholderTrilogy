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

"""However Xanathar dies, the game ends the same way: Piergeiron's letter,
then (once it's read) back out of play() - where the council follows
(game.main). Killed in a fight (killMonsterExtra), by a spell that gets
through, or crushed in level 12's trap at (28,17) - stepped into, or after
the Wand of Slivias pushed him there (oeob_sequence 9 -> seq_xdeath)."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys
sys.path.insert(0, SRC)
import actions
import spells
from assets import load_level
from game import Game, Player

fails = 0
TRAP, AHEAD = 28 + 17 * 32, 28 + 16 * 32     # the trap square, and the square before it


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


def fresh():
    g = Game(load_level(DATA, 12), Player(28, 15, 2), data_dir=DATA, load_graphics=True)
    return g


def stand_in(g, block):
    """Xanathar (the level's script places him; for the test, stand one in)."""
    x = next(m for m in g.monsters.monsters if not m.block)
    x.type, x.block, x.hp, x.pos = g_type(), block, 80, 0
    return x


def g_type():
    import games
    return games.current().final_monster_type


def ends(g, limit=60000):
    """Time passes until the letter shows; read it; the game leaves play()."""
    t = 0
    while not g.ending and t < limit:
        g.update(55)
        t += 55
    letter = g.parchment is not None
    while g.parchment is not None:
        g.parchment_next()
    for _ in range(3):
        g.update(55)
    return (g.ending, letter, g.menu_request)


g = fresh()
x = stand_in(g, AHEAD)
g.combat.damage_monster(x, 1000, True, 0, "hit")
expect("killed in a fight: the letter, then the menu", ends(g), (True, True, True))

g = fresh()
x = stand_in(g, AHEAD)
spells.spell_damage_monster(g, x, 0, 0, 1000, 0x801, 4, 2)
expect("a magic spell: he evades it (the original's evasion 100)", (x.hp, g.finale_due), (80, False))
spells.spell_damage_monster(g, x, 0, 0, 1000, 0x800, 4, 2)       # (a spell's damage he can't evade)
expect("killed by a spell that gets through: the same", ends(g), (True, True, True))

g = fresh()
stand_in(g, TRAP)
g.move_forward()                                                # onto (28,16): the walls fall
expect("crushed in the trap: the same", ends(g), (True, True, True))

g = fresh()
x = stand_in(g, AHEAD)
wand = next(i for i in range(1, len(g.items.items))
            if "Wand" in g.item_name(i) and g.items.items[i].value == 5)
g.party[0].inventory[0] = g.items.duplicate(wand)
actions.use_wand(g, 0, 0)
expect("the Wand of Slivias pushes him into the trap square", x.block, TRAP)
g.move_forward()
expect("... then the trap: the same", ends(g), (True, True, True))

print("FAILS:", fails)
sys.exit(1 if fails else 0)
