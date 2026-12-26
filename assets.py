# Eye of the Beholder clone in Python
# Copyright (C) 2026 The EOB Python clone authors
#
# Portions of this file are based on ScummVM's kyra engine
# (https://www.scummvm.org), Copyright (C) the ScummVM Team, licensed
# under the GNU General Public License version 3 or later.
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
assets.py - Loading of original Eye of the Beholder data files.

Handles the maze grid (LEVELn.MAZ) and full-screen images (.CPS/.CMP with
a .COL palette). Everything here is pure data:
no game rules and no drawing, so it can be unit-tested without Pygame.

------------------------------------------------------------------------------
EOB1 .MAZ format (PC version, little-endian)
------------------------------------------------------------------------------
    offset  size  meaning
    0       u16   width  (32 for every EOB1 level)
    2       u16   height (32)
    4       u16   faces per block (always 4)
    6       ...   width * height * 4 bytes, row-major (y outer, x inner)

Each block stores 4 "wall mapping indices", one per side, in the order
North, East, South, West. A value describes what you see when you look AT
that side of the block from the neighbouring block. 0 means "nothing there"
(open space); any other value is looked up in the level's .INF wall-mapping
table (stone wall, door, lever, niche, ...).

What a wall index *means* comes from two places:
  * indices 0-24 are fixed by the engine (stone, the four door types with
    their five animation frames each, stairs), T.WALL_FLAG_PRESET (games/<id>/tables.py);
  * indices 25+ are defined per level in LEVELn.INF (decorated walls, levers,
    drains, pressure plates...), parsed by parse_level_info().
Each index has a flags byte. Bit 0x01 = the party can walk through it,
bit 0x08 = drawn as a separate shape (doors) rather than as wall tiles.

On the PC version the files live inside EOBDATA*.PAK archives; pak.py reads
them directly, so nothing has to be unpacked by hand.
------------------------------------------------------------------------------
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from enum import Enum
from functools import lru_cache
from pathlib import Path

# Side order used by the .MAZ file and by the rest of the code (0..3).
NORTH, EAST, SOUTH, WEST = range(4)
FACE_NAMES = ("N", "E", "S", "W")

MAZ_HEADER = struct.Struct("<HHH")


class FaceKind(Enum):
    """Coarse classification of a wall mapping index."""
    OPEN = "open"
    WALL = "wall"
    DOOR = "door"


# --- Wall data fixed by the engine ----------------------------------------
# These tables are compiled into EOB.EXE rather than shipped as data files.
# Values for the PC version as documented by ScummVM's kyra engine.
#
# Flags for wall indices 0-24 (index 0 = no wall, 1-2 = stone, 3-22 = four
# door types x five frames from closed to open, 23-24 = stairs).
def _wall_flag_preset() -> list[int]:
    """The current game's wall flags before the .INF adds its own (resetWallData's
    _wllFlagPreset; trilogy build: the games' tables hold it, EOB2's differs)."""
    from games import T
    preset = list(T.WALL_FLAG_PRESET)
    return preset + [0] * (256 - len(preset))


FLAG_PASSABLE = 0x01
FLAG_SHAPE = 0x08          # drawn as a separate shape (door) on top of its frame

DOOR_FIRST, DOOR_LAST = 3, 22   # 4 door types, 5 frames each: closed = 3, 8, 13, 18
DOOR_FRAMES = 5

# Which wall set inside the level's .VMP draws each index, before the .INF
# adds its own entries: stone 1 and 2 use sets 1 and 2, every door frame uses
# the door-frame set 3, the two stairs use sets 4 and 5.
def _default_vmp_map() -> list[int]:
    m = [0] * 256
    m[1], m[2] = 1, 2
    for i in range(DOOR_FIRST, DOOR_LAST + 1):
        m[i] = 3
    m[23], m[24] = 4, 5
    return m


# What clicking a wall index does, before the .INF adds its own types:
# door frames 3-7 and 13-17 have a button (1); doors 8 and 18 can't be
# opened by hand (6).
SPECIAL_DOOR_SWITCH, SPECIAL_WALL_SHAPE, SPECIAL_LEVER_ON, SPECIAL_LEVER_OFF = 1, 2, 3, 4
SPECIAL_PRY, SPECIAL_NO_PRY, SPECIAL_SCRIPT, SPECIAL_SHAPE_2 = 5, 6, 7, 8
SPECIAL_SCRIPT_2, SPECIAL_NICHE = 9, 10


def _default_special_types() -> list[int]:
    t = [0] * 256
    for i in list(range(3, 8)) + list(range(13, 18)):
        t[i] = SPECIAL_DOOR_SWITCH
    t[8] = t[18] = SPECIAL_NO_PRY
    return t


# Door frame flags: 0x10 = fully open, 0x20 = fully closed.
FLAG_DOOR_OPEN, FLAG_DOOR_CLOSED = 0x10, 0x20

# Party start for a new game: block 490 (x 10, y 15) of level 1, facing north.
START_LEVEL, START_X, START_Y, START_FACING = 1, 10, 15, NORTH


def is_door(wall_id: int) -> bool:
    return DOOR_FIRST <= wall_id <= DOOR_LAST


def door_base(wall_id: int) -> int:
    """The closed frame of the door type a door index belongs to."""
    return DOOR_FIRST + (wall_id - DOOR_FIRST) // DOOR_FRAMES * DOOR_FRAMES


