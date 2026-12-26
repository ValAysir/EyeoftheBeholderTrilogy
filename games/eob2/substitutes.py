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
"""(trilogy build, E10b; our addition) Substitutes for the sounds Darkmoon
asks for but its files leave silent - each option from its own files only
(the user: "a PC substitute" on the AdLib option). Only silence is filled:
a substitute is looked up when the original would play nothing. The
background sound (27/28) stays quiet where the original is quiet.

The game's sound numbers mean the same in both versions, so the Amiga's
sample names (amiga_data.SOUND_MAP) say what a number is ("door", "magicb",
"explode" ...): the AdLib substitutes are numbers of the right kind that the
file has; the Amiga's are sample names. Monster sounds: 36/37 are walks,
38/39 attacks on the Amiga (snd_loadAmigaSounds' slots); on the PC a
monster's even number is its walk, the odd its attack."""

QUIET = frozenset({27, 28})       # the background sound: quiet (the user, 2026-11-27)

# (loaded AdLib file, number) -> (file to play it from, number)
ADLIB = {
    ("FOREST.ADL", 72): ("CATACOMB.ADL", 72),      # Slay Living: its own sound, from the Catacombs' file
    ("MEZANINE.ADL", 72): ("CATACOMB.ADL", 72),    # (the same)
    ("SILVER.ADL", 42): ("SILVER.ADL", 44),        # gas spore floating: the will-o'-wisp's (another floater)
    ("SILVER.ADL", 43): ("SILVER.ADL", 35),        # gas spore attack (it bursts): "explode"
    ("SILVER.ADL", 46): ("SILVER.ADL", 44),        # beholder floating: the will-o'-wisp's
    ("SILVER.ADL", 47): ("SILVER.ADL", 72),        # beholder's eye rays: a spell sound ("magicb")
    ("AZURE.ADL", 44): ("AZURE.ADL", 40),          # aerial servant moving: the guardians' walk
    ("CRIMSON1.ADL", 39): ("CRIMSON1.ADL", 72),    # the mages' attack: a spell sound ("magicb")
    ("CRIMSON1.ADL", 56): ("CATACOMB.ADL", 56),    # Kheldran's scene: its own sound, from the Catacombs' file
    ("CRIMSON2.ADL", 42): ("CRIMSON2.ADL", 44),    # mind flayer walking: Dran's walk (both walk upright)
    ("CRIMSON2.ADL", 45): ("CRIMSON2.ADL", 43),    # Dran's attack: the mind flayer's
    ("INTRO.ADL", 76): ("CATACOMB.ADL", 76),       # character creation's click: the button click
    ("FINALE1.ADL", 15): ("CATACOMB.ADL", 15),     # the finale's teleport: the teleport sound
}

# (context, number) -> sample name, or "@N": what the level's slot N holds now. Contexts: "L<n>[a]"
# (a level, a: its sub-level), "*" (any level), "intro" (menu, character creation, the intro),
# "finale". The intro and finale sets have no sound map: their substitutes are the in-game
# samples of the same number.
AMIGA = {
    ("*", 8): "magica",           # Improved Invisibility: a spell sound
    ("*", 20): "magica",          # a spell's sound: a spell sound
    ("*", 19): "explode",         # level 16's script (the dragon's lair rumbles): "explode"
    ("*", 30): "explode",         # level 11's trap that hurts the party: "explode"
    ("*", 40): "door",            # level 8's script as a door shuts: "door"
    ("*", 77): "passage",         # levels 5-6: a wall moves: "passage"
    ("*", 90): "passage",         # level 2: a wall moves: "passage"
    ("*", 64): "undead",          # the horns (none on the Amiga): the low moan of Turn Undead
    ("*", 65): "undead",
    ("*", 66): "undead",
    ("*", 67): "undead",
    ("*", 36): "@37",             # a monster's walk with no sample: the level's other walk
    ("*", 37): "@36",
    ("*", 38): "@39",             # a monster's attack with no sample: the level's other attack
    ("*", 39): "@38",
    # level 9's floaters (wisps, beholders, gas spores) have no walk sample: "" = quiet on purpose
    # (the user, 2026-12-17: the teleporter's bounce was wrong; the AdLib's wisp is a synth sound)
    ("L9", 36): "",
    ("L9", 37): "",
    # The intro's numbers are INTRO.ADL's own, not the game's (rendered and compared after E12, the
    # user: "thunder, then the drip of water, then thunder again"): 3-6 the storm's thunder (long low
    # rumbles) - "explode"; 9 a drip (a short ping) - "text"; 11 the crackle after a thunderclap
    # (noise) - "electric". 1 (the coin), 8, 10 and 76 (character creation's click) as before.
    ("intro", 1): "button", ("intro", 3): "explode", ("intro", 4): "explode", ("intro", 5): "explode",
    ("intro", 6): "explode", ("intro", 8): "magica", ("intro", 9): "text", ("intro", 10): "magica",
    ("intro", 11): "electric", ("intro", 76): "button",
    ("finale", 4): "door", ("finale", 5): "slam", ("finale", 6): "button", ("finale", 7): "button",
    ("finale", 8): "magica", ("finale", 9): "eat", ("finale", 10): "magica", ("finale", 11): "throw",
    ("finale", 12): "plate", ("finale", 15): "teleport",
}
