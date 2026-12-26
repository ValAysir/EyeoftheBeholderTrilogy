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

"""(trilogy build, E10b) EOB1's Amiga sound tables, moved unchanged from
amiga.py (SoundAmiga_EoB / EoBEngine's Amiga data)."""

SOUND_MAP = (
    "", "button", "L1M1A", "door", "door", "slam", "button", "button", "transmute", "eat",
    "magica", "throw", "plate", "passage", "unlock", "teleport", "undead", "pit", "itemland", "",
    "", "playhit", "death", "text", "electric", "dart", "dart", "unlock", "bonus", "bump",
    "", "electric", "playswing", "hum", "panel", "explode", "L10M2M", "L10M2A", "L4M1M", "beastatk",
    "L9M2M", "L8M1A", "L8M1M", "L7M1A", "L7M1M", "L5M1A", "L5M1M", "flindatk", "L3M2M", "L4M1A",
    "L8M2M", "houndatk", "scream", "L6M1M", "L3M1A", "L3M1M", "sloshsuck", "L1M2M", "flayeratk", "",
    "rustatk", "L9M1M", "L10M1A", "L10M1M", "blade", "L7M2M", "blade", "L2M2M", "L12M2A", "L12M2M",
    "", "L11M1M", "L11M1A", "L2M1A", "L2M1M", "L1M1M", "button", "", "drop", "text",
    "magicb", "lock", "", "", "", "Missile", "", "burnhands", "electric", "fireball",
    "", "magica", "magica", "magica", "magicb", "magicb", "acid", "magicb", "fireball", "acid",
    "magica", "magicb", "magicb", "undead", "magica", "magica", "magica", "magicb", "cause", "magicb",
    "magicb", "magica", "magicb", "magica", "magica", "magica", "magica", "cause", "", "door",
)

LEVEL_SOUNDS_1 = ("", "", "sloshsuck1", "", "blade1", "", "beastatk1", "", "rustatk1", "",
                  "rustatk1", "blade1", "scream1", "", "blade1", "", "houndatk1", "", "rustatk1",
                  "beastatk1", "blade1", "", "beastatk1", "flayeratk1", "", "")
LEVEL_SOUNDS_2 = ("", "", "move1", "leechmov1", "move21", "", "move21", "kuotoamov1", "spidermov1",
                  "", "spidermov1", "move21", "move21", "", "move1", "move21", "move1",
                  "spidermov1", "move1", "move21", "mantismov1", "move21", "move21", "",
                  "move21", "")

SETS = {
    "intro": ("INTRO1.CPS", "INTRO2.CPS", "INTRO4.CPS", "INTRO5.CPS", "NEWINTRO1.CPS",
              "CHARGEN1.CPS"),
    "ingame": ("SFX1.CPS", "SFX2.CPS", "SFX3.CPS", "SFX4.CPS", "HUM1.CPS"),
    "finale": ("FINALE2.CPS", "FINALE1.CPS", "FINALE.CPS"),
}

# The songs (SoundAmiga_EoB::playTrack): track numbers the game asks for.
SONGS = {("intro", 1): "NEWINTRO1.SMUS", ("intro", 20): "CHARGEN1.SMUS",
         ("finale", 0): "FINALE.SMUS"}
