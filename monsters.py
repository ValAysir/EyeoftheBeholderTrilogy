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
monsters.py - Monster types, the monsters on a level, and their sprites.

EOB1 has 22 monster types (kobold, leech, zombie ... the beholder Xanathar),
with their statistics built into the original program (MONSTER_PROPERTIES in
games/eob1/tables.py). Each level has room for 30 monsters. LEVELn.INF lists the
ones a level starts with; a save file holds them as the party left them.

Like items, a monster stands in one quarter of a square (pos 0-3: NW, NE,
SW, SE) or, alone and big, in the middle (pos 4). A square holds up to four.

Sprites: a level uses at most two monster sprite sheets (KOBOLD.CPS ...;
"SPIDER" falls back to SPIDER1.CPS), six frames each:
    1 front   2 side   3 side (other step)   4 back   5-6 attacking
Frames are mirrored for the other side. Farther away the original shrinks a
sprite to 2/3 for each square of distance (dropping every third row and
column) and shades it towards grey (one pass of a colour table per step).
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field

from games import T
from assets import Shape, cut_shape, encode_16_colours, read_game_file

NUM_MONSTERS = 30
POS_MIDDLE = 4


# (our change, 15 Dec) A monster's movement sound is heard only from this many squares away
# (the original: up to 15, so a level's will-o'-wisps hummed from anywhere, ~5 times a second).
MONSTER_STEP_RANGE = 4

# --- Monster types ------------------------------------------------------------------

@dataclass
class MonsterType:
    armor_class: int
    hit_chance: int          # to-hit bonus ("THAC0" style modifier)
    level: int               # hit dice (d8 each); -1 = 1d4 hit points
    attacks: int             # attacks per round
    damage: list             # up to three (dice, sides, bonus) attacks
    caps_flags: int          # 2: own frame table, 4: half damage from normal
                             # weapons, 8: attacks after moving, 0x40: ranged attack...
    type_flags: int
    experience: int
    size: int                # 0 small (four to a square), 1 medium (two), 2 big (one)
    sound_attack: int
    sound_move: int
    ranged_attacks: int      # how many ranged attacks it has (255 = unlimited)
    turn_undead_resist: int
    damage_modifier_evade: int
    # (trilogy build) EOB2: decoration sprites (.DCR rows, 0 = none, 1-based) and
    # hit points as dice (times, pips, base) instead of level d8.
    decorations: tuple = (0, 0, 0)
    hp_dice: tuple | None = None
    # (trilogy build, E4) EOB2: what it can't be hurt by (calcMonsterDamage, characterAttackHitTest) and
    # its ranged attacks: how it picks one (1 in turn, 2 at random) and the list (<0 an item template,
    # 0-19 a spell, 20 the mind blast). EOB1's types have none.
    immunity_flags: int = 0
    remote_weapon_change_mode: int = 0
    remote_weapons: tuple = ()


def monster_type_from_props(p) -> MonsterType:
    """An EOB2 monster type (games.eob2.levels.MonsterProps, loadMonsterProperties)
    as a MonsterType (trilogy build; what the view needs - behaviour is step E4's)."""
    return MonsterType(
        armor_class=p.armor_class, hit_chance=p.hit_chance, level=p.level, attacks=p.attacks_per_round,
        damage=list(p.dmg_dc), caps_flags=p.caps_flags, type_flags=p.type_flags, experience=p.experience,
        size=p.u30, sound_attack=p.sound1, sound_move=p.sound2, ranged_attacks=p.num_remote_attacks,
        turn_undead_resist=p.tu_resist, damage_modifier_evade=p.dmg_modifier_evade,
        decorations=tuple(p.decorations), hp_dice=(p.hp_dc_times, p.hp_dc_pips, p.hp_dc_base),
        immunity_flags=p.immunity_flags, remote_weapon_change_mode=p.remote_weapon_change_mode,
        remote_weapons=tuple(p.remote_weapons))


def _monster_types() -> list[MonsterType]:
    data = bytes(T.MONSTER_PROPERTIES)
    out = []
    for i in range(0, len(data), 27):
        p = data[i:i + 27]
        s8 = lambda v: v - 256 if v > 127 else v
        dmg = [(p[4 + 3 * k], p[5 + 3 * k], s8(p[6 + 3 * k])) for k in range(3)]
        type_flags, exp = struct.unpack_from("<IH", p, 15)
        out.append(MonsterType(
            armor_class=s8(p[0]), hit_chance=s8(p[1]), level=s8(p[2]), attacks=p[3],
            damage=dmg, caps_flags=p[14], type_flags=type_flags, experience=exp,
            size=p[21], sound_attack=s8(p[22]), sound_move=s8(p[23]),
            ranged_attacks=p[24], turn_undead_resist=s8(p[25]), damage_modifier_evade=p[26]))
    return out


_TYPES_BY_GAME: dict = {}


def monster_types() -> list[MonsterType]:
    """The current game's monster types, read from its tables when first asked for
    (trilogy build: not at import, which would keep the first game's)."""
    import games
    gid = games.current().id
    if gid not in _TYPES_BY_GAME:
        _TYPES_BY_GAME[gid] = _monster_types() if hasattr(T, "MONSTER_PROPERTIES") else []
    return _TYPES_BY_GAME[gid]


# --- Monsters in play ------------------------------------------------------------------

