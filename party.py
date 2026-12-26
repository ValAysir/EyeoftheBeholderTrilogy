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
party.py - Characters, their classes and races, and the original save file.

A party has six places; EOB1 starts with four characters and lets two NPCs
join later. Each character is one record in the original's layout, so an
original EOBDATA.SAV can be read straight in.

Class codes 0-14 cover single and multi-class combinations ("FIGHTER/MAGE"
and so on). Each is made of up to three *class types*:
    0 fighter, 1 mage, 2 cleric, 3 thief, 4 paladin, 5 ranger
and the character has a level and an experience total for each.

Inventory: 27 slots per character, holding item numbers (0 = empty):
    0-1 hands, 2-15 backpack, 16 quiver, 17 armour, 18 bracers,
    19 helmet, 20 necklace, 21 boots, 22-24 belt, 25-26 rings.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field

# --- Names (English, from the original) -------------------------------------------

RACE_SEX_NAMES = (
    "HUMAN MALE", "HUMAN FEMALE", "ELF MALE", "ELF FEMALE", "HALF-ELF MALE",
    "HALF-ELF FEMALE", "DWARF MALE", "DWARF FEMALE", "GNOME MALE", "GNOME FEMALE",
    "HALFLING MALE", "HALFLING FEMALE",
)
RACE_NAMES = ("Human", "Elf", "Half-elf", "Dwarf", "Gnome", "Halfling")
CLASS_NAMES = (
    "FIGHTER", "RANGER", "PALADIN", "MAGE", "CLERIC", "THIEF", "FIGHTER/CLERIC",
    "FIGHTER/THIEF", "FIGHTER/MAGE", "FIGHTER/MAGE/THIEF", "THIEF/MAGE",
    "CLERIC/THIEF", "FIGHTER/CLERIC/MAGE", "RANGER/CLERIC", "CLERIC/MAGE",
)
ALIGNMENT_NAMES = (
    "LAWFUL GOOD", "NEUTRAL GOOD", "CHAOTIC GOOD", "LAWFUL NEUTRAL", "TRUE NEUTRAL",
    "CHAOTIC NEUTRAL", "LAWFUL EVIL", "NEUTRAL EVIL", "CHAOTIC EVIL",
)
CLASS_TYPE_NAMES = ("Fighter", "Mage", "Cleric", "Thief", "Paladin", "Ranger")

# --- Class rules (engine tables) ----------------------------------------------------

# For each class code: its three class types (-1 = none).
CLASS_TYPES = (
    (0, -1, -1), (5, -1, -1), (4, -1, -1), (1, -1, -1), (2, -1, -1), (3, -1, -1),
    (0, 2, -1), (0, 3, -1), (0, 1, -1), (0, 1, 3), (3, 1, -1), (2, 3, -1),
    (0, 2, 1), (5, 2, -1), (2, 1, -1),
)
# (trilogy build) CLASS_FLAGS - the bits scripts and items test ("is a ... in the
# party": 1 fighter, 2 mage, 4 cleric, 8 thief) - is each game's table
# (games/<game>/tables.py); party.CLASS_FLAGS answers for the current game.

# Experience needed for each level, per class type (paladin and ranger share).
_EXP_FIGHTER = (0, 2000, 4000, 8000, 16000, 32000, 64000, 125000, 250000, 500000, 750000)
_EXP_MAGE = (0, 2500, 5000, 10000, 20000, 40000, 60000, 90000, 135000, 250000, 375000)
_EXP_CLERIC = (0, 1500, 3000, 6000, 13000, 27500, 55000, 110000, 225000, 450000)
_EXP_THIEF = (0, 1250, 2500, 5000, 10000, 20000, 40000, 70000, 110000, 160000, 220000)
_EXP_PALADIN = (0, 2250, 4500, 9000, 18000, 36000, 75000, 150000, 300000, 600000, 900000)
EXPERIENCE_TABLES = (_EXP_FIGHTER, _EXP_MAGE, _EXP_CLERIC, _EXP_THIEF, _EXP_PALADIN, _EXP_PALADIN)

# (trilogy build) START_LEVELS (and the starting kit) are each game's tables:
# games/<game>/tables.py; party.START_LEVELS still answers.


def __getattr__(name):
    if name in ("START_LEVELS", "CLASS_FLAGS"):
        from games import T
        return getattr(T, name)
    raise AttributeError(f"module 'party' has no attribute {name!r}")


