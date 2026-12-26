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

"""(our change) EOB2's Medusa Shield: Reflect, the shield's AC and hands, and
scrolls given back on a cancelled cast. Skips without EOB2_DATA."""
from _env import SRC, DATA, OUT, DATA2, STUBS  # (paths: see _env.py)
import sys

import games

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


if not DATA2:
    print("skipped: EOB2_DATA isn't set")
    print("FAILS:", fails)
    sys.exit(0)

games.select("eob2")
import actions
import assets
import inventory
import rules as R
import spells
import reflect
from game import Game, find_start

SHIELD, SHIELD2, PLAIN, DUST = 74, 383, 31, 127
LEVEL = assets.load_level(DATA2, 11, 0)


def fresh():
    g = Game(assets.load_level(DATA2, 11, 0), find_start(LEVEL, 11), data_dir=DATA2, load_graphics=False)
    g.rng.seed(5)
    for c in g.party:
        if c.present:
            c.hp = c.hp_max = 100
            c.disabled_slots = 0
    for c in g.party:
        c.inventory[0] = c.inventory[1] = 0
    return g


def ac(g, ci, item):
    g.party[ci].inventory[1] = item
    inventory.recalc_armor_class(g, ci)
    return g.party[ci].armor_class


def two_handed(g):
    return next(i for i, it in enumerate(g.items.items) if i and it.type < len(g.items.types)
                and g.items.types[it.type].hands == 2 and 0 < (g.items.types[it.type].extra & 0x7F) < 4)


# --- the shield in a hand
g = fresh()
mage = next(i for i, c in enumerate(g.party) if c.present and not inventory.usable(g, i, PLAIN))
for ci, who in ((0, "fighter"), (mage, "mage")):
    base = ac(g, ci, 0)
    expect(f"{who}: the Medusa Shield's AC (-1 and +2)", ac(g, ci, SHIELD) - base, -3)
    expect(f"{who}: usable in the off hand", inventory.hand_usable(g, ci, 1), True)
g.party[0].inventory[0] = two_handed(g)
g.party[0].inventory[1] = SHIELD
expect("with a two-handed weapon", inventory.hand_usable(g, 0, 1), True)
g.party[0].inventory[1] = PLAIN
expect("an ordinary shield with one: still not", inventory.hand_usable(g, 0, 1), False)

# --- using it
g = fresh()
g.party[1].flags |= 8
g.party[0].inventory[1] = SHIELD
g.party[2].inventory[1] = SHIELD2
actions.use_hand(g, 0, 1)
expect("all who can: 12 s", [c.reflect_ms for i, c in enumerate(g.party) if c.present and i != 1],
       [12000] * (sum(c.present for c in g.party) - 1))
expect("... not the petrified one", g.party[1].reflect_ms, 0)
g.update(11999)
expect("still on just before 12 s", reflect.active(g.party[0]), True)
g.update(1)
expect("gone at 12 s", reflect.active(g.party[0]), False)
g.update(17999)
actions.use_hand(g, 2, 1)
expect("another shield at 29999 ms: not ready", (reflect.active(g.party[0]), g.messages[-1]),
       (False, "The shield is not ready."))
g.update(1)
actions.use_hand(g, 2, 1)
expect("ready at 30 s", reflect.active(g.party[0]), True)
reflect.clear(g)
expect("cleared (rest)", (reflect.active(g.party[0]), reflect.cooldown_left(g)), (False, 0))
g = fresh()
g.party[0].inventory[1] = SHIELD
g.party[0].flags |= 4
actions.use_hand(g, 0, 1)
expect("a paralysed holder spends nothing", reflect.cooldown_left(g), 0)


# --- attacks
def medusa(g):
    return next(m for m in g.monsters.monsters if m.block and m.kind.caps_flags & 0x8000)


def reflecting():
    g = fresh()
    g.party[0].inventory[1] = SHIELD
    actions.use_hand(g, 0, 1)
    return g


