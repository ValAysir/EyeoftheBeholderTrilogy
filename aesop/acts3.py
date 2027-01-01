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
aesop.acts3 - (EOB3 step E3-8d) what a gambit does, done by EOB3's own commands: the messages
the scripts send when a player clicks (traced; see tests/test_eob3_acts.py).

- A hand: PC "use/attack request" [inventory slot 16/20, 0] (the kernel's right-click on the
  hand sends it), then kernel "refresh players".
- A potion: its "use" [drinker] - it is used up through the drinker's own "drop item", so only
  a potion the drinker carries (EOB3 leaves one in another's pack where it was).
- A spell: the hand with the book / holy symbol used (PC "use/attack request": the spell panel,
  magic "activate"), the panel turned to the spell's level (the character's sp_lvl), its cursor put
  on the spell (magic statics 68 the page of six, 71 the line; the level's castings, a line
  each, at 7 + 6 * page + line: the spell's number in its list), then
  magic "spell selected" - EOB3's own: the memorised spell used up (Turn Undead never is),
  "cast spell", the caster's "magic recovery" - and magic "deactivate". None of it is shown. A
  spell that asks "on which character?" (camp "select character" [4]: the box picked, or < 0) is
  given the gambit's answer without asking.
- Eating: EOB3 eats only from its inventory screen (kernel "food icon clicked" with the ration
  on the pointer), so the clicks a player makes: the portrait (the inventory), the ration's
  slot, the plate, the header (closed) - a few frames, queued on the host.
- Facing: EOB3's own turn keys (Home left, PgUp right).
"""
from __future__ import annotations

import contextlib

from aesop import party3

HAND_SLOT = (16, 20)
MAGE, CLERIC = 0, 1
TURN_UNDEAD = 115
# the magic panel's statics
M_USER, M_ACTIVE, M_TYPE, M_PAGE, M_LINE, M_LISTS, M_LINES = 1, 0, 67, 68, 71, 7, 6
SP_LVL = 77                        # the PC's: the panel's level tab (1-9), a byte for mage and for cleric
TABS = (9, 7)                      # (a cleric's spells end at the seventh)
PORTRAITS = [(185 + 72 * c, 11 + 52 * r, 215 + 72 * c, 42 + 52 * r) for r in range(3) for c in range(2)]
PLATE = (236, 38, 265, 51)
HEADER = (181, 3, 316, 34)
TURN_KEYS = {1: ["page up"], 2: ["page up", "page up"], 3: ["home"]}
EAT_GAP = 4                        # frames between the eating clicks

_MSG: dict = {}


def msg(rt, name: str) -> int:
    key = (id(rt.res), name)
    if key not in _MSG:
        _MSG[key] = next(k for k, v in rt.res.message_names.items() if v == name)
    return _MSG[key]


def _centre(r):
    return ((r[0] + r[2]) // 2, (r[1] + r[3]) // 2)


def _refresh(rt) -> None:
    rt.objects.send(0, msg(rt, "refresh players"), [])


def _me(rt, pc: party3.PC3) -> party3.PC3 | None:
    return next((c for c in party3.party(rt) if c.obj == pc.obj), None)


# --- hands ---------------------------------------------------------------------------------

def hand_ready(rt, pc: party3.PC3, hand: int) -> bool:
    me = _me(rt, pc)
    return me is not None and not me.busy_hands[hand]


@contextlib.contextmanager
def unseen(host):
    """(our fix) A gambit's act isn't shown half done: the picture on the window stays until it's over
    (EOB3 redraws as it goes: the spell panel opened and shut again). Frames a script waits through
    itself are shown as usual (Host.present)."""
    host.unseen_since = host.frames
    try:
        yield
    finally:
        host.unseen_since = None
        host.runtime.screen.dirty = True


def attack(host, pc: party3.PC3, hand: int) -> bool:
    """Use / attack with a hand, as its right-click. False: empty or recovering."""
    rt = host.runtime
    me = _me(rt, pc)
    if me is None or not me.hands[hand] or me.busy_hands[hand]:
        return False
    with unseen(host):
        rt.objects.send(me.obj, msg(rt, "use/attack request"), [HAND_SLOT[hand], 0])
        _refresh(rt)
    return True


# --- potions -------------------------------------------------------------------------------

def drink(host, pc: party3.PC3, item: int) -> bool:
    """The character drinks a potion they carry. True: EOB3 used it up."""
    rt = host.runtime
    me = _me(rt, pc)
    if me is None or item not in me.carried:
        return False
    with unseen(host):
        rt.objects.send(item, msg(rt, "use"), [me.obj])
        _refresh(rt)
    after = _me(rt, pc)
    return after is not None and item not in after.carried


# --- spells --------------------------------------------------------------------------------

def spell_type(spell: int) -> int:
    return CLERIC if spell >= 100 else MAGE


def spell_index(spell: int) -> int:
    """The spell's number in its list (what the magic panel and "cast spell" take)."""
    return spell - (110 if spell >= 100 else 10)


def casting_hand(rt, pc: party3.PC3, cleric: bool) -> int | None:
    """The hand holding a spellbook (mage) or a holy symbol (cleric)."""
    for h, item in enumerate(pc.hands):
        kind = party3.item_kind(rt, item)
        if (cleric and "holy symbol" in kind) or (not cleric and kind == "spellbook"):
            return h
    return None


def magic_object(rt) -> int | None:
    ob = rt.objects
    return next((i for i in range(len(ob.list)) if ob.class_of(i) == "magic"), None)


def panel_user(rt) -> tuple:
    """Whose spell panel is open: (the character's object, MAGE or CLERIC); (None, 0): it's shut."""
    mg = magic_object(rt)
    if mg is None:
        return None, 0
    M, mb = rt.objects.statics(mg), rt.objects.cls("magic").base
    if not M[mb + M_ACTIVE]:
        return None, 0
    return int.from_bytes(M[mb + M_USER:mb + M_USER + 2], "little"), M[mb + M_TYPE]


def resting(rt, pc: party3.PC3, kind: int) -> bool:
    """Is the character still resting from their last mage's / cleric's spell?"""
    return bool(rt.objects.statics(pc.obj)[rt.objects.cls("PC").base + party3.M_STAT + kind])


def cast(host, pc: party3.PC3, spell: int, target_box: int | None = None) -> bool:
    """Cast a memorised spell through EOB3's spell panel, which isn't shown. True: EOB3 cast it."""
    with unseen(host):
        return _cast(host, pc, spell, target_box)


def install(host) -> None:
    """Watch the running program for EOB3's "on which character?" (each program start has its own objects)."""
    rt = host.runtime
    ob = rt.objects
    if getattr(host, "_acts_on", None) is ob or not ob.has_class("camp"):
        return
    host._acts_on = ob

    def which(index, args, proceed):
        box = host.gambit_target
        return box if box is not None and args and args[0] == FOR_SPELL else proceed()
    ob.wrap(msg(rt, "select character"), which)


def _cast(host, pc: party3.PC3, spell: int, target_box: int | None) -> bool:
    rt = host.runtime
    ob = rt.objects
    me = _me(rt, pc)
    kind = spell_type(spell)
    if me is None:
        return False
    if spell != TURN_UNDEAD and party3.memorised(rt, me, spell) <= 0:
        return False
    hand = casting_hand(rt, me, kind == CLERIC)
    mg = magic_object(rt)
    if hand is None or mg is None or me.busy_hands[hand] or resting(rt, me, kind):
        return False                              # (our fix: resting, every spell of a list was tried in vain)
    before = party3.memorised(rt, me, spell)
    ob.send(me.obj, msg(rt, "use/attack request"), [HAND_SLOT[hand], 0])
    M = ob.statics(mg)
    mb = ob.cls("magic").base
    if not M[mb + M_ACTIVE] or M[mb + M_TYPE] != kind:
        _refresh(rt)
        return False                              # (EOB3 opened no panel: recovering, say)
    want = spell_index(spell)
    P, tab_at = ob.statics(me.obj), ob.cls("PC").base + SP_LVL + kind
    was_tab, P[tab_at] = P[tab_at], want // 10 + 1   # (our fix: the spell's level, not the tab last looked at)
    ob.send(mg, msg(rt, "update"), [])               # (the panel's list made for it)
    at = next(((page, line) for page in range(9) for line in range(M_LINES)
               if M[mb + M_LISTS + 6 * page + line] == want), None)
    if at is None:
        P[tab_at] = was_tab
        ob.send(mg, msg(rt, "deactivate"), [])
        _refresh(rt)
        return False
    M[mb + M_PAGE], M[mb + M_LINE] = at              # (the panel's cursor, as a click puts it)
    host.gambit_target = me.box if target_box is None else target_box    # (the answer to "on which character?")
    try:
        ob.send(mg, msg(rt, "spell selected"), [])
    finally:
        host.gambit_target = None
    P[tab_at] = was_tab
    if M[mb + M_ACTIVE]:
        ob.send(mg, msg(rt, "deactivate"), [])
    _refresh(rt)
    me = _me(rt, pc)
    return spell == TURN_UNDEAD or (me is not None and party3.memorised(rt, me, spell) < before)


FOR_SPELL = 4                      # "select character": for a spell just cast (2: for items dropped)
CAMP_SELECTING = 5                 # camp's "selecting": choosing a character for a spell


CAMP_PICKED = 195                  # (word) -1 while it waits, else the box picked (-2: Esc)
CAMP_SPELL_MENU = 159              # (word) the memorise / pray page's menu object


def _camp(rt):
    """(the camp object's statics, the class's own block in them) or None."""
    ob = rt.objects
    camp = next((i for i in range(len(ob.list)) if ob.class_of(i) == "camp"), None)
    return None if camp is None else (ob.statics(camp), ob.cls("camp").base)


def camp_selecting(rt) -> bool:
    """EOB3 waits for a character to be picked (the flag alone stays on for the page after)."""
    got = _camp(rt)
    return got is not None and bool(got[0][got[1] + CAMP_SELECTING]) \
        and party3._w(got[0], got[1] + CAMP_PICKED) == -1


def spell_page(rt) -> bool:
    """Is the camp's memorise / pray page up?"""
    got = _camp(rt)
    if got is None or not got[0][got[1] + CAMP_SELECTING] or party3._w(got[0], got[1] + CAMP_PICKED) < 0:
        return False
    menu = party3._w(got[0], got[1] + CAMP_SPELL_MENU)
    return menu > 0 and rt.objects.class_of(menu) == "menu"


def camp_menu(rt) -> bool:
    """The camp's own menu up and listening (its letters' handler registered), nothing over it."""
    got = _camp(rt)
    if got is None or not got[0][got[1]] or got[0][got[1] + CAMP_SELECTING]:
        return False
    ob = rt.objects
    want = msg(rt, "camp accelerators")
    return sum(1 for i in range(len(ob.list)) if ob.class_of(i) == "menu") == 1 \
        and any(r.client >= 0 and r.message == want for r in rt.events.nr)


CAMP_TITLE = 161                   # (word) the save's name being typed: its "input" object


def naming_save(rt) -> str | None:
    """The save's name as typed so far while EOB3 asks for it, else None."""
    got = _camp(rt)
    if got is None:
        return None
    box = party3._w(got[0], got[1] + CAMP_TITLE)
    if box <= 0 or rt.objects.class_of(box) != "input":
        return None
    return bytes(rt.objects.statics(box)[:30]).split(b"\0", 1)[0].decode("latin-1").rstrip("_ ")


# --- eating, facing --------------------------------------------------------------------------

def eat(host, pc: party3.PC3, item: int) -> bool:
    """The hungry character eats a ration they carry: EOB3's inventory clicks, queued."""
    rt = host.runtime
    me = _me(rt, pc)
    if me is None or item not in me.carried:
        return False
    import eob3_pad
    S = rt.objects.statics(me.obj)
    base = rt.objects.cls("PC").base
    inv = [int.from_bytes(S[base + party3.INVENTORY + 2 * k:base + party3.INVENTORY + 2 * k + 2],
                          "little", signed=True) for k in range(party3.INVENTORY_SLOTS)]
    rects = eob3_pad.PACK + eob3_pad.BODY
    slot = inv.index(item)
    clicks = [PORTRAITS[me.box], rects[slot], PLATE, HEADER]
    obj = me.obj

    def dungeon(h):
        return h._inventory() is None

    def open_on_him(h):
        inv = h._inventory()
        return inv is not None and inv[1] == obj     # (else the rest is dropped: nothing lands blind)
    host.queue_inputs([(EAT_GAP * k, [("click", *_centre(r), "left")], dungeon if k == 0 else open_on_him)
                       for k, r in enumerate(clicks)])
    return True


def face(host, turns: int) -> None:
    """Turn the party `turns` quarters right (3: once left)."""
    for k in TURN_KEYS.get(turns % 4, []):
        host._pad_do([("key", k)])
