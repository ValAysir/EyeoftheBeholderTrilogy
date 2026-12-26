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
spells.py - Mage and cleric spells: the spellbook, casting, and what spells do.

Spell numbers follow the original: 1-25 mage spells (5 = Read Magic and
9 = Knock exist only as empty entries), 26-49 cleric spells (cleric spell k
is 25 + k), 50-52 monster-only spells.

Memorised spells: each character has 80 mage and 80 cleric slots, 10 per
spell level (EOB1 uses the first six of each, levels 1-5). A slot holds the
spell's number within its list (mage list or cleric list); casting moves it
to slot 8 as a negative number, to be relearnt at camp.

Using a spellbook (mage) or holy symbol (cleric) opens the spellbook in
place of the compass: tabs for the levels, the memorised spells of the
chosen level, and ABORT SPELL. Clicking a spell casts it. Some spells ask
"Cast spell on which character?" - then click a character's box.

What each spell does is in the _start_* and _end_* functions below,
following the original's spell callbacks. Spells that send a missile flying
(magic missile, fireball, lightning bolt...) are in magic.py.
"""

from __future__ import annotations

from dataclasses import dataclass

import audio
import rules

# (trilogy build, E5) The spell tables are each game's (games/<game>/tables.py):
# MAGE_LIST, CLERIC_LIST, MAGE_LEVELS, CLERIC_LEVELS, CLERIC_OFFSET, SPELL_NAMES,
# SPELL_FLAGS, SPELL_TIMING, SPELL_SOUNDS, WAND_SPELLS, BURNING_HANDS_DEST,
# CONE_OF_COLD_DEST, BOOK_TAB_NAMES, IDENTIFY_ADDITION, and SPELL_START /
# SPELL_END - which of the functions below each spell number runs. Read at call
# time; the old module names (SPELLS, MAGE_LIST, TAB_NAMES, ...) still answer, for
# the game selected (__getattr__ below).
#
# Spell type flags (the original's tables):
#   0x001 sets an effect flag on the target    0x002 armour class changes
#   0x004 sets a party effect flag              0x008 lasts a while (timer)
#   0x020 "cast on which character?"            0x040 the whole party
#   0x080 sparkles on the target                0x100 offensive (ends invisibility)
#   0x200 effect on every character             0x400 needs a free hand
#   0x800 (with 0x200) also on the unconscious  0x1000 sparkles in the view
#   0x2000 redraw the caster
#
# (our addition, EOB1) Identify: a 1st level mage spell every mage knows. In the
# mage lists (spellbook, memorised slots) it is 26 - the original's lists stop
# at 25; as a spell (SPELLS, casting) it is 53, after the original's 52 (mage 26
# would be the cleric's Bless). Cast on one character, it identifies everything
# they carry (as the Orb of Knowledge does for all). EOB2 has Improved Identify.
MSG_IDENTIFIED = "{}'s items are identified."


@dataclass(frozen=True)
class Spell:
    number: int
    name: str
    flags: int
    effect_flags: int
    damage_flags: int
    timing: tuple | None


_TABLES: dict = {}


def spell_table() -> tuple:
    """The current game's spells, by number (cached per game)."""
    import games
    gid = games.current().id
    if gid not in _TABLES:
        T = games.T
        _TABLES[gid] = tuple(Spell(i, T.SPELL_NAMES[i] if i < len(T.SPELL_NAMES) else "", f, e, d,
                                   T.SPELL_TIMING.get(i))
                             for i, (f, e, d) in enumerate(T.SPELL_FLAGS))
    return _TABLES[gid]


def _identify() -> tuple | None:
    from games import T
    return getattr(T, "IDENTIFY_ADDITION", None)


_FORWARD = {"MAGE_LIST": "MAGE_LIST", "CLERIC_LIST": "CLERIC_LIST", "MAGE_LEVELS": "MAGE_LEVELS",
            "CLERIC_LEVELS": "CLERIC_LEVELS", "CLERIC_OFFSET": "CLERIC_OFFSET", "SPELL_SOUNDS": "SPELL_SOUNDS",
            "WAND_SPELLS": "WAND_SPELLS", "BURNING_HANDS_DEST": "BURNING_HANDS_DEST",
            "CONE_OF_COLD_DEST": "CONE_OF_COLD_DEST", "TAB_NAMES": "BOOK_TAB_NAMES"}


def __getattr__(name):
    """(trilogy build) The old module-level spell tables, for the game selected."""
    from games import T
    if name == "SPELLS":
        return spell_table()
    if name in _FORWARD:
        return getattr(T, _FORWARD[name])
    if name in ("MAGE_IDENTIFY", "SPELL_IDENTIFY", "IDENTIFY_KNOWN"):
        ident = _identify()
        if ident is None:
            return {"MAGE_IDENTIFY": -1, "SPELL_IDENTIFY": -1, "IDENTIFY_KNOWN": 0}[name]
        return {"MAGE_IDENTIFY": ident[0], "SPELL_IDENTIFY": ident[1],
                "IDENTIFY_KNOWN": 1 << (ident[0] - 1)}[name]
    if name == "FLYING":
        return {n for n, f in T.SPELL_START.items() if f == "flying"}
    raise AttributeError(f"module 'spells' has no attribute {name!r}")


