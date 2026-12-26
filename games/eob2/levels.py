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

"""games/eob2/levels.py - Eye of the Beholder 2's LEVELn.INF (trilogy build, step E1).

As ScummVM reads it (engine/scene_eob.cpp loadLevel / initLevelData,
engine/darkmoon.cpp loadMonsterProperties / loadDoorShapes,
engine/sprites_eob.cpp loadActiveMonsterData, script/script_eob.cpp
initScriptTimers). `raw` is the decompressed file:

  raw[0:2]  u16 `first`: where the script node starts.
  raw[2:]   the sub-levels, a chain of nodes: u16 offset of the next node
            (counted from raw[2]), then the sub-level's record. The chain
            ends at the script node.

  A sub-level's record:
    tag     0xEC: .MAZ name (13), graphics set (13), then a byte: unless
            0xFF, a palette name (13) follows. Other tags: none of these;
            the sub keeps the previous sub's.
    sound file (13)
    2 doors: a tag (0xEC = toggle 0, 0xEA = toggle 1, else no door and
            nothing more); .CPS name (13), wall, door type, no-switch,
            3 shapes (u16 x8, y, w8, h), 2 switches (u16 x8, y, w8, h, x, y)
    u16 party steps between calls of the level's script
    2 monster sets: a tag (0xEC = present); layout, slot, name (13),
            has decorations
    monster types (loadMonsterProperties) until a type byte of 0xFF
    a tag: 0xEC = u16 count, then entries: 0xEC + .CPS (13) + .DEC (13)
            switches decoration files, any other byte + 5 bytes defines a
            wall index as EOB1 (flags stored with 0x04 inverted)
    timed scripts: u16 function, u16 ticks (x 18) pairs until -1
    two unused bytes (0xFFFF), then the next node.

  The script node (at raw[first]): u16 `len`, a tag: 0xEC = monster timer
  pairs until 0xFF, then 30 monsters x 14 bytes (as EOB1). The script
  follows up to raw[len] (trigger offsets count from its start), then the
  trigger table: u16 count, entries u16 block, u16 flags, u16 offset.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field

from assets import LevelInfo, WallDef

TAG = 0xEC
DOOR_TOGGLE_TAGS = {0xEC: 0, 0xEA: 1}


@dataclass
class DoorDef:
    """One of a sub-level's two door types (initLevelData, loadDoorShapes)."""
    toggle: int                 # toggleWallState: 1 sets wall flag 0x02 on its frames, 0 clears it
    file: str                   # the .CPS its shapes are cut from
    wall: int                   # which door type it is (0 or 1): wall indices wall*10+3 ...
    door_type: int              # _doorType: how it opens
    no_switch: int              # _noDoorSwitch
    shapes: list = field(default_factory=list)     # 3 x (x8, y, w8, h): near, middle, far
    switches: list = field(default_factory=list)   # 2 x (x8, y, w8, h, x, y)


@dataclass
class MonsterProps:
    """One monster type of a sub-level (loadMonsterProperties, in its order)."""
    armor_class: int
    hit_chance: int
    level: int
    hp_dc_times: int
    hp_dc_pips: int
    hp_dc_base: int
    attacks_per_round: int
    dmg_dc: list                # 3 x (times, pips, base)
    immunity_flags: int
    caps_flags: int
    type_flags: int
    experience: int
    u30: int
    sound1: int
    sound2: int
    num_remote_attacks: int
    remote_weapon_change_mode: int
    remote_weapons: list
    tu_resist: int
    dmg_modifier_evade: int
    decorations: tuple          # 3 bytes


class _Reader:
    """Reads the file, raising ValueError naming the level when it runs out."""

    def __init__(self, raw: bytes, name: str, pos: int = 0):
        self.raw, self.name, self.pos = raw, name, pos

    def fail(self, what: str):
        raise ValueError(f"{self.name}: {what} (at byte {self.pos})")

    def need(self, n: int):
        if self.pos < 0 or self.pos + n > len(self.raw):
            self.fail("the file ends too soon")

    def u8(self) -> int:
        self.need(1)
        self.pos += 1
        return self.raw[self.pos - 1]

    def s8(self) -> int:
        v = self.u8()
        return v - 256 if v > 127 else v

    def u16(self) -> int:
        self.need(2)
        self.pos += 2
        return struct.unpack_from("<H", self.raw, self.pos - 2)[0]

    def s16(self) -> int:
        v = self.u16()
        return v - 65536 if v > 32767 else v

    def name13(self) -> str:
        self.need(13)
        self.pos += 13
        return self.raw[self.pos - 13:self.pos].split(b"\0")[0].decode("ascii", "replace").upper()


def _monster_props(r: _Reader) -> dict:
    """loadMonsterProperties: type byte, then its record, until 0xFF."""
    props = {}
    cmd = r.u8()
    while cmd != 0xFF:
        ac, hit, lvl = r.s8(), r.s8(), r.s8()
        hp = (r.u8(), r.u8(), r.u8())
        attacks = r.u8()
        dmg = [(r.u8(), r.u8(), r.s8()) for _ in range(3)]
        immunity, caps, types_, xp = r.u16(), r.u16(), r.u16(), r.u16()
        u30, sound1, sound2 = r.u8(), r.s8(), r.s8()
        remote = r.u8()
        mode, weapons = 0, []
        if r.u8() != 0xFF:
            mode = r.u8()
            for _ in range(r.u8()):
                weapons.append(r.s8())
                r.u8()          # (each weapon takes two bytes; the second is unused)
        tu, evade = r.s8(), r.u8()
        decorations = (r.u8(), r.u8(), r.u8())
        props[cmd] = MonsterProps(ac, hit, lvl, *hp, attacks, dmg, immunity, caps, types_, xp,
                                  u30, sound1, sound2, remote, mode, weapons, tu, evade, decorations)
        cmd = r.u8()
    return props


