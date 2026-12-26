# Eye of the Beholder clone in Python
# Copyright (C) 2026 The EOB Python clone authors
#
# The data in this file comes from ScummVM's create_kyradat tool
# (devtools/create_kyradat/resources/eob1_dos.h, https://www.scummvm.org),
# Copyright (C) the ScummVM Team. ScummVM extracts these tables from the
# original EOB.EXE; they describe where the original engine draws things.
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

"""
games/eob1/tables.py - Fixed view-layout tables of the PC version of EOB1.
(Was eob1_tables.py; the engine reads these through games.T.)

Generated from ScummVM's extracted data; regenerate rather than hand-edit.
"Visible block" indices are the 18 view slots described in scene.py.
"""

# door sprite rectangles in DOOR.CPS: x(8px), y, w(8px), h per door type x 3 sizes
DOOR_SHAPE_DEFS = (
    0, 0, 10, 72, 17, 152, 7, 47, 25, 72, 4, 29,
    10, 0, 10, 72, 29, 72, 7, 47, 25, 104, 4, 29,
    20, 0, 6, 72, 36, 72, 4, 47, 30, 120, 3, 29,
    26, 0, 12, 72, 0, 144, 7, 41, 33, 120, 4, 27,
    0, 188, 10, 12, 10, 188, 6, 8, 10, 196, 4, 2,
    7, 74, 9, 55, 0, 74, 7, 37, 7, 160, 5, 23,
    7, 130, 9, 28, 0, 112, 7, 19, 12, 160, 5, 11,
    16, 72, 9, 75, 24, 152, 7, 46, 31, 152, 4, 29,
)

# door button sprite rectangles in DOOR.CPS, same layout
DOOR_SWITCH_SHAPE_DEFS = (
    37, 120, 1, 7, 37, 136, 1, 3, 37, 144, 1, 1,
    37, 120, 1, 7, 37, 136, 1, 3, 37, 144, 1, 1,
    38, 120, 1, 11, 38, 136, 1, 6, 38, 144, 1, 4,
    39, 120, 1, 14, 39, 136, 1, 8, 37, 144, 1, 1,
    37, 120, 1, 7, 37, 136, 1, 3, 37, 144, 1, 1,
    37, 152, 1, 11, 37, 168, 1, 6, 37, 176, 1, 4,
    37, 152, 1, 11, 37, 168, 1, 5, 37, 176, 1, 4,
    38, 152, 1, 10, 38, 168, 1, 4, 37, 144, 1, 1,
)

# door button x, y per door type x 3 sizes
DOOR_SWITCH_COORDS = (
    130, 36, 116, 39, 0, 0, 130, 36, 116, 39, 0, 0,
    91, 54, 90, 51, 90, 45, 136, 38, 116, 41, 0, 0,
    0, 0, 0, 0, 0, 0, 126, 36, 115, 38, 0, 0,
    0, 0, 0, 0, 0, 0, 128, 43, 116, 43, 0, 0,
)

# wall index -> door shape slot
DOOR_SHAPE_INDEX = (
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 0,
    0, 0, 0, 0, 0, 0, 0, 3,
)

# per visible block x 5: x,y pairs; entry 4 = door/centre x offset
SHAPE_COORDS = (
    -111, -63, -95, -63, -139, -59, -117, -59, -120, -61, -76, -63,
    -60, -63, -95, -59, -74, -59, -80, -61, -43, -63, -27, -63,
    -53, -59, -31, -59, -40, -61, -8, -63, 8, -63, -10, -59,
    10, -59, 0, -61, 27, -63, 43, -63, 31, -59, 53, -59,
    40, -61, 60, -63, 76, -63, 74, -59, 95, -59, 80, -61,
    95, -63, 111, -63, 117, -59, 139, -59, 120, -61, -118, -53,
    -92, -53, -152, -45, -120, -45, -118, -50, -66, -53, -40, -53,
    -84, -45, -51, -45, -59, -50, -13, -53, 13, -53, -16, -45,
    16, -45, 0, -50, 40, -53, 66, -53, 51, -45, 84, -45,
    59, -50, 92, -53, 118, -53, 120, -45, 152, -45, 118, -50,
    -110, -35, -67, -35, -140, -22, -83, -22, -98, -30, -22, -35,
    22, -35, -27, -22, 27, -22, 0, -30, 67, -35, 110, -35,
    83, -22, 140, -22, 98, -30, -128, -4, 128, -4, -128, -66,
    128, -66, 128, 0, -38, -4, 38, -4, -38, -66, 38, -66,
    0, 0, -128, -4, 128, -4, -128, -66, 128, -66, 128, 0,
)

# wall index -> first frame of its door (for open-amount)
DOOR_SCALE_OFFS = (
    0, 0, 0, 3, 3, 3, 3, 3, 8, 8, 8, 8,
    8, 13, 13, 13, 13, 13, 18, 18, 18, 18, 18, 0,
    0, 0, 0, 0, 0, 0, 30, 31,
)

# pixels a door rises per frame, per distance
DOOR_SCALE_MULT1 = (
    8, 12, 18, 0,
)

# door rise for wall indices >= 30, per distance
DOOR_SCALE_MULT2 = (
    0, 2, 4, 0,
)

# door bottom y per distance
DOOR_Y1 = (
    58, 71, 86, 0,
)

# door clip top per distance (+ level frame index)
DOOR_FRAME_Y1 = (
    32, 24, 15, 0, 0, 0, 0, 0, 32, 32, 24, 0,
    30, 24, 16, 0, 58, 72, 96, 120, 58, 70, 86, 0,
    120, 120, 120, 120, 31, 24, 15, 0,
)

# door clip bottom per distance (+ level frame index)
DOOR_FRAME_Y2 = (
    32, 24, 15, 0, 0, 0, 0, 0, 32, 32, 24, 0,
    30, 24, 16, 0, 58, 72, 96, 120, 58, 70, 86, 0,
    120, 120, 120, 120, 31, 24, 15, 0,
)

# per level: offset into DOOR_FRAME_Y1
DOOR_FRAME_INDEX1 = (
    0, 0, 0, 4, 4, 4, 8, 8, 8, 12, 12, 28,
)

# per level: offset into DOOR_FRAME_Y2
DOOR_FRAME_INDEX2 = (
    16, 16, 16, 24, 24, 24, 16, 16, 16, 20, 20, 24,
)

# per visible block x 2 sides: which of a decoration's 10 sizes (negative = mirrored)
DECO_SHAPE_INDEX = (
    1, 1, 4, 10, 4, 8, 4, 1, 4, -8, 4, -10,
    0, 0, 3, 9, 3, 7, 3, 1, 3, -7, 3, -9,
    2, 6, 2, 1, 2, -6, 1, 5, 1, 1, 1, -5,
)

# per visible block: x offset for decorations on its front face
DECO_X = (
    -144, -96, -48, 0, 48, 96, 144, -160, -80, 0, 80, 160,
    -128, 0, 128, 0, 0, 0,
)

