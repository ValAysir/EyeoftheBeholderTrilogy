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
aesop.gambits3 - (EOB3 step E3-8d) EOB1/2's gambits for EOB3: the same conditions and actions
(gambits.CONDITIONS, BASIC_ACTIONS, TURN_ACTION, MAGIC_ACTIONS), slots, order and rest, read
from EOB3's state (aesop.party3) and done by EOB3's own commands (aesop.acts3). Spells are
EOB3's own ("spell3:<n>", n = EOB3's spell number: mage 10 * level + k, cleric 100 + ...).

A World is what the rules look at: the party, the monsters, the party's place, the map's
open squares, the spells running, item kinds. World.of(host) reads it from the game; tests
build one by hand.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import gambits
from aesop import party3

DELTAS = ((0, -1), (1, 0), (0, 1), (-1, 0))     # by facing: north, east, south, west
OPEN = 0xFF                                       # a level map's open square
LAUNCHERS = ("bows", "sling")                     # (item families: need arrows)
THROWS = 4                                     # (a weapon's flag: "use" [weapons] always throws it)
THROWN = ("dart", "dart of hornet's nest", "rock", "hammer of throwing")
HEALING_POTIONS = ("potion/healing", "potion/extra healing")
CURE_POTION = "potion/cure poison"
RATIONS = ("iron rations", "rations")
MAGE_TYPES, CLERIC_TYPES = gambits.MAGE_TYPES, gambits.CLERIC_TYPES + (4,)   # (paladins: cleric)
# EOB3's spells for the magic-by-level actions (the design's principle: harm foes / guard the party)
OFFENSE3 = {"burning hands", "magic missile", "shocking grasp", "melf's acid arrow", "fireball",
            "hold person", "hold undead", "lightning bolt", "slow", "vampiric touch", "fear", "ice storm",
            "cone of cold", "hold monster", "death spell", "disintegrate", "flesh to stone", "acid storm",
            "finger of death", "mordenkainen's sword", "power word, stun", "abi-dalzim's horrid wilting",
            "bigby's clenched fist", "energy drain", "meteor swarm", "power word, kill",
            "cause light wounds", "cause serious wounds", "poison", "cause critical wounds", "flame strike",
            "slay living", "harm", "sol's searing orb", "fire storm"}
PROTECT3 = {"armor", "shield", "blur", "invisibility", "protection from paralysis", "haste",
            "invisibility 10' radius", "improved invisibility", "bless", "protection from evil", "aid",
            "resist fire", "resist cold", "magical vestment", "negative plane protection", "prayer",
            "protection from fire", "free action", "protection/evil 10' radius", "protection from lightning"}
# the buff conditions: the EOB3 spells (by name) whose running means "on"
BUFFS3 = {"nobless": ("bless",), "noprayer": ("prayer",), "noarmor": ("armor",), "noshield": ("shield",),
          "nohaste": ("haste",), "noevil": ("protection from evil", "protection/evil 10' radius")}
TURN_UNDEAD = 115
RAISE_DEAD_NAMES = ("raise dead", "resurrection")


@dataclass
class Spell3:
    number: int
    name: str
    cleric: bool
    level: int


@dataclass
class Running:
    """A spell running (EOB3's "spell" object: status != 0)."""
    cleric: bool
    index: int                    # its number in its list
    recipient: int                # a PC object, or -1 the party


