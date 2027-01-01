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

"""
aesop.iteminfo3 - (our addition, as EOB1/2's iteminfo.py and actions.damage_per_turn) what an item of
EOB3's does, told in the message lines while it's looked at on the inventory page; and the damage a
turn on the character page, in the line EOB3 leaves empty under the armour class.

Everything comes from EOB3's own objects: an item's "report" (1 its flags, 2000 its icon, 2005 who
can use it, 2100-2102 its dice against large monsters, 2103-2105 against the others, 2200 a suit's
armour class, 2201 what a shield or ring adds) and the strength tables. Only what the party knows is
told: magic not known yet (UNKNOWN; EOB3 leaves the "+2" off its name) doesn't count in a description.
The character page's figure has it in, as EOB1/2's.

No Pygame here.
"""
from __future__ import annotations

from aesop import acts3, party3
from iteminfo import (LINE_CHARS, S_ARMOR, S_ARMOR_NOW, S_CANT_USE, S_DAMAGE, S_DPT, S_FOR, S_LARGE, S_THROWN,
                      S_TWO_HANDS, _dice, _range)

FLAGS, NAME, ICON, CLASSES, LARGE, SMALL, SUIT, ADDS = 1, 3, 2000, 2005, 2100, 2103, 2200, 2201
UNKNOWN = 2048                                   # (an item's own flags, W:itmflags)
THROWN, AMMO, NO_STRENGTH, TWO_HANDS, FOOD = 4, 256, 0x20000, 0x100000, 0x200000
S_LAUNCHER, S_LAUNCHER_ARMED = "Fires {}", "Fires {}: damage {} each"
S_FOOD = "Food."
TABLES, UTILS = 2003, 2004                       # (EOB3's own helpers, always there)
FIST = (1, 2, 0)                                 # ("bare hands")
ROCK_ICON = 33
BODY_ARMOR = 14                                  # the inventory's slot for a suit
EVERYONE = 63                                    # 1 fighters, 2 mages, 4 clerics, 8 thieves, 16 paladins, 32 rangers
_CLASSES = ((2, "mages"), (4, "clerics"), (8, "thieves"))
LABEL_COLOUR, VALUE_COLOUR = 10, 11              # (the character page's own)
DPT_AT, DPT_VALUE_X, DPT_WINDOW = (182, 131), 275, 97


def ask(rt, item: int, what: int) -> int:
    """An item's "report"; one it has no answer for comes back as the question."""
    return rt.objects.send(item, acts3.msg(rt, "report"), [what])


def alive(rt, item: int) -> bool:
    ob = rt.objects
    return 0 < item < 0x8000 and ob.lookup(item) >= 0 and ob.is_a(ob.class_of(item), "items")


def name(rt, item: int) -> str:
    """As EOB3 prints it ("print name"), the words caught instead of shown."""
    scr, got, heard = rt.screen, [], rt.on_string
    had = scr.__dict__.get("print_text")
    scr.print_text = lambda wnd, text: got.append(text)
    rt.on_string = None
    try:
        rt.objects.send(item, acts3.msg(rt, "print name"), [0])
    finally:
        rt.on_string = heard
        if had is None:
            del scr.print_text
        else:
            scr.print_text = had
    return " ".join("".join(got).split())


def bonus(rt, item: int) -> int:
    """A weapon's or a suit's magic (EOB3's "arms" keep it)."""
    ob = rt.objects
    if not ob.is_a(ob.class_of(item), "arms"):
        return 0
    c = ob.cls("arms")
    v = ob.statics(item)[c.base + c.public["B:bonus"]]
    return v - 256 if v > 127 else v


def known_bonus(rt, item: int) -> int:
    S, b = rt.objects.statics(item), rt.objects.cls("items").base
    return 0 if int.from_bytes(S[b:b + 2], "little") & UNKNOWN else bonus(rt, item)


def strength(rt, pc) -> int:
    """What the character's strength adds to a blow."""
    return rt.objects.send(TABLES, acts3.msg(rt, "strength damage bonus"), [pc.obj])


def usable(rt, pc, item: int) -> bool:
    return bool(rt.objects.send(UTILS, acts3.msg(rt, "usable item"), [pc.obj, item]))


def dice(rt, item: int, which: int = SMALL) -> tuple:
    return tuple(ask(rt, item, which + k) for k in range(3))


def inventory(rt, pc) -> list:
    ob = rt.objects
    S, b = ob.statics(pc.obj), ob.cls("PC").base + party3.INVENTORY
    return [party3._w(S, b + 2 * k) for k in range(party3.INVENTORY_SLOTS)]


def hands(rt, pc) -> tuple:
    inv = inventory(rt, pc)
    return tuple(inv[k] if alive(rt, inv[k]) else 0 for k in acts3.HAND_SLOT)


def _is(rt, item: int, cls: str) -> bool:
    ob = rt.objects
    return ob.has_class(cls) and ob.is_a(ob.class_of(item), cls)


def _ammo(rt, pc, launcher: int) -> int:
    """What a bow / sling would shoot next: the quiver's first, a rock from the pack; 0 for none."""
    if _is(rt, launcher, "bows"):
        ob = rt.objects
        c = ob.cls("PC")
        first = party3._w(ob.statics(pc.obj), c.base + c.public["W:quiver"])
        return first if alive(rt, first) else 0
    return next((i for i in inventory(rt, pc) if alive(rt, i) and ask(rt, i, ICON) == ROCK_ICON), 0)


def is_launcher(rt, item: int) -> bool:
    return _is(rt, item, "bows") or _is(rt, item, "sling")