def spell_number(book_type: int, n: int) -> int:
    """A memorised slot's spell (n, from the mage or cleric list) as a spell number."""
    from games import T
    if book_type == 1:
        return n + T.CLERIC_OFFSET
    ident = _identify()
    return ident[1] if ident and n == ident[0] else n


def list_number(spell: int) -> tuple[int, int]:
    """The other way: (book type, n in its list)."""
    from games import T
    ident = _identify()
    if ident and spell == ident[1]:
        return 0, ident[0]
    return (1, spell - T.CLERIC_OFFSET) if spell > T.CLERIC_OFFSET else (0, spell)


MSG_FREE_HAND = "You must have a free hand for this spell."
MSG_TWO_ACTIVE = "You can't have two of this spell type active."
MSG_CASTS = "{} casts {}."
MSG_ON_WHOM = "Cast spell on which character?"
MSG_ABORTED = "Spell aborted."
MSG_MISSED = "{} missed the monster."
MSG_FRONT = "{} must be in the front ranks to hit!"
MSG_NO_EFFECT = "no effect."
MSG_HIGH_AC = "{} already has a high base armor class."
MSG_DISPELLED = "All spells on {} are dispelled."
MSG_BLESSED = "The party is already blessed!"
MSG_AID_FAILS = "The aid spell fails!"
MSG_ALREADY_CHAR = "{} is already under the effect of a {} spell."       # (EOB2's magicStrings7)
MSG_ALREADY_PARTY = "The party is already under the effect of a {} spell."
MSG_SPELL_FAILS = "The spell fails!"                                      # (EOB2's magicStrings8)
MSG_NO_MONSTER = "No monster within reach!"
MSG_AID_ALREADY = "{} is already under the effect of an aid spell."

BOOK_SLOT_DISABLED = 4          # disabled_slots bit: the book rests after a cast
EVT_BOOK_READY = 11


# --- Characters' spells ------------------------------------------------------------------

def spells_from_save(raw: bytes) -> list[int]:
    """EOB1 saves keep 6 slots for each of 5 levels; in play there are 10."""
    out = [0] * 80
    for lv in range(5):
        for k in range(6):
            b = raw[lv * 6 + k] if lv * 6 + k < len(raw) else 0
            out[lv * 10 + k] = b - 256 if b > 127 else b
    return out


def _level_index(c, class_type: int) -> int:
    from party import CLASS_TYPES
    for i, t in enumerate(CLASS_TYPES[c.cls]):
        if t == class_type:
            return i
    return -1


def mage_level(game, ci: int) -> int:
    """Caster level for mage spells (9 for scrolls and wands; 5/9 for monsters)."""
    if game.book and game.book.scroll_slot:
        return 9
    if ci < 0:
        return 5 if game.level_number < 7 else 9
    c = game.party[ci]
    i = _level_index(c, 1)
    return c.levels[i] if i > -1 else 1


def cleric_level(game, ci: int) -> int:
    """Caster level for cleric spells; paladins cast from 9th level as level-8."""
    if game.book and game.book.scroll_slot:
        return 9
    if ci < 0:
        return 5 if game.level_number < 7 else 9
    c = game.party[ci]
    i = _level_index(c, 2)
    if i > -1:
        return c.levels[i]
    i = _level_index(c, 4)
    if i > -1 and c.levels[i] > 8:
        return c.levels[i] - 8
    return 1


# --- The spellbook --------------------------------------------------------------------

@dataclass
class Book:
    """The open spellbook (the original's _openBook* variables)."""
    char: int
    type: int                 # 0 mage, 1 cleric
    level: int = 0            # tab 0-4
    selected: int = 0         # 0-5 a spell line, 6 = ABORT SPELL
    offset: int = 0
    scroll_slot: int = 0      # hand + 1 while casting from a scroll or wand
    casting: int = 0          # spell waiting for "on which character?"
    open: bool = True

    def slots(self, game) -> list[int]:
        c = game.party[self.char]
        return c.cleric_spells if self.type == 1 else c.mage_spells


def open_book(game, ci: int, book_type: int) -> None:
    """Open a character's spellbook or holy symbol (useMagicBookOrSymbol),
    where it was last left."""
    c = game.party[ci]
    b = Book(ci, book_type, c.slot_status[3] if 0 <= c.slot_status[3] < 5 else 0,
             c.slot_status[2] if 0 <= c.slot_status[2] < 7 else 0,
             c.slot_status[4] if c.slot_status[4] in (0, 6) else 0)
    game.book = b
    avail = b.slots(game)
    base = b.level * 10
    if avail[base + b.offset + b.selected] <= 0 if b.offset + b.selected < 10 else True:
        b.offset, b.selected = 0, 0
        while b.selected < 10 and avail[base + b.selected] <= 0:
            b.selected += 1
        if b.selected == 10:
            b.offset, b.selected = 0, 6
        elif b.selected > 5:
            b.offset, b.selected = 6, b.selected - 6


def close_book(game) -> None:
    game.book = None


def _remember(game, b: Book) -> None:
    c = game.party[b.char]
    c.slot_status[3], c.slot_status[2], c.slot_status[4] = b.level, b.selected, b.offset


def click_tab(game, level: int) -> None:
    """A level tab (clickedSpellbookTab): select its first memorised spell."""
    b = game.book
    b.level, b.offset = level, 0
    avail = b.slots(game)
    b.selected = 0
    while b.selected < 6 and avail[level * 10 + b.selected] <= 0:
        b.selected += 1
    _remember(game, b)


