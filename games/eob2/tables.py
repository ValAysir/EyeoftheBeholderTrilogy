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

"""games/eob2/tables.py - Eye of the Beholder 2's fixed tables (from ScummVM's
devtools/create_kyradat/resources/eob2_dos*.h), filled step by step
(docs/TRILOGY_DESIGN.md, section 6). A table whose EOB2 values equal EOB1's is
EOB1's own (the comment names the EOB2 symbol); the rest are EOB2's values.
Step E2: the view."""
from games.eob1 import tables as _eob1

# --- The view (step E2) -------------------------------------------------------
# The same values as EOB1's:
SHAPE_COORDS = _eob1.SHAPE_COORDS                 # kEoB2DscShapeCoordsDOS
DOOR_SCALE_MULT1 = _eob1.DOOR_SCALE_MULT1         # kEoB2DscDoorScaleMult1DOS
DOOR_SCALE_MULT2 = _eob1.DOOR_SCALE_MULT2         # kEoB2DscDoorScaleMult2DOS
DECO_SHAPE_INDEX = _eob1.DECO_SHAPE_INDEX         # kEoB2DscShapeIndexDOS
DECO_X = _eob1.DECO_X                             # kEoB2DscXDOS
DRAW_ORDER = _eob1.DRAW_ORDER                     # kEoB2DscTileIndexDOS
CLIP_DATA1 = _eob1.CLIP_DATA1                     # kEoB2DscDimData1DOS
CLIP_DATA2 = _eob1.CLIP_DATA2                     # kEoB2DscDimData2DOS
DISTANCE_MAP = _eob1.DISTANCE_MAP                 # kEoB2DscDimMapDOS
ITEM_POS_INDEX = _eob1.ITEM_POS_INDEX             # kEoB2DscItemPosIndexDOS
ITEM_NICHE_X = _eob1.ITEM_NICHE_X                 # kEoB2DscItemShpXDOS
ITEM_SCALE_INDEX = _eob1.ITEM_SCALE_INDEX         # kEoB2DscItemScaleIndexDOS
ITEM_TILE_INDEX = _eob1.ITEM_TILE_INDEX           # kEoB2DscItemTileIndexDOS
DRAW_OBJ_POS_INDEX = _eob1.DRAW_OBJ_POS_INDEX     # kEoB2DrawObjPosIndexDOS
FLIGHT_FLIP_INDEX = _eob1.FLIGHT_FLIP_INDEX       # kEoB2FlightObjFlipIndexDOS
FLIGHT_SCALE_INDEX = _eob1.FLIGHT_SCALE_INDEX     # kEoB2FlightObjSclIndexDOS
TELEPORTER_COORDS = _eob1.TELEPORTER_COORDS       # kEoB2DscTelptrShpCoordsDOS
TELEPORTER_SHAPE_DEFS = _eob1.TELEPORTER_SHAPE_DEFS   # EoBCoreEngine::_teleporterShapeDefs (both games)
MONSTER_FRAMES_1 = _eob1.MONSTER_FRAMES_1         # kEoB2DscMonsterFrmOffsTbl1DOS
MONSTER_FRAMES_2 = _eob1.MONSTER_FRAMES_2         # kEoB2DscMonsterFrmOffsTbl2DOS
MONSTER_SHAPE_DEFS = _eob1.MONSTER_SHAPE_DEFS     # kEoB2EncodeMonsterDefsDOS

TELEPORTER_WALL = 44                    # _teleporterWallId (EOB1: 52)
NUM_LARGE_ITEM_SHAPES = 11              # _numLargeItemShapes (EOB1: 14)
NUM_SMALL_ITEM_SHAPES = 26              # _numSmallItemShapes (EOB1: 23)
NUM_THROWN_ITEM_SHAPES = 9              # _numThrownItemShapes (EOB1: 12)
# (our fix) The flying spells' pictures (MAGIC_OBJECTS' sprites 9-12) are in THROWN.CPS beside
# the 9 item sprites, in larger cells (x8, y, w8, h): fireball, lightning bolt, ice storm, magic
# missile - measured from the sheet. Smaller sizes are shrunk from them, as the items'.
THROWN_SPELL_CELLS = {9: (8, 0, 6, 32), 10: (8, 32, 6, 32), 11: (8, 64, 6, 32), 12: (8, 96, 6, 32)}  # (kyra: _spellShapes, 6 wide)
# (our fix, 15 Dec) The enhanced graphics' names of those 13 sprites: EOB1's number for the same
# thing (its THROWN.CPS is laid out differently), so a picture redrawn once - in hires/common -
# fits both games. Sprites EOB1 lacks get new numbers, then borrow a look-alike's picture.
THROWN_HIRES_NUMBERS = (0, 4, 1, 2, 3, 12, 5, 13, 10, 6, 7, 8, 9)   # by sheet index
THROWN_HIRES_LOOKALIKES = {12: 3, 13: 5}                           # gold dart, small gold arrow
NUM_ITEM_ICONS = 112                    # _numItemIconShapes (EOB1: 89)
# Item sheets: 8 sprites per column, 24 pixels apart; smaller sizes made by
# scaleShape, not drawn in the sheet (EOB1: 3, 64, True).
ITEM_SHEET_ROWS, ITEM_SHEET_STEP, ITEM_SIZES_IN_SHEET = 8, 24, False
EVEN_COLUMNS = False                    # drawBlockObject: only EOB1 rounds x to even columns
SIZE1_MONSTER_EOB2_POS = True           # drawMonsters' GI_EOB2 rule for size-1 (u30) monsters

# Wall of force (wall 74): its 6 shapes in DECORATE.CPS (EoBCoreEngine::
# _wallOfForceShapeDefs: x(8px), y, w(8px), h) and drawWallOfForce's tables.
WALL_OF_FORCE_WALL = 74
LIGHTNING_SHAPE_DEF = (18, 88, 4, 64)  # the lightning column in DECORATE.CPS (loadItemsAndDecorationsShapes)
WALL_OF_FORCE_SHAPE_DEFS = (
    0, 0, 4, 8,  0, 8, 4, 8,  4, 0, 4, 8,  4, 8, 4, 8,  8, 0, 5, 16,  12, 0, 5, 16,
)

