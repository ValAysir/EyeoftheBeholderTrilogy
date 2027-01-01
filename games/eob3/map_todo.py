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

"""games.eob3.map_todo - (our addition) what the automap marks as "something left to do" in EOB3: its puzzles, level by
level, as its own scripts have them, and the items they and the locks are for.

A puzzle: where it stands (x, y, side: which side of the square it is seen from, 1 north, 2 east, 4 south, 8 west;
0 the square itself, 15 any side), what shows that it's solved, and the items it takes. Solved, all of:
  ("off", n) / ("on", n)   the level's feature n is taken away / there
  ("state", n)             ... isn't at rest (a door open, a lever thrown, a beacon lit); ("not", n, v): has left v
  ("byte", name)           the level's script has noted it
  ("event", fact)          the journal knows it (journal_data's facts)
  ("walked", x, y)         the party has stood past it
  ("any on", n, ...)       one of these features is there
  ("placed", item)         the item the script gives for it has come
Used by aesop.todo3, which marks a place only once the party has been beside it."""
from collections import namedtuple

NORTH, EAST, SOUTH, WEST = 1, 2, 4, 8
Puzzle = namedtuple("Puzzle", "spots done items")


def P(spots, *done, items=()):
    return Puzzle(tuple(spots), done, tuple(items))


PUZZLES = {
    1: (P(((4, 4, 1), (15, 1, 2), (3, 20, 1), (18, 27, 4)), ("event", "bones")),                   # the levers of bone
        P(((20, 19, 2), (22, 20, 1), (24, 19, 8), (20, 17, 2), (24, 17, 8), (20, 15, 2), (24, 15, 8), (21, 13, 4),
           (23, 13, 4)), ("byte", "B:levers_solved")),                                            # the room of levers
        P(((15, 31, 1),), ("walked", 9, 29))),                                                    # the plates in a row
    2: (P(((12, 12, 2),), ("event", "rod"), items=(121, 122, 123, 124)),                          # the monolith
        P(((16, 12, 2), (23, 16, 1), (20, 12, 15)), ("off", 1080)),                                # the crystal wall
        P(((1, 23, 4),), ("byte", "B:flar_nameplate"))),                                          # the captain's drawers
    3: (),
    4: (),
    5: (),
    6: (P(((8, 14, 8), (10, 14, 8), (8, 16, 8), (10, 16, 8)), ("event", "seasons")),
        P(((17, 21, 4), (17, 23, 1)), ("off", 1110))),                                            # two buttons as one
    7: (P(((15, 7, 4),), ("off", 1001), items=(274,)),),                                          # Trobriand's ring
    8: (P(((17, 28, 8),), ("byte", "B:lich_encountered"),
          items=(462, 475, 476, 477, 478, 479, 480, 481, 482)),                                   # the scales
        P(((1, 2, 2), (1, 4, 2)), ("event", "emeralds"), items=(449, 450)),
        P(((7, 19, 4),), ("walked", 4, 20), items=(445,)),                                        # the hand of the learned
        P(((11, 21, 1),), ("walked", 14, 20), items=(446,))),
    9: (P(((14, 12, 1),), ("state", 1008), items=(495,)),                                         # the stone key's niche
        P(((14, 24, 4),), ("state", 1010), items=(526,)),                                         # the crimson key's
        P(((3, 27, 2),), ("state", 1007), items=(445, 527)),                                      # the ruby's
        P(((1, 29, 2),), ("off", 1076))),                                                         # a wall to stay the flow
    10: (P(((15, 10, 4),), ("walked", 3, 1), items=(325,)),                                       # ice, coveted ice
         P(((3, 0, 4),), ("walked", 3, 5), items=(336,)),
         P(((1, 7, 1), (3, 7, 1), (5, 7, 1)), ("any on", 1081, 1082, 1083))),                     # choose wisely
    11: (P(((18, 28, 8),), ("off", 1007)),                                                        # the four sorrows
         P(((4, 28, 2),), ("off", 1016)),
         P(((10, 22, 8),), ("off", 1006), items=(383,)),
         P(((12, 22, 2),), ("off", 1005), items=(361, 362, 363, 364, 372, 373)),
         P(((11, 25, 15),), ("event", "fountain"), items=(366,)),
         P(((22, 25, 8),), ("event", "statue"), items=(360,)),
         P(((4, 6, 2),), ("on", 1063), items=(380, 381, 382)),                                    # the three altars
         P(((11, 0, 4),), ("on", 1065), items=(380, 381, 382)),
         P(((18, 6, 8),), ("on", 1067), items=(380, 381, 382)),
         P(((25, 31, 1), (29, 31, 1)), ("placed", 381))),                                         # the two censers
    12: (P(((18, 15, 0), (19, 17, 0), (21, 16, 0)), ("off", 1081)),                               # the treasury's plates: the way out
         P(((12, 29, 1),), ("walked", 18, 29))),                                                  # the pure of heart
    13: (P(((16, 1, 4),), ("state", 1020), items=(417, 418, 419, 420)),                           # the beacons
         P(((16, 31, 1),), ("state", 1021), items=(417, 418, 419, 420)),
         P(((1, 16, 2),), ("state", 1022), items=(417, 418, 419, 420)),
         P(((31, 16, 8),), ("state", 1023), items=(417, 418, 419, 420)),
         P(((20, 13, 8), (20, 19, 8), (12, 13, 2), (12, 19, 2)), ("event", "feast"), items=(412, 413, 414, 415)),
         P(((2, 8, 4), (2, 14, 1)), ("off", 1082), items=(416,))),                                # faith goes before
    14: (P(((25, 26, 15),), ("placed", 435), items=(433,)),                                        # the fountain
         P(((14, 27, 8),), ("off", 1017), items=(438,)),                                          # the shadow of death
         P(((24, 19, 1),), ("state", 1004)),                                                      # the sealed gates
         P(((9, 17, 0),), ("not", 1028, 4), items=(441,))),                             # the door of the sun
}
# Things that give an item when touched: (x, y, side), the feature - there until it's taken
GIVERS = {14: (((0, 17, 2), 1027),)}
# Items wanted wherever they lie, by class - while nothing tells that they've served
KEY_CLASSES = ("rod fragment", "orb fragment", "captain's nameplate", "ring of trobriand", "diamond", "statue arm",
               "fountain spout", "golden cup", "cup of good cheer", "ember of hope", "morning's light", "shadow's bane",
               "coin", "staff of life", "sun mask", "grappling hook", "red gem", "blue gem", "green gem", "key of faith")
KEY_ITEMS = (336, 380, 381, 382)                 # ... and these, others of their class being nothing of the sort
SERVED = {121: "rod", 122: "rod", 123: "rod", 124: "rod", 127: "ghost"}      # the journal's fact that ends it
