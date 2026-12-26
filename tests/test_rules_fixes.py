"""(our fixes to the original's rules - step 42)
1. Fear (and turned undead) wears off, as in Eye of the Beholder 2.
2. Any weapon's magic adds to hit (EOB1: only item types 1-3).
3. Multi-class characters keep the hit points left over by sharing a level's
   roll among the classes (EOB1 lost them).
4. Elves get +1 to hit with swords and with arrows from a bow.
5. A thrown bow or sling does 1 point, like other things that aren't missiles.
And: the stats page redraws when strength (or anything on it) changes."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys
sys.path.insert(0, SRC)
import rules
from game import Game, Player
from assets import load_level

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


g = Game(load_level(DATA, 1), Player(10, 15, 0), data_dir=DATA)
items, combat = g.items, g.combat


def first_of_type(t):
    return next(i for i in range(1, len(items.items)) if items.items[i].type == t)


# --- 1. fear wears off ---------------------------------------------------------------------
m = g.monsters.monsters[0]
m.flags |= 8
m.spell_left = 3
dest = (m.block + 2) & 0x3FF
for _ in range(3):
    g.mover.walk(m, dest)
expect("afraid for 3 steps, then not", (m.flags & 8, m.spell_left), (0, 0))
m.flags |= 8
m.spell_left = 5
g.mover.walk(m, dest)
expect("still afraid with steps left", (bool(m.flags & 8), m.spell_left), (True, 4))
m.flags &= ~8

# --- 2. a magic mace hits better -----------------------------------------------------------
mace = items.duplicate(first_of_type(11))
items.items[mace].value = 3


class Fixed:
    """Rolls that always come up `v`."""
    def __init__(self, v):
        self.v = v

    def roll(self, times, pips, inc=0):
        return self.v


def hits_at(ci, item, melee, roll, weapon=0):
    old = combat.roll
    combat.roll = Fixed(roll).roll
    try:
        return combat.character_hits(ci, m, item, melee, weapon)
    finally:
        combat.roll = old


fighter = g.party[0]
fighter.race_sex = 0                     # a human male: no elf bonus here
items.items[mace].value = 0
plain = [r for r in range(1, 21) if hits_at(0, mace, True, r)]
items.items[mace].value = 3
magic = [r for r in range(1, 21) if hits_at(0, mace, True, r)]
print("   (mace: hits from", min(plain), "plain,", min(magic), "at +3)")
expect("a +3 mace hits on a roll 3 lower", min(plain) - min(magic), min(3, min(plain) - 1))

# --- 3. multi-class hit points -------------------------------------------------------------
fm = next(k for k in range(len(rules.NUM_CLASSES)) if rules.NUM_CLASSES[k] == 2)
c = g.party[1]
c.cls, c.hp_carry, c.constitution, c.levels = fm, 0, 10, [1, 1, 0]
got = [rules.level_hit_points(c, 0, 5) for _ in range(4)]
expect("a 2-class character, 5 a level: 2, 3, 2, 3 (nothing lost)", got, [2, 3, 2, 3])
expect("nothing left over after an even total", c.hp_carry, 0)
single = next(k for k in range(len(rules.NUM_CLASSES)) if rules.NUM_CLASSES[k] == 1)
c.cls = single
expect("one class: all 5", rules.level_hit_points(c, 0, 5), 5)

# (and the carry is saved)
import saveload
c.cls, c.hp_carry = fm, 1
ex = saveload.extras_of(g)
expect("hp_carry in the save extras", ex["hp_carry"][1], 1)

# --- 4. elves and swords / bows ------------------------------------------------------------
sword = items.duplicate(first_of_type(1))
items.items[sword].value = 0
bow = items.duplicate(first_of_type(7))
arrow = items.duplicate(first_of_type(16))
items.items[arrow].value = 0
items.items[mace].value = 0


def lowest(item, melee, weapon=0):
    r = [x for x in range(1, 21) if hits_at(0, item, melee, x, weapon)]
    return min(r) if r else 21


human_sword, human_mace, human_arrow = lowest(sword, True), lowest(mace, True), lowest(arrow, False, bow)
fighter.race_sex = 2                     # an elf (race 1) male
expect("an elf with a sword: 1 better", human_sword - lowest(sword, True), 1 if human_sword > 2 else 0)
expect("an elf with a mace: no better", lowest(mace, True), human_mace)
expect("an elf's arrow from a bow: 1 better", human_arrow - lowest(arrow, False, bow), 1 if human_arrow > 2 else 0)
expect("an elf's thrown arrow (no bow): no better", lowest(arrow, False), human_arrow)
fighter.race_sex = 0

# --- 5. a thrown bow does 1 ----------------------------------------------------------------
expect("a thrown bow: not a missile", rules.damage_check_item_type(g, 7), False)
expect("a thrown sling: not a missile", rules.damage_check_item_type(g, 14), False)
expect("a thrown dagger: a missile", rules.damage_check_item_type(g, 5), True)
expect("an arrow: a missile", rules.damage_check_item_type(g, 16), True)

# --- the stats page key --------------------------------------------------------------------
from renderer import ClassicRenderer
g.inventory_char, g.inventory_page = 0, 2
k1 = ClassicRenderer._stats_key(g, 0)
fighter.strength_ext = 50 if fighter.strength_ext != 50 else 60
k2 = ClassicRenderer._stats_key(g, 0)
expect("the stats key changes with exceptional strength", k1 != k2, True)
g.inventory_page = 1
expect("no stats key on the inventory page", ClassicRenderer._stats_key(g, 0), None)

print("FAILS:", fails)
sys.exit(1 if fails else 0)
