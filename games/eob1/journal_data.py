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

"""(trilogy build, E11b) EOB1's journal content (our addition), moved from
journal.py unchanged: the story's flags and facts, the main quests, and the
special quests of levels 1-11 (journal.py has the machinery)."""

from journal import Objective, Quest, SideQuest

# Global flags (game.flags[17]) the story's conversations set (npc.py's F_*).
F_TAGHOR_TALKED, F_TAGHOR_JOINED = 0x2000, 0x4000
F_ARMUN_ASKED, F_ARMUN_HELPED = 0x8000, 0x10000
F_PRINCE_RETURNED, F_KING_AWAKE = 0x80000, 0x100000
F_SHINDIA_MET, F_SPEECH_HEARD = 0x800000, 0x1000000
F_XANATHAR_DEAD = 1 << 12            # (level 12's script, as Xanathar dies)
POTION_TYPE = 6                      # the Dwarven Healing Potion (the only item of its type)
WAND_TYPE, WAND_SILVIAS = 48, 5      # wands; value 5 = Silvias (the king's gift)

FLAG_FACTS = (                       # fact: any of these flags set
    ("speech", F_SPEECH_HEARD),
    ("medallion", F_ARMUN_HELPED),
    ("shindia", F_SHINDIA_MET),
    ("xanathar", F_XANATHAR_DEAD),
    ("king", F_KING_AWAKE),
    ("potion", F_KING_AWAKE),        # (he was woken with it)
    ("prince_freed", F_PRINCE_RETURNED),
    ("armun_met", F_ARMUN_ASKED | F_ARMUN_HELPED),
    ("taghor_met", F_TAGHOR_TALKED | F_TAGHOR_JOINED),
)
DERIVED_FACTS = (                    # fact: any of these facts
    ("dwarves_met", ("taghor_met", "armun_met", "cleric_met")),
    ("camp_found", ("armun_met", "cleric_met")),
)


MAIN_QUESTS = (
    Quest("waterdeep", "Vanquish the Evil beneath Waterdeep", None, (
        Objective("deeper", "Descend Deeper", (), "speech"),
        Objective("portal", "Use the Stone Portal", ("medallion",), "portal"),
        Objective("drow", "Stop the Drow", ("speech",), "shindia"),
        Objective("wand", "Find the Wand of Silvias", ("speech",), "wand"),
        Objective("xanathar", "Defeat Xanathar", ("speech",), "xanathar"),
    )),
    Quest("dwarves", "Lost Dwarves", "dwarves_met", (
        Objective("find", "Find the Dwarves", (), "camp_found"),
        Objective("prince", "Rescue the Prince", (), "prince_freed"),
        Objective("potion", "Find the Potion of Healing", ("potion_told", "potion"), "potion"),
        Objective("king", "Save the King", ("potion",), "king"),
    )),
)


SIDE_QUESTS = (
    SideQuest(1, "The Guarded Niche",
              "A niche here hums with protective magic. Such magic might "
              "empower a blade left in its keeping.",
              ((12, 24),)),
    SideQuest(2, "Daggers in Stone",
              "Daggers are carved into the walls of this level. Perhaps "
              "they want to meet their like.",
              ((22, 15), (13, 29), (9, 31), (21, 31))),
    SideQuest(3, "The Watching Idols",
              "Stone idols stare out of the walls with gemstone eyes. "
              "Do idols really need to see?",
              ((7, 5), (11, 7), (5, 9), (9, 11))),
    SideQuest(4, "Leave No Trace",
              "Something about this place rewards a tidy adventurer who "
              "puts things back the way they were.",
              ((18, 7),)),
    SideQuest(5, "The Pantry",
              "A niche marked as a pantry. A well stocked larder is "
              "rarely a waste.",
              ((10, 14),)),
    SideQuest(6, "The Nest",
              "A nest, abandoned. Whatever belongs here has been "
              "scattered far and wide.",
              ((13, 17),)),
    SideQuest(7, "Three Keyholes",
              "Three niches, each shaped to hold something. Find what "
              "fits all three.",
              ((12, 31), (13, 31), (14, 31))),
    SideQuest(8, "The Dart Traps",
              "The walls are riddled with dart traps. Old traps can "
              "sometimes be turned to your advantage.",
              ((24, 2), (25, 2), (26, 2), (27, 2), (28, 2), (29, 3), (29, 4),
               (24, 5), (25, 5), (26, 5), (27, 5), (28, 5))),
    SideQuest(9, "Through the Wall",
              "Writing on the wall here. Where words can go, perhaps "
              "other things can follow.",
              ((25, 18),)),
    SideQuest(10, "The Drow Hoard",
              "Holes in the wall where the drow kept something precious. "
              "Something else might take its place.",
              ((27, 25),)),
    SideQuest(11, "The Lever Room",
              "A row of levers and a niche. The right pattern - and the "
              "right offering - may open something up.",
              ((25, 9), (25, 10), (25, 11), (25, 12), (25, 13), (25, 14), (25, 15), (25, 16))),
)
