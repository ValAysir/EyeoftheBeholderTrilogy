"""(our addition) The combat log: a blocked step just thumps; the party's
melee hits and misses, missiles, spells' damage and kills (with each
member's share of the experience) are logged, with the monsters named."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys
sys.path.insert(0, SRC)
import actions as A
import combat as C
from game import DELTAS, Game, Player, block_of
from assets import load_level
from monsters import MODE_HUNT

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


X, Y, F = 10, 15, 0
g = Game(load_level(DATA, 1), Player(X, Y, F), data_dir=DATA)
for m in g.monsters.monsters[1:]:
    m.block = 0
kobold = g.monsters.monsters[0]
kobold.type, kobold.shape = 0, 0
kobold.block, kobold.mode, kobold.hp, kobold.hp_max = block_of(X + DELTAS[F][0], Y + DELTAS[F][1]), MODE_HUNT, 40, 40
expect("monster names from their pictures", C.monster_name(g, kobold), "Kobold")

g.messages.clear()
g.player.facing = 2
g._step(2) if not g.can_move(X, Y, 2) else None
blocked = next(d for d in range(4) if not g.can_move(X, Y, d))
g.messages.clear()
g._step(blocked)
expect("a blocked step: no message", g.messages, [])
g.player.facing = F

hits = C.Combat.character_hits
fighter = g.party[0]
C.Combat.character_hits = lambda self, ci, m, item, melee: False
g.messages.clear()
A.use_weapon(g, 0, 0, fighter.inventory[0])
expect("a miss", g.messages[-1:], [f"{fighter.name} attacks. Misses."])
C.Combat.character_hits = lambda self, ci, m, item, melee: True
fighter.disabled_slots = 0
g.messages.clear()
A.use_weapon(g, 0, 0, fighter.inventory[0])
hp_lost = 40 - kobold.hp
expect("a hit", g.messages[-1:], [f"{fighter.name} hits the Kobold for {hp_lost} hp."])

kobold.hp = 1
fighter.disabled_slots = 0
g.messages.clear()
A.use_weapon(g, 0, 0, fighter.inventory[0])
for _ in range(20):
    g.update(55)
share = C.rules._div(kobold.kind.experience, 4)
expect("the kill: who, what, each one's share", [m for m in g.messages if "kills" in m],
       [f"{fighter.name} kills the Kobold. {share} xp"])
C.Combat.character_hits = hits

g.messages.clear()
k2 = g.monsters.monsters[1]
k2.type, k2.shape, k2.hp, k2.hp_max, k2.mode = 1, 1, 30, 30, MODE_HUNT
k2.block = block_of(X + DELTAS[F][0], Y + DELTAS[F][1])
g.combat.last_caster = 2
g.combat.damage_monster(k2, 6, True)
expect("a spell's damage", g.messages[-1:], ["Hits the Giant Leech for 6 hp."])

# Monsters' blows: hit / miss / stoneskin.
m3 = g.monsters.monsters[2]
m3.type, m3.shape, m3.hp, m3.hp_max, m3.mode = 0, 0, 30, 30, MODE_HUNT
m3.block, m3.dir, m3.pos = block_of(X + DELTAS[F][0], Y + DELTAS[F][1]), 2, 0
mh = C.Combat.monster_hits
C.Combat.monster_hits = lambda self, m, ci: True
g.messages.clear()
g.combat.resolve_attack(m3)
expect("a monster's hit", [m.split(" for ")[0] for m in g.messages if m.startswith("The Kobold hits")][:1] != [], True)
C.Combat.monster_hits = lambda self, m, ci: False
g.messages.clear()
g.combat.resolve_attack(m3)
expect("a monster's miss", [m for m in g.messages if m.startswith("The Kobold misses")][:1] != [], True)
C.Combat.monster_hits = mh

# Why a blow did nothing: a monster that resists ordinary weapons, one that evades magic.
C.Combat.character_hits = lambda self, ci, m, item, melee: True
caps = m3.kind.caps_flags
m3.kind.caps_flags = caps | 4
roll = C.Combat.roll
C.Combat.roll = lambda self, n, p, inc=0: n + inc               # (lowest rolls: 1 halved to 0)
fighter.disabled_slots = 0
g.messages.clear()
for m in g.monsters.monsters:
    if m is not m3 and m.block == m3.block:
        m.block = 0
A.use_weapon(g, 0, 0, fighter.inventory[0])
expect("resists ordinary weapons: says so", any("resists ordinary weapons" in m for m in g.messages), True)
C.Combat.roll = roll
m3.kind.caps_flags = caps
C.Combat.character_hits = hits

import spells as S
ev = m3.kind.damage_modifier_evade
m3.kind.damage_modifier_evade = 101
g.messages.clear()
S.spell_damage_monster(g, m3, 1, 4, 0, 1, 5, 0)
expect("a spell evaded", g.messages[-1:], ["The Kobold evades the magic."])
m3.kind.damage_modifier_evade = ev
ms = S.monster_saves
S.monster_saves = lambda game, m, t: True
g.messages.clear()
S.spell_damage_monster(g, m3, 1, 4, 0, 0, 4, 3)
expect("a spell resisted", g.messages[-1:], ["The Kobold resists the spell."])
S.monster_saves = ms

# Preferences: the combat log off - nothing logged.
C.COMBAT_LOG = False
g.messages.clear()
g.combat.damage_monster(m3, 1, False, 0, "should not show")
expect("combat log off: quiet", g.messages, [])
C.COMBAT_LOG = True
import camp
expect("Preferences has the switch", camp.S_COMBAT_LOG.format("ON"), "Combat log is ON")
import audio
saved = []
audio.save_settings = lambda **kw: saved.append(kw)
g.monsters.monsters.clear()
g.open_camp()


def press(label):
    for _ in range(3):
        g.update(55)
    b = next(b for b in g.camp.view.buttons if b.label.startswith(label))
    g.camp_event("click", (b.rect[0] + 3, b.rect[1] + 3))
    for _ in range(3):
        g.update(55)


press("Preferences")
press("Combat log is ON")
expect("Preferences: switched off, and kept", (C.COMBAT_LOG, saved[-1:]), (False, [{"combat_log": False}]))
expect("... the button says so", any(b.label == "Combat log is OFF" for b in g.camp.view.buttons), True)
C.COMBAT_LOG = True
sys.exit(1 if fails else 0)
