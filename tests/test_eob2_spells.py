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

"""(trilogy build) Step E5: EOB2's spells - the tables, the book and
memorising, casting, the new spells, flying spells and the monsters' spells,
scrolls, wands and potions. The parts needing EOB2's data skip without it."""
from _env import SRC, DATA, OUT, DATA2  # (paths: see _env.py)
import sys

import games
import spells
import magic

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


# --- Task 1: the tables per game (no game data needed)
games.select("eob2")
try:
    S = spells.SPELLS
    expect("EOB2: 70 spells (+ our Identify, 70)", len(S), 71)
    expect("EOB2 names", [S[i].name for i in (1, 9, 32, 33, 34, 35, 36, 62, 64)],
           ["armor", "improved identify", "bigby's clenched fist", "", "bless", "cause light wounds",
            "cure light wounds", "turn undead", "mystic defense"])
    T = games.T
    raw = T.SPELL_PROPERTIES[13 * 25:14 * 25]
    expect("fireball's record: flags, sound, damage flags",
           (S[13].flags, spells.SPELL_SOUNDS[13], S[13].damage_flags),
           (int.from_bytes(raw[8:10], "little"), raw[18], int.from_bytes(raw[23:25], "little")))
    expect("flight object 4 is lightning", (tuple(T.MAGIC_OBJECTS[4]), T.LIGHTNING_OBJECT), ((17, 6, 0x38, 10), 4))
    expect("cleric offset, pages, our Identify (mage 33, spell 70)", (T.CLERIC_OFFSET, T.BOOK_PAGES, T.IDENTIFY_ADDITION),
           (33, 6, (33, 70)))
    expect("spell numbers: cleric list 1 is 34; mage 9 is 9", (spells.spell_number(1, 1), spells.spell_number(0, 9),
                                                            spells.list_number(34), spells.list_number(9)),
           (34, 9, (1, 1), (0, 9)))
    names = []
    for g in ("eob2", "eob1", "eob2"):
        games.select(g)
        names.append(spells.SPELLS[34].name)
    expect("switching games: each game's own table (Review Focus 1)", names, ["bless", "slow poison", "bless"])
finally:
    games.select("eob1")

if not DATA2:
    print("skipped the rest: EOB2_DATA isn't set")
    print("FAILS:", fails)
    sys.exit(1 if fails else 0)

import assets
import actions
import hud as H
import rules as R
from game import Game, find_start, block_of
from party import CLASS_TYPES


def game_on(n=4, sub=0, graphics=False):
    lvl = assets.load_level(DATA2, n, sub)
    g = Game(lvl, find_start(lvl, n), data_dir=DATA2, load_graphics=graphics)
    g.rng.seed(5)
    for c in g.party:
        if c.present:
            c.hp = c.hp_max = 100
    return g


def caster(g, kind):
    """The party's first mage (kind 1) or cleric (kind 2), at level 12."""
    for ci, c in enumerate(g.party):
        if c.present and kind in CLASS_TYPES[c.cls]:
            c.levels[CLASS_TYPES[c.cls].index(kind)] = 12
            c.disabled_slots = 0
            return ci
    raise AssertionError("no caster of that kind")