# visible blocks in far-to-near drawing order
DRAW_ORDER = (
    0, 6, 1, 5, 2, 4, 3, 7, 11, 8, 10, 9,
    12, 14, 13, 15, 17, 16,
)

# clip limits from solid walls: 18 x 18
CLIP_DATA1 = (
    -41, -41, -41, -41, -41, -41, -41, -41, -41, -41, -41, -41,
    -41, -41, -41, -41, -40, -41, -40, -40, 2, -40, -40, -40,
    -40, -2, -41, -40, -40, -40, -41, 3, -40, -3, -40, -40,
    -40, -2, -40, 8, -40, -40, -40, -2, -41, 6, -40, -40,
    -6, 3, -40, -3, -40, -40, -40, -40, -40, -40, -40, -40,
    -40, -40, -6, -41, 16, -40, -3, -41, 19, -40, -40, -40,
    -40, -40, -40, -14, -40, 20, -40, -40, -40, -16, -41, 20,
    -40, -19, 16, -40, -40, 19, -40, -40, -40, -40, -20, -40,
    -40, -40, -40, -40, -41, 20, -40, -19, -41, -40, -40, 19,
    -41, -41, -41, -41, -41, -41, -41, -41, -41, -41, -41, -41,
    -41, -41, -41, -41, -40, -41, -41, -41, -41, -41, -41, -41,
    -41, -41, -41, -41, -41, -41, -41, -41, -41, -41, -40, -41,
    -40, -40, -40, -40, -40, -40, -40, -40, -40, 6, -40, -40,
    -6, 3, -40, -3, -40, -40, -40, -40, -40, -40, -40, -40,
    -40, -40, -6, -40, 16, -40, -3, -41, 19, -3, -40, 19,
    -40, -40, -40, -40, -40, -40, -40, -40, -40, -16, -40, -40,
    -40, -19, 16, -40, -40, 19, -41, -41, -41, -41, -41, -41,
    -41, -41, -41, -41, -41, -41, -41, -41, -41, -41, -40, -41,
    -40, -40, -40, -40, -40, -40, -40, -40, -40, -40, -40, -40,
    -40, 3, -40, -3, -40, -40, -40, -40, -40, -40, -40, -40,
    -40, -40, -40, -40, -40, -40, -3, -40, 19, -3, -40, 19,
    -40, -40, -40, -40, -40, -40, -40, -40, -40, -40, -40, -40,
    -40, -19, -40, -40, -40, 19, -40, -40, -40, -40, -40, -40,
    -40, -40, -40, -40, -40, -40, -40, -40, -40, -40, -40, -40,
    -40, -40, -40, -40, -40, -40, -40, -40, -40, -40, -40, -40,
    -40, -40, -40, -40, -40, -40, -40, -40, -40, -40, -40, -40,
    -40, -40, -40, -40, -40, -40, -40, -40, -40, -40, -40, -40,
)

# clip limits from door-type walls: 18 x 18 x (x1, x2)
CLIP_DATA2 = (
    22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0,
    22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0,
    22, 0, 22, 0, 22, 0, 22, 0, 0, 22, 22, 0,
    0, 22, 0, 22, 0, 2, 0, 22, 0, 22, 0, 22,
    0, 22, 2, 22, 0, 4, 0, 22, 0, 22, 0, 22,
    22, 0, 0, 3, 0, 22, 3, 22, 0, 22, 0, 22,
    0, 22, 2, 22, 0, 22, 0, 8, 0, 22, 0, 22,
    0, 22, 0, 2, 22, 0, 0, 6, 0, 22, 0, 22,
    6, 22, 0, 3, 0, 22, 3, 0, 0, 22, 0, 22,
    0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22,
    0, 22, 0, 22, 6, 22, 8, 14, 0, 16, 0, 22,
    3, 22, 6, 16, 0, 19, 0, 22, 0, 22, 0, 22,
    0, 22, 0, 22, 0, 22, 14, 22, 0, 22, 0, 20,
    0, 22, 0, 22, 0, 22, 16, 22, 22, 0, 0, 20,
    0, 22, 19, 22, 0, 16, 0, 22, 0, 22, 0, 19,
    0, 22, 0, 22, 0, 22, 0, 22, 20, 22, 0, 22,
    0, 22, 0, 22, 0, 22, 0, 22, 18, 22, 20, 22,
    0, 22, 19, 22, 22, 0, 0, 22, 0, 22, 0, 19,
    22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0,
    22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0,
    22, 0, 22, 0, 22, 0, 22, 0, 0, 22, 22, 0,
    22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0,
    22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0,
    22, 0, 22, 0, 22, 0, 22, 0, 0, 22, 22, 0,
    0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22,
    0, 22, 0, 22, 0, 22, 0, 6, 0, 22, 0, 22,
    6, 22, 0, 3, 0, 22, 3, 22, 0, 22, 0, 22,
    0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22,
    0, 22, 0, 22, 6, 22, 0, 22, 0, 16, 0, 22,
    3, 22, 7, 15, 0, 19, 3, 22, 0, 22, 0, 19,
    0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22,
    0, 22, 0, 22, 0, 22, 16, 22, 0, 22, 0, 22,
    0, 22, 19, 22, 0, 16, 0, 22, 0, 22, 0, 19,
    22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0,
    22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0,
    22, 0, 22, 0, 22, 0, 22, 0, 0, 22, 22, 0,
    0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22,
    0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22,
    0, 22, 0, 3, 0, 22, 3, 22, 0, 22, 0, 22,
    0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22,
    0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22,
    3, 22, 0, 22, 0, 19, 3, 22, 0, 22, 0, 19,
    0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22,
    0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22,
    0, 22, 19, 22, 0, 22, 0, 22, 0, 22, 0, 19,
    0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22,
    0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22,
    0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22,
    0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22,
    0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22,
    0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22,
    0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22,
    0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22,
    0, 22, 0, 22, 0, 22, 0, 22, 0, 22, 0, 22,
)

# visible block -> distance band 0..3
DISTANCE_MAP = (
    0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1,
    2, 2, 2, 3, 3, 3,
)

# levels 4-6: pixels each half of a sliding door moves per frame, per distance
DOOR_SCALE_MULT3 = (
    4, 6, 9, 0,
)

# levels 4-6: same for wall indices >= 30
DOOR_SCALE_MULT4 = (
    0, 2, 4, 0,
)

# levels 10-11: pixels a two-part door moves per frame, per distance
DOOR_SCALE_MULT5 = (
    7, 11, 14, 0,
)

# levels 10-11: same for wall indices >= 30
DOOR_SCALE_MULT6 = (
    0, 2, 4, 0,
)

# levels 7-9: door bottom y per distance
DOOR_Y3 = (
    32, 32, 24, 0,
)

# levels 10-11: lower door part y per distance
DOOR_Y4 = (
    30, 24, 16, 48,
)

# levels 10-11: upper door part y per distance
DOOR_Y5 = (
    48, 52, 59, 58,
)

# level 12: door bottom y per distance
DOOR_Y6 = (
    58, 69, 90, 0,
)

# levels 4-6: door bottom y per distance
DOOR_Y7 = (
    59, 71, 88, 0,
)

