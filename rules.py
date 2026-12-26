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
rules.py - The AD&D rules that happen *to* characters: dice, experience and
levels, healing, damage and death, hunger.

These follow the original EOB1 (as reconstructed by ScummVM, without its
optional "AD&D rule enhancements"), so a trap does exactly what it did in
1991. Everything takes the Game, so it can print messages, and `ci` is a
character's place in the party (0-5).

Hit points work like this: at 0 or below a character is unconscious (the
face gets a grid over it and the hands can't be used); at -10 the
character is dead.
"""

from __future__ import annotations

import audio
import party
from party import CLASS_TYPES, EXPERIENCE_TABLES, SLOTS_RINGS

# Hit dice per class type (fighter, mage, cleric, thief, paladin, ranger),
# then the last level that still rolls a die, then the fixed hit points per
# level after that.
HP_INCREMENT = (10, 4, 8, 6, 10, 10,
                9, 10, 9, 10, 9, 9,
                3, 1, 2, 2, 3, 3)
# How many classes each class code has (multi-class characters split
# their experience and hit points).
NUM_CLASSES = (1, 1, 1, 1, 1, 1, 2, 2, 2, 3, 2, 2, 3, 2, 2)
# Hit point bonus per level from constitution 0-24.
HP_CON_MOD = (-1, -3, -2, -2, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 6, 6, 7, 7)

TYPE_RING = 47
RING_SUSTENANCE = 2        # ring values (the ring's "value" says which ring it is)
RING_FEATHER_FALL = 3

# Damage flags (as in the original)
DMG_FALL = 0x004           # a fall: a ring of feather fall saves you
DMG_FLYING = 0x010         # hit by a flying object
DMG_ITEM = 0x100           # damage dice come from an item
DMG_POISON = 0x400         # poison working (slow poison stops it)

# Character flags (besides bit 0, "in the party")
FLAG_POISONED, FLAG_PARALYSED, FLAG_PETRIFIED = 0x02, 0x04, 0x08
# Effect flags
EFFECT_INVISIBLE = 0x40
EFFECT_SLOW_POISON = 0x2000
EFFECT_SPEED = 0x10000

# Character timer events (the original's numbering; negative = a spell
# running out, which comes with spells)
EVT_SLOT0_ENABLE, EVT_SLOT1_ENABLE = 0, 1          # end of a short "can't" pause
EVT_SLOT0_STATUS, EVT_SLOT1_STATUS = 2, 3          # status text goes, hand still resting
EVT_SLOT0_READY, EVT_SLOT1_READY = 4, 5            # hand usable again
EVT_SPLAT = 6
EVT_STRENGTH = 7
EVT_POISON = 8
EVT_PARALYSIS = 9
EVT_SPEED = 12

POISON_TICKS = 546          # poison bites every 546 ticks (about 30 s)

MSG_POISON_HURTS = "{} feels the effects of poison!"
MSG_STRENGTH_ENDS = "{} no longer has giant strength."
MSG_PARALYSIS_ENDS = "{} is no longer paralyzed!"
MSG_STATUS = "{} is {}!"
MSG_EFFECT_ENDS = "{}'s {} spell expires."

SPLAT_TICKS = 18           # how long the red damage splat stays up

MSG_LEVEL_GAIN = "\x06\x01{} has gained a level of experience.\x06\x0F"


def _div(a: int, b: int) -> int:
    """C-style division (rounds towards zero)."""
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b > 0) else -q


def roll_dice(rng, times: int, pips: int, inc: int = 0) -> int:
    """`times` dice of `pips` sides, plus `inc` (rollDice)."""
    if times <= 0 or pips <= 0:
        return inc
    return sum(rng.randint(1, pips) for _ in range(times)) + inc


def test_character(c, flags: int) -> bool:
    """The original's testCharacter. Flag bits:
    1 in the party, 2 not dead (hp > -10, not paralysed), 4 conscious
    (hp > 0, not paralysed), 8 not paralysed or petrified, 0x10 not
    poisoned, 0x20 not paralysed, 0x40 not starving."""
    if c is None:
        return False
    ok = True
    if flags & 0x01:
        ok &= bool(c.flags & 1)
    if flags & 0x02:
        ok &= not (c.hp <= -10 or c.flags & 8)
    if flags & 0x04:
        ok &= not (c.hp <= 0 or c.flags & 8)
    if flags & 0x08:
        ok &= not (c.flags & 12)
    if flags & 0x20:
        ok &= not (c.flags & 4)
    if flags & 0x10:
        ok &= not (c.flags & 2)
    if flags & 0x40:
        ok &= c.food > 0
    return ok


def _char(game, ci: int):
    return game.party[ci] if 0 <= ci < len(game.party) else None


def has_ring(game, ci: int, value: int) -> bool:
    """Is the character wearing a ring of this kind? (checkInventoryForRings)"""
    c = game.party[ci]
    for slot in SLOTS_RINGS:
        item = c.inventory[slot]
        if item and game.items:
            it = game.items.items[item]
            if it.type == TYPE_RING and it.value == value:
                return True
    return False


# --- Healing ----------------------------------------------------------------------------

def modify_hit_points(game, ci: int, points: int) -> None:
    """Add (or take away) hit points, never above the maximum. Only for
    living characters. (modifyCharacterHitpoints)"""
    c = _char(game, ci)
    if not test_character(c, 3):
        return
    c.hp = min(c.hp + points, c.hp_max)


# --- Experience and levels ------------------------------------------------------------

def required_experience(cls: int, index: int, level: int) -> int | None:
    """Experience needed to reach `level` in the class's `index`-th class
    type, or None when that's beyond the table (getRequiredExperience)."""
    t = CLASS_TYPES[cls][index]
    if t < 0:
        return None
    table = EXPERIENCE_TABLES[t]
    return table[level - 1] if 1 <= level <= len(table) else None


def increase_party_experience(game, points: int) -> None:
    """Share experience among the living characters (increasePartyExperience)."""
    living = [i for i, c in enumerate(game.party) if test_character(c, 3)]
    if not living:
        return
    share = _div(points, len(living))
    for ci in living:
        increase_character_experience(game, ci, share)


def increase_character_experience(game, ci: int, points: int) -> None:
    """A multi-class character splits the experience between the classes.
    Each class that reaches its next level goes up one."""
    c = game.party[ci]
    points = _div(points, NUM_CLASSES[c.cls])
    for i in range(3):
        if CLASS_TYPES[c.cls][i] < 0:
            continue
        c.experience[i] = max(0, c.experience[i] + points)
        need = required_experience(c.cls, i, c.levels[i] + 1)
        if need is not None and c.experience[i] >= need:
            increase_character_level(game, ci, i)


def con_hp_modifier(cls: int, constitution: int) -> int:
    """Constitution's hit point bonus; above +2 only for warriors."""
    res = HP_CON_MOD[max(0, min(24, constitution))]
    if res <= 2 or party.CLASS_FLAGS[cls] & 0x31:
        return res
    return 2


def level_hit_points(c, index: int, roll: int) -> int:
    """Hit points gained by a level (generateCharacterHitpointsByLevel):
    a hit die up to the class's "name level", a fixed amount after, plus
    the constitution bonus; shared out among the classes; at least 1."""
    t = CLASS_TYPES[c.cls][index]
    if c.levels[index] <= (HP_INCREMENT[6 + t] if t >= 0 else 0):
        hp = roll
    else:
        hp = HP_INCREMENT[12 + t] if t >= 0 else 0
    hp += con_hp_modifier(c.cls, c.constitution)
    n = NUM_CLASSES[c.cls]
    if n > 1 and hp >= 0:
        # (our fix, as ScummVM's AD&D option: what dividing among the classes
        #  leaves over is kept for the next level - the original lost it each time)
        total = hp + getattr(c, "hp_carry", 0)
        hp, c.hp_carry = divmod(total, n)
    else:
        hp = _div(hp, n)
    return max(1, hp)


def increase_character_level(game, ci: int, index: int) -> None:
    """Up one level in a class: roll for hit points, tell the player.
    (increaseCharacterLevel)"""
    c = game.party[ci]
    c.levels[index] += 1
    t = CLASS_TYPES[c.cls][index]
    roll = roll_dice(game.rng, 1, HP_INCREMENT[t] if t >= 0 else 1)
    gain = level_hit_points(c, index, roll)
    c.hp += gain
    c.hp_max += gain
    import games
    game.show(games.text("MSG_LEVEL_GAIN", MSG_LEVEL_GAIN).format(c.name))
    audio.play(23)


# --- Damage and death -----------------------------------------------------------------

def damage_check_item_type(game, item_type: int) -> bool:
    """Only missiles use their damage dice when they hit as thrown objects;
    anything else does 1 point. (Our fix, as ScummVM's AD&D option: the
    original counted bows and slings too - a thrown bow did its d6.)"""
    kind = game.items.types[item_type].extra & 0x7F
    return kind == 2


def item_damage(game, item: int) -> int:
    """Damage of a thrown or fired item against a small target (as used on
    the party): the type's dice plus the item's enchantment.
    (calcDamageModifers, with no strength bonus)"""
    if not item:
        return roll_dice(game.rng, 1, 2)
    it = game.items.items[item]
    dice, pips, inc = game.items.types[it.type].dmg_small
    s = roll_dice(game.rng, dice, pips, inc) + it.value
    return max(0, s)


def character_damage(game, ci: int, times: int, item_or_pips: int, base: int, flags: int,
                     save_type: int = 5, save_effect: int = 3) -> int:
    """How much damage something does to a character (calcCharacterDamage).
    Traps allow no saving throw (type 5); spells may: effect 3 cancels the
    damage, 0 and 1 halve it."""
    if flags & DMG_ITEM:
        s = item_damage(game, item_or_pips)
    else:
        s = roll_dice(game.rng, times, item_or_pips, base)
    if save_type != 5 and saving_throw(game, ci, save_type):
        s = 0 if save_effect == 3 else (s >> 1 if save_effect in (0, 1) else s)
    if flags & (DMG_ITEM | DMG_FLYING) == DMG_ITEM | DMG_FLYING:
        if not damage_check_item_type(game, game.items.items[item_or_pips].type):
            s = 1
    if flags & DMG_FALL and has_ring(game, ci, RING_FEATHER_FALL):
        s = 0
    if flags & DMG_POISON:
        if game.party[ci].effect_flags & EFFECT_SLOW_POISON:
            s = 0
        else:
            game.show(MSG_POISON_HURTS.format(game.party[ci].name))
    return s


def inflict_damage(game, ci: int, damage: int) -> None:
    """Take hit points off a living character; at -10 the character dies.
    Shows the red splat with the number for 18 ticks. (inflictCharacterDamage)"""
    c = _char(game, ci)
    if not test_character(c, 3):
        return
    if getattr(game, "god_mode", False):               # (testing: nothing hurts)
        return
    if c.effects_remainder[3]:                         # aid's extra hit points go first
        c.effects_remainder[3] = max(0, c.effects_remainder[3] - damage)
    c.hp -= damage
    c.damage_taken = damage
    if c.hp > -10:
        audio.play(21)                                 # ouch
    else:
        audio.play(22)                                 # death
    if c.hp <= -10:
        c.hp = -10
        c.flags &= 1           # dead: poison, paralysis and so on no longer matter
        c.food = 0
        remove_all_effects(game, ci)
    if c.effects_remainder[0]:                         # the armor spell wears through
        c.effects_remainder[0] = max(0, c.effects_remainder[0] - damage)
        if not c.effects_remainder[0]:
            remove_effect(game, ci, 1)
    book = getattr(game, "book", None)
    if c.hp <= 0 and book is not None and book.char == ci:
        game.book = None
    set_char_timer(game, ci, SPLAT_TICKS, EVT_SPLAT)
    game.on_character_damaged(ci)


def calc_and_inflict_damage(game, ci: int, times: int, item_or_pips: int, base: int, flags: int = 0,
                            save_type: int = 5, save_effect: int = 3) -> int:
    dmg = character_damage(game, ci, times, item_or_pips, base, flags, save_type, save_effect)
    if dmg:
        inflict_damage(game, ci, dmg)
    return dmg


# --- Character timers ------------------------------------------------------------------

def set_char_timer(game, ci: int, ticks: int, event: int, replace: bool = True) -> None:
    """Start (or restart) one of a character's ten timers (setCharEventTimer).
    With `replace`, a running timer for the same event is reset instead of
    starting a second one."""
    c = game.party[ci]
    ms = max(1, ticks * game.TICK_MS)
    slot = -1
    if replace:
        for i in range(10):
            if c.events[i] == event and c.timers[i]:
                slot = i
                break
    if slot < 0:
        slot = next((i for i in range(10) if not c.timers[i]), 0)
    c.timers[slot] = ms
    c.events[slot] = event


def delete_char_timer(game, ci: int, event: int) -> None:
    c = game.party[ci]
    for i in range(10):
        if c.events[i] == event:
            c.events[i] = 0
            c.timers[i] = 0


HAND_REST_EVENTS = ((0, 2, 4), (1, 3, 5))     # a hand's events while it rests


def free_stuck_rests(c) -> None:
    """(our addition) A hand or the spellbook resting with no timer left to end it is ready
    (an old save, a timer lost - EOB2's dispel, death, stone, all ten timers in use)."""
    pending = {c.events[i] for i in range(10) if c.timers[i]}
    for hand, evts in enumerate(HAND_REST_EVENTS):
        if c.disabled_slots & (1 << hand) and not pending.intersection(evts):
            c.disabled_slots &= ~(1 << hand)
            c.slot_status[hand] = 0
    if c.disabled_slots & 4 and EVT_BOOK_READY_ not in pending:
        c.disabled_slots &= ~4


def update_char_timers(game, dt_ms: int) -> None:
    """Count the timers down and do what they're for (timerSpecialCharacterUpdate)."""
    for ci, c in enumerate(game.party):
        if not c.flags & 1:
            continue
        if c.disabled_slots & 7:
            free_stuck_rests(c)
        for i in range(10):
            if not c.timers[i]:
                continue
            c.timers[i] -= dt_ms
            if c.timers[i] > 0:
                continue
            c.timers[i] = 0
            _char_event(game, ci, c.events[i])


def set_weapon_slot_status(c, mode: int, slot: int) -> None:
    """mode 0/2: the hand's rest is over - ready; all modes clear its status text
    (setWeaponSlotStatus). (The original flips the bit; a rest's end then turned a hand
    already ready - a loaded game's, one freed below - to resting for good.)"""
    if mode in (0, 2):
        c.disabled_slots &= ~(1 << slot)
    elif mode != 1:
        return
    c.slot_status[slot] = 0


HAND_STATUS_TICKS = 18           # a used hand shows its result this long ...
HAND_REST_TICKS, HAND_REST_TICKS_HASTED = 36, 9     # ... then rests this long
BOOK_REST_TICKS, EVT_BOOK_READY_ = 72, 11            # (spells.py: the book after a cast)


def hand_cooldown(c, hand: int, tick_ms: int = 55) -> float | None:
    """(our addition, for the enhanced graphics' cooldown sweep) How much of
    a hand's rest after use is still to go, 0..1 (of the whole: result
    shown, then greyed out), or None if it isn't resting on a timer."""
    rest = (HAND_REST_TICKS_HASTED if c.effect_flags & EFFECT_SPEED else HAND_REST_TICKS) * tick_ms
    whole = HAND_STATUS_TICKS * tick_ms + rest
    for i in range(10):
        if not c.timers[i]:
            continue
        if c.events[i] == hand + 2:
            return min(1.0, (c.timers[i] + rest) / whole)
        if c.events[i] == hand + 4:
            return min(1.0, c.timers[i] / whole)
    return None


def book_cooldown(c, tick_ms: int = 55) -> float | None:
    """(our addition) How much of the spellbook's rest after a cast is to go."""
    for i in range(10):
        if c.timers[i] and c.events[i] == EVT_BOOK_READY_:
            return min(1.0, c.timers[i] / (BOOK_REST_TICKS * tick_ms))
    return None


def _char_event(game, ci: int, evt: int) -> None:
    c = game.party[ci]
    if evt < 0:
        remove_effect(game, ci, -evt, warn=True)
    elif evt in (2, 3):
        set_char_timer(game, ci, 9 if c.effect_flags & EFFECT_SPEED else 36, evt + 2)
        set_weapon_slot_status(c, evt // 2, evt & 1)
    elif evt in (0, 1, 4, 5):
        set_weapon_slot_status(c, evt // 2, evt & 1)
    elif evt == EVT_SPLAT:
        c.damage_taken = 0
    elif evt == EVT_STRENGTH:
        game.show(MSG_STRENGTH_ENDS.format(c.name))
        c.strength, c.strength_ext = c.strength_max, c.strength_ext_max
    elif evt == EVT_POISON:
        if c.flags & FLAG_POISONED:
            calc_and_inflict_damage(game, ci, 0, 0, 5, DMG_POISON)
            set_char_timer(game, ci, POISON_TICKS, EVT_POISON)
    elif evt == EVT_PARALYSIS:
        if c.flags & FLAG_PARALYSED:
            game.show(MSG_PARALYSIS_ENDS.format(c.name))
            c.flags &= ~FLAG_PARALYSED
    elif evt == 11:                                  # the spellbook can be used again
        c.disabled_slots &= ~4
    elif evt == EVT_SPEED:
        # (The original clears 0x1000 here and leaves the speed flag on for
        # good - a slip; the potion is meant to wear off.)
        c.effect_flags &= ~(0x1000 | EFFECT_SPEED)


# --- Effects and conditions -------------------------------------------------------------

def remove_effect(game, ci: int, spell: int, warn: bool = True) -> None:
    """A spell's effect ends on a character (removeCharacterEffect), with
    the original's "X's <spell> spell expires." message."""
    import spells
    c = game.party[ci]
    s = spells.SPELLS[spell] if 0 <= spell < len(spells.SPELLS) else None
    if warn and s is not None and s.name:
        game.warn(MSG_EFFECT_ENDS.format(c.name, s.name))
    spells.end_effect(game, ci, spell)


def remove_all_effects(game, ci: int) -> None:
    c = game.party[ci]
    c.effect_flags = 0
    c.effects_remainder = [0] * 4
    for i in range(10):
        if c.events[i] < 0:
            remove_effect(game, ci, -c.events[i], warn=False)
        c.timers[i] = 0
        c.events[i] = 0
    free_stuck_rests(c)          # (our addition: the hands' and book's rests went with their timers)
    if game.items is not None:
        import inventory
        inventory.recalc_armor_class(game, ci)


def neutralize_poison(game, ci: int) -> None:
    c = game.party[ci]
    c.flags &= ~FLAG_POISONED
    c.effect_flags &= ~EFFECT_SLOW_POISON
    delete_char_timer(game, ci, -34)


# Saving throws: per class group (warrior, wizard, priest, rogue, and two
# more for paladins/rangers) a table of target numbers by level and type
# (0 poison/death, 1 rod/wand, 2 petrify, 3 breath, 4 spell).
_SAVE_T1 = (16, 14, 13, 11, 10, 8, 7, 5, 4, 3, 18, 16, 15, 13, 12, 10, 9, 7, 6, 5,
            17, 15, 14, 12, 11, 9, 8, 6, 5, 4, 20, 17, 16, 13, 12, 9, 8, 5, 4, 4,
            19, 17, 16, 14, 13, 11, 10, 8, 7, 6)
_SAVE_T2 = (14, 13, 11, 10, 8, 11, 9, 7, 5, 3, 13, 11, 9, 7, 5, 15, 13, 11, 9, 7,
            12, 10, 8, 6, 4)
_SAVE_T3 = (10, 9, 7, 6, 5, 4, 2, 14, 13, 11, 10, 9, 8, 6, 13, 12, 10, 9, 8, 7, 5,
            16, 15, 13, 12, 11, 10, 8, 15, 14, 12, 11, 10, 9, 7)
_SAVE_T4 = (13, 12, 11, 10, 9, 8, 14, 12, 10, 8, 6, 7, 12, 11, 10, 9, 8, 4, 16, 15,
            14, 13, 12, 11, 15, 13, 11, 9, 7, 5)
SAVE_TABLES = (_SAVE_T1, _SAVE_T2, _SAVE_T3, _SAVE_T4, _SAVE_T1, _SAVE_T1)
SAVE_LEVEL_MAX = (17, 21, 19, 21, 17, 17)
SAVE_LEVEL_DIV = (2, 5, 3, 4, 2, 2)
SAVE_TYPE_STRIDE = (10, 5, 7, 6, 10, 10)
# Which saving-throw table each class code uses.
CLASS_SAVE_GROUP = (0, 0, 0, 1, 2, 3, 0, 0, 0, 0, 3, 2, 0, 0, 2)
_CON_SAVE_BONUS = (0, 0, 0, 0, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 4, 4, 4, 4, 5, 5)


def save_target(group: int, level: int, type_: int) -> int:
    level = min(level, SAVE_LEVEL_MAX[group]) // SAVE_LEVEL_DIV[group]
    return SAVE_TABLES[group][level + SAVE_TYPE_STRIDE[group] * type_]


def saving_throw(game, ci: int, type_: int) -> bool:
    """Does the character resist? Dwarves and halflings (and gnomes, a bit
    less) get a constitution bonus against poison, wands and spells.
    (specialAttackSavingThrow / trySavingThrow)"""
    if type_ == 5:
        return False
    c = game.party[ci]
    s = save_target(CLASS_SAVE_GROUP[c.cls], c.levels[0], type_)
    race = c.race_sex >> 1
    if (race in (3, 5) and type_ in (4, 1, 0)) or (race == 4 and type_ in (4, 1)):
        s -= _CON_SAVE_BONUS[max(0, min(19, c.constitution))]
    return roll_dice(game.rng, 1, 20) >= s


def status_attack(game, ci: int, status: int, text: str, save_type: int, duration: int,
                  restore_event: int, no_refresh: bool, source=None) -> None:
    """Poison, paralyse or petrify a character unless they save
    (statusAttack). `duration` is in units of 546 ticks. (our change:
    `source`, the monster doing it, for the Medusa Shield's Reflect.)"""
    import reflect
    if test_character(game.party[ci], 3) and reflect.bounce_status(game, ci, status, source):
        return
    if getattr(game, "god_mode", False):
        return
    c = game.party[ci]
    if c.flags & status and no_refresh:
        return
    if not test_character(c, 3):
        return
    if save_type != 5 and saving_throw(game, ci, save_type):
        return
    if status & FLAG_PETRIFIED:
        remove_all_effects(game, ci)
        c.flags = (c.flags & 1) | FLAG_PETRIFIED
    else:
        c.flags |= status
    if duration:
        set_char_timer(game, ci, duration * POISON_TICKS, restore_event)
    game.show(MSG_STATUS.format(c.name, text))


# Which party place (front left, front right, middle ..., back) a flying
# object meets: two per row of the formation.
_FLIGHT_TARGETS = (0, -1, 1, -1, 2, 4, 3, 5)


def flying_object_hits_party(game, item: int, direction: int) -> bool:
    """A flying object reaches the party's square (flyingObjectPartyHit).
    Coming from in front it hits a front character; flying along the
    party's line of sight it can go through and hit a second one."""
    from games import T
    facing = game.player.facing
    ps = T.ITEM_POS_INDEX[(facing << 2) + (game.items.items[item].pos & 3)]
    through = (facing == direction or facing == (direction ^ 2)) and ps > 2
    s = ps << 1
    if ps > 2:
        s += roll_dice(game.rng, 1, 2, -1)
    hit = False
    for _ in range(2):
        ci = _FLIGHT_TARGETS[s] if s < len(_FLIGHT_TARGETS) else -1
        s ^= 1
        if ci < 0 or not test_character(_char(game, ci), 3):
            continue
        calc_and_inflict_damage(game, ci, -1, item, 0, DMG_ITEM | DMG_FLYING)
        hit = True
        if ps < 2 or not through:
            break
    return hit


# --- Hunger and the party's state ------------------------------------------------------

FOOD_TICKS = 1080          # one point of food every 1080 ticks (about a minute)


def update_food(game) -> None:
    """Everyone alive gets a little hungrier, except with a ring of
    sustenance. (timerUpdateFoodStatus)"""
    if getattr(game, "god_mode", False):
        return
    for ci, c in enumerate(game.party):
        if has_ring(game, ci, RING_SUSTENANCE):
            continue
        if c.food and c.flags & 1 and c.hp > -10:
            c.food -= 1


def party_defeated(game) -> bool:
    """Nobody left conscious and able to act (checkPartyStatus)."""
    return not any(test_character(c, 13) for c in game.party)
