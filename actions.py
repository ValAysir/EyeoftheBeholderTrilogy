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
actions.py - What characters do with the things in their hands.

Right-clicking a hand on a character's box uses whatever is in it, as in
the original (gui_processWeaponSlotClickRight). What happens depends on the
item type's "kind" (the low 7 bits of its extra properties):

     1  melee weapon (an empty hand punches)     9/10  mage / cleric scroll
     2  thrown weapon (dagger, dart, spear...)   11    letter or note: read it
     3  bow or sling: fires ammunition           14    potion: drink it
     5/6 spellbook / holy symbol                 18    wand
     7  food (eaten from the inventory page)
     0, 16  armour and rings: "used when worn"; other kinds aren't used.

After an attack the hand rests: its status (MISS, HACK, damage, CAN'T
REACH, NO AMMO) shows for 18 ticks, then the hand stays greyed out for
another 36 (9 when hasted) before it can be used again.

Monsters and spells come later. Until then a melee attack can only hit
breakable walls (the cobwebs on levels 4-6), and spell items say so.
"""

from __future__ import annotations

from games import T
import audio
import inventory
import rules
from party import SLOT_QUIVER

# Item kinds (itemType.extra & 0x7F)
KIND_WORN, KIND_MELEE, KIND_THROWN, KIND_LAUNCHER = 0, 1, 2, 3
KIND_BOOK, KIND_SYMBOL, KIND_FOOD = 5, 6, 7
KIND_MAGE_SCROLL, KIND_CLERIC_SCROLL, KIND_PARCHMENT = 9, 10, 11
KIND_POTION, KIND_RING, KIND_WAND = 14, 16, 18
KIND_HORN = 19                                    # (trilogy build) EOB2's horn

# Slot status codes shown on a resting hand
STATUS_MISS, STATUS_HACK, STATUS_CANT_REACH, STATUS_NO_AMMO = -1, -2, -3, -4
STATUS_BASH = -5               # (EOB2) a cleric's weapon or bare hands at a breakable wall

TYPE_ARROW = 16
# Ammunition for each launcher, by item type - 7 (bow = 7, sling = 14)
LAUNCHER_AMMO = {7: 16, 14: 18}

BREAKABLE_WALL = 0xFF         # special wall type: cobwebs and the like

MSG_CANT_USE = "{} can not use this item."
MSG_WORN = "This item automatically used when worn."
MSG_NOT_THAT_WAY = "This item is not used in this way."
MSG_POTION = "{} feels {}!"
POTION_EFFECTS_V2 = ("much stronger", "better", "much better", "ill for a moment",   # (EOB2's)
                     "satiated", "fast and agile", "transparent", "better")
POTION_EFFECTS = ("much stronger", "better", "much better", "ill for a moment",
                  "no longer hungry", "fast and agile", "transparent", "better")
MSG_WAND_NOTHING = "The wand has no apparent magical effect"
MSG_NO_EFFECT = "no effect."
MSG_LATER = "\x06\x08(Spells aren't in this version yet.)\x06\x0F"


def _type(game, item):
    return game.items.types[game.items.items[item].type]


def kind_of(game, item: int) -> int:
    return _type(game, item).extra & 0x7F


def use_hand(game, ci: int, slot: int) -> None:
    """Use the item in a hand (slot 0 or 1). (gui_processWeaponSlotClickRight)"""
    if game.items is None or not 0 <= ci < len(game.party):
        return
    c = game.party[ci]
    if not rules.test_character(c, 0x0D):        # present, conscious, not paralysed
        return
    item = c.inventory[slot]
    if slot < 2 and (not inventory.hand_usable(game, ci, slot) or c.disabled_slots & (1 << slot)):
        return
    if not inventory.usable(game, ci, item):
        game.show(MSG_CANT_USE.format(c.name))   # (the original goes on anyway)
    if not item and slot > 1:
        return

    it = game.items.items[item]
    kind = kind_of(game, item)
    value = it.value
    import reflect
    if reflect.is_shield(game, item):          # (our change: the original only says it's worn)
        reflect.activate(game, ci)
    elif kind in (KIND_WORN, KIND_RING):
        game.show(MSG_WORN)
    elif kind in (KIND_MELEE, KIND_THROWN, KIND_LAUNCHER):
        use_weapon(game, ci, slot, item)
    elif kind in (4, 8, 12, 13, 15):
        game.show(MSG_NOT_THAT_WAY)
    elif kind in (KIND_BOOK, KIND_SYMBOL):
        import spells
        spells.open_book(game, ci, 1 if kind == KIND_SYMBOL else 0)
    elif kind in (KIND_MAGE_SCROLL, KIND_CLERIC_SCROLL):
        import spells
        import games
        if games.current().rules.spells_v2:
            spell = value                           # (EOB2: the value is the spell number)
        else:
            spell = value + (spells.CLERIC_OFFSET if kind == KIND_CLERIC_SCROLL else 0)
        spells.use_scroll(game, ci, spell, slot if slot < 2 else -1)
    elif kind == KIND_PARCHMENT:
        read_parchment(game, value)
    elif kind == KIND_POTION:
        drink_potion(game, ci, slot)
    elif kind == KIND_WAND:
        use_wand(game, ci, slot)
    elif kind == KIND_HORN:
        use_horn(game, ci, slot)
    # Food is eaten from the inventory page; nothing happens here.
    game.items.changes += 1
    import games
    if games.current().rules.script_v2 and not (kind == KIND_MELEE and ci >= 2):
        # (EOB2) the square ahead's script hears what was used: windows and barrels
        # broken, Khelben's coin shown... (runLevelScript(ahead, 0x100), _lastUsedItem)
        from script import ON_ITEM_USED
        game.last_used_item = item
        try:
            game.run_script(_block_ahead(game), ON_ITEM_USED)
        finally:
            game.last_used_item = 0


def use_horn(game, ci: int, slot: int) -> None:
    """DarkMoonEngine::useHorn: the horn's sound and what it says, by its value."""
    from games import T
    v = game.items.items[game.party[ci].inventory[slot]].value - 1
    if not 0 <= v < len(T.HORN_STRINGS):
        return
    game.show(T.HORN_STRINGS[v].rstrip("\r"))
    audio.play(T.HORN_SOUNDS[v])