@dataclass
class WallDef:
    """One wall index defined by a level's .INF file."""
    wall_id: int
    vmp_set: int        # wall set in the .VMP that draws it (0 = no wall tiles)
    decoration: int     # index into the decoration .DAT (-1 = none)
    special: int        # what clicking/using it does (lever, niche, ...)
    flags: int


@dataclass
class LevelInfo:
    """The parts of LEVELn.INF needed so far."""
    maz_file: str               # e.g. "LEVEL1.MAZ"
    gfx_name: str               # e.g. "BRICK" -> BRICK.VCN / .VMP / .PAL
    monster_shapes: list[str]   # monster sprite files used on the level
    decoration_files: list[tuple[str, str]]   # (shapes .CPS, definitions .DAT)
    walls: list[WallDef]
    # Door sprite sets: (door type, first shape slot) pairs; type 0xFF = unused.
    door_sets: list[tuple[int, int]] = field(default_factory=list)
    # Walls and decoration-file switches in file order. The order matters:
    # each wall's decoration sprites are cut from the most recent .CPS.
    entries: list = field(default_factory=list)
    # The level script: the whole decompressed .INF (script offsets point
    # into it), plus block -> (trigger flags, script offset).
    script: bytes = b""
    triggers: dict[int, tuple[int, int]] = field(default_factory=dict)
    # Timed script calls: mode bit 1 = every `timer_ticks` ticks, bit 2 =
    # every `script_steps` steps of the party; both run block 0's script.
    timer_mode: int = 0
    timer_ticks: int = 0
    script_steps: int = 0
    # Monsters: the two sprite sheets as (layout 0-2, name) or None; the
    # timer pairs (unit pair, ticks between moves); 30 x 14-byte records
    # of the monsters the level starts with (see monsters.py).
    monster_sets: list = field(default_factory=list)
    monster_timers: list = field(default_factory=list)
    monster_table: bytes = b""
    # (trilogy build) Filled by games whose .INF has sub-levels (EOB2,
    # games/eob2/levels.py); EOB1 leaves the defaults. Which sub-level this
    # is; its palette and sound files; its doors (DoorDef: initLevelData's
    # door records, toggleWallState); whether each monster set has
    # decorations; its monster types (type -> MonsterProps,
    # loadMonsterProperties); its timed scripts as (function, ticks / 18).
    sub: int = 0
    palette_file: str = ""
    sound_file: str = ""
    doors: list = field(default_factory=list)
    monster_decorations: list = field(default_factory=lambda: [False, False])
    monster_props: dict = field(default_factory=dict)
    script_timers: list = field(default_factory=list)


def _cstr(data: bytes, pos: int, size: int) -> str:
    return data[pos:pos + size].split(b"\0")[0].decode("ascii", "replace").upper()


def parse_level_info(raw: bytes) -> LevelInfo:
    """Parse the start of a decompressed EOB1 LEVELn.INF.

    Layout (EOB1, offsets after the leading u16 length):
        12  .MAZ file name          12  graphics set name ("brick")
        12  (unused here)            4  door shape ids
         1  script timer mode        2  script timer ticks
         2  steps between script calls
        2x13 monster shape sets: u8 slot (0xFF = none) + 12-byte name
         *  monster timer pairs until 0xFF, then 30 monsters x 14 bytes
        u16 count, then entries: 0xEC + .CPS name + .DAT name (12+12 bytes)
            to switch decoration files, or any other byte + 5 bytes defining
            a wall index: id, vmp set, decoration (s8), special type, flags.
            The stored flags have bit 0x04 inverted.
    The rest of the file (from there on) is the level's event script.
    """
    p = 2
    maz = _cstr(raw, p, 12); p += 12
    gfx = _cstr(raw, p, 12); p += 12
    p += 12                      # unused name slot
    door_sets = [(raw[p], raw[p + 1]), (raw[p + 2], raw[p + 3])]
    timer_mode = raw[p + 4]
    timer_ticks, script_steps = struct.unpack_from("<HH", raw, p + 5)
    p += 4 + 1 + 2 + 2           # door shapes, timer mode, timer ticks, step count
    monsters, monster_sets, monster_timers = [], [], []
    for _ in range(2):
        if raw[p] != 0xFF:
            monsters.append(_cstr(raw, p + 1, 12))
            monster_sets.append((raw[p], _cstr(raw, p + 1, 12)))
        else:
            monster_sets.append(None)
        p += 13
    while raw[p] != 0xFF:        # monster timer pairs
        monster_timers.append((raw[p], raw[p + 1]))
        p += 2
    p += 1
    monster_table = bytes(raw[p:p + 30 * 14])
    p += 30 * 14                 # initial monster table

    (count,) = struct.unpack_from("<H", raw, p); p += 2
    deco_files, walls, entries = [], [], []
    for _ in range(count):
        marker = raw[p]; p += 1
        if marker == 0xEC:
            deco_files.append((_cstr(raw, p, 12), _cstr(raw, p + 12, 12)))
            entries.append(deco_files[-1])
            p += 24
        else:
            wid, vmp, dec, special, flags = raw[p:p + 5]
            walls.append(WallDef(wid, vmp, dec - 256 if dec > 127 else dec, special, flags ^ 0x04))
            entries.append(walls[-1])
            p += 5
    # After the script (its length is the file's first u16) comes the
    # trigger table: u16 count, then per entry u16 block, u8 flags, u16 offset.
    # Flag bits 3-7 choose which events run the script (see script.py).
    (script_len,) = struct.unpack_from("<H", raw, 0)
    triggers = {}
    q = script_len
    (n,) = struct.unpack_from("<H", raw, q)
    q += 2
    for _ in range(n):
        block, flags, offset = struct.unpack_from("<HBH", raw, q)
        triggers[block] = (flags, offset)
        q += 5
    return LevelInfo(maz, gfx, monsters, deco_files, walls, door_sets, entries,
                     bytes(raw[:script_len]), triggers, timer_mode, timer_ticks, script_steps,
                     monster_sets, monster_timers, monster_table)