# levels 4-6: x range (pixels) a sliding door may show in, per visible block
DOOR_COORDS_EXT = (
    0, 0, -24, 16, 32, 64, 72, 104, 112, 144, 160, 200,
    0, 0, 0, 0, -24, 48, 56, 120, 128, 200, 0, 0,
    -88, 32, 40, 136, 144, 264, 0, 0, 0, 0, 0, 0,
)

# levels 4-6: wall index -> first frame (for where the door button sits)
DOOR_XE = (
    0, 0, 0, 3, 3, 3, 3, 3, 8, 8, 8, 8,
    8, 13, 13, 13, 13, 13, 18, 18, 18, 18, 18, 0,
    0, 0, 0, 0, 0, 0, 30, 31,
)

# facing x 4 floor quadrants -> where in a view slot an item sits (0-3)
ITEM_POS_INDEX = (
    0, 1, 2, 3, 2, 0, 3, 1, 3, 2, 1, 0,
    1, 3, 0, 2,
)

# per visible block: x of an item in a wall niche
ITEM_NICHE_X = (
    -56, -8, 40, 88, 136, 184, 232, -72, 8, 88, 168, 248,
    -40, 88, 216, -88, 88, 264,
)

# distance x position -> sprite size (0 full, 1-3 smaller, -1 hidden)
ITEM_SCALE_INDEX = (
    -1, -1, 3, 3, 2, 2, 2, 2, 1, 1, 1, 1,
    0, 0, -1, -1, 37, 0,
)

# per visible block: slot used for clipping items seen through a door (-1 none)
ITEM_TILE_INDEX = (
    -1, -1, -1, -1, -1, -1, -1, -1, -1, 3, -1, -1,
    -1, 9, -1, 11, 12, 13,
)

# item icon -> floor sprite (0-13 large, 15+ small)
ITEM_SHAPE_MAP = (
    0, 0, 0, 4, 1, 2, 3, 4, 5, 6, 7, 7,
    18, 6, 15, 18, 20, 23, 19, 17, 21, 13, 9, 9,
    22, 31, 12, 35, 12, 12, 12, 11, 10, 28, 28, 26,
    27, 33, 29, 29, 34, 34, 34, 0, 8, 0, 37, 24,
    22, 23, 22, 23, 22, 23, 25, 35, 16, 30, 36, 24,
    28, 32, 18, 33, 30, 35, 28, 0, 32, 17, 17, 13,
    31, 9, 9, 21, 21, 15, 5, 12, 30, 30, 255, 255,
    255, 255, 255, 27, 27, 0,
)

# facing x 5: flying object position -> draw order
DRAW_OBJ_POS_INDEX = (
    0, 1, 2, 3, 4, 2, 0, 3, 1, 4, 2, 3,
    0, 1, 4, 1, 3, 0, 2, 4,
)

# direction x position: mirror a flying sprite?
FLIGHT_FLIP_INDEX = (
    0, 1, 0, 1, 0, 0, 1, 1, 1, 0, 1, 0,
    1, 1, 0, 0,
)

# floor sprite -> first THROWN.CPS sprite (-1 = use the floor sprite)
FLIGHT_SHAPE_MAP = (
    -1, -1, -1, 0, -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1, -1, 1, -1, -1, 3, -1, 5, -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1,
    4, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1,
    2, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1, -1, -1,
)

# visible block x position -> flying sprite size
FLIGHT_SCALE_INDEX = (
    -1, -1, -1, -1, -1, -1, -1, 3, -1, -1, 3, 3,
    -1, -1, 3, 3, -1, -1, 3, 3, -1, -1, 3, -1,
    -1, -1, -1, -1, -1, -1, -1, -1, 2, 2, 2, 2,
    2, 2, 2, 2, 2, 2, 2, 2, -1, -1, -1, -1,
    -1, 1, -1, 1, 1, 1, 1, 1, 1, -1, 1, -1,
    -1, -1, -1, -1, 0, 0, -1, -1, -1, -1, -1, -1,
)

# Sprite counts in the EOB1 item sheets.
NUM_LARGE_ITEM_SHAPES = 14     # ITEML1.CPS
NUM_SMALL_ITEM_SHAPES = 23     # ITEMS1.CPS (floor sprite ids 15+)
NUM_THROWN_ITEM_SHAPES = 12    # THROWN.CPS
NUM_ITEM_ICONS = 89            # ITEMICN.CPS, 16x16 each, 20 per row

# Floor quadrant an item lands in, by facing x clicked area
# (0/1 = near left/right of the party's square, 2/3 = far left/right).
DROP_POS_INDEX = (0, 1, 2, 3, 1, 3, 0, 2, 3, 2, 1, 0, 2, 0, 3, 1)

# Teleporter sparkle: 6 sprites (3 sizes x 2 pulse frames) in DECORATE.CPS,
# each x(8px), y, w(8px), h. From the engine's code rather than a data table.
TELEPORTER_SHAPE_DEFS = (
    12, 88, 2, 14, 12, 103, 1, 7, 12, 111, 1, 7,
    12, 119, 1, 5, 12, 125, 1, 5, 12, 131, 1, 3,
)

# Teleporter sparkle: for each of the 6 sprites, 13 (x, y) spots to draw it at.
TELEPORTER_COORDS = (
    12, 7, 26, 1, 62, 3, 12, 26, 42, 19, 64, 24,
    2, 45, 22, 37, 40, 50, 54, 39, 10, 62, 22, 73,
    62, 68, 6, 6, 42, 4, 55, 10, 4, 27, 26, 22,
    55, 29, 14, 42, 27, 53, 46, 40, 66, 48, 6, 71,
    6, 71, 45, 76, 10, 4, 20, 0, 46, 1, 12, 16,
    31, 16, 47, 16, 18, 24, 40, 29, 1, 33, 8, 42,
    17, 50, 47, 46, 31, 37, 2, 2, 1, 17, 1, 47,
    8, 30, 17, 14, 17, 38, 28, 1, 30, 25, 31, 51,
    36, 17, 38, 5, 40, 43, 47, 34, 0, 19, 5, 1,
    6, 8, 9, 12, 4, 26, 8, 31, 18, 5, 18, 21,
    22, 16, 26, 8, 26, 29, 10, 0, 10, 0, 0, 9,
    0, 30, 4, 17, 8, 22, 8, 6, 16, 0, 17, 13,
    18, 32, 21, 2, 20, 9, 22, 27, 26, 20, 26, 20,
)

TELEPORTER_WALL = 52           # wall index EOB1 uses for teleporter squares

# --- Monsters ---------------------------------------------------------------------------

