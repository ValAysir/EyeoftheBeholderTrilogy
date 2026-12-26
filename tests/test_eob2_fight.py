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

"""(trilogy build) Step E4: a fight on EOB2's level 4, as test_combat.py's on
EOB1's level 1 - the party stands next to the level's first monster group (a
wolf) and the front rank attacks until it is dead. (Not level 3's first group:
a gelatinous cube, which paralyses the front rank, as in the original; levels 1
and 2 start with no monsters.) Skips without EOB2_DATA."""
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
import rules
import stress

games.select("eob2")
try:
    g, group = stress.fight_setup(DATA2, 4, 0, 0)
    g.rng.seed(1)                      # (E7: the ready-made EOB2 party has its own kit now)
    foes = [m for m in g.monsters.monsters if m.block == group and m.hp > 0]
    for m in foes:                     # (their hit points were rolled before the seed: fixed here)
        m.hp = m.hp_max = 20
    print("   the group:", [(m.type, m.hp, m.kind.experience) for m in foes], "at", group)
    living = sum(1 for c in g.party if rules.test_character(c, 3))
    single = next(ci for ci, c in enumerate(g.party) if c.present and rules.NUM_CLASSES[c.cls] == 1)
    xp0 = g.party[single].experience[0]
    hp0 = [c.hp for c in g.party]
    for t in range(2000):
        stress.front_attack(g)
        g.update(55)
        if not any(m.block == group and m.hp > 0 for m in g.monsters.monsters):
            break
    print("   updates:", t + 1, "messages:", g.messages[-6:])
    expect("the group is dead", [m for m in foes if m.block and m.hp > 0], [])
    expect("experience: each kill shared among the living",
           g.party[single].experience[0] - xp0, sum(m.kind.experience // living for m in foes))
    expect("someone was hurt on the way", any(c.hp < h for c, h in zip(g.party, hp0)), True)
finally:
    games.select("eob1")

print("FAILS:", fails)
sys.exit(1 if fails else 0)