@dataclass
class Level:
    """A dungeon level: a width x height grid of blocks with 4 faces each."""
    width: int
    height: int
    # faces[y][x] -> (north, east, south, west) raw wall indices
    faces: list[list[tuple[int, int, int, int]]]
    name: str = "level"
    number: int = 0                # level number (1-12), 0 for the demo map
    sub: int = 0                   # (trilogy build) sub-level (EOB2), 0 otherwise
    info: LevelInfo | None = None
    # Per wall index: flags byte and which .VMP wall set draws it.
    wall_flags: list[int] = field(default_factory=lambda: _wall_flag_preset())
    vmp_map: list[int] = field(default_factory=_default_vmp_map)
    special_types: list[int] = field(default_factory=_default_special_types)
    shaped_walls: set = field(default_factory=set)    # (E4) walls an applied .INF names (their _wllShapeMap is set)

    def apply_info(self, info: LevelInfo) -> None:
        """Merge a level's .INF wall definitions into the engine defaults.

        (trilogy build) Doors first, as initLevelData: toggleWallState sets
        (toggle 1) or clears flag 0x02 on the door's frames wall*10+3 + 0..8,
        all but the middle one. EOB1's LevelInfo has no doors."""
        self.info = info
        for door in info.doors:
            for i in range(9):
                if i != 4:
                    w = door.wall * 10 + 3 + i
                    self.wall_flags[w] = (self.wall_flags[w] | 0x02) if door.toggle else (self.wall_flags[w] & ~0x02)
        for w in info.walls:
            self.shaped_walls.add(w.wall_id)
            self.wall_flags[w.wall_id] = w.flags
            self.vmp_map[w.wall_id] = w.vmp_set
            self.special_types[w.wall_id] = w.special

    def plain_door(self, wall: int) -> bool:
        """(trilogy build, E4) A door wall with no decoration of its own - the
        original's _wllShapeMap[wall] == -1: walls 3-7 and 13-17 start at -1
        (resetWallData) and assignWallsAndDecorations sets any wall an .INF names.
        EOB2's door-opening monsters (walkMonsterNextStep, caps 0x1000) only open these."""
        return (3 <= wall <= 7 or 13 <= wall <= 17) and wall not in self.shaped_walls

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def ahead(self, x: int, y: int, direction: int) -> tuple[int, int]:
        """The square next to (x, y) in a direction. Past the edge of a 32 x 32 map
        the original's square numbers run on modulo 1024 (calcNewBlockPosition:
        block + offset & 0x3FF): north of row 0 is row 31, west of column 0 the row
        above's last column (our fix: we stopped at the edge). Other maps (the
        demo) don't wrap: the result may be outside them."""
        dx, dy = ((0, -1), (1, 0), (0, 1), (-1, 0))[direction & 3]
        nx, ny = x + dx, y + dy
        if not self.in_bounds(nx, ny) and self.width == 32 and self.height == 32:
            b = (ny * 32 + nx) & 0x3FF
            nx, ny = b % 32, b // 32
        return nx, ny

    def face(self, x: int, y: int, side: int) -> int:
        """Raw wall index of one side of a block. Out of bounds = solid."""
        if not self.in_bounds(x, y):
            return 1
        return self.faces[y][x][side]

    def set_face(self, x: int, y: int, side: int, wall: int) -> None:
        f = list(self.faces[y][x])
        f[side] = wall & 0xFF
        self.faces[y][x] = tuple(f)

    def flags(self, x: int, y: int, side: int) -> int:
        return self.wall_flags[self.face(x, y, side)]

    def passable(self, x: int, y: int, side: int) -> bool:
        """Can that side of the block be walked through (bit 0x01)?"""
        return bool(self.flags(x, y, side) & FLAG_PASSABLE)

    def face_kind(self, x: int, y: int, side: int) -> FaceKind:
        """Coarse kind for the minimap and the wireframe view."""
        wid = self.face(x, y, side)
        if wid == 0:
            return FaceKind.OPEN
        if is_door(wid):
            return FaceKind.DOOR
        return FaceKind.OPEN if self.wall_flags[wid] & FLAG_PASSABLE else FaceKind.WALL

    def door_sides(self, x: int, y: int) -> list[int]:
        """Sides of a block that hold a door (empty if it isn't a door block)."""
        return [s for s in range(4) if self.in_bounds(x, y) and is_door(self.faces[y][x][s])]

    def toggle_door(self, x: int, y: int) -> bool | None:
        """Open a closed door or close an open one, instantly.

        Returns the new state (True = open), or None if there is no door.
        The original animates through the five frames; that comes later.
        """
        sides = self.door_sides(x, y)
        if not sides:
            return None
        faces = list(self.faces[y][x])
        opening = faces[sides[0]] == door_base(faces[sides[0]])
        for s in sides:
            base = door_base(faces[s])
            faces[s] = base + DOOR_FRAMES - 1 if opening else base
        self.faces[y][x] = tuple(faces)
        return opening

    def is_open_block(self, x: int, y: int) -> bool:
        """True if a block has no faces at all (plain corridor/room floor)."""
        return self.in_bounds(x, y) and not any(self.faces[y][x])