# EOB2's own values:
# kEoB2DscDoorShapeIndexDOS (byte)
DOOR_SHAPE_INDEX = (
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 1,
)

# kEoB2DscDoorScaleOffsDOS (byte)
DOOR_SCALE_OFFS = (
    0, 0, 0, 3, 3, 3, 3, 3, 8, 8, 8, 8,
    8, 13, 13, 13, 13, 13, 18, 18, 18, 18, 18, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 51, 52,
)

# kEoB2DscDoorY1DOS (byte)
DOOR_Y1 = (
    59, 71, 86, 0,
)

# kEoB2DscDoorFrameY1DOS (byte)
DOOR_FRAME_Y1 = (
    30, 24, 16, 0,
)

# kEoB2DscDoorFrameY2DOS (byte)
DOOR_FRAME_Y2 = (
    59, 71, 86, 120,
)

# kEoB2DscDoorScaleMult3DOS (byte)
DOOR_SCALE_MULT3 = (
    5, 8, 12, 0,
)

# kEoB2DscItemShapeMapDOS (byte)
ITEM_SHAPE_MAP = (
    0, 0, 0, 5, 1, 2, 3, 4, 3, 5, 6, 6,
    18, 5, 15, 18, 20, 8, 19, 17, 21, 24, 7, 7,
    7, 31, 9, 35, 9, 9, 9, 9, 8, 28, 28, 26,
    27, 33, 29, 29, 34, 34, 34, 0, 22, 0, 0, 23,
    23, 23, 23, 23, 34, 33, 25, 35, 16, 30, 23, 37,
    23, 38, 18, 33, 23, 35, 28, 0, 32, 37, 18, 24,
    31, 7, 7, 21, 21, 15, 3, 9, 30, 30, 0, 0,
    0, 0, 0, 27, 27, 23, 23, 22, 22, 33, 8, 37,
    37, 37, 37, 40, 3, 4, 33, 0, 23, 0, 32, 36,
    39, 39, 28, 39, 0,
)

# kEoB2FlightObjShpMapDOS (byte)
FLIGHT_SHAPE_MAP = (
    -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1, -1, 2, -1, -1, 4, -1, 6, -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1, -1, -1, -1, 0, 0, 0, 0,
)

# kEoB2DscDoorY2DOS (byte)
DOOR_Y2 = (
    31, 24, 15, 0,
)

# kEoB2DscDoorType5OffsDOS (byte)
DOOR_TYPE5_OFFS = (
    5, 3, 1, 5, 3, 1,
)

# kEoB2WallOfForceDsXDOS (uint16)
WALL_OF_FORCE_DS_X = (
    -52, -12, 28, 68, 108, 148, 188, -72, -8, 56, 120, 184,
    -56, 40, 136, 0, 0, 0,
)

# kEoB2WallOfForceDsYDOS (byte)
WALL_OF_FORCE_DS_Y = (
    32, 24, 16,
)

# kEoB2WallOfForceNumWDOS (byte)
WALL_OF_FORCE_NUM_W = (
    1, 2, 3,
)

# kEoB2WallOfForceNumHDOS (byte)
WALL_OF_FORCE_NUM_H = (
    2, 6, 9,
)

# kEoB2WallOfForceShpIdDOS (byte)
WALL_OF_FORCE_SHP_ID = (
    4, 2, 0,
)




# Wall flags of indices 0-24 before the level's .INF adds its own
# (kEoB2WllFlagPresetDOS; resetWallData). Unlike EOB1, doors 13-17 have no bit 0x02.
WALL_FLAG_PRESET = bytes([
    0x07, 0x00, 0x40, 0xA8, 0x88, 0x88, 0x88, 0x9F,
    0xA8, 0x88, 0x88, 0x88, 0x9F, 0xA8, 0x88, 0x88,
    0x88, 0x9F, 0xA8, 0x88, 0x88, 0x88, 0x9F, 0x03,
    0x03,
])

# --- Monster movement (step E3: so the game's update runs on EOB2's levels;
# step E4 checks the behaviour) --------------------------------------------------
FIND_BLOCK_MONSTERS = _eob1.FIND_BLOCK_MONSTERS         # kEoB2FindBlockMonstersTableDOS
MONSTER_ATTACK_ORDER = _eob1.MONSTER_ATTACK_ORDER       # kEoB2MonsterCloseAttDstTable2DOS
MONSTER_ATTACK_ROW = _eob1.MONSTER_ATTACK_ROW           # kEoB2MonsterCloseAttDstTable1DOS
MONSTER_ATTACK_SIDE = _eob1.MONSTER_ATTACK_SIDE         # kEoB2MonsterCloseAttChkTable2DOS
MONSTER_CAN_ATTACK = _eob1.MONSTER_CAN_ATTACK           # kEoB2MonsterCloseAttChkTable1DOS
MONSTER_PROXIMITY = _eob1.MONSTER_PROXIMITY             # kEoB2MonsterProximityTableDOS
MONSTER_STEP_TRIES_A = _eob1.MONSTER_STEP_TRIES_A       # kEoB2MonsterStepTable2DOS
MONSTER_STEP_TRIES_B = _eob1.MONSTER_STEP_TRIES_B       # kEoB2MonsterStepTable3DOS
MONSTER_SUB_POS_BY_DIR = _eob1.MONSTER_SUB_POS_BY_DIR   # kEoB2MonsterCloseAttPosTable1DOS
MONSTER_DIR_CHANGE = _eob1.MONSTER_DIR_CHANGE           # (shared by both games)
DROP_POS_INDEX = _eob1.DROP_POS_INDEX                   # KyraRpgEngine::_dropItemDirIndex (both games)
# kEoB2MonsterStepTable02DOS has 8 steps, the diagonals between; its even
# entries are EOB1's four (N, E, S, W), which is what the step code reads.
MONSTER_STEP_DELTA = _eob1.MONSTER_STEP_DELTA
MONSTER_STEP_DELTA_8 = (-32, -31, 1, 33, 32, 31, -1, -33)          # kEoB2MonsterStepTable02DOS
# kEoB2MonsterCloseAttPosTable22DOS: EOB1's 8, then 8 more.
MONSTER_FREE_POS_ORDER = (0, 1, 2, 3, 0, 2, 1, 3, 0, 1, 2, 3, 3, 1, 2, 0)
# (E4) walkMonster's diagonal step towards a square diagonally next to it, by
# ((direction - 1) << 1) + the monster's facing (kEoB2MonsterStepTable1DOS, signed).
MONSTER_STEP_DIAG = (1, -32, 0, 0, 0, 32, 1, 0, 0, 0, -1, 32, -1, 0, 0, -32)
# (E4) getNextMonsterPos: a medium monster's place by the free-quarter mask
# (kEoB2MonsterCloseAttUnkTableDOS, signed; -1 none).
MONSTER_MEDIUM_POS = (-1, 3, -1, -1, -1, -1, -1, -1, 0, 2, -1, 1)