# Inventory slot numbers.
SLOT_HAND_1, SLOT_HAND_2 = 0, 1
BACKPACK = range(2, 16)
SLOT_QUIVER, SLOT_ARMOR, SLOT_BRACERS, SLOT_HELMET, SLOT_NECKLACE, SLOT_BOOTS = 16, 17, 18, 19, 20, 21
SLOTS_BELT = (22, 23, 24)
SLOTS_RINGS = (25, 26)


@dataclass
class Character:
    """One party member, field for field as the original stores it."""
    id: int = 0
    flags: int = 0                      # bit 0 = this place in the party is used
    name: str = ""
    strength: int = 0
    strength_max: int = 0
    strength_ext: int = 0               # exceptional strength (18/xx), 0-100
    strength_ext_max: int = 0
    intelligence: int = 0
    intelligence_max: int = 0
    wisdom: int = 0
    wisdom_max: int = 0
    dexterity: int = 0
    dexterity_max: int = 0
    constitution: int = 0
    constitution_max: int = 0
    charisma: int = 0
    charisma_max: int = 0
    hp: int = 0
    hp_max: int = 0
    armor_class: int = 10
    disabled_slots: int = 0
    race_sex: int = 0
    cls: int = 0
    alignment: int = 0
    portrait: int = 0
    portrait_alt: str = ""             # (our addition) an extra portrait's letter: portrait38b (hud.PORTRAIT_VARIANTS)
    reflect_ms: int = 0                # (our change) Reflect left, and the shields' cooldown (reflect.py)
    reflect_cd_ms: int = 0
    food: int = 100
    levels: list[int] = field(default_factory=lambda: [0, 0, 0])
    experience: list[int] = field(default_factory=lambda: [0, 0, 0])
    # Memorised spells, 10 slots per spell level (see spells.py); negative =
    # cast, to be relearnt.
    mage_spells: list[int] = field(default_factory=lambda: [0] * 80)
    cleric_spells: list[int] = field(default_factory=lambda: [0] * 80)
    mage_spells_known: int = 0          # spellbook bits
    inventory: list[int] = field(default_factory=lambda: [0] * 27)
    timers: list[int] = field(default_factory=lambda: [0] * 10)   # ms left (0 = unused)
    events: list[int] = field(default_factory=lambda: [0] * 10)   # what each timer does
    effects_remainder: list[int] = field(default_factory=lambda: [0] * 4)
    effect_flags: int = 0
    damage_taken: int = 0
    slot_status: list[int] = field(default_factory=lambda: [0] * 5)  # hands: MISS/HACK/damage...; 2-4 spellbook
    # (our addition, gambits.py) [condition, action] rules, on/off, ms until the next
    gambits: list = field(default_factory=list)
    gambits_on: bool = True
    gambit_rest: int = 0

    # -- Derived ------------------------------------------------------------------------

    @property
    def present(self) -> bool:
        return bool(self.flags & 1)

    @property
    def race(self) -> int:
        return self.race_sex >> 1

    @property
    def female(self) -> bool:
        return bool(self.race_sex & 1)

    @property
    def class_types(self) -> list[int]:
        return [t for t in CLASS_TYPES[self.cls] if t >= 0]

    @property
    def class_name(self) -> str:
        return CLASS_NAMES[self.cls] if self.cls < len(CLASS_NAMES) else "?"

    @property
    def race_name(self) -> str:
        return RACE_NAMES[self.race] if self.race < len(RACE_NAMES) else "?"

    @property
    def alignment_name(self) -> str:
        return ALIGNMENT_NAMES[self.alignment] if self.alignment < len(ALIGNMENT_NAMES) else "?"

    @property
    def level_text(self) -> str:
        """Levels as the game shows them, e.g. "3" or "2/2"."""
        return "/".join(str(self.levels[i]) for i in range(len(self.class_types)))

    def strength_text(self) -> str:
        if self.strength == 18 and self.strength_ext:
            return "18/00" if self.strength_ext >= 100 else f"18/{self.strength_ext:02d}"
        return str(self.strength)

    @property
    def alive(self) -> bool:
        return self.present and self.hp > -10


# --- Original save file -----------------------------------------------------------------