# 27 bytes per monster type (see monsters.MonsterType)
MONSTER_PROPERTIES = (
    7, 18, 255, 1, 1, 4, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 0, 0, 0, 15, 0, 0, 2, 75, 2, 255, 0,
    7, 17, 2, 1, 1, 4, 0, 0, 0, 0, 0, 0, 0, 0, 2, 2, 0, 0, 0, 120, 0, 1, 56, 57, 0, 255, 0,
    5, 17, 1, 1, 1, 6, 0, 0, 0, 0, 0, 0, 0, 1, 12, 4, 0, 0, 0, 65, 0, 0, 66, 67, 0, 2, 0,
    8, 15, 2, 1, 1, 8, 0, 0, 0, 0, 0, 0, 0, 0, 0, 4, 0, 0, 0, 65, 0, 0, 73, 74, 0, 3, 0,
    4, 16, 2, 2, 1, 4, 1, 1, 4, 1, 0, 0, 0, 0, 66, 0, 0, 0, 0, 175, 0, 2, 54, 55, 4, 255, 20,
    5, 17, 3, 1, 1, 8, 0, 0, 0, 0, 0, 0, 0, 0, 8, 3, 0, 0, 0, 65, 0, 0, 47, 48, 0, 255, 0,
    6, 19, 2, 1, 1, 8, 0, 0, 0, 0, 0, 0, 0, 0, 18, 2, 0, 0, 0, 138, 2, 2, 49, 38, 0, 255, 0,
    3, 12, 7, 1, 1, 8, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 0, 0, 0, 218, 2, 0, 45, 46, 0, 255, 0,
    5, 7, 10, 1, 1, 8, 6, 0, 0, 0, 0, 0, 0, 0, 12, 4, 0, 0, 0, 220, 5, 0, 64, 65, 0, 7, 0,
    4, 15, 6, 2, 1, 8, 0, 1, 8, 0, 0, 0, 0, 0, 2, 3, 0, 0, 0, 207, 3, 1, 39, 40, 0, 255, 0,
    5, 13, 6, 3, 1, 8, 0, 1, 4, 0, 1, 4, 0, 0, 40, 3, 0, 0, 0, 120, 5, 2, 37, 36, 0, 255, 0,
    4, 13, 5, 2, 1, 4, 0, 1, 4, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 226, 4, 0, 62, 63, 0, 255, 0,
    4, 15, 4, 1, 1, 8, 4, 0, 0, 0, 0, 0, 0, 0, 32, 1, 0, 0, 0, 138, 2, 0, 43, 44, 0, 255, 60,
    255, 7, 10, 1, 3, 8, 0, 0, 0, 0, 0, 0, 0, 0, 2, 2, 0, 0, 0, 16, 39, 2, 68, 69, 0, 255, 100,
    255, 7, 9, 1, 3, 4, 0, 0, 0, 0, 0, 0, 0, 0, 66, 3, 0, 0, 0, 208, 7, 0, 31, 255, 8, 255, 0,
    3, 13, 7, 1, 1, 6, 0, 0, 0, 0, 0, 0, 0, 0, 64, 2, 0, 0, 0, 136, 19, 2, 41, 42, 2, 255, 60,
    5, 13, 7, 1, 1, 6, 0, 0, 0, 0, 0, 0, 0, 0, 64, 2, 0, 0, 0, 136, 19, 0, 52, 53, 2, 255, 0,
    5, 11, 8, 1, 5, 20, 0, 0, 0, 0, 0, 0, 0, 0, 66, 0, 0, 0, 0, 64, 31, 0, 58, 59, 255, 255, 90,
    2, 15, 5, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 130, 2, 0, 0, 0, 14, 1, 2, 60, 61, 0, 255, 0,
    254, 13, 8, 1, 6, 4, 0, 0, 0, 0, 0, 0, 0, 0, 2, 2, 0, 0, 0, 160, 15, 2, 72, 71, 0, 255, 50,
    4, 13, 7, 1, 1, 10, 0, 0, 0, 0, 0, 0, 0, 0, 2, 2, 0, 0, 0, 207, 3, 1, 51, 50, 0, 255, 40,
    0, 5, 35, 1, 1, 100, 0, 0, 0, 0, 0, 0, 0, 0, 66, 0, 0, 0, 0, 176, 54, 2, 255, 255, 255, 255, 100,
)

# [anim step * 16 + party facing * 4 + monster facing] -> frame 1-6 (negative: mirrored); for monsters with type flag 2
MONSTER_FRAMES_1 = (
    4, -2, 1, 3, 3, 4, -2, 1, 1, 3, 4, -2, -2, 1, 3, 4,
    -4, -3, -1, 2, 2, -4, -3, -1, -1, 2, -4, -3, -3, -1, 2, -4,
)

# the same for all other monsters
MONSTER_FRAMES_2 = (
    4, -2, 1, 3, 3, 4, -2, 1, 1, 3, 4, -2, -2, 1, 3, 4,
    4, -3, 1, 2, 2, 4, -3, 1, 1, 2, 4, -3, -3, 1, 2, 4,
)

# monster sheet rectangles: x(8px), y, w(8px), h; 18 entries per sheet layout (6 used)
MONSTER_SHAPE_DEFS = (
    0, 0, 7, 96,
    7, 40, 12, 56,
    19, 40, 12, 56,
    31, 0, 7, 96,
    0, 96, 7, 96,
    7, 96, 7, 96,
    14, 96, 5, 56,
    7, 0, 7, 40,
    14, 0, 7, 40,
    19, 96, 5, 56,
    24, 96, 5, 56,
    29, 96, 5, 56,
    14, 152, 3, 32,
    17, 160, 4, 24,
    21, 160, 4, 24,
    25, 152, 3, 32,
    28, 152, 3, 32,
    31, 152, 3, 32,
    0, 0, 7, 96,
    7, 0, 7, 96,
    14, 0, 7, 96,
    21, 0, 7, 96,
    28, 0, 7, 96,
    0, 96, 7, 96,
    7, 96, 5, 56,
    12, 96, 5, 56,
    17, 96, 5, 56,
    22, 96, 5, 56,
    27, 96, 5, 56,
    32, 96, 5, 56,
    7, 152, 3, 32,
    10, 152, 3, 32,
    13, 152, 3, 32,
    16, 152, 3, 32,
    19, 152, 3, 32,
    22, 152, 3, 32,
    0, 0, 10, 88,
    10, 0, 10, 88,
    20, 0, 10, 88,
    30, 0, 10, 88,
    0, 88, 10, 88,
    10, 88, 10, 88,
)

# block number change for a step N, E, S, W
MONSTER_STEP_DELTA = (
    -32, 1, 32, -1,
)

# direction changes (in eighths) a walking monster tries, in turn
MONSTER_STEP_TRIES_A = (
    7, -6, 5, -4, 3, -2, 1, 0,
)

# the alternative order (the two swap every 10 steps)
MONSTER_STEP_TRIES_B = (
    -7, 6, -5, 4, -3, 2, -1, 0,
)

# a lone monster's quarter of the square when it faces N/E/S/W
MONSTER_SUB_POS_BY_DIR = (
    0, 1, 3, 2,
)

# [dir & 1][i]: quarters to try (xor the monster's direction)
MONSTER_FREE_POS_ORDER = (
    0, 1, 2, 3, 0, 2, 1, 3,
)

# [dir * 4 + quarter]: may a monster in this quarter strike the party ahead
MONSTER_CAN_ATTACK = (
    1, 1, 0, 0, 0, 1, 0, 1, 0, 0, 1, 1, 1, 0, 1, 0,
)