@dataclass
class World:
    party: list
    monsters: list
    place: tuple                                   # (level, x, y, facing)
    open_square: callable = lambda x, y: True
    running: list = field(default_factory=list)
    kind: callable = lambda item: ""               # an item's class name
    family: callable = lambda item: ()             # its classes, itself first, up to "items"
    memorised: callable = lambda pc, spell: 0
    arrows: callable = lambda pc: 0
    spells: list = field(default_factory=list)     # [Spell3]
    flags: callable = lambda item: 0               # (step 105) a weapon's flags (party3.weapon_flags)
    inventory_open: bool = False                   # (step 105) EOB3's inventory is up (no eating)

    @classmethod
    def of(cls, host) -> "World":
        rt = host.runtime
        from aesop import automap3
        place = party3.party_place(rt)
        shut: list = []                                # (looked up once, when first asked)

        def stopped(x, y):
            if not shut:
                shut.append(automap3.blocked(rt, place[0]))
            return (x, y) in shut[0]
        try:
            grid = rt.res.entry(place[0] + 4).data
        except (KeyError, IndexError):
            grid = b""
        return cls(party=party3.party(rt), monsters=party3.monsters(rt, place[0]), place=place,
                   open_square=lambda x, y: 0 <= x < 32 and 0 <= y < 32 and len(grid) >= 1024
                   and grid[y * 32 + x] == OPEN
                   and not stopped(x, y),        # (our fix: a shut door, trees ...)
                   running=running(rt), kind=lambda i: party3.item_kind(rt, i),
                   family=lambda i: family(rt, i), memorised=lambda pc, s: party3.memorised(rt, pc, s),
                   arrows=lambda pc: arrows(rt, pc), spells=spells(rt),
                   flags=lambda i: party3.weapon_flags(rt, i),
                   inventory_open=host._pad_screen() == "inventory")


# --- EOB3's own lists and state ------------------------------------------------------------

_SPELLS: dict = {}