# ---------------------------------------------------------------------------
# Loaders
# ---------------------------------------------------------------------------

def load_maz(path: str | Path) -> Level:
    """Parse an original EOB .MAZ file on disk into a Level."""
    path = Path(path)
    return parse_maz(path.read_bytes(), name=path.stem)


def parse_maz(data: bytes, name: str = "level") -> Level:
    """Parse the bytes of an EOB .MAZ file into a Level."""
    if len(data) < MAZ_HEADER.size:
        raise ValueError(f"{name}: file too small to be a .MAZ")

    width, height, faces_per_block = MAZ_HEADER.unpack_from(data, 0)
    if faces_per_block != 4:
        raise ValueError(f"{name}: expected 4 faces per block, got {faces_per_block}")

    expected = MAZ_HEADER.size + width * height * 4
    if len(data) < expected:
        raise ValueError(f"{name}: truncated ({len(data)} bytes, need {expected})")

    faces = []
    offset = MAZ_HEADER.size
    for _y in range(height):
        row = []
        for _x in range(width):
            row.append(tuple(data[offset:offset + 4]))
            offset += 4
        faces.append(row)
    return Level(width, height, faces, name=name)


@lru_cache(maxsize=4)
def _library(game_dir: str):
    """Open a game folder's archives once and reuse them for every read."""
    from pak import PakLibrary  # local import keeps assets.py usable on its own
    return PakLibrary(game_dir)


def read_game_file(data_dir: str | Path, name: str) -> bytes | None:
    """Read a game file by name, from loose files or from the .PAK archives.

    `data_dir` can be the original game folder (with EOBDATA*.PAK) or a folder
    of already-extracted files. Names are matched case-insensitively.
    """
    data_dir = Path(data_dir)
    if not data_dir.is_dir():
        return None
    library = _library(str(data_dir.resolve()))
    if library.has(name):
        return library.read(name)
    # Also accept extracted files sitting in subfolders - but never the Amiga
    # version's (amiga\: read_amiga_file), whose files share many PC names.
    for p in data_dir.rglob("*"):
        if p.is_file() and p.name.upper() == name.upper():
            if AMIGA_FOLDER in (part.lower() for part in p.relative_to(data_dir).parts[:-1]):
                continue
            return p.read_bytes()
    return None


AMIGA_FOLDER = "amiga"          # (trilogy build) the Amiga version's files, beside the PC game's


def read_amiga_file(data_dir: str | Path, name: str) -> bytes | None:
    """(trilogy build) An Amiga version's file: from the game folder's amiga
    folder (written by tools/adf_extract.py), else from the game folder itself
    (where EOB1's Amiga sound files were copied before). Case-insensitive."""
    if not data_dir:
        return None
    for folder in amiga_folders(data_dir):
        for p in folder.iterdir():
            if p.is_file() and p.name.upper() == name.upper():
                return p.read_bytes()
    return read_game_file(data_dir, name)


def amiga_folders(data_dir) -> list:
    """The game folder's amiga folder(s), the name in any case ("amiga", "Amiga"...)."""
    base = Path(data_dir)
    try:
        return [p for p in sorted(base.iterdir()) if p.is_dir() and p.name.lower() == AMIGA_FOLDER]
    except OSError:
        return []


# Small hand-made map so the game runs before original data is wired up.
# '#' = solid block, '.' = open block.
DEMO_MAP = [
    "##########",
    "#........#",
    "#.##.###.#",
    "#.#....#.#",
    "#.#.##.#.#",
    "#...#..#.#",
    "###.#.##.#",
    "#...#....#",
    "#.####.#.#",
    "##########",
]


def level_from_ascii(rows: list[str], name: str = "demo") -> Level:
    """Build a Level from ASCII art. Solid blocks get stone (id 1) on all sides."""
    faces = [[(1, 1, 1, 1) if ch == "#" else (0, 0, 0, 0) for ch in row]
             for row in rows]
    return Level(len(rows[0]), len(rows), faces, name=name)


