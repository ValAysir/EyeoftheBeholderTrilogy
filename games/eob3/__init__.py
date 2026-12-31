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

"""games.eob3 - Eye of the Beholder III: Assault on Myth Drannor (PC DOS, 1993).

Not run by this engine: its own scripts (EYE.RES) run on our AESOP
interpreter (aesop/, docs/superpowers/specs/2026-12-04-eob3-design.md).
The GameDef is here so the launcher can offer it (engine="aesop"); the
engine's own fields are placeholders it never reads for EOB3."""
from pathlib import Path

from games import GameDef, Rules
from games.eob3 import journal_data, tables


def recognise(path: Path) -> bool:
    """A folder holding EYE.RES (any letter case)."""
    try:
        return any(p.name.upper() == "EYE.RES" and p.is_file() for p in Path(path).iterdir())
    except OSError:
        return False


GAME = GameDef(
    id="eob3",
    title="Eye of the Beholder III: Assault on Myth Drannor",
    short="EOB 3",
    tables=tables,
    num_levels=0,                   # (the AESOP engine's own; the launcher's Start level doesn't apply)
    final_monster_type=-1,
    save_size=0,
    recognise=recognise,
    marker_file="EYE.RES",
    launcher_palette="",            # (none: the launcher draws EOB3 with another game's fonts and palette)
    start=(1, 0, 0, 0, 0),
    parse_level=lambda data: [],
    rules=Rules(script_v2=False, script_timer_event=0, timer_frees_monster_slot=False, replace_monster_v2=False),
    journal=journal_data,           # (our addition; aesop.journal3)
    places=journal_data.PLACES,
    playable=True,
    engine="aesop",
)
