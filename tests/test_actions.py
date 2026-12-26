from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys; sys.path.insert(0, SRC)
import actions, rules
from game import Game, Player, block_of
from assets import load_level
from hud import strip_codes
D = DATA

def tick(g, ms):
    for _ in range(ms // 55): g.update(55)

def find(g, typ, value=None):
    for i, it in enumerate(g.items.items):
        if i and it.block != -1 and it.type == typ and (value is None or it.value == value):
            return g.items.duplicate(i)

g = Game(load_level(D, 1), Player(10, 15, 0), data_dir=D); g.rng.seed(1)
print("party:", [(c.name, [g.item_name(x) if x else '-' for x in c.inventory[:2]], c.inventory[22:25]) for c in g.party[:4]])

# 1. melee into empty air: MISS, then hand rests, then ready again
actions.use_hand(g, 0, 0)
c = g.party[0]
print("melee:", c.slot_status[:2], bin(c.disabled_slots), strip_codes(g.messages[-1]) if g.messages else '')
tick(g, 18*55+60); print(" after 18 ticks:", c.slot_status[:2], bin(c.disabled_slots))
tick(g, 36*55+60); print(" after 54 ticks:", c.slot_status[:2], bin(c.disabled_slots))
# 2. back row can't reach
actions.use_hand(g, 3, 0); print("back row (mace):", g.party[3].slot_status[:2])
tick(g, 20*55); print(" after 20 ticks:", g.party[3].slot_status[:2], bin(g.party[3].disabled_slots))

# 3. throwing a dagger, reload from belt
dag = find(g, 5, 0); c1 = g.party[1]
c1.inventory[0] = dag; c1.inventory[24] = find(g, 15, 0)
actions.use_hand(g, 1, 0)
print("throw: flying", [(g.item_name(f.item), f.attacker) for f in g.flying], "hand now", g.item_name(c1.inventory[0]), "belt", c1.inventory[24])
tick(g, 3000)

# 4. bow with arrows in quiver / no ammo; sling with rocks
bow = find(g, 7, 0); c.inventory[0] = bow; c.disabled_slots = 0; c.slot_status = [0]*5
actions.use_hand(g, 0, 0); print("bow, no arrows:", c.slot_status[:2])
tick(g, 1200); c.disabled_slots = 0; c.slot_status = [0]*5
for _ in range(3):
    c.inventory[16] = g.items.ring_insert(c.inventory[16], find(g, 16), -2, 0)
from inventory import quiver_count
print(" quiver", quiver_count(g, 0))
actions.use_hand(g, 0, 0)
print(" fired:", [(g.item_name(f.item), f.weapon == bow) for f in g.flying], "quiver", quiver_count(g, 0), c.slot_status[:2])

# 5. potions
for v in range(1, 9):
    ch = g.party[3]; ch.hp = 5; ch.food = 10
    ch.inventory[1] = find(g, 39, v)
    actions.use_hand(g, 3, 1)
    print(f"potion {v}:", strip_codes(g.messages[-1]), "hp", ch.hp, "str", ch.strength, "food", ch.food,
          "flags", ch.flags, hex(ch.effect_flags), "hand", ch.inventory[1])
ch = g.party[3]; ch.flags |= 2; rules.set_char_timer(g, 3, rules.POISON_TICKS, rules.EVT_POISON)
hp = ch.hp; tick(g, 546*55+100); print("poison tick:", hp, "->", ch.hp, strip_codes(g.messages[-1]))

# 6. invisible character attacks -> becomes visible
c0 = g.party[0]; c0.effect_flags |= 0x40; c0.inventory[0] = 0; c0.disabled_slots = 0; c0.slot_status=[0]*5
actions.use_hand(g, 0, 0); print("invisible attack:", strip_codes(g.messages[-1]), hex(c0.effect_flags))

# 7. misuse messages, parchment, wand
c0 = g.party[1]; c0.disabled_slots = 0; c0.slot_status=[0]*5
for typ, v in ((22, 0), (38, 1), (36, 47), (48, 0), (29, 0)):
    c0.inventory[1] = find(g, typ, v); g.parchment = None
    actions.use_hand(g, 1, 1)
    print(f"type {typ}:", strip_codes(g.messages[-1]), "| parchment:", (g.parchment or '')[:50])

# 8. swapping places
names = [c.name for c in g.party[:4]]
actions.name_clicked(g, 0); actions.name_clicked(g, 2)
print("swap:", names, "->", [c.name for c in g.party[:4]])