def load_level(data_dir: str | Path | None, level: int = 1, sub: int = 0) -> Level:
    """Load LEVELn.MAZ from a game folder (PAKs) or extracted files, else the demo map.

    (trilogy build) `sub` picks a sub-level (EOB2). As ScummVM's loadLevel, a
    sub-level applies every earlier sub-level's .INF first (initLevelData for
    0..sub), so level.info is the sub's own. A sub-level the level lacks
    raises ValueError."""
    if data_dir:
        infos = load_level_infos(data_dir, level)
        if infos and not 0 <= sub < len(infos):
            raise ValueError(f"LEVEL{level} has {len(infos)} sub-level(s); no sub-level {sub}")
        info = infos[sub] if infos else None
        maz_name = info.maz_file if info else f"LEVEL{level}.MAZ"
        data = read_game_file(data_dir, maz_name)
        if data is not None:
            lvl = parse_maz(data, name=f"LEVEL{level}")
            lvl.number = level
            lvl.sub = sub
            for each in infos[:sub + 1]:
                lvl.apply_info(each)
            return lvl
        print(f"[assets] {maz_name} not found under {data_dir}; using demo map")
    return level_from_ascii(DEMO_MAP)


def load_level_infos(data_dir: str | Path, level: int) -> list[LevelInfo]:
    """Read LEVELn.INF and parse it with the current game's parser: one LevelInfo
    per sub-level (EOB1 has one), or [] if the file isn't there (trilogy build)."""
    import games
    from formats import decode_cps

    data = read_game_file(data_dir, f"LEVEL{level}.INF")
    if data is None:
        return []
    raw, _pal = decode_cps(data)
    return games.current().parse_level(raw)


def load_level_info(data_dir: str | Path, level: int, sub: int = 0) -> LevelInfo | None:
    """Read and parse LEVELn.INF (sub-level `sub`), or None if it isn't there."""
    infos = load_level_infos(data_dir, level)
    return infos[sub] if 0 <= sub < len(infos) else None


@dataclass
class Shape:
    """A sprite: indexed pixels, colour 0 = transparent.

    `key` names the picture as export_assets.py exports it (and as the
    enhanced graphics look for a redrawn one); `alt_keys` are other names
    to try (e.g. a bigger size of the same sprite); `fx` an effect the
    enhanced graphics apply (("shade", steps) for distant monsters,
    ("flash", colour) for a monster just hit). (our addition)"""
    width: int
    height: int
    pixels: bytes
    key: str | None = field(default=None, compare=False, repr=False)
    alt_keys: tuple = field(default=(), compare=False, repr=False)
    fx: tuple | None = field(default=None, compare=False, repr=False)
    # (our addition) A shrunk sprite's real width: the rest of `width` is the blank the original
    # pads it with (monsters.scale_step), which a redrawn picture mustn't be stretched over.
    real_w: float | None = field(default=None, compare=False, repr=False)


def encode_16_colours(shape: "Shape") -> "Shape":
    """The original keeps sprites in 16 colours (Screen_EoB::encodeShape without
    encode8bit: monsters, decorations, doors): the first 16 different colours found;
    any later colour becomes the first one (moved here from monsters.py, trilogy
    build: EOB2's decorations have more than 16)."""
    seen = {}
    first = None
    out = bytearray(len(shape.pixels))
    for i, p in enumerate(shape.pixels):
        if first is None:
            first = p
        if p not in seen:
            if len(seen) < 16:
                seen[p] = p
            else:
                out[i] = first
                continue
        out[i] = p
    return Shape(shape.width, shape.height, bytes(out))


def cut_shape(page: bytes, x8: int, y: int, w8: int, h: int) -> Shape:
    """Cut a sprite out of a 320x200 page. x and width are in 8-pixel units,
    as in the original's sprite tables; y and height are in pixels."""
    x, w = x8 * 8, w8 * 8
    rows = [page[(y + r) * 320 + x:(y + r) * 320 + x + w] for r in range(h)]
    return Shape(w, h, b"".join(rows))


@dataclass
class Decoration:
    """One wall decoration as placed on a level (drain, lever, niche, ...).

    A decoration has up to 10 sizes, one per view position kind; the scene
    tables pick which. `next` chains several decorations on one wall
    (0 = end of chain, otherwise index + 1 into the level's decoration list).
    """
    shapes: list[int]       # 10 sprite ids (-1 = not drawn at that size)
    next: int
    flags: int              # 1: mirror on side walls, 2: mirror with floor, 4: centred
    xs: list[int]
    ys: list[int]


def parse_decoration_dat(data: bytes) -> tuple[list[Decoration], list[tuple[int, int, int, int]]]:
    """Read a decoration .DAT: definitions, then sprite rectangles.

        u16 count, then per decoration 52 bytes:
            10 x u8 sprite id (0xFF = none), u8 next, u8 flags,
            10 x s16 x, 10 x s16 y
        u16 count, then sprite rectangles 4 x u16: x(8px), y, w(8px), h
    """
    (n,) = struct.unpack_from("<H", data, 0)
    p = 2
    decos = []
    for _ in range(n):
        ids = [-1 if v == 0xFF else v for v in data[p:p + 10]]
        nxt, flags = data[p + 10], data[p + 11]
        xs = list(struct.unpack_from("<10h", data, p + 12))
        ys = list(struct.unpack_from("<10h", data, p + 32))
        decos.append(Decoration(ids, nxt, flags, xs, ys))
        p += 52
    (m,) = struct.unpack_from("<H", data, p)
    rects = [struct.unpack_from("<4H", data, p + 2 + i * 8) for i in range(m)]
    return decos, rects


# Door shape slots with a door button: frames of door types 0 and 2.
_DOORS_WITH_SWITCH = list(range(3, 8)) + list(range(13, 18))


