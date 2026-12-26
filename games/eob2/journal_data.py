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
"""(trilogy build, E11b; our addition) EOB2's journal content. Darkmoon has
no "special quests"; its side quests are the puzzles that set a task (the
user's choice), each ticked off by what the puzzle itself leaves behind - the
level flag its script sets on the reward branch, or (where its flags don't
mark the solution) its wall changed from how the level starts: a grave dug,
a carving singing, the tooth in place. Both are in the original's save, so an
original save is right too. The hints are ours: they point at the place
without giving the answer away."""

from journal import Objective, Quest, SideQuest


def _xy(block: int) -> tuple:
    return block % 32, block // 32


def _sites(level: int, *blocks) -> tuple:
    return tuple(_xy(b) for b in blocks)


# The story. Darkmoon's scripts set few global flags (bits 1, 2, 4, 19, 20, 28-31, none of them
# a clear milestone), so the main quests follow where the party has been ("level:N", noted by the
# game from where it is and every level the save has a record of - an original save counts) and
# Dran's end ("dran", noted as the dragon dies: kill_monster_extra).
FLAG_FACTS = ()
DERIVED_FACTS = (
    ("towers", ("level:7", "level:10", "level:15")),
)
MAIN_QUESTS = (
    Quest("summons", "Answer Khelben's Summons", None, (
        Objective("temple", "Find the Temple of Darkmoon", (), "level:5"),
    )),
    Quest("temple", "The Temple of Darkmoon", "level:5", (
        Objective("upper", "Search the Temple's Upper Halls", (), "level:6"),
        Objective("catacombs", "Explore the Catacombs beneath It", (), "level:3"),
    )),
    Quest("towers", "The Three Towers", "towers", (
        Objective("silver", "Climb the Silver Tower", ("level:7",), "level:9"),
        Objective("azure", "Climb the Azure Tower", ("level:10",), "level:14"),
        Objective("crimson", "Climb the Crimson Tower", ("level:15",), "level:16"),
    )),
    Quest("dran", "Defeat Dran", "level:16", (
        Objective("dran", "Defeat Dran Draggore", (), "dran"),
    )),
)

SIDE_QUESTS = (
    SideQuest(4, "The Graves",
              "Old graves lie undisturbed among the trees. The dead keep their secrets "
              "- unless someone is bold enough to ask them.",
              _sites(4, 145, 147, 208, 213, 244), key="graves",
              done_walls=tuple((4, b, -1, 60) for b in (145, 147, 208, 213, 244))),
    SideQuest(7, "The Mouth That Begs for Bones",
              "A great stone mouth cries out for bones. It sounds as though it would "
              "be grateful to whoever answers.",
              _sites(7, 495), key="bones", done_flags=((7, 1 << 21),)),
    SideQuest(7, "The Eye That Won't Budge",
              "A stone eye set in the wall. Eyes are for looking at - and some are "
              "worth more than a look.",
              _sites(7, 321), key="eye", done_flags=((7, 1 << 20),)),
    SideQuest(8, "The Thirsty Carving",
              "A stone carving complains of thirst. Something to drink might loosen "
              "its tongue.",
              _sites(8, 230), key="thirst", done_walls=((8, 230, 2, 56),)),
    SideQuest(8, "The Singing Carving",
              "Another carving wants something particular, and isn't shy of saying "
              "when you've got it wrong.",
              _sites(8, 466), key="song", done_walls=((8, 466, 0, 56),)),
    SideQuest(12, "The Tooth",
              "The skulls of ferocious creatures stare from the walls, jaws gaping. "
              "Something seems to be missing from them.",
              _sites(12, 848), key="tooth", more_sites=((13,) + _xy(152),),
              done_walls=((12, 847, 0, 2),)),
    SideQuest(13, "The Regal Banners",
              "Fine banners hang in the towers. Banners that grand are rarely just "
              "for show.",
              _sites(13, 345), key="banners", more_sites=((15,) + _xy(648),),
              done_flags=((13, 1 << 27), (15, 1 << 2))),
    SideQuest(15, "The Tentacle's Hoard",
              "Something here guards a hoard and wants nothing more than more of it.",
              _sites(15, 405, 666), key="tentacle", done_flags=((15, 1 << 7),)),
)
