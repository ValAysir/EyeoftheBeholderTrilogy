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
# (our change, 2026-12-30) The steps the user asked for from a full playthrough, beside the climbs.
# observe() below notes the facts they hang on.
_CATACOMBS = ("level:1", "level:2", "level:3", "horns_blown")
MAIN_QUESTS = (
    Quest("summons", "Answer Khelben's Summons", None, (
        Objective("temple", "Find the Temple of Darkmoon", (), "level:5"),
    )),
    Quest("temple", "The Temple of Darkmoon", "level:5", (
        Objective("horns", "Find four horns, the key to the first tower", _CATACOMBS, "got:horns",
                  ("got:horn:", 4)),
        Objective("blow", "Blow the four horns at the entrance of Darkmoon", _CATACOMBS, "horns_blown"),
        Objective("upper", "Search the Temple's Upper Halls", (), "level:6"),
        Objective("catacombs", "Explore the Catacombs beneath It", (), "level:3"),
        Objective("faith", "Complete the Test of Faith and acquire the Mark of Darkmoon",
                  ("horns_blown", "level:7"), "faith"),
    )),
    Quest("towers", "The Three Towers", "towers", (
        Objective("silver", "Climb the Silver Tower", ("level:7",), "level:9"),
        Objective("mouths", "Feed the Magic Mouths", ("level:8",), "mouths_fed"),
        Objective("hammer", "Find the Crystal Hammer", ("level:9", "got:hammer"), "got:hammer"),
        Objective("seal", "Use the Crystal Hammer on the Crystal Shield", ("got:hammer",), "seal_broken"),
        Objective("azure", "Climb the Azure Tower", ("level:10",), "level:14"),
        Objective("shields", "Find the 6 mirror shields", ("level:10",), "got:shields", ("got:shield:", 6)),
        Objective("medusa", "Conquer the Medusa's Labyrinth", ("level:13",), "medusa_done"),
        Objective("key", "Find the Crimson Key", ("level:10", "got:key"), "got:key"),
        Objective("eye", "Find the Eye of Talon", ("level:10", "got:eye"), "got:eye"),
        Objective("tongue", "Find Talon's Tongue", ("level:14", "got:tongue"), "got:tongue"),
        Objective("hilt", "Find the Hilt of Talon", ("level:13", "got:hilt"), "got:hilt"),
        Objective("escape", "Escape the Frost Giants' Lair", ("level:14",), "escaped"),
        Objective("forge", "Use the Crimson Key and forge the Talon",
                  ("got:key", "got:eye", "got:tongue", "got:hilt"), "forged"),
        Objective("crimson", "Climb the Crimson Tower", ("level:15",), "level:16"),
        Objective("rings", "Use the Crimson Rings", ("level:15",), "rings_used"),
        Objective("orbs", "Use the Orbs of Fire", ("level:15",), "orbs_used"),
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


# -- (our change, 2026-12-30) What the steps above hang on, and the automap's blue marks -----------
# Item types: 17 a horn (value 1-4: north, east, south, west wind), 46 a piece of the Talon (value
# 1 eye, 2 tongue, 3 hilt), 38 a key (value 7 the crimson one), 47 value 10 a crimson ring, 57 a
# Medusa (mirror) shield, 60 the crystal hammer; the Talon itself is a sword (type 1) of that name.
_HORN, _TALON_PART, _KEY, _RING, _SHIELD, _HAMMER = 17, 46, 38, 47, 57, 60
_PARTS = {1: "eye", 2: "tongue", 3: "hilt"}

# A puzzle wall as its level starts: (level, block) -> faces. Changed: the thing's been done.
_MOUTHS_DOOR = (8, 325, (0, 8, 0, 8))        # (5, 10): opens once all seven mouths are fed
_SEAL = (6, 438, (2, 2, 1, 64))              # (22, 13): the seal the hammer breaks
_CRIMSON_LOCK = (6, 522, (48, 41, 2, 41))    # (10, 16)
_ORB_NICHES = ((15, 45, (1, 1, 68, 2)), (15, 211, (2, 2, 1, 68)), (15, 365, (68, 1, 2, 2)))
_HORN_SEAL, _TALON_SEAL = 7 * 32 + 12, 19 * 32 + 9          # levels 5 and 6
_RING_HOLES = tuple(y * 32 + x for x, y in ((17, 23), (18, 23), (10, 25), (11, 25)))  # level 15
_BANNER = 20 * 32 + 8                        # level 15: a ring behind it (level flag 2)


def key_item(item) -> bool:
    """An item the map marks blue while it lies about."""
    t, v = item.type, item.value
    return t == _HORN or (t == _TALON_PART and v in _PARTS) or (t == _KEY and v == 7) \
        or (t == _RING and v == 10)


def _changed(game, wall) -> bool:
    level, block, start = wall
    faces = game.level.faces if level == game.level_number else game.saved_levels.get(level)
    return bool(faces) and tuple(faces[block // 32][block % 32]) != start


def observe(game, journal) -> None:
    """Note what the party has found and done (noted once, kept). A later step done
    ticks the ones it needed, so a save from before the journal had them reads right."""
    note, ev, flags = journal.note, journal.events, game.flags
    items, party = getattr(game, "items", None), getattr(game, "party", None)
    if items is not None and party is not None:
        held = [i for c in party[:6] if c.present for i in c.inventory] + [getattr(game, "hand", 0)]
        for i in held:
            if not 0 < i < len(items.items):
                continue
            t, v = items.items[i].type, items.items[i].value
            if t == _HORN and 1 <= v <= 4:
                note(f"got:horn:{v}")
            elif t == _TALON_PART and v in _PARTS:
                note("got:" + _PARTS[v])
            elif t == _KEY and v == 7:
                note("got:key")
            elif t == _SHIELD:
                note(f"got:shield:{i}")
            elif t == _HAMMER:
                note("got:hammer")
            elif t == 1 and items.names[items.items[i].name_unid].lower() == "talon":
                note("got:talon")          # (by name: a +4 long sword is type 1, value 4 too)
    for n in (1, 2, 3, 4):                       # (level 5's flags 3-6: each horn blown)
        if flags[5] & (1 << (n + 2)):
            note(f"got:horn:{n}")
    towers = any(f"level:{n}" in ev for n in (7, 10, 15))     # (beyond the horns' seal)
    if flags[5] & (1 << 8) or towers:
        note("horns_blown")
        for n in (1, 2, 3, 4):
            note(f"got:horn:{n}")
    if sum(e.startswith("got:horn:") for e in ev) >= 4:
        note("got:horns")
    if flags[17] & (1 << 31):                    # (the Mark of Darkmoon)
        note("faith")
    if _changed(game, _MOUTHS_DOOR):
        note("mouths_fed")
    if _changed(game, _SEAL) or "level:10" in ev:            # (the Azure Tower lies beyond it)
        note("got:hammer")
        note("seal_broken")
    if "level:13" in ev and "level:14" in ev:    # (Dran's pit under the labyrinth)
        note("medusa_done")
    if "medusa_done" in ev or sum(e.startswith("got:shield:") for e in ev) >= 6:
        note("got:shields")
    if "level:14" in ev and (game.level_number in (3, 6) or "level:15" in ev):
        note("escaped")
    crimson = "level:15" in ev                   # (beyond the crimson lock and the Talon's seal)
    if crimson or "got:talon" in ev:
        for name in _PARTS.values():
            note("got:" + name)
    if crimson or _changed(game, _CRIMSON_LOCK):
        note("got:key")
    if crimson or ("got:talon" in ev and _changed(game, _CRIMSON_LOCK)):
        note("forged")
    top = "level:16" in ev
    if top or any(f"used:15:{b}" in ev for b in _RING_HOLES):
        note("rings_used")
    if top or all(_changed(game, w) for w in _ORB_NICHES):
        note("orbs_used")


def places(game) -> list:
    """This level's squares where a key item is still to be used."""
    n, ev, out = game.level_number, game.journal.events, []
    if n == 5 and "horns_blown" not in ev and not game.flags[5] & (1 << 8):
        out.append(_HORN_SEAL)
    elif n == 6:
        if not _changed(game, _CRIMSON_LOCK):
            out.append(_CRIMSON_LOCK[1])
        if "forged" not in ev and "got:talon" not in ev:
            out.append(_TALON_SEAL)
    elif n == 15:
        if "level:16" not in ev:
            out += [b for b in _RING_HOLES if f"used:15:{b}" not in ev]
            out += [w[1] for w in _ORB_NICHES if not _changed(game, w)]
        if not game.flags[15] & (1 << 2):
            out.append(_BANNER)
    return out