@dataclass
class LevelGraphics:
    """Everything needed to draw a level in the original style."""
    palette: list[tuple[int, int, int]]   # level palette (e.g. BRICK.PAL)
    colours: bytes                        # VCN nibble -> palette index (32 entries)
    tiles: bytes                          # 8x8 4-bit tiles, 32 bytes each
    vmp: list[int]                        # tile layout for every view position
    playfield: bytes                      # PLAYFLD.CPS, the screen around the view
    door_shapes: dict[int, Shape] = field(default_factory=dict)       # slot -> door sprite
    door_switches: dict[int, tuple[Shape, int, int]] = field(default_factory=dict)  # slot -> (sprite, x, y)
    decorations: list[Decoration] = field(default_factory=list)       # as placed on this level
    deco_shapes: dict[int, Shape] = field(default_factory=dict)       # sprite id -> sprite
    # Per wall index: first decoration (index + 1), 0 = none, -1 = door with a button.
    wall_decoration: list[int] = field(default_factory=lambda: [0] * 256)
    teleporter: list[Shape] = field(default_factory=list)            # 6 sparkle sprites
    name: str = ""                        # the graphics' name (BRICK, BLUE, ...)
    # (trilogy build) EOB2: the sub-level's doors by door type (DoorDef, from its
    # .INF; their sprites go in door_shapes / door_switches), and the wall of
    # force's 6 sprites.
    door_defs: dict = field(default_factory=dict)
    wall_of_force: list = field(default_factory=list)
    lightning: "Shape | None" = None      # (EOB2) the lightning column's sprite (special event 0)
    # (trilogy build) The level palette's grey fade table (one shading step,
    # createColorFadeTable(12, 85)), for sprites scaleShape shrinks and shades.
    fade: bytes = b""


def load_level_graphics(data_dir: str | Path, info: "LevelInfo | str", earlier: list = ()) -> LevelGraphics:
    """Load a level's wall tiles, palette, door and decoration sprites.

    `info` is the level's LevelInfo; a bare graphics name (e.g. "BRICK")
    loads only the wall tiles.
    """
    from formats import decode_image, load_palette, parse_vcn, parse_vmp
    from games import T

    def need(name: str) -> bytes:
        data = read_game_file(data_dir, name)
        if data is None:
            raise FileNotFoundError(f"{name} not found under {data_dir}")
        return data

    from drawlist import tag
    gfx_name = info if isinstance(info, str) else info.gfx_name
    colours, tiles = parse_vcn(need(f"{gfx_name}.VCN"))
    gfx = LevelGraphics(
        # (trilogy build) EOB2's sub-levels may name their own palette.
        palette=load_palette(need(f"{getattr(info, 'palette_file', '') or gfx_name}.PAL")),
        colours=colours,
        tiles=tiles,
        vmp=parse_vmp(need(f"{gfx_name}.VMP")),
        playfield=decode_image(need("PLAYFLD.CPS")),
        name=gfx_name,
    )
    if isinstance(info, str):
        return gfx
    from monsters import grey_fade_table
    pal_name = getattr(info, "palette_file", "") or gfx_name
    gfx.fade = grey_fade_table(bytes(v & 0x3F for v in need(f"{pal_name}.PAL")[:768]))

    # Teleporter sparkles (the same for every level), from DECORATE.CPS.
    deco_page = decode_image(need("DECORATE.CPS"))
    gfx.teleporter = [tag(cut_shape(deco_page, *T.TELEPORTER_SHAPE_DEFS[i * 4:i * 4 + 4]),
                          f"walls/{gfx_name}/teleporter/sparkle{i}") for i in range(6)]

    # Doors: three sizes per door type, plus their buttons, from DOOR.CPS.
    door_page = None
    for door_type, first_slot in info.door_sets:
        if door_type == 0xFF:
            continue
        if door_page is None:                       # (EOB1; EOB2's doors: LevelInfo.doors)
            door_page = decode_image(need("DOOR.CPS"))
        for size in range(3):
            k = (door_type * 3 + size) * 4
            folder = f"walls/{gfx_name}/doors/door{door_type}"
            gfx.door_shapes[first_slot + size] = tag(cut_shape(door_page, *T.DOOR_SHAPE_DEFS[k:k + 4]),
                                                     f"{folder}_size{size}", f"{folder}_size2")
            sw = tag(cut_shape(door_page, *T.DOOR_SWITCH_SHAPE_DEFS[k:k + 4]),
                     f"{folder}_button_size{size}", f"{folder}_button_size2")
            c = door_type * 6 + size * 2
            gfx.door_switches[first_slot + size] = (sw, T.DOOR_SWITCH_COORDS[c], T.DOOR_SWITCH_COORDS[c + 1])
    # (trilogy build) EOB2: doors from the .INF's door records (loadDoorShapes):
    # door type t's three sizes go in slots t*3 .. t*3+2, its two switches in
    # the first two of them.
    for door in getattr(info, "doors", ()):
        page = decode_image(need(f"{door.file}.CPS"))
        gfx.door_defs[door.wall] = door
        folder = f"walls/{gfx_name}/doors/{door.file}"
        for i, rect in enumerate(door.shapes):
            gfx.door_shapes[door.wall * 3 + i] = tag(encode_16_colours(cut_shape(page, *rect)),
                                                    f"{folder}_size{i}", f"{folder}_size0")
        for i, (x8, y, w8, h, sx, sy) in enumerate(door.switches):
            sw = tag(encode_16_colours(cut_shape(page, x8, y, w8, h)),
                     f"{folder}_button_size{i}", f"{folder}_button_size0")
            gfx.door_switches[door.wall * 3 + i] = (sw, sx, sy)
    if hasattr(T, "LIGHTNING_SHAPE_DEF"):
        gfx.lightning = tag(encode_16_colours(cut_shape(deco_page, *T.LIGHTNING_SHAPE_DEF)), "walls/lightning")
    if hasattr(T, "WALL_OF_FORCE_SHAPE_DEFS"):
        d = T.WALL_OF_FORCE_SHAPE_DEFS
        gfx.wall_of_force = [tag(encode_16_colours(cut_shape(deco_page, *d[i * 4:i * 4 + 4])),
                                 f"walls/wall_of_force/sprite{i}") for i in range(6)]
    for wid in _DOORS_WITH_SWITCH:
        gfx.wall_decoration[wid] = -1

    # Decorations, replaying the .INF entries in order like the original.
    # (trilogy build) A sub-level (EOB2) replays the earlier sub-levels' first, as
    # loadLevel runs initLevelData for each: every run starts the decoration list
    # again from its first place (releaseDecorations) and drops the sprites, but
    # walls keep their links - so a wall only an earlier sub-level defined shows
    # whatever now stands at its place, as in the original.
    for inf in list(earlier) + [info]:
        gfx.deco_shapes = {}
        count = 0
        page, defs, rects = None, [], []
        for entry in inf.entries:
            if isinstance(entry, tuple):                  # switch decoration files
                cps, dat = entry
                page = decode_image(need(f"{cps}.CPS"))
                defs, rects = parse_decoration_dat(need(dat))
                continue
            if entry.decoration < 0 or page is None:
                gfx.wall_decoration[entry.wall_id] = 0
                continue
            gfx.wall_decoration[entry.wall_id] = count + 1
            index = entry.decoration
            while True:
                d = defs[index]
                placed = Decoration(list(d.shapes), 0, d.flags, list(d.xs), list(d.ys))
                for sid in placed.shapes:
                    # Sprites are cached by id: the first file that provides one wins.
                    if sid >= 0 and sid not in gfx.deco_shapes:
                        gfx.deco_shapes[sid] = tag(encode_16_colours(cut_shape(page, *rects[sid])),
                                                   f"walls/{gfx_name}/decorations/{cps}/sprite{sid:03d}")
                if count < len(gfx.decorations):
                    gfx.decorations[count] = placed
                else:
                    gfx.decorations.append(placed)
                count += 1
                if not d.next:
                    break
                placed.next = count + 1
                index = d.next
    return gfx


