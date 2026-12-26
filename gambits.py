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
gambits.py - Gambits (our addition, after Final Fantasy XII and Dragon Age:
Origins): each character's list of "condition -> action" rules, tried from
the top whenever the character is free to act; the first whose condition
holds and whose action can be done now is done - so higher ones always
come first, and a lower one only acts while those above it don't apply
(or can't act just now: hand resting, spell not memorised, no potion).

How many a character gets (slots()): fighting classes (fighter, ranger,
paladin, thief and their mixes without magic) one every two levels -
levels 1-2: one, 3-4: two...; mages, clerics and any multi-class with
mage or cleric one a level. The highest of a multi-class's levels counts.
At most MAX_GAMBITS.

Conditions                               Target of the action
    Any enemy        a foe ahead, near or distant (any of
                     the next three)                       the foe
    Single enemy     one foe in the square ahead          the foe ahead
    Distant enemy    none ahead; a foe 2-3 squares on,    (missiles and
                     nothing in between                    spells fly there)
    Multiple enemy   two or more in the square ahead
    Undead enemy     an undead foe (skeleton, zombie,      the foe
                     wight) in the square ahead
    Enemy at side/back   none ahead; a foe in the square   that side
                     to the left, right or behind
    HP < 80/50/30/10%    the character's own hit points    the character
    Self poisoned                                          the character
    Ally HP < ...    another party member's                that ally (the
    Ally poisoned / paralysed                              worst off first)
    Ally dead        dead (not an elf - those can't be     that ally
                     raised)
    Anyone hungry    food under HUNGRY_FOOD%, self too     the hungriest
    Fight, not blessed / no Prayer / no Armor / no Shield / not hasted /
    no Prot-Evil     a foe ahead or beside, and that       the character
                     spell's effect isn't on (Bless,
                     Prayer: the party's; the rest the
                     character's own)

Actions
    Left / right hand attack   the weapon in that hand (as on the inventory
                               screen: left = the top hand box): melee only
                               from the front row at a foe ahead; thrown and
                               bow/sling at a foe ahead or distant, on the
                               side the shot flies down. Never at thin air,
                               never with an empty hand.
    A spell                    chosen from the character's class's spell
                               list(s) (mage; cleric, also paladins; none for
                               fighters, rangers, thieves); done only if the
                               character has it memorised and holds the
                               spellbook (mage) / holy symbol (cleric), the
                               book isn't resting after a cast, and (for
                               touch spells) a hand is free.
    Best attack                whichever hand can attack now (left first).
    Offense, low-high /        the first attack spell the character has
    high-low                   memorised and can cast, by spell level from
                               the weakest / the strongest.
    Protect, low-high /        likewise the protections (Armor, Shield,
    high-low                   Bless, Haste...), passing over any whose
                               effect is on already (on the target, or the
                               party's).
    Healing potion             a Potion of Healing (or else Extra Healing)
                               from anyone's pack goes to the target; not
                               wasted on someone at full health.
    Antidote potion            likewise a Potion of Cure Poison, for a
                               poisoned target.
    Eat a ration               a ration (iron rations first) from anyone's
                               pack fed to the target; not if they're full.
    Turn undead                clerics and paladins holding a holy symbol:
                               the original's turning (spellCallback_start_
                               turnUndead) at the undead ahead, each monster
                               tried once; cleric level, paladin level - 2.
    Face the enemy             turn the party towards a foe beside/behind.