# --- Weapons ----------------------------------------------------------------------------

def slash_of(game, item: int) -> str:
    """(our addition) The slash a weapon makes (hitfx): by its dice and whether it takes both hands."""
    import hitfx
    if not item or game.items is None:
        return hitfx.SMALL
    t = game.items.types[game.items.items[item].type]
    return hitfx.size_of(_dice_range(t.dmg_small)[1], t.hands == 2)


def use_weapon(game, ci: int, slot: int, item: int) -> None:
    """Attack with a hand (useSlotWeapon)."""
    c = game.party[ci]
    if c.effect_flags & rules.EFFECT_INVISIBLE:
        from games import T
        rules.remove_effect(game, ci, T.INVISIBILITY_SPELL)   # attacking makes you visible
    kind = kind_of(game, item)
    result, target = 0, None
    swung = kind == KIND_MELEE or (kind == KIND_THROWN and ci // 2 == 1 and has_reach(game, item)
                                   and bool(melee_reach(game, ci, item)))
    if kind == KIND_MELEE:
        result, target = melee_attack(game, ci, item)
        audio.play(32)
        result = result or STATUS_MISS
    elif kind == KIND_THROWN and ci // 2 == 1 and has_reach(game, item) and melee_reach(game, ci, item):
        # (our addition) a spear in the middle rank thrusts at a foe in reach
        # (ahead, beside, behind) rather than being thrown
        result, target = melee_attack(game, ci, item)
        audio.play(32)
        result = result or STATUS_MISS
    elif kind == KIND_THROWN:
        result = throw_weapon(game, ci, slot, item)
    elif kind == KIND_LAUNCHER:
        result = fire_launcher(game, ci, item)

    if swung and result != STATUS_CANT_REACH and result != 0:   # (our addition: hitfx)
        game.hitfx.swing(slash_of(game, item), None if target is None else id(target), slot == 1)
        if target is not None:
            game.hitfx.hit(id(target), result)
    if result > 0:
        it = game.items.items[item]
        if it.flags & 0x08:                      # vampiric weapon: heals the wielder
            c.hp += result
        if it.flags & 0x10:                      # used up by the hit (shocking grasp...)
            c.inventory[slot] = 0
            import spells
            if spells.is_magic_effect_item(item):
                spells.remove_magic_weapon(game, item)   # (the original never frees these)
        if target is not None and game.combat is not None:
            import combat
            note = combat.MSG_RESISTS_WEAPONS if game.combat.last_note == "resists" else ""
            game.combat.damage_monster(target, result, True, ci, combat.MSG_MELEE_HIT.format(
                c.name, combat.monster_name(game, target), result) + note)
    elif target is not None and game.combat is not None:   # (the combat log: our addition)
        import combat
        name = combat.monster_name(game, target)
        if game.combat.last_note == "hit0":               # (it landed but did nothing)
            game.combat.log(combat.MSG_NO_DAMAGE.format(c.name, name)
                            + (combat.MSG_RESISTS_WEAPONS if game.combat.last_reason == "resists" else ""))
        elif game.combat.last_note == "evades":
            game.combat.log(combat.MSG_EVADES.format(name))
        elif result == -1:
            game.combat.log(combat.MSG_MELEE_MISS.format(c.name))
        elif result == -2:
            game.combat.log(combat.MSG_MELEE_HIT_NO_DAMAGE.format(c.name, name))

    c.disabled_slots ^= 1 << slot
    c.slot_status[slot] = result
    rules.set_char_timer(game, ci, 18, slot + 2 if result >= -2 else slot)