@dataclass
class Monster:
    """One of the 30 monster places of a level (the original's
    EoBMonsterInPlay). An empty place has block 0."""
    type: int = 0
    unit: int = 0            # which of the 4 monster timers moves it
    block: int = 0
    pos: int = 0             # quarter of the square, 4 = middle
    dir: int = 0             # facing N/E/S/W
    anim_step: int = 0       # walking: alternates 0/1
    shape: int = 0           # which of the level's two sprite sheets (0/1)
    mode: int = 0            # behaviour (see the movement code)
    stray: int = 0
    attack_frame: int = 0    # <0 while showing an attack
    spell_left: int = 0
    hp_max: int = 0
    hp: int = 0
    dest: int = 0            # where it's heading
    rand_item: int = 0       # item it may drop (template number)
    fixed_item: int = 0      # item it always drops
    flags: int = 0           # 1 hit by the party, 2 flash, 4 attack toggle, 8 afraid,
                             # 0x20 held, 0x40 placed by the level
    idle: int = 0            # small random offset (x in high nibble, y in low)
    steps_till_ranged: int = 5
    ranged_attacks: int = 0
    dir_changed: int = 0
    palette: int = 0         # (trilogy build) EOB2: 0 own colours, 1-2 the sheet's other colourings
    sub: int = 0             # (trilogy build) EOB2: the sub-level it belongs to (countSpecificMonsters)
    cur_ranged_weapon: int = 0  # (trilogy build) EOB2: the next of its remote weapons, taken in turn (curRemoteWeapon)
    acid_turns: int = 0      # (our addition) Melf's acid arrow: turns it still burns, and whose it was
    acid_by: int = -1
    level_kind: MonsterType | None = field(default=None, compare=False, repr=False)  # EOB2: the level's type

    @property
    def alive(self) -> bool:
        return self.block != 0 and self.hp > 0

    @property
    def kind(self) -> MonsterType:
        return self.level_kind if self.level_kind is not None else monster_types()[self.type]


_SAVE_RECORD = struct.Struct("<BBHBbBBbbbbhhHHHBBBBbx")     # 28 bytes
_SAVE_RECORD2 = struct.Struct("<BBHBbBBbbbbhhHHHBBBBbBBB")  # 30 bytes (E9: EOB2 - curRemoteWeapon in byte 22;
                                                            # directionChanged, stepsTillRemoteAttack, sub at the end)


def monster_from_save(raw: bytes) -> Monster:
    if len(raw) == _SAVE_RECORD2.size:          # (E9: EOB2's record)
        (typ, unit, block, pos, d, step, shp, mode, stray, att, spell, hp_max, hp, dest,
         rnd, fixed, flags, idle, weapon, ranged, pal, changed, steps, sub) = _SAVE_RECORD2.unpack(raw)
        m = Monster(typ, unit, block, pos, d, step, shp, mode, stray, att, spell, hp_max, hp,
                    dest, rnd, fixed, flags, idle, steps, ranged)
        m.cur_ranged_weapon, m.sub, m.palette = weapon, sub, pal
        m.direction_changed = changed           # (not used in play; written back as it was)
        return m
    (typ, unit, block, pos, d, step, shp, mode, stray, att, spell, hp_max, hp, dest,
     rnd, fixed, flags, idle, steps, ranged, _pal) = _SAVE_RECORD.unpack(raw)
    return Monster(typ, unit, block, pos, d, step, shp, mode, stray, att, spell, hp_max, hp,
                   dest, rnd, fixed, flags, idle, steps, ranged)


def roll_hit_points(rng, kind: MonsterType) -> int:
    import rules
    if kind.hp_dice is not None:              # (EOB2: initMonster rolls its dice)
        times, pips, base = kind.hp_dice
        return rules.roll_dice(rng, times, pips, base)
    return rules.roll_dice(rng, 1, 4) if kind.level == -1 else rules.roll_dice(rng, kind.level, 8)


@dataclass
class MonsterWorld:
    """The monsters of the current level, and how often each group moves."""
    monsters: list[Monster] = field(default_factory=lambda: [Monster() for _ in range(NUM_MONSTERS)])
    # Ticks between moves for units 0-3 (the level's two timer pairs).
    unit_ticks: list[int] = field(default_factory=lambda: [20, 20, 20, 20])
    changes: int = 0         # bumped whenever something visible changes

    def at(self, block: int) -> list[Monster]:
        return [m for m in self.monsters if m.block == block and block]

    def count(self, block: int) -> int:
        """How many monsters stand in a square (the original's block flags & 7)."""
        return sum(1 for m in self.monsters if m.block == block and block)

    def snapshot(self) -> list[Monster]:
        from copy import copy
        return [copy(m) for m in self.monsters]


def _first_ranged_steps(rng) -> int:
    """initMonster's stepsTillRemoteAttack: GI_EOB2 ? rollDice(1, 3) : 5 (rules.monsters_v2)."""
    import games
    import rules
    return rules.roll_dice(rng, 1, 3) if games.current().rules.monsters_v2 else 5


def parse_level_monsters(info, rng) -> MonsterWorld:
    """The monsters a level starts with (loadActiveMonsterData / initMonster)."""
    world = MonsterWorld()
    for pair, ticks in info.monster_timers:
        if 0 <= pair < 2:
            world.unit_ticks[pair * 2] = world.unit_ticks[pair * 2 + 1] = ticks
    data = info.monster_table
    for i in range(NUM_MONSTERS):
        e = data[i * 14:(i + 1) * 14]
        if len(e) < 14 or e[0] == 0xFF:
            continue
        index, unit, block, pos, d, typ, shp, mode, spell, rnd, fixed = struct.unpack("<BBHBbBBBBHH", e)
        if not block or index >= NUM_MONSTERS:
            continue
        level_kind = None
        if info.monster_props:                 # (trilogy build) EOB2: the level's own types
            if typ not in info.monster_props:  # (a type the sub-level doesn't define: not made)
                continue
            kind = level_kind = monster_type_from_props(info.monster_props[typ])
        else:
            types = monster_types()
            if typ >= len(types):
                continue
            kind = types[typ]
        steps = _first_ranged_steps(rng)          # (initMonster: before the hit points)
        hp = roll_hit_points(rng, kind)
        world.monsters[index] = Monster(
            type=typ, unit=unit * 2 + (index & 1), block=block, pos=pos, dir=d & 3, shape=shp,
            mode=mode, spell_left=spell, hp_max=hp, hp=hp, rand_item=rnd, fixed_item=fixed,
            flags=0x40, steps_till_ranged=steps, ranged_attacks=kind.ranged_attacks,
            palette=index % 3 if level_kind else 0, level_kind=level_kind,
            sub=getattr(info, "sub", 0) if level_kind else 0)
    return world


