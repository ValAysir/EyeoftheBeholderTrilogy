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
saveload.py - Saved games.

Games are saved in the original EOB1 format (EOBDATA.SAV, 33101 bytes), so
a save made here can be copied into the original game's folder as
EOBDATA.SAV and played there (or in ScummVM), and the other way round.
Following ScummVM's export (saveAsOriginalSaveFile):

    6 characters x 243 bytes
    level, square, facing, item in hand, visited-levels bits, (0)
    script flags: 12 per-level words and the global one
    500 items x 14 bytes
    12 levels x 2040 bytes: the walls (4096 bytes packed into 1200 with
        Format80), then the level's 30 monsters x 28 bytes
    3 settings bytes, then item types 51-56 (the magic weapons) x 16 bytes

Like ScummVM, the spell-effect bits (bless, haste and so on) are written as
zero, because the original keeps them differently. They go into this
game's own slot index instead, with the save's name.

The original has a single save. As ScummVM does, this offers six slots:
saves/SLOT1.SAV ... SLOT6.SAV next to the program, named in saves/slots.json.
The first time, an EOBDATA.SAV found in the game folder is copied into
slot 1 as "<IMPORTED GAME>" (ScummVM's import).
"""

from __future__ import annotations
import games

import json
import re
import time
import struct
from pathlib import Path

import paths

SAVE_DIR = paths.game_save_dir(games.current().id)   # saves/<game>, next to the program (or %APPDATA%; see paths.py)
NUM_SLOTS = 6
SAVE_SIZE = 33101                    # (EOB1's save format; games.current().save_size checks a file)
IMPORTED_NAME = "<IMPORTED GAME>"
FINAL_NAME = "EOBDATA.SAV"          # the final save, in the game's own saves folder
FINAL_HEADER = "FINAL SAVE"         # (E9) its name in EOB2's header (ScummVM: "<target> FINAL")

_CHAR = struct.Struct("<BB11s14bbbbBBBBbB3B3I4x30s30sI27h10I10s4sIB5s6x")   # 243 bytes
_ITEM = struct.Struct("<BBBbbbhhhBb")                                         # 14 bytes
_ITEM_TYPE = struct.Struct("<HHbbbbbbbbbBH")                                  # 16 bytes
_MONSTER = struct.Struct("<BBHBbBBbbbbhhHHHBBBBbx")                           # 28 bytes
_MONSTER2 = struct.Struct("<BBHBbBBbbbbhhHHHBBBBbBBB")                         # 30 bytes (E9: EOB2 - the ranged
                                                                             # weapon in byte 22; direction changed,
                                                                             # steps till ranged and sub at the end)
NUM_ITEMS = 500
NUM_LEVELS = 12                      # (EOB1's save format: room for 12 levels)
LEVEL_PART = 2040
WALLS_PACKED = 1200


def _s8(v: int) -> int:
    v &= 0xFF
    return v - 256 if v > 127 else v


# --- Format80 packing ---------------------------------------------------------------

def lcw_compress(data: bytes) -> bytes:
    """Pack with Westwood's Format80 (the inverse of formats.lcw_decompress):
    runs of one byte become fills, repeats copies of what's already out,
    the rest literals."""
    n = len(data)
    out = bytearray()
    lit = bytearray()
    index: dict[bytes, list[int]] = {}

    def flush():
        while lit:
            chunk = lit[:63]
            del lit[:63]
            out.append(0x80 | len(chunk))
            out.extend(chunk)

    def remember(p):
        if p + 3 <= n:
            index.setdefault(data[p:p + 3], []).append(p)

    i = 0
    while i < n:
        # a run of one byte
        run = 1
        while i + run < n and data[i + run] == data[i] and run < 0xFFFF:
            run += 1
        # the longest earlier copy
        best_len, best_pos = 0, 0
        for p in reversed(index.get(data[i:i + 3], [])[-64:]):
            k = 0
            while i + k < n and data[p + k] == data[i + k] and k < 0xFFFF:
                k += 1
            if k > best_len:
                best_len, best_pos = k, p
        if run >= 5 and run > best_len:
            flush()
            out += bytes((0xFE,)) + struct.pack("<HB", run, data[i])
            step = run
        elif best_len >= 3:
            flush()
            dist = i - best_pos
            if best_len <= 10 and dist <= 0xFFF:
                out += bytes((((best_len - 3) << 4) | (dist >> 8), dist & 0xFF))
            elif best_len <= 64:
                out += bytes((0xC0 | (best_len - 3),)) + struct.pack("<H", best_pos)
            else:
                out += bytes((0xFF,)) + struct.pack("<HH", best_len, best_pos)
            step = best_len
        else:
            lit.append(data[i])
            step = 1
        for p in range(i, i + step):
            remember(p)
        i += step
    flush()
    out.append(0x80)
    return bytes(out)


# --- Writing ---------------------------------------------------------------------------

def _mage_identify() -> int:
    """(our addition) Our Identify's mage list number for the current game (EOB1 26, EOB2 33)."""
    import spells
    return spells.MAGE_IDENTIFY


def _restore_face(c, face) -> None:
    """(trilogy build) A pool face from the extras, if it's one the record stood in for."""
    import faces
    if isinstance(face, int) and 0 <= face < faces.POOL_SIZE and _record_face(face) == c.portrait:
        c.portrait = face


def _identify_slots(c) -> list:
    """(our addition) Where a character has Identify memorised (or to learn):
    [[slot, value], ...] - the original's save has no room for it."""
    return [[i, v] for i, v in enumerate(c.mage_spells) if abs(v) == _mage_identify() and i % 10 < 6]


def _restore_identify(c, slots) -> None:
    for i, v in slots or []:
        if 0 <= int(i) < len(c.mage_spells) and abs(int(v)) == _mage_identify() and not c.mage_spells[int(i)]:
            c.mage_spells[int(i)] = int(v)


def _record_face(portrait: int) -> int:
    """(trilogy build) The face the original record can hold (faces.stand_in);
    the pool's face itself goes in the extras (portrait_pool)."""
    import faces
    return faces.stand_in(portrait, games.T.RECORD_FACES)


def _pool_face(c):
    """The extras' face for a character whose record holds a stand-in, else None."""
    return c.portrait if _record_face(c.portrait) != c.portrait else None


def _char_record(c, L=None) -> bytes:
    from party import char_struct
    L = L or _layout()
    name = c.name.encode("cp437", "replace")[:10]
    spells = []
    if L.spell_bytes == 80:                    # (E9: EOB2's books as they are in play)
        for book in (c.mage_spells, c.cleric_spells):   # (our Identify: not in the original's lists - the extras)
            spells.append(bytes(0 if book is c.mage_spells and abs(v) == _mage_identify() else v & 0xFF
                                for v in (list(book) + [0] * 80)[:80]))
    for book in (() if L.spell_bytes == 80 else (c.mage_spells, c.cleric_spells)):
        raw = bytearray(30)
        for lv in range(5):
            for k in range(6):
                v = book[lv * 10 + k]
                if book is c.mage_spells and abs(v) == _mage_identify():
                    v = 0                      # (our Identify: not in the original's lists - in the extras)
                raw[lv * 6 + k] = v & 0xFF
        spells.append(bytes(raw))
    timers = [(t + 54) // 55 if t > 0 else 0 for t in c.timers]
    status = bytes((list(c.slot_status) + [0] * 5)[k] & 0xFF for k in range(5))
    hp = (_s16(c.hp), _s16(c.hp_max)) if L.hp16 else (_s8(c.hp), _s8(c.hp_max))
    pad = getattr(c, "save_pad", None) if L.keep_unknown else None
    effects = (getattr(c, "effect_flags", 0) & 0xFFFFFFFF) if L.raw_effect_flags else 0
    rec = char_struct(L).pack(
        c.id & 0xFF, c.flags & 0xFF, name,
        _s8(c.strength), _s8(c.strength_max), _s8(c.strength_ext), _s8(c.strength_ext_max),
        _s8(c.intelligence), _s8(c.intelligence_max), _s8(c.wisdom), _s8(c.wisdom_max),
        _s8(c.dexterity), _s8(c.dexterity_max), _s8(c.constitution), _s8(c.constitution_max),
        _s8(c.charisma), _s8(c.charisma_max),
        *hp, _s8(c.armor_class),
        c.disabled_slots & 0xFF, c.race_sex & 0xFF, c.cls & 0xFF, c.alignment & 0xFF,
        _s8(_record_face(c.portrait)), c.food & 0xFF, *[v & 0xFF for v in c.levels[:3]],
        *[v & 0xFFFFFFFF for v in c.experience[:3]],
        spells[0], spells[1], c.mage_spells_known & 0xFFFFFFFF,
        *[_s16(v) for v in c.inventory[:27]],
        *timers,
        bytes(e & 0xFF for e in c.events[:10]), bytes(v & 0xFF for v in c.effects_remainder[:4]),
        effects,                               # spell effect bits: EOB1 0 (kept in the slot index)
        c.damage_taken & 0xFF, status)
    if pad and len(pad) == 4:                  # (our addition: the bytes ScummVM writes as 0, as loaded)
        o = L.char_pad_offset()
        rec = rec[:o] + pad + rec[o + 4:]
    return rec


def _s16(v: int) -> int:
    v &= 0xFFFF
    return v - 0x10000 if v > 0x7FFF else v


def _walls(faces) -> bytes:
    out = bytearray(4096)
    for y in range(32):
        for x in range(32):
            f = faces[y][x]
            out[(y * 32 + x) * 4:(y * 32 + x) * 4 + 4] = bytes(v & 0xFF for v in f)
    return bytes(out)


def _monster_record(m, L=None) -> bytes:
    L = L or _layout()
    head = (m.type & 0xFF, m.unit & 0xFF, m.block & 0xFFFF, m.pos & 0xFF, _s8(m.dir),
            m.anim_step & 0xFF, m.shape & 0xFF if m.shape < 2 else 0, _s8(m.mode), _s8(m.stray),
            _s8(m.attack_frame), _s8(m.spell_left), _s16(m.hp_max), _s16(m.hp),
            m.dest & 0xFFFF, m.rand_item & 0xFFFF, m.fixed_item & 0xFFFF,
            m.flags & 0xFF, m.idle & 0xFF)
    if L.monster_size == _MONSTER2.size:       # (E9: EOB2)
        return _MONSTER2.pack(*head, getattr(m, "cur_ranged_weapon", 0) & 0xFF, m.ranged_attacks & 0xFF,
                              _s8(getattr(m, "palette", 0)), getattr(m, "direction_changed", 0) & 0xFF,
                              m.steps_till_ranged & 0xFF, getattr(m, "sub", 0) & 0xFF)
    return _MONSTER.pack(*head, m.steps_till_ranged & 0xFF, m.ranged_attacks & 0xFF,
                         _s8(getattr(m, "palette", 0)))


def _walls_of_force(game, n: int, L) -> bytes:
    """(E9) A level's walls of force (EOB2: 5 x square, ticks left); written
    back exactly as loaded while they're the same (the original leaves old
    durations in empty slots)."""
    if not L.walls_of_force:
        return b""
    now = [[w[1], w[2]] for w in getattr(game, "walls_of_force", []) if w[0] == n]
    kept = getattr(game, "save_carry", {}).get("wof", {}).get(n)
    if kept is not None and kept[1] == now:
        return kept[0]
    out = b"".join(struct.pack("<HI", b & 0xFFFF, (ms + 54) // 55 if ms > 0 else 0) for b, ms in now[:L.walls_of_force])
    return out + bytes(6 * L.walls_of_force - len(out))


def _layout():
    """(E9) The current game's save layout."""
    return games.current().tables.SAVE_LAYOUT


def item_record(it) -> bytes:
    """An item as the original save file's 14-byte record."""
    return _ITEM.pack(it.name_unid & 0xFF, it.name_id & 0xFF, it.flags & 0xFF, _s8(it.icon),
                      _s8(it.type), _s8(it.pos), _s16(it.block), _s16(it.next), _s16(it.prev),
                      it.level & 0xFF, _s8(it.value))


def build_save(game, name: str = "") -> bytes:
    """The game as an original save file, in the current game's layout (EOB1
    EOBDATA.SAV; E9: EOB2 EOBDATA0-5.SAV, `name` in its 20-byte header)."""
    game._finish_doors()                       # (completeDoorOperations)
    L = _layout()
    out = bytearray(name.encode("cp437", "replace")[:L.header - 1].ljust(L.header, b"\0")) if L.header \
        else bytearray()
    party = list(game.party[:6])
    while len(party) < 6:
        from party import Character
        party.append(Character(id=len(party)))
    for c in party:
        out += _char_record(c, L)

    # Every level the party has been on, as it is now.
    walls = {n: f for n, f in game.saved_levels.items()}
    walls[game.level_number] = game.level.faces
    monsters = {n: w for n, w in game.saved_monsters.items()}
    if game.monsters is not None:
        monsters[game.level_number] = game.monsters
    temp_flags = 0
    for n in walls:
        if 1 <= n <= L.levels:
            temp_flags |= 1 << (n - 1)
    p = game.player
    flags = list(game.flags) + [0] * 18
    if L.has_sub:
        effects = (game.party_effects & 0xFFFFFFFF) if L.raw_effect_flags else 0   # (EOB2: _partyEffectFlags raw)
        out += struct.pack("<HhHHhII", game.level_number, getattr(game.level, "sub", 0), p.y * 32 + p.x, p.facing,
                           _s16(game.hand), temp_flags, effects)
        out += struct.pack("<BB", 0, getattr(game, "prevent_rest", 0) & 0xFF)
        out += struct.pack(f"<{L.num_flags}I", *[v & 0xFFFFFFFF for v in flags[:L.num_flags]])
    else:
        out += struct.pack("<HHHhHH", game.level_number, p.y * 32 + p.x, p.facing, _s16(game.hand), temp_flags, 0)
        out += struct.pack(f"<{L.num_flags}I", *[v & 0xFFFFFFFF for v in flags[:L.num_flags]])
        out += struct.pack("<I", flags[17] & 0xFFFFFFFF)

    items = game.items.items if game.items is not None else []
    if len(items) > L.items:                   # (as ScummVM warns; ours keeps the rest in the slot's extras)
        print(f"[save] {len(items)} items in play: the save file holds {L.items} - "
              f"the rest are kept in our slot's extras only")
    for i in range(L.items):
        if i < len(items):
            out += item_record(items[i])
        else:                                  # an unused record: square -1 (as ScummVM writes it)
            out += _ITEM.pack(0, 0, 0, 0, 0, 0, -1, 0, 0, 0, 0)

    stale = getattr(game, "save_carry", {}).get("levels", {})
    for n in range(1, L.levels + 1):
        if not temp_flags & (1 << (n - 1)):    # (our addition: a record the original left behind, as it was)
            out += stale.get(n, bytes(L.level_part))
            continue
        raw = _walls(walls[n])
        kept = getattr(game, "save_carry", {}).get("walls", {}).get(n)
        packed = kept[0] if kept and kept[1] == raw else lcw_compress(raw)   # (our addition: an unchanged
        if len(packed) > WALLS_PACKED:                                        # level keeps the original's bytes)
            raise ValueError(f"level {n}: the walls don't pack into {WALLS_PACKED} bytes")
        out += packed + bytes(WALLS_PACKED - len(packed))
        world = monsters.get(n)
        recs = world.monsters if world is not None else []
        for k in range(30):
            out += _monster_record(recs[k], L) if k < len(recs) else bytes(L.monster_size)
        out += _walls_of_force(game, n, L)

    out += bytes((1 if game.pref_music else 0, 1 if game.pref_sounds else 0, 1))
    types = game.items.types if game.items is not None else []
    for t in range(51, 57):
        if t < len(types):
            ty = types[t]
            out += _ITEM_TYPE.pack(ty.inv_flags & 0xFFFF, ty.hand_flags & 0xFFFF, _s8(ty.armor_class),
                                   _s8(ty.allowed_classes), _s8(ty.hands), *[_s8(v) for v in ty.dmg_small],
                                   *[_s8(v) for v in ty.dmg_large], ty.unk & 0xFF, ty.extra & 0xFFFF)
        else:
            out += bytes(_ITEM_TYPE.size)
    assert len(out) == L.size(), len(out)
    return bytes(out)


def _pack_bits(squares) -> str:
    """The automap of a level (1024 squares, 0/1) as 256 hex digits."""
    bits = bytearray(128)
    for i, v in enumerate(squares):
        if v:
            bits[i >> 3] |= 1 << (i & 7)
    return bits.hex()


def _unpack_bits(hexed: str):
    try:
        bits = bytes.fromhex(hexed)
    except (ValueError, TypeError):
        return None
    if len(bits) != 128:
        return None
    return bytearray((bits[i >> 3] >> (i & 7)) & 1 for i in range(1024))


def extras_of(game) -> dict:
    """What the original format can't hold: the spell-effect bits, the
    thrown items waiting to be walked over, the automap, the journal, the
    cleric's others and the gambits."""
    import gambits
    returning = []
    if game.items is not None:
        for item, (owner, (kind, slot)) in game.items.returning.items():
            ci = next((i for i, c in enumerate(game.party[:6]) if c is owner), None)
            if ci is not None:
                returning.append([item, ci, kind, slot])
    visited = {str(n): _pack_bits(v) for n, v in getattr(game, "visited", {}).items() if any(v)}
    over = []
    if game.items is not None and len(game.items.items) > _layout().items:
        it_all = game.items.items[_layout().items:]
        over = [[it.name_unid, it.name_id, it.flags, it.icon, it.type, it.pos, it.block, it.next, it.prev,
                 it.level, it.value] for it in it_all]
    return {"effects": [c.effect_flags for c in game.party[:6]], "party_effects": game.party_effects,
            "items_over": over,
            "returning": returning, "visited": visited,
            "solved": {str(n): sorted(v) for n, v in getattr(game, "solved", {}).items() if v},
            "said": sorted(getattr(game, "said", ())),
            "totals": [getattr(game, "total_steps", 0), getattr(game, "total_kills", 0), getattr(game, "play_ms", 0)],
            "journal": game.journal.to_json() if getattr(game, "journal", None) else {},
            "reserve": [w if isinstance(w, int) else {"rec": _char_record(w).hex(), "gambits": gambits.to_json(w),
                                                      "hp_carry": getattr(w, "hp_carry", 0),
                                                      "portrait_alt": getattr(w, "portrait_alt", ""),
                                                      "portrait_pool": _pool_face(w),
                                                      "identify": _identify_slots(w)}
                        for w in getattr(game, "reserve", [])],
            "reflect": [[getattr(c, "reflect_ms", 0), getattr(c, "reflect_cd_ms", 0)] for c in game.party[:6]],
            "gambits": [gambits.to_json(c) for c in game.party[:6]],
            "hp_carry": [getattr(c, "hp_carry", 0) for c in game.party[:6]],
            "portrait_alt": [getattr(c, "portrait_alt", "") for c in game.party[:6]],
            "portrait_pool": [_pool_face(c) for c in game.party[:6]],
            "identify": [_identify_slots(c) for c in game.party[:6]],
            "item_names": {str(k): list(v) for k, v in getattr(game.items, "own_names", {}).items()}
            if game.items is not None else {}}


# --- Reading ---------------------------------------------------------------------------

def _drop_lost_items(game) -> None:
    """Carried items that aren't in the table (older saves of ours could lose
    items numbered 500 and up) are taken out, so nothing trips over them."""
    from items import FREE
    items = game.items.items

    def lost(i):
        return i and (not 0 < i < len(items) or items[i].block == FREE)
    for c in game.party:
        for slot, i in enumerate(c.inventory):
            if slot != 16 and lost(i):        # (the quiver holds a ring of items, not one)
                print(f"[saveload] {c.name}: item {i} in slot {slot} is lost; removed")
                c.inventory[slot] = 0
        if lost(c.inventory[16]) and not 0 < c.inventory[16] < len(items):
            c.inventory[16] = 0
    if lost(game.hand):
        game.hand = 0

def load_save(data_dir, data: bytes, extras: dict | None = None, load_graphics: bool = False):
    """A Game from an original EOB1 save (and our extras, if any)."""
    import monsters as M
    from game import Game, Player, load_level
    from items import Item, ItemType
    from party import parse_save
    L = _layout()
    sv = parse_save(data, L)
    timers = [(list(c.timers), list(c.events)) for c in sv.characters]
    if not L.raw_effect_flags:
        for c in sv.characters:
            c.effect_flags = 0                 # (EOB1: the original's bits mean something else)
    level = load_level(data_dir, sv.level, sv.sub)
    if sv.level in sv.level_walls:
        level.faces = [list(row) for row in sv.level_walls[sv.level]]
    game = Game(level, Player(sv.block % 32, sv.block // 32, sv.facing & 3), data_dir=data_dir,
                load_graphics=load_graphics, party=sv.characters)
    game.saved_levels = {n: [list(r) for r in f] for n, f in sv.level_walls.items() if n != sv.level}
    game.flags = list(sv.script_flags)
    game.party_effects = sv.party_effects if L.raw_effect_flags else 0   # (E9: EOB2's bits mean what ours do)
    game.prevent_rest = sv.prevent_rest        # (E9: EOB2 keeps the script's "prevent rest" in the file)
    game.save_carry = {"walls": {n: (p, _walls(sv.level_walls[n])) for n, p in sv.walls_packed.items()
                                 if n in sv.level_walls},
                       "levels": dict(sv.level_raw),
                       "wof": {n: (raw, [[b, t * 55] for b, t in struct.iter_unpack("<HI", raw) if b])
                               for n, raw in sv.walls_of_force.items()}}
    game.walls_of_force = [[n, block, ticks * 55]          # (E9: EOB2's walls of force, as they were)
                           for n, raw in sorted(sv.walls_of_force.items())
                           for block, ticks in struct.iter_unpack("<HI", raw) if block]
    import rules
    hand_events = {e for evts in rules.HAND_REST_EVENTS for e in evts}
    for c, (t, e) in zip(game.party, timers):  # the timers carry on where they were ...
        c.timers, c.events = t, e
        for i in range(len(c.timers)):         # ... but the hands start ready (Game): not their rests
            if c.timers[i] and c.events[i] in hand_events:   # (a running one; spent slots as they were)
                c.timers[i] = c.events[i] = 0
        rules.free_stuck_rests(c)
    if sv.settings:
        game.pref_music, game.pref_sounds = bool(sv.settings[0]), bool(sv.settings[1])
    if game.items is not None:
        game.items.items = [Item(*t) for t in sv.items]
        from items import FREE
        for it in game.items.items[1:]:        # (all zeros: padding from our older saves - unused)
            if not any((it.name_unid, it.name_id, it.flags, it.icon, it.type, it.pos, it.block, it.next,
                        it.prev, it.level, it.value)):
                it.block = FREE
        for k, raw in enumerate(sv.item_types):
            v = _ITEM_TYPE.unpack(raw)
            if 51 + k < len(game.items.types):
                game.items.types[51 + k] = ItemType(v[0], v[1], v[2], v[3], v[4], v[5:8], v[8:11], v[11], v[12])
        game.items.enter_level(sv.level)
        game.hand = sv.hand if 0 < sv.hand < len(game.items.items) else 0
        _drop_lost_items(game)
    # Monsters as the save left them, on every level visited.
    game.saved_monsters = {}
    for n, records in sv.level_monsters.items():
        world = M.MonsterWorld([M.monster_from_save(r) for r in records])
        game.saved_monsters[n] = world
    if sv.level in game.saved_monsters:
        game._attach_monsters(game.level)
    if extras:
        for c, f in zip(game.party, extras.get("effects", [])):
            c.effect_flags = f
        game.party_effects = extras.get("party_effects", 0)
        game.said = set(extras.get("said", []))
        game.total_steps, game.total_kills, game.play_ms = (list(extras.get("totals", [])) + [0, 0, 0])[:3]
        import journal as J
        game.journal = J.Journal.from_json(extras.get("journal"))
        import gambits
        from party import _parse_character, char_struct
        _PCHAR = char_struct(_layout())          # (E9: the game's own record - EOB2's is longer)
        game.reserve = []
        for w in extras.get("reserve", []):
            if isinstance(w, int):
                game.reserve.append(w)
            else:
                try:
                    rec = w.get("rec", "") if isinstance(w, dict) else w
                    c = _parse_character(_PCHAR.unpack(bytes.fromhex(rec)), _layout())
                    c.flags |= 1
                    if isinstance(w, dict):
                        gambits.from_json(c, w.get("gambits"))
                        c.hp_carry = int(w.get("hp_carry", 0))
                        c.portrait_alt = str(w.get("portrait_alt", "") or "")
                        _restore_face(c, w.get("portrait_pool"))
                        _restore_identify(c, w.get("identify"))
                    game.reserve.append(c)
                except (ValueError, TypeError, AttributeError, struct.error):
                    pass
        if game.items is not None:              # (E9: the items past the file's count)
            for t in extras.get("items_over", []):
                game.items.items.append(Item(*t))
        for c, data in zip(game.party, extras.get("gambits", [])):
            gambits.from_json(c, data)
        for c, (left, wait) in zip(game.party, extras.get("reflect", [])):
            c.reflect_ms, c.reflect_cd_ms = int(left), int(wait)
        for c, carry in zip(game.party, extras.get("hp_carry", [])):
            c.hp_carry = int(carry)
        for c, alt in zip(game.party, extras.get("portrait_alt", [])):
            c.portrait_alt = str(alt or "")
        for c, face in zip(game.party, extras.get("portrait_pool", [])):
            _restore_face(c, face)
        for c, slots in zip(game.party, extras.get("identify", [])):
            _restore_identify(c, slots)
        if game.items is not None:                 # (our addition) items' own names (a transfer's)
            for k, v in (extras.get("item_names") or {}).items():
                if isinstance(v, list) and len(v) == 2:
                    game.items.own_names[int(k)] = (v[0], v[1])
        for n, blocks in (extras.get("solved") or {}).items():
            game.solved[int(n)] = {int(b) for b in blocks}
        visited = extras.get("visited")
        if visited:
            for n, hexed in visited.items():
                v = _unpack_bits(hexed)
                if v is not None:
                    game.visited[int(n)] = v
            game.mark_visited()
        if game.items is not None:
            game.items.returning = {}
            for item, ci, kind, slot in extras.get("returning", []):
                if 0 <= ci < len(game.party) and 0 < item < len(game.items.items):
                    game.items.returning[item] = (game.party[ci], (kind, slot))
    if game.items is not None:
        import inventory
        for ci, c in enumerate(game.party):
            if c.present:
                inventory.recalc_armor_class(game, ci)
    return game


# --- Slots -----------------------------------------------------------------------------

def _index_path() -> Path:
    return SAVE_DIR / "slots.json"


def _read_index() -> dict:
    try:
        return json.loads(_index_path().read_text())
    except (OSError, ValueError):
        return {}


def _write_index(index: dict) -> None:
    SAVE_DIR.mkdir(parents=True, exist_ok=True)
    _index_path().write_text(json.dumps(index, indent=1))


QUICK_SLOT = NUM_SLOTS          # the quick save (F5 / F8): a slot of its own
QUICK_NAME = "Quick Save"


AUTO_SLOT = NUM_SLOTS + 1       # (our addition) the autosave: made on arriving at another level
AUTO_NAME = "Autosave"


def slot_file(slot: int) -> Path:
    if slot == QUICK_SLOT:
        return SAVE_DIR / "QUICK.SAV"
    if slot == AUTO_SLOT:
        return SAVE_DIR / "AUTO.SAV"
    return SAVE_DIR / f"SLOT{slot + 1}.SAV"


def quick_save(game) -> bool:
    """F5: save to the quick save slot."""
    from camp import sort_spell_list
    for c in game.party:
        sort_spell_list(c)
    return save_slot(game, QUICK_SLOT, QUICK_NAME)


def auto_save(game) -> bool:
    """(our addition) Save to the autosave slot (on arriving at another level)."""
    return save_slot(game, AUTO_SLOT, f"{AUTO_NAME} (level {game.level_number})")


def has_auto_save() -> bool:
    return slot_file(AUTO_SLOT).exists() and str(AUTO_SLOT) in _read_index()


def has_quick_save() -> bool:
    return slot_file(QUICK_SLOT).exists() and str(QUICK_SLOT) in _read_index()


def use_game(game_id: str) -> None:
    """(trilogy build) Saves go in the current game's own folder (games.select calls this)."""
    global SAVE_DIR
    SAVE_DIR = paths.game_save_dir(game_id)


games.on_select.append(use_game)

LEGACY_SAVES = tuple(f"SLOT{i}.SAV" for i in range(1, NUM_SLOTS + 1)) + (
    "QUICK.SAV", "AUTO.SAV", "slots.json", FINAL_NAME)


def migrate_legacy_saves(root: Path, log=print) -> list[str]:
    """(trilogy build) An older version kept EOB1's saves in saves/ itself:
    move them into saves/eob1, once. A file whose new place is taken stays
    where it is (logged), so nothing is ever overwritten. Returns the names moved."""
    root = Path(root)
    moved = []
    for name in LEGACY_SAVES:
        old = root / name
        if not old.is_file():
            continue
        new = root / "eob1" / name
        if new.exists():
            log(f"[saves] kept {name}: eob1/{name} already exists")
            continue
        new.parent.mkdir(parents=True, exist_ok=True)
        old.replace(new)
        log(f"[saves] moved {name} to eob1/{name}")
        moved.append(name)
    return moved


def latest_original(data_dir) -> bytes | None:
    """(trilogy build, E12) "Continue the original save": of the game's own save files in its
    folder (EOB1's EOBDATA.SAV; EOB2's EOBDATA0-5.SAV) those of the right size, the one changed
    last - the one the player last saved in the original. None if there is none."""
    from pathlib import Path
    if not data_dir:
        return None
    folder = Path(data_dir)
    if not folder.is_dir():
        return None
    wanted = {n.upper() for n in games.current().tables.ORIGINAL_SAVE_NAMES}
    best = None
    for f in folder.iterdir():
        if f.name.upper() not in wanted or not f.is_file():
            continue
        try:
            st = f.stat()
        except OSError:
            continue
        if st.st_size == games.current().save_size and (best is None or st.st_mtime > best[0]):
            best = (st.st_mtime, f)
    return best[1].read_bytes() if best else None


def import_original(data_dir) -> None:
    """The first time: the regular game's saves in its folder become our slots
    (importOriginalSaveFile) - EOB1's EOBDATA.SAV as slot 1; (E9) EOB2's
    EOBDATA0-5.SAV in turn, each named from its own header."""
    if not data_dir or SAVE_DIR.exists():
        return
    from assets import read_game_file
    index = {}
    for name in games.current().tables.ORIGINAL_SAVE_NAMES:
        data = read_game_file(data_dir, name)
        if data is None or len(data) != games.current().save_size:
            continue
        slot = len(index)
        if slot >= NUM_SLOTS:
            break
        SAVE_DIR.mkdir(parents=True, exist_ok=True)
        slot_file(slot).write_bytes(data)
        own = None                             # (the name from the header alone: a damaged file still comes in)
        if _layout().header:
            own = bytes(data[:_layout().header]).split(b"\0")[0].decode("cp437", "replace").strip() or None
        index[str(slot)] = {"name": own or IMPORTED_NAME}
    if index:
        _write_index(index)


_OLD_DEFAULT = re.compile(r"(?:Level |Lv)(\d+) \d{1,2} \w{3} \d\d:\d\d")


def shown_name(name: str, sub: int | None) -> str:
    """(our addition) A save's name as listed: one still under the old default
    ("Level 4 8 Nov 11:12") shows its place's name, in a game that has them."""
    m = _OLD_DEFAULT.fullmatch(name)
    if not m or not games.current().places:
        return name
    return games.short_place_name(int(m.group(1)), sub or 0, 19)          # (19: menus.NAME_MAX)


def _listed(slot: int, name: str) -> str:
    """shown_name() for a slot (level 3's two places are told apart by its file)."""
    m = _OLD_DEFAULT.fullmatch(name)
    sub = 0
    if m and m.group(1) == "3" and games.current().places:
        try:
            from party import parse_save
            sub = parse_save(slot_file(slot).read_bytes(), _layout()).sub
        except (OSError, ValueError, IndexError, struct.error):
            pass
    return shown_name(name, sub)


def slot_names() -> list[str | None]:
    """Each slot's name (None = empty)."""
    index = _read_index()
    names = []
    for s in range(NUM_SLOTS):
        entry = index.get(str(s))
        names.append(_listed(s, entry["name"]) if entry and slot_file(s).exists() else None)
    return names


def save_slot(game, slot: int, name: str) -> bool:
    try:
        data = build_save(game, name)
        SAVE_DIR.mkdir(parents=True, exist_ok=True)
        slot_file(slot).write_bytes(data)
        index = _read_index()
        index[str(slot)] = {"name": name, "extras": extras_of(game), "time": time.time()}
        _write_index(index)
        return True
    except (OSError, ValueError) as exc:
        print(f"[save] failed: {exc}")
        return False



def final_save(game):
    """The game won (seq_playFinale's "final save for party transfer"): the
    party saved in the original's own file, EOBDATA.SAV, in the saves
    folder - copy it into Eye of the Beholder 2's folder (or import it in
    ScummVM) to carry the party on. An item in hand is put in a pack first.
    Returns the file's path, or None."""
    if game.hand > 0:                          # (the transfer keeps only what's carried)
        for c in game.party[:6]:
            if not c.present:
                continue
            free = next((i for i in range(2, 16) if not c.inventory[i]), None)
            if free is not None:
                c.inventory[free], game.hand = game.hand, 0
                break
    from camp import sort_spell_list
    for c in game.party:
        sort_spell_list(c)
    try:
        data = build_save(game, FINAL_HEADER)
        SAVE_DIR.mkdir(parents=True, exist_ok=True)
        path = SAVE_DIR / FINAL_NAME
        path.write_bytes(data)
        return path
    except (OSError, ValueError) as exc:
        print(f"[save] final save failed: {exc}")
        return None


def latest_slot() -> tuple[int, str] | None:
    """The most recently saved slot and its name (for "continue")."""
    index = _read_index()
    best = None
    for s in range(NUM_SLOTS + 2):             # (the quick save and the autosave too)
        entry = index.get(str(s))
        f = slot_file(s)
        if not entry or not f.exists():
            continue
        when = entry.get("time")
        if when is None:
            try:
                when = f.stat().st_mtime
            except OSError:
                continue
        if best is None or when > best[0]:
            best = (when, s, entry.get("name", ""))
    return (best[1], _listed(best[1], best[2])) if best else None


def load_slot(data_dir, slot: int, load_graphics: bool = False):
    """The game in a slot, or None if it can't be loaded."""
    try:
        data = slot_file(slot).read_bytes()
        if len(data) != games.current().save_size:
            return None
        entry = _read_index().get(str(slot), {})
        return load_save(data_dir, data, entry.get("extras"), load_graphics)
    except (OSError, ValueError, struct.error) as exc:
        print(f"[load] failed: {exc}")
        return None
