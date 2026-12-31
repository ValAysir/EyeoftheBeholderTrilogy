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
"""games.eob3.journal_data - (our addition) EOB3's journal: the changed story's quests (the
Harper who is a Bhaalspawn, the Nether Scroll: dialogue_eob3.txt) and side quests.

What they hang on comes from EOB3 itself: each level's object (1-14, always there and in every
save) keeps bytes for what happened on it ("ghost_dispelled", "sage_encountered"), items used
up are gone, and a few of a level's features tell the rest while the party is on it. So a save
from before the journal reads right. observe() turns them into the facts below.

The hints are ours: they point at the place without giving the answer away."""

from journal import Objective, Quest, SideQuest

PLACES = {1: "Mausoleum Level 1", 2: "Mausoleum Level 2", 3: "Graveyard", 4: "Forest",
          5: "Ruins of Myth Drannor", 6: "Mages' Guild Level 1", 7: "Mages' Guild Level 2",
          8: "Mages' Guild Level 3", 9: "Mages' Guild Level 4", 10: "Temple Quarter",
          11: "Temple Level 1", 12: "Temple Level 2", 13: "Temple Level 3", 14: "Temple Level 4"}

FLAG_FACTS = ()
DERIVED_FACTS = (
    ("captain", ("plaques", "level:2")),
)
MAIN_QUESTS = (
    Quest("summons", "The Harper's Summons", None, (
        Objective("trail", "Find a way from the graveyard into the forest", (), "level:4"),
        Objective("sage", "Answer to the Lord Protector of the forest", ("level:4",), "sage"),
        Objective("city", "Reach the ruined city of Myth Drannor", (), "level:5"),
    )),
    Quest("captain", "The Restless Captain", "captain", (
        Objective("plate", "Find the nameplate time has robbed him of", (), "nameplate"),
        Objective("ghost", "Bring peace to Captain Fflar", (), "ghost"),
    )),
    Quest("scroll", "The Nether Scroll", "level:5", (
        Objective("guild", "Enter the Mages' Guild", (), "level:6"),
        Objective("rings", "Solve the riddle of Trobriand's rings", ("level:8",), "lich_met"),
        Objective("lich", "Wrest the Nether Scroll from Acwellen", (), "lich_dead"),
    )),
    Quest("temple", "The Morninglord's Temple", "lich_dead", (
        Objective("find", "Find the Temple of Lathander", (), "level:11"),
        Objective("statue", "Make Lathander's broken statue whole", ("level:11",), "statue"),
        Objective("light", "Recover the Morning's Light", ("level:12",), "light"),
        Objective("beacons", "Light the Beacons of Hope", ("level:13",), "cleansed", ("beacon:", 4)),
    )),
    Quest("spawn", "The Bhaalspawn's Betrayal", "lich_dead", (
        Objective("climb", "Climb to the top of the temple", (), "level:14"),
        Objective("end", "Defeat the Bhaalspawn and take back the Nether Scroll", (), "won"),
    )),
)

