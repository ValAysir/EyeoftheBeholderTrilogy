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
magic.py - Spells that fly: magic missile, fireball, lightning bolt... and
the monsters' spells, plus the explosions they make.

A flying spell is a flying object like a thrown dagger, but without an
item. Each of the twelve kinds (MAGIC_OBJECTS) has: the spell whose effect
it carries, how far it flies (255 = until it hits something), behaviour
flags and its sprite in THROWN.CPS. The flags:

    0x01 strikes one monster (the nearest to where it is)
    0x02 strikes everything in the square
    0x04 needs to hit (an attack roll)
    0x08 a saving throw halves the damage
    0x10 can hurt anyone (the caster's side too)
    0x20 explodes when it hits a wall
    0x40 explodes on hitting (and is drawn in the middle of the square)

Damage dice are multiplied by a caster-level factor (e.g. fireball: 1d6 per
level). Lightning bolts pass through what they hit; ice storms also hit the
four squares around.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from games import T
import audio
import rules

# (trilogy build, E5) The magic objects - (spell whose effect it carries, distance,
# flags, THROWN.CPS sprite) - which object each spell launches, the one that goes on
# through (lightning) and each object's explosion colours are each game's tables:
# T.MAGIC_OBJECTS, T.SPELL_OBJECT, T.LIGHTNING_OBJECT, T.EXP_TABLE_OF. The old names
# still answer (__getattr__ below).


def __getattr__(name):
    from games import T
    forward = {"MAGIC_OBJECTS": "MAGIC_OBJECTS", "SPELL_OBJECT": "SPELL_OBJECT", "LIGHTNING": "LIGHTNING_OBJECT",
               "_EXP_TABLE_OF": "EXP_TABLE_OF"}
    if name in forward:
        return getattr(T, forward[name])
    raise AttributeError(f"module 'magic' has no attribute {name!r}")

# Monster spellcasters (by monster type): what they cast
ENEMY_MAGE_SPELLS = (0, 0, 0, 0, 0, 2, 2, 5, 6, 0)     # by ranged attacks left
BEHOLDER_SPELLS = (2, 10, 11)
# ... and the sound each makes (ADLIB.DAT tracks)
ENEMY_MAGE_SOUNDS = (0x00, 0x55, 0x55, 0x55, 0x55, 0x62, 0x62, 0x1F, 0x62, 0x02)
BEHOLDER_SOUNDS = (0x62, 0x53, 0x40, 0x00)

# Explosions: colour sequences, which one each magic object uses, and the
# particle settings by distance (scale, radius, particles, step, aspect).
_EXP_COLOURS = ((15, 5, 15, 5, 6, 5, 6, 8, 6, 8, 6, 8, 0),
                (15, 9, 15, 9, 2, 10, 11, 10, 11, 0),
                (5, 3, 5, 3, 3, 3, 3, 11, 3, 11, 0))
_EXP_PARAMS = ((3, 147, 35, 20, 7), (2, 147, 35, 20, 7), (1, 147, 35, 20, 7), (0, 460, 50, 20, 4))
_EXP_MAX_Y = (0x77, 0x67, 0x4F, 0x3F)
_EXP_MS_PER_PARTICLE = 4000 / 32768        # the original's pacing

MSG_CAUSE_SERIOUS = "{} is hit by a cause serious wounds spell!"
MSG_DEATH_SPELL = "The party has been hit by a death spell!"
MSG_DISINTEGRATED = "{} has been disintegrated!"
MSG_ACID = "Acid burns the {} for {}."                 # (our addition)
MSG_CAUSE_SERIOUS_V2 = "{} has been hit by cause serious wounds."      # (EOB2's magicStrings2[3])

_CPOS4 = (0, 0, 1, 1, 1, 0, 1, 0, 1, 1, 0, 0, 0, 1, 0, 1)


def launch(game, attacker: int, kind: int, block: int, pos: int, direction: int) -> bool:
    """Send a spell flying (launchMagicObject). `attacker` is a character
    (0-5) or -1 for a monster."""
    from game import MAX_FLYING, Flying
    if len(game.flying) >= MAX_FLYING:
        return False
    callback, distance, flags, sprite = T.MAGIC_OBJECTS[kind]
    fo = Flying(item=0, block=block, pos=pos & 3, direction=direction, distance=distance,
                thrown_by_party=attacker >= 0, attacker=attacker)
    fo.magic, fo.flags, fo.sprite, fo.callback = kind, flags, sprite, callback
    game.flying.append(fo)
    if game.items is not None:
        game.items.changes += 1
    return True


def fly_into(game, fo, block: int, pos: int) -> bool:
    """A spell moves on unless a wall the party couldn't pass stops it."""
    level = game.level
    wall = level.faces[block >> 5][block & 31][fo.direction ^ 2]
    if not level.wall_flags[wall] & 1 and fo.block != block:
        return False
    fo.block, fo.pos = block, pos
    if fo.distance != 255:
        fo.distance -= 1
    return True


# --- Hitting things -------------------------------------------------------------------

def find_block_monsters(game, block: int, pos: int, direction: int, whole_square: bool, single: bool):
    """The monsters a spell affects in a square (findBlockMonsters)."""
    world = game.monsters
    include4 = _CPOS4[(direction << 2) + pos] if pos < 4 else 1
    here = [m for m in world.monsters if m.block == block and block]
    if whole_square:
        return [m for m in here if m.pos != 4 or include4]
    if single:
        best, rank = None, 5
        for m in here:
            if m.pos == pos:
                return [m]
            tbl = T.FIND_BLOCK_MONSTERS[(direction << 4) + (pos << 2):(direction << 4) + (pos << 2) + 4]
            for ii in range(4):
                if m.pos == tbl[ii] and ii < rank:
                    rank, best = ii, m
        return [best] if best is not None else []
    return [m for m in here if m.pos == pos or (m.pos == 4 and include4)]


def damage_hit(game, fo, times: int, pips: int, base: int, level: int, hurt_monster=None) -> bool:
    """A damaging spell reaches a square (magicObjectDamageHit). (our addition) `hurt_monster`(m): called for each
    monster it does damage to."""
    import spells
    flags = fo.flags
    save_type, save_effect = (4, 0) if flags & 8 else (5, 3)
    dmg_flags = spells.spell_table()[fo.callback].damage_flags | (0x800 if fo.attacker >= 0 or fo.reflected else 0)
    level = level or 1
    combat = game.combat
    party = combat.party_block
    res = False
    if game.monsters.count(fo.block) and (fo.attacker >= 0 or flags & 0x10):
        for m in find_block_monsters(game, fo.block, fo.pos, fo.direction, bool(flags & 2), bool(flags & 1)):
            dmg = rules.roll_dice(game.rng, times, pips, base) * level
            if flags & 4 and not combat.character_hits(fo.attacker, m, 0, False):
                continue
            if spells.spell_damage_monster(game, m, 0, 0, dmg, dmg_flags, save_type, save_effect) and hurt_monster:
                hurt_monster(m)
            res = True
    elif fo.block == party and (fo.attacker < 0 or flags & 0x10):
        def hurt(ci):
            dmg = rules.roll_dice(game.rng, times, pips, base) * level
            rules.calc_and_inflict_damage(game, ci, 0, 0, dmg, dmg_flags,
                                          save_type=save_type, save_effect=save_effect)
        if flags & 2:
            for ci, c in enumerate(game.party):
                if not rules.test_character(c, 1):
                    continue
                if flags & 4 and not combat.monster_hits(game.monsters.monsters[0], ci):
                    continue
                res = True
                hurt(ci)
        else:
            ci = T.ITEM_POS_INDEX[(game.player.facing << 2) + (fo.pos & 3)]
            if ci > 2 and (rules.test_character(game.party[4], 1) or rules.test_character(game.party[5], 1)) \
                    and rules.roll_dice(game.rng, 1, 2, -1):
                ci += 2
            if fo.magic == 0 and game.party[ci].effect_flags & 8:
                res = True                         # the shield spell stops magic missiles
            elif game.party[ci].flags & 1 and (not flags & 4 or combat.monster_hits(game.monsters.monsters[0], ci)):
                res = True
                hurt(ci)
    if res and flags & 0x40:
        explode(game, fo.block, fo.magic, fo.direction)
    elif fo.magic == T.LIGHTNING_OBJECT:
        res = False                                # lightning goes on through
    return res


def _status_hit_block(game, fo, status: int) -> bool:
    import spells
    res = False
    for m in find_block_monsters(game, fo.block, fo.pos, fo.direction, True, True):
        res |= spells.status_hit(game, m, status, True, 4)
    return res


def hit(game, fo) -> bool:
    """A flying spell's effect where it is (its spell's end callback: the game's
    T.SPELL_HIT names it, _hit_<name>). True ends the flight."""
    import reflect
    name = T.SPELL_HIT.get(fo.callback)
    if reflect.enabled() and fo.attacker < 0:       # (our change: the Medusa Shield)
        if fo.block == game.combat.party_block:
            if fo.reflected:                        # (on its way out again)
                return False
            if reflect.bounce_spell(game, fo):
                return fo.source is None            # (a trap's: blocked; else back it goes)
        elif fo.reflected and name in reflect.PARTY_ONLY:
            return reflect.hit_monsters(game, fo, name)
        elif fo.reflected and name == "monster_fireball1":
            return damage_hit(game, fo, 12, 10, 6, 0)       # (the party's mystic defense isn't theirs)
    fn = globals().get(f"_hit_{name}")
    return fn(game, fo) if fn is not None else False


def _mage(game, fo) -> int:
    import spells
    return spells.mage_level(game, fo.attacker)


def _hit_magic_missile(game, fo):
    return damage_hit(game, fo, 1, 4, 1, (_mage(game, fo) - 1) >> 1)


ACID_TURNS = 3                              # (our change) the acid goes on for this many of the monster's turns, 1d4 each


def _hit_acid_arrow(game, fo):
    def burn(m):
        if m.hp > 0:
            m.acid_turns, m.acid_by = ACID_TURNS, fo.attacker
    return damage_hit(game, fo, 2, 4, 0, _mage(game, fo) // 3, burn)


def acid_turn(game, m) -> None:
    """(our change) One of a monster's turns with acid on it (monsters.update_unit)."""
    import combat
    m.acid_turns -= 1
    dmg = rules.roll_dice(game.rng, 1, 4)
    game.combat.damage_monster(m, dmg, m.acid_by >= 0, m.acid_by,
                               line=MSG_ACID.format(combat.monster_name(game, m), dmg))


def _hit_fireball(game, fo):
    return damage_hit(game, fo, 1, 6, 0, _mage(game, fo))


_hit_lightning_bolt = _hit_fireball


def _hit_flame_arrow(game, fo):
    return damage_hit(game, fo, 5, 6, 0, _mage(game, fo))


def _hit_hold_person(game, fo):
    """spellCallback_end_holdPerson. (EOB2) Reaching the party: 1d4 characters, from a
    random one on, may be held (paralysed)."""
    import games
    if games.current().rules.spells_v2 and fo.block == game.combat.party_block:
        left = rules.roll_dice(game.rng, 1, 4)
        ci = rules.roll_dice(game.rng, 1, 6, -1)
        for _ in range(6):
            if not left:
                break
            if ci < len(game.party) and rules.test_character(game.party[ci], 3):
                rules.status_attack(game, ci, rules.FLAG_PARALYSED, "held", 4, 5, rules.EVT_PARALYSIS, True)
                left -= 1
            ci = (ci + 1) % 6
        return True
    return _status_hit_block(game, fo, 0)


def _hit_hold_monster(game, fo):
    return _status_hit_block(game, fo, 1)


def _hit_ice_storm(game, fo):
    """(our change) Only the square it reaches is hit, not the four around. The party's own storm settles there
    (IceStorm); a monster's strikes once, as it did - and so does the party's own on themselves (cast at a wall right
    ahead)."""
    if fo.attacker < 0 or fo.block == game.combat.party_block:
        return damage_hit(game, fo, 1, 6, 0, _mage(game, fo))
    if game.monsters.count(fo.block):
        settle_storm(game, fo)
        return True
    return False


# --- (our change) The ice storm that stays ------------------------------------------------

STORM_TURNS = 5
STORM_TURN_MS = 25 * 55                     # a turn of the storm: 25 ticks, as most levels' monsters take theirs
_STORM_FLICKER_MS = 165                     # the picture turns over this often


@dataclass
class IceStorm:
    """The party's ice storm, on one square for STORM_TURNS turns. Whoever is in it is hit when it lands or when they
    come in, then once a turn while they stay: monsters, and the party if it walks in. It is drawn as the flying
    spell is (scene._draw_flying reads block, pos, direction, magic, flags and sprite), with its burst every turn."""
    block: int
    power: int                              # the caster's level when it landed
    attacker: int
    magic: int
    flags: int
    sprite: int
    callback: int
    direction: int
    pos: int = 0
    item: int = 0
    clock: int = 0
    bursts: int = 0
    due: dict = field(default_factory=dict)  # who ("party", or a monster's id) -> when the next hit is

    def tick(self, game, dt_ms: int) -> bool:
        """False once it's over."""
        self.clock += dt_ms
        if self.clock >= STORM_TURNS * STORM_TURN_MS:
            return False
        self.pos = (self.clock // _STORM_FLICKER_MS) & 3
        if self.clock // STORM_TURN_MS >= self.bursts:
            self.bursts = self.clock // STORM_TURN_MS + 1
            explode(game, self.block, self.magic, self.direction)
        if self.block == game.combat.party_block:
            if self._due("party"):
                for ci, c in enumerate(game.party):
                    if rules.test_character(c, 1):
                        rules.calc_and_inflict_damage(game, ci, 0, 0, self._damage(game), self._damage_flags(),
                                                      save_type=4, save_effect=0)
        else:
            self._hit_monsters(game)
        return True

    def _hit_monsters(self, game) -> None:
        import spells
        combat = game.combat
        before = getattr(combat, "last_caster", None)
        combat.last_caster = self.attacker          # (the kill is the storm's caster's)
        try:
            for m in list(game.monsters.monsters):
                if m.block == self.block and m.hp > 0 and self._due(id(m)):
                    spells.spell_damage_monster(game, m, 0, 0, self._damage(game), self._damage_flags(), 4, 0)
        finally:
            combat.last_caster = before

    def _due(self, who) -> bool:
        if self.clock < self.due.get(who, 0):
            return False
        self.due[who] = self.clock + STORM_TURN_MS
        return True

    def _damage(self, game) -> int:
        return rules.roll_dice(game.rng, 1, 6) * (self.power or 1)

    def _damage_flags(self) -> int:
        import spells
        return spells.spell_table()[self.callback].damage_flags | 0x800


def settles(game, fo) -> bool:
    """Does this flying spell stay where its flight ends (the party's ice storm, out of their own square)?"""
    return fo.attacker >= 0 and fo.block != game.combat.party_block and T.SPELL_HIT.get(fo.callback) == "ice_storm"


def settle_storm(game, fo) -> None:
    """The storm comes down on the flight's square (a new one there takes the old one's place)."""
    if getattr(fo, "settled", False):
        return
    fo.settled = True
    storm = IceStorm(fo.block, _mage(game, fo), fo.attacker, fo.magic, fo.flags, fo.sprite, fo.callback, fo.direction)
    game.ice_storms[:] = [s for s in game.ice_storms if s.block != fo.block] + [storm]
    storm.tick(game, 0)


def update_storms(game, dt_ms: int) -> None:
    for s in list(game.ice_storms):
        if not s.tick(game, dt_ms) and s in game.ice_storms:
            game.ice_storms.remove(s)


def _hit_flame_strike(game, fo):
    return damage_hit(game, fo, 6, 8, 0, 0)


def _hit_monster_lightning(game, fo):
    return damage_hit(game, fo, 0, 0, 12, 1)


def _hit_monster_fireball1(game, fo):
    """(EOB2) spellCallback_end_monster_fireball1: 12d10+6 - or under mystic defense
    (party effect 0x20000) 4d10+6, and the defense is spent."""
    if game.party_effects & 0x20000:
        res = damage_hit(game, fo, 4, 10, 6, 0)
        if res:
            game.party_effects &= ~0x20000
        return res
    return damage_hit(game, fo, 12, 10, 6, 0)


def _hit_monster_fireball2(game, fo):
    return damage_hit(game, fo, 0, 0, 18, 0)


def _hit_monster_cause_critical(game, fo):
    """(EOB2) spellCallback_end_monster_causeCriticalWounds: one character, 3d8+3."""
    if fo.block != game.combat.party_block:
        return False
    for ci in _party_targets(game):
        game.show(MSG_CAUSE_SERIOUS_V2.format(game.party[ci].name))
        rules.inflict_damage(game, ci, rules.roll_dice(game.rng, 3, 8, 3))
        break
    return True


def _hit_monster_flesh_to_stone(game, fo):
    """(EOB2) spellCallback_end_monster_fleshToStone. The original's saving throw
    (charDeathSavingThrow) always saves here, so it never turns anyone to stone -
    a bug ScummVM keeps, and so do we."""
    return fo.block == game.combat.party_block


def _hit_monster_death_spell(game, fo):
    return _death_spell(game, fo)


def _hit_monster_disintegrate(game, fo):
    return _disintegrate(game, fo)


def _party_targets(game):
    """Living characters starting from a random one (findFirst/NextCharacterSpellTarget)."""
    start = rules.roll_dice(game.rng, 1, 6, -1)
    for k in range(6):
        ci = (start + k) % 6
        if ci < len(game.party) and rules.test_character(game.party[ci], 3):
            yield ci


def _death_spell(game, fo) -> bool:
    if fo.block != game.combat.party_block:
        return False
    left = rules.roll_dice(game.rng, 1, 4)
    game.show(MSG_DEATH_SPELL)
    for ci in _party_targets(game):
        if not left:
            break
        if game.party[ci].levels[0] < 8:
            rules.inflict_damage(game, ci, 300)
            left -= 1
    return True


def _disintegrate(game, fo) -> bool:
    if fo.block != game.combat.party_block:
        return False
    for ci in _party_targets(game):
        # (The original's saving throw here is broken and never saves.)
        rules.inflict_damage(game, ci, 300)
        game.show(MSG_DISINTEGRATED.format(game.party[ci].name))
        break
    return True


# --- Monsters casting --------------------------------------------------------------------

def monster_spell_v2(game, m, spell: int) -> bool:
    """(trilogy build) An EOB2 monster's spell (monsterSpellCast): magic object
    `spell` launched from where it stands, with its spell's sound."""
    import spells
    if not 0 <= spell < len(T.MAGIC_OBJECTS):
        return False
    if launch(game, -1, spell, m.block, m.pos, m.dir):
        game.flying[-1].source = m                  # (our change: who to reflect it back to)
    sound = spells.spell_table()[T.MAGIC_OBJECTS[spell][0]]
    audio.env_sound(game, T.SPELL_SOUNDS[sound.number], m.block)
    return True


def monster_ranged_spell(game, m) -> bool:
    """The spell-casting monsters' ranged attacks (from
    updateMonsterTryDistanceAttack). Returns False if this monster has none."""
    if m.type == 4:                                     # kuo-toa: lightning
        launch(game, -1, 9, m.block, m.pos, m.dir)
        audio.env_sound(game, 31, m.block)
        return True
    if m.type == 14:                                    # drow mage
        launch(game, -1, ENEMY_MAGE_SPELLS[min(m.ranged_attacks, 9)], m.block, m.pos, m.dir)
        audio.env_sound(game, ENEMY_MAGE_SOUNDS[min(m.ranged_attacks, 9)], m.block)
        return True
    if m.type == 16:                                    # magic missile
        launch(game, -1, 0, m.block, m.pos, m.dir)
        audio.env_sound(game, 85, m.block)
        return True
    if m.type == 21:                                    # Xanathar
        d = rules.roll_dice(game.rng, 1, 4, -1)
        if d >= 3:
            for ci, c in enumerate(game.party):
                if not rules.test_character(c, 3):
                    continue
                game.show(MSG_CAUSE_SERIOUS.format(c.name))
                rules.inflict_damage(game, ci, rules.roll_dice(game.rng, 2, 8, 1))
            audio.env_sound(game, 108, m.block)
        else:
            launch(game, -1, BEHOLDER_SPELLS[d], m.block, m.pos, m.dir)
            audio.env_sound(game, BEHOLDER_SOUNDS[d], m.block)
        return True
    return False


# --- Explosions --------------------------------------------------------------------------

@dataclass
class Explosion:
    """A burst of coloured particles in a view slot (drawExplosion), run a
    step at a time so the game keeps going."""
    gx: int
    gy: int
    scale: int
    max_y: int
    clip: tuple                  # x1, y1, x2, y2 in view pixels
    colours: tuple
    particles: list = field(default_factory=list)
    ms_per_step: float = 4.0
    clock: float = 0.0
    alive: bool = True

    def step(self) -> None:
        alive = False
        for p in self.particles:
            x, y, vx, vy, speed, c = p
            vx = vx + 1 if vx <= 0 else vx - 1
            x += vx
            vy += 5
            y += vy
            c += speed
            px = ((x >> 6) >> self.scale) + self.gx
            py = ((y >> 6) >> self.scale) + self.gy
            if py >= self.max_y or py < 0:
                vy = -(vy >> 1)
            if px >= 276 or px < -100:
                vx = -(vx >> 1)
            colour = self.colours[min(c >> 8, len(self.colours) - 1)]
            if colour:
                alive = True
            else:
                speed = 0
            p[:] = [x, y, vx, vy, speed, c]
        self.alive = alive

    def pixels(self):
        """(x, y, colour) of the particles now showing."""
        x1, y1, x2, y2 = self.clip
        for x, y, vx, vy, speed, c in self.particles:
            colour = self.colours[min(c >> 8, len(self.colours) - 1)]
            if not colour:
                continue
            px = ((x >> 6) >> self.scale) + self.gx
            py = min(((y >> 6) >> self.scale) + self.gy, self.max_y)
            if x1 <= px <= x2 and y1 <= py <= y2:
                yield px, py, colour


def explode(game, block: int, kind: int, direction: int = 0) -> None:
    """Start an explosion if the square is in view (explodeObject)."""
    slots = game.combat.visible_blocks()
    if block not in slots:
        return
    tl = slots.index(block)
    from scene import SceneBuilder
    dist = T.DISTANCE_MAP[tl]
    scale, radius, count, step, aspect = _EXP_PARAMS[dist]
    max_y = _EXP_MAX_Y[scale]
    if scale:
        scale -= 1
    x1, x2 = _slot_columns(game, tl)
    if x2 < x1:
        return
    audio.here(game, 35)
    rnd = random.Random(game.rng.random())
    colours = _EXP_COLOURS[T.EXP_TABLE_OF[kind] if kind < len(T.EXP_TABLE_OF) else 0]
    gx = T.SHAPE_COORDS[(tl * 5 + 4) << 1] + 88
    game.explosions.append(burst(rnd, gx, 48, scale, radius, count, step, aspect, colours, max_y,
                                 (x1 * 8, 0, x2 * 8, 119)))


def burst(rnd, gx: int, gy: int, scale: int, radius: int, count: int, step: int, aspect: int, colours, max_y: int,
          clip: tuple) -> Explosion:
    """The particles of one explosion (drawExplosion's; EOB3's do_dots is the same routine: aesop.host)."""
    particles = []
    for _ in range(min(count, 150)):
        vx = rnd.randint(0, radius) - (radius >> 1)
        vy = rnd.randint(0, radius) - (radius >> 1) - (radius >> (8 - aspect))
        speed = rnd.randint(1024 // step, 2048 // step)
        particles.append([0, 0, vx, vy, speed, scale << 8])
    return Explosion(gx, gy, scale, max_y, clip, colours, particles, count * _EXP_MS_PER_PARTICLE)


def _slot_columns(game, tl: int):
    """The visible column range of a view slot (as scene.py computes it)."""
    from scene import SceneBuilder
    sb = SceneBuilder.__new__(SceneBuilder)
    sb.level = game.level
    p = game.player
    v = sb._visible(p.x, p.y, p.facing)
    x1, x2, _y1, _y2 = sb._clip_rect(v, tl)
    return x1, x2


def update_explosions(game, dt_ms: int) -> None:
    for e in list(game.explosions):
        e.clock += dt_ms
        while e.clock >= e.ms_per_step and e.alive:
            e.clock -= e.ms_per_step
            e.step()
        if not e.alive:
            game.explosions.remove(e)
            done = getattr(e, "on_done", None)
            if done is not None:
                done()


# --- The vortex (cone of cold) -------------------------------------------------------------

# kEoB1/2ConeOfColdGfxTblDOS: the colours a point goes through (0: gone)
VORTEX_COLOURS = (0x0F, 0x09, 0x0F, 0x09, 0x02, 0x0A, 0x02, 0x00)
_VORTEX_MS_PER_STEP = 750 * 2 / 256     # (drawVortex: 750 ms over 150 points, per draw and undraw: ~5.9 ms a step)


class Vortex:
    """(trilogy build) drawVortex(150, 50, 10, 1, 100, colours): points
    swirling in on the view's middle (88, 48) through the cone's colours,
    stepped as the explosions are. `freezes`: the game waits while it runs
    (the original draws it before anything else moves); `on_done` then."""
    freezes = True

    def __init__(self, rnd, on_done=None, count: int = 150, radius: int = 50, step: int = 10,
                 disorder: int = 100, colours=VORTEX_COLOURS):
        self.colours, self.step_size, self.on_done = colours, step, on_done
        self.clock, self.ms_per_step, self.alive = 0.0, _VORTEX_MS_PER_STEP, True
        radius <<= 6
        self.points = []
        for _ in range(min(count, 150)):
            v38 = rnd.randint(radius >> 2, radius)
            step_sum = sqsum = 0
            while sqsum < v38:
                step_sum += step
                sqsum += step_sum
            k = rnd.randrange(256) & 3
            x, y, mx, my = ((32, sqsum, step_sum, 0), (sqsum, 32, 0, step_sum),
                            (32, -sqsum, step_sum, 0), (-sqsum, 32, 0, step_sum))[k]
            if rnd.randrange(2):
                mx, my = -mx, -my
            self.points.append([x, y, mx, my, rnd.randint(1024 // disorder, 2048 // disorder), 0,
                                rnd.randint(0, disorder >> 2)])

    def step(self) -> None:
        s = self.step_size
        r = (s >> 1) + (s >> 2) + (s >> 3)
        alive = False
        for p in self.points:
            x, y, mx, my, cstep, cidx, delay = p
            if delay == 0:
                mx += -(s if mx > 0 else r) if x > 0 else (s if mx < 0 else r)
                my += -(s if my > 0 else r) if y > 0 else (s if my < 0 else r)
                x += mx
                y += my
                cidx += cstep
            else:
                delay -= 1
            if self.colours[min(cidx >> 8, len(self.colours) - 1)]:
                alive = True
            else:
                cstep = 0
            p[:] = [x, y, mx, my, cstep, cidx, delay]
        self.alive = alive

    def pixels(self):
        """(x, y, colour) of the points showing, in the view."""
        for x, y, _mx, _my, _cs, cidx, delay in self.points:
            colour = self.colours[min(cidx >> 8, len(self.colours) - 1)]
            px, py = (x >> 6) + 88, (y >> 6) + 48
            if colour and not delay and 0 <= px < 176 and 0 <= py < 120:
                yield px, py, colour
