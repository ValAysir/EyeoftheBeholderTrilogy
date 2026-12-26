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
inventory.py - The rules for what characters carry.

Every item type has "inventory flags" saying which slots it fits; each
slot accepts some of those flags:

    hands 0x0008   quiver 0x0001   armour 0x0002   bracers 0x0004
    helmet 0x0020  necklace 0x0040 boots 0x0010   belt 0x0080 (2 pouches)
    rings 0x0100   backpack and the first belt pouch take anything

Cursed items (item flag 0x20) can't be taken off. Armour must suit the
character's class. The quiver holds a stack of missiles: it is an item ring
like a floor square, with its first item number kept in slot 16.

All functions take the Game, so they can print messages and use the
item table; `ci` is a character's place in the party (0-5).
"""

from __future__ import annotations

import audio
import party
from party import SLOT_ARMOR, SLOT_BRACERS, SLOT_QUIVER, SLOTS_RINGS

# Which inventory flags each of the 27 slots accepts (EOB1 PC).
SLOT_FLAGS = (
    0x0008, 0x0008, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF,
    0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF,
    0x0001, 0x0002, 0x0004, 0x0020, 0x0040, 0x0010, 0xFFFF, 0x0080,
    0x0080, 0x0100, 0x0100,
)

# Armour class bonus from dexterity 0-24.
DEX_AC_MOD = (5, 5, 5, 4, 3, 2, 1, 0, 0, 0, 0, 0, 0, 0, 0, -1, -2, -3, -4, -4, -5, -5, -5, -6, -6)

ITEM_CURSED = 0x20
TYPE_RATIONS, TYPE_IRON_RATIONS = 31, 49
TYPE_SHIELD = 27

# Messages from the original (EOB1, English; the missing apostrophe in
# "cant" is in the original data).
MSG_CANT_WEAR = "{} can't wear that type of armor."
MSG_CANT_PUT = "You cant put that item there."
MSG_CANT_EAT = "{} isn't capable of eating food!"
MSG_ONLY_FOOD = "You may only eat food!"


def _item(game, item):
    return game.items.items[item]


def _type(game, item):
    t = game.items.items[item].type
    types = game.items.types
    return types[t] if 0 <= t < len(types) else None


def usable(game, ci: int, item: int) -> bool:
    """Can this character's class use the item? (itemUsableByCharacter)"""
    if not item:
        return True
    import reflect
    if reflect.is_shield(game, item):          # (our change) the Medusa Shield is anyone's
        return True
    t = _type(game, item)
    return bool(t and (t.allowed_classes & 0xFF) & party.CLASS_FLAGS[game.party[ci].cls])


def hand_usable(game, ci: int, hand: int) -> bool:
    """Is the item in this hand usable right now? The off hand is blocked
    by a two-handed weapon, and can't hold a second two-handed one.
    (validateWeaponSlotItem)"""
    c = game.party[ci]
    first = c.inventory[0]
    if hand == 0:
        return not first or usable(game, ci, first)
    second = c.inventory[1]
    import reflect
    if reflect.is_shield(game, second):        # (our change) beside a two-handed weapon too
        return True
    t1 = _type(game, first) if first else None
    if t1 and t1.hands == 2:
        return False
    if not second:
        return True
    t2 = _type(game, second)
    kind = t2.extra & 0x7F if t2 else 0
    if kind <= 0 or kind > 3:
        return usable(game, ci, second)
    if t2.hands:
        return False
    return usable(game, ci, second)


def can_put(game, ci: int, slot: int, item: int) -> bool:
    """May `item` (0 = taking out) go into / come out of a slot? Prints the
    original's message when not. (validateInventorySlotForItem)"""
    c = game.party[ci]
    if item < 0:
        return False
    if slot == SLOT_ARMOR and item and not usable(game, ci, item):
        game.show(MSG_CANT_WEAR.format(c.name, game.item_name(item)))
        return False
    import games
    from games import T
    current = c.inventory[slot]
    if current and _item(game, current).flags & ITEM_CURSED and (slot < 2 or not getattr(T, "CURSED_HANDS_ONLY", False)):
        # cursed: it won't come off (EOB2: only from the hands, and a weapon says so)
        t = _type(game, current)
        if getattr(T, "CURSED_HANDS_ONLY", False) and t is not None and 0 < (t.extra & 0x7F) < 4:
            game.show(games.text("MSG_CURSED_WEAPON", "{}").format(c.name))
        return False
    flags = _type(game, item).inv_flags if item else 0xFFFF
    if item and _item(game, item).icon in getattr(T, "NOT_FOR_RING_SLOTS", ()):
        flags &= ~0x100                    # (ScummVM's workaround: horns and red rings aren't rings)
    if flags & SLOT_FLAGS[slot]:
        return True
    game.show(MSG_CANT_PUT)
    return False


