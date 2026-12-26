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

"""Every EOB2 level script, run on a game with each trigger's own events
(stress.py --quick): no errors, and nothing reported as not done except what
later steps bring (trilogy build, step E3)."""
from _env import SRC, DATA, OUT, DATA2  # (paths: see _env.py)
import re
import sys

if not DATA2:
    print("skip: EOB2_DATA not set")
    print("FAILS: 0")
    sys.exit(0)

import stress

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


runs, errors, notes = stress.run("eob2", DATA2, quick=True, log=lambda *a: None)
expect("EOB2: every trigger ran", runs > 500, True)
expect("EOB2: no errors", errors, 0)
expect("EOB2: nothing noted at all (E8: the sequences play)", sorted(notes), [])
print("   notes:", dict(notes))

# (step E4) the fight stress test: every level's first monster groups fought
runs, errors, notes = stress.fights("eob2", DATA2, log=lambda *a: print(*a))
expect("EOB2 fights: every level and sub-level fought", runs >= 30, True)
expect("EOB2 fights: no errors (squares never mixed or over-full)", errors, 0)
expect("EOB2 fights: nothing noted at all", sorted(notes), [])
print("   fight notes:", dict(notes))

# (step E5) the spell stress test: every spell on every level with monsters
runs, errors, notes = stress.spell_stress("eob2", DATA2, log=lambda *a: print(*a))
expect("EOB2 spells: cast on every level with monsters", runs >= 500, True)
expect("EOB2 spells: no errors", errors, 0)
expect("EOB2 spells: nothing noted at all", sorted(notes), [])
print("   spell notes:", dict(notes))

print("FAILS:", fails)
sys.exit(1 if fails else 0)