# --- Task 2: the book, memorising, the permanent Turn Undead
games.select("eob2")
try:
    g = game_on(graphics=True)
    ci = caster(g, 2)
    spells.open_book(g, ci, 1)
    hudg = H.load_hud_graphics(DATA2)
    buf = bytearray(64000)
    H.draw_spellbook(buf, hudg, g.book, g.book.slots(g), False, spells.CLERIC_LIST, caster=g.party[ci])
    expect("the book: six tabs, the first at x 68, the sixth reaching x 158 (y 121)",
           (buf[121 * 320 + 68] != 0, buf[121 * 320 + 160] != 0, len(H.BOOK_TAB_BUTTONS)), (True, True, 6))
    expect("... the EOB2 abort and scroll boxes drawn", (buf[168 * 320 + 68] != 0, buf[168 * 320 + 146] != 0),
           (True, True))
    x, y, w, h = H.BOOK_TAB_BUTTONS[5]
    g._book_click(x + 2, y + 2)
    expect("tab 6 selects page 6", g.book.level, 5)

    # the memorise page: a 9th-level cleric with wisdom 18; slot 0 is Turn Undead (29)
    import camp
    g = game_on()
    ci = caster(g, 2)
    c = g.party[ci]
    c.levels[CLASS_TYPES[c.cls].index(2)] = 9
    c.wisdom = 18
    T = games.T
    want = [n + (T.NUM_SPELLS_WIS_ADJ[6 * 8 + i] if n else 0) for i, n in enumerate(T.NUM_SPELLS_CLERIC[8 * 8:8 * 8 + 8])]
    got = camp.spells_per_level(g, ci, 1)
    expect("cleric 9, wisdom 18: spells per level (stride 8)", got, want)
    c.cleric_spells[:] = [5] * 3 + [0] * 77
    camp.write_memorised(g, ci, 1, {1: 2})
    expect("after memorising: slot 0 is Turn Undead (29), then the choice",
           (c.cleric_spells[0], sorted(x for x in c.cleric_spells[1:10] if x)), (29, [-1, -1]))

    # casting Turn Undead (62) keeps its slot
    c.cleric_spells[:] = [29] + [0] * 79
    c.disabled_slots = 0
    spells.open_book(g, ci, 1)
    spells.click_tab(g, 0)
    spells.click_line(g, 0)
    c.disabled_slots = 0
    spells.click_line(g, 0)
    expect("Turn Undead cast twice: slot 0 still 29", c.cleric_spells[0], 29)

    # Review Focus 2: an entry past the list draws and casts nothing
    g = game_on(graphics=True)
    ci = caster(g, 2)
    c = g.party[ci]
    c.cleric_spells[:] = [40] + [0] * 79
    spells.open_book(g, ci, 1)
    buf = bytearray(64000)
    H.draw_spellbook(buf, hudg, g.book, g.book.slots(g), False, spells.CLERIC_LIST, caster=c)
    n = len(g.messages)
    spells.click_line(g, 0)
    expect("a cleric entry past the list: nothing cast, no exception", g.messages[n:], [])
finally:
    games.select("eob1")


def cast(g, ci, spell, target=None):
    """Cast a spell as from a scroll in an empty hand (level 9), answering
    "on which character?" with `target` (the caster by default)."""
    g.party[ci].disabled_slots = 0
    spells.use_scroll(g, ci, spell, 0)
    if g.book is not None and g.book.casting:
        spells.choose_target(g, ci if target is None else target)