A character acts by gambit only when conscious and not paralysed, while
nothing else holds the game (camp, dialogs, letters, a spell waiting for
its target). After acting, a character rests GAMBIT_REST_MS before the
next gambit (attacks and spells also rest their hand / book as usual).
Gambits can be switched off per character (the sheet's ON/OFF).

The third inventory page (after the stats) edits them: Sheet holds its
cursor and the open choice list. Pure Python, no Pygame.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

MAX_GAMBITS = 12
GAMBIT_REST_MS = 1000
DISTANT_RANGE = 3                 # squares ahead a "distant" foe may be

CONDITIONS = (
    ("any", "Any enemy"),
    ("single", "Single enemy"),
    ("distant", "Distant enemy"),
    ("multiple", "Multiple enemies"),
    ("undead", "Undead enemy"),
    ("flank", "Enemy at side/back"),
    ("hp80", "HP < 80%"),
    ("hp50", "HP < 50%"),
    ("hp30", "HP < 30%"),
    ("hp10", "HP < 10%"),
    ("selfpoison", "Self poisoned"),
    ("ally80", "Ally HP < 80%"),
    ("ally50", "Ally HP < 50%"),
    ("ally30", "Ally HP < 30%"),
    ("ally10", "Ally HP < 10%"),
    ("poisoned", "Ally poisoned"),
    ("paralysed", "Ally paralysed"),
    ("dead", "Ally dead"),
    ("hungry", "Anyone hungry"),
    ("nobless", "Fight, not blessed"),
    ("noprayer", "Fight, no Prayer"),
    ("noarmor", "Fight, no Armor"),
    ("noshield", "Fight, no Shield"),
    ("nohaste", "Fight, not hasted"),
    ("noevil", "Fight, no ProtEvil"),
)
CONDITION_NAMES = dict(CONDITIONS)
ENEMY_CONDITIONS = ("any", "single", "distant", "multiple")
HP_LIMITS = {"80": 0.8, "50": 0.5, "30": 0.3, "10": 0.1}
HUNGRY_FOOD = 30                  # "hungry": food under this (of 100)
# The buff conditions: (party effect?, the effect flag) - spells.SPELLS' effect_flags
BUFFS = {"nobless": (True, 0x400), "noprayer": (True, 0x8000), "noarmor": (False, 0x1),
         "noshield": (False, 0x8), "nohaste": (False, 0x10000), "noevil": (False, 0x800)}
SPELL_RAISE_DEAD = 48

S_NONE = "- none -"
S_TITLE = "GAMBITS"
S_ON, S_OFF = "ON", "OFF"
S_CONDITION, S_ACTION = "CONDITION", "ACTION"
S_BACK = "BACK"
S_EMPTY = "(empty)"
S_NO_SLOTS = "No gambits yet."

POTION_HEALING, POTION_EXTRA_HEALING = 2, 3      # potion item values (healing, extra healing)
POTION_CURE_POISON = 8
TYPE_POTION_KIND = 14


def _spell_names(T) -> dict:
    """{"spell:N": name} for a game's tables (as spell_actions builds them)."""
    out = {}
    ident = getattr(T, "IDENTIFY_ADDITION", None)
    for n, name in enumerate(T.MAGE_LIST):
        if n and name and n not in T.GAMBIT_SKIP_MAGE:
            out[f"spell:{ident[1] if ident and n == ident[0] else n}"] = name
    for n, name in enumerate(T.CLERIC_LIST):
        if n and name:
            out[f"spell:{n + T.CLERIC_OFFSET}"] = name
    return out


def translate_spells(data, from_tables, to_tables):
    """(trilogy build) Gambits (to_json's form) made in one game, for another:
    each "spell:N" by its spell's name - the numbers differ between the games
    (EOB2's cleric spells start at 33, not 25) - and dropped if the other
    game hasn't that spell (EOB1's Identify)."""
    if not isinstance(data, dict):
        return data
    have = _spell_names(from_tables)
    want = {name.lower(): key for key, name in _spell_names(to_tables).items()}
    out = []
    for a, b in data.get("list") or []:
        if isinstance(b, str) and b.startswith("spell:"):
            b = want.get(str(have.get(b, "")).lower(), "")
        out.append([a, b])
    return dict(data, list=out)


def spell_actions() -> tuple:
    """The spells a gambit can cast, from the current game's lists (less
    T.GAMBIT_SKIP_MAGE: EOB1's Read Magic and Knock aren't spells there)."""
    import spells
    from games import T
    out = []
    for n, name in enumerate(spells.MAGE_LIST):
        if n and name and n not in T.GAMBIT_SKIP_MAGE:
            out.append((f"spell:{spells.spell_number(0, n)}", name))
    for n, name in enumerate(spells.CLERIC_LIST):
        if n and name:
            out.append((f"spell:{n + spells.CLERIC_OFFSET}", name))
    return tuple(out)


# (our addition) Magic by spell level: the attack spells / the protections a character has
# memorised, the first castable from the weakest or the strongest (by the list's spell names,
# the same in both games)
OFFENSE_SPELLS = {"burning hands", "magic missile", "shocking grasp", "m's acid arrow", "stinking cloud",
                  "fireball", "flame arrow", "hold person", "lightning bolt", "vampiric touch", "fear",
                  "ice storm", "cloudkill", "cone of cold", "hold monster", "disintegrate", "flesh to stone",
                  "finger of death", "power word stun", "bigby's fist", "cause light wnds", "cause serious",
                  "cause critical", "flame strike", "slay living", "harm"}
PROTECT_SPELLS = {"armor", "shield", "blur", "invisibility", "haste", "invisibility 10'", "stoneskin",
                  "imp invisibility", "bless", "protect-evil", "aid", "magical vestment", "prayer",
                  "protect-evil 10'"}
MAGIC_ACTIONS = (("offense_up", "Offense, low-high"), ("offense_down", "Offense, high-low"),
                 ("protect_up", "Protect, low-high"), ("protect_down", "Protect, high-low"))

BASIC_ACTIONS = (("hand0", "Left hand attack"), ("hand1", "Right hand attack"), ("best", "Best attack"),
                 ("potion", "Healing potion"), ("curepotion", "Antidote potion"), ("eat", "Eat a ration"),
                 ("face", "Face the enemy"))
TURN_ACTION = ("turn", "Turn undead")             # (clerics and paladins)


def __getattr__(name):
    """(trilogy build) ACTIONS and ACTION_NAMES follow the current game."""
    if name == "ACTIONS":
        return BASIC_ACTIONS + (TURN_ACTION,) + MAGIC_ACTIONS + spell_actions()
    if name == "ACTION_NAMES":
        return dict(BASIC_ACTIONS + (TURN_ACTION,) + MAGIC_ACTIONS + spell_actions())
    raise AttributeError(name)


MAGE_TYPES, CLERIC_TYPES = (1,), (2, 4)          # class types casting each list (paladins: cleric)


def actions_for(c) -> list:
    """The actions a character can choose from: the hands and the potion,
    then the spells of their class's lists only (mage, cleric - paladins
    the cleric list; fighters, rangers and thieves none)."""
    import spells
    from party import CLASS_TYPES
    types = CLASS_TYPES[c.cls] if c is not None and 0 <= c.cls < len(CLASS_TYPES) else ()
    out = list(BASIC_ACTIONS)
    if any(t in CLERIC_TYPES for t in types):
        out.append(TURN_ACTION)
    if any(t in CLERIC_TYPES + MAGE_TYPES for t in types):
        out += MAGIC_ACTIONS
    for key, name in spell_actions():
        cleric = spells.list_number(int(key[6:]))[0] == 1
        if any(t in (CLERIC_TYPES if cleric else MAGE_TYPES) for t in types):
            out.append((key, name))
    return out


# --- How many --------------------------------------------------------------------------

def slots(c) -> int:
    """How many gambits a character has."""
    from party import CLASS_TYPES
    types = [t for t in CLASS_TYPES[c.cls] if t >= 0] if 0 <= c.cls < len(CLASS_TYPES) else []
    level = max([c.levels[i] for i, t in enumerate(CLASS_TYPES[c.cls]) if t >= 0] or [1]) \
        if types else 1
    level = max(1, level)
    n = level if (1 in types or 2 in types) else math.ceil(level / 2)
    return max(0, min(MAX_GAMBITS, n))


def gambits_of(c) -> list:
    """The character's gambits, [condition, action] each ("" = not set),
    as many as slots() (a level lost keeps the extra ones, unused)."""
    g = getattr(c, "gambits", None)
    if g is None:
        g = c.gambits = []
    n = slots(c)
    while len(g) < n:
        g.append(["", ""])
    return g


# --- Looking around --------------------------------------------------------------------

def foes_ahead(game) -> tuple[int, int]:
    """(distance, how many) of the nearest hostile monsters straight ahead,
    up to DISTANT_RANGE squares, with nothing closed in between; (0, 0) if none."""
    if game.monsters is None:
        return 0, 0
    from game import DELTAS, block_of, turn
    from monsters import MODE_FRIENDLY
    import reflect
    p = game.player
    dx, dy = DELTAS[p.facing]
    x, y = p.x, p.y
    for dist in range(1, DISTANT_RANGE + 1):
        x, y = x + dx, y + dy
        if not game.level.in_bounds(x, y) or not game.level.passable(x, y, turn(p.facing, 2)):
            return 0, 0
        foes = [m for m in game.monsters.at(block_of(x, y)) if m.mode != MODE_FRIENDLY and not reflect.is_stone(m)]
        if foes:
            return dist, len(foes)
        if game.monsters.count(block_of(x, y)):
            return 0, 0                               # (friendly ones stand in the way)
    return 0, 0


def _hostile_at(game, block: int) -> list:
    from monsters import MODE_FRIENDLY
    import reflect            # (our change: a stone one is left standing - it may be holding a plate down)
    return [m for m in game.monsters.at(block)
            if m.mode != MODE_FRIENDLY and m.hp > 0 and not reflect.is_stone(m)] if block else []


def undead_ahead(game, untried: bool = False) -> list:
    """The undead foes in the square ahead (`untried`: only those not yet
    turned at - the original's monster flag 0x10)."""
    if game.monsters is None:
        return []
    from game import DELTAS, block_of
    p = game.player
    dx, dy = DELTAS[p.facing]
    if not game.level.in_bounds(p.x + dx, p.y + dy):
        return []
    return [m for m in _hostile_at(game, block_of(p.x + dx, p.y + dy))
            if m.kind.type_flags & 4 and not (untried and m.flags & 0x10)]


def flank_side(game):
    """None ahead, but a foe in the square left, right or behind: the turns
    (-1, 1 or 2) to face it, or None."""
    if game.monsters is None or foes_ahead(game)[0] == 1:
        return None
    from game import DELTAS, block_of, turn
    p = game.player
    for steps in (-1, 1, 2):
        d = turn(p.facing, steps)
        x, y = p.x + DELTAS[d][0], p.y + DELTAS[d][1]
        if game.level.in_bounds(x, y) and _hostile_at(game, block_of(x, y)):
            return steps
    return None


def in_fight(game) -> bool:
    return foes_ahead(game)[0] > 0 or flank_side(game) is not None


def _dead(c) -> bool:
    """Dead, and can be raised (elves can't - spells._start_raise_dead)."""
    return bool(c.flags & 1) and c.hp <= -10 and (c.race_sex >> 1) != 1


def _hp_fraction(c) -> float:
    return c.hp / c.hp_max if c.hp_max > 0 else 1.0


def _alive(c) -> bool:
    return bool(c.flags & 1) and c.hp > -10


def condition_target(game, ci: int, cond: str):
    """Does `cond` hold for character ci? The target (a party index, or
    "foe") - or None."""
    party = game.party
    c = party[ci]
    if cond in ENEMY_CONDITIONS:
        dist, n = foes_ahead(game)
        if (cond == "any" and dist > 0) or (cond == "single" and dist == 1 and n == 1) or (cond == "multiple" and dist == 1 and n > 1) \
                or (cond == "distant" and dist > 1):
            return "foe"
        if cond == "any" and ci > 1:                   # (the ranks behind: a foe beside / behind in reach)
            import actions
            if any(actions.melee_reach(game, ci, c.inventory[h]) is not None for h in (0, 1)):
                return "flank:0"
        return None
    if cond == "undead":
        return "foe" if undead_ahead(game) else None
    if cond == "flank":
        steps = flank_side(game)
        return None if steps is None else f"flank:{steps}"
    if cond in BUFFS:
        party_wide, flag = BUFFS[cond]
        on = (getattr(game, "party_effects", 0) if party_wide else c.effect_flags) & flag
        return ci if not on and in_fight(game) else None
    if cond.startswith("hp") and cond[2:] in HP_LIMITS:
        return ci if _hp_fraction(c) < HP_LIMITS[cond[2:]] else None
    if cond == "selfpoison":
        import rules
        return ci if c.flags & rules.FLAG_POISONED else None
    if cond == "dead":
        dead = [i for i, a in enumerate(party[:6]) if i != ci and _dead(a)]
        return dead[0] if dead else None
    if cond == "hungry":
        hungry = [(a.food, i) for i, a in enumerate(party[:6]) if _alive(a) and a.food < HUNGRY_FOOD]
        return min(hungry)[1] if hungry else None
    allies = [(i, a) for i, a in enumerate(party[:6]) if i != ci and _alive(a)]
    if cond.startswith("ally") and cond[4:] in HP_LIMITS:
        hurt = [(_hp_fraction(a), i) for i, a in allies if _hp_fraction(a) < HP_LIMITS[cond[4:]]]
        return min(hurt)[1] if hurt else None
    if cond in ("poisoned", "paralysed"):
        import rules
        bit = rules.FLAG_POISONED if cond == "poisoned" else rules.FLAG_PARALYSED
        hit = [i for i, a in allies if a.flags & bit]
        return hit[0] if hit else None
    return None


# --- Doing -----------------------------------------------------------------------------

def _would_strike_stone(game, ci: int, item: int) -> bool:
    """(our change) Would the blow land on a monster turned to stone? (It would crumble.)"""
    import actions
    import reflect
    from game import DELTAS, block_of
    if not reflect.enabled() or game.combat is None:
        return False
    if ci > 1:
        reach = actions.melee_reach(game, ci, item)
        if reach is None:
            return False
    else:
        p = game.player
        reach = block_of(p.x + DELTAS[p.facing][0], p.y + DELTAS[p.facing][1]), None
    m = game.combat.closest_monster(ci, *reach)
    return m is not None and reflect.is_stone(m)


def _hand_attack(game, ci: int, hand: int, dist: int, do: bool) -> bool:
    import actions
    import inventory
    c = game.party[ci]
    item = c.inventory[hand]
    if not item or game.items is None or (dist <= 0 and not (ci > 1 and _melee_only(game, ci, item))):
        return False
    if not inventory.hand_usable(game, ci, hand) or c.disabled_slots & (1 << hand):
        return False
    kind = actions.kind_of(game, item)
    if kind == actions.KIND_MELEE:
        if (ci > 1 and actions.melee_reach(game, ci, item) is None) or (ci <= 1 and dist != 1):
            return False                              # (the ranks behind: beside / behind - melee_reach)
        if _would_strike_stone(game, ci, item):
            return False
    elif kind == actions.KIND_LAUNCHER:
        if not _has_ammo(game, ci, item):
            return False
    elif kind != actions.KIND_THROWN:
        return False
    if kind in (actions.KIND_LAUNCHER, actions.KIND_THROWN) and dist > 0 and not foe_in_lane(game, ci, dist):
        return False                                  # (our addition: the shot would fly past)
    if do:
        actions.use_hand(game, ci, hand)
    return True


def shot_lane(game, ci: int) -> set:
    """The places in a square a character's missile passes through (its side
    of each square ahead: the flight table from where it starts)."""
    import actions
    from game import _FLIGHT_NEXT
    d, pos = game.player.facing, actions._launch_pos(game, ci)
    lane, entered = set(), False
    for _ in range(8):
        nxt = _FLIGHT_NEXT[(d << 2) + pos]
        pos = nxt & 3
        if nxt & 0x80:
            if entered:
                break
            entered = True
        if entered:
            lane.add(pos)
    return lane


def foe_in_lane(game, ci: int, dist: int) -> bool:
    """(our addition) Is a foe `dist` squares ahead where this character's
    missile will pass (on its side, or filling the square)? Monsters that
    lose a partner don't close up, so one left on the far side can't be hit."""
    from game import DELTAS, block_of
    from monsters import POS_MIDDLE
    p = game.player
    dx, dy = DELTAS[p.facing]
    block = block_of(p.x + dx * dist, p.y + dy * dist)
    lane = shot_lane(game, ci)
    return any(m.pos in lane or m.pos == POS_MIDDLE for m in _hostile_at(game, block))


def _melee_only(game, ci: int, item: int) -> bool:
    """A melee weapon, and a foe beside or behind in this character's reach."""
    import actions
    if actions.kind_of(game, item) == actions.KIND_MELEE or (ci // 2 == 1 and actions.has_reach(game, item)):
        return actions.melee_reach(game, ci, item) is not None
    return False


def _has_ammo(game, ci: int, launcher: int) -> bool:
    import actions
    from party import SLOT_QUIVER
    items = game.items
    c = game.party[ci]
    ammo = actions.LAUNCHER_AMMO.get(items.items[launcher].type)
    if ammo is None:
        return False
    if ammo == actions.TYPE_ARROW:
        return bool(c.inventory[SLOT_QUIVER]) or any(
            c.inventory[h] and items.items[c.inventory[h]].type == ammo for h in (0, 1))
    return any(i and items.items[i].type == ammo for i in c.inventory)


def find_healing_potion(game):
    """(party index, slot) of a Potion of Healing anyone carries (else Extra
    Healing), or None."""
    if game.items is None:
        return None
    import actions
    best = None
    for value in (POTION_HEALING, POTION_EXTRA_HEALING):
        for i, c in enumerate(game.party[:6]):
            if not c.flags & 1:
                continue
            for slot, item in enumerate(c.inventory):
                if item and 0 < item < len(game.items.items) and actions.kind_of(game, item) == actions.KIND_POTION \
                        and game.items.items[item].value == value:
                    return i, slot
    return best


def _potion(game, ci: int, target: int, do: bool) -> bool:
    t = game.party[target]
    if not _alive(t) or t.hp >= t.hp_max:
        return False
    found = find_healing_potion(game)
    if found is None:
        return False
    if do:
        import actions
        actions.drink_potion(game, found[0], found[1], drinker=target)
        game.items.changes += 1
    return True


def find_potion(game, value: int):
    """(party index, slot) of a potion of `value` anyone carries, or None."""
    if game.items is None:
        return None
    import actions
    for i, c in enumerate(game.party[:6]):
        if not c.flags & 1:
            continue
        for slot, item in enumerate(c.inventory):
            if item and 0 < item < len(game.items.items) and actions.kind_of(game, item) == actions.KIND_POTION \
                    and game.items.items[item].value == value:
                return i, slot
    return None


def _cure_potion(game, ci: int, target: int, do: bool) -> bool:
    import rules
    t = game.party[target]
    if not _alive(t) or not t.flags & rules.FLAG_POISONED:
        return False
    found = find_potion(game, POTION_CURE_POISON)
    if found is None:
        return False
    if do:
        import actions
        actions.drink_potion(game, found[0], found[1], drinker=target)
        game.items.changes += 1
    return True


def find_ration(game):
    """(party index, slot) of a ration anyone carries - iron rations first - or None."""
    if game.items is None:
        return None
    from inventory import TYPE_IRON_RATIONS, TYPE_RATIONS
    for kind in (TYPE_IRON_RATIONS, TYPE_RATIONS):
        for i, c in enumerate(game.party[:6]):
            if not c.flags & 1:
                continue
            for slot, item in enumerate(c.inventory):
                if item and 0 < item < len(game.items.items):
                    it = game.items.items[item]
                    if it.type == kind and it.value != -1:
                        return i, slot
    return None


def _eat(game, ci: int, target: int, do: bool) -> bool:
    """(as inventory.eat_held_item, from anyone's pack)"""
    import rules
    t = game.party[target]
    if not rules.test_character(t, 0x0D) or t.food >= 100:
        return False
    found = find_ration(game)
    if found is None:
        return False
    if do:
        import audio
        owner, slot = game.party[found[0]], found[1]
        item = owner.inventory[slot]
        t.food = min(100, t.food + game.items.items[item].value)
        audio.play(9)
        game.items.free(item)
        owner.inventory[slot] = 0
        game.items.changes += 1
    return True


MSG_TURN_UNDEAD = "{} uses the power to turn undead!"


def turning_level(c) -> int:
    """Turn undead's level: a cleric's level, a paladin's - 2 (turnUndeadAuto); 0: can't."""
    import spells
    i = spells._level_index(c, 2)
    if i > -1:
        return c.levels[i]
    i = spells._level_index(c, 4)
    return max(0, c.levels[i] - 2) if i > -1 else 0


def _turn_undead(game, ci: int, do: bool) -> bool:
    """The original's turning (spellCallback_start_turnUndead / turnUndeadHit)
    at the undead ahead, each monster tried once."""
    import actions
    c = game.party[ci]
    level = turning_level(c)
    if level <= 0 or not _holds_book(game, ci, True):
        return False
    foes = undead_ahead(game, untried=True)
    if not foes:
        return False
    if not do:
        return True
    import audio
    from games import T
    import rules
    roll = rules.roll_dice(game.rng, 1, 20)
    hit = False
    for m in foes:
        m.flags |= 0x10
        e = T.TURN_UNDEAD_EFFECT[min(len(T.TURN_UNDEAD_EFFECT) - 1,
                                     m.kind.turn_undead_resist * 14 + min(level, 14))]
        if e == 255:                                   # destroyed
            import combat
            game.combat.damage_monster(m, 500, True, ci, f"The {combat.monster_name(game, m)} is destroyed!")
        elif roll < e:
            continue
        else:                                          # turned: flees a while
            from monsters import next_direction
            m.mode, m.spell_left = 0, 40
            m.flags |= 8
            game.mover.next_step(m, -1, (next_direction(m.block, game.mover.party_block) ^ 4) >> 1)
        hit = True
    if hit:
        game.show(MSG_TURN_UNDEAD.format(c.name))
        audio.play(95)
    game.monsters.changes += 1
    return True


def memorised_slot(c, spell: int) -> int:
    """Where the character has `spell` memorised (index in the mage or
    cleric slot list), or -1."""
    import spells
    book_type, n = spells.list_number(spell)
    cleric = book_type == 1
    slots_ = c.cleric_spells if cleric else c.mage_spells
    for lv in range(5):
        for k in range(9):
            if slots_[lv * 10 + k] == n:
                return lv * 10 + k
    return -1


def _holds_book(game, ci: int, cleric: bool) -> bool:
    import actions
    c = game.party[ci]
    want = actions.KIND_SYMBOL if cleric else actions.KIND_BOOK
    return any(c.inventory[h] and actions.kind_of(game, c.inventory[h]) == want for h in (0, 1))


def _spell(game, ci: int, spell: int, target: int, do: bool) -> bool:
    import spells
    if game.items is None or not 0 < spell < len(spells.SPELLS):
        return False
    c = game.party[ci]
    cleric = spells.list_number(spell)[0] == 1
    where = memorised_slot(c, spell)
    if where < 0 or not _holds_book(game, ci, cleric) or c.disabled_slots & spells.BOOK_SLOT_DISABLED:
        return False
    s = spells.SPELLS[spell]
    if s.flags & 0x400 and c.inventory[0] and c.inventory[1]:
        return False                                   # (touch spells need a free hand)
    if spell == SPELL_RAISE_DEAD:
        if not _dead(game.party[target]):
            return False                               # (only on the dead)
    elif s.flags & 0x20 and not _alive(game.party[target]):
        return False
    if do:
        spells.cast_memorised(game, ci, spell, where, target)
    return True


def spell_level(spell: int) -> int:
    """A spell's level (1-5; the lists' MAGE_LEVELS / CLERIC_LEVELS)."""
    import spells
    book_type, n = spells.list_number(spell)
    levels = spells.CLERIC_LEVELS if book_type == 1 else spells.MAGE_LEVELS
    return levels[n - 1] if 0 < n <= len(levels) else 0


def magic_order(c, protect: bool, strongest_first: bool) -> list:
    """The character's attack spells (or protections) by level, weakest or
    strongest first (in the list's order within a level)."""
    want = PROTECT_SPELLS if protect else OFFENSE_SPELLS
    found = [(spell_level(int(k[6:])), i, int(k[6:])) for i, (k, name) in enumerate(actions_for(c))
             if k.startswith("spell:") and name.lower() in want]
    found.sort(key=lambda t: (-t[0] if strongest_first else t[0], t[1]))
    return [spell for _lv, _i, spell in found]


def _already_on(game, spell: int, target: int) -> bool:
    """Is a protection's effect on already (its effect flag on the target or
    the party; its timer running on the target; Stoneskin's charges)?"""
    import spells
    s = spells.SPELLS[spell]
    c = game.party[target]
    if s.effect_flags:
        if s.flags & 0x54 and getattr(game, "party_effects", 0) & s.effect_flags:
            return True
        if s.flags & 0x231 and c.effect_flags & s.effect_flags:
            return True
    if any(t and e == -spell for t, e in zip(c.timers, c.events)):
        return True
    return s.name.lower() == "stoneskin" and bool(c.effects_remainder[1])


def _magic(game, ci: int, action: str, who: int, do: bool) -> bool:
    protect = action.startswith("protect")
    for spell in magic_order(game.party[ci], protect, action.endswith("_down")):
        if protect and _already_on(game, spell, who):
            continue
        if _spell(game, ci, spell, who, do):
            return True
    return False


def try_action(game, ci: int, action: str, target, do: bool = True) -> bool:
    """Do (or with do=False just check) an action for character ci at a
    condition's target ("foe" or a party index)."""
    if isinstance(target, str) and target.startswith("flank:"):
        if action in ("hand0", "hand1", "best"):       # (the ranks behind reach beside / behind)
            hands = (0, 1) if action == "best" else (int(action[4]),)
            return ci > 1 and any(_hand_attack(game, ci, h, 0, do) for h in hands)
        if action != "face" or target == "flank:0":
            return False                               # (nothing else reaches beside or behind)
        if do:
            from game import turn
            game.player.facing = turn(game.player.facing, int(target[6:]))
        return True
    if action == "face":
        return False
    if action in ("hand0", "hand1", "best"):
        dist, _n = foes_ahead(game)
        hands = (0, 1) if action == "best" else (int(action[4]),)
        return any(_hand_attack(game, ci, h, dist, do) for h in hands)
    if action == "turn":
        return _turn_undead(game, ci, do)
    who = ci if target == "foe" or target is None else target
    if action == "potion":
        return _potion(game, ci, who, do)
    if action == "curepotion":
        return _cure_potion(game, ci, who, do)
    if action == "eat":
        return _eat(game, ci, who, do)
    if action in dict(MAGIC_ACTIONS):
        return _magic(game, ci, action, who, do)
    if action.startswith("spell:"):
        try:
            spell = int(action[6:])
        except ValueError:
            return False
        return _spell(game, ci, spell, who, do)
    return False


def can_act(game, ci: int) -> bool:
    import rules
    c = game.party[ci]
    return getattr(c, "gambits_on", True) and rules.test_character(c, 0x0D)


def run(game, ci: int) -> str | None:
    """Try the character's gambits from the top; the action done, or None."""
    for cond, action in gambits_of(game.party[ci])[:slots(game.party[ci])]:
        if not cond or not action:
            continue
        target = condition_target(game, ci, cond)
        if target is None:
            continue
        if try_action(game, ci, action, target):
            return action
    return None


def busy(game) -> bool:
    """Something holds the game: no gambits now."""
    book = getattr(game, "book", None)
    return (getattr(game, "camp", None) is not None or getattr(game, "parchment", None) is not None
            or getattr(game, "defeated", False) or getattr(game, "ending", False)
            or (book is not None and book.casting))


def update(game, dt_ms: int) -> None:
    """Each frame: characters whose rest is over try their gambits."""
    if busy(game):
        return
    for ci, c in enumerate(game.party[:6]):
        rest = getattr(c, "gambit_rest", 0)
        if rest > 0:
            c.gambit_rest = max(0, rest - dt_ms)
            if c.gambit_rest:
                continue
        if not c.flags & 1 or not can_act(game, ci):
            continue
        if run(game, ci) is not None:
            c.gambit_rest = GAMBIT_REST_MS
        if busy(game):                                 # (an action may open something)
            return


# --- Saving (not in the original's character record) --------------------------------------

def to_json(c) -> dict:
    return {"on": bool(getattr(c, "gambits_on", True)),
            "list": [list(g) for g in getattr(c, "gambits", None) or []]}


def from_json(c, data) -> None:
    if not isinstance(data, dict):
        return
    c.gambits_on = bool(data.get("on", True))
    c.gambits = [[str(a) if a in CONDITION_NAMES else "", str(b) if b in __getattr__("ACTION_NAMES") else ""]
                 for a, b in (data.get("list") or [])][:MAX_GAMBITS]


# --- The sheet (the inventory's third page) ---------------------------------------------

ROWS_SHOWN = 6                     # gambits on the page at once
PICK_ROWS = 12                     # lines of a choice list


S_ALL_OFF, S_ALL_ON = "ALL OFF", "ALL ON"


def party_on(party) -> bool:
    """Is anyone's gambits switched on? (What the party's switch goes by.)"""
    return any(getattr(c, "gambits_on", True) for c in party[:6] if c.flags & 1)


@dataclass
class Sheet:
    """The gambit page's state. cursor: 0 = ON/OFF, then 2k+1 = gambit k's
    condition, 2k+2 its action; after the last (all_field) the whole
    party's switch. A choice list (picking) replaces the
    gambits while it's open."""
    cursor: int = 1
    top: int = 0                   # first gambit shown
    picking: tuple | None = None   # (gambit, "cond"/"action")
    pick: int = 0                  # chosen line of the list
    pick_top: int = 0
    changes: int = 0

    def key(self):
        return (self.cursor, self.top, self.picking, self.pick, self.pick_top)

    # -- the list being picked from --
    @staticmethod
    def options(what: str, c=None) -> list:
        """The choice list: conditions, or the actions open to character c."""
        return [("", S_NONE)] + list(CONDITIONS if what == "cond" else actions_for(c))

    def fields(self, c) -> int:
        return 1 + 2 * slots(c)

    def all_field(self, c) -> int:
        """The cursor on the whole party's switch (under the gambits)."""
        return self.fields(c)

    def move(self, c, step: int) -> None:
        if self.picking is not None:
            n = len(self.options(self.picking[1], c))
            self.pick = max(0, min(n - 1, self.pick + step))
            self._show_pick()
            return
        self.cursor = max(0, min(self.all_field(c), self.cursor + step))
        if 0 < self.cursor < self.all_field(c):
            k = (self.cursor - 1) // 2
            if k < self.top:
                self.top = k
            elif k >= self.top + ROWS_SHOWN:
                self.top = k - ROWS_SHOWN + 1

    def scroll(self, c, step: int) -> None:
        if self.picking is not None:
            n = len(self.options(self.picking[1], c))
            self.pick_top = max(0, min(max(0, n - PICK_ROWS), self.pick_top + step))
            self.pick = max(self.pick_top, min(self.pick_top + PICK_ROWS - 1, self.pick))
            return
        self.top = max(0, min(max(0, slots(c) - ROWS_SHOWN), self.top + step))

    def _show_pick(self) -> None:
        if self.pick < self.pick_top:
            self.pick_top = self.pick
        elif self.pick >= self.pick_top + PICK_ROWS:
            self.pick_top = self.pick - PICK_ROWS + 1

    def activate(self, c, field_: int | None = None) -> None:
        """Enter on a field: switch gambits on/off, or open its choice list."""
        if field_ is not None:
            self.cursor = field_
        if self.cursor >= self.all_field(c):   # (needs the party: toggle_all)
            return
        if self.cursor == 0:
            c.gambits_on = not getattr(c, "gambits_on", True)
            self.changes += 1
            return
        k, what = (self.cursor - 1) // 2, ("cond" if self.cursor % 2 else "action")
        current = gambits_of(c)[k][0 if what == "cond" else 1]
        keys = [o for o, _ in self.options(what, c)]
        self.picking = (k, what)
        self.pick = keys.index(current) if current in keys else 0
        self.pick_top = 0
        self._show_pick()

    def toggle_all(self, party) -> None:
        """The whole party's switch: everyone off if anyone is on, else everyone on."""
        on = not party_on(party)
        for c in party[:6]:
            if c.flags & 1:
                c.gambits_on = on
        self.changes += 1

    def choose(self, c, line: int | None = None) -> None:
        """Pick a line of the open list (or the highlighted one)."""
        if self.picking is None:
            return
        opts = self.options(self.picking[1], c)
        i = self.pick if line is None else line
        if 0 <= i < len(opts):
            k, what = self.picking
            gambits_of(c)[k][0 if what == "cond" else 1] = opts[i][0]
            self.changes += 1
        self.picking = None

    def cancel(self) -> bool:
        if self.picking is None:
            return False
        self.picking = None
        return True