_CHAR = struct.Struct("<BB11s14bbbbBBBBbB3B3I4x30s30sI27h10I10s4sIB5s6x")   # 243 bytes
_LEVEL_PART = 2040        # per level: 1200 bytes packed walls + 30 monsters x 28 bytes
_LEVEL_WALLS_PACKED = 1200
NUM_SAVE_ITEMS = 500
_CHAR2 = struct.Struct("<BB11s14bhhbBBBBbB3B3I4x80s80sI27h10I10s4sIB5s6x")  # 345 bytes (E9: EOB2 - 16-bit
                                                                            # hit points, 80-byte spell books)


def char_struct(layout):
    """(trilogy build, E9) The character record of a save layout."""
    s = _CHAR2 if layout.hp16 else _CHAR
    assert s.size == layout.char_size, (s.size, layout.char_size)
    return s


def _signed(raw: bytes) -> list:
    return [b - 256 if b > 127 else b for b in raw]


def _parse_character(raw, layout=None) -> Character:
    v = list(raw)
    c = Character()
    c.id, c.flags = v[0], v[1]
    c.name = v[2].split(b"\0")[0].decode("cp437", "replace")
    (c.strength, c.strength_max, c.strength_ext, c.strength_ext_max, c.intelligence,
     c.intelligence_max, c.wisdom, c.wisdom_max, c.dexterity, c.dexterity_max,
     c.constitution, c.constitution_max, c.charisma, c.charisma_max) = v[3:17]
    c.hp, c.hp_max = v[17], v[18]
    # EOB1 keeps hit points in a byte; values below -10 are really 128-255.
    if layout is None or not layout.hp16:
        if c.hp < -10:
            c.hp &= 0xFF
        if c.hp_max < -10:
            c.hp_max &= 0xFF
    (c.armor_class, c.disabled_slots, c.race_sex, c.cls, c.alignment, c.portrait,
     c.food) = v[19:26]
    c.levels = list(v[26:29])
    c.experience = list(v[29:32])
    from spells import spells_from_save
    if layout is not None and layout.spell_bytes == 80:   # (E9: EOB2 keeps the books as they are in play)
        c.mage_spells, c.cleric_spells = _signed(v[32]), _signed(v[33])
    else:
        c.mage_spells, c.cleric_spells = spells_from_save(v[32]), spells_from_save(v[33])
    c.mage_spells_known = v[34]
    c.inventory = list(v[35:62])
    # Timers: ticks left (kept here in milliseconds, 55 to the tick).
    c.timers = [t * 55 for t in v[62:72]]
    events, remainder, c.effect_flags, c.damage_taken, status = v[72:77]
    c.events = [b - 256 if b > 127 else b for b in events]
    c.effects_remainder = list(remainder)
    c.slot_status = [b - 256 if b > 127 else b for b in status]
    return c


@dataclass
class SavedGame:
    """Everything read from an original save (EOB1 EOBDATA.SAV; E9: EOB2 EOBDATA0-5.SAV)."""
    characters: list[Character]
    level: int
    block: int
    facing: int
    hand: int
    script_flags: list[int]              # [level 0-11] + [17] global, as Game.flags
    items: list[tuple]                   # 500 raw item records (see items.Item)
    level_walls: dict[int, list]         # level -> faces[y][x], as the party left it
    level_monsters: dict[int, list] = field(default_factory=dict)  # level -> 30 x 28-byte records
    party_effects: int = 0               # bless, prayer, detect magic...
    settings: bytes = b""                # music, sounds, (hit point bars)
    item_types: list = field(default_factory=list)   # item types 51-56, 16 bytes each
    sub: int = 0                         # (E9) the current sub-level (EOB2)
    name: str | None = None              # (E9) the save's own name (EOB2's 20-byte header)
    prevent_rest: int = 0                # (E9) the script's "prevent rest" (EOB2 keeps it in the file)
    walls_of_force: dict = field(default_factory=dict)  # (E9) level -> 5 x 6 raw bytes (EOB2)
    walls_packed: dict = field(default_factory=dict)    # (E9) level -> the 1200 packed bytes as in the file
    level_raw: dict = field(default_factory=dict)       # (E9) level -> its whole record as in the file