def damage(rt, pc, item: int, known: bool = False):
    """(least, most) of one attack with the item (0: a bare fist) against all but the largest monsters, as
    "weapon damage" works it out; None if it isn't one to attack with. `known`: only magic the party knows."""
    if not item:
        n, sides, plus = FIST
        add = strength(rt, pc)
    elif is_launcher(rt, item):
        shot = _ammo(rt, pc, item)
        if not shot:
            return None
        n, sides, plus = dice(rt, shot)
        add = bonus(rt, shot) + (known_bonus(rt, item) if known else bonus(rt, item))     # (rules3: the bow's too)
    elif _is(rt, item, "weapons") and not ask(rt, item, FLAGS) & AMMO:
        flags = ask(rt, item, FLAGS)
        n, sides, plus = dice(rt, item)
        add = known_bonus(rt, item) if known else bonus(rt, item)
        if not flags & (THROWN | NO_STRENGTH):     # (what's thrown goes without the arm's strength)
            add += strength(rt, pc)
    else:
        return None
    if item and not usable(rt, pc, item):
        return None
    return max(0, n + plus + add), max(0, n * sides + plus + add)


def per_turn(rt, pc, held=None, known: int = 0):
    """Least-most damage a turn: every hand with a weapon, added; fists only with both hands empty;
    None: no hand can attack. (`held`: these two in hand instead; `known`: of that one only the magic known)"""
    held = hands(rt, pc) if held is None else held
    total, some = [0, 0], False
    for item in held:
        if not item and any(held):
            continue
        r = damage(rt, pc, item, known=bool(item) and item == known)
        if r is not None:
            total, some = [total[0] + r[0], total[1] + r[1]], True
    return tuple(total) if some else None


def _classes(rt, item: int) -> str:
    """"For fighters and clerics." - nothing when everyone can use it (warriors as one, EOB1/2's fighters)."""
    bits = ask(rt, item, CLASSES) & EVERYONE
    if bits in (0, EVERYONE) or ask(rt, item, CLASSES) < 0:
        return ""
    names = ["fighters"] if bits & 1 else [n for b, n in ((16, "paladins"), (32, "rangers")) if bits & b]
    names += [n for b, n in _CLASSES if bits & b]
    return S_FOR.format(names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1])


def describe(rt, pc, item: int) -> list:
    """Up to three lines about the item, for the character whose inventory is open."""
    if not alive(rt, item):
        return []
    title, who = name(rt, item), _classes(rt, item)
    lines = [f"{title}. {who}" if who and len(title) + len(who) + 2 <= LINE_CHARS else title + "."]
    if who and len(lines[0]) == len(title) + 1:
        lines.append(who)
    flags = ask(rt, item, FLAGS)
    two = S_TWO_HANDS if flags & TWO_HANDS else ""
    weapon = False
    if is_launcher(rt, item):
        weapon = True
        shot = _ammo(rt, pc, item)
        what = "arrows" if _is(rt, item, "bows") else "rocks"
        n, sides, plus = dice(rt, shot) if shot else (0, 0, 0)
        lines.append((S_LAUNCHER_ARMED.format(what, _dice((n, sides, plus + known_bonus(rt, item)))) if shot
                      else S_LAUNCHER.format(what)) + two + ".")
    elif _is(rt, item, "weapons"):
        small, large = dice(rt, item), dice(rt, item, LARGE)
        s = S_DAMAGE.format(_dice(small))
        if small != large:
            s += S_LARGE.format(_dice(large))
        weapon = not flags & AMMO
        lines.append(s + two + (S_THROWN if weapon and flags & THROWN else "") + ".")
    elif _is(rt, item, "armor"):
        better = _armour(rt, item)
        if better > 0:
            s = S_ARMOR.format(better)
            worn = inventory(rt, pc)[BODY_ARMOR]
            if ask(rt, item, SUIT) != SUIT and alive(rt, worn) and worn != item:
                s += S_ARMOR_NOW.format(_armour(rt, worn))
            lines.append(s + ".")
    if flags & FOOD:
        lines.append(S_FOOD)
    if not usable(rt, pc, item):
        lines.append(S_CANT_USE.format(pc.name))
    elif weapon and item not in hands(rt, pc):
        new = per_turn(rt, pc, (item, 0) if two else (item, hands(rt, pc)[1]), known=item)
        if new is not None:                        # (None: a bow without arrows)
            lines.append(S_DPT.format(_range(new), _range(per_turn(rt, pc))))
    if len(lines) > 3 and lines[1] == who:         # (a long name: who can use it goes, not how it compares)
        del lines[1]
    return lines[:3]


def _armour(rt, item: int) -> int:
    suit = ask(rt, item, SUIT)
    if suit != SUIT:
        return 10 - suit + known_bonus(rt, item)
    adds = ask(rt, item, ADDS)
    return (0 if adds == ADDS else -adds) + known_bonus(rt, item)


def character_page(rt, pc) -> None:
    """DMG PER TURN under the armour class, as EOB1/2's page has it, printed as EOB3 prints the rest."""
    scr = rt.screen
    r = per_turn(rt, pc)
    scr.text_window(DPT_WINDOW, (178, 0, 319, 167))
    scr.text_style(DPT_WINDOW, scr.res.find("6x8 font"), 0)
    for text, x, colour in (("DMG PER TURN", DPT_AT[0], LABEL_COLOUR), (_range(r), DPT_VALUE_X, VALUE_COLOUR)):
        scr.text_color(DPT_WINDOW, colour)
        scr.text_xy(DPT_WINDOW, x, DPT_AT[1])
        scr.print_text(DPT_WINDOW, text)
    scr.dirty = True