# [dir * 4 + quarter]: which of a pair of party columns it strikes
MONSTER_ATTACK_SIDE = (
    0, 1, 0, 1, 0, 0, 1, 1, 1, 0, 1, 0, 1, 1, 0, 0,
)

# [party facing * 4 + monster dir]: which order table below to use
MONSTER_ATTACK_ROW = (
    2, 3, 0, 1, 1, 2, 3, 0, 0, 1, 2, 3, 3, 0, 1, 2,
)

# party places a monster's blow can land on, in order (6 per row)
MONSTER_ATTACK_ORDER = (
    1, 0, 3, 2, 5, 4,
    0, 1, 2, 3, 4, 5,
    5, 3, 1, 4, 2, 0,
    1, 3, 5, 0, 2, 4,
    4, 5, 2, 3, 0, 1,
    5, 4, 3, 2, 1, 0,
    0, 2, 4, 1, 3, 5,
    4, 2, 0, 5, 3, 1,
)

# [party facing * 8 + (character & 1) * 4]: quarters a melee blow reaches, nearest first
MONSTER_PROXIMITY = (
    2, 3, 0, 1, 3, 2, 1, 0, 0, 2, 1, 3, 2, 0, 3, 1,
    1, 0, 3, 2, 0, 1, 2, 3, 3, 1, 0, 2, 1, 3, 2, 0,
)

# [dir * 16 + pos * 4]: quarters next to a position, nearest first
FIND_BLOCK_MONSTERS = (
    4, 2, 1, 3, 4, 3, 0, 2, 4, 0, 3, 1, 4, 1, 2, 0,
    4, 1, 2, 3, 4, 0, 3, 2, 4, 3, 0, 1, 4, 2, 1, 0,
    4, 2, 1, 3, 4, 3, 0, 2, 4, 0, 3, 1, 4, 1, 2, 0,
    4, 1, 2, 3, 4, 0, 3, 2, 4, 3, 0, 1, 4, 2, 1, 0,
)

# direction (in eighths, -1 none) towards a target, by direction bits
MONSTER_DIR_CHANGE = (
    -1, 6, 2, -1, 4, 5, 3, -1, 0, 7, 1, -1, -1, -1, -1, -1,
)


# Turning undead (the original's turnUndeadEffect, from EOB.EXE): the d20 roll a
# cleric needs, at [turn_undead_resist * 14 + min(level, 14)]; 0 always turns,
# 255 destroys, 99 can't.
TURN_UNDEAD_EFFECT = (
    10, 7, 4, 0, 0, 255, 255, 255, 255, 255, 255, 255, 255, 255,
    13, 10, 7, 4, 0, 0, 255, 255, 255, 255, 255, 255, 255, 255,
    16, 13, 10, 7, 4, 0, 0, 255, 255, 255, 255, 255, 255, 255,
    19, 16, 13, 10, 7, 4, 0, 0, 255, 255, 255, 255, 255, 255,
    20, 19, 16, 13, 10, 7, 4, 0, 0, 255, 255, 255, 255, 255,
    99, 20, 19, 16, 13, 10, 7, 4, 0, 0, 0, 255, 255, 0,
    99, 99, 20, 19, 16, 13, 10, 7, 4, 0, 0, 0, 0, 255,
    99, 99, 99, 20, 19, 16, 13, 10, 7, 4, 4, 0, 0, 0,
    99, 99, 99, 99, 20, 19, 16, 13, 10, 7, 7, 4, 4, 0,
    99, 99, 99, 99, 99, 20, 19, 16, 13, 10, 10, 7, 7, 4,
)


# Wall flags of indices 0-24 before the level's .INF adds its own
# (kEoB1WllFlagPresetDOS; resetWallData; moved here from assets.py, trilogy build).
WALL_FLAG_PRESET = bytes([
    0x07, 0x00, 0x40, 0xA8, 0x88, 0x88, 0x88, 0x9F,
    0xA8, 0x88, 0x88, 0x88, 0x9F, 0xAA, 0x8A, 0x8A,
    0x8A, 0x9F, 0xAA, 0x8A, 0x8A, 0x8A, 0x9F, 0x03,
    0x03,
])

# drawMonsters' rule for size-1 (u30) monsters differs in EOB2 (trilogy build).
SIZE1_MONSTER_EOB2_POS = False

# drawBlockObject rounds sprites to even columns in EOB1 only (trilogy build).
EVEN_COLUMNS = True

# Item sprite sheets (loadItemsAndDecorationsShapes; trilogy build): sprites per
# column, pixels between them, and whether smaller sizes are drawn under each one.
ITEM_SHEET_ROWS, ITEM_SHEET_STEP, ITEM_SIZES_IN_SHEET = 3, 64, True


# --- (trilogy build, E5) Spells: moved here from spells.py, magic.py and camp.py, unchanged ---
# Spell numbers: mage list n is spell n (our Identify, mage 26, is spell 53); cleric list n is n + 25.
CLERIC_OFFSET = 25
IDENTIFY_ADDITION = (26, 53)       # (our addition: Identify, (mage list number, spell number))
MAGE_LIST = ('', 'Armor', 'Burning Hands', 'Detect Magic', 'Magic Missile', 'Read Magic', 'Shield', 'Shocking Grasp',
 'Invisibility', 'Knock', "M's Acid Arrow", 'Stinking Cloud', 'Dispel Magic', 'Fireball', 'Flame Arrow',
 'Haste', 'Hold Person', "Invisibility 10'", 'Lightning Bolt', 'Vampiric Touch', 'Fear', 'Ice Storm',
 'Stoneskin', 'Cloudkill', 'Cone of Cold', 'Hold Monster', 'Identify')
CLERIC_LIST = ('', 'Bless', 'Cure Light Wnds', 'Cause Light Wnds', 'Detect Magic', 'Protect-Evil', 'Aid', 'Flame Blade',
 'Hold Person', 'Slow Poison', 'Create Food', 'Dispel Magic', 'Magical Vestment', 'Prayer',
 'Remove Paralysis', 'Cure Serious', 'Cause Serious', 'Neutral-Poison', "Protect-Evil 10'",
 'Protect-Lightning', 'Cure Critical', 'Cause Critical', 'Flame Strike', 'Raise Dead', 'Lay on Hands')
MAGE_LEVELS = (1, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3, 3, 3, 4, 4, 4, 5, 5, 5, 1, 0)
CLERIC_LEVELS = (1, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4, 4, 4, 5, 5, 5, 5, 1, 0)
SPELL_NAMES = ('', 'armor', 'burning hands', 'detect magic', 'magic missile', '', 'shield', 'shocking grasp',
 'invisibility', '', "melf's acid arrow", 'stinking cloud', 'dispel magic', 'fireball', 'flame arrow',
 'haste', 'hold person', "invisibility 10' radius", 'lightning bolt', 'vampiric touch', 'fear', 'ice storm',
 'stoneskin', 'cloudkill', 'cone of cold', 'hold monster', 'bless', 'cure light wounds', 'cause light wounds',
 'detect magic', 'protection from evil', 'aid', 'flame blade', 'hold person', 'slow poison', 'create food',
 'dispel magic', 'magical vestment', 'prayer', 'remove paralysis', 'cure serious wounds',
 'cause serious wounds', 'neutralize poison', "protection from evil 10' radius", 'protection from lightning',
 'cure critical wounds', 'cause critical wounds', 'flame strike', 'raise dead', 'lay on hands', '', '', '',
 'identify')