SIDE_QUESTS = (
    SideQuest(1, "Four Bones Down",
              "A tarnished plaque speaks of four bones. There are levers of bone in these halls, "
              "and they can point more ways than one.",
              ((4, 4),), key="bones", done_events=("bones",)),
    SideQuest(2, "The Broken Rod",
              "An ancient monolith has slots for things of four sizes. Whatever belongs in it was "
              "broken, and the pieces scattered.",
              ((12, 12),), key="rod", done_events=("rod",), found=("rod_part",)),
    SideQuest(4, "The Bright Blade",
              "Delmair seeks Dhauzimmer, his father's sword, that destroys the undead. Such a blade "
              "would be at home where the light is worshipped.",
              (), key="blade", done_events=("light",), found=("delmair",)),
    SideQuest(6, "The Turning Seasons",
              "Four plaques tell of spring, summer, autumn and winter. The realm turns when each "
              "comes in its time.",
              ((8, 14), (10, 14), (8, 16), (10, 16)), key="seasons", done_events=("seasons",)),
    SideQuest(8, "An Emerald for Each",
              "Two niches wait side by side in the wall, as empty as begging hands.",
              ((1, 2), (1, 4)), key="emeralds", done_events=("emeralds",)),
    SideQuest(11, "Four Sorrows of Man",
              "Famine, pestilence, drought and war each have an altar here. The plaques say what "
              "drives them away; the altars wait for the giving.",
              ((10, 22), (12, 22), (18, 28), (4, 28)), key="sorrows", done_events=("sorrows",)),
    SideQuest(11, "The Dry Fountain",
              "Vandals have wrecked the fountain of prayer. What they broke from it may not have "
              "gone far.",
              ((11, 25),), key="fountain", done_events=("fountain",)),
    SideQuest(11, "The Plundered Dead",
              "Burial drawers hang open where the shades have looted them. The dead would rest "
              "better with their doors closed, as the Lady Tabitha would tell you.",
              tuple((x, y) for x, y in ((25, 27), (25, 26), (25, 23), (27, 23), (29, 23), (31, 26))),
              key="drawers", done_events=("drawers",), found=("tabitha",)),
    SideQuest(13, "The Heroes' Feast",
              "Bare tables stand in a hall made for plenty. Cups of good cheer would bring the "
              "bounty back.",
              ((20, 13), (20, 19), (12, 13), (12, 19)), key="feast", done_events=("feast",)),
)

# -- what the facts come from -----------------------------------------------------------------
# (the level, its class's byte) -> the fact, once it isn't 0
LEVEL_BYTES = (
    (1, "B:flar_mask", "plaques"), (2, "B:flar_nameplate", "nameplate"), (2, "B:ghost_dispelled", "ghost"),
    (4, "B:sage_encountered", "sage"), (4, "B:NPC_encountered", "delmair"),
    (8, "B:lich_encountered", "lich_met"), (8, "B:key_22_created", "emeralds"),
    (11, "B:NPC_encountered", "tabitha"), (11, "B:symbol_created", "drawers"),
    (12, "B:light_recovered", "light"), (13, "B:temple_cleansed", "cleansed"),
)
SEASONS = (6, "W:tel_state", 15)                    # (each teleporter taken in its turn: a bit)
USED_UP = ((360, "statue"), (366, "fountain"))      # (items gone once put to use)
ROD, ROD_PARTS = 125, (121, 122, 123, 124)          # (the rod: at 0, 0 until it's mended)
OFF, STATE = 32768, 32767                           # (a feature's flags: taken away; how it stands)
SORROW_WALLS = (1005, 1006, 1007, 1016)             # (level 11: each altar takes one away)
BEACONS = (1020, 1021, 1022, 1023)                  # (level 13)
BONES_WALL, BONE_LEVERS = 1008, (1085, 1086, 1087, 1088)     # (level 1)
SAID = ((1206, "feast"), (1163, "sage_met"))        # (lines of EOB3's: shown, so it happened)


def features(level: int, flags) -> set:
    """The facts a level's features tell. `flags(slot)` -> its flags word, or None."""
    out = set()
    if level == 1 and (flags(BONES_WALL) or 0) & OFF and all(not (flags(i) or 0) & STATE for i in BONE_LEVERS):
        out.add("bones")
    elif level == 11 and all((flags(i) or 0) & OFF for i in SORROW_WALLS):
        out.add("sorrows")
    elif level == 13:
        out.update(f"beacon:{i}" for i in BEACONS if (flags(i) or 0) & STATE)
    return out


def reached(level: int) -> set:
    """Being on a level: the ones before it were passed too (the story goes one way)."""
    out = {f"level:{level}"}
    for n in (3, 4, 5, 6, 7, 8, 10, 11, 12, 13, 14):          # (9 and the mausoleum can be missed)
        if n <= level and level not in (1, 2):
            out.add(f"level:{n}")
    if level == 2:
        out.add("level:1")
    if level >= 5:
        out.add("sage")
    if level >= 10:
        out |= {"lich_met", "lich_dead"}
    return out


def follows(events: set) -> set:
    """What a later thing done tells of the ones before it."""
    out = set()
    if "ghost" in events:
        out.add("nameplate")
    if "cleansed" in events:
        out.update(f"beacon:{i}" for i in BEACONS)
    return out
