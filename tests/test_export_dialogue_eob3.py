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
"""(our addition) export_dialogue_eob3.py: every dialogue string is in the text. Needs EOB3_DATA."""
from _env import DATA3  # (paths: see _env.py)
import sys

if not DATA3:
    print("skip: EOB3_DATA needed")
    sys.exit(0)

import export_dialogue_eob3 as E

S, text = E.strings(DATA3), E.build(DATA3)
missing = [n for n in range(E.FIRST, E.LAST + 1) if n in S and f"#{n}" not in text]
words = " ".join(text.split())
lost = [n for n in range(E.FIRST, E.LAST + 1) if n in S and " ".join(S[n].strip().split("\n")[0].split()) not in words]
unanswered = [t[0] for t in E.TALKS if not isinstance(t, str)
              for _w, _n, reply, _t, _c in t[2] if reply is not None and not any(reply in x[4] for x in t[2])]
films = all(line[1].split()[0] in text for f in E.FILMS.values() for line in f[2])
print("missing", missing, "words lost", lost, "replies to nothing", unanswered, "films", films)
sys.exit(1 if missing or lost or unanswered or not films else 0)