# --- (trilogy build, E5) Spells (eob2_dos.h, eob2_dos_english.h; numbering as initSpells) ---
# Spell numbers: mage list n is spell n (1-32), 33 is empty, cleric list n is n + 33 (34-62);
# 63 the monsters' fireball 1, 64 mystic defense, 65-69 the monsters' fireball 2, death
# spell, disintegrate, cause critical wounds, flesh to stone.
CLERIC_OFFSET = 33
IDENTIFY_ADDITION = (33, 70)       # (our addition, as EOB1's: Identify, mage list 33, spell 70 - after the 70)
MAGE_LIST = ('', 'Armor', 'Burning Hands', 'Detect Magic', 'Magic Missile', 'Shield', 'Shocking Grasp', 'Blur',
 'Detect Invisible', 'Imp Identify', 'Invisibility', "M's Acid Arrow", 'Dispel Magic', 'Fireball', 'Haste',
 'Hold Person', "Invisibility 10'", 'Lightning Bolt', 'Vampiric Touch', 'Fear', 'Ice Storm',
 'Imp Invisibility', 'Remove Curse', 'Cone of Cold', 'Hold Monster', 'Wall of Force', 'Disintegrate',
 'Flesh to Stone', 'Stone to Flesh', 'True Seeing', 'Finger of Death', 'Power Word Stun', "Bigby's Fist",
 'Identify')
CLERIC_LIST = ('', 'Bless', 'Cause Light Wnds', 'Cure Light Wnds', 'Detect Magic', 'Protect-Evil', 'Aid', 'Flame Blade',
 'Hold Person', 'Slow Poison', 'Create Food', 'Dispel Magic', 'Magical Vestment', 'Prayer',
 'Remove Paralysis', 'Cause Serious', 'Cure Serious', 'Neutral-Poison', "Protect-Evil 10'", 'Cause Critical',
 'Cure Critical', 'Flame Strike', 'Raise Dead', 'Slay Living', 'True Seeing', 'Harm', 'Heal', 'Ressurection',
 'Lay on Hands', 'Turn undead')
MAGE_LEVELS = (1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 6, 6, 6, 6, 7, 7, 8, 1, 1, 1)
# (our addition: index 32 - mage list 33, our Identify - is level 1; it was 0)
CLERIC_LEVELS = (1, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 5, 5, 6, 6, 8, 8, 0)
SPELL_NAMES = ('', 'armor', 'burning hands', 'detect magic', 'magic missile', 'shield', 'shocking grasp', 'blur',
 'detect invisibility', 'improved identify', 'invisibility', "melf's acid arrow", 'dispel magic', 'fireball',
 'haste', 'Hold Person', "invisibility 10' radius", 'lightning bolt', 'vampiric touch', 'fear', 'ice storm',
 'improved invisibility', 'remove curse', 'cone of cold', 'hold monster', 'wall of force', 'disintegrate',
 'flesh to stone', 'stone to flesh', 'true seeing', 'finger of death', 'power word stun',
 "bigby's clenched fist", '', 'bless', 'cause light wounds', 'cure light wounds', 'detect magic',
 'protection from evil', 'aid', 'flame blade', 'hold person', 'slow poison', 'create food', 'dispel magic',
 'magical vestment', 'prayer', 'remove paralysis', 'cause serious wounds', 'cure serious wounds',
 'neutralize poison', "protection from evil 10' radius", 'cause critical wounds', 'cure critical wounds',
 'flame strike', 'raise dead', 'slay living', 'true seeing', 'harm', 'heal', 'ressurection', 'lay on hands',
 'turn undead', '', 'mystic defense', '', '', '', '', '')