def recalc_armor_class(game, ci: int) -> None:
    """Armour class from dexterity, worn armour, shield, bracers and rings
    (lower is better). (recalcArmorClass)"""
    import reflect
    c = game.party[ci]
    ac = 10 + DEX_AC_MOD[max(0, min(24, c.dexterity))]
    for i, slot in enumerate((SLOT_ARMOR, 0, 1, SLOT_BRACERS)):
        item = c.inventory[slot]
        if not item:
            continue
        if i == 2 and not hand_usable(game, ci, 1):
            continue
        t = _type(game, item)
        if t is None:
            continue
        type_id = _item(game, item).type
        mirror = reflect.is_shield(game, item)      # (our fix: EOB2 counts its type 57 in a hand too)
        if not (mirror or (t.allowed_classes & 0xFF) & party.CLASS_FLAGS[c.cls]) or t.extra & 0x7F \
                or (1 <= i <= 2 and type_id != TYPE_SHIELD and not mirror):
            continue                        # only shields count when held
        ac += t.armor_class
        ac -= _item(game, item).value       # enchantment
    armour = c.inventory[SLOT_ARMOR]
    if not (armour and _item(game, armour).value):
        # Protection rings only help without magic armour.
        best = 0
        for slot in SLOTS_RINGS:
            ring = c.inventory[slot]
            if ring and not (_type(game, ring).extra & 0x7F):
                best = max(best, _item(game, ring).value)
        ac -= best
    dex = DEX_AC_MOD[max(0, min(24, c.dexterity))]
    if c.effects_remainder[0] > 0:                    # armor spell: AC 6 (plus dexterity)
        if ac <= dex + 6:
            c.effects_remainder[0] = 0
        else:
            ac = dex + 6
    if c.effect_flags & 0x08 and ac > 4:              # shield
        ac = 4
    if c.effect_flags & 0x4000:                       # magical vestment
        import spells
        best = 5
        level = spells.cleric_level(game, ci)
        if level > 5:
            best += (level - 5) // 3
        ac = min(ac, best)
    c.armor_class = max(-10, ac)


def inventory_slot_click(game, ci: int, slot: int) -> None:
    """Click on a slot of the inventory page: swap with the held item, or
    for the quiver add / take one missile. (gui_processInventorySlotClick)"""
    c = game.party[ci]
    held = game.hand
    if not can_put(game, ci, slot, held):
        return
    items = game.items
    if slot == SLOT_QUIVER:
        if held:
            c.inventory[SLOT_QUIVER] = items.ring_insert(c.inventory[SLOT_QUIVER], held, -2, 0)
            game.set_hand(0)
        else:
            taken, c.inventory[SLOT_QUIVER] = items.ring_take(c.inventory[SLOT_QUIVER], 0)
            game.set_hand(taken, announce=False)
    else:
        game.set_hand(c.inventory[slot], announce=False)
        c.inventory[slot] = held
        items.changes += 1
        recalc_armor_class(game, ci)


def hand_slot_click(game, ci: int, hand: int) -> None:
    """Left click on a hand slot of a character box on the main screen:
    swap the held item with what's in that hand. (gui_processWeaponSlotClickLeft)"""
    c = game.party[ci]
    current = c.inventory[hand]
    if current and _item(game, current).flags & ITEM_CURSED:
        return
    held = game.hand
    flags = _type(game, held).inv_flags if held else 0xFFFF
    if flags & SLOT_FLAGS[hand]:
        game.set_hand(current, announce=False)
        c.inventory[hand] = held
        game.items.changes += 1
    recalc_armor_class(game, ci)


