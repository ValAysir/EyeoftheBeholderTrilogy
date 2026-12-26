# This file is part of an Eye of the Beholder clone written in Python.
#
# It is a study of how the original game works, written with constant
# reference to ScummVM's "kyra" engine (https://www.scummvm.org), which is
# licensed under the GNU General Public License version 3 or later.
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU General Public License as published by the Free
# Software Foundation, either version 3 of the License, or (at your option)
# any later version. It is distributed WITHOUT ANY WARRANTY; see the GNU
# General Public License (the LICENSE file) for details.
"""
iteminfo.py - (our addition) what an item is, in a few lines.

On the inventory page the message lines describe the item being looked at
(under the mouse, in the controller's slot, or held): its name, what it
does (a weapon's dice, armour's protection), who can use it, and how it
compares with what the character has now - the damage a turn with it in
hand against the damage a turn as things are.

Only what the party knows is told: an unidentified item's magic doesn't
count (its name doesn't say it either).

No pygame here: describe() returns plain lines.
"""

from __future__ import annotations

import inventory
from items import FLAG_IDENTIFIED

INFO_COLOUR = 5                    # yellow (the message lines' colour code follows \x06)
LINE_CHARS = 44                    # what the message window fits

_CLASSES = ((1, "fighters"), (2, "mages"), (4, "clerics"), (8, "thieves"))
S_FOR = "For {}."
S_FOR_ALL = ""
S_DAMAGE = "Damage {}"
S_LARGE = " (large: {})"
S_TWO_HANDS = ", two-handed"
S_MAIN_HAND = ", main hand"
S_THROWN = ", thrown"
S_LAUNCHER = "Fires {}: damage {}"
S_ARMOR = "Armor class better by {}"
S_ARMOR_NOW = " (worn now: by {})"
S_CANT_USE = "{} can't use it."
S_DPT = "Damage per turn in hand: {} (now {})"
S_REFLECT = "Use: Reflect for the party, 12s."
S_FOOD = "Food: restores {}%."
_AMMO_NAMES = {16: "arrows", 18: "rocks"}


def _dice(d) -> str:
    n, sides, plus = d
    if sides <= 1:
        return str(n * max(1, sides) + plus)
    return f"{n}d{sides}" + (f"+{plus}" if plus > 0 else str(plus) if plus < 0 else "")


def _known_value(it) -> int:
    return it.value if it.flags & FLAG_IDENTIFIED else 0


def _classes(t) -> str:
    """"For fighters and clerics." - nothing when everyone can use it."""
    bits = t.allowed_classes & 0x0F
    if bits == 0x0F or not bits:
        return S_FOR_ALL
    names = [n for b, n in _CLASSES if bits & b]
    return S_FOR.format(names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1])


def _range(r) -> str:
    return "N/A" if r is None else f"{r[0]}-{r[1]}"


def _dpt_with(game, ci: int, item: int):
    """The damage a turn with the item in the main hand (what's there now
    put aside), counting only magic the party knows of."""
    import actions
    c = game.party[ci]
    it = game.items.items[item]
    hands, value = c.inventory[:2], it.value
    two = game.items.types[it.type].hands == 2
    try:
        it.value = _known_value(it)
        c.inventory[0] = item
        if two or c.inventory[1] == item:
            c.inventory[1] = 0
        return actions.damage_per_turn(game, ci)
    finally:
        it.value = value
        c.inventory[:2] = hands


def describe(game, ci: int, item: int) -> list[str]:
    """Up to three lines about the item, for the character whose inventory is open."""
    items = game.items
    if items is None or not item or not 0 < item < len(items.items):
        return []
    import actions
    it = items.items[item]
    if not 0 <= it.type < len(items.types):
        return [items.name(item)]
    t = items.types[it.type]
    kind = t.extra & 0x7F
    c = game.party[ci]
    name = items.name(item)
    if len(name) + 1 > LINE_CHARS and " " in name:      # (a long scroll: "Scroll of ...", its kind is in "For ...")
        name = name.split(" ", 1)[1]
    import reflect
    who = "" if reflect.is_shield(game, item) else _classes(t)     # (our change: the shield is anyone's)
    lines = [f"{name}. {who}" if who and len(name) + len(who) + 2 <= LINE_CHARS else name + "."]
    if who and len(lines[0]) == len(name) + 1:
        lines.append(who)
    can = inventory.usable(game, ci, item)
    if kind in (actions.KIND_MELEE, actions.KIND_THROWN) and t.dmg_small[1]:
        s = S_DAMAGE.format(_dice(t.dmg_small))
        if t.dmg_large != t.dmg_small:
            s += S_LARGE.format(_dice(t.dmg_large))
        s += S_TWO_HANDS if t.hands == 2 else S_MAIN_HAND if t.hands else ""
        if kind == actions.KIND_THROWN and it.type != actions.TYPE_ARROW:
            s += S_THROWN
        lines.append(s + ".")
    elif kind == actions.KIND_LAUNCHER:
        ammo = _AMMO_NAMES.get(actions.LAUNCHER_AMMO.get(it.type), "missiles")
        lines.append(S_LAUNCHER.format(ammo, _dice(t.dmg_small)) + S_TWO_HANDS + ".")
    elif kind == actions.KIND_WORN and t.armor_class:
        s = S_ARMOR.format(-t.armor_class + _known_value(it))
        worn = c.inventory[inventory.SLOT_ARMOR]
        if t.inv_flags & 2 and worn and worn != item:
            w = items.items[worn]
            s += S_ARMOR_NOW.format(-items.types[w.type].armor_class + _known_value(w))
        lines.append(s + ".")
    if reflect.is_shield(game, item):                   # (our change)
        lines.append(S_REFLECT)
    if kind == actions.KIND_FOOD:
        lines.append(S_FOOD.format(it.value))
    if not can:
        lines.append(S_CANT_USE.format(c.name))
    elif kind in (actions.KIND_MELEE, actions.KIND_THROWN, actions.KIND_LAUNCHER) and item not in c.inventory[:2] \
            and it.type != actions.TYPE_ARROW:
        new = _dpt_with(game, ci, item)
        if new is not None:                 # (None: a bow without arrows)
            lines.append(S_DPT.format(_range(new), _range(actions.damage_per_turn(game, ci))))
    return lines[:3]