# ---------------------------------------------------------------------------
# Images
# ---------------------------------------------------------------------------

# The palette the in-game screens use. Intro/cutscene images ship their own
# .COL with the same name (TITLE-V.CMP -> TITLE-V.COL); default_palette_for
# picks that automatically.
GAME_PALETTE = "EOBPAL.COL"
TITLE_IMAGE = "TITLE-V.CMP"   # VGA title screen (EOBTITLE.CMP is an unused leftover)


@dataclass
class Image:
    """An 8-bit indexed image: one palette index per pixel, row by row."""
    name: str
    width: int
    height: int
    pixels: bytes
    palette: list[tuple[int, int, int]]


def default_palette_for(data_dir: str | Path, image_name: str) -> str:
    """The .COL with the image's own name if one exists, else the game palette."""
    stem = Path(image_name).stem.upper()
    if read_game_file(data_dir, f"{stem}.COL") is not None:
        return f"{stem}.COL"
    return GAME_PALETTE


def load_image(data_dir: str | Path, name: str, palette_name: str | None = None) -> Image:
    """Load a 320x200 .CPS/.CMP image with a palette (auto-picked if omitted)."""
    from formats import SCREEN_H, SCREEN_W, decode_image, load_palette

    data = read_game_file(data_dir, name)
    if data is None:
        raise FileNotFoundError(f"{name} not found under {data_dir}")
    palette_name = palette_name or default_palette_for(data_dir, name)
    pal_data = read_game_file(data_dir, palette_name)
    if pal_data is None:
        raise FileNotFoundError(f"palette {palette_name} not found under {data_dir}")
    return Image(name.upper(), SCREEN_W, SCREEN_H, decode_image(data), load_palette(pal_data))


# ---------------------------------------------------------------------------
# Item sprites
# ---------------------------------------------------------------------------

@dataclass
class ItemGraphics:
    """Item sprites. Floor sprites come in four sizes: full, then three
    pre-shrunk copies stored under each one in the sheet."""
    icons: list[Shape]                    # 16x16 inventory / cursor icons
    large: list[list[Shape]]              # [size][sprite], ITEML1.CPS
    small: list[list[Shape]]              # [size][sprite], ITEMS1.CPS
    thrown: list[list[Shape]]             # [size][sprite], THROWN.CPS
    blue: list[Shape] = field(default_factory=list)   # icons as "detect magic" shows magic items

    def floor_sprite(self, shape_id: int, size: int) -> Shape | None:
        """Sprite for an item's floor-shape id (0-13 large, 15+ small)."""
        from games import T
        if shape_id < T.NUM_LARGE_ITEM_SHAPES:
            return self.large[size][shape_id]
        if shape_id < 15:
            return None
        i = shape_id - 15
        return self.small[size][i] if i < len(self.small[size]) else None