def attack(g, status, source, save=False):
    saved = R.saving_throw
    R.saving_throw = lambda *a: save
    try:
        R.status_attack(g, 0, status, "x", 2, 5, R.EVT_PARALYSIS, True, source=source)
    finally:
        R.saving_throw = saved


for save in (False, True):
    g = reflecting()
    m = medusa(g)
    attack(g, R.FLAG_PETRIFIED, m, save)
    expect(f"petrify bounced (save {save}): unharmed, the medusa stone",
           (g.party[0].flags, bool(m.flags & 0x20)), (1, True))
g = reflecting()
m = medusa(g)
attack(g, R.FLAG_PARALYSED, m)
expect("paralysis: the attacker held", (g.party[0].flags, m.mode, m.spell_left), (1, 10, 15))
attack(g, R.FLAG_POISONED, m)
attack(g, R.FLAG_PETRIFIED, None)
expect("poison and no caster: blocked", g.party[0].flags, 1)
g = fresh()
m = medusa(g)
attack(g, R.FLAG_PETRIFIED, m)
expect("no Reflect: petrified as before", (g.party[0].flags, bool(m.flags & 0x20)), (9, False))

# a stone medusa keeps her plate down
g = reflecting()
m = medusa(g)
m.block, m.pos = 13 + 2 * 32, 4
attack(g, R.FLAG_PETRIFIED, m)
for _ in range(200):
    g.update(55)
expect("stone: still on the plate after 11 s", (m.block, g.monsters.count(13 + 2 * 32) > 0), (13 + 2 * 32, True))

# --- spells: they fly back at the caster
import magic
from game import DELTAS, block_of, turn


def caster_ahead(g, dist=2):
    """A monster `dist` squares ahead, facing the party, with nothing else about."""
    p = g.player
    dx, dy = DELTAS[p.facing]
    for k in range(1, dist + 1):
        x, y = p.x + dx * k, p.y + dy * k
        g.level.faces[y][x] = (0, 0, 0, 0)
    g.level.faces[p.y][p.x] = (0, 0, 0, 0)
    m = medusa(g)
    for o in g.monsters.monsters:
        o.block = 0
    m.block, m.pos, m.dir = block_of(p.x + dx * dist, p.y + dy * dist), 4, turn(p.facing, 2)
    m.hp = m.hp_max = 500
    m.flags = 0
    return m


def cast(g, m, spell):
    magic.monster_spell_v2(g, m, spell)
    fo = g.flying[-1]
    for _ in range(100):
        if fo not in g.flying:
            break
        g._step_flights()


def party_hp(g):
    return [c.hp for c in g.party if c.present]


# (MAGIC_OBJECTS: 2 fireball, 3 hold person, 8 / 9 monster fireballs, 10 death, 11 disintegrate, 12 cause critical)
for spell, what in ((2, "fireball"), (8, "monster fireball 1"), (9, "monster fireball 2"), (12, "cause critical")):
    g = reflecting()
    m = caster_ahead(g)
    before = party_hp(g)
    cast(g, m, spell)
    expect(f"{what}: the party unharmed, the caster hurt", (party_hp(g) == before, m.hp < 500), (True, True))
for spell, what in ((10, "death spell"), (11, "disintegrate")):
    g = reflecting()
    m = caster_ahead(g)
    m.kind.immunity_flags, m.kind.damage_modifier_evade = 0, 0
    saved = spells.monster_saves
    spells.monster_saves = lambda *a: False
    before = party_hp(g)
    cast(g, m, spell)
    spells.monster_saves = saved
    expect(f"{what}: the caster slain", (party_hp(g) == before, m.hp <= 0 or not m.block), (True, True))
g = fresh()
m = caster_ahead(g)
before = party_hp(g)
cast(g, m, 9)
expect("no Reflect: the fireball lands", (party_hp(g) != before, m.hp), (True, 500))
g = reflecting()
m = caster_ahead(g)
before = party_hp(g)
here = block_of(g.player.x, g.player.y)
magic.launch(g, -1, 9, m.block, 0, m.dir)          # a trap's: nobody cast it
for _ in range(100):
    g._step_flights()