# kEoB2SpellPropertiesDOS: 70 records of 25 bytes (DarkMoonEngine::initSpells reads flags,
# sound, effect flags and damage flags from them).
SPELL_PROPERTIES = bytes.fromhex(
    "00000000000000000000000000000000000000000000000000fe2b162b6000a713330000000000000000005c010000000000"
    "042c162bc300a7130001000000000000000057000000002100122c162b9d01a7134c0000009529bb01a7135f020000000000"
    "1f2c162bd901a713000100000000fa01a713550000000001002d2c162b000000008b0000009629000000005c080000000000"
    "342c162b2d02a713880400009729e402a71358000000000300432c162b00000000890000009829000000004b100000000000"
    "482c162b000000004c0000009a29000000005f2000000000005c2c162b2c00a7138000000000000000000014400000000000"
    "6e2c162b00000000210000000000000000005e4000000000007b2c162b2b03a7130001000000004d03a71360000000001100"
    "8d2c162b0200a71300100000000000000000610000000000009a2c162b8203a713000100000000a403a71363000000002100"
    "a32c162b000000004802000099290000000064000001000000a92c162bd303a713000100000000f503a71365000000000000"
    "b52c162b00000000400200000000000000005e400000000000cd2c162bfa04a7130001000000001c05a71347000000000300"
    "dc2c162b4b05a713880400009b290406a71366000000000100eb2c162b2b06a7130001000000000000000067000000000000"
    "f02c162b8906a713000100000000ab06a71359000000004100fa2c162b00000000290000009c290000000008000100000000"
    "102d162b3c07a71320000000000000000000530000000000001d2d162b9f07a7130001000000000000000076000000004100"
    "2a2d162b9408a713000100000000b608a71365000000000000372d162bd009a713000000000000000000004a000000000000"
    "452d162b250ba7130011000000000000000077000000000100522d162b890ba7130001000000000000000044000000000100"
    "612d162bf10ba7132000000000000000000045000000000000702d162b0d0ca7134c0000009d291c0ca71349000200000000"
    "7c2d162b2b0ca71300000000000000000000000000000001008c2d162b980ca7130000000000000000000000000000000000"
    "9c2d162b00000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000"
    "b22d162b000000005c0000009e29000000005b000400000000b82d162bde0ca713000100000000000000006b000000000100"
    "cb2d162bf60ca7132000000000000000000068000000000000dd2d162b9d01a7134c0000009529bb01a7135f020000000000"
    "ea2d162b00000000290000009f29000000006e000800000000ff2d162b1a0da71339000000a029c90da7135b000000000000"
    "032e162bef0da71308240000a129e402a713630000000021000f2e162bd303a713000100000000f503a71365000000000000"
    "1b2e162b990ea71328000000a229f20ea7136f002000000000272e162b080fa7134000000000000000000070000000000000"
    "332e162b0200a7130010000000000000000061000000000000402e162b0000000099000000a3290000000071004000000000"
    "512e162b000000004c000000a429000000005b008000000000582e162b380fa7134000000000000000000072000000000000"
    "692e162b950fa713000100000000000000006c0000000001007e2e162b710fa7132000000000000000000069000000000000"
    "922e162bae0fa7132000000000000000000073000000000000a42e162b00000000480200009f29000000006e000800000000"
    "c42e162bd10fa713000100000000000000006d000000000100da2e162bea0fa713200000000000000000006a000000000000"
    "ef2e162b0e10a7130001000000003010a71362000000002100fc2e162b4f10a7132000000000000000000075000000000000"
    "072f162b2b0ca7130001000000000000000048000000000100132f162b0d0ca7134c0000009d291c0ca71349000200000000"
    "1f2f162b8410a7130001000000000000000046000000000100242f162b9710a7132000000000000000000054000000000000"
    "292f162b000000000000000000000000000000000000000000362f162ba813a713200000000000000000005b000000000000"
    "432f162be610a71300100000000000000000670000000000004f2f162b00000000000000000000cd13a71362000000000000"
    "502f162b000000004c000000a529000000005b0000020000005f2f162b000000000000000000003d14a71362000000000000"
    "602f162b000000000000000000006a12a71365000000000000612f162b00000000000000000000f611a71365000000000000"
    "622f162b00000000000000000000e112a71365000000000000632f162b000000000000000000004313a71365000000000000")


def _spell_record(i: int) -> tuple:
    r = SPELL_PROPERTIES[i * 25:(i + 1) * 25]
    return (int.from_bytes(r[8:10], "little"), r[18], int.from_bytes(r[19:23], "little"),
            int.from_bytes(r[23:25], "little"))


SPELL_FLAGS = tuple((f, e, d) for f, _s, e, d in map(_spell_record, range(70))) + ((160, 0, 0),)   # (70: our Identify)
SPELL_SOUNDS = tuple(s for _f, s, _e, _d in map(_spell_record, range(70)))
SPELL_SOUNDS += (SPELL_SOUNDS[9],)                  # (our Identify sounds as Improved Identify)
SPELL_NAMES += ("identify",) if len(SPELL_NAMES) == 70 else ()
# initSpells' magicTimingPara (base, ticks, per-level factor) by spell number
_T = {0: (0, 546, 2), 1: (0, 546, 5), 2: (0, 546, 1), 3: (3, 546, 1), 4: (5, 546, 1), 5: (6, 546, 0),
      6: (0, 546, 3), 7: (1, 546, 1), 8: (4, 546, 1), 9: (0, 32760, 1), 10: (1, 546, 1)}
SPELL_TIMING = {3: _T[0], 37: _T[0], 5: _T[1], 8: _T[1], 45: _T[1], 6: _T[2], 18: _T[2], 29: _T[2], 46: _T[2],
                57: _T[2], 7: _T[3], 14: _T[3], 21: _T[4], 34: _T[5], 38: _T[6], 51: _T[6], 39: _T[7],
                40: _T[8], 42: _T[9], 64: _T[10]}
WAND_SPELLS = (0, 17, 23, 49, 13, 255, 4, 12)
BURNING_HANDS_DEST = (2, 3, 4, 1, 2, 5, 0, 0, 0, 2, 4, 1, 3, 5, 0, 0, 0, 1, 4, 2, 3, 5, 0, 0, 1, 3, 4, 0, 2, 5, 0, 0)
CONE_OF_COLD_DEST = ((-32, -64, -63, -65, -96, -97, -95), (1, 2, -30, 34, 3, -29, 35), (32, 64, 63, 65, 96, 95, 97),
 (-1, -2, 30, -34, -3, 29, -35))
MAGIC_OBJECTS = ((4, 255, 65, 12), (11, 255, 4, 6), (13, 255, 122, 9), (15, 255, 74, 8), (17, 6, 56, 10), (20, 6, 122, 11),
 (24, 255, 74, 8), (54, 255, 75, 9), (63, 255, 75, 9), (65, 6, 75, 9), (66, 6, 75, 8), (67, 6, 75, 8),
 (68, 6, 75, 8), (69, 6, 75, 8))