SPELL_FLAGS = ((0, 0, 0), (51, 1, 0), (256, 0, 33), (76, 2, 0), (256, 0, 1), (0, 0, 0), (139, 8, 0), (1160, 0, 3),
 (33, 64, 0), (0, 0, 0), (256, 0, 17), (0, 0, 0), (160, 0, 0), (256, 0, 33), (256, 0, 17), (584, 65536, 0),
 (256, 0, 0), (576, 64, 0), (256, 0, 3), (1160, 0, 1), (256, 0, 0), (256, 0, 65), (51, 1, 0), (0, 0, 0),
 (256, 0, 65), (256, 0, 0), (92, 1024, 0), (32, 0, 0), (256, 0, 1), (76, 2, 0), (41, 2048, 0), (57, 0, 0),
 (9224, 0, 33), (256, 0, 0), (40, 8192, 0), (64, 0, 0), (160, 0, 0), (153, 16384, 0), (76, 32768, 0),
 (64, 0, 0), (32, 0, 0), (256, 0, 1), (32, 0, 0), (584, 2048, 0), (0, 0, 0), (32, 0, 0), (256, 0, 1),
 (256, 0, 33), (32, 0, 0), (32, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (160, 0, 0))
SPELL_TIMING = {3: (0, 546, 2),
 6: (0, 546, 5),
 7: (0, 546, 1),
 15: (3, 546, 1),
 19: (0, 546, 1),
 26: (6, 546, 0),
 29: (0, 546, 2),
 30: (0, 546, 3),
 31: (1, 546, 1),
 32: (4, 546, 1),
 34: (0, 32760, 1),
 37: (0, 546, 5),
 38: (0, 546, 1),
 43: (0, 546, 3)}
SPELL_SOUNDS = (0, 92, 87, 95, 85, 0, 92, 88, 94, 0, 96, 0, 97, 98, 99, 100, 101, 94, 31, 102, 103, 89, 93, 0, 118, 101, 91,
 104, 107, 95, 110, 91, 99, 101, 111, 112, 97, 113, 91, 114, 105, 108, 115, 110, 116, 106, 108, 98, 117, 104,
 117, 117, 117, 95)
WAND_SPELLS = (0, 18, 24, 40, 13, -1, 4)
BURNING_HANDS_DEST = (2, 3, 0, 2, 0, 1, 1, 3)
CONE_OF_COLD_DEST = ((-32, -64, -63, -65, -96, -97, -95), (1, 2, -30, 34, 3, -29, 35), (32, 64, 63, 65, 96, 95, 97),
 (-1, -2, 30, -34, -3, 29, -35))
MAGIC_OBJECTS = ((4, 255, 65, 9), (10, 255, 4, 5), (13, 255, 122, 6), (14, 255, 12, 5), (16, 255, 74, 10), (18, 6, 56, 7),
 (21, 6, 122, 8), (25, 255, 74, 10), (47, 255, 75, 6), (50, 255, 9, 7), (51, 255, 9, 10), (52, 255, 9, 10))
SPELL_OBJECT = {4: 0, 10: 1, 13: 2, 14: 3, 16: 4, 18: 5, 21: 6, 25: 7, 33: 4, 47: 8}
EXP_TABLE_OF = (2, 0, 0, 0, 1, 0, 1, 1, 0)
NUM_SPELLS_MAGE = (1, 0, 0, 0, 0, 2, 0, 0, 0, 0, 2, 1, 0, 0, 0, 3, 2, 0, 0, 0, 4, 2, 1, 0, 0, 4, 2, 2, 0, 0, 4, 3, 2, 1, 0, 4,
 3, 3, 2, 0, 4, 3, 3, 2, 1, 4, 4, 3, 2, 2, 4, 4, 4, 3, 3)
NUM_SPELLS_CLERIC = (1, 0, 0, 0, 0, 2, 0, 0, 0, 0, 2, 1, 0, 0, 0, 3, 2, 0, 0, 0, 3, 3, 1, 0, 0, 3, 3, 2, 0, 0, 3, 3, 2, 1, 0, 3,
 3, 3, 2, 0, 4, 4, 3, 2, 1, 4, 4, 3, 3, 2)
NUM_SPELLS_WIS_ADJ = (0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 2, 0, 0, 0, 0, 2, 1, 0, 0, 0, 2, 2, 0, 0, 0, 2, 2, 1, 0, 0, 2, 2, 1, 1, 0, 3,
 2, 1, 2, 0)
NUM_SPELLS_PAL = (1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1,
 0, 0, 0, 0, 1, 0, 0, 0, 0, 2, 0, 0, 0, 0, 2, 1, 0, 0, 0, 2, 2, 0, 0, 0)
BOOK_TAB_NAMES = ('1ST', '2ND', '3RD', '4TH', '5TH')
LIGHTNING_OBJECT = 5                 # the magic object that goes on through what it hits
BOOK_PAGES = 5                       # spell levels in the book (the memorise page's stride too)
# What each spell does when cast (spells._start_<name>), when its effect ends on a
# character (spells._end_<name>) and when its flight hits (magic._hit_<name>).
SPELL_START = {53: "identify", 1: "armor", 2: "burning_hands", 3: "detect_magic", 7: "shocking_grasp",
               12: "dispel_magic", 19: "vampiric_touch", 20: "fear", 22: "stoneskin", 24: "cone_of_cold",
               27: "cure_light_wounds", 28: "cause_light_wounds", 29: "detect_magic", 31: "aid",
               32: "flame_blade", 34: "slow_poison", 35: "create_food", 36: "dispel_magic",
               39: "remove_paralysis", 40: "cure_serious_wounds", 41: "cause_serious_wounds",
               42: "neutralize_poison", 45: "cure_critical_wounds", 46: "cause_critical_wounds",
               48: "raise_dead", 49: "lay_on_hands",
               4: "flying", 10: "flying", 13: "flying", 14: "flying", 16: "flying", 18: "flying", 21: "flying",
               25: "flying", 33: "flying", 47: "flying"}
SPELL_END = {7: "magic_weapon", 19: "vampiric_touch", 31: "aid", 32: "magic_weapon", 34: "slow_poison"}
SPELL_HIT = {4: "magic_missile", 10: "acid_arrow", 13: "fireball", 18: "lightning_bolt", 14: "flame_arrow",
             16: "hold_person", 33: "hold_person", 25: "hold_monster", 21: "ice_storm", 47: "flame_strike",
             50: "monster_lightning", 51: "monster_death_spell", 52: "monster_disintegrate"}
NUM_SPELLS_STRIDE = 5                # entries per character level in the NUM_SPELLS_* tables
BURNING_HANDS_STRIDE, BURNING_HANDS_TARGETS = 2, 2   # (spellCallback_start_burningHands)
CLERIC_AVAILABLE = 0x7BFFFF          # which cleric spells clerics may pray for (gui_eob _clericSpellAvltyFlags)
PALADIN_AVAILABLE = 0x800FF2         # ... and paladins
# The spellbook below the view (gui_drawSpellbook, the button table): EOB1's
BOOK_COORDS = {"tab": (71, 122, 21, 9), "tab_text": (2, 1), "list": (71, 131, 105, 44), "line": (73, 132, 6),
               "abort_text": (73, 168), "abort_box": None, "scroll_box": None,
               "grid_x": (68, 98, 128, 144), "grid_y": (130, 146, 152),
               "tab_buttons": tuple((71 + 21 * i, 122, 20, 8) for i in range(5)),
               "line_buttons": tuple((75, 132 + 6 * i, 97, 6) for i in range(6)),
               "abort_button": (75, 168, 97, 6), "scroll_button": None, "area": (71, 122, 105, 53)}
INVISIBILITY_SPELL = 8               # attacking or an offensive spell ends it (castSpell: GI_EOB1 ? 8 : 10)
HEAL_SPELLS = (2, 15, 20)            # cleric list: cure light / serious / critical (restParty_checkHealSpells)
LAY_ON_HANDS = 24                    # cleric list: a paladin's, refilled while resting

# --- (trilogy build, E6) The NPCs, moved from npc.py ---------------------------------------------
NPC_NAMES = ("Anya", "Beohram", "Kirath", "Ileria", "Tyrra", "Tod Uphill", "Taghor", "Dohrum",
             "Keirgar")

# The NPCs as they join (kEoB1NpcPresets): str, str ext, int, wis, dex, con,
# cha, hp, hp max, armour class, race/sex, class, alignment, portrait,
# food, levels (3), experience (3), mage spell flags, inventory {slot: item template}.
NPC_PRESETS = (
    (18, 59, 5, 11, 14, 16, 9, 45, 45, 10, 1, 0, 2, -1, 100, (4, 0, 0), (0x1F40, 0, 0), 0x00000000, {}),
    (17, 0, 9, 15, 13, 18, 17, 55, 55, 10, 0, 0, 0, -2, 100, (7, 0, 0), (0x130B0, 0, 0), 0x00000000, {}),
    (11, 0, 17, 13, 18, 8, 12, 20, 20, 10, 4, 3, 4, -3, 100, (7, 0, 0), (0x11170, 0, 0), 0x00B3126B, {}),
    (10, 0, 12, 9, 15, 17, 17, 52, 52, 10, 4, 4, 0, -4, 100, (6, 0, 0), (0x4E20, 0, 0), 0xFFFFFFFF, {}),
    (16, 0, 14, 16, 18, 17, 7, 45, 45, 10, 1, 1, 2, -5, 100, (6, 0, 0), (0xCF08, 0, 0), 0x00000000, {}),
    (17, 0, 11, 14, 19, 18, 16, 32, 32, 10, 10, 5, 5, -6, 100, (5, 0, 0), (0x2D3F, 0, 0), 0x00000000, {}),
    (17, 0, 11, 15, 15, 19, 9, 3, 45, 3, 6, 0, 1, -7, 25, (5, 0, 0), (0x3F6A, 0, 0), 0x00000000,
     {0: 0x24, 17: 0x29, 19: 0x2B}),
    (18, 29, 13, 11, 16, 17, 14, 28, 28, 10, 6, 0, 0, -8, 100, (3, 0, 0), (0x13A0, 0, 0), 0x00000000,
     {0: 0x24, 2: 0x30, 3: 0x37, 4: 0x37, 17: 0x29, 19: 0x2B}),
    (18, 92, 15, 15, 12, 19, 17, 3, 45, 3, 6, 0, 1, -9, 25, (5, 0, 0), (0x1F40, 0, 0), 0x00000000, {}),
)

# Where each NPC picture is in OUTTAKE.CPS: x / 8, y, width / 8, height.
NPC_SHP_DATA = (
    0x00, 0x00, 0x06, 0x40, 0x06, 0x00, 0x07, 0x48, 0x0D, 0x00, 0x06, 0x30, 0x13, 0x00, 0x05, 0x38,
    0x18, 0x00, 0x05, 0x38, 0x1D, 0x00, 0x05, 0x38, 0x22, 0x00, 0x06, 0x48, 0x00, 0x48, 0x06, 0x56,
    0x06, 0x48, 0x05, 0x40, 0x0B, 0x48, 0x05, 0x40, 0x10, 0x48, 0x05, 0x30, 0x06, 0x88, 0x03, 0x18,
    0x09, 0x88, 0x03, 0x18, 0x0C, 0x88, 0x03, 0x18, 0x0F, 0x88, 0x03, 0x18, 0x12, 0x88, 0x03, 0x18,
    0x15, 0x88, 0x03, 0x18, 0x18, 0x48, 0x06, 0x58, 0x1E, 0x48, 0x0A, 0x48,
)

NPC_FACES = ("OUTTAKE.CPS", 160, 10)     # the NPC portraits: file, y, count (32 x 32 each, from x 0)
HORN_STRINGS = ()                        # (EOB2's horn; EOB1 has none)
HORN_SOUNDS = ()
RESERVE_PLACE = None                     # (our addition, E6) EOB1's reserve waits with the dwarven cleric (npc.py)

# --- (trilogy build, E7) Character generation and the new party, moved from party.py ---------
# Starting levels per class code (three class types), and how many classes the
# starting experience is split between (kEoB1ChargenStartLevelsDOS).
START_LEVELS = (
    (3, 0, 0, 1), (3, 0, 0, 1), (3, 0, 0, 1), (3, 0, 0, 1), (3, 0, 0, 1), (4, 0, 0, 1),
    (2, 2, 0, 2), (2, 3, 0, 2), (2, 2, 0, 2), (1, 1, 2, 3), (3, 2, 0, 2), (2, 3, 0, 2),
    (1, 2, 1, 3), (2, 2, 0, 2), (2, 2, 0, 2),
)
START_EXPERIENCE = 5000                  # generateStats: split between the classes
MAGE_START_BOOK = 0x26C                  # finish: a new mage's spell book
CHARGEN_PALETTE = "EOBPAL.COL"
CHARGEN_FACES = 44                       # faces this game's own CHARGENA.CPS holds
RECORD_FACES = 44                        # (E3-6) faces its save record holds as they are (faces.stand_in)
CLASS_MODIFIER_FLAGS = (0x01, 0x01, 0x05, 0x02, 0x04, 0x08, 0x05, 0x09, 0x03, 0x0B, 0x0A,
                        0x0C, 0x07, 0x05, 0x06)       # kEoB1ClassModifierFlagsDOS
MAIN_MENU = ("LOAD GAME IN PROGRESS", "START A NEW PARTY", "EXIT TO DOS")
MAIN_MENU_ACTIONS = ("load", "new", "quit")
# Starting equipment by class (CharacterGenerator::finish, GI_EOB1): pairs of
# (item template, slot) with slot -1 = a free hand, 2 = backpack; four per class.
START_ITEMS = (1, 17, 2, 17, 46, -1, 4, -1, 5, -1, 6, 2, 7, -1, 8, -1, 9, 21, 10, 2, 31, 2)
START_ITEMS_INDEX = (
    4, 8, 0, -1, 4, 3, 0, -1, 4, 10, 0, 8, 3, 6, 1, -1, 2, 7, 0, -1,
    4, 5, 0, -1, 4, 7, 0, 8, 4, 5, 0, 8, 4, 6, 8, 8, 4, 6, 5, 8,
    3, 6, 5, -1, 2, 7, 5, 0, 4, 6, 7, 0, 4, 3, 7, 0, 2, 6, 7, 1,
)
MAX_ITEMS = 500                          # (E7) the item table, as its saves hold it
GUI_FRAME = (135, 130, 132)               # (E7) the boxes: light, dark, fill (guiSettings colours)
MAIN_MENU_XY = (80, 168)
MAIN_MENU_PICTURE = None                  # (E7) EOB1: INTRO.CPS with the menu's boxes (menus.py)

# --- (trilogy build, E8) Sound ---------------------------------------------------------------------
ADLIB_VERSION = 1                        # the AdLib driver's version (SoundPC_v1: GI_EOB1 1)

# (trilogy build, E10a) sound around play
MENU_SOUND_FILE = ""                     # the main menu loads no sound file (EOB1 keeps ADLIB.DAT)
MENU_SOUND_SET = "ingame"                # (E10b) the main menu's Amiga set (as before)
CHARGEN_SONG = ("ADLIB.DAT", 20)         # character creation's song (CharacterGenerator::_trackNo: GI_EOB1 20)
AMBIENT_SOUNDS = (30,)                   # the background sound (runLoop: GI_EOB1 ? 30 ...)
AMBIENT_LEVELS = (1, 2, 3)               # ... only on levels 1-3 (runLoop: _currentLevel == 0 || > 3 is silent)

# --- (trilogy build, E9) The save file -----------------------------------------------------------
from games.layout import SaveLayout
SAVE_LAYOUT = SaveLayout(                # EOBDATA.SAV, 33,101 bytes (saveAsOriginalSaveFile: GI_EOB1)
    header=0, char_size=243, hp16=False, spell_bytes=30, raw_effect_flags=False, has_sub=False,
    flags32=False, script_pad=False, num_flags=12, items=500, levels=12, level_part=2040,
    monster_size=28, walls_of_force=0, tail=99)
ORIGINAL_SAVE_NAMES = ("EOBDATA.SAV",)   # the regular game's save (importOriginalSaveFile: GI_EOB1, one)


# (trilogy build, E10b) the Amiga sound tables (games/eob1/amiga_data.py)
from games.amiga_tables import AmigaTables as _AmigaTables
from games.eob1 import amiga_data as _ad
AMIGA = _AmigaTables(sound_map=_ad.SOUND_MAP, sets=_ad.SETS, songs=_ad.SONGS,
                     level_sounds_1=_ad.LEVEL_SOUNDS_1, level_sounds_2=_ad.LEVEL_SOUNDS_2)

# (trilogy build, E10b; our addition) substitutes for the originals' gaps: none for EOB1
SOUND_SUBSTITUTES = {"adlib": {}, "amiga": {}}
QUIET_GAPS = frozenset()

# (trilogy build, E11a; our additions) the gambits' mage spells left out (no spell in EOB1:
# Read Magic, Knock), and the combat log's monster names (moved from combat.py unchanged)
GAMBIT_SKIP_MAGE = (5, 9)
# The monsters' names (the original has none): by their pictures' files.
# (our change, 2026-12-21) Shindia (monster type 11, only her) has three times the hit points she rolls; and four drow
# stand in the corridor to her door on level 10, (21, 23) and (21, 24), facing the way in. The level's two sheets are
# hers and the mantis warriors': the drow's is a third (sheet: as LevelInfo.monster_sets). Drops as level 7's drow.
MONSTER_HP_TIMES = {11: 3}
EXTRA_MONSTERS = {10: {"type": 12, "sheet": (1, "DROWELF"), "rand_item": 45,
                       "at": ((757, 0, 0), (757, 1, 0), (789, 0, 0), (789, 1, 0))}}
MONSTER_NAMES = {
    "KOBOLD": "Kobold", "LEECH": "Giant Leech", "ZOMBIE": "Zombie", "SKELETON": "Skeleton",
    "KUOTOA": "Kuo-Toa", "FLIND": "Flind", "SPIDER": "Giant Spider", "DWARF": "Dwarf",
    "KENKU": "Kenku", "MAGE": "Dark Mage", "DROWELF": "Drow Elf", "SKELWAR": "Skeleton Warrior",
    "DRIDER": "Drider", "HELLHND": "Hell Hound", "RUST": "Rust Monster", "DISBEAST": "Displacer Beast",
    "MANTIS": "Mantis Warrior", "XORN": "Xorn", "MFLAYER": "Mind Flayer",
    "XANATH": "Xanathar", "GOLEM": "Stone Golem",
}

# (trilogy build, E12) Per class code: the bits scripts and items test - 1 fighter, 2 mage,
# 4 cleric, 8 thief (EOB1: paladins count as fighter + cleric, rangers as fighters).
CLASS_FLAGS = (0x01, 0x01, 0x05, 0x02, 0x04, 0x08, 0x05, 0x09, 0x03, 0x0B, 0x0A,
               0x0C, 0x07, 0x05, 0x06)
# (E12) The GUI colours that differ between the games (EoBEngine::_guiSettingsVGA.colors:
# frame1/2, fill, sfill, barGraph, inactiveTab frame1/2, fill), as hud.py names them.
GUI_COLOURS = {"FRAME_LIGHT": 135, "FRAME_DARK": 130, "FILL": 132, "SFILL": 180, "BAR_BACK": 133,
               "TAB_LIGHT": 184, "TAB_DARK": 177, "TAB_FILL": 180}
# (E12) Who may pray for spells in camp (selectCharacterDialogue: EOB1 0x04 - paladins are 0x05).
PRAY_CLASS_FLAGS = 0x04
# Levels whose doors slide sideways - their buttons sit off the door (clickedDoorSwitch:
# EOB1 only, levels 4-6).
SLIDING_DOOR_LEVELS = (4, 5, 6)
# clickedDoorPry: the stuck door that forcing turns into wall 8 (else 18).
PRY_DOOR_WALL = 30

# (our addition) The dart holes of level 8 ("The Dart Traps": twelve, filled from the hand with a
# dart - type 15 or 4) take darts the kenku level's traps fire (level 6). Its two big traps fire
# four darts once each (level flags 0, 1). With fewer darts about than holes still empty, a spent
# one is armed again as the party steps on it (Game._restock_darts).
DART_RESTOCK = {"level": 6, "traps": {445: 0, 357: 1}, "holes_level": 8, "hole_wall": 49,
                "holes": (88, 89, 90, 91, 92, 125, 157, 184, 185, 186, 187, 188), "types": (15, 4)}