expect("a trap's spell: blocked", (party_hp(g) == before, m.hp, g.flying), (True, 500, []))

# --- a scroll (the magic dust): cancelling gives it back
g = fresh()
g.party[0].inventory[0] = DUST
g.party[3].flags |= 8
actions.use_hand(g, 0, 0)
spells.choose_target(g, None)
expect("cancelled: still in the hand", g.party[0].inventory[0], DUST)
g.party[0].disabled_slots = 0
actions.use_hand(g, 0, 0)
spells.choose_target(g, 3)
expect("cast: used up, the stone one cured", (g.party[0].inventory[0], g.party[3].flags & 8), (0, 0))
g = fresh()
g.party[0].inventory[0] = DUST
g.party[3].flags |= 8
actions.use_hand(g, 0, 0)
g.party[0].inventory[0] = 0                          # moved while the question is up
spells.choose_target(g, 3)
expect("moved meanwhile: nothing is cast", g.party[3].flags & 8, 8)

# --- what the player sees, saves, gambits, the pad
import gambits
import gamepad
import iteminfo
import saveload
import statusicons

g = reflecting()
expect("icon: reflect while it lasts", statusicons.icons_for(g.party[0], g.items), ["reflect"])
reflect.update(g, reflect.DURATION_MS)
expect("... gone after", statusicons.icons_for(g.party[0], g.items), [])
import os
from _env import SRC as _S
expect("the icon's picture", os.path.exists(os.path.join(_S, "hires/common/ui/status/64/reflect.webp")), True)
expect("the shield says what it does", any("eflect" in l for l in iteminfo.describe(g, 0, SHIELD)), True)
expect("an ordinary shield doesn't", any("eflect" in l for l in iteminfo.describe(g, 0, PLAIN)), False)

# save and load
g = reflecting()
g.update(2000)
data, extras = saveload.build_save(g, "t"), saveload.extras_of(g)
want = [(c.reflect_ms, c.reflect_cd_ms) for c in g.party[:6]]
h = saveload.load_save(DATA2, data, extras)
expect("save and load: both timers", [(c.reflect_ms, c.reflect_cd_ms) for c in h.party[:6]], want)
extras.pop("reflect")
h = saveload.load_save(DATA2, data, extras)
expect("an old save: none", [(c.reflect_ms, c.reflect_cd_ms) for c in h.party[:6]], [(0, 0)] * 6)

# gambits leave stone monsters standing
g = fresh()
m = caster_ahead(g, 1)
g.party[0].inventory[0] = 0
sword = next(i for i, it in enumerate(g.items.items) if i and it.type < len(g.items.types)
             and g.items.types[it.type].extra & 0x7F == actions.KIND_MELEE and inventory.usable(g, 0, i))
g.party[0].inventory[0] = sword
expect("a live medusa: a foe, and attacked", (gambits.foes_ahead(g)[0], gambits._hand_attack(g, 0, 0, 1, False)), (1, True))
m.flags |= 0x20
expect("stone: not a foe, not attacked", (gambits.foes_ahead(g)[0], gambits._hostile_at(g, m.block),
                                        gambits._hand_attack(g, 0, 0, 1, False)), (0, [], False))
live = next(o for o in g.monsters.monsters if o is not m)
live.block, live.pos, live.hp, live.flags, live.mode = m.block, 1, 100, 0, m.mode
m.pos = 4                                       # (the one the blow would land on is the stone one)
expect("stone in the way of the blow: not attacked", gambits._hand_attack(g, 0, 0, 1, False), False)
m.pos, live.pos = 1, 4
expect("the live one first: attacked", gambits._hand_attack(g, 0, 0, 1, False), True)

