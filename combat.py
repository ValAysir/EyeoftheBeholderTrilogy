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
combat.py - Fighting: the party against monsters and monsters against the party.

Rolls follow the original EOB1 (AD&D 1st/2nd edition style, d20 against
armour class):

  Party hits a monster when  d20 (+1 if invisible)  >=  20 - level bonus
      - monster AC - (strength or dexterity bonus + weapon bonus).
  Damage: the weapon type's dice (its "large" dice against big monsters)
      + enchantment + strength bonus (melee only). A few monsters take half
      damage from ordinary weapons; some dodge "magic effect" items.
  A monster hits a character when d20 >= its to-hit number - character AC
      (a natural 20 always hits), once per attack it has.

Monsters strike at most one character per turn: one of the front two,
depending on which way they face and which quarter they stand in. Some
poison (giant spiders), paralyse (skeleton warriors... see the property
flags) or eat metal items (rust monsters). Killing a monster gives every
living character a share of its experience and drops what it carried.
"""

from __future__ import annotations
import games

import audio
from games import T
import rules
from monsters import POS_MIDDLE, Monster, block_distance, new_block, next_direction

# Strength bonuses to hit and to damage (strength 1-25, exceptional 18/xx)
_STR_EXT_LIMIT = (1, 51, 76, 91, 100)
_STR_HIT_EXT = (1, 2, 2, 2, 3)
_STR_HIT = (-4, -3, -3, -2, -2, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 3, 3, 4, 4, 5, 6, 7)
_STR_DMG_EXT = (3, 3, 4, 5, 6)
_STR_DMG = (-3, -2, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 2, 7, 8, 9, 10, 11, 12, 14)
_DEX_HIT = (-5, -4, -3, -2, -1, 0, 0, 0, 0, 0, 0, 1, 2, 2, 3, 3, 4, 4, 4)
# Fighting skill by class group: every n levels, m points better
_AC_HIT_LEVELS = (3, 2, 1, 3)
_AC_HIT_STEP = (2, 1, 1, 1)

ATTACK_FRAME_MS = 8 * 55          # each of the two attack frames shows 8 ticks
FLASH_MS = 55                     # a struck monster flashes white for a tick

MSG_LOST_ITEM = ("{} has lost her ", "{} has lost his ")
MSG_MIND_BLAST = "The party is hit with a psychic mind blast!"
# (our addition) The combat log: what the party's attacks do.
MSG_MELEE_MISS = "{} attacks. Misses."
MSG_MELEE_HIT = "{} hits the {} for {} hp."
MSG_MELEE_HIT_NO_DAMAGE = "{} hits the {}."
MSG_MISSILE_HIT = "{}'s {} hits the {} for {} hp."
MSG_MISSILE_MISS = "{}'s {} misses the {}."
MSG_SPELL_HIT = "Hits the {} for {} hp."
MSG_NO_DAMAGE = "{} hits the {}, but does no harm."
MSG_RESISTS_WEAPONS = " (it resists ordinary weapons)"
MSG_EVADES = "The {} evades the magic."
MSG_SPELL_RESISTED = "The {} resists the spell."
MSG_SPELL_HALF = "Hits the {} for {} hp (it resists, half)."
MSG_MONSTER_HITS = "The {} hits {} for {} hp."
MSG_MONSTER_MISSES = "The {} misses {}."
MSG_STONESKIN = "{}'s stoneskin stops the {}'s blow."
MSG_KILLS = "{} kills the {}. {} xp"
MSG_DIES = "The {} dies."
MSG_DUST = "The monster crumbles to dust!"      # (EOB2's _monsterDustStrings)
# calcMonsterDamage (EOB2): (damage flag, immunity flag) pairs that make it 0
_DAMAGE_IMMUNITY = ((0x01, 0x10), (0x02, 0x20), (0x80, 0x400), (0x20, 0x800), (0x40, 0x80), (0x400, 0x40))
COMBAT_LOG = True


def monster_name(game, m) -> str:
    sets = getattr(getattr(game.level, "info", None), "monster_sets", None) or []
    entry = sets[m.shape] if 0 <= m.shape < len(sets) else None
    if entry is None:
        return "monster"
    from games import T
    return T.MONSTER_NAMES.get(entry[1].upper(), entry[1].title())     # (trilogy build: each game's names)


MSG_XANATHAR = "\x06\x05Xanathar is slain!\x06\x0F"


SWORD_TYPES = (1, 2)                   # long sword, short sword (item types)
TYPE_BOW = 7

# (our addition) Missiles fired from a bow or sling do the launcher's damage
# (ScummVM's "AD&D rule enhancements"); False: the original's (an arrow 1d1).
LAUNCHER_DICE = True


def _strength_mod(c, table, ext_table) -> int:
    r = table[max(1, min(25, c.strength)) - 1]
    if c.strength_ext:
        for limit, mod in zip(_STR_EXT_LIMIT, ext_table):
            if c.strength_ext >= limit:
                r = mod
    return r


def str_hit_bonus(c) -> int:
    return _strength_mod(c, _STR_HIT, _STR_HIT_EXT)


def str_damage_bonus(c) -> int:
    return _strength_mod(c, _STR_DMG, _STR_DMG_EXT)


def dex_hit_bonus(c) -> int:
    return _DEX_HIT[max(1, min(19, c.dexterity)) - 1]


def is_magic_effect_item(item: int) -> bool:
    return 10 < item < 18


class Combat:
    def __init__(self, game):
        self.game = game
        self.pending_attacks: list = []      # [monster, ms left] while its swing shows
        self.flashing: list = []             # [monster, ms left, dies afterwards]

    # -- helpers --
    @property
    def world(self):
        return self.game.monsters

    @property
    def party_block(self) -> int:
        p = self.game.player
        return p.y * 32 + p.x

    def roll(self, times, pips, inc=0) -> int:
        return rules.roll_dice(self.game.rng, times, pips, inc)

    def visible_blocks(self) -> list:
        """Squares in the 18 view slots (as scene.py), for "can the party see it"."""
        from game import DELTAS
        from scene import SLOTS
        p = self.game.player
        fdx, fdy = DELTAS[p.facing]
        rdx, rdy = DELTAS[(p.facing + 1) % 4]
        out = []
        for lat, depth in SLOTS:
            bx, by = p.x + fdx * depth + rdx * lat, p.y + fdy * depth + rdy * lat
            lvl = self.game.level
            if not lvl.in_bounds(bx, by) and lvl.width == 32 and lvl.height == 32:
                b = (by * 32 + bx) & 0x3FF               # (as the view: past the edge, the other side)
                bx, by = b % 32, b // 32
            out.append(by * 32 + bx if lvl.in_bounds(bx, by) else None)
        return out

    def monster_visible(self, m: Monster) -> bool:
        return m.block in self.visible_blocks()

    def items(self):
        return self.game.items

    # -- the party attacks --
    def closest_monster(self, ci: int, block: int, facing: int | None = None) -> Monster | None:
        """Which monster in the square ahead a character's blow reaches
        (getClosestMonster): one in the middle, else the nearest quarter.
        (`facing`: the way to that square, for one beside or behind - our
        addition; the party's facing otherwise.)"""
        by_pos = {}
        for m in self.world.monsters:
            if m.block == block and block:
                by_pos[m.pos] = m
        if POS_MIDDLE in by_pos:
            return by_pos[POS_MIDDLE]
        base = ((self.game.player.facing if facing is None else facing) << 3) + ((ci & 1) << 2)
        for i in range(4):
            m = by_pos.get(T.MONSTER_PROXIMITY[base + i])
            if m is not None:
                return m
        return None

    def to_hit_target(self, ci: int, monster_ac: int) -> int:
        c = self.game.party[ci]
        level = c.levels[0] - 1
        group = rules.CLASS_SAVE_GROUP[c.cls]
        return (20 - ((level // _AC_HIT_LEVELS[group]) * _AC_HIT_STEP[group])) - monster_ac

    def character_hits(self, ci: int, m: Monster, item: int, melee: bool, weapon: int = 0) -> bool:
        """Does a character's attack connect? (characterAttackHitTest)
        (`weapon`: the bow or sling a missile came from.)"""
        if ci < 0:
            return True
        if m.flags & 0x20:
            return True
        it_type = self.game.items.items[item].type if item else 0
        # (our fix, as Eye of the Beholder 2: any weapon's magic adds to hit -
        #  EOB1 only counted item types 1-3, so a +3 dagger or mace hit no better)
        kind = (self.game.items.types[it_type].extra & 0x7F) if item else 0
        d = self.game.items.items[item].value if 1 <= kind <= 3 else 0
        c = self.game.party[ci]
        v2 = games.current().rules.combat_v2
        if v2 and (1 <= kind <= 3 or not item):       # (EOB2: some need a magic weapon)
            imm = m.kind.immunity_flags
            if (imm & 0x200 and d <= 0) or (imm & 0x1000 and d <= 1):
                return False
        d += str_hit_bonus(c) if melee else dex_hit_bonus(c)
        need = self.to_hit_target(ci, m.kind.armor_class) - d
        s = self.roll(1, 20)
        m.flags |= 1                               # it now knows who's fighting it
        if v2:                                     # (EOB2: party 0x8400 or the character's 0x1000)
            if self.game.party_effects & 0x8400 or c.effect_flags & 0x1000:
                s += 1
        else:
            if self.game.party_effects & 0x30:
                s += 1
            if c.effect_flags & rules.EFFECT_INVISIBLE:
                s += 1
        # (our fix, as the manual says and ScummVM's AD&D option: elves +1 to hit
        #  with swords and bows)
        if (c.race_sex >> 1) == 1 and (it_type in SWORD_TYPES or
                                      (weapon and self.game.items.items[weapon].type == TYPE_BOW)):
            s += 1
        s = max(1, min(20, s))
        return s >= need

    def monster_damage(self, m: Monster, ci: int, item: int, use_strength: bool, flags: int,
                       weapon: int = 0) -> int:
        """Damage of a weapon or missile against a monster (calcMonsterDamage).
        (Our addition, as ScummVM's AD&D rule enhancements: `weapon`, the bow
        or sling a missile was fired from - its dice are rolled and its bonus
        added; the original rolls the arrow's own 1d1. LAUNCHER_DICE.)"""
        items = self.game.items
        s = str_damage_bonus(self.game.party[ci]) if use_strength and ci >= 0 else 0
        if item:
            it = items.items[item]
            t = items.types[it.type]
            if LAUNCHER_DICE and weapon:
                t = items.types[items.items[weapon].type]
                s += items.items[weapon].value
            if m.kind.caps_flags & 1:                # large: large dice, small bonus
                s += self.roll(t.dmg_large[0], t.dmg_large[1], t.dmg_small[2])
            else:
                s += self.roll(*t.dmg_small)
            s += it.value
        else:
            s += self.roll(1, 2)                     # bare hands
        s = max(0, s)
        if (flags & 0x110) == 0x110 and not rules.damage_check_item_type(self.game, items.items[item].type):
            s = 1                                    # thrown things that aren't missiles
        self.last_note = None                        # (the combat log: why a blow did little or nothing)
        v2 = games.current().rules.combat_v2
        resists = m.kind.immunity_flags & 0x100 if v2 else m.kind.caps_flags & 4   # (EOB2: immunity 0x100)
        if flags & 0x100 and item and not items.types[items.items[item].type].allowed_classes & 4 \
                and resists:
            s >>= 1                                  # resists ordinary weapons
            self.last_note = "resists"
        if m.kind.immunity_flags & 0x2000:           # (EOB2's data only) weapons by their magic
            if flags & 0x100:
                value = items.items[item].value if item else 0
                if value < 3:
                    s >>= 2
                if value == 3:
                    s >>= 1
                if s == 0:
                    s = value
            else:
                s >>= 1
            self.last_note = "resists"
        if flags & 1 and self.roll(1, 100) < m.kind.damage_modifier_evade:
            s = 0
            self.last_note = "evades"
        if v2:                                       # (EOB2: kinds of damage it ignores)
            for f, imm in _DAMAGE_IMMUNITY:
                if flags & f and m.kind.immunity_flags & imm:
                    s = 0
                    self.last_note = "immune"
        return s

    def melee(self, ci: int, item: int, block: int | None = None, facing: int | None = None):
        """A front-rank character attacks the square ahead (or, our addition,
        `block` the way `facing` - beside or behind: actions.melee_reach).
        Returns (result, monster): result > 0 damage, -1 miss, -2 hit (no
        damage shown), or None, None when there's no monster there."""
        from actions import _block_ahead
        if block is None:
            block = _block_ahead(self.game)
        m = self.closest_monster(ci, block, facing)
        self.last_note = self.last_reason = None
        if m is None:
            return None, None
        if m.flags & 0x20:                           # held / turned: destroyed outright
            self.kill(m, True)
            if games.current().rules.combat_v2:
                self.game.show(MSG_DUST)
            return -2, None
        if not self.character_hits(ci, m, item, True):
            self.last_note = "miss"
            return -1, m
        flags = 0x100 | (1 if is_magic_effect_item(item) else 0)
        dmg = self.monster_damage(m, ci, item, True, flags)
        if dmg <= 0 and self.last_note != "evades":    # (the combat log: landed, did nothing)
            self.last_reason, self.last_note = self.last_note, "hit0"
        return dmg, m

    def log(self, text: str) -> None:
        if COMBAT_LOG:
            self.game.show(text)

    def damage_monster(self, m: Monster, damage: int, give_experience: bool, by: int | None = None,
                       line: str | None = None) -> None:
        """Take hit points off a monster (inflictMonsterDamage). A visible
        monster flashes; at 0 it dies (after the flash). (Our addition: the
        combat log - `line`, or for a spell's damage "Hits the ... for ...";
        `by`, who did it (the last caster otherwise), for "... kills the".)"""
        if by is None:
            by = getattr(self, "last_caster", None)
        self.log(line if line is not None else MSG_SPELL_HIT.format(monster_name(self.game, m), damage))
        m.killed_by = by
        m.hp -= damage
        m.flags = (m.flags & 0xF7) | 1                 # no longer afraid; fights back
        if m.kind.caps_flags & 0x2000:                 # (EOB2's data only) it explodes
            self.explode_monster(m)
            m.hp = 0
            self.kill(m, give_experience)
            return
        visible = self.monster_visible(m)
        if m.hp <= 0:
            if visible:
                m.flags |= 2
                self.flashing.append([m, FLASH_MS, give_experience])
                self.world.changes += 1
            else:
                self.kill(m, give_experience)
            return
        if visible:
            m.flags |= 2
            self.flashing.append([m, FLASH_MS, None])
            self.world.changes += 1
        if block_distance(m.block, self.party_block) < 4:
            m.dest = self.party_block

    def explode_monster(self, m: Monster) -> None:
        """explodeMonster: within a square of the party the blast is on the party
        (6d6 each, a save for half); otherwise on its own square."""
        import magic
        m.flags |= 2
        party = self.party_block
        if block_distance(m.block, party) < 2:
            magic.explode(self.game, party, 2)
            for ci in range(len(self.game.party)):
                rules.calc_and_inflict_damage(self.game, ci, 6, 6, 0, flags=8, save_type=1, save_effect=0)
        else:
            magic.explode(self.game, m.block, 2)
        m.flags &= ~2

    def kill(self, m: Monster, give_experience: bool) -> None:
        """A monster dies: drops its items, gives experience (killMonster)."""
        m.hp = -1
        self.game.total_kills = getattr(self.game, "total_kills", 0) + 1
        pos = self.roll(1, 4, -1) if m.pos == POS_MIDDLE else m.pos
        items = self.game.items
        if items is not None:
            if m.rand_item and self.roll(1, 10 if games.current().rules.combat_v2 else 2) == 1:
                new = items.duplicate(m.rand_item)
                if new:
                    items.place(new, m.block, pos)
            if m.fixed_item:
                new = items.duplicate(m.fixed_item)
                if new:
                    items.place(new, m.block, pos)
        name = monster_name(self.game, m)
        if give_experience:
            living = [c for c in self.game.party if rules.test_character(c, 3)]
            share = rules._div(m.kind.experience, len(living)) if living else 0
            by = getattr(m, "killed_by", None)
            if by is not None and 0 <= by < len(self.game.party):
                self.log(MSG_KILLS.format(self.game.party[by].name, name, share))
            else:
                self.log(MSG_DIES.format(name) + (f" {share} xp" if share else ""))
            rules.increase_party_experience(self.game, m.kind.experience)
        else:
            self.log(MSG_DIES.format(name))
        m.flags &= ~2
        self.world.changes += 1
        if not games.current().kill_monster_extra(self.game, m):   # (killMonsterExtra: it stays)
            return
        mover = getattr(self.game, "mover", None)
        if mover is not None:
            mover.place(m, 0)                     # (placeMonster(m, 0): EOB2 runs the square's 0x400 script)
        else:
            m.block = 0
        if m.mode == 8:
            self.update_attacking_monster_flags()

    def update_attacking_monster_flags(self) -> None:
        last = None
        for m in self.world.monsters:
            if m.mode == 8:
                m.mode, m.dest = 0, self.party_block
                last = m
        if last is not None:
            if last.type == 7:
                self.game.flags[17] |= 4
            elif last.type == 12:
                self.game.flags[17] |= 0x800

    # -- missiles --
    def flying_hits(self, fo, block: int, pos: int) -> bool:
        """Does a flying object hit something here? (updateFlyingObjectHitTest)"""
        party = self.party_block
        here = [m for m in self.world.monsters
                if m.block == block and block and (m.pos == pos or m.pos == POS_MIDDLE)]
        has_monsters = self.world.count(block) > 0
        if fo.starting and (block != party or fo.attacker >= 0) and (not has_monsters or fo.attacker < 0):
            return False
        if fo.magic >= 0:                            # a spell: its own effect
            import magic
            return magic.hit(self.game, fo) if fo.callback else False
        if has_monsters:
            for m in here:
                if self.flying_hits_monster(fo, m):
                    return True
            return False
        if block == party and not fo.thrown_by_party:
            return rules.flying_object_hits_party(self.game, fo.item, fo.direction)
        return False

    def flying_hits_monster(self, fo, m: Monster) -> bool:
        party = self.game.party
        who = party[fo.attacker].name if 0 <= fo.attacker < len(party) else None
        what = self.game.items.name(fo.item).lower() if self.game.items is not None and fo.item else "missile"
        if fo.attacker >= 0 and not self.character_hits(fo.attacker, m, fo.item, False, fo.weapon):
            if who:
                self.log(MSG_MISSILE_MISS.format(who, what, monster_name(self.game, m)))
            return False
        flags = 0x110 if fo.attacker < 0 else 0x910
        dmg = self.monster_damage(m, fo.attacker, fo.item, False, flags, fo.weapon)
        name = monster_name(self.game, m)
        if dmg <= 0 and who:
            self.log(MSG_EVADES.format(name) if self.last_note == "evades"
                     else MSG_NO_DAMAGE.format(f"{who}'s {what}", name)
                     + (MSG_RESISTS_WEAPONS if self.last_note == "resists" else ""))
        if dmg > 0:
            if who:
                self.game.hitfx.hit(id(m), dmg, True)      # (our addition)
            line = (MSG_MISSILE_HIT.format(who, what, name, dmg)
                    + (MSG_RESISTS_WEAPONS if self.last_note == "resists" else "")) if who else None
            self.damage_monster(m, dmg, bool(flags & 0x800), fo.attacker if who else -1,
                                line if line else MSG_SPELL_HIT.format(monster_name(self.game, m), dmg))
        return True

    # -- monsters attack --
    def monster_close_attack(self, m: Monster) -> None:
        """Called by the mover when a monster swings at the party. If the
        party is looking straight at it, show the two attack frames first."""
        if m.block == self.visible_blocks()[13]:
            if m.type == 4:                          # (the others growl a frame later)
                audio.here(self.game, audio.monster_sound(self.game, m, True))
            m.attack_frame = -2
            self.pending_attacks.append([m, ATTACK_FRAME_MS])
            self.world.changes += 1
        else:
            audio.here(self.game, audio.monster_sound(self.game, m, True))
            self.resolve_attack(m)

    def resolve_attack(self, m: Monster) -> None:
        """One character in reach takes the monster's blows (monsterCloseAttack)."""
        party = self.game.party
        kind = m.kind
        first = T.MONSTER_ATTACK_ROW[(self.game.player.facing << 2) + m.dir] * 12
        v = self.roll(1, 2, -1) if m.pos == POS_MIDDLE else T.MONSTER_ATTACK_SIDE[(m.dir << 2) + m.pos]
        if not v:
            first += 6
        for i in range(first, first + 6):
            ci = T.MONSTER_ATTACK_ORDER[i]
            if ci >= len(party) or not rules.test_character(party[ci], 3):
                continue
            c = party[ci]
            if c.effect_flags & 0x140 and self.roll(1, 20) >= 5:
                continue                             # can't see an invisible character
            dmg, landed, stopped = 0, False, False
            for a in range(kind.attacks):
                if not self.monster_hits(m, ci):
                    continue
                landed = True
                times, pips, base = kind.damage[a]
                dmg += self.roll(times, pips, base)
                if c.effects_remainder[1]:
                    c.effects_remainder[1] -= 1
                    if c.effects_remainder[1]:
                        dmg, stopped = 0, True
            name = monster_name(self.game, m)          # (the combat log: our addition)
            if dmg > 0:
                self.log(MSG_MONSTER_HITS.format(name, c.name, dmg))
            elif stopped:
                self.log(MSG_STONESKIN.format(c.name, name))
            elif not landed:
                self.log(MSG_MONSTER_MISSES.format(name, c.name))
            if dmg > 0:
                if kind.caps_flags & 0x80 and self.roll(1, 4, -1) != 3:
                    self.rust_item(ci)
                rules.inflict_damage(self.game, ci, dmg)
                if kind.caps_flags & 0x10:
                    rules.status_attack(self.game, ci, rules.FLAG_POISONED, "poisoned", 0, 1,
                                        rules.EVT_POISON, True, source=m)
                    c.effect_flags &= ~rules.EFFECT_SLOW_POISON
                if kind.caps_flags & 0x20:
                    rules.status_attack(self.game, ci, rules.FLAG_PARALYSED, "paralyzed", 2, 5,
                                        rules.EVT_PARALYSIS, True, source=m)
                if kind.caps_flags & 0x8000:          # (EOB2's data only) turns to stone
                    rules.status_attack(self.game, ci, rules.FLAG_PETRIFIED, "PETRIFIED", 2, 0, 0, True, source=m)
            if not kind.caps_flags & 0x4000:          # (EOB2's data only: 0x4000 strikes on)
                return

    def monster_hits(self, m: Monster, ci: int) -> bool:
        c = self.game.party[ci]
        r = self.roll(1, 20)
        if r != 20:
            if c.effect_flags & 0x800:               # protection from evil
                r -= 2
            if c.effect_flags & 0x10:                # blur
                r -= 2
            if self.game.party_effects & 0x8000:     # prayer
                r -= 1
        return r == 20 or r >= m.kind.hit_chance - c.armor_class

    def rust_item(self, ci: int) -> None:
        """A rust monster eats a metal item somewhere in the inventory."""
        c = self.game.party[ci]
        items = self.game.items
        slot = self.roll(1, 27, -1)
        for _ in range(27):
            item = c.inventory[slot]
            if item and items.types[items.items[item].type].extra & 0x80:
                c.inventory[slot] = 0
                items.changes += 1
                self.game.show(MSG_LOST_ITEM[(c.race_sex & 1) ^ 1].format(c.name)
                               + self.game.item_name(item) + ".")
                import inventory
                inventory.recalc_armor_class(self.game, ci)
                return
            slot = (slot + 1) % 27

    def try_ranged_attack(self, m: Monster) -> bool:
        """Monsters with a ranged attack use it when the party is straight
        ahead within three squares, with nothing in between, at most every
        fifth turn (updateMonsterTryDistanceAttack). Spell attacks wait for
        spells; those monsters fight hand to hand meanwhile."""
        kind = m.kind
        if games.current().rules.monsters_v2:
            return self._try_ranged_v2(m)
        if not m.ranged_attacks or not kind.caps_flags & 0x40:
            return False
        if m.steps_till_ranged < 5:
            m.steps_till_ranged += 1
            return False
        if not self._clear_shot(m):
            return False
        if m.type == 15:                             # throws an object (template item 60)
            items = self.game.items
            item = items.duplicate(60) if items else 0
            if item and not self.game.launch(item, m.block, m.pos & 3, m.dir, by_party=False):
                items.free(item)
        elif m.type == 17:                           # mind flayer: mind blast
            audio.env_sound(self.game, 83, m.block)
            self.game.show(MSG_MIND_BLAST)
            for ci in range(len(self.game.party)):
                rules.status_attack(self.game, ci, rules.FLAG_PARALYSED, "paralyzed", 1, 5,
                                    rules.EVT_PARALYSIS, True, source=m)
        else:
            import magic
            if not magic.monster_ranged_spell(self.game, m):
                return False
        if m.ranged_attacks != 255:
            m.ranged_attacks -= 1
        m.steps_till_ranged = 0
        return True

    def _clear_shot(self, m: Monster) -> bool:
        """The party straight ahead within three squares, with open sides and
        no monsters between (updateMonsterTryDistanceAttack)."""
        party = self.party_block
        if block_distance(m.block, party) > 3 or next_direction(m.block, party) != (m.dir << 1):
            return False
        mover = self.game.mover
        d = m.dir
        bl = new_block(m.block, d)
        while bl != party:
            if not mover.wall_flags(bl, d ^ 2) & 3 or self.world.count(bl):
                return False
            bl = new_block(bl, d)
        return True

    def _try_ranged_v2(self, m: Monster) -> bool:
        """(trilogy build) EOB2's updateMonsterTryDistanceAttack: any monster with
        ranged attacks left; when 1d3 is more than its steps since the last, it
        waits a step. Its weapon: in turn (mode 1), at random (mode 2) or the
        first. Below 0 an item template it throws; 20 the mind blast; 0-19 a
        spell (step E5: magic.monster_spell_v2).
        (Our fix: an empty weapon list is no attack - the original rolls 1d0.)"""
        kind = m.kind
        if not m.ranged_attacks:
            return False
        if self.roll(1, 3) > m.steps_till_ranged:
            m.steps_till_ranged += 1
            return False
        if not self._clear_shot(m):
            return False
        weapons = kind.remote_weapons
        if not weapons:
            return False
        n = len(weapons)
        cw = 0
        if kind.remote_weapon_change_mode == 1:
            cw = m.cur_ranged_weapon % n
            m.cur_ranged_weapon = 0 if cw + 1 == n else cw + 1
        elif kind.remote_weapon_change_mode == 2:
            cw = self.roll(1, n, -1)
        s = weapons[cw]
        game = self.game
        if s >= 0:
            if s < 20:
                import magic
                if not magic.monster_spell_v2(game, m, s):
                    return False
            elif s == 20:                            # the mind flayers' blast
                audio.env_sound(game, 103, m.block)
                game.show(MSG_MIND_BLAST)
                for ci in range(len(game.party)):
                    rules.status_attack(game, ci, rules.FLAG_PARALYSED, "paralyzed", 1, 5,
                                        rules.EVT_PARALYSIS, True, source=m)
        else:
            items = game.items
            item = items.duplicate(-s) if items is not None else 0
            if item and not game.launch(item, m.block, m.pos & 3, m.dir, by_party=False):
                items.free(item)
        if m.ranged_attacks != 255:
            m.ranged_attacks -= 1
        m.steps_till_ranged = 0
        return True

    # -- time --
    def update(self, dt_ms: int) -> None:
        """Run the attack animations and the hit flashes."""
        for entry in list(self.pending_attacks):
            m = entry[0]
            entry[1] -= dt_ms
            if entry[1] > 0:
                continue
            if m.attack_frame == -2 and m.hp > 0:
                m.attack_frame = -1
                if m.type != 4:
                    audio.here(self.game, audio.monster_sound(self.game, m, True))
                entry[1] += ATTACK_FRAME_MS
                self.world.changes += 1
                continue
            self.pending_attacks.remove(entry)
            m.attack_frame = 0
            if m.hp > 0 and m.block:
                self.resolve_attack(m)
                m.anim_step ^= 1
            self.world.changes += 1
        for entry in list(self.flashing):
            entry[1] -= dt_ms
            if entry[1] > 0:
                continue
            self.flashing.remove(entry)
            m, _, dies = entry
            m.flags &= ~2
            self.world.changes += 1
            if dies is not None and m.block:
                self.kill(m, dies)

    def check_flying(self) -> None:
        """After monsters or the party move, missiles already in a square
        may now hit something there (checkFlyingObjects)."""
        for fo in list(self.game.flying):
            if self.flying_hits(fo, fo.block, fo.pos):
                self.game._end_flight(fo)

    def free_a_slot(self) -> None:
        """When every monster place is taken, the original quietly removes a
        monster far from the party (with experience), so level scripts can
        still summon new ones (updateScriptTimersExtra)."""
        world = self.world
        if any(m.hp <= 0 for m in world.monsters[1:]):
            return
        for m in world.monsters[1:]:
            if block_distance(m.block, self.party_block) > 3:
                self.kill(m, True)
                return