def _dice_range(dice) -> tuple:
    n, pips, inc = dice
    return n + inc, n * pips + inc


def _ammo_for(game, ci: int, launcher: int) -> int:
    """The ammunition fire_launcher would use next (not taken), or 0."""
    c = game.party[ci]
    items = game.items
    ammo_type = LAUNCHER_AMMO.get(items.items[launcher].type)
    if ammo_type == TYPE_ARROW:
        for hand in (0, 1):
            held = c.inventory[hand]
            if held and items.items[held].type == TYPE_ARROW:
                return held
        quiver = c.inventory[SLOT_QUIVER]
        return items.ring_items(quiver)[0] if quiver and items.ring_items(quiver) else 0
    if ammo_type is not None:
        return next((i for i in c.inventory[:27] if i and items.items[i].type == ammo_type), 0)
    return 0


def hand_damage(game, ci: int, hand: int):
    """(our addition) The least and most one attack with this hand does to an
    ordinary (small) monster, as combat.monster_damage works it out: melee -
    the weapon's dice, its enchantment and the strength bonus (bare hands:
    1-2); thrown - the dice and enchantment; a bow or sling - its own dice
    and bonus plus its next arrow's or rock's bonus (combat.LAUNCHER_DICE). None: the hand can't attack (not a weapon, can't be
    used now, no ammunition)."""
    from combat import str_damage_bonus
    c = game.party[ci]
    items = game.items
    if items is None or not inventory.hand_usable(game, ci, hand):
        return None
    item = c.inventory[hand]
    if item and not inventory.usable(game, ci, item):
        return None
    kind = kind_of(game, item) if item else KIND_MELEE
    if not item:
        lo, hi = 1, 2
    elif kind in (KIND_MELEE, KIND_THROWN):
        lo, hi = _dice_range(items.types[items.items[item].type].dmg_small)
        lo, hi = lo + items.items[item].value, hi + items.items[item].value
    elif kind == KIND_LAUNCHER:
        ammo = _ammo_for(game, ci, item)
        if not ammo:
            return None
        import combat
        dice_of = item if combat.LAUNCHER_DICE else ammo       # (the bow's dice: combat.LAUNCHER_DICE)
        lo, hi = _dice_range(items.types[items.items[dice_of].type].dmg_small)
        bonus = items.items[ammo].value + (items.items[item].value if combat.LAUNCHER_DICE else 0)
        lo, hi = lo + bonus, hi + bonus
    else:
        return None
    if kind == KIND_MELEE:
        bonus = str_damage_bonus(c)
        lo, hi = lo + bonus, hi + bonus
    return max(0, lo), max(0, hi)


