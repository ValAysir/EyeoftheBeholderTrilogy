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

"""(trilogy build, E10b) Each game's Amiga sound tables (SoundAmiga_EoB's
data), so amiga.py serves both games. No pygame here."""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class AmigaTables:
    sound_map: tuple                     # sound number -> sample name ("" = none): kEoB*SoundMapAmiga
    sets: dict                           # "intro" / "ingame" / "finale" -> files (selectAudioResourceSet)
    songs: dict                          # (set, track) -> song (playTrack)
    level_sounds_1: tuple = ()           # the monster sound files (EOB1: per level; EOB2: by index)
    level_sounds_2: tuple = ()
    sound_index_1: tuple = ()            # (EOB2) kEoB2SoundIndex1Amiga
    sound_index_2: tuple = ()            # (EOB2) kEoB2SoundIndex2Amiga: level -> .OUT group
    out_files: tuple = ()                # (EOB2) kEoB2SoundFilesIngame2Amiga
    map_extra: tuple = ()                # (EOB2) kEoB2SoundMapExtraAmiga: the NPC themes, 52-67
    monster_patch: tuple = ()            # (EOB2) kEoB2MonsterSoundPatchDataAmiga: (id, sound1, sound2)
    horn_sounds: tuple = ()
    effect_suffix: str = "1.SAM"         # playSoundEffect: EOB1 "1.SAM", EOB2 ".SAM"
    level_loader: str = "eob1"           # snd_loadAmigaSounds: "eob1" | "eob2"
    chargen_track: int = 20              # character creation's song in the intro set (chargen.cpp)
