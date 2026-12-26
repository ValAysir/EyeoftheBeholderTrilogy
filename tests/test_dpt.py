"""(our addition) Damage per turn on the stats page (actions.damage_per_turn):
each hand that can attack, added; bare fists only with nothing in either
hand; N/A when no hand can attack; a bow counts its next arrow."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys
sys.path.insert(0, SRC)
import actions as A
from combat import str_damage_bonus
from game import Game, Player
from assets import load_level

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


g = Game(load_level(DATA, 1), Player(10, 15, 0), data_dir=DATA)
items = g.items
fighter, mage, cleric = g.party[0], g.party[2], g.party[3]
sword = fighter.inventory[0]
lo, hi = A._dice_range(items.types[items.items[sword].type].dmg_small)
b = str_damage_bonus(fighter) + items.items[sword].value
expect("a sword: its dice + strength", A.damage_per_turn(g, 0), (max(0, lo + b), max(0, hi + b)))
fighter.inventory[1] = items.duplicate(sword)
expect("two swords: both added", A.damage_per_turn(g, 0), (2 * max(0, lo + b), 2 * max(0, hi + b)))
fighter.inventory[0] = fighter.inventory[1] = 0
expect("nothing in either hand: two fists", A.damage_per_turn(g, 0),
       (2 * max(0, 1 + str_damage_bonus(fighter)), 2 * max(0, 2 + str_damage_bonus(fighter))))
book, symbol = mage.inventory[1], cleric.inventory[1]
expect("the mage: the dagger (thrown, no strength), not the book", A.hand_damage(g, 2, 1), None)
mage.inventory[0], mage.inventory[1] = book, items.duplicate(symbol)
expect("a book and a holy symbol: N/A", A.damage_per_turn(g, 2), None)


def first(test):
    return next(i for i in range(1, len(items.items)) if items.items[i].block != 0xFFFF
                and items.items[i].type and test(items.items[i]))


bow = first(lambda it: it.type in A.LAUNCHER_AMMO and A.LAUNCHER_AMMO[it.type] == A.TYPE_ARROW)
arrow = first(lambda it: it.type == A.TYPE_ARROW)
fighter.inventory[0], fighter.inventory[1] = items.duplicate(bow), 0
fighter.inventory[A.SLOT_QUIVER] = 0
expect("a bow, no arrows: N/A", A.damage_per_turn(g, 0), None)
fighter.inventory[1] = items.duplicate(arrow)
blo, bhi = A._dice_range(items.types[items.items[bow].type].dmg_small)
v = items.items[fighter.inventory[1]].value + items.items[fighter.inventory[0]].value
expect("a bow and an arrow in hand: the bow's dice (no strength)", A.damage_per_turn(g, 0),
       (max(0, blo + v), max(0, bhi + v)))

# The missile itself: the bow's dice, not the arrow's 1d1 (combat.LAUNCHER_DICE).
import combat
from monsters import Monster
m = g.monsters.monsters[0] if g.monsters and g.monsters.monsters else None
if m is not None:
    arrow_item, bow_item = fighter.inventory[1], fighter.inventory[0]
    rolls = {g.combat.monster_damage(m, 0, arrow_item, False, 0x910, bow_item) for _ in range(300)}
    expect("fired from the bow: 1-6", (min(rolls) >= max(0, blo + v), max(rolls) > 1), (True, True))
    combat.LAUNCHER_DICE = False
    rolls = {g.combat.monster_damage(m, 0, arrow_item, False, 0x910, bow_item) for _ in range(100)}
    combat.LAUNCHER_DICE = True
    expect("... the original's: the arrow's 1", max(rolls) <= 1 + items.items[arrow_item].value, True)
else:
    expect("a monster to test on", False, True)
sys.exit(1 if fails else 0)