def parse_save(data: bytes, layout=None) -> SavedGame:
    """Read an original PC save, laid out as `layout` (games.SaveLayout; None:
    the current game's - the transfer passes EOB1's). EOB1's:

    Layout: 6 characters x 243 bytes; level, square, facing, item in hand,
    which levels have saved state, party effects; script flags (12 levels
    + global); 500 items x 14 bytes; then per level (1-12) 2040 bytes when
    visited: the level's 4096 wall bytes packed with Format80 into 1200,
    then its 30 monsters, 28 bytes each (see monsters.monster_from_save).
    (E9) EOB2's: a 20-byte name first; 345-byte characters; the sub-level; 32-bit
    flags; "prevent rest" and 18 script flags; 600 items; 17 levels of 2130 bytes
    (30-byte monsters, then 5 walls of force).
    """
    from formats import lcw_decompress
    if layout is None:
        from games import T
        layout = T.SAVE_LAYOUT
    L = layout
    p = L.header
    name = bytes(data[:p]).split(b"\0")[0].decode("cp437", "replace") if p else None
    cs = char_struct(L)
    chars = []
    for _ in range(6):
        c = _parse_character(cs.unpack_from(data, p), L)
        if L.keep_unknown:                     # (our addition: written back as it was)
            o = p + L.char_pad_offset()
            c.save_pad = bytes(data[o:o + 4])
        chars.append(c)
        p += cs.size
    if L.has_sub:
        level, sub, block, facing, hand, temp_flags, party_effects = struct.unpack_from("<HhHHhII", data, p)
    else:
        level, block, facing, hand, temp_flags, party_effects = struct.unpack_from("<HHHhHH", data, p)
        sub = 0
    p += L.party_size()
    prevent_rest = 0
    if L.script_pad:
        prevent_rest = data[p + 1]
        p += 2
        flags = list(struct.unpack_from(f"<{L.num_flags}I", data, p))
        p += 4 * L.num_flags
    else:
        level_flags = list(struct.unpack_from(f"<{L.num_flags}I", data, p))
        p += 4 * L.num_flags
        (global_flags,) = struct.unpack_from("<I", data, p)
        p += 4
        flags = level_flags + [0] * (17 - L.num_flags) + [global_flags]
    items = [struct.unpack_from("<BBBbbbhhhBb", data, p + i * 14) for i in range(L.items)]
    p += L.items * 14

    walls, monsters, wof, wpacked = {}, {}, {}, {}
    tail = p + L.levels * L.level_part
    settings = bytes(data[tail:tail + 3])
    item_types = [bytes(data[tail + 3 + k * 16:tail + 3 + (k + 1) * 16]) for k in range(6)
                  if tail + 3 + (k + 1) * 16 <= len(data)]
    ms = L.monster_size
    lraw = {}
    for i in range(L.levels):
        if L.keep_unknown:                     # (our addition: what the original left in each record)
            lraw[i + 1] = bytes(data[p + i * L.level_part:p + (i + 1) * L.level_part])
        if not temp_flags & (1 << i):
            continue
        start = p + i * L.level_part
        packed = bytes(data[start:start + _LEVEL_WALLS_PACKED])
        if L.keep_unknown:
            wpacked[i + 1] = packed
        faces = lcw_decompress(packed, 4096)
        walls[i + 1] = [[tuple(faces[(y * 32 + x) * 4:(y * 32 + x) * 4 + 4]) for x in range(32)]
                        for y in range(32)]
        m = start + _LEVEL_WALLS_PACKED
        if m + 30 * ms <= len(data):
            monsters[i + 1] = [bytes(data[m + k * ms:m + (k + 1) * ms]) for k in range(30)]
        if L.walls_of_force:
            w = m + 30 * ms
            wof[i + 1] = bytes(data[w:w + 6 * L.walls_of_force])
    return SavedGame(chars, level, block, facing, hand, flags, items, walls, monsters, party_effects,
                     settings, item_types, sub, name, prevent_rest, wof, wpacked, lraw)


# --- A ready-made party ------------------------------------------------------------------

# The default party ScummVM offers for EOB1: (name, race/sex, class,
# alignment, portrait, Str, Int, Wis, Dex, Con, Cha, AC, HP).
DEFAULT_PARTY = (
    ("FIGHTER", 0, 0, 1, 0, 18, 14, 15, 18, 14, 16, 6, 30),
    ("THIEF", 9, 7, 4, 38, 16, 16, 14, 16, 15, 10, 8, 16),
    ("MAGE", 2, 3, 6, 6, 13, 17, 13, 14, 15, 12, 10, 15),
    ("CLERIC", 5, 4, 1, 43, 14, 18, 17, 13, 14, 16, 10, 22),
)