def add_extra_monsters(world: MonsterWorld, extra, rng) -> None:
    """(our addition) Monsters of ours on a level as it starts (the game's EXTRA_MONSTERS), in its free places."""
    kind = monster_types()[extra["type"]]
    free = [i for i, m in enumerate(world.monsters) if not m.block and m.hp <= 0][::-1]
    for (block, pos, direction), i in zip(extra["at"], free):
        hp = roll_hit_points(rng, kind)
        world.monsters[i] = Monster(type=extra["type"], unit=i & 1, block=block, pos=pos, dir=direction, mode=MODE_GUARD,
                                    hp_max=hp, hp=hp, rand_item=extra["rand_item"], flags=0x40,
                                    steps_till_ranged=_first_ranged_steps(rng), ranged_attacks=kind.ranged_attacks)


# --- Sprites --------------------------------------------------------------------------

def scale_step(shape: Shape) -> Shape:
    """Shrink a sprite to 2/3 the way the original does (scaleShapeStep):
    rows: keep two, drop one; columns likewise, in groups of three pixels
    pairs; the result is padded to whole 8-pixel columns."""
    w, h, px = shape.width, shape.height, shape.pixels
    out_h = ((h + 1) * 2) // 3
    groups, rem = divmod(w // 2, 3)            # source bytes (2 pixels) per row
    out_w8 = (w // 8 * 2) // 3 + (1 if (w // 8 * 2) % 3 else 0)
    out_w = out_w8 * 8
    rows = []
    r = 0
    while len(rows) < out_h and r < h:
        if r % 3 != 2:
            line = px[r * w:(r + 1) * w]
            o = bytearray()
            for g in range(groups):
                six = line[g * 6:g * 6 + 6]
                o += bytes((six[0], six[1], six[3], six[4]))
            tail = line[groups * 6:]
            if rem == 1:
                o += bytes((tail[0], tail[1], 0, 0))
            elif rem == 2:
                o += bytes((tail[0], tail[2], 0, 0, 0, 0, 0, 0))
            o = o[:out_w] + bytes(max(0, out_w - len(o)))
            rows.append(bytes(o))
        r += 1
    while len(rows) < out_h:
        rows.append(bytes(out_w))
    return Shape(out_w, out_h, b"".join(rows), real_w=min(out_w, (shape.real_w or w) * 2 / 3))


def grey_fade_table(palette6: bytes, root: int = 12, weight: int = 85) -> bytes:
    """The colour table that shades distant monsters (createColorFadeTable
    with the original's integer arithmetic): every colour moved part of
    the way towards colour 12, then matched to the nearest palette entry."""
    r, g, b = palette6[root * 3:root * 3 + 3]
    weight >>= 1
    table = bytearray(256)
    pal = [tuple(palette6[i * 3:i * 3 + 3]) for i in range(256)]
    for i in range(1, 256):
        target = []
        for comp, base in zip(pal[i], (r, g, b)):
            tmp = (((comp - base) * weight) & 0xFFFF) << 1 & 0xFFFF
            target.append((comp - ((tmp >> 8) & 0xFF)) & 0xFF)
        tr, tg, tb = target
        best, col = 0xFFFF, root
        for ii in range(1, 256):
            pr, pg, pb = pal[ii]
            t = (pr - tr) ** 2 + (pg - tg) ** 2 + (pb - tb) ** 2
            if t <= best and (ii == root or ii != i):
                best, col = t & 0xFFFF, ii
        table[i] = col
    return bytes(table)


@dataclass
class MonsterGraphics:
    shapes: list            # 36: two sheets x 18 places (6 used)
    fade: bytes             # one shading step
    _cache: dict = field(default_factory=dict)
    # (trilogy build) EOB2: per sprite its 16 colours in encodeShape's order;
    # the other colourings (generateMonsterPalettes: 24 = 12 frames x 2, each 16
    # colours for those places); the decoration sprites ((shape, x, y) or None,
    # by (row - 1) * 6 + frame + sheet * 18; loadMonsterDecoration).
    colours: list = field(default_factory=lambda: [None] * 36)
    palettes: list = field(default_factory=lambda: [None] * 24)
    decorations: list = field(default_factory=lambda: [None] * 36)

    def sprite(self, index: int, steps: int, palette: int = -1) -> Shape | None:
        """Frame `index` in colouring `palette` (-1 its own), shrunk `steps` times
        and shaded as much (scaleShape; drawMonsterShape's overlay first)."""
        key = (index, steps, palette)
        if key not in self._cache:
            shp = self.shapes[index] if 0 <= index < len(self.shapes) else None
            if shp is not None:
                base_key = shp.key
                if palette >= 0 and self.palettes[palette] is not None and self.colours[index]:
                    remap = dict(zip(self.colours[index], self.palettes[palette]))
                    shp = Shape(shp.width, shp.height, bytes(remap.get(p, p) if p else 0 for p in shp.pixels),
                                key=base_key)
                shp = self._shrink(shp, steps)
            self._cache[key] = shp
        return self._cache[key]

    def _shrink(self, shp: Shape, steps: int) -> Shape:
        base_key = shp.key
        for _ in range(steps):
            shp = scale_step(shp)
        if steps:
            px = bytearray(shp.pixels)
            for i, p in enumerate(px):
                if p:
                    for _ in range(steps):
                        p = self.fade[p]
                    px[i] = p
            shp = Shape(shp.width, shp.height, bytes(px), key=base_key, fx=("shade", steps),
                        real_w=shp.real_w)
        return shp

    def decoration(self, index: int, steps: int):
        """Decoration sprite `index`, shrunk and shaded `steps` times, with its
        offset: (shape, x, y), or None."""
        key = ("dcr", index, steps)
        if key not in self._cache:
            d = self.decorations[index] if 0 <= index < len(self.decorations) else None
            self._cache[key] = None if d is None else (self._shrink(d[0], steps), d[1], d[2])
        return self._cache[key]


def sprite_colours(shape: Shape) -> list[int]:
    """A sprite's colours in the order encodeShape gives them places (the first 16)."""
    order = []
    for p in shape.pixels:
        if p not in order:
            order.append(p)
            if len(order) == 16:
                break
    return order


def monster_palettes(page: bytes, colours: list, sheet: int, out: list) -> None:
    """generateMonsterPalettes: the sheet holds, for each of its 6 sprites, three
    columns of 16 colours at x 302 + 3 * i, y 184: its own colours, then two other
    colourings. Fills out[((i + 6 * sheet) << 1) + (0 or 1)] with 16 colours."""
    for i in range(6):
        own = list(colours[sheet * 18 + i] or [])
        own += [0xFF] * (16 - len(own))
        colx = 302 + 3 * i
        place = []
        for ii in range(16):
            col = page[(184 + ii) * 320 + colx]
            place.append(own.index(col) if col in own else 0)
        for ii in (1, 2):
            tmp = list(own)
            for iii in range(16):
                if place[iii]:
                    tmp[place[iii]] = page[(184 + iii) * 320 + colx + ii]
            out[((i + 6 * sheet) << 1) + (ii - 1)] = tmp


def parse_dcr(data: bytes, page: bytes) -> list:
    """A monster sheet's .DCR (loadMonsterDecoration): u16 rows, each 6 entries of
    (x8, y, w8, h, x, y) as bytes, the last two signed. An entry with no width or
    height is None. Returns rows * 6 entries of (shape, x, y) or None."""
    (rows,) = struct.unpack_from("<H", data, 0)
    out = []
    for k in range(rows * 6):
        dc = data[2 + k * 6:2 + k * 6 + 6]
        if len(dc) < 6 or not dc[2] or not dc[3]:
            out.append(None)
            continue
        s8 = lambda v: v - 256 if v > 127 else v
        out.append((encode_16_colours(cut_shape(page, dc[0], dc[1], dc[2], dc[3])), s8(dc[4]), s8(dc[5])))
    return out


def load_sheet(data_dir, name: str):
    from formats import decode_image
    data = read_game_file(data_dir, f"{name}.CPS") or read_game_file(data_dir, f"{name}1.CPS")
    return decode_image(data) if data else None


def load_monster_graphics(data_dir, info) -> MonsterGraphics:
    count = 18 * max(2, len(info.monster_sets))      # (a third sheet: EXTRA_MONSTERS)
    shapes = [None] * count
    gfx = MonsterGraphics(shapes, b"", colours=[None] * count)
    for i, entry in enumerate(info.monster_sets):
        if entry is None:
            continue
        layout, name = entry
        page = load_sheet(data_dir, name)
        if page is None:
            continue
        for k in range(6):
            x, y, w, h = T.MONSTER_SHAPE_DEFS[(layout * 18 + k) * 4:(layout * 18 + k) * 4 + 4]
            shapes[i * 18 + k] = encode_16_colours(cut_shape(page, x, y, w, h))
            shapes[i * 18 + k].key = f"monsters/{name}/frame{k + 1}"
            gfx.colours[i * 18 + k] = sprite_colours(shapes[i * 18 + k])
        if info.monster_props:                 # (trilogy build) EOB2's colourings and decorations
            monster_palettes(page, gfx.colours, i, gfx.palettes)
            dcr = read_game_file(data_dir, f"{name}.DCR") if info.monster_decorations[i] else None
            if dcr:
                for k, d in enumerate(parse_dcr(dcr, page)):
                    if i * 18 + k < len(gfx.decorations) and d is not None:
                        d[0].key = f"monsters/{name}/decoration{k:02d}"
                        gfx.decorations[i * 18 + k] = d
    pal_name = getattr(info, "palette_file", "") or info.gfx_name
    pal = read_game_file(data_dir, f"{pal_name}.PAL") or bytes(768)
    gfx.fade = grey_fade_table(bytes(v & 0x3F for v in pal[:768]))
    return gfx


# --- Drawing -------------------------------------------------------------------------

_DIST_STEPS = (2, 1, 0, 4)          # view distance band -> shrink steps
_Y_ADD = (20, 12, 4, 4, 2, 0, 0)    # lowering of some front views (size-1 monsters)


def monster_frame(m: Monster, facing: int, steps: int) -> int:
    """Which frame (1-6, negative = mirrored) shows a monster as the party
    sees it."""
    i = (m.anim_step << 4) + (facing << 2) + m.dir
    f = (T.MONSTER_FRAMES_1 if m.kind.caps_flags & 2 else T.MONSTER_FRAMES_2)[i]
    if steps == 0 and m.attack_frame < 0:
        f = m.attack_frame + 7
    return f


def draw_block_monsters(scene, out, index: int, block: int, facing: int, clip) -> None:
    """The monsters in one view slot, back to front (drawMonsters)."""
    world, gfx = scene.objects.monsters, scene.objects.monster_gfx
    if world is None or gfx is None:
        return
    steps = _DIST_STEPS[T.DISTANCE_MAP[index]]
    order = [None] * 5
    for m in world.monsters:
        if m.block == block and block:
            order[T.DRAW_OBJ_POS_INDEX[facing * 5 + m.pos]] = m
    for m in order:
        if m is None:
            continue
        kind = m.kind
        if kind.caps_flags & 0x100 and not m.flags & 2:
            continue                          # (EOB2) unseen without a party effect, none yet (drawMonsters)
        f = monster_frame(m, facing, steps)
        sub = abs(f)
        if not 1 <= sub <= 6:
            continue
        sheet = 18 * m.shape
        pal = (((sub + 5) if sheet else (sub - 1)) << 1) + (m.palette - 1) if m.palette else -1
        shp = gfx.sprite(sub - 1 + sheet, steps, pal)
        if shp is None:
            continue
        pos_offs = POS_MIDDLE if m.pos == POS_MIDDLE else T.ITEM_POS_INDEX[(facing << 2) + m.pos]
        pi = (index * 5 + pos_offs) << 1
        x = T.SHAPE_COORDS[pi] + 88
        y = T.SHAPE_COORDS[pi + 1] + 127
        if kind.size == 1:
            if sub == 1 or sub > 3:
                if T.SIZE1_MONSTER_EOB2_POS:  # (EOB2: from the square's first place)
                    pi = ((pi >> 1) - pos_offs) << 1
                    add = steps + (0 if pos_offs == POS_MIDDLE else 3)
                    y = T.SHAPE_COORDS[pi + 1] + 127 + (_Y_ADD[add] if add < len(_Y_ADD) else 0)
                else:
                    y += _Y_ADD[steps] if steps < len(_Y_ADD) else 0
            elif T.SIZE1_MONSTER_EOB2_POS:    # (EOB2: the middle of the square)
                pi = ((pi >> 1) - pos_offs + 4) << 1
                x = T.SHAPE_COORDS[pi] + 88
        w = shp.width
        x = x - w // 2 + (m.idle >> 4)
        y = y - shp.height + (m.idle & 0x0F)
        flat = FLASH_COLOUR if m.flags & 2 else (STONE_COLOUR if _v2() and m.flags & 0x20 else None)
        if flat is not None:                  # just hit, or (EOB2) stoned: drawn in one flat colour
            shp = Shape(shp.width, shp.height, bytes(flat if p else 0 for p in shp.pixels),
                        key=shp.key, fx=("flash", flat), real_w=shp.real_w)
        if getattr(scene, "drawn", None) is not None:
            scene.drawn[id(m)] = (x, y, w, shp.height)    # (our addition: hitfx - where it's seen)
        scene._blit(out, shp, x, y, f < 0, clip)
        for row in kind.decorations:          # (EOB2) decoration sprites over the monster
            if not row:
                continue
            dcr = gfx.decoration((row - 1) * 6 + sub + sheet - 1, steps)
            if dcr is None:
                continue
            dshp, dx, dy = dcr
            if flat is not None:              # (drawMonsterShape gets the monster's flags: it flashes too)
                dshp = Shape(dshp.width, dshp.height, bytes(flat if p else 0 for p in dshp.pixels),
                             key=dshp.key, fx=("flash", flat), real_w=dshp.real_w)
            for _ in range(steps):
                dx, dy = int(dx * 2 / 3), int(dy * 2 / 3)    # (C division: towards zero)
            scene._blit(out, dshp, x + ((w - dx - dshp.width) if f < 0 else dx), y + dy, f < 0, clip)


FLASH_COLOUR = 15
STONE_COLOUR = 0x0D       # (EOB2) _monsterStoneOverlay: a stoned monster's colour


# --- Movement --------------------------------------------------------------------------
#
# Monsters belong to one of four "units", each moved by its own timer (the
# level file sets how many ticks apart; odd units run half a beat later).
# What a monster does on its turn depends on its mode:
#     0  hunt: head for `dest` (the party, once noticed)
#     1  walk straight on, turning right at walls    2  ... turning left
#     3  walk straight on, turning round at walls
#     4  stand guard                                 5/6  wander along walls
#     7, 10  spellbound for a while                  8  friendly (until attacked)
# A monster within three squares of the party, in front of it or right
# next to it, notices the party and starts hunting (mode 0).

MODE_HUNT, MODE_GUARD, MODE_FRIENDLY = 0, 4, 8


def new_block(block: int, direction: int) -> int:
    """The square next to `block` in a direction (calcNewBlockPosition)."""
    return (block + T.MONSTER_STEP_DELTA[direction]) & 0x3FF


def block_distance(b1: int, b2: int) -> int:
    """Rough distance in squares: the longer side plus half the shorter."""
    dx, dy = abs((b2 & 0x1F) - (b1 & 0x1F)), abs((b2 >> 5) - (b1 >> 5))
    if dx > dy:
        dx, dy = dy, dx
    return (dx >> 1) + dy


def _v2() -> bool:
    """(trilogy build) EOB2's monster rules (games.Rules.monsters_v2)."""
    import games
    return games.current().rules.monsters_v2


def next_direction(cur: int, dest: int) -> int:
    """Direction towards `dest` in eighths (0 N, 1 NE, 2 E ... 7 NW), or -1
    when already there (getNextMonsterDirection)."""
    c, d = dest % 32, dest // 32
    e, f = cur % 32, cur // 32
    s1 = f - d
    d1 = abs(s1)
    s1 <<= 1
    s2 = c - e
    d2 = abs(s2)
    s2 <<= 1
    r = 0
    if s1 >= d2:
        r |= 8
    if -s1 >= d2:
        r |= 4
    if s2 >= d1:
        r |= 2
    if -s2 >= d1:
        r |= 1
    return T.MONSTER_DIR_CHANGE[r]


class MonsterMover:
    """Moves a level's monsters the way the original does. Holds the few
    bits of state the original keeps globally."""

    def __init__(self, game):
        self.game = game
        self.step_counter = 0
        self.step_mode = 0

    # -- helpers --
    @property
    def world(self) -> MonsterWorld:
        return self.game.monsters

    @property
    def party_block(self) -> int:
        p = self.game.player
        return p.y * 32 + p.x

    def wall_flags(self, block: int, side: int) -> int:
        level = self.game.level
        return level.wall_flags[level.faces[block >> 5][block & 31][side]]

    def roll(self, times, pips, inc=0) -> int:
        import rules
        return rules.roll_dice(self.game.rng, times, pips, inc)

    def place(self, m: Monster, block: int, direction: int = -1) -> None:
        """Put a monster on a square and/or turn it (placeMonster). (trilogy build)
        EOB2 (rules.monsters_v2): leaving a square runs its script with 0x400, arriving
        runs the new one's with 0x200."""
        if block != 0xFFFF:
            old = m.block
            m.block = block
            if _v2():
                if old:
                    self._monster_script(old, 0x400)
                self._monster_script(block, 0x200)
        if direction != -1:
            m.dir = direction
        self.world.changes += 1

    MAX_SCRIPT_DEPTH = 4

    def _monster_script(self, block: int, event: int) -> None:
        """runLevelScript from placeMonster. (Our fix: monster scripts set off by
        monster scripts nest at most 4 deep - the original recurses without limit.)"""
        game = self.game
        run = getattr(game, "run_script", None)
        if run is None:
            return
        depth = getattr(game, "monster_script_depth", 0)
        if depth >= self.MAX_SCRIPT_DEPTH:
            game.note("monster scripts nested more than 4 deep: the rest skipped (our fix)")
            return
        game.monster_script_depth = depth + 1
        try:
            run(block, event)
        finally:
            game.monster_script_depth = depth

    # -- a monster's turn --
    def update_unit(self, unit: int) -> None:
        """Every monster of one unit takes its turn (updateMonsters)."""
        for m in self.world.monsters:
            if m.unit != unit or m.hp <= 0 or not m.block:
                continue
            if m.acid_turns:                       # (our change: Melf's acid arrow goes on burning)
                import magic
                magic.acid_turn(self.game, m)
                if m.hp <= 0:
                    continue
            if m.flags & 0x20:
                continue
            if m.dir_changed:
                m.dir_changed = 0
                continue
            self.update_dest(m)
            if m.mode > 0:
                self.update_attack_mode(m)
            mode = m.mode
            if mode == 0:
                self.update_move(m)
            elif mode == 1:
                self.follow_path(m, 2)
            elif mode == 2:
                self.follow_path(m, -1)
            elif mode == 3:
                self.follow_path(m, 1)
            elif mode == 5:
                self.stray(m, -1)
            elif mode == 6:
                self.stray(m, 1)
            elif mode in (7, 10):
                if m.spell_left:
                    m.spell_left -= 1
                    if not m.spell_left:
                        m.mode = 0
            if m.mode not in (4, 7, 8):
                m.anim_step ^= 1
                self.world.changes += 1
            if m.kind.size == 1:
                self.set_block_direction(m.block, m.dir)
        combat = getattr(self.game, "combat", None)
        if combat is not None:
            combat.check_flying()

    def update_dest(self, m: Monster) -> None:
        """Notice the party when it's close and not behind the monster."""
        if 7 <= m.mode <= 10:
            return
        party = self.party_block
        dist = block_distance(m.block, party)
        if dist >= 4:
            return
        s = next_direction(m.block, party) - (m.dir << 1) - 3
        if s < 0:
            s += 8
        if s <= 2 and dist >= 2:
            return                               # behind it, and not right next to it
        m.mode = MODE_HUNT
        m.dest = party

    def update_all_dests(self) -> None:
        for m in self.world.monsters:
            if m.block:
                self.update_dest(m)

    def update_attack_mode(self, m: Monster) -> None:
        """A monster the party has hit hunts it (friendly ones turn hostile)."""
        if not m.flags & 1 or m.mode == 10:
            return
        if m.mode == MODE_FRIENDLY:
            self.turn_friendly_hostile()
            return
        m.mode = MODE_HUNT
        m.dest = self.party_block

    def turn_friendly_hostile(self) -> None:
        last = None
        for m in self.world.monsters:
            if m.mode == MODE_FRIENDLY:
                m.mode, m.dest = MODE_HUNT, self.party_block
                last = m
        if last is not None:
            flags = self.game.flags
            if last.type == 7:
                flags[17] |= 0x40000                  # global flags the scripts check
            elif last.type == 12:
                flags[17] |= 0x8000000

    def update_move(self, m: Monster) -> None:
        """Hunting (updateMoveMonster): wander off when the trail ends,
        otherwise attack if possible, else take a step towards `dest`."""
        d = m.dir
        if _v2() and m.kind.caps_flags & 0x800:      # (EOB2: strikes any straight way, unturned)
            nd = next_direction(m.block, self.party_block)
            if nd >= 0 and not nd & 1:
                d = nd >> 1
        ahead = new_block(m.block, d)
        if m.dest == ahead and self.party_block != ahead:
            m.mode = self.roll(1, 2, -1) + 5             # lost the party: wander
            return
        if self.try_ranged_attack(m):
            return
        if self.try_close_attack(m, ahead):
            return
        m.attack_frame = 0
        self.walk(m, m.dest)
        if m.kind.caps_flags & 8:
            self.try_close_attack(m, -1)

    def try_ranged_attack(self, m: Monster) -> bool:
        combat = getattr(self.game, "combat", None)
        return combat.try_ranged_attack(m) if combat is not None else False

    def try_close_attack(self, m: Monster, block: int) -> bool:
        """Next to the party: a monster in a quarter that can reach attacks
        every other turn; one that can't shuffles to a better spot
        (updateMonsterTryCloseAttack)."""
        if block == -1:
            block = new_block(m.block, m.dir)
        if block != self.party_block:
            return False
        reach = 1 if m.pos == POS_MIDDLE or (_v2() and m.kind.size == 1) \
            else T.MONSTER_CAN_ATTACK[(m.dir << 2) + m.pos]
        if reach:
            m.flags ^= 4
            if not m.flags & 4:
                return True
            attack = getattr(self.game, "monster_close_attack", None)
            if attack:
                attack(m)
        else:
            if self.world.count(m.block) == 1:
                m.pos = POS_MIDDLE
            else:
                b = self.next_pos(m, m.block)
                if b >= 0:
                    m.pos = b
            self.world.changes += 1
        return True

    def walk(self, m: Monster, dest: int) -> None:
        """One step towards `dest`, trying other directions when blocked
        (walkMonster)."""
        self.step_counter += 1
        if self.step_counter > 10:
            self.step_counter = 0
            self.step_mode ^= 1
        tries = T.MONSTER_STEP_TRIES_B if self.step_mode else T.MONSTER_STEP_TRIES_A
        s = m.dir << 1
        b = m.block
        d = next_direction(b, dest)
        if d == -1:
            return
        if m.flags & 8:                            # afraid: away from the target
            # (our fix, as Eye of the Beholder 2: the fear wears off - in EOB1 it
            #  never does; ScummVM keeps that, wondering whether it was meant)
            if m.spell_left > 0:
                m.spell_left -= 1
            if m.spell_left > 0:
                d ^= 4
            else:
                m.flags &= ~8
        d2 = (d - s) & 7
        if not _v2():
            if b + T.MONSTER_STEP_DELTA[d >> 1] == self.party_block and not d & 1:
                # Right next to the party: just turn towards it.
                if d2 >= 5:
                    s = m.dir - 1
                elif d2 != 0:
                    s = m.dir + 1
                self.next_step(m, -1, s & 3)
                return
        elif b + T.MONSTER_STEP_DELTA_8[d] == dest:
            # (EOB2) Next to its target: straight - turn to it; diagonal - the table's step.
            if d & 1:
                e = T.MONSTER_STEP_DIAG[((d - 1) << 1) + m.dir]
                if e and (not m.kind.caps_flags & 0x200 or self.roll(1, 4) < 4):
                    # (our fix: & 0x3FF - the original indexes past the map at its edge)
                    if self.next_step(m, (b + e) & 0x3FF, -1):
                        return
            else:
                self.next_step(m, -1, d >> 1)
                return
        if d2:
            if d2 >= 5:
                s -= 1 + ((d & 1) ^ 1)
            else:
                s += 1 + ((d & 1) ^ 1)
            s &= 7
        for i in range(7, -1, -1):
            s = (s + tries[i]) & 7
            b2 = 0 if s & 1 else new_block(b, s >> 1)
            if not b2:
                continue
            if self.next_step(m, b2, s >> 1):
                return

    def next_step(self, m: Monster, dest: int, direction: int) -> bool:
        """Step into `dest` (or just turn, with dest -1) if the way is open
        (walkMonsterNextStep)."""
        if dest != m.block and dest != -1:
            party = self.party_block
            if m.flags & 8 and block_distance(dest, party) < block_distance(m.block, party):
                return False
            if dest == party:
                return False
            if direction == -1:
                direction = m.dir
            if not self.wall_flags(dest, direction ^ 2) & 4:
                return self._door(m, dest, direction)   # monsters can't pass that side
            if self.world.count(dest):
                pos = self.next_pos(m, dest)
                if pos == -1:
                    return False
                m.pos = pos
            self.place(m, dest, direction)
            direction = -1
        if direction != -1:
            m.dir = direction
            self.world.changes += 1
        if (m.kind.sound_move > 0 and not getattr(self.game, "resting", False)
                and block_distance(m.block, self.party_block) <= MONSTER_STEP_RANGE):   # (our change)
            import audio
            audio.env_sound(self.game, audio.monster_sound(self.game, m, False), m.block)
        return True

    def _door(self, m: Monster, dest: int, direction: int) -> bool:
        """walkMonsterNextStep's closed side. (trilogy build) EOB2: a monster with
        caps 0x1000 at a plain door (Level.plain_door) opens it - or, type 1 with
        caps 4, breaks it (both sides become wall 72) - and turns to it; that
        counts as its step. Anything else stops it."""
        if not _v2() or not m.kind.caps_flags & 0x1000:
            return False
        level = self.game.level
        x, y = dest & 31, dest >> 5
        w = level.faces[y][x][direction ^ 2]
        if not level.plain_door(w):
            return False
        if level.wall_flags[w] & 0x20:
            if m.kind.caps_flags & 4 and m.type == 1:
                level.set_face(x, y, direction, 72)
                level.set_face(x, y, direction ^ 2, 72)
            else:
                opener = getattr(self.game, "open_door", None)
                if opener is not None:
                    opener(dest)
        m.dir = direction
        self.world.changes += 1
        return True

    def next_pos(self, m: Monster, block: int) -> int:
        """A free quarter for a monster joining others (getNextMonsterPos).
        (trilogy build) EOB2: big ones never join; a medium one takes its place by
        MONSTER_MEDIUM_POS (and faces north, as the original sets); small ones use
        the whole facing to pick their order row."""
        v2 = _v2()
        size = m.kind.size
        if size == 2 if v2 else size != 0:
            return -1
        taken = self.free_pos(block, size)
        if taken < 0:
            return -1
        if v2 and size == 1:
            if taken == 9:
                return -1
            v = 0 if taken > 11 else T.MONSTER_MEDIUM_POS[taken]
            if v != -1:
                m.dir = 0
            return v
        d = m.dir if v2 else m.dir & 1
        for i in range(4):
            v = m.dir ^ T.MONSTER_FREE_POS_ORDER[(d << 2) + i]
            if not taken & (1 << v):
                return v
        return -1

    def free_pos(self, block: int, size: int) -> int:
        """Bit mask of quarters in use; -1 if the monsters there are of
        another size, -2 if it's full (findFreeMonsterPos). A monster in the
        middle moves to a quarter to make room."""
        n = self.world.count(block)
        if n == 4:
            return -2
        res = 0
        for m in self.world.monsters:
            if m.block != block:
                continue
            if m.kind.size != size:
                return -1
            if m.pos == POS_MIDDLE and not (_v2() and m.flags & 0x20):   # (EOB2: not a stoned one)
                m.pos = 0 if _v2() and m.kind.size == 1 else T.MONSTER_SUB_POS_BY_DIR[m.dir]
            res |= 1 << m.pos
            n -= 1
            if n == 0:
                break
        return res

    def follow_path(self, m: Monster, turn_steps: int) -> None:
        if not self.next_step(m, new_block(m.block, m.dir), -1):
            m.dir = (m.dir + turn_steps) & 3
            self.next_step(m, -1, m.dir)

    def stray(self, m: Monster, a: int) -> None:
        """Wander keeping a wall on one side (updateMonstersStraying)."""
        if m.stray >= 0:
            if m.stray == 0:
                self.follow_path(m, -a)
            d = (m.dir + a) & 3
            bl = new_block(m.block, d)
            open_side = self.wall_flags(bl, d ^ 2) & 4
            if m.stray == 0:
                if not open_side:
                    m.stray = -1
                return
            if open_side:
                self.next_step(m, -1, d)
                m.stray = -1
                return
        if self.next_step(m, new_block(m.block, m.dir), -1):
            m.stray = 1
        else:
            self.next_step(m, -1, (m.dir - a) & 3)
            m.stray = 0

    def set_block_direction(self, block: int, direction: int) -> None:
        """Medium monsters sharing a square turn together."""
        for m in self.world.monsters:
            if m.block == block and m.dir != direction:
                m.dir = direction
                m.dir_changed = 1

    def idle_animation(self) -> None:
        """Every 25 ticks monsters shift a pixel or two (timerUpdateMonsterIdleAnim)."""
        for m in self.world.monsters:
            if not m.block or m.mode in (7, 10) or m.flags & 0x20 or self.roll(1, 2) != 1:
                continue
            m.idle = (self.roll(1, 2) << 4) | self.roll(1, 2)
            self.world.changes += 1

    # -- level scripts --
    def replace_monster(self, unit, block, pos, direction, type_, shape, mode, spell,
                        rand_item, fixed_item) -> None:
        """A script puts a new monster on an empty square (replaceMonster)."""
        import games
        if games.current().rules.replace_monster_v2:
            self._replace_monster_v2(unit, block, pos, direction, type_, shape, mode, spell, rand_item, fixed_item)
            return
        if self.world.count(block):
            return
        for i, m in enumerate(self.world.monsters):
            if m.hp <= 0:
                kind = monster_types()[type_]
                hp = roll_hit_points(self.game.rng, kind) * T.MONSTER_HP_TIMES.get(type_, 1)
                self.world.monsters[i] = Monster(
                    type=type_, unit=unit * 2 + (i & 1), block=block, pos=pos, dir=direction & 3,
                    shape=shape, mode=mode, spell_left=spell, hp_max=hp, hp=hp,
                    rand_item=rand_item, fixed_item=fixed_item, steps_till_ranged=5,
                    ranged_attacks=kind.ranged_attacks)
                self.world.changes += 1
                return

    def _replace_monster_v2(self, unit, block, pos, direction, type_, shape, mode, spell,
                            rand_item, fixed_item) -> None:
        """(trilogy build) DarkMoonEngine::replaceMonster: not on the party's square;
        a big monster or one for the middle needs an empty square, and no monster
        already in the middle or big; the first free place, else - skipping
        those the level placed - one of the other sub-level, else the farthest
        from the party, which is killed (no experience)."""
        info = self.game.level.info
        props = getattr(info, "monster_props", None) or {}
        if type_ not in props:
            return
        kind = monster_type_from_props(props[type_])
        game = self.game
        party = game.player.y * 32 + game.player.x
        flg = self.world.count(block)
        if flg >= 7 or block == party or (flg and (kind.size or pos == 4)):
            return
        for m in self.world.monsters:
            if m.block == block and (m.pos == 4 or m.kind.size):
                return
        sub_level = getattr(game.level, "sub", 0)
        index, max_dist = -1, 0
        for i, m in enumerate(self.world.monsters):
            if m.hp <= 0:
                index = i
                break
            if m.flags & 0x40:
                continue
            if m.sub != sub_level:
                index = i
                break
            dist = block_distance(m.block, party)
            if dist > max_dist:
                max_dist, index = dist, i
        if index == -1:
            return
        old = self.world.monsters[index]
        if old.hp > 0 and getattr(game, "combat", None) is not None:
            game.combat.kill(old, False)
        steps = _first_ranged_steps(game.rng)
        hp = roll_hit_points(game.rng, kind)
        self.world.monsters[index] = Monster(
            type=type_, unit=unit * 2 + (index & 1), block=block, pos=pos, dir=direction & 3,
            shape=shape, mode=mode, spell_left=spell, hp_max=hp, hp=hp,
            rand_item=rand_item, fixed_item=fixed_item, steps_till_ranged=steps,
            ranged_attacks=kind.ranged_attacks, palette=index % 3, sub=sub_level, level_kind=kind)
        self.world.changes += 1

    def move_block_monsters(self, src: int, dst: int) -> None:
        for m in self.world.monsters:
            if m.block == src and src:
                self.place(m, dst, m.dir)