EXP_TABLE_OF = (2, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0)
NUM_SPELLS_MAGE = (1, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 2, 1, 0, 0, 0, 0, 0, 0, 3, 2, 0, 0, 0, 0, 0, 0, 4, 2, 1, 0,
 0, 0, 0, 0, 4, 2, 2, 0, 0, 0, 0, 0, 4, 3, 2, 1, 0, 0, 0, 0, 4, 3, 3, 2, 0, 0, 0, 0, 4, 3, 3, 2, 1, 0, 0, 0,
 4, 4, 3, 2, 2, 0, 0, 0, 4, 4, 4, 3, 3, 0, 0, 0, 4, 4, 4, 4, 4, 1, 0, 0, 5, 5, 5, 4, 4, 2, 0, 0, 5, 5, 5, 4,
 4, 2, 1, 0, 5, 5, 5, 5, 5, 2, 1, 0, 5, 5, 5, 5, 5, 3, 2, 1, 5, 5, 5, 5, 5, 3, 3, 2, 0, 0, 0, 0, 0, 0, 0, 0,
 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
NUM_SPELLS_CLERIC = (1, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 2, 1, 0, 0, 0, 0, 0, 0, 3, 2, 0, 0, 0, 0, 0, 0, 3, 3, 1, 0,
 0, 0, 0, 0, 3, 3, 2, 0, 0, 0, 0, 0, 3, 3, 2, 1, 0, 0, 0, 0, 3, 3, 3, 2, 0, 0, 0, 0, 4, 4, 3, 2, 1, 0, 0, 0,
 4, 4, 3, 2, 2, 0, 0, 0, 5, 4, 4, 3, 2, 1, 0, 0, 6, 5, 5, 3, 2, 2, 0, 0, 6, 6, 6, 4, 2, 2, 0, 0, 6, 6, 6, 5,
 3, 2, 1, 0, 6, 6, 6, 6, 4, 2, 1, 0, 7, 7, 7, 6, 4, 3, 1, 0, 7, 7, 7, 7, 5, 3, 2, 0)
NUM_SPELLS_WIS_ADJ = (0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 2, 1, 0, 0, 0, 0, 0, 0, 2, 2, 0, 0,
 0, 0, 0, 0, 2, 2, 1, 0, 0, 0, 0, 0, 2, 2, 1, 1, 0, 0, 0, 0, 3, 2, 1, 2, 0, 0, 0, 0)
NUM_SPELLS_PAL = (0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0,
 2, 0, 0, 0, 0, 0, 0, 0, 2, 1, 0, 0, 0, 0, 0, 0, 2, 2, 0, 0, 0, 0, 0, 0, 2, 2, 1, 0, 0, 0, 0, 0, 3, 2, 1, 0,
 0, 0, 0, 0, 3, 2, 1, 1, 0, 0, 0, 0, 3, 3, 2, 1, 0, 0, 0, 0, 3, 3, 3, 1, 0, 0, 0, 0)
TURN_UNDEAD_EFFECT = (10, 7, 4, 0, 0, 255, 255, 255, 255, 255, 255, 255, 255, 255, 13, 10, 7, 4, 0, 0, 255, 255, 255, 255, 255,
 255, 255, 255, 16, 13, 10, 7, 4, 0, 0, 255, 255, 255, 255, 255, 255, 255, 19, 16, 13, 10, 7, 4, 0, 0, 255,
 255, 255, 255, 255, 255, 20, 19, 16, 13, 10, 7, 4, 0, 0, 255, 255, 255, 255, 255, 99, 20, 19, 16, 13, 10, 7,
 4, 0, 0, 0, 255, 255, 0, 99, 99, 20, 19, 16, 13, 10, 7, 4, 0, 0, 0, 0, 255, 99, 99, 99, 20, 19, 16, 13, 10,
 7, 4, 4, 0, 0, 0, 99, 99, 99, 99, 20, 19, 16, 13, 10, 7, 7, 4, 4, 0, 99, 99, 99, 99, 99, 20, 19, 16, 13, 10,
 10, 7, 7, 4)
SPELL_OBJECT = {4: 0, 11: 1, 13: 2, 15: 3, 41: 3, 17: 4, 20: 5, 24: 6, 54: 7}   # (the spells' launchMagicObject)
LIGHTNING_OBJECT = 4
BOOK_PAGES = 6                       # (gui_eob: _numPages)
BOOK_TAB_NAMES = ("1", "2", "3", "4", "5", "6")
SPELL_START = {70: "identify", 1: "armor", 2: "burning_hands", 3: "detect_magic", 37: "detect_magic", 6: "shocking_grasp",
               9: "improved_identify", 12: "dispel_magic", 44: "dispel_magic", 18: "vampiric_touch", 19: "fear",
               22: "remove_curse", 23: "cone_of_cold", 25: "wall_of_force", 26: "disintegrate",
               27: "flesh_to_stone", 28: "stone_to_flesh", 29: "true_seeing", 57: "true_seeing",
               30: "slay_living", 56: "slay_living", 31: "power_word_stun", 35: "cause_light_wounds",
               36: "cure_light_wounds", 39: "aid", 40: "flame_blade", 42: "slow_poison", 43: "create_food",
               47: "remove_paralysis", 48: "cause_serious_wounds", 49: "cure_serious_wounds",
               50: "neutralize_poison", 52: "cause_critical_wounds", 53: "cure_critical_wounds",
               55: "raise_dead", 58: "harm", 59: "heal", 61: "lay_on_hands", 62: "turn_undead",
               4: "flying", 11: "flying", 13: "flying", 15: "flying", 41: "flying", 17: "flying", 20: "flying",
               24: "flying", 54: "flying"}
SPELL_END = {6: "magic_weapon", 40: "magic_weapon", 18: "vampiric_touch", 29: "true_seeing", 57: "true_seeing",
             39: "aid", 42: "slow_poison"}
SPELL_HIT = {4: "magic_missile", 11: "acid_arrow", 13: "fireball", 15: "hold_person", 41: "hold_person",
             17: "lightning_bolt", 20: "ice_storm", 24: "hold_monster", 54: "flame_strike",
             63: "monster_fireball1", 65: "monster_fireball2", 66: "monster_death_spell",
             67: "monster_disintegrate", 68: "monster_cause_critical", 69: "monster_flesh_to_stone"}
NUM_SPELLS_STRIDE = 8                # (gui_eob: _numPages - 8 levels per row in the NUM_SPELLS_* tables; 6 shown)
BURNING_HANDS_STRIDE, BURNING_HANDS_TARGETS = 8, 6   # (spellCallback_start_burningHands: GI_EOB1 ? 2 : 8, 2 : 6)
CLERIC_AVAILABLE = 0xF7FFFFFF        # (gui_eob: _clericSpellAvltyFlags, GI_EOB2)
PALADIN_AVAILABLE = 0xA9BBD1D        # (_paladinSpellAvltyFlags, GI_EOB2)
# The spellbook (DarkMoonEngine::_guiSettingsDOS.spellbookCoords; the button table:
# tabs 61-65 and 93, lines 66-71, abort 88, the list's scroll button 94)
BOOK_COORDS = {"tab": (68, 121, 18, 9), "tab_text": (7, 2), "list": (68, 130, 108, 47), "line": (71, 132, 6),
               "abort_text": (74, 170), "abort_box": (68, 168, 78, 9), "scroll_box": (146, 168, 14, 9),
               "grid_x": (68, 98, 128, 144), "grid_y": (130, 146, 152),
               "tab_buttons": ((68, 121, 18, 10), (86, 121, 18, 10), (104, 121, 15, 10), (122, 121, 15, 10),
                               (140, 121, 15, 10), (158, 121, 15, 10)),
               "line_buttons": tuple((75, 131 + 6 * i, 97, 6) for i in range(6)),
               "abort_button": (68, 168, 78, 10), "scroll_button": (146, 168, 32, 10), "area": (68, 121, 108, 56)}
INVISIBILITY_SPELL = 10              # (castSpell, useSlotWeapon: GI_EOB1 ? 8 : 10)
HEAL_SPELLS = (3, 16, 20)            # (restParty_checkHealSpells: eob2healSpells)
LAY_ON_HANDS = 28                    # (gui_eob: eob2healSpells[3])

# --- (E6) The NPCs ------------------------------------------------------------------------------
NPC_NAMES = ("Insal", "Calandra", "Shorn", "San-raal", "Tanglor", "Amber")   # kEoB2NpcPresetsNamesDOSEnglish

# kEoB2NpcPresetsDOS, in npc.py's order: str, str ext, int, wis, dex, con, cha, hp, hp max,
# armour class, race/sex, class, alignment, portrait, food, levels (3), experience (3),
# mage spell flags, inventory {slot: item template}.
NPC_PRESETS = (
    (15, 0, 13, 11, 17, 16, 9, 3, 39, 10, 10, 5, 5, -1, 8, (6, 0, 0), (0x6ADA, 0, 0), 0x00000000, {}),
    (18, 36, 13, 8, 15, 16, 14, 4, 76, 10, 1, 0, 2, -2, 12, (9, 0, 0), (0x3DF35, 0, 0), 0x00000000, {}),
    (15, 0, 14, 13, 14, 13, 16, 40, 40, 10, 6, 4, 3, -3, 100, (8, 0, 0), (0x21730, 0, 0), 0x00000000, {}),
    (11, 0, 18, 13, 14, 16, 9, 28, 28, 10, 2, 3, 5, -4, 100, (8, 0, 0), (0x17AF0, 0, 0), 0x096B4566, {}),
    (16, 0, 13, 16, 15, 11, 12, 53, 53, 9, 4, 6, 1, -5, 100, (7, 7, 0), (0x10FC2, 0x10FC2, 0), 0xFFFFFFFF,
     {0: 0x04, 1: 0x08, 17: 0x24}),
    (14, 0, 17, 12, 18, 9, 17, 36, 36, 10, 3, 10, 1, -6, 100, (7, 7, 0), (0xFAE6, 0xFAE6, 0), 0x00294566, {}),
)

# kEoB2NpcShapeDataDOS (drawNpcScene): 8 bytes per shape - u16 x / 8, y, width / 8, height,
# dx, dy, the next shape (0xFF: none). Cut from OUTTAKE.CPS, drawn at
# (88 + dx - width * 4, 104 + dy - height).
NPC_SHP_DATA = (
    0x00, 0x00, 0x00, 0x05, 0x39, 0x00, 0x00, 0xFF,
    0x00, 0x00, 0x64, 0x05, 0x4F, 0x00, 0x00, 0xFF,
    0x00, 0x00, 0x39, 0x06, 0x2B, 0x00, 0x00, 0xFF,
)

NPC_FACES = ("OUTPORTS.CPS", 0, 6)       # makeFaceShapes: EOB2's NPC portraits, from x 0 at y 0
HORN_STRINGS = ("A bellowing sound comes from the horn.\r", "A hollow sound comes from the horn.\r",
                "A melodious sound comes from the horn.\r", "An eerie sound comes from the horn.\r")
HORN_SOUNDS = (0x40, 0x41, 0x42, 0x43)   # kEoB2HornSoundsDOS
RESERVE_PLACE = (5, 65)                  # (our addition) where the refused and dropped wait: the resurrection
                                         # altar (level, square); "Others" there calls them back (npc_eob2.py)

# --- (E7) Character generation and the new party -----------------------------------------
START_LEVELS = (                         # kEoB2ChargenStartLevelsDOS
    (7, 0, 0, 1), (6, 0, 0, 1), (6, 0, 0, 1), (7, 0, 0, 1), (7, 0, 0, 1), (7, 0, 0, 1),
    (6, 6, 0, 2), (6, 6, 0, 2), (6, 5, 0, 2), (5, 5, 6, 3), (6, 5, 0, 2), (6, 6, 0, 2),
    (5, 5, 5, 3), (5, 6, 0, 2), (6, 5, 0, 2),
)
START_EXPERIENCE = 69000                 # generateStats (GI_EOB2)
MAGE_START_BOOK = 0x81CB6                # finish (GI_EOB2)
CHARGEN_PALETTE = "PALETTE.COL"
CHARGEN_FACES = 53                       # 0-43, and EOB1's nine NPCs (44-52)
RECORD_FACES = 69                        # (E3-6) its record's byte holds the whole pool (0-68)
CLASS_MODIFIER_FLAGS = (0x01, 0x20, 0x10, 0x02, 0x04, 0x08, 0x05, 0x09, 0x03, 0x0B, 0x0A,
                        0x0C, 0x07, 0x05, 0x06)       # kEoB2ClassModifierFlagsDOS
MAIN_MENU = ("LOAD GAME IN PROGRESS", "START A NEW PARTY", "TRANSFER EOB I PARTY", "RUN INTRODUCTION",
             "EXIT TO DOS")
MAIN_MENU_ACTIONS = ("load", "new", "transfer", "intro", "quit")   # (mainMenu's five lines; E8: the intro)

# --- (E7) The party transfer (TransferPartyWiz) ----------------------------------------------
TRANSFER_CONVERT = (                     # kEoB2TransferConvertTableDOS: EOB1 mage spell / scroll -> EOB2's
    0x00, 0x01, 0x02, 0x03, 0x04, 0x00, 0x05, 0x06, 0x0A, 0x00, 0x0B, 0x00, 0x0C, 0x0D, 0x00, 0x0E,
    0x0F, 0x10, 0x11, 0x12, 0x13, 0x14, 0x00, 0x00, 0x17, 0x18, 0x22, 0x24, 0x23, 0x25, 0x26, 0x27,
    0x28, 0x29, 0x2A, 0x2B, 0x2C, 0x2D, 0x2E, 0x2F, 0x31, 0x30, 0x32, 0x33, 0x00, 0x35, 0x34, 0x36,
    0x37,
)
TRANSFER_ITEMS = (                       # kEoB2TransferItemTableDOS: which EOB1 item types come along
    1, 1, 1, 0, 1, 1, 0, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 0, 1, 1, 0, 1, 1, 1,
    1, 1, 1, 0, 1, 1, 0, 0, 0, 1, 0, 1, 1, 1, 1, 0, 0, 1, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0,
)
TRANSFER_EXP = (0x0F423F, 0x0B71AF, 0x0DBB9F, 0x06B6BF, 0x0DBB9F, 0x0DBB9F)   # kEoB2TransferExpTableDOS
TRANSFER_STRINGS = (                     # kEoB2MenuStringsTransferDOSEnglish 0-2 (the menu's 69-71)
    "You must transfer\rfour party members\rbefore you may play!",
    "You may only transfer\rfour party members to\rEOB II!",
    "Items which are not\ruseful or unbalance\rthe game will be\rdeleted.",
)
TRANSFER_HEADLINES = ("You may only take four characters on your adventure.",
                      "Select OK when you are finished choosing your party.")   # kEoB2TransferStrings2
TRANSFER_LEVEL = ("Level: %d", " / %d")  # kEoB2TransferStrings1
TRANSFER_LABELS = ("CANCEL", "OK")       # kEoB2TransferLabels
TRANSFER_FRAMES = (                      # kEoB2TransferPortraitFramesDOS: x1, y1, x2, y2 of the 8 places
    (4, 24, 157, 56), (162, 24, 316, 57), (4, 64, 157, 96), (162, 64, 316, 96),
    (4, 104, 157, 137), (162, 104, 316, 137), (4, 148, 46, 158), (272, 148, 314, 158),
)
MAX_ITEMS = 600                          # (E7) the item table (saveGameStateIntern: GI_EOB2 600)
GUI_FRAME = (186, 181, 183)               # (E7) DarkMoonEngine::_guiSettingsDOS frame1, frame2, fill
MAIN_MENU_XY = (80, 108)                  # mainMenuLoop: screen dim 6 (0x0A * 8, 0x6C)
MAIN_MENU_PICTURE = "MENU.CPS"            # (E7) with its own palette

# --- (E8) Sound --------------------------------------------------------------------------------------
ADLIB_VERSION = 2                        # the AdLib driver's version (SoundPC_v1: GI_EOB2 2): 250 programs,
                                         # jumps relative to the command (AdLibDriver::update_jump)

# (trilogy build, E10a) sound around play
MENU_SOUND_FILE = "INTRO.ADL"            # DarkMoonEngine::mainMenu: loadSoundFile(0)
MENU_SOUND_SET = "intro"                 # (E10b) the Amiga: seq_playIntro's kMusicIntro stays for the menu
CHARGEN_SONG = ("", 13)                  # CharacterGenerator::_trackNo (EOB2 DOS 13), from the file loaded ("")
AMBIENT_SOUNDS = (27, 28)                # runLoop: rollDice(1, 2, -1) ? 27 : 28
AMBIENT_LEVELS = None                    # ... on every level

# --- (E9) The save file -----------------------------------------------------------------------------
from games.layout import SaveLayout
SAVE_LAYOUT = SaveLayout(                # EOBDATA0-5.SAV, 46,891 bytes (saveAsOriginalSaveFile: GI_EOB2 -
    header=20, char_size=345, hp16=True, spell_bytes=80, raw_effect_flags=True, has_sub=True,   # a 20-byte
    flags32=True, script_pad=True, num_flags=18, items=600, levels=17, level_part=2130,           # name;
    monster_size=30, walls_of_force=5, tail=99, keep_unknown=True)
ORIGINAL_SAVE_NAMES = tuple(f"EOBDATA{i}.SAV" for i in range(6))   # (importOriginalSaveFile: GI_EOB2, six)                                                   # 16-bit hp...)


# (trilogy build, E10b) the Amiga sound tables (games/eob2/amiga_data.py, from eob2_amiga.h)
from games.amiga_tables import AmigaTables as _AmigaTables
from games.eob2 import amiga_data as _ad
AMIGA = _AmigaTables(
    sound_map=_ad.SOUND_MAP,
    sets={"intro": _ad.FILES_INTRO, "ingame": _ad.FILES_INGAME, "finale": _ad.FILES_FINALE},
    songs={("intro", 12): "INTRO1A.SMUS", ("intro", 13): "CHARGEN3.SMUS",    # playTrack, GI_EOB2
           ("intro", 14): "INTRO1B.SMUS", ("intro", 15): "INTRO1C.SMUS",
           ("finale", 1): "FINALE1B.SMUS", ("finale", 2): "FINALE1C.SMUS", ("finale", 3): "FINALE1D.SMUS"},
    level_sounds_1=_ad.LEVEL_SOUNDS_1, level_sounds_2=_ad.LEVEL_SOUNDS_2,
    sound_index_1=_ad.SOUND_INDEX_1, sound_index_2=_ad.SOUND_INDEX_2, out_files=_ad.OUT_FILES,
    map_extra=_ad.MAP_EXTRA, monster_patch=_ad.MONSTER_PATCH, horn_sounds=_ad.HORN_SOUNDS,
    effect_suffix=".SAM", level_loader="eob2", chargen_track=13)

# (trilogy build, E10b; our addition) substitutes for the originals' gaps (games/eob2/substitutes.py)
from games.eob2 import substitutes as _subs
SOUND_SUBSTITUTES = {"adlib": _subs.ADLIB, "amiga": _subs.AMIGA}
QUIET_GAPS = _subs.QUIET

# (trilogy build, E11a; our additions) the gambits' mage spells left out: none (every EOB2
# mage spell is a spell), and the combat log's monster names, by their pictures' files
GAMBIT_SKIP_MAGE = ()
MONSTER_HP_TIMES = {}                    # (EOB1's Shindia: monster types with more hit points than they roll)
MONSTER_NAMES = {
    "GUARD1": "Guard", "GUARD2": "Guard", "CLERIC1": "Cleric", "CLERIC2": "Cleric", "CLERIC3": "Cleric",
    "SPIDER": "Giant Spider", "SKELWAR": "Skeleton Warrior", "CUBE": "Gelatinous Cube",
    "GARGOYLE": "Gargoyle", "ANT": "Giant Ant", "WOLF": "Wolf", "MANTIS": "Mantis Warrior",
    "WASP": "Giant Wasp", "FSNAKE": "Flame Snake", "GASSPORE": "Gas Spore", "BEHOLDER": "Beholder",
    "WILLOWIS": "Will-o'-Wisp", "BULETTE": "Bulette", "BASILISK": "Basilisk", "GUARDIAN": "Stone Guardian",
    "MEDUSA": "Medusa", "ASERVANT": "Aerial Servant", "FRGIANT": "Frost Giant", "HELLHND": "Hell Hound",
    "MAGE": "Mage", "MINDFLAY": "Mind Flayer", "SALAMNDR": "Salamander", "DRAN": "Dran Draggore",
    "DRAGON": "Dran, the dragon",
}

# (trilogy build, E12) Per class code: the bits scripts and items test (kEoB2ClassModifierFlagsDOS):
# Darkmoon's rangers (0x20) and paladins (0x10) are their own.
CLASS_FLAGS = (0x01, 0x20, 0x10, 0x02, 0x04, 0x08, 0x05, 0x09, 0x03, 0x0B, 0x0A,
               0x0C, 0x07, 0x05, 0x06)
# (E12) The GUI colours that differ from EOB1's (DarkMoonEngine::_guiSettingsDOS.colors).
GUI_COLOURS = {"FRAME_LIGHT": 186, "FRAME_DARK": 181, "FILL": 183, "SFILL": 183, "BAR_BACK": 184,
               "TAB_LIGHT": 182, "TAB_DARK": 177, "TAB_FILL": 180}
# (E12) No title picture: "Title screen" goes on to the main menu (the user; ScummVM has none).
TITLE_IMAGE = None
# (E12) Who may pray for spells in camp (selectCharacterDialogue: EOB2 0x14 - clerics and paladins).
PRAY_CLASS_FLAGS = 0x14
# (E12) The item icons (ITEMICN.CPS) drawn exactly as EOB1's, at the same place: the enhanced
# graphics take EOB1's redrawn icon (hires/eob1/items/icons) when EOB2's own folder has none.
# (Checked against both games' files in tests/test_eob2_playable.py.)
SHARED_ITEM_ICONS = (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 18, 19, 20, 21, 22, 23, 25, 26,
                     27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 38, 39, 43, 44, 45, 48, 54, 55, 56, 57, 59, 67, 68,
                     71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 85, 86, 87, 88)
# (E13) export_assets.py: the pictures by the game's own loaders and the names they carry.
EXPORT_BY_KEYS = True
# (trilogy build) EOB2's own wording where it isn't EOB1's (games.text; ScummVM's eob2_dos_english.h).
TEXT = {
    "MSG_FOOD_ROTTEN": "That food is rotten!  You don't want to eat that!",          # warningStrings[2]
    "S_DEFEAT": "Your entire party has been defeated!  Would you like to load a previously saved game?",
    "S_POISONED": "Poisoned party\rmembers may die!\rRest anyway?",
    "MSG_LEVEL_GAIN": "\x06\x01{} has gained a level.\x06\x0F",
    "MSG_HIGH_AC": "{} already has an armor class better than AC 6.",
    "S_NO_MAGE": " \r You do not have\r a mage in your\r party.",                     # menu 72
    "S_NO_CLERIC": " \r You do not have\r a cleric or\r paladin in your\r party.",   # menu 73
    "S_STARVED_MAGE": "\r No party members\r are capable of\r memorizing new\r spells.",   # menu 28
    "S_STARVED_CLERIC": "\r No party members\r are capable of\r praying for new\r spells.",  # menu 27
    "S_SAVE_FAILED": "Attempts to save your\rgame have failed!",
    "S_LOAD_FAILED": "Cannot load your\rsave game.  The\rfile may be corrupt!",
    "MSG_NO_FORCE": "You are not capable of forcing the door.",                       # pryDoorStrings[1]
    "MSG_FORCED": "You force the door.",                                              # [2]
    "MSG_FORCE_FAILED": "You try to force the door but fail.",                        # [3]
    "MSG_REST_UNSAFE": "You do not feel it is safe to rest here.",                    # menuStringsRest3
    "MSG_CURSED_WEAPON": "{} cannot release the weapon!  It is cursed!",               # validateCursedString
}
# (trilogy build) clickedDoorPry: the stuck door that forcing turns into wall 8 (else 18).
PRY_DOOR_WALL = 51
# validateInventorySlotForItem: EOB2 keeps a cursed (0x20) item only in the hands.
CURSED_HANDS_ONLY = True
# ScummVM's workaround: the horns and the ringmaster's red rings (icons) aren't for ring slots.
NOT_FOR_RING_SLOTS = (107, 61)

# displayParchment: EOB2's letters read TEXT.DAT one entry on from the item's value
PARCHMENT_TEXT_OFFSET = 1
PARCHMENT_MAPS = True          # (and a negative value is a map: MAP.CPS, scriptdialog.map_letter)

# (our addition) Khelben's coin (type 46, value 4) shown to Darkmoon's clerics: the choice
# dialogues that get a "show coin" button while it's carried, (level, TEXT.DAT id) -> the
# button it answers as (their "attack")
COIN_ITEM = (46, 4)
COIN_LABEL = "show coin"
COIN_DIALOGUES = {(5, 22): 2, (6, 28): 2}

# (our addition) monsters to talk to again while they aren't hostile: level -> (their block, the
# block whose script holds the conversation, the level flag that says it's been had). Walking
# into them or clicking them clears the flag and runs that script. Darkmoon's door clerics.
TALK_AGAIN = {5: (269, 301, 0)}