# --- Task 3: casting - EOB2's rules
import script as SC
games.select("eob2")
try:
    g = game_on()
    mi = caster(g, 1)
    cast(g, mi, 10)
    n = len(g.messages)
    cast(g, mi, 10)
    expect("invisibility twice: 'already under the effect'",
           any("is already under the effect of a invisibility spell" in m for m in g.messages[n:]), True)
    ci = caster(g, 2)
    cast(g, ci, 34)
    n = len(g.messages)
    cast(g, ci, 34)
    expect("bless twice: the party's text",
           any("The party is already under the effect of a bless spell" in m for m in g.messages[n:]), True)

    # after every cast, the party's square runs its script with 0x800
    g = game_on()
    P = g.player.y * 32 + g.player.x
    data = bytearray(b"\0\0") + bytes(v & 0xFF for v in (-9, -16, 1, -15))
    data[0:2] = len(data).to_bytes(2, "little")
    g.runner = SC.ScriptRunner(g, bytes(data), {P: (0x800 << 3, 2)})
    g.flags[17] = 0
    cast(g, caster(g, 1), 13)
    expect("a cast runs the party's square's script (0x800)", bool(g.flags[17] & 2), True)

    # Review Focus 3: a 0x800 script that changes level - no exception, the book closed
    g = game_on()
    P = g.player.y * 32 + g.player.x
    code = bytes(v & 0xFF for v in (-20, -27, 5, 0)) + (5 * 32 + 5).to_bytes(2, "little") + bytes((0, 0xF1))
    data = bytearray(b"\0\0") + code
    data[0:2] = len(data).to_bytes(2, "little")
    g.runner = SC.ScriptRunner(g, bytes(data), {P: (0x800 << 3, 2)})
    mi = caster(g, 1)
    g.party[mi].mage_spells[:] = [13] + [0] * 79
    spells.open_book(g, mi, 0)
    spells.click_tab(g, 0)
    spells.click_line(g, 0)
    expect("a cast whose script changes level: the book closed", (g.level_number, g.book), (5, None))

    # dispel magic clears every character (EOB1: only the target)
    g = game_on()
    for c in g.party[:2]:
        c.effect_flags |= 0x40
    cast(g, caster(g, 1), 12)
    expect("dispel magic: both characters' invisibility gone", [bool(c.effect_flags & 0x40) for c in g.party[:2]],
           [False, False])

    # an offensive spell ends invisibility (effect 10 in EOB2)
    g = game_on()
    mi = caster(g, 1)
    cast(g, mi, 10)
    cast(g, mi, 13)
    expect("fireball while invisible: visible again", bool(g.party[mi].effect_flags & 0x40), False)
finally:
    games.select("eob1")


# --- Task 4: EOB2's new and changed party spells
import dataclasses
import monsters as M


def put(g, typ, block, pos=4, d=0, hp=50, **changes):
    kind = dataclasses.replace(M.monster_type_from_props(g.level.info.monster_props[typ]), **changes)
    i = next(i for i, m in enumerate(g.monsters.monsters) if not m.block)
    m = M.Monster(type=typ, unit=0, block=block, pos=pos, dir=d, hp=hp, hp_max=hp, steps_till_ranged=1,
                  ranged_attacks=kind.ranged_attacks, level_kind=kind)
    g.monsters.monsters[i] = m
    return m


def facing_open(g):
    """The party in an open spot facing an open square (no monsters, no scripts); that square."""
    lv = g.level
    for y in range(2, 30):
        for x in range(2, 30):
            if lv.is_open_block(x, y) and lv.is_open_block(x, y - 1) and lv.is_open_block(x, y - 2) \
                    and block_of(x, y) not in lv.info.triggers and block_of(x, y - 1) not in lv.info.triggers:
                g.player.x, g.player.y, g.player.facing = x, y, 0
                g.monsters.monsters = [M.Monster() for _ in g.monsters.monsters]
                return block_of(x, y - 1)
    raise AssertionError("no open spot")