def _sub_level(r: _Reader, sub: int, prev: LevelInfo | None) -> LevelInfo:
    """One sub-level's record (initLevelData)."""
    if r.u8() == TAG:
        maz, gfx = r.name13(), r.name13()
        palette = r.name13() if r.u8() != 0xFF else gfx
    elif prev is not None:
        maz, gfx, palette = prev.maz_file, prev.gfx_name, prev.palette_file
    else:
        r.fail("the first sub-level has no maze")
    sound = r.name13()

    doors = []
    for _ in range(2):
        tag = r.u8()
        if tag not in DOOR_TOGGLE_TAGS:
            continue
        file = r.name13()
        wall, door_type, no_switch = r.u8(), r.u8(), r.u8()
        if wall > 1:
            r.fail(f"door number {wall} (there are two door slots)")
        shapes = [(r.u16(), r.u16(), r.u16(), r.u16()) for _ in range(3)]
        switches = []
        for _ in range(2):
            rect = (r.u16(), r.u16(), r.u16(), r.u16())
            x, y = r.u16() & 0xFF, r.u16() & 0xFF       # (loadDoorShapes reads one byte of each)
            switches.append(rect + (x, y))
        doors.append(DoorDef(DOOR_TOGGLE_TAGS[tag], file, wall, door_type, no_switch, shapes, switches))

    steps = r.u16()
    monster_sets, decorations, shapes = [None, None], [False, False], []
    for _ in range(2):
        if r.u8() != TAG:
            continue
        layout, slot, name, has_dec = r.u8(), r.u8(), r.name13(), r.u8()
        if slot > 1:
            r.fail(f"monster set slot {slot}")
        monster_sets[slot] = (layout, name)
        decorations[slot] = bool(has_dec)
        shapes.append(name)

    props = _monster_props(r)

    deco_files, walls, entries = [], [], []
    if r.u8() == TAG:
        for _ in range(r.u16()):
            if r.u8() == TAG:
                deco_files.append((r.name13(), r.name13()))
                entries.append(deco_files[-1])
            else:
                wid, vmp, dec, special, flags = (r.u8() for _ in range(5))
                walls.append(WallDef(wid, vmp, dec - 256 if dec > 127 else dec, special, flags ^ 0x04))
                entries.append(walls[-1])

    timers = []
    func = r.s16()
    while func != -1:
        timers.append((func & 0xFFFF, r.u16()))
        func = r.s16()

    return LevelInfo(maz, gfx, shapes, deco_files, walls, [], entries,
                     timer_mode=3,          # (EOB2's _scriptTimersMode stays 3: timers and steps)
                     script_steps=steps, monster_sets=monster_sets, sub=sub, palette_file=palette,
                     sound_file=sound, doors=doors, monster_decorations=decorations,
                     monster_props=props, script_timers=timers)


def parse_level_file(raw: bytes, name: str = "LEVEL") -> list[LevelInfo]:
    """A decompressed EOB2 LEVELn.INF -> one LevelInfo per sub-level (see the module's
    docstring). A damaged file raises ValueError naming `name`."""
    r = _Reader(raw, name)
    first = r.u16()
    end_of_chain = first - 2              # the script node, counted from raw[2]
    infos: list[LevelInfo] = []
    node = 0
    while node != end_of_chain:
        if node > end_of_chain:
            r.fail("the sub-level chain runs past the script")
        r.pos = 2 + node
        nxt = r.u16()
        if nxt <= node:
            r.fail("the sub-level chain doesn't move forward")
        infos.append(_sub_level(r, len(infos), infos[-1] if infos else None))
        if r.pos + 2 != 2 + nxt:        # (two unused bytes end each record)
            r.fail(f"sub-level {len(infos) - 1} doesn't end where the next starts")
        node = nxt

    # The script node: monsters, the script, the triggers (loadLevel).
    r.pos = first
    script_end = r.u16()
    monster_timers, monster_table = [], b""
    if r.u8() == TAG:
        b = r.u8()
        while b != 0xFF:
            monster_timers.append((b, r.u8()))
            b = r.u8()
        r.need(30 * 14)
        monster_table = bytes(raw[r.pos:r.pos + 30 * 14])
        r.pos += 30 * 14
    if script_end < r.pos:
        r.fail("the script ends before it starts")
    r.need(script_end - r.pos)
    script = bytes(raw[r.pos:script_end])
    r.pos = script_end
    triggers = {}
    for _ in range(r.u16()):
        block, flags, offset = r.u16(), r.u16(), r.u16()
        triggers[block] = (flags, offset)
    if r.pos != len(raw):
        r.fail("the trigger table doesn't end at the end of the file")

    for info in infos:
        info.monster_timers, info.monster_table = monster_timers, monster_table
        info.script, info.triggers = script, triggers
    return infos