def click_line(game, line: int) -> None:
    """A spell line (0-5) of the book: select it and cast it
    (clickedSpellbookList)."""
    b = game.book
    avail = b.slots(game)
    if b.offset + line >= 9 or avail[b.level * 10 + b.offset + line] <= 0:
        return
    b.selected = line
    _remember(game, b)
    if game.party[b.char].disabled_slots & BOOK_SLOT_DISABLED:
        return
    cast_spell(game, spell_number(b.type, avail[b.level * 10 + b.offset + line]), 0)


def click_scroll(game, right: bool) -> None:
    """(trilogy build) EOB2's list-scroll button (clickedSpellbookScroll): the
    other six of the level's nine places, skipping a half with nothing ready."""
    b = game.book
    avail = b.slots(game)
    base = b.level * 10
    if avail[base] > 0:
        step = 6 if right else -6
        b.offset += step
        if b.offset >= 9:
            b.offset = 0
        elif b.offset < 0:
            b.offset = 9 - 9 % 6
        for _ in range(4):
            if any(avail[base + i] > 0 for i in range(b.offset, min(b.offset + 6, 10))):
                break
            b.offset = 0 if right else max(0, b.offset - 6)
        b.selected = 0
    else:
        b.offset = 6
    _remember(game, b)


def use_scroll(game, ci: int, spell: int, hand: int) -> None:
    """Read a scroll or use a wand: cast a spell at caster level 9
    (useMagicScroll)."""
    saved = game.book
    if saved is not None and saved.casting:
        return                          # (our fix: "on which character?" is up - answer that first)
    b = Book(ci, list_number(spell)[0], scroll_slot=hand + 1, open=False)
    b.saved = saved
    game.book = b
    cast_spell(game, spell, hand)
    if game.book is b and not b.casting:
        _finish_scroll(game)


def _finish_scroll(game) -> None:
    b = game.book
    c = game.party[b.char]
    slot = b.scroll_slot - 1
    if slot >= 0:                                    # (read from a hand; never otherwise, but no crash)
        c.disabled_slots ^= 1 << slot
        rules.set_char_timer(game, b.char, 18, slot + 2)
    game.book = getattr(b, "saved", None)


def _use_up_hand_item(game, ci: int, slot: int) -> None:
    """A scroll is gone once read; a wand loses a charge and crumbles when
    the last is used (updateUsedCharacterHandItem)."""
    c = game.party[ci]
    item = c.inventory[slot]
    if not item:
        return
    it = game.items.items[item]
    import games
    v2 = games.current().rules.spells_v2
    if it.type == 48 or (v2 and it.type == 62):      # wand (DarkMoonEngine's: types 48 and 62)
        if v2 and it.value == 5:                     # (EOB2: the wand of mystic defense never runs out)
            return
        charges = (it.flags & 0x3F) - 1
        if charges > 0:
            it.flags -= 1
            return
    elif it.type not in ((26, 34, 35) if v2 else (34, 35)):     # not a scroll (EOB2: nor type 26)
        return
    game.items.free(item)
    c.inventory[slot] = 0


# Each spell's sound effect (ADLIB.DAT track): T.SPELL_SOUNDS (each game's tables).


# --- Casting -------------------------------------------------------------------------

def cast_spell(game, spell: int, hand: int, target: int | None = None) -> None:
    """Start casting (castSpell): check hands, use up the memorised spell
    (or the scroll), announce it, and either ask for a target or go.
    (our addition: `target` given - a gambit's - answers "on which
    character?" at once)"""
    b = game.book
    table = spell_table()
    if not 0 < spell < len(table):
        return                                          # (our fix: a slot from another game's list)
    s = table[spell]
    c = game.party[b.char]
    if s.flags & 0x100 and c.effect_flags & rules.EFFECT_INVISIBLE:
        from games import T
        rules.remove_effect(game, b.char, T.INVISIBILITY_SPELL)
    if s.flags & 0x400:
        if c.inventory[0] and c.inventory[1]:
            game.warn(MSG_FREE_HAND)
            return
        if is_magic_effect_item(c.inventory[0]) or is_magic_effect_item(c.inventory[1]):
            game.warn(MSG_TWO_ACTIVE)
            return
    from games import T, current
    if current().rules.spells_v2 and spell == T.CLERIC_OFFSET + 29:
        pass                                            # (EOB2: Turn Undead is never used up)
    elif not b.scroll_slot:
        avail = b.slots(game)
        base = b.level * 10
        i = b.offset + b.selected
        tmp = avail[base + i]
        if i < 8:
            avail[base + i:base + 8] = avail[base + i + 1:base + 9]
        avail[base + 8] = -tmp
        if avail[base + i] < 0:
            b.selected -= 1
            if b.selected == -1:
                if b.offset:
                    b.offset, b.selected = 0, 5
                else:
                    b.selected = 6
        _remember(game, b)
    elif hand != -1:
        if s.flags & 0x20 and target is None:
            # (our change: the original uses the scroll up here, so cancelling loses it)
            b.unspent = (hand, c.inventory[hand])
        else:
            _use_up_hand_item(game, b.char, hand)
    game.show(MSG_CASTS.format(c.name, s.name))
    if game.combat is not None:
        game.combat.last_caster = b.char               # (the combat log: whose spell killed)
    if s.flags & 0x20:
        if target is not None:
            start_spell(game, spell, target)
            return
        b.casting = spell
        game.warn(MSG_ON_WHOM)
        return
    start_spell(game, spell, b.char)