def damage_per_turn(game, ci: int):
    """(our addition) Least-most damage a turn: every hand holding a weapon it
    can attack with, added (two weapons, two attacks); bare fists only when
    neither hand holds anything. None (N/A) if no hand can attack."""
    c = game.party[ci]
    total, any_hand = [0, 0], False
    for hand in (0, 1):
        if not c.inventory[hand] and any(c.inventory[:2]):
            continue                              # (an empty hand beside a weapon or a book)
        r = hand_damage(game, ci, hand)
        if r is not None:
            total[0] += r[0]
            total[1] += r[1]
            any_hand = True
    return tuple(total) if any_hand else None


def _block_ahead(game) -> int:
    from game import DELTAS, block_of
    p = game.player
    x, y = game.level.ahead(p.x, p.y, p.facing)
    return block_of(x, y) if game.level.in_bounds(x, y) else block_of(p.x, p.y)


REACH_TYPES = (9, 10)                       # (our addition) spear, halberd: long enough to reach past a rank


def has_reach(game, item: int) -> bool:
    return bool(item) and game.items is not None and game.items.items[item].type in REACH_TYPES


def melee_reach(game, ci: int, item: int = 0):
    """(our addition: rear and flank) Where a character behind the front rank
    can strike: the back rank (the last row there is) at a monster in the
    square behind the party; the middle and back ranks at one in the square
    beside it (their own side first: slots 0, 2, 4 the left, 1, 3, 5 the
    right). With a spear or halberd (`item`, REACH_TYPES) the middle rank
    reaches every way: ahead first, past the front rank, then beside, then
    behind, past the back rank. (block, the way to it) or None. The front
    rank: only ahead."""
    if ci <= 1 or game.monsters is None or game.combat is None:
        return None
    from game import DELTAS, block_of, turn
    from monsters import MODE_FRIENDLY
    p = game.player
    party = game.party
    last_row = max((i // 2 for i, c in enumerate(party[:6]) if c.present), default=0)
    turns = ([2] if ci // 2 == last_row else []) + ([-1, 1] if ci % 2 == 0 else [1, -1])
    if ci // 2 == 1 and has_reach(game, item):
        turns = [0] + ([-1, 1] if ci % 2 == 0 else [1, -1]) + [2]
    for t in turns:
        d = turn(p.facing, t)
        x, y = game.level.ahead(p.x, p.y, d)
        if not game.level.in_bounds(x, y):
            continue
        b = block_of(x, y)
        if any(m.block == b and m.hp > 0 and m.mode != MODE_FRIENDLY for m in game.monsters.monsters):
            return b, d
    return None


def melee_attack(game, ci: int, item: int):
    """Only the front two can reach. A monster in the square ahead is
    attacked (see combat.py); with none there, a breakable wall (a cobweb)
    is torn down - "HACK" - otherwise it's a miss. (closeDistanceAttack)
    (Our addition: the ranks behind strike a monster beside or behind the
    party - melee_reach.) Returns (result, monster hit or None)."""
    if ci > 1:
        reach = melee_reach(game, ci, item)
        if reach is None:
            return STATUS_CANT_REACH, None
        result, target = game.combat.melee(ci, item, *reach)
        return (STATUS_CANT_REACH, None) if result is None else (result, target)
    block = _block_ahead(game)
    if game.combat is not None and game.monsters is not None and game.monsters.count(block):
        result, target = game.combat.melee(ci, item)
        if result is not None:
            return result, target
    level = game.level
    x, y = block % 32, block // 32
    near = game.player.facing ^ 2                # the side facing us
    face = level.face(x, y, near)
    import games
    if games.current().rules.combat_v2:
        # (EOB2) every breakable side of that square goes; types 8 and 9 are hit
        # too; a cleric's weapon or a fist BASHes
        w = level.special_types[face]
        if w == BREAKABLE_WALL:
            for side in range(4):
                f = level.face(x, y, side)
                if level.special_types[f] == BREAKABLE_WALL:
                    level.set_face(x, y, side, f + 1)
        elif w not in (8, 9):
            return STATUS_MISS, None
        blunt = not item or game.items.types[game.items.items[item].type].allowed_classes & 4
        return (STATUS_BASH if blunt else STATUS_HACK), None
    if level.special_types[face] == BREAKABLE_WALL:
        level.set_face(x, y, near, face + 1)
        far = level.face(x, y, near ^ 2)
        level.set_face(x, y, near ^ 2, far + 1)
        return STATUS_HACK, None
    return STATUS_MISS, None


def _launch_pos(game, ci: int) -> int:
    """Where in the party's square a character's missile starts."""
    d = ci - 2 if ci > 3 else ci
    return T.DROP_POS_INDEX[(game.player.facing << 2) + d]


def throw_weapon(game, ci: int, slot: int, item: int) -> int:
    """Throw what's in the hand, then take the next thing from the belt.
    (thrownAttack, reloadWeaponSlot)"""
    from game import block_of
    p = game.player
    if not game.launch(item, block_of(p.x, p.y), _launch_pos(game, ci), p.facing,
                       attacker=ci):
        return 0
    c = game.party[ci]
    c.inventory[slot] = 0
    game.items.returning[item] = (c, ("hand", slot))      # (walking over it brings it back)
    for belt in (24, 23, 22):
        if c.inventory[belt]:
            c.inventory[slot], c.inventory[belt] = c.inventory[belt], 0
            break
    return 0


def fire_launcher(game, ci: int, launcher: int) -> int:
    """Fire a bow (arrows from a hand first, then the quiver) or a sling
    (the first rock anywhere in the inventory). (projectileWeaponAttack)"""
    from game import block_of
    c = game.party[ci]
    items = game.items
    ammo_type = LAUNCHER_AMMO.get(items.items[launcher].type)
    ammo = 0
    origin = None
    if ammo_type == TYPE_ARROW:
        for hand in (0, 1):
            held = c.inventory[hand]
            if held and items.items[held].type == TYPE_ARROW:
                ammo, c.inventory[hand] = held, 0
                origin = ("hand", hand)
                break
        else:
            if c.inventory[SLOT_QUIVER]:
                ammo, c.inventory[SLOT_QUIVER] = items.ring_take(c.inventory[SLOT_QUIVER], 0)
                origin = ("quiver", SLOT_QUIVER)
    elif ammo_type is not None:
        for i in range(27):
            held = c.inventory[i]
            if held and items.items[held].type == ammo_type:
                ammo, c.inventory[i] = held, 0
                origin = ("slot", i)
                break
    if not ammo:
        return STATUS_NO_AMMO
    items.returning[ammo] = (c, origin)                   # (walking over it brings it back)
    p = game.player
    game.launch(ammo, block_of(p.x, p.y), _launch_pos(game, ci), p.facing,
                attacker=ci, weapon=launcher)
    return 0


# --- Potions, wands, letters -------------------------------------------------------------

def drink_potion(game, ci: int, slot: int, drinker: int | None = None) -> None:
    """The potion is used up; its value says what it does. (usePotion)
    (our addition: `drinker` - a gambit's target - drinks one someone else
    carries)"""
    owner = game.party[ci]
    item = owner.inventory[slot]
    import games
    v2 = games.current().rules.spells_v2
    effect = game.items.items[item].value - (0 if v2 else 1)    # (usePotion: EOB1 val--)
    game.items.free(item)
    owner.inventory[slot] = 0
    if drinker is not None:
        ci = drinker
    c = game.party[ci]
    audio.play(10)
    if effect in (0, 1, 2, 4, 5, 6, 7):
        audio.amiga_only(104)                       # (sparkEffectDefensive's sound on the Amiga)
    rng = game.rng
    if effect == 0:                                 # giant strength
        c.strength, c.strength_ext = 22, 0
        rules.set_char_timer(game, ci, rules.POISON_TICKS * rules.roll_dice(rng, 1, 4, 4), rules.EVT_STRENGTH)
    elif effect == 1:                               # healing
        rules.modify_hit_points(game, ci, rules.roll_dice(rng, 2, 4, 2))
    elif effect == 2:                               # extra healing
        rules.modify_hit_points(game, ci, rules.roll_dice(rng, 3, 8, 3))
    elif effect == 3:                               # poison (a saving throw avoids it)
        import reflect
        rules.status_attack(game, ci, rules.FLAG_POISONED, "poisoned", 0, 1, rules.EVT_POISON, True,
                            source=reflect.OWN)     # (our change: your own drink isn't reflected)
        c.effect_flags &= ~rules.EFFECT_SLOW_POISON
        if c.flags & rules.FLAG_POISONED:
            return
    elif effect == 4:                               # vitality
        c.food = 100
    elif effect == 5:                               # speed
        c.effect_flags |= rules.EFFECT_SPEED
        audio.play(100)
        rules.set_char_timer(game, ci, rules.POISON_TICKS * rules.roll_dice(rng, 1, 4, 4), rules.EVT_SPEED)
    elif effect == 6:                               # invisibility
        c.effect_flags |= rules.EFFECT_INVISIBLE
    elif effect == 7:                               # cure poison
        rules.neutralize_poison(game, ci)
    words = POTION_EFFECTS_V2 if v2 else POTION_EFFECTS
    if 0 <= effect < len(words):
        game.show(MSG_POTION.format(c.name, words[effect]))


def use_wand(game, ci: int, slot: int) -> None:
    """Wands cast a spell at caster level 9; an empty one does nothing; the
    Wand of Slivias pushes the monsters ahead back a square if there's room
    behind them. (useWand)"""
    import spells
    value = game.items.items[game.party[ci].inventory[slot]].value
    import games
    if not value:
        game.show(MSG_WAND_NOTHING)
    elif value == 5 and games.current().rules.spells_v2:
        spells.use_scroll(game, ci, 64, slot)       # (EOB2: mystic defense)
    elif value == 5:
        from monsters import new_block
        d = game.player.facing
        b1 = new_block(game.mover.party_block, d)
        b2 = new_block(b1, d)
        audio.play(98)
        if game.mover.wall_flags(b2, d ^ 2) & 4 and not game.monsters.count(b2) and game.monsters.count(b1):
            game.mover.move_block_monsters(b1, b2)
        else:
            game.show(MSG_NO_EFFECT)
    elif 0 < value < len(spells.WAND_SPELLS):
        spells.use_scroll(game, ci, spells.WAND_SPELLS[value], slot)


def parchment_text(game, number: int) -> str | None:
    """Text number `number` (1-based) of TEXT.DAT, with the original's
    "\\r" line breaks as newlines."""
    import struct
    from assets import read_game_file
    data = getattr(game, "_text_dat", None)
    if data is None and game.data_dir:
        data = read_game_file(game.data_dir, "TEXT.DAT") or b""
        game._text_dat = data
    if not data or number < 1 or number * 2 > struct.unpack_from("<H", data, 0)[0]:
        return None
    (offset,) = struct.unpack_from("<H", data, (number - 1) * 2)
    end = data.index(b"\0", offset)
    return data[offset:end].decode("latin-1").replace("\r", "\n")


def read_parchment(game, number: int) -> None:
    """Show a letter or note over the view until OK is clicked (displayParchment).
    (trilogy build) EOB2's letters read one entry further on (id++ there)."""
    import games
    if number < 0:                              # (EOB2) a map: MAP.CPS's part over the view
        if getattr(games.T, "PARCHMENT_MAPS", False):
            import scriptdialog as SD
            game.close_inventory()
            game._open_dialog(lambda: SD.map_letter(game, number))
        return
    text = parchment_text(game, number + getattr(games.T, "PARCHMENT_TEXT_OFFSET", 0))
    if text is not None:
        game.show_parchment(text)


# --- Changing places ------------------------------------------------------------------

def name_clicked(game, ci: int) -> None:
    """Right-click a name to pick that character, then another name to
    swap their places in the party (clickedCharNameLabelRight). Only the
    front two can fight hand to hand."""
    if not game.party[ci].present:
        return
    if game.swapping is None:
        game.swapping = ci
        game.swap_flash = 0
        game.show(f"Swapping {game.party[ci].name}...")     # (our addition: the swap logged)
        return
    other, game.swapping = game.swapping, None
    if getattr(game, "pad_swap", False):
        game.end_pad_swap()                    # (the pad's swap mode ends with the swap, however finished)
    if other != ci:
        game.show(f"...with {game.party[ci].name}")
        game.party[other], game.party[ci] = game.party[ci], game.party[other]
        game.items.changes += 1 if game.items else 0