# the pad: the shield's hand is a face button (top row: x and a are the lower hands, y the fighter's upper)
for button, ci, hand in (("x", 0, 1), ("a", 1, 1), ("y", 0, 0)):
    g = fresh()
    g.party[ci].inventory[hand] = SHIELD
    g.pad_row = 0
    gamepad.apply(g, ("face_tap",) + gamepad.FACE_BUTTONS[button] + (button,))
    expect(f"pad button {button}: the shield raised", reflect.cooldown_left(g), reflect.COOLDOWN_MS)

# drawn (enhanced graphics): the icon, the sweep over the shield's hand
import drawlist
import hud as H
sys.path.insert(0, STUBS + "/fakepg")
import renderer
g = reflecting()
g.party[0].inventory[1] = SHIELD
hud = H.load_hud_graphics(DATA2)
H.layout = dict(H.ORIGINAL_LAYOUT, **renderer.EnhancedRenderer.LAYOUT)
buf = bytearray(64000)
rec = drawlist.begin(buf)
H.draw_party(buf, hud, g.party, g.items, None, None, lambda i: (True, True))
drawlist.end()
H.layout = dict(H.ORIGINAL_LAYOUT)
expect("a sweep on the shield's hand",
       [(o[1], o[2], o[5]) for o in rec.ops if o[0] == "cooldown"],
       [(H.BOX_X[0] + H.SLOT_DX, H.BOX_Y[0] + H.SLOT_DY[1], 1.0)])
expect("the icon on the portraits", sum(o[0] == "image" and "reflect" in str(o[1]) for o in rec.ops), 4)


# --- the real puzzle: Azure Tower level 4 (LEVEL13): four plates, medusae (caps 0x8010), a door at (16,13)
PLATES = ((9, 16), (13, 16), (11, 14), (11, 18))


def puzzle(stoned: bool):
    g = Game(assets.load_level(DATA2, 13, 0), find_start(assets.load_level(DATA2, 13, 0), 13), data_dir=DATA2,
             load_graphics=False)
    g.rng.seed(3)
    medusae = [m for m in g.monsters.monsters if m.block and m.kind.caps_flags & 0x8000][:4]
    for o in g.monsters.monsters:
        if o not in medusae:
            o.block = 0
    for m, (x, y) in zip(medusae, PLATES):
        g.mover.place(m, x + 32 * y)
        if stoned:
            for c in g.party:
                c.hp = c.hp_max = 100
                c.reflect_ms = reflect.DURATION_MS
                c.flags &= ~0x0E
            R.status_attack(g, 0, R.FLAG_POISONED, "poisoned", 0, 1, 1, True, source=m)
            R.status_attack(g, 0, R.FLAG_PETRIFIED, "PETRIFIED", 2, 0, 0, True, source=m)
    return g, medusae


g, four = puzzle(True)
expect("four medusae petrified by their own attack", [bool(m.flags & 0x20) for m in four], [True] * 4)
for _ in range(600):
    g.update(55)
expect("... still on the plates", [m.block for m in four], [x + 32 * y for x, y in PLATES])
expect("... every plate pressed, the door open", ([g.level.faces[y][x][0] for x, y in PLATES], g.level.passable(16, 13, 0)),
       ([36] * 4, True))
g = fresh()

# --- two found in review
g = fresh()
g.party[0].inventory[0] = DUST
g.party[3].flags |= 8
actions.use_hand(g, 0, 0)
g.party[0].disabled_slots = 0
actions.use_hand(g, 0, 0)                               # clicked again while "which character?" is up
spells.choose_target(g, None)
expect("one cancel ends it: no second question left", (g.book is not None and g.book.casting or 0, g.party[0].inventory[0]), (0, DUST))
g = reflecting()
save, R.saving_throw = R.saving_throw, lambda *a: False
R.status_attack(g, 0, R.FLAG_POISONED, "poisoned", 0, 1, 1, True, source=reflect.OWN)
R.saving_throw = save
expect("poison you drink yourself isn't reflected", g.party[0].flags & 2, 2)

print("FAILS:", fails)
sys.exit(1 if fails else 0)