def cast_memorised(game, ci: int, spell: int, where: int, target: int) -> None:
    """(our addition, for gambits) Cast the spell memorised in slot `where`
    as if picked from the closed book; where the book was left open stays."""
    c = game.party[ci]
    saved_book, saved_status = game.book, list(c.slot_status[2:5])
    pos = where % 10
    offset = 6 if pos > 5 else 0
    b = Book(ci, list_number(spell)[0], where // 10, pos - offset, offset, open=False)
    game.book = b
    try:
        cast_spell(game, spell, 0, target=target)
    finally:
        c.slot_status[2:5] = saved_status
        if game.book is b:
            game.book = saved_book


def choose_target(game, ci: int | None) -> None:
    """The answer to "Cast spell on which character?" (None = abort)."""
    b = game.book
    spell, b.casting = b.casting, 0
    unspent, b.unspent = getattr(b, "unspent", None), None
    if unspent and ci is not None and game.party[b.char].inventory[unspent[0]] != unspent[1]:
        ci = None                                   # (the scroll's been moved: nothing is cast)
    if ci is None:
        game.warn(MSG_ABORTED)
        if b.scroll_slot:
            _finish_scroll(game)
        return
    if game.party[ci].flags & 1:
        if unspent:
            _use_up_hand_item(game, b.char, unspent[0])
        start_spell(game, spell, ci)
        if b.scroll_slot and game.book is b:
            _finish_scroll(game)


def start_spell(game, spell: int, target: int) -> None:
    """The spell takes effect (startSpell)."""
    b = game.book
    s = spell_table()[spell]
    from games import T
    audio.play(T.SPELL_SOUNDS[spell])
    if s.flags & 0xE0:
        audio.amiga_only(104)                           # (the Amiga's sparkle sound)
    c = game.party[target]
    game.spell_target = target
    game.active_spell = spell
    if s.flags & 0x20:
        game.show(f"{c.name}")
        game.show("ok")
    import games
    v2 = games.current().rules.spells_v2
    if s.flags & 0x30 and s.effect_flags & c.effect_flags:
        if v2:                                          # (EOB2 warns: magicStrings7[0])
            game.warn(MSG_ALREADY_CHAR.format(c.name, s.name))
    elif s.flags & 0x50 and s.effect_flags & game.party_effects:
        if v2:
            game.warn(MSG_ALREADY_PARTY.format(s.name))
        elif s.effect_flags == 0x400:                   # (EOB1 warns only for bless)
            game.warn(MSG_BLESSED)
    else:
        if s.flags & 8 and s.timing:
            base, ticks, factor = s.timing
            level = cleric_level(game, b.char) if b.type == 1 else mage_level(game, b.char)
            rules.set_char_timer(game, target, ticks * base + ticks * level * factor, -spell)
        start = _callback("start", spell)
        if start is not None and start(game, b, target) is False:
            pass                                        # the spell fizzled (no flags set)
        else:
            if s.flags & 1:
                c.effect_flags |= s.effect_flags
            if s.flags & 4:
                game.party_effects |= s.effect_flags
            if s.flags & 0x200:
                for i, other in enumerate(game.party):
                    if not rules.test_character(other, 1):
                        continue
                    if not rules.test_character(other, 2) and not s.flags & 0x800:
                        continue
                    other.effect_flags |= s.effect_flags
            if s.flags & 2 and game.items is not None:
                import inventory
                inventory.recalc_armor_class(game, target)
    if game.items is not None:
        game.items.changes += 1
    if not b.scroll_slot:
        caster = game.party[b.char]
        caster.disabled_slots |= BOOK_SLOT_DISABLED
        rules.set_char_timer(game, b.char, 72, EVT_BOOK_READY)
    if v2:                                              # (EOB2: the party's square hears of it)
        level, run = game.level, getattr(game, "run_script", None)
        if run is not None:
            run(game.player.y * 32 + game.player.x, 0x800)
        if game.level is not level:
            game.book = None                            # (our fix: the book was the old level's)


def end_effect(game, ci: int, spell: int) -> None:
    """A spell running out on a character (removeCharacterEffect's callback
    and flag clearing). Called from rules.remove_effect."""
    table = spell_table()
    s = table[spell] if 0 <= spell < len(table) else None
    if s is None:
        return
    c = game.party[ci]
    end = _callback("end", spell)
    if end is not None:
        end(game, c)
    if s.flags & 1:
        c.effect_flags &= ~s.effect_flags
    if s.flags & 4:
        game.party_effects &= ~s.effect_flags
    if s.flags & 0x200:
        for i, other in enumerate(game.party):
            if not rules.test_character(other, 1):
                continue
            if not rules.test_character(other, 2) and not s.flags & 0x800:
                continue
            other.effect_flags &= ~s.effect_flags
    if s.flags & 2 and game.items is not None:
        import inventory
        inventory.recalc_armor_class(game, getattr(game, "spell_target", ci))


# --- Helpers used by the spells ---------------------------------------------------------

def is_magic_effect_item(item: int) -> bool:
    return 10 < item < 18


def _ahead(game) -> int:
    from actions import _block_ahead
    return _block_ahead(game)


def monster_saves(game, m, type_: int) -> bool:
    """A monster's saving throw (trySavingThrow with the warrior table)."""
    level = m.kind.level
    if rules.SAVE_LEVEL_MAX[0] < level:
        level = rules.SAVE_LEVEL_MAX[0]
    level = int(level / rules.SAVE_LEVEL_DIV[0])            # C division (towards zero)
    target = rules.SAVE_TABLES[0][level + rules.SAVE_TYPE_STRIDE[0] * type_]
    return rules.roll_dice(game.rng, 1, 20) >= target


def spell_damage_monster(game, m, times, pips, base, flags, save_type, save_effect) -> bool:
    """calcAndInflictMonsterDamage for spells: dice, a saving throw that
    halves (effect 0/1) or cancels (3) it, evasion for "magic" (flag 1).
    True if it was hurt."""
    import combat
    name = combat.monster_name(game, m)
    s = rules.roll_dice(game.rng, times, pips, base)
    saved = save_type != 5 and monster_saves(game, m, save_type)
    if saved:
        s = 0 if save_effect == 3 else (s >> 1 if save_effect in (0, 1) else s)
    if flags & 1 and rules.roll_dice(game.rng, 1, 100) < m.kind.damage_modifier_evade:
        game.combat.log(combat.MSG_EVADES.format(name))           # (the combat log: why)
        return False
    if s > 0:
        game.combat.damage_monster(m, s, bool(flags & 0x800),
                                   line=combat.MSG_SPELL_HALF.format(name, s) if saved else None)
    elif saved:
        game.combat.log(combat.MSG_SPELL_RESISTED.format(name))
    return s > 0


FREEZE_CHANCE, FREEZE_TURNS = 25, 5        # (our change) cone of cold: percent, and the monster's own turns
MSG_FROZEN = "The {} is frozen!"


def freeze_monster(game, m) -> bool:
    """(our change) Cone of cold's chill: a monster it hurt may be frozen - no move, no attack - for FREEZE_TURNS of
    its own turns (mode 10, as the hold spells). Not one whose kind can't be held (EOB2's immunity 2)."""
    import combat
    from monsters import MODE_FRIENDLY
    if m.hp <= 0 or m.kind.immunity_flags & 2 or rules.roll_dice(game.rng, 1, 100) > FREEZE_CHANCE:
        return False
    if m.mode == MODE_FRIENDLY:
        game.mover.turn_friendly_hostile()                 # (it was attacked: they all turn, as for any blow)
    m.spell_left = max(FREEZE_TURNS, m.spell_left if m.mode == 10 else 0)
    m.mode = 10
    game.combat.log(MSG_FROZEN.format(combat.monster_name(game, m)))
    game.monsters.changes += 1
    return True


def status_hit(game, m, type_: int, try_evade: bool, mod: int) -> bool:
    """A spell's effect on a monster (magicObjectStatusHit); fear is type 6."""
    import combat
    import games
    imm = m.kind.immunity_flags                       # (EOB2's data only; EOB1's types have none)
    if try_evade and (rules.roll_dice(game.rng, 1, 100) < m.kind.damage_modifier_evade or imm & 0x10):
        game.combat.log(combat.MSG_EVADES.format(combat.monster_name(game, m)))
        return True
    if monster_saves(game, m, mod):
        game.combat.log(combat.MSG_SPELL_RESISTED.format(combat.monster_name(game, m)))
        return False
    if type_ in (0, 1, 2):
        para = (m.kind.type_flags & 1) if type_ == 0 else ((m.kind.type_flags & 2) if type_ == 1 else 1)
        if para and not imm & 2:
            m.mode, m.spell_left = 10, 15
    elif type_ in (3, 4):
        if not (type_ == 3 and imm & 8):
            game.combat.damage_monster(m, 1000, True, line=f"The {combat.monster_name(game, m)} is slain!")
    elif type_ == 5:
        m.flags |= 0x20
    elif type_ == 6:
        typed = m.kind.type_flags & 3 or games.current().rules.spells_v2    # (EOB2: any type)
        if typed and not imm & 4 and m.mode not in (7, 8, 10):
            from monsters import next_direction
            m.mode, m.spell_left = 0, 20
            m.flags |= 8
            game.mover.next_step(m, -1, (next_direction(m.block, game.mover.party_block) ^ 4) >> 1)
    game.monsters.changes += 1
    return True


def _cause_wounds(game, b, times, pips, base) -> None:
    """Touch attack on the monster ahead (front rank only)."""
    ci = b.char
    name = game.party[ci].name
    if ci not in (0, 1):
        game.warn(MSG_FRONT.format(name))
        return
    m = game.combat.closest_monster(ci, _ahead(game))
    if m is None:
        game.warn(MSG_MISSED.format(name))
        return
    if not game.combat.character_hits(ci, m, 0, True):
        return
    if times == -1:                                     # (harm: all but 1d4 of its full hit points)
        times, pips, base = 0, 0, m.hp_max - rules.roll_dice(game.rng, 1, 4)
    spell_damage_monster(game, m, times, pips, base, 0x801, 4, 2)


# Magic weapons (shocking grasp, vampiric touch, flame blade): a temporary
# item in a free hand, from the item table's reserved entries 11-16 and
# item types 51-56.
def _create_magic_weapon(game, target, dice, pips, inc, item_flags, icon) -> bool:
    items = game.items
    t = next((i for i in range(51, 57) if i < len(items.types) and items.types[i].armor_class == -30), None)
    it = next((i for i in range(11, 17) if items.items[i].block == -2), None)
    if t is None or it is None:
        return False
    from items import ItemType
    items.types[t] = ItemType(inv_flags=0, hand_flags=0, armor_class=0, allowed_classes=0x0F, hands=0,
                              dmg_small=(dice, pips, inc), dmg_large=(dice, pips, inc), unk=0, extra=1)
    item = items.items[it]
    item.flags, item.icon, item.value, item.type = 0x20 | item_flags, icon, 0, t
    item.pos, item.block, item.name_id, item.name_unid, item.prev, item.next = 0, 0, 0, 0, 0, 0
    c = game.party[target]
    c.inventory[0 if c.inventory[1] else 1] = it
    items.changes += 1
    return True


def remove_magic_weapon(game, item: int) -> None:
    items = game.items
    t = items.items[item].type
    if 51 <= t <= 56:
        items.types[t] = items.types[t].__class__(**{**vars(items.types[t]), "armor_class": -30})
    items.items[item].block = -2
    items.items[item].level = 0xFF
    items.changes += 1


def _end_magic_weapon(game, c) -> None:
    for i in (0, 1):
        if is_magic_effect_item(c.inventory[i]):
            remove_magic_weapon(game, c.inventory[i])
            c.inventory[i] = 0


def _magic_weapon_failed(game, target, spell) -> bool:
    import games
    if games.current().rules.spells_v2:
        game.warn(MSG_SPELL_FAILS)                      # (EOB2: magicStrings8[0] / [2])
    rules.delete_char_timer(game, target, -spell)
    return False


# --- The spells -----------------------------------------------------------------------

def _start_armor(game, b, t):
    c = game.party[t]
    c.effects_remainder[0] = mage_level(game, b.char) + 8
    import inventory
    if inventory.DEX_AC_MOD[max(0, min(24, c.dexterity))] + 6 >= c.armor_class:
        import games
        game.warn(games.text("MSG_HIGH_AC", MSG_HIGH_AC).format(c.name))


def _start_burning_hands(game, b, t):
    from games import T
    cl = mage_level(game, b.char)
    block = _ahead(game)
    by_pos = {m.pos: m for m in game.monsters.monsters if m.block == block and block}
    facing = game.player.facing
    for i in range(T.BURNING_HANDS_TARGETS):          # (EOB2: 6 places of 8 per facing)
        m = by_pos.get(T.BURNING_HANDS_DEST[facing * T.BURNING_HANDS_STRIDE + i])
        if m is not None:
            spell_damage_monster(game, m, 1, 3, cl << 1, 0x21, 4, 0)


def _start_detect_magic(game, b, t):
    pass                                   # (icons turn blue while the effect lasts)


def _start_shocking_grasp(game, b, t):
    if not _create_magic_weapon(game, t, 1, 8, mage_level(game, b.char), 0x10, 82):
        return _magic_weapon_failed(game, t, game.active_spell)


def _start_vampiric_touch(game, b, t):
    if not _create_magic_weapon(game, t, mage_level(game, b.char) >> 1, 6, 0, 0x18, 83):
        return _magic_weapon_failed(game, t, game.active_spell)


def _start_flame_blade(game, b, t):
    if not _create_magic_weapon(game, t, 1, 4, 4, 0, 84):
        return _magic_weapon_failed(game, t, game.active_spell)


def _end_vampiric_touch(game, c):
    c.hp = min(c.hp, c.hp_max)
    _end_magic_weapon(game, c)


def _start_dispel_magic(game, b, t):
    """spellCallback_start_dispelMagic: EOB1 the target (with a message), EOB2
    every character."""
    import games
    if games.current().rules.spells_v2:
        for i, c in enumerate(game.party):
            if rules.test_character(c, 1):
                rules.remove_all_effects(game, i)
        return
    game.show(MSG_DISPELLED.format(game.party[t].name))
    if rules.test_character(game.party[t], 1):
        rules.remove_all_effects(game, t)


def _start_fear(game, b, t):
    block = _ahead(game)
    for m in list(game.monsters.monsters):
        if m.block == block and block:
            status_hit(game, m, 6, True, 4)


def _start_stoneskin(game, b, t):
    game.party[t].effects_remainder[1] = (mage_level(game, b.char) >> 1) + rules.roll_dice(game.rng, 1, 4)


def _start_cone_of_cold(game, b, t):
    audio.amiga_only(98)
    cl = mage_level(game, b.char)
    here = game.mover.party_block
    facing = game.player.facing
    from games import T

    def strike():                       # (after the vortex, as the original: then every monster in the cone)
        for d in T.CONE_OF_COLD_DEST[facing]:
            block = (here + d) & 0x3FF
            for m in list(game.monsters.monsters):
                if m.block == block and block and m.hp > 0:
                    if spell_damage_monster(game, m, cl, 4, cl, 0x41, 5, 0):
                        freeze_monster(game, m)

    import magic
    import random
    game.explosions.append(magic.Vortex(random.Random(game.rng.random()), strike))


def cure_bonus(level: int, cleric_spell: int) -> int:
    """(our change) What a cure spell heals besides its dice: the caster's level x the spell's own level (light 1,
    serious 4, critical 5). `cleric_spell`: its number in the cleric list."""
    from games import T
    return level * T.CLERIC_LEVELS[cleric_spell - 1]


def _heal(dice, pips, base):
    def start(game, b, t):
        from games import T
        extra = cure_bonus(cleric_level(game, b.char), game.active_spell - T.CLERIC_OFFSET)
        rules.modify_hit_points(game, t, rules.roll_dice(game.rng, dice, pips, base) + extra)
    return start


def _cause(times, pips, base):
    def start(game, b, t):
        _cause_wounds(game, b, times, pips, base)
    return start


def _start_aid(game, b, t):
    c = game.party[t]
    if not rules.test_character(c, 3):
        game.warn(MSG_NO_EFFECT)
    elif c.effects_remainder[3]:
        import games
        game.warn(MSG_AID_ALREADY.format(c.name) if games.current().rules.spells_v2 else MSG_AID_FAILS)
    else:
        c.effects_remainder[3] = rules.roll_dice(game.rng, 1, 8)
        c.hp += c.effects_remainder[3]
        c.effect_flags |= 0x1000
        return None
    rules.delete_char_timer(game, t, -game.active_spell)
    return False


def _end_aid(game, c):
    c.hp -= c.effects_remainder[3]
    c.effects_remainder[3] = 0
    c.effect_flags &= ~0x1000


def _start_slow_poison(game, b, t):
    c = game.party[t]
    if c.flags & rules.FLAG_POISONED:
        c.effect_flags |= rules.EFFECT_SLOW_POISON
        rules.set_char_timer(game, t, 32760 + 32760 * cleric_level(game, b.char), -game.active_spell)
    else:
        game.warn(MSG_NO_EFFECT)


def _end_slow_poison(game, c):
    c.effect_flags &= ~rules.EFFECT_SLOW_POISON


def _start_create_food(game, b, t):
    for c in game.party:
        if rules.test_character(c, 3):
            c.food = 100


def _start_remove_paralysis(game, b, t):
    left = 4
    for c in game.party:
        if c.flags & rules.FLAG_PARALYSED and left:
            c.flags &= ~rules.FLAG_PARALYSED
            left -= 1


def _start_neutralize_poison(game, b, t):
    if game.party[t].flags & rules.FLAG_POISONED:
        rules.neutralize_poison(game, t)
    else:
        game.warn(MSG_NO_EFFECT)


def _start_raise_dead(game, b, t):
    c = game.party[t]
    if c.hp == -10 and (c.race_sex >> 1) != 1:          # elves can't be raised
        c.hp = 1
    else:
        game.warn(MSG_NO_EFFECT)


def _start_lay_on_hands(game, b, t):
    rules.modify_hit_points(game, t, game.party[b.char].levels[0] << 1)


# --- (trilogy build, E5) EOB2's spells -------------------------------------------------

def _single_target(game, ci: int, dist: int):
    """findSingleSpellTarget: the nearest monster within `dist` squares ahead, not
    past a side spells can't cross."""
    from game import DELTAS
    p = game.player
    bl = p.y * 32 + p.x
    for _ in range(dist):
        x, y = game.level.ahead(bl & 31, bl >> 5, p.facing)
        if not game.level.in_bounds(x, y):
            return None
        bl = y * 32 + x
        m = game.combat.closest_monster(ci, bl)
        if not game.level.wall_flags[game.level.faces[y][x][p.facing ^ 2]] & 1:
            return None
        if m is not None:
            return m
    return None


MSG_PARTY_IDENTIFIED = "The party's items are identified."


def _start_improved_identify(game, b, t):
    """spellCallback_start_improvedIdentify: the items in both hands are known. (our change)
    Everything the whole party carries, at once (Identify does one character's)."""
    import inventory
    for ci, c in enumerate(game.party):
        if c.present:
            inventory.identify_items_of(game, ci)
    game.items.changes += 1
    game.show(MSG_PARTY_IDENTIFIED)


def _start_remove_curse(game, b, t):
    """spellCallback_start_removeCurse: cursed items (0x20) become known and free."""
    for item in game.party[t].inventory[:27]:
        it = game.items.items[item] if item else None
        if it is not None and it.flags & 0x20 and not is_magic_effect_item(item):
            it.flags = (it.flags & ~0x20) | 0x40
    game.items.changes += 1


WALL_OF_FORCE = 74
MAX_WALLS_OF_FORCE = 5


def _start_wall_of_force(game, b, t):
    """spellCallback_start_wallOfForce: the empty square ahead walled in (wall 74)
    for (mage level * 546 / 2 + 546) ticks; five at most - a sixth takes the
    place of the one ending first. (Our fix: each wall remembers its level - the
    original's would clear that square on whichever level the party is on.)"""
    from game import TICK_MS
    block = _ahead(game)
    x, y = block & 31, block >> 5
    if any(game.level.faces[y][x]) or game.monsters.count(block):
        game.warn(MSG_SPELL_FAILS)
        return
    walls = game.walls_of_force
    if len(walls) >= MAX_WALLS_OF_FORCE:
        first = min(walls, key=lambda w: w[2])
        game.destroy_wall_of_force(first)
    ticks = ((mage_level(game, b.char) * 546) >> 1) + 546
    game.level.faces[y][x] = (WALL_OF_FORCE,) * 4
    walls.append([game.level_number, block, ticks * TICK_MS])


def _start_disintegrate(game, b, t):
    """spellCallback_start_disintegrate: the monster ahead destroyed (status 4); the
    square ahead loses its walls."""
    m = _single_target(game, b.char, 1)
    if m is not None:
        status_hit(game, m, 4, True, 4)
    block = _ahead(game)
    game.level.faces[block >> 5][block & 31] = (0, 0, 0, 0)


def _start_flesh_to_stone(game, b, t):
    """spellCallback_start_fleshToStone: the closest monster ahead turned to stone."""
    m = game.combat.closest_monster(b.char, _ahead(game))
    if m is not None:
        status_hit(game, m, 5, True, 4)
    else:
        game.warn(MSG_NO_MONSTER)


def _start_stone_to_flesh(game, b, t):
    c = game.party[t]
    if c.flags & rules.FLAG_PETRIFIED:
        c.flags &= ~rules.FLAG_PETRIFIED
    else:
        game.warn(MSG_NO_EFFECT)


def _start_true_seeing(game, b, t):
    """spellCallback_start_trueSeeing: wall 46 (illusions) drawn as nothing."""
    game.level.vmp_map[46] = 0


def _end_true_seeing(game, c):
    game.level.vmp_map[46] = 1


def _start_slay_living(game, b, t):
    """spellCallback_start_slayLiving (and finger of death): within two squares;
    if it saves, 2d8+1 instead."""
    m = _single_target(game, b.char, 2)
    if m is not None and not status_hit(game, m, 3, True, 4):
        game.combat.damage_monster(m, rules.roll_dice(game.rng, 2, 8, 1), True)


def _start_power_word_stun(game, b, t):
    m = _single_target(game, b.char, 2)
    if m is not None and m.hp < 90:
        status_hit(game, m, 5, True, 4)


_start_harm = _cause(-1, -1, -1)


def _start_heal(game, b, t):
    c = game.party[t]
    if c.hp_max <= c.hp:
        game.warn(MSG_NO_EFFECT)
    else:
        rules.modify_hit_points(game, t, c.hp_max - c.hp)


def _start_turn_undead(game, b, t):
    """spellCallback_start_turnUndead: each undead (type flag 4) in the square ahead
    not yet tried (flag 0x10) is tried once with one 1d20 against the cleric's level
    (TURN_UNDEAD_EFFECT): 0xFF destroys it, else at or over the number it flees."""
    from games import T
    import magic
    from monsters import next_direction
    block = _ahead(game)
    if not game.monsters.count(block):
        return
    level = cleric_level(game, b.char)
    r = rules.roll_dice(game.rng, 1, 20)
    hit = False
    for m in magic.find_block_monsters(game, block, 4, 4, True, True):
        if m.kind.type_flags & 4 and not m.flags & 0x10 and m.kind.turn_undead_resist > 0:
            m.flags |= 0x10
            e = T.TURN_UNDEAD_EFFECT[m.kind.turn_undead_resist * 14 + min(level, 14)]
            if e == 0xFF:
                spell_damage_monster(game, m, 0, 0, 500, 0x200, 5, 3)
            elif r < e:
                continue
            else:
                m.mode, m.spell_left = 0, 40
                m.flags |= 8
                m.dir = (next_direction(m.block, game.mover.party_block) ^ 4) >> 1
            hit = True
    if hit:
        audio.play(95)                                  # (DarkMoonEngine::turnUndeadAutoHit)
    game.monsters.changes += 1


def _start_flying(game, b, t):
    """Launch the spell from the caster's spot in the party's square."""
    from games import T
    import magic
    ci = b.char - 2 if b.char > 3 else b.char
    pos = T.DROP_POS_INDEX[(game.player.facing << 2) + ci]
    magic.launch(game, b.char, T.SPELL_OBJECT[game.active_spell], game.mover.party_block, pos,
                 game.player.facing)


def _start_identify(game, b, target):
    """(our addition) Identify: everything the character carries is known
    (as the Orb of Knowledge's identify, for one character)."""
    if game.items is None:
        return False
    import inventory
    inventory.identify_items_of(game, target)
    game.show(MSG_IDENTIFIED.format(game.party[target].name))


# Spells whose effect is a dice roll on the target, or a touch attack ahead.
_start_cure_light_wounds = _heal(1, 8, 0)
_start_cure_serious_wounds = _heal(2, 8, 1)
_start_cure_critical_wounds = _heal(3, 8, 3)
_start_cause_light_wounds = _cause(1, 8, 0)
_start_cause_serious_wounds = _cause(2, 8, 1)
_start_cause_critical_wounds = _cause(3, 8, 3)


def _callback(kind: str, spell: int):
    """The function for a spell's start or end (the game's SPELL_START /
    SPELL_END name it: _start_<name>, _end_<name>), or None. (trilogy build) A
    name not built yet notes it (step E5, task 4)."""
    from games import T
    name = (T.SPELL_START if kind == "start" else T.SPELL_END).get(spell)
    if name is None:
        return None
    fn = globals().get(f"_{kind}_{name}")
    if fn is None:
        def todo(game, *a, _n=name):
            game.note(f"spell {spell} ({_n}): step E5 task 4")
        return todo
    return fn