def quiver_count(game, ci: int) -> int:
    return len(game.items.ring_items(game.party[ci].inventory[SLOT_QUIVER]))


def eat_held_item(game, ci: int) -> None:
    """The inventory page's eat button: feed the held ration to the
    character. (eatItemInHand)"""
    c = game.party[ci]
    if not (c.present and c.hp > 0):
        game.show(MSG_CANT_EAT.format(c.name))
        return
    held = game.hand
    if not held:
        return
    it = _item(game, held)
    if it.type not in (TYPE_RATIONS, TYPE_IRON_RATIONS):
        game.show(MSG_ONLY_FOOD)
        return
    if it.value == -1:                   # (rotten: EOB2 says so - warningStrings[2])
        import games
        game.warn(games.text("MSG_FOOD_ROTTEN", MSG_ONLY_FOOD))
        return
    c.food = min(100, c.food + it.value)
    audio.play(9)
    game.items.free(held)
    game.set_hand(0)


def identify_party_items(game) -> None:
    """Mark everything the party carries as identified (the identify script
    command, when the party stands on the square)."""
    for ci, c in enumerate(game.party):
        if c.present:
            identify_items_of(game, ci)


def identify_items_of(game, ci: int) -> None:
    """Everything one character carries (the quiver's too) identified."""
    from items import FLAG_IDENTIFIED
    c = game.party[ci]
    for slot, item in enumerate(c.inventory):
        if item:
            game.items.items[item].flags |= FLAG_IDENTIFIED
    for item in game.items.ring_items(c.inventory[SLOT_QUIVER]):
        game.items.items[item].flags |= FLAG_IDENTIFIED


# --- Thrown items coming back (our addition) ----------------------------------------------------

S_RETURNED = "{} gets the {} back."
S_RETURNED_MANY = "{} gets {} {}s back."


def _return_slot(game, ci: int, item: int, origin) -> int | None:
    """Where a returning item goes: the hand (or slot) it was thrown or
    shot from, if that's free; arrows to the quiver; otherwise the belt.
    None if there's no room (then it stays on the floor, still waiting)."""
    c = game.party[ci]
    flags = _type(game, item).inv_flags
    kind, slot = origin
    order = []
    if kind in ("hand", "slot"):
        order.append(slot)
    if kind == "quiver" or flags & SLOT_FLAGS[SLOT_QUIVER]:
        order.append(SLOT_QUIVER)
    order += [22, 23, 24]                         # the belt (the throwing weapons' reserve)
    for s in order:
        if not flags & SLOT_FLAGS[s]:
            continue
        if s == SLOT_QUIVER or not c.inventory[s]:
            return s
    return None


def return_thrown_items(game, block: int) -> None:
    """The party has walked onto `block`: anything its characters threw or
    shot there (as an attack, from the hand buttons) goes back to whoever
    threw it. Items picked up and thrown by hand, items that were never the
    party's, and those of anyone no longer in the party stay where they are."""
    items = game.items
    if items is None or not items.returning:
        return
    from items import POS_NICHE
    got: dict[tuple[int, str], int] = {}
    for item in list(items.ring(block)):
        tag = items.returning.get(item)
        if tag is None:
            continue
        it = items.items[item]
        if it.pos > 3 or it.pos == POS_NICHE:      # still flying, or in a niche
            continue
        owner, origin = tag
        ci = next((i for i, c in enumerate(game.party) if c is owner), None)
        if ci is None or not owner.present:
            items.returning.pop(item, None)
            continue
        slot = _return_slot(game, ci, item, origin)
        if slot is None:
            continue
        items.take(block, it.pos, item)
        items.returning.pop(item, None)
        if slot == SLOT_QUIVER:
            owner.inventory[SLOT_QUIVER] = items.ring_insert(owner.inventory[SLOT_QUIVER], item, -2, 0)
        else:
            owner.inventory[slot] = item
        key = (ci, game.item_name(item))
        got[key] = got.get(key, 0) + 1
    for (ci, name), n in got.items():
        who = game.party[ci].name
        game.show(S_RETURNED.format(who, name) if n == 1 else S_RETURNED_MANY.format(who, n, name))
    if got:
        items.changes += 1