def spells(rt) -> list:
    """EOB3's spells (magic "spell name" for each list number -> "cm ..." / "cc ..." names)."""
    key = id(rt)
    if key not in _SPELLS:
        from aesop import acts3
        ob = rt.objects
        mg = acts3.magic_object(rt)
        out = []
        if mg is not None:
            ask = acts3.msg(rt, "spell name")
            for cleric in (0, 1):
                for n in range(100):
                    res = ob.send(mg, ask, [cleric, n])
                    name = rt.res.name(res) if 0 < res < 65536 else None
                    if name and name[:3] in ("cm ", "cc "):
                        out.append(Spell3(n + (110 if cleric else 10), name[3:], bool(cleric), n // 10 + 1))
        _SPELLS[key] = out
    return _SPELLS[key]


def running(rt) -> list:
    ob = rt.objects
    if not ob.has_class("spell"):
        return []
    sb = ob.cls("spell").base
    out = []
    for i in range(len(ob.list)):
        if ob.class_of(i) != "spell":
            continue
        S = ob.statics(i)
        if S is None or not S[sb]:
            continue
        out.append(Running(cleric=S[sb + 1] == 1, index=S[sb + 2],
                           recipient=int.from_bytes(S[sb + 7:sb + 9], "little", signed=True)))
    return out


def family(rt, item: int) -> tuple:
    """An item's class and its ancestors' names."""
    ob = rt.objects
    if item <= 0 or ob.lookup(item) < 0:
        return ()
    out, k = [], ob.list[item]
    while k is not None:
        try:
            kl = ob.cls(k)
        except KeyError:
            break
        out.append(kl.name)
        k = kl.parent
    return tuple(out)


def arrows(rt, pc) -> int:
    S = rt.objects.statics(pc.obj)
    b = rt.objects.cls("PC").base
    return int.from_bytes(S[b + party3.ARROWS:b + party3.ARROWS + 2], "little", signed=True)


# --- the lists -------------------------------------------------------------------------------

def _types(pc) -> tuple:
    from party import CLASS_TYPES
    return tuple(t for t in CLASS_TYPES[pc.cls] if t >= 0) if 0 <= pc.cls < len(CLASS_TYPES) else ()


def spell_actions3(spell_list) -> tuple:
    return tuple((f"spell3:{s.number}", s.name) for s in spell_list if s.number != TURN_UNDEAD)


def actions_for3(pc, spell_list=()) -> list:
    """As gambits.actions_for: hands and potions, turn undead (clerics, paladins), the magic
    actions (casters), then EOB3's spells of the class's lists."""
    types = _types(pc)
    clerical = any(t in CLERIC_TYPES for t in types)
    arcane = any(t in MAGE_TYPES for t in types)
    out = list(gambits.BASIC_ACTIONS)
    if clerical:
        out.append(gambits.TURN_ACTION)
    if clerical or arcane:
        out += gambits.MAGIC_ACTIONS
    for s in spell_list:
        if s.number != TURN_UNDEAD and ((s.cleric and clerical) or (not s.cleric and arcane)):
            out.append((f"spell3:{s.number}", s.name))
    return out


class Sheet3(gambits.Sheet):
    """The gambits page's state with EOB3's actions (spell_list set by the host)."""
    spell_list: tuple = ()

    def options(self, what: str, c=None) -> list:
        return [("", gambits.S_NONE)] + list(gambits.CONDITIONS if what == "cond"
                                             else actions_for3(c, self.spell_list))


# --- the conditions -----------------------------------------------------------------------------

def _ahead(world, steps=0, dist=1):
    _lv, x, y, facing = world.place
    d = (facing + steps) % 4
    return x + DELTAS[d][0] * dist, y + DELTAS[d][1] * dist


def _at(world, x, y) -> list:
    return [m for m in world.monsters if (m.x, m.y) == (x, y) and m.hp > 0]


def foes_ahead(world) -> tuple:
    """(distance, how many) of the nearest monsters straight ahead within DISTANT_RANGE, with
    only open squares between; (0, 0) if none."""
    for dist in range(1, gambits.DISTANT_RANGE + 1):
        x, y = _ahead(world, 0, dist)
        foes = _at(world, x, y)
        if foes:
            return dist, len(foes)
        if not world.open_square(x, y):
            return 0, 0
    return 0, 0


def undead_ahead(world, untried=False) -> list:
    return [m for m in _at(world, *_ahead(world)) if m.undead and not (untried and m.turn_tried)]


def flank_side(world):
    if foes_ahead(world)[0] == 1:
        return None
    for steps in (-1, 1, 2):
        if _at(world, *_ahead(world, steps)):
            return steps % 4
    return None


def in_fight(world) -> bool:
    return foes_ahead(world)[0] > 0 or flank_side(world) is not None


def _alive(c) -> bool:
    return c.hp > -10


def _fraction(c) -> float:
    return c.hp / c.hp_max if c.hp_max > 0 else 1.0


def _spell_named(world, names) -> list:
    return [s for s in world.spells if s.name.lower() in names]


def buff_on(world, cond, pc) -> bool:
    want = _spell_named(world, BUFFS3[cond])
    return any(r.cleric == s.cleric and r.index == s.number - (110 if s.cleric else 10)
               and r.recipient in (-1, pc.obj) for r in world.running for s in want)


def condition_target(world, pc, cond):
    """As gambits.condition_target: "foe", "flank:<turns>", a box (an ally), or None."""
    party = world.party
    if cond in gambits.ENEMY_CONDITIONS:
        dist, n = foes_ahead(world)
        if (cond == "any" and dist > 0) or (cond == "single" and dist == 1 and n == 1) \
                or (cond == "multiple" and dist == 1 and n > 1) or (cond == "distant" and dist > 1):
            return "foe"
        if cond == "any" and pc.box > 1:            # (step 105: the ranks behind, a foe beside / behind in reach)
            from aesop import reach3
            if any(reach3.target(world, pc, h) is not None for h in (0, 1)):
                return "flank:0"
        return None
    if cond == "undead":
        return "foe" if undead_ahead(world) else None
    if cond == "flank":
        steps = flank_side(world)
        return None if steps is None else f"flank:{steps}"
    if cond in BUFFS3:
        return pc.box if not buff_on(world, cond, pc) and in_fight(world) else None
    if cond.startswith("hp") and cond[2:] in gambits.HP_LIMITS:
        return pc.box if _fraction(pc) < gambits.HP_LIMITS[cond[2:]] else None
    if cond == "selfpoison":
        return pc.box if pc.poisoned else None
    if cond == "dead":
        dead = [a.box for a in party if a.obj != pc.obj and a.dead]
        return dead[0] if dead else None
    if cond == "hungry":
        hungry = [(a.food, a.box) for a in party if _alive(a) and a.food < gambits.HUNGRY_FOOD]
        return min(hungry)[1] if hungry else None
    allies = [a for a in party if a.obj != pc.obj and _alive(a)]
    if cond.startswith("ally") and cond[4:] in gambits.HP_LIMITS:
        hurt = [(_fraction(a), a.box) for a in allies if _fraction(a) < gambits.HP_LIMITS[cond[4:]]]
        return min(hurt)[1] if hurt else None
    if cond in ("poisoned", "paralysed"):
        hit = [a.box for a in allies if (a.poisoned if cond == "poisoned" else a.paralysed)]
        return hit[0] if hit else None
    return None


# --- the actions -----------------------------------------------------------------------------

class Doer:
    """What an action does, as EOB3's commands (aesop.acts3); tests put a recorder here."""
    def __init__(self, host):
        self.host = host

    def attack(self, pc, hand):
        from aesop import acts3
        return acts3.attack(self.host, pc, hand)

    def drink(self, pc, item):
        from aesop import acts3
        return acts3.drink(self.host, pc, item)

    def eat(self, pc, item):
        from aesop import acts3
        return acts3.eat(self.host, pc, item)

    def cast(self, pc, spell, target_box):
        from aesop import acts3
        return acts3.cast(self.host, pc, spell, target_box)

    def face(self, turns):
        from aesop import acts3
        acts3.face(self.host, turns)
        return True


def _by_box(world, box):
    return next((a for a in world.party if a.box == box), None)


def lane(facing: int, side: int) -> set:
    """(step 105) The regions of each square ahead a missile from that side of the party flies
    through (side 0 left, 1 right; regions: bit 0 east, bit 1 south) - checked in play."""
    if facing in (0, 2):
        col = side ^ (facing == 2)
        return {r for r in range(4) if r & 1 == col}
    row = side ^ (facing == 3)
    return {r for r in range(4) if r >> 1 == row}


def foe_in_lane(world, pc, dist: int) -> bool:
    """(step 105, as EOB1/2's) Is a foe `dist` squares ahead where this character's missile
    passes - on its side, or filling the square?"""
    path = lane(world.place[3], party3.side(pc))
    return any(m.region >= 4 or m.region in path for m in _at(world, *_ahead(world, 0, dist)))


def _hand(world, pc, h, dist, do, doer) -> bool:
    item = pc.hands[h]
    if not item or pc.busy_hands[h]:
        return False
    fam = world.family(item)
    if not fam or "weapons" not in fam and not any(f in fam for f in LAUNCHERS):
        return False
    # (our fix) daggers, hammers and the like too: EOB3 throws them ahead from any row, at any distance
    ranged = any(f in fam for f in LAUNCHERS) or fam[0] in THROWN or bool(world.flags(item) & THROWS)
    if ranged:
        if dist <= 0 or (any(f in fam for f in LAUNCHERS) and world.arrows(pc) <= 0):
            return False
        if not foe_in_lane(world, pc, dist):
            return False                          # (the shot would fly past)
    elif pc.front:
        if dist != 1:
            return False                          # (melee: the front row, a foe ahead)
    else:
        from aesop import reach3
        if reach3.target(world, pc, h) is None:
            return False                          # (the ranks behind: beside / behind - reach3)
    return doer.attack(pc, h) if do else True


def _carried(world, who, kinds) -> int:
    for kind in kinds:
        for item in who.carried:
            if world.kind(item) == kind:
                return item
    return 0


def _potion(world, who, do, doer) -> bool:
    if who is None or not _alive(who) or who.hp >= who.hp_max:
        return False
    item = _carried(world, who, HEALING_POTIONS)
    return bool(item) and (doer.drink(who, item) if do else True)


def _cure(world, who, do, doer) -> bool:
    if who is None or not _alive(who) or not who.poisoned:
        return False
    item = _carried(world, who, (CURE_POTION,))
    return bool(item) and (doer.drink(who, item) if do else True)


def _eat(world, who, do, doer) -> bool:
    if in_fight(world) or world.inventory_open:
        return False                              # (its inventory clicks: not mid-fight, nor the player's)
    if who is None or who.unconscious or who.paralysed or who.petrified or who.food >= 100:
        return False
    item = _carried(world, who, RATIONS)
    return bool(item) and (doer.eat(who, item) if do else True)


def _holds(world, pc, cleric) -> bool:
    return any(item and (("holy symbol" in world.kind(item)) if cleric else world.kind(item) == "spellbook")
               for item in pc.hands)


def _turn(world, pc, do, doer) -> bool:
    if not any(t in CLERIC_TYPES for t in _types(pc)) or not _holds(world, pc, True):
        return False
    if not undead_ahead(world, untried=True):
        return False
    return doer.cast(pc, TURN_UNDEAD, None) if do else True


def _spell(world, pc, spell, who, do, doer) -> bool:
    s = next((x for x in world.spells if x.number == spell), None)
    if s is None or world.memorised(pc, spell) <= 0 or not _holds(world, pc, s.cleric):
        return False
    if s.name.lower() in RAISE_DEAD_NAMES:
        if who is None or not who.dead:
            return False
    elif who is not None and who.dead:
        return False
    if who is not None and _running_on(world, s, who):
        return False                              # (our fix: EOB3 would waste it - "already under the influence")
    return doer.cast(pc, spell, who.box if who is not None else None) if do else True


def _magic(world, pc, action, who, do, doer) -> bool:
    protect = action.startswith("protect")
    want = PROTECT3 if protect else OFFENSE3
    keys = {k for k, _n in actions_for3(pc, world.spells)}
    found = [s for s in world.spells if f"spell3:{s.number}" in keys and s.name.lower() in want]
    found.sort(key=lambda s: (-s.level if action.endswith("_down") else s.level, s.number))
    for s in found:
        if protect and _running_on(world, s, who):
            continue
        if _spell(world, pc, s.number, who, do, doer):
            return True
    return False


def _running_on(world, s, who) -> bool:
    obj = who.obj if who is not None else -1
    return any(r.cleric == s.cleric and r.index == s.number - (110 if s.cleric else 10)
               and r.recipient in (-1, obj) for r in world.running)


def try_action(world, pc, action, target, doer=None, do=True) -> bool:
    if isinstance(target, str) and target.startswith("flank:"):
        if action in ("hand0", "hand1", "best"):   # (step 105: the ranks behind reach beside / behind)
            hands = (0, 1) if action == "best" else (int(action[4]),)
            return pc.box > 1 and any(_hand(world, pc, h, 0, do, doer) for h in hands)
        if action != "face" or target == "flank:0":
            return False
        return doer.face(int(target[6:])) if do else True
    if action == "face":
        return False
    if action in ("hand0", "hand1", "best"):
        dist, _n = foes_ahead(world)
        hands = (0, 1) if action == "best" else (int(action[4]),)
        return any(_hand(world, pc, h, dist, do, doer) for h in hands)
    if action == "turn":
        return _turn(world, pc, do, doer)
    who = pc if target in ("foe", None) else _by_box(world, target)
    if action == "potion":
        return _potion(world, who, do, doer)
    if action == "curepotion":
        return _cure(world, who, do, doer)
    if action == "eat":
        return _eat(world, who, do, doer)
    if action in dict(gambits.MAGIC_ACTIONS):
        return _magic(world, pc, action, who if target not in ("foe", None) else
                      (pc if action.startswith("protect") else None), do, doer)
    if action.startswith("spell3:"):
        try:
            spell = int(action[7:])
        except ValueError:
            return False
        return _spell(world, pc, spell, who, do, doer)        # (a foe's: on the caster, as EOB1/2's)
    return False


# --- running them --------------------------------------------------------------------------------

def can_act(pc) -> bool:
    return pc.gambits_on and not (pc.unconscious or pc.paralysed or pc.petrified)


def run(world, pc, doer) -> str | None:
    for cond, action in gambits.gambits_of(pc)[:gambits.slots(pc)]:
        if not cond or not action:
            continue
        target = condition_target(world, pc, cond)
        if target is None:
            continue
        if try_action(world, pc, action, target, doer):
            return action
    return None


def update(world, dt_ms: int, doer, busy=lambda: False) -> list:
    """Each check: rests count down; then the first character free to act whose gambit holds
    acts - one action a check, so the next looks at the game as it is after it (two
    "Ally HP < 50% -> potion" don't both pour one into the same ally). The action done."""
    ready = []
    for pc in world.party:
        if pc.gambit_rest > 0:
            pc.gambit_rest = max(0, pc.gambit_rest - dt_ms)
            if pc.gambit_rest:
                continue
        ready.append(pc)
    for pc in ready:
        if busy() or not can_act(pc):
            continue
        action = run(world, pc, doer)
        if action is not None:
            pc.gambit_rest = gambits.GAMBIT_REST_MS
            return [(pc.box, action)]
    return []


def busy(host) -> bool:
    """Something holds the game: a menu or dialogue up, a film, the camp, EOB3's spell panel, the
    gambits page, a gambit's own clicks pending, or the scripts deeper than the dungeon's loop.
    (Step 105: not the inventory - gambits act with it open, as EOB1/2's; eating waits.)"""
    rt = host.runtime
    if getattr(host, "gambit_queue", None) or getattr(host, "gambits_page", False):
        return True
    if host._party() is None:
        return True
    import eob3_pad
    if eob3_pad.SPELLS in set(rt.events.live_regions()):
        return True                                  # (EOB3's spell panel: the player's, over the inventory too)
    screen = host._pad_screen()
    if screen != "inventory" and host._in_menu():    # (EOB3 counts its inventory as a screen of its own)
        return True
    base = getattr(host, "dungeon_depth", None)
    if base is None or rt.objects.depth != base:
        return True
    return screen not in ("dungeon", "inventory")    # (EOB3's spell panel)


# --- the summoned heroes' EOB2 gambits ---------------------------------------------------------

EOB2_NAMES = {"bigby's fist": "bigby's clenched fist", "cause critical": "cause critical wounds",
              "cause light wnds": "cause light wounds", "cause serious": "cause serious wounds",
              "create food": "create food & water", "cure critical": "cure critical wounds",
              "cure light wnds": "cure light wounds", "cure serious": "cure serious wounds",
              "detect invisible": "detect invisibility", "imp identify": "improved identify",
              "imp invisibility": "improved invisibility", "invisibility 10'": "invisibility 10' radius",
              "m's acid arrow": "melf's acid arrow", "neutral-poison": "neutralize poison",
              "power word stun": "power word, stun", "protect-evil": "protection from evil",
              "protect-evil 10'": "protection/evil 10' radius", "ressurection": "resurrection"}


def from_eob2(data, spell_list) -> dict:
    """(Summon) EOB2's gambits (gambits.to_json's form) for EOB3: each EOB2 spell by its name
    (EOB2's short names spelled out), "" when EOB3 hasn't it; Turn Undead is the turn action."""
    import games
    if not isinstance(data, dict):
        return {"on": True, "list": []}
    T2 = games.REGISTRY["eob2"].tables
    names2 = gambits._spell_names(T2)
    want = {(s.name.lower(), s.cleric): f"spell3:{s.number}" for s in spell_list if s.number != TURN_UNDEAD}
    out = []
    for a, b in data.get("list") or []:
        a = a if a in gambits.CONDITION_NAMES else ""
        if isinstance(b, str) and b.startswith("spell:"):
            name = str(names2.get(b, "")).lower()
            cleric = int(b[6:]) >= T2.CLERIC_OFFSET
            b = "turn" if name == "turn undead" else want.get((EOB2_NAMES.get(name, name), cleric), "")
        elif b not in dict(gambits.BASIC_ACTIONS + (gambits.TURN_ACTION,) + gambits.MAGIC_ACTIONS):
            b = ""
        out.append([a, b])
    return {"on": bool(data.get("on", True)), "list": out}