def default_party(items=None, rng=None) -> list[Character]:
    """Four ready-made characters with the original's starting equipment.
    `items` (items.ItemWorld) is used to create their items; without it
    they start empty-handed."""
    from games import T
    party = []
    for i, (name, rs, cls, al, por, st, it, wi, dx, co, ch, ac, hp) in enumerate(DEFAULT_PARTY):
        start = T.START_LEVELS[cls]
        c = Character(id=i, flags=1, name=name, race_sex=rs, cls=cls, alignment=al, portrait=por,
                      strength=st, strength_max=st, intelligence=it, intelligence_max=it,
                      wisdom=wi, wisdom_max=wi, dexterity=dx, dexterity_max=dx,
                      constitution=co, constitution_max=co, charisma=ch, charisma_max=ch,
                      armor_class=ac, hp=hp, hp_max=hp, food=100)
        c.levels = list(start[:3])
        c.experience = [T.START_EXPERIENCE // start[3]] * 3
        party.append(c)
    return start_party(party, items, rng)


def create_inventory_item(items, c, template: int, value: int, slot: int) -> int:
    """createInventoryItem: a copy of the template (identified), with the value
    unless -1, in `slot` - or, that taken, the first free pack slot."""
    if template <= 0:
        return 0
    item = items.duplicate(template)
    if not item:
        return 0
    it = items.items[item]
    it.flags |= 0x40
    if value != -1:
        it.value = value
    if value and (items.types[it.type].extra & 0x7F) < 4:
        it.flags |= 0x80
    if c.inventory[slot]:
        for i in range(2, 16):
            if not c.inventory[i]:
                c.inventory[i] = item
                return item
        return item
    c.inventory[slot] = item
    return item


def give_starting_spells(c: Character) -> None:
    """(our addition) A cleric starts with Cure Light Wounds and a mage with Magic Missile memorised and ready - in
    a new party and in one brought over from the game before - unless they already have spells memorised (or waiting
    to be) of that kind. Paladins and rangers get nothing. The mage's book gets Magic Missile if it hasn't it."""
    import games
    import spells
    from games import T
    rules = games.current().rules
    for kind, cls_type in ((1, 2), (0, 1)):                      # cleric (list type 1; class type 2), mage (0; 1)
        if spells._level_index(c, cls_type) == -1:
            continue
        slots = c.cleric_spells if kind else c.mage_spells
        if any(s and not (kind and s == 29 and rules.spells_v2) for s in slots):
            continue
        if kind:
            s = T.HEAL_SPELLS[0]
            levels = T.CLERIC_LEVELS
        else:
            names = [n.lower() for n in T.MAGE_LIST]
            if "magic missile" not in names:
                continue
            s = names.index("magic missile")
            levels = T.MAGE_LEVELS
            c.mage_spells_known |= 1 << (s - 1)          # (EOB2's starting book hasn't it: it goes in)
        row = (levels[s - 1] - 1) * 10
        for k in range(10):
            if not slots[row + k]:
                slots[row + k] = s
                break


def start_party(chars: list[Character], items=None, rng=None) -> list[Character]:
    """Make four newly created characters ready to play, as the end of the
    original's character creation does (CharacterGenerator::finish): the
    starting equipment by class (each game's: GameDef.start_items), a new
    mage's spell book, (EOB2) Turn Undead for clerics and paladins, current
    stats as the maximums, and two empty places for NPCs."""
    import random
    import games
    from games import T
    party = chars[:4]
    for i, c in enumerate(party):
        c.id, c.flags, c.food = i, 1, 100
    if items is not None:
        games.current().start_items(party, items, rng or random.Random())
    for c in party:
        if T.CLASS_MODIFIER_FLAGS[c.cls] & 0x02:          # mages start with spells in their book
            c.mage_spells_known = T.MAGE_START_BOOK
        if games.current().rules.spells_v2 and T.CLASS_MODIFIER_FLAGS[c.cls] & 0x14:
            c.cleric_spells[0] = 29                       # (GI_EOB2) Turn Undead
        give_starting_spells(c)
        c.strength_max, c.strength_ext_max = c.strength, c.strength_ext
        c.intelligence_max, c.wisdom_max = c.intelligence, c.wisdom
        c.dexterity_max, c.constitution_max, c.charisma_max = c.dexterity, c.constitution, c.charisma
        c.hp_max = c.hp
    party += [Character(id=4), Character(id=5)]           # two empty places for NPCs
    return party


def mixed_case_name(name: str) -> str:
    """(our addition) An all-capitals name (the original's, or one made before
    names kept their small letters) as the enhanced graphics' font shows it
    best: "BELWAR" -> "Belwar". Others are left as they are."""
    return name.title() if name.isupper() else name