games.select("eob2")
try:
    g = game_on()
    mi = caster(g, 1)
    c = g.party[mi]
    items = g.items
    hand = items.duplicate(next(i for i, it in enumerate(items.items) if i and it.block != -1 and it.type))
    items.items[hand].flags &= ~0x40
    c.inventory[0] = hand
    cast(g, mi, 9)
    expect("improved identify: the hand item identified", bool(items.items[hand].flags & 0x40), True)
    items.items[hand].flags = 0x20
    cast(g, mi, 22)
    expect("remove curse: not cursed, identified", items.items[hand].flags, 0x40)

    # wall of force
    g = game_on()
    F = facing_open(g)
    mi = caster(g, 1)
    cast(g, mi, 25)
    fx, fy = F % 32, F // 32
    expect("wall of force: the square ahead's sides 74", g.level.faces[fy][fx], (74, 74, 74, 74))
    for _ in range(((12 * 546) >> 1) // 1 + 546 + 5):
        g.update(55)
    expect("... gone when it ends", g.level.faces[fy][fx], (0, 0, 0, 0))
    g = game_on()
    F = facing_open(g)
    put(g, 0, F)
    n = len(g.messages)
    cast(g, caster(g, 1), 25)
    expect("with a monster there: it fails (Review Focus 4)",
           (g.level.faces[F // 32][F % 32], "The spell fails" in " ".join(g.messages[n:])), ((0, 0, 0, 0), True))
    g = game_on()
    mi = caster(g, 1)
    g.walls_of_force = [[g.level_number, 32 * 3 + 3 + k, 1000 * (k + 2)] for k in range(5)]
    F = facing_open(g)
    cast(g, mi, 25)
    expect("a sixth wall takes the place ending first", sorted(w[1] for w in g.walls_of_force),
           sorted([32 * 3 + 3 + k for k in range(1, 5)] + [F]))
    g = game_on()
    F = facing_open(g)
    cast(g, caster(g, 1), 25)
    here = g.level_number
    g.change_level(5, 5 * 32 + 5, 0)
    for _ in range(7000):
        g.update(55)
    g.change_level(here, g.player.y * 32 + g.player.x, 0) if False else g.change_level(here, F + 32, 0)
    expect("left and come back after its end: cleared (Review Focus 4)", g.level.faces[F // 32][F % 32], (0, 0, 0, 0))

    # disintegrate, flesh to stone, stone to flesh
    g = game_on()
    F = facing_open(g)
    m = put(g, 0, F, damage_modifier_evade=0)
    g.level.faces[F // 32][F % 32] = (1, 1, 0, 1)        # (the side facing the party open)
    import rules as RR
    saved = M.__dict__.get("_unused")
    import spells as SP
    sv = SP.monster_saves
    SP.monster_saves = lambda game, mm, t: False
    try:
        cast(g, caster(g, 1), 26)
        for _ in range(10):
            g.update(55)
        expect("disintegrate: the monster dead, the square ahead opened", (m.hp <= 0, g.level.faces[F // 32][F % 32]),
               (True, (0, 0, 0, 0)))
        g = game_on(graphics=True)
        F = facing_open(g)
        m = put(g, 0, F, damage_modifier_evade=0)
        cast(g, caster(g, 1), 27)
        expect("flesh to stone: the monster stoned (0x20)", bool(m.flags & 0x20), True)
        from scene import SceneBuilder
        view = SceneBuilder(g.level, g.gfx, g.item_gfx, g).render(g.player.x, g.player.y, g.player.facing)
        expect("... drawn in the stone colour (13)", 13 in bytes(view), True)
    finally:
        SP.monster_saves = sv
    g = game_on()
    ci = caster(g, 1)
    g.party[1].flags |= 8
    cast(g, ci, 28, target=1)
    expect("stone to flesh: flag 8 cleared", g.party[1].flags & 8, 0)

    # true seeing
    g = game_on()
    ci = caster(g, 2)
    cast(g, ci, 57)
    on = g.level.vmp_map[46]
    RR.remove_effect(g, ci, 57)
    expect("true seeing: wall 46's set 0 while it lasts, 1 after", (on, g.level.vmp_map[46]), (0, 1))

    # slay living, power word stun, harm, heal
    g = game_on()
    F = facing_open(g)
    m = put(g, 0, F, hp=200, damage_modifier_evade=0)
    SP.monster_saves = lambda game, mm, t: True
    try:
        g.rng.seed(1)
        cast(g, caster(g, 2), 56)
        expect("slay living, saved: 2d8+1 instead", 200 - 17 <= m.hp <= 200 - 3, True)
    finally:
        SP.monster_saves = sv
    g = game_on()
    F = facing_open(g)
    m = put(g, 0, F, hp=80, damage_modifier_evade=0)
    SP.monster_saves = lambda game, mm, t: False
    try:
        cast(g, caster(g, 1), 31)
    finally:
        SP.monster_saves = sv
    expect("power word stun (hp < 90): stoned", bool(m.flags & 0x20), True)
    g = game_on()
    ci = caster(g, 2)
    g.party[1].hp = 10
    cast(g, ci, 59, target=1)
    expect("heal: full", g.party[1].hp, g.party[1].hp_max)

    # turn undead on level 2's skeleton warriors (type 3, resistance 8)
    g = game_on(2, 0)
    F = facing_open(g)
    sk = put(g, 3, F, hp=40)
    ci = caster(g, 2)
    g.rng.seed(3)
    cast(g, ci, 62)
    first = (bool(sk.flags & 0x10), sk.mode, bool(sk.flags & 8), sk.spell_left)
    print("   turn undead:", first)
    expect("turn undead: marked (0x10); fled (flags 8, 40 steps) or held its ground",
           first[0] and (first[2:] == (True, 40) or not first[2]), True)
    flags = sk.flags
    cast(g, ci, 62)
    expect("... a second cast doesn't touch it", sk.flags, flags)
finally:
    games.select("eob1")


# --- Task 5: flying spells and the monsters' spells
def corridor(g, length=4):
    """The party at the east end of an open row of `length` squares, facing west;
    the squares west of it, nearest first."""
    lv = g.level
    for y in range(2, 30):
        for x in range(length + 1, 30):
            row = [(x - k, y) for k in range(length)]
            if all(lv.is_open_block(a, b) and block_of(a, b) not in lv.info.triggers for a, b in row):
                g.player.x, g.player.y, g.player.facing = x, y, 3
                g.monsters.monsters = [M.Monster() for _ in g.monsters.monsters]
                return [block_of(a, b) for a, b in row[1:]]
    raise AssertionError("no corridor")


def fly(g, ticks=60):
    for _ in range(ticks):
        g.update(55)
        if not g.flying and not g.combat.flashing:
            break


games.select("eob2")
try:
    sv = SP.monster_saves
    SP.monster_saves = lambda game, mm, t: False
    try:
        for spell in (4, 11, 13, 15, 17, 20, 24, 54):
            g = game_on()
            ahead = corridor(g)
            m = put(g, 0, ahead[1], d=1, hp=300, damage_modifier_evade=0, type_flags=3, immunity_flags=0)
            ci = caster(g, 2 if spell > 33 else 1)
            cast(g, ci, spell)
            fly(g)
            hit = m.hp < 300 or m.mode == 10
            expect(f"spell {spell} ({SP.spell_table()[spell].name}) reaches the monster two squares on", hit, True)
    finally:
        SP.monster_saves = sv

    # the monsters' spells (remote weapons 0-13): from three squares west, at the party
    for obj in (0, 2, 3, 4, 7, 9, 10, 11, 12, 13):
        g = game_on()
        ahead = corridor(g)
        for c in g.party:
            c.levels[0] = min(c.levels[0], 5)
        m = put(g, 0, ahead[2], d=1)
        hp = sum(c.hp for c in g.party)
        flags = [c.flags for c in g.party]
        saved = RR.saving_throw
        RR.saving_throw = lambda game, ci, t: False
        try:
            ok = magic.monster_spell_v2(g, m, obj)
            fly(g)
        finally:
            RR.saving_throw = saved
        touched = sum(c.hp for c in g.party) < hp or [c.flags for c in g.party] != flags
        want = obj != 13                     # (flesh to stone never works: charDeathSavingThrow's bug, kept)
        expect(f"monster object {obj} (spell {games.T.MAGIC_OBJECTS[obj][0]}): launched, the party "
               + ("touched" if want else "untouched"), (ok, touched), (True, want))

    # mystic defense against the monsters' fireball 1 (object 8)
    g = game_on()
    ahead = corridor(g)
    m = put(g, 0, ahead[2], d=1)
    g.party_effects |= 0x20000
    hp = [c.hp for c in g.party]
    magic.monster_spell_v2(g, m, 8)
    fly(g)
    expect("mystic defense: fireball 1 does at most 46 and the defense ends",
           (max(h - c.hp for c, h in zip(g.party, hp)) <= 46, bool(g.party_effects & 0x20000)), (True, False))
    expect("no 'monster spell N: step E5' notes", [n for n in g._notes if "step E5" in n], [])

    # Review Focus 5: a wall between; the death spell off the party's square
    g = game_on()
    ahead = corridor(g)
    m = put(g, 0, ahead[2], d=1)
    x, y = ahead[0] % 32, ahead[0] // 32
    g.level.faces[y][x] = (1, 1, 1, 1)
    hp = sum(c.hp for c in g.party)
    magic.monster_spell_v2(g, m, 10)
    fly(g)
    expect("a wall between: the death spell stops there, the party untouched",
           (sum(c.hp for c in g.party), len(g.flying)), (hp, 0))
finally:
    games.select("eob1")


# --- Final review: resting's heal spells and the paladin's lay on hands are the game's
import camp as CAMP
heal = []
for gid in ("eob1", "eob2"):
    games.select(gid)
    heal.append((CAMP.HEAL_SPELLS, CAMP.LAY_ON_HANDS, [games.T.CLERIC_LIST[n] for n in CAMP.HEAL_SPELLS]))
games.select("eob1")
expect("rest: heal spells and lay on hands by game (restParty_checkHealSpells, gui_eob eob2healSpells)", heal,
       [((2, 15, 20), 24, ["Cure Light Wnds", "Cure Serious", "Cure Critical"]),
        ((3, 16, 20), 28, ["Cure Light Wnds", "Cure Serious", "Cure Critical"])])


# --- Task 6: scrolls, wands, potions
def item_of_kind(g, kind, value):
    """A copy of the first item of that kind (item type extra & 0x7F), with `value`."""
    items = g.items
    src = next(i for i, it in enumerate(items.items)
               if i and it.block != -1 and items.types[it.type].extra & 0x7F == kind)
    new = items.duplicate(src)
    items.items[new].value = value
    return new


games.select("eob2")
try:
    g = game_on()
    ci = caster(g, 2)
    c = g.party[ci]
    c.hp = 10
    c.inventory[0] = item_of_kind(g, actions.KIND_CLERIC_SCROLL, 36)
    expect("a cleric scroll's name: EOB2's spell", g.items.scroll_name(c.inventory[0]), "Cleric Scroll of Cure Light Wounds")
    actions.use_hand(g, ci, 0)
    if g.book is not None and g.book.casting:
        spells.choose_target(g, ci)
    # (our change, 2026-12-21: + caster level x spell level - a scroll casts at level 9)
    expect("... read: cure light wounds (value 36, no offset)", min(c.hp_max, 20) <= c.hp <= min(c.hp_max, 27), True)
    g = game_on()
    mi = caster(g, 1)
    g.party[mi].inventory[0] = item_of_kind(g, actions.KIND_WAND, 5)
    actions.use_hand(g, mi, 0)
    expect("a wand of value 5: mystic defense (0x20000)", bool(g.party_effects & 0x20000), True)
    g = game_on()
    c = g.party[0]
    c.hp = 10
    c.inventory[0] = item_of_kind(g, actions.KIND_POTION, 1)
    actions.use_hand(g, 0, 0)
    expect("a potion of value 1: healing 2d4+2 (no decrement)", 14 <= c.hp <= 20, True)
    c.inventory[0] = item_of_kind(g, actions.KIND_POTION, 4)
    actions.use_hand(g, 0, 0)
    expect("a potion of value 4: 'satiated'", g.messages[-1].endswith("satiated!"), True)
finally:
    games.select("eob1")

print("FAILS:", fails)
sys.exit(1 if fails else 0)