def load_item_graphics(data_dir: str | Path) -> ItemGraphics:
    """Cut the item sprite sheets the way the original does."""
    from formats import decode_image
    from games import T

    def page(name):
        data = read_game_file(data_dir, name)
        if data is None:
            raise FileNotFoundError(f"{name} not found under {data_dir}")
        return decode_image(data)

    from drawlist import tag

    def sheet(name, count, w8, folder):
        # EOB1: sprites in columns of 3, 64 pixels apart: the full-size sprite
        # (w8 x 24), then sizes 1-3 below it, each 16 high and narrower
        # (size 3 is 8 high). (trilogy build) EOB2: columns of 8, 24 apart, and
        # the smaller sizes are shrunk from the full one (scaleShape).
        # Sprites keep 16 colours (encodeShape).
        p = page(name)
        rows, step = T.ITEM_SHEET_ROWS, T.ITEM_SHEET_STEP
        sizes = [[encode_16_colours(cut_shape(p, (i // rows) * w8, (i % rows) * step, w8, 24))
                  for i in range(count)]]
        for c in range(3):
            if T.ITEM_SIZES_IN_SHEET:
                sw8 = 6 - 2 * c if w8 == 8 else 3 - c       # large: 48/32/16 px, small: 24/16/8 px
                sizes.append([encode_16_colours(cut_shape(p, (i // rows) * w8, (i % rows) * step + 24 + c * 16,
                                                          sw8, 16 - (c >> 1) * 8)) for i in range(count)])
            else:
                from monsters import scale_step
                sizes.append([scale_step(s) for s in sizes[-1]])
        for size, shapes in enumerate(sizes):              # (smaller sizes fall back on size 0)
            for i, s in enumerate(shapes):
                tag(s, f"items/{folder}/size{size}/sprite{i:02d}", f"items/{folder}/size0/sprite{i:02d}")
        return sizes

    icons_page = page("ITEMICN.CPS")
    shared = getattr(T, "SHARED_ITEM_ICONS", ())     # (E12) EOB2: icons drawn as EOB1's - its redrawn ones too
    icons = [tag(cut_shape(icons_page, (i % 20) * 2, (i // 20) * 16, 2, 16), f"items/icons/icon{i:03d}",
                 *((f"eob1/items/icons/icon{i:03d}",) if i in shared else ()))
             for i in range(T.NUM_ITEM_ICONS)]
    # ITEMRMP.VGA: per icon, new colours for its (up to) 16 colours, in the
    # order they first appear - the original keeps icons in 16 colours.
    remap = read_game_file(data_dir, "ITEMRMP.VGA") or b""
    blue = []
    for i, icon in enumerate(icons):
        order = {}
        for p in icon.pixels:
            if p not in order and len(order) < 16:
                order[p] = len(order)
        table = remap[i * 16:(i + 1) * 16]
        if len(table) < 16:
            blue.append(icon)
            continue
        blue.append(Shape(icon.width, icon.height,
                          bytes((table[order[p]] if p and p in order else p) for p in icon.pixels),
                          key=f"items/icons_detect_magic/icon{i:03d}"))
    thrown = sheet("THROWN.CPS", T.NUM_THROWN_ITEM_SHAPES, 4, "thrown")
    cells = getattr(T, "THROWN_SPELL_CELLS", None)
    if cells:                                          # (our fix) EOB2's flying spells' pictures
        from monsters import scale_step
        p = page("THROWN.CPS")
        for i in sorted(cells):
            x8, y, w8, h = cells[i]
            shape = cut_shape(p, x8, y, w8, h)          # (all their colours: no 16-colour cut)
            for size in range(len(thrown)):
                while len(thrown[size]) < i:
                    thrown[size].append(None)
                tag(shape, f"items/thrown/size{size}/sprite{i:02d}", f"items/thrown/size0/sprite{i:02d}")
                thrown[size].append(shape)
                shape = scale_step(shape)
    numbers = getattr(T, "THROWN_HIRES_NUMBERS", None)
    if numbers:                                        # (our fix) EOB2: named as EOB1's same sprite
        like = getattr(T, "THROWN_HIRES_LOOKALIKES", {})
        for size, shapes in enumerate(thrown):
            for i, s in enumerate(shapes):
                if s is None or i >= len(numbers):
                    continue
                keys = []                              # its size, then size 0; then the look-alike's
                for n in (numbers[i], like.get(numbers[i])):
                    for sz in ((size, 0) if n is not None else ()):
                        k = f"items/thrown/size{sz}/sprite{n:02d}"
                        if k not in keys:
                            keys.append(k)
                s.key, s.alt_keys = keys[0], tuple(keys[1:])   # (replacing the index names)
    return ItemGraphics(
        icons=icons,
        blue=blue,
        large=sheet("ITEML1.CPS", T.NUM_LARGE_ITEM_SHAPES, 8, "floor_large"),
        small=sheet("ITEMS1.CPS", T.NUM_SMALL_ITEM_SHAPES, 4, "floor_small"),
        thrown=thrown,
    )
