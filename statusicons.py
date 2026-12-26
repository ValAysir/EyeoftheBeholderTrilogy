"""(our addition) The status icons on the character portraits (enhanced graphics): which effects a character has.

Debuffs first, then buffs; the pictures are hires/common/ui/status/64/<name>.webp (cut from Assets/Icons.webp).
Buffs are general: one icon per kind of bonus, as the user's spell sheet (Spells.xlsx) groups them -
    ac           Armor, Shield, Protection from Evil (and its 10' radius), Magical Vestment
    hit_roll     Bless, Prayer (party effects), Aid
    haste        Haste (and a potion of speed)
    stoneskin    Stoneskin (while it has hits left)
    reflect      the Medusa Shield's Reflect (our change, reflect.py)
Debuffs: poisoned, paralyzed, petrified, starving (no food), unconscious (hit points under 1, not dead), cursed
(an equipped cursed item). Fear, blind, slowed, charmed, energy drain and diseased have pictures but the game has
no such conditions yet; dead has no icon.
"""
from __future__ import annotations

KEY = "ui/status/64/{}"
SIZE = 6                                   # game pixels on the 32x32 portrait (the enhanced view scales it up)
SPACING = 1

# effect flags (spells.SPELLS' effect_flags); party effects: bless 0x400, prayer 0x8000
AC_FLAGS = 0x1 | 0x8 | 0x800 | 0x4000
PARTY_ROLL = 0x400 | 0x8000
EFFECT_AID_HIT = 0x1000                    # (EOB2's character flag for the aid bonus to hit)
EFFECT_SPEED = 0x10000
ITEM_CURSED = 0x20


def _cursed(c, items) -> bool:
    table = getattr(items, "items", None)
    if not table:
        return False
    for slot in range(16):
        n = c.inventory[slot] if slot < len(c.inventory) else 0
        if n and 0 < n < len(table) and table[n].flags & ITEM_CURSED:
            return True
    return False


def icons_for(c, items=None, party_effects: int = 0) -> list:
    """The icon names for a character, debuffs then buffs (an empty list for the dead)."""
    if c.hp <= -10:
        return []
    out = []
    if c.flags & 0x02:
        out.append("poisoned")
    if c.flags & 0x04:
        out.append("paralyzed")
    if c.flags & 0x08:
        out.append("petrified")
    if getattr(c, "food", 1) <= 0:
        out.append("starving")
    if c.hp < 1:
        out.append("unconscious")
    if _cursed(c, items):
        out.append("cursed")
    e = c.effect_flags
    rem = getattr(c, "effects_remainder", None) or [0] * 4
    if e & AC_FLAGS:
        out.append("ac")
    if party_effects & PARTY_ROLL or e & EFFECT_AID_HIT or rem[3]:
        out.append("hit_roll")
    if e & EFFECT_SPEED:
        out.append("haste")
    if rem[1]:
        out.append("stoneskin")
    if getattr(c, "reflect_ms", 0) > 0 and not c.flags & 8:      # (our change: the Medusa Shield)
        out.append("reflect")
    return out


def layout(n: int, x: int, y: int, w: int = 32, h: int = 32, trim: float = 0):
    """Where n icons go: a row from the portrait's bottom left corner (at (x, y); `trim`: the left edge the enhanced
    view hides), flush with the edges; as many as fit."""
    x0 = x + trim
    n = min(n, int((w - trim + SPACING) // (SIZE + SPACING)))
    return [(x0 + i * (SIZE + SPACING), y + h - SIZE) for i in range(n)]
