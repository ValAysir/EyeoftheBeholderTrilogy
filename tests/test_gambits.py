"""Gambits (our addition): how many each class gets, the conditions (foes
ahead, own and allies' health and status), the actions (hand attacks,
spells from memory, a healing potion from anyone's pack), the rest after
acting, nothing while the game's held, saving, the inventory's third page
with the mouse and the pad, and the page drawn."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import os
import sys
sys.path.insert(0, SRC)
import gambits as G
import gamepad
import hud as H
import rules
import spells
from game import Game, Player, DELTAS, block_of, turn
from assets import load_level
from monsters import MODE_HUNT, MODE_FRIENDLY
from party import Character

D = DATA
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


# --- How many ---------------------------------------------------------------------------
def char(cls, levels):
    return Character(flags=1, cls=cls, levels=list(levels))


expect("fighter 1/2/3/4", [G.slots(char(0, (l, 0, 0))) for l in (1, 2, 3, 4)], [1, 1, 2, 2])
expect("thief 5", G.slots(char(5, (5, 0, 0))), 3)
expect("mage 1/5", [G.slots(char(3, (l, 0, 0))) for l in (1, 5)], [1, 5])
expect("cleric 3", G.slots(char(4, (3, 0, 0))), 3)
expect("fighter/mage 3/2: one a level (the highest)", G.slots(char(8, (3, 2, 0))), 3)
expect("fighter/thief 4/5: every two", G.slots(char(7, (4, 5, 0))), 3)
expect("at most twelve", G.slots(char(3, (20, 0, 0))), 12)

# --- The action list: only the character's own class's spells -------------------------------
import spells as S


def spell_lists(cls):
    keys = [k for k, _ in G.Sheet.options("action", char(cls, (9, 9, 9)))[1:]]
    nums = [int(k[6:]) for k in keys if k.startswith("spell:")]
    others = [k for k in keys if not k.startswith("spell:")]
    return (others, any(S.list_number(n)[0] == 0 for n in nums), any(S.list_number(n)[0] == 1 for n in nums))  # (53: Identify, a mage spell)


basic = ["hand0", "hand1", "best", "potion", "curepotion", "eat", "face"]
turns = basic + ["turn"]                              # (clerics and paladins: turn undead)
expect("fighter: no spells", spell_lists(0), (basic, False, False))
expect("thief, ranger: no spells", (spell_lists(5), spell_lists(1)), ((basic, False, False),) * 2)
magic = ["offense_up", "offense_down", "protect_up", "protect_down"]   # (Step 82: casters' magic by level)
expect("mage: mage spells only", spell_lists(3), (basic + magic, True, False))
expect("cleric: cleric spells only, turning", spell_lists(4), (turns + magic, False, True))
expect("paladin: cleric spells, turning", spell_lists(2), (turns + magic, False, True))
expect("fighter/mage: mage", spell_lists(8), (basic + magic, True, False))
expect("cleric/mage: both", spell_lists(14), (turns + magic, True, True))
expect("first cleric choice (after none, the basics, turning and the magic by level)",
       G.Sheet.options("action", char(4, (1, 0, 0)))[1 + len(basic) + 1 + len(magic)], ("spell:26", "Bless"))

# --- A corridor with room to see three squares ahead -------------------------------------------
lv = load_level(D, 1)


def corridor():
    for y in range(32):
        for x in range(32):
            for f in range(4):
                dx, dy = DELTAS[f]
                ok = lv.is_open_block(x, y)
                cx, cy = x, y
                for _ in range(3):
                    cx, cy = cx + dx, cy + dy
                    ok = ok and lv.in_bounds(cx, cy) and lv.passable(cx, cy, turn(f, 2)) and lv.is_open_block(cx, cy)
                if ok:
                    return x, y, f
    raise AssertionError("no corridor")


X, Y, F = corridor()
DX, DY = DELTAS[F]


def fresh():
    g = Game(load_level(D, 1), Player(X, Y, F), data_dir=D)
    for m in g.monsters.monsters:
        m.block = 0
    for c in g.party:
        c.gambits, c.gambit_rest = [], 0
    return g


def put_monsters(g, dist, n, mode=MODE_HUNT):
    proto = [m for m in g.monsters.monsters][:n]
    for i, m in enumerate(proto):
        m.block, m.mode, m.hp, m.hp_max, m.pos = block_of(X + DX * dist, Y + DY * dist), mode, 20, 20, i
    return proto


def act(g, ms=55):
    g.messages.clear()
    G.update(g, ms)


# --- The newer conditions and actions ----------------------------------------------------
import actions as A
import rules as R
from inventory import TYPE_RATIONS


def item_of(g, test):
    """A copy of the first item in the table passing test(item)."""
    for i in range(1, len(g.items.items)):
        it = g.items.items[i]
        if it.block != 0xFFFF and it.type and test(i, it):
            return g.items.duplicate(i)
    raise AssertionError("no such item")


# Undead ahead; turning them (the original's table: level 6 turns zombies, level 8 destroys them).
g = fresh()
(zombie,) = put_monsters(g, 1, 1)
expect("not undead: no", G.condition_target(g, 0, "undead"), None)
zombie.type = 2
expect("an undead ahead: undead enemy", G.condition_target(g, 0, "undead"), "foe")
cleric = g.party[3]
cleric.levels = [6, 0, 0]
cleric.gambits = [["undead", "turn"]]
act(g)
expect("level 6 cleric: turned (afraid), not destroyed", (zombie.hp > 0, zombie.flags & 0x18), (True, 0x18))
expect("... the message", g.messages[-1:], [G.MSG_TURN_UNDEAD.format(cleric.name)])
g = fresh()
(zombie,) = put_monsters(g, 1, 1)
zombie.type = 2
g.party[3].levels = [8, 0, 0]
G.try_action(g, 3, "turn", "foe")
expect("level 8: destroyed", zombie.hp <= 0, True)
g = fresh()
(wight,) = put_monsters(g, 1, 1)
wight.type = 8
cleric = g.party[3]
cleric.levels = [1, 0, 0]
expect("a level 1 cleric can try", G.try_action(g, 3, "turn", "foe", do=False), True)
G.try_action(g, 3, "turn", "foe")
expect("... once per monster", (wight.flags & 0x10 != 0, G.try_action(g, 3, "turn", "foe", do=False)), (True, False))
expect("no holy symbol: can't turn", G.try_action(g, 0, "turn", "foe", do=False), False)
expect("a paladin turns at level - 2", (G.turning_level(char(2, (3, 0, 0))), G.turning_level(char(2, (2, 0, 0)))),
       (1, 0))

# Beside / behind: face it; nothing else acts there.
g = fresh()
lx, ly = X + DELTAS[turn(F, -1)][0], Y + DELTAS[turn(F, -1)][1]
m = g.monsters.monsters[0]
m.block, m.mode, m.hp, m.hp_max = block_of(lx, ly), MODE_HUNT, 20, 20
expect("a foe on the left: beside", G.condition_target(g, 0, "flank"), "flank:-1")
expect("... a sword can't reach it", G.try_action(g, 0, "hand0", "flank:-1", do=False), False)
g.party[0].gambits = [["flank", "face"]]
act(g)
expect("face the enemy: turned left", (g.player.facing, G.condition_target(g, 0, "single")), (turn(F, -1), "foe"))
put_monsters(g, 1, 1)
g.player.facing = F
expect("one ahead too: not beside", G.condition_target(g, 0, "flank"), None)

# Self: HP < 10%, poisoned.
g = fresh()
c0 = g.party[0]
c0.hp = max(1, c0.hp_max // 20)
expect("HP < 10%", (G.condition_target(g, 0, "hp10"), G.condition_target(g, 1, "ally10")), (0, 0))
expect("not poisoned", G.condition_target(g, 0, "selfpoison"), None)
c0.flags |= R.FLAG_POISONED
expect("self poisoned", G.condition_target(g, 0, "selfpoison"), 0)
cure = item_of(g, lambda i, it: A.kind_of(g, i) == A.KIND_POTION)
g.items.items[cure].value = G.POTION_CURE_POISON
g.party[2].inventory[10] = cure
g.party[1].gambits = [["poisoned", "curepotion"]]
act(g)
expect("cure poison potion (the mage's) for the fighter",
       (c0.flags & R.FLAG_POISONED, g.party[2].inventory[10]), (0, 0))

# The dead: raise dead (memorised, holy symbol held), not on the living.
g = fresh()
g.party[1].hp = -10
expect("ally dead", G.condition_target(g, 3, "dead"), 1)
cleric = g.party[3]
cleric.levels = [9, 0, 0]
cleric.cleric_spells[40] = G.SPELL_RAISE_DEAD - S.CLERIC_OFFSET
expect("raise dead: on the dead", G.try_action(g, 3, f"spell:{G.SPELL_RAISE_DEAD}", 1, do=False), True)
expect("... not the living", G.try_action(g, 3, f"spell:{G.SPELL_RAISE_DEAD}", 0, do=False), False)
expect("a healing potion: not on the dead", G.try_action(g, 3, "potion", 1, do=False), False)

# Hunger: a ration from anyone's pack.
g = fresh()
for c in g.party[:4]:
    c.food = 90
g.party[2].food = 10
expect("anyone hungry: the hungriest", G.condition_target(g, 0, "hungry"), 2)
from inventory import TYPE_IRON_RATIONS
for c in g.party:
    c.inventory = [0 if it and g.items.items[it].type in (TYPE_RATIONS, TYPE_IRON_RATIONS) else it for it in c.inventory]
ration = item_of(g, lambda i, it: it.type == TYPE_RATIONS and it.value != -1)
g.party[1].inventory[12] = ration
g.party[0].gambits = [["hungry", "eat"]]
act(g)
expect("eat: fed from the thief's pack", (g.party[2].food > 10, g.party[1].inventory[12]), (True, 0))
expect("no more rations: can't", G.try_action(g, 0, "eat", 2, do=False), False)

# Buffs: only in a fight, only while the effect isn't on.
g = fresh()
expect("no foe: no buff", G.condition_target(g, 3, "nobless"), None)
put_monsters(g, 2, 1)
expect("a foe ahead, not blessed", G.condition_target(g, 3, "nobless"), 3)
g.party_effects |= 0x400
expect("... blessed: no", G.condition_target(g, 3, "nobless"), None)
g.party[2].effect_flags |= 0x1
expect("no Armor: the mage has it", (G.condition_target(g, 2, "noarmor"), G.condition_target(g, 0, "noarmor")),
       (None, 0))
expect("not hasted", G.condition_target(g, 0, "nohaste"), 0)

# Best attack: the hand that can.
g = fresh()
put_monsters(g, 1, 1)
f0 = g.party[0]
f0.inventory[1] = f0.inventory[0]
f0.inventory[0] = 0
f0.gambits = [["any", "best"]]
act(g)
expect("best attack: the right hand (the left empty)", f0.disabled_slots & 3, 2)

g = fresh()
names = [c.name for c in g.party[:4]]
fighter = g.party[0]
print("  party", names, "hands", [[g.items.name(i) if i else "-" for i in c.inventory[:2]] for c in g.party[:4]])
fighter.gambits = [["single", "hand0"]]
act(g)
expect("no foe: nothing done", fighter.disabled_slots & 1, 0)
put_monsters(g, 1, 1)
act(g)
expect("single foe ahead: the fighter swings", (fighter.disabled_slots & 1, fighter.gambit_rest), (1, G.GAMBIT_REST_MS))
fighter.disabled_slots = 0
fighter.timers = [0] * 10
act(g, 300)
expect("... then rests", fighter.disabled_slots & 1, 0)

g = fresh()
put_monsters(g, 1, 2)
g.party[0].gambits = [["single", "hand0"], ["multiple", "hand0"]]
expect("two ahead: not single", G.condition_target(g, 0, "single"), None)
expect("... multiple", G.condition_target(g, 0, "multiple"), "foe")
expect("... any enemy", G.condition_target(g, 0, "any"), "foe")
act(g)
expect("multiple: swings", g.party[0].disabled_slots & 1, 1)

# Priority: the higher of two gambits that both could act wins.
g = fresh()
put_monsters(g, 1, 1)
mage = g.party[2]
mage.levels = [3, 0, 0]
mage.mage_spells[:3] = [4, 0, 0]                      # magic missile
mage.inventory[0] = g.items.duplicate(4)              # (a dagger to throw)
mage.gambits = [["single", "spell:4"], ["single", "hand0"]]
act(g)
expect("top gambit first: the spell, not the dagger", (mage.mage_spells[0], mage.disabled_slots & 1), (0, 0))
g = fresh()
(lone,) = put_monsters(g, 1, 1)
lone.pos = min(G.shot_lane(g, 2))                      # (on the mage's side: a dagger reaches it)
mage = g.party[2]
mage.levels = [3, 0, 0]
mage.mage_spells[:3] = [4, 0, 0]
mage.inventory[0] = g.items.duplicate(4)
mage.gambits = [["single", "hand0"], ["single", "spell:4"]]
act(g)
expect("swapped round: the dagger, not the spell", (mage.mage_spells[0], mage.disabled_slots & 1), (4, 1))
mage.gambit_rest = 0
act(g)
expect("the top one can't act (hand resting): the next one does", mage.mage_spells[0], 0)

g = fresh()
put_monsters(g, 1, 1, mode=MODE_FRIENDLY)
expect("a friendly monster: no foe", G.condition_target(g, 0, "single"), None)
expect("... nor any enemy", G.condition_target(g, 0, "any"), None)

# (Step 81) A lone monster on the other side of the square: a thrown dagger would fly past it
g = fresh()
(lone,) = put_monsters(g, 1, 1)
lone.pos = next(p for p in range(4) if p not in G.shot_lane(g, 2))
g.party[2].inventory[0] = g.items.duplicate(4)
expect("a foe off the mage's side: the dagger stays in hand", G._hand_attack(g, 2, 0, 1, False), False)
lone.pos = min(G.shot_lane(g, 2))
expect("... on its side: thrown", G._hand_attack(g, 2, 0, 1, False), True)

# Distant: melee can't reach; a thrown dagger can.
g = fresh()
(far,) = put_monsters(g, 2, 1)
far.pos = min(G.shot_lane(g, 0))                       # (on the fighter's side: a dagger reaches it)
expect("two squares on: distant", (G.condition_target(g, 0, "distant"), G.condition_target(g, 0, "single")),
       ("foe", None))
expect("... any enemy too", G.condition_target(g, 0, "any"), "foe")
g1 = fresh()
put_monsters(g1, 1, 1)
expect("one ahead: any enemy", G.condition_target(g1, 0, "any"), "foe")
g1.party[0].gambits = [["any", "hand0"]]
act(g1)
expect("any enemy ahead: swings", g1.party[0].disabled_slots & 1, 1)
expect("nothing about: no enemy", G.condition_target(fresh(), 0, "any"), None)
expect("listed first", G.CONDITIONS[0], ("any", "Any enemy"))
g.party[0].gambits = [["distant", "hand0"]]
act(g)
expect("distant, sword: nothing", g.party[0].disabled_slots & 1, 0)
dagger = g.items.duplicate(4)
g.party[0].inventory[1] = dagger
g.party[0].gambits = [["distant", "hand0"], ["distant", "hand1"]]
act(g)
expect("distant, dagger in the other hand: thrown", (g.party[0].inventory[1] != dagger, g.party[0].disabled_slots & 2),
       (True, 2))

# Back row: no melee.
g = fresh()
put_monsters(g, 1, 1)
g.party[2].inventory[0] = g.items.duplicate(g.party[0].inventory[0])
g.party[2].gambits = [["single", "hand0"]]
act(g)
expect("back row, sword: nothing", g.party[2].disabled_slots & 1, 0)

# A wall in between: not distant.
g = fresh()
put_monsters(g, 3, 1)
expect("three on: distant", G.condition_target(g, 0, "distant"), "foe")

# Health: a potion from someone else's pack, to the ally who needs it.
g = fresh()
hurt, giver, carrier = g.party[1], g.party[3], g.party[2]
hurt.hp = hurt.hp_max * 4 // 10
potion = g.items.duplicate(48)
carrier.inventory[10] = potion
giver.gambits = [["ally80", "hand0"], ["ally50", "potion"]]
before = hurt.hp
act(g)
expect("ally under 50%: the potion drunk", (hurt.hp > before, carrier.inventory[10]), (True, 0))
act(g)
expect("no more potions: nothing", giver.gambit_rest, G.GAMBIT_REST_MS - 55)

# Own health, spells from memory: the cleric's Cure Light Wounds on himself.
g = fresh()
cleric = next(i for i, c in enumerate(g.party[:4]) if c.name == "CLERIC")
c = g.party[cleric]
print("  cleric hands", [g.items.name(i) if i else "-" for i in c.inventory[:2]], c.cleric_spells[:6])
c.cleric_spells[:6] = [2, 0, 0, 0, 0, 0]
c.hp = c.hp_max // 4
c.gambits = [["hp30", "spell:27"]]
before = c.hp
act(g)
expect("HP < 30%: cures himself", (c.hp > before, c.cleric_spells[0] <= 0, bool(c.disabled_slots & spells.BOOK_SLOT_DISABLED)),
       (True, True, True))
act(g, 2000)
expect("spell used up: nothing more", c.gambit_rest, 0)

# The same on an ally, and an ally's poison (Slow Poison isn't memorised: skipped, next gambit).
g = fresh()
c = g.party[cleric]
c.cleric_spells[:6] = [2, 0, 0, 0, 0, 0]
g.party[0].hp = 3
c.gambits = [["poisoned", "spell:34"], ["ally30", "spell:27"]]
g.party[0].flags |= rules.FLAG_POISONED
act(g)
expect("poisoned ally, spell not known: the next gambit", g.party[0].hp > 3, True)

# Without the holy symbol: no casting.
g = fresh()
c = g.party[cleric]
c.cleric_spells[:6] = [2, 0, 0, 0, 0, 0]
c.inventory[0] = c.inventory[1] = 0
c.hp = 1
c.gambits = [["hp30", "spell:27"]]
act(g)
expect("no symbol: no spell", c.cleric_spells[0], 2)

# Switched off; paralysed; while the camp is open.
g = fresh()
put_monsters(g, 1, 1)
g.party[0].gambits = [["single", "hand0"]]
g.party[0].gambits_on = False
act(g)
expect("switched off", g.party[0].disabled_slots & 1, 0)
g.party[0].gambits_on = True
g.party[0].flags |= rules.FLAG_PARALYSED
act(g)
expect("paralysed", g.party[0].disabled_slots & 1, 0)
g.party[0].flags &= ~rules.FLAG_PARALYSED
g.open_camp()
g.update(55)
expect("camp open: nothing", g.party[0].disabled_slots & 1, 0)

# Saved and loaded.
import saveload, shutil, pathlib
g = fresh()
g.party[0].gambits = [["single", "hand0"]]
g.party[3].gambits = [["ally50", "spell:27"], ["poisoned", "potion"]]
g.party[3].gambits_on = False
saveload.SAVE_DIR = pathlib.Path(OUT) / "saves_gambits"
shutil.rmtree(saveload.SAVE_DIR, ignore_errors=True)
saveload.save_slot(g, 0, "gambits")
g2 = saveload.load_slot(D, 0)
expect("saved and loaded", [(c.gambits, c.gambits_on) for c in g2.party[:4]],
       [(c.gambits, c.gambits_on) for c in g.party[:4]])

# --- The page --------------------------------------------------------------------------------
g = fresh()
g.monsters.monsters.clear() if False else None
g.open_inventory(3)
g.toggle_inventory_page(); g.toggle_inventory_page()
expect("page corner: items, stats, gambits", g.inventory_page, 3)
c = g.party[3]
sheet = g.gambit_sheet
r = H.gambit_field_rect(sheet, 1)
g.click_screen((r[0] + 3, r[1] + 2))
expect("click a condition: its list", sheet.picking, (0, "cond"))
line = [k for k, _ in sheet.options("cond")].index("hp50")
g.click_screen((185, H.GAMBIT_PICK_Y + (line - sheet.pick_top) * H.GAMBIT_PICK_DY + 2))
expect("click a line: chosen", G.gambits_of(c)[0][0], "hp50")
r = H.gambit_field_rect(sheet, 2)
g.click_screen((r[0] + 3, r[1] + 2))
expect("click the action: the action list", sheet.picking, (0, "action"))
g.click_screen((H.GAMBIT_ARROWS[1][0] + 1, H.GAMBIT_ARROWS[1][1] + 1))
expect("the arrow scrolls the list", sheet.pick_top, G.PICK_ROWS)
g.click_screen((H.GAMBIT_BACK[0] + 3, H.GAMBIT_BACK[1] + 3))
expect("BACK: unchanged", (sheet.picking, G.gambits_of(c)[0][1]), (None, ""))
g.click_screen((H.GAMBIT_TOGGLE[0] + 3, H.GAMBIT_TOGGLE[1] + 3))
expect("ON/OFF", c.gambits_on, False)
g.click_screen((H.GAMBIT_TOGGLE[0] + 3, H.GAMBIT_TOGGLE[1] + 3))

# The pad: L1/R1 pages, D-pad, a face button, Back.
g.inventory_page = 1
gamepad.apply(g, ("strafe_right",)); gamepad.apply(g, ("strafe_right",))
expect("R1 twice: gambits", g.inventory_page, 3)
gamepad.apply(g, ("strafe_right",))
expect("R1 again: items", g.inventory_page, 1)
gamepad.apply(g, ("strafe_left",))
expect("L1: gambits", g.inventory_page, 3)
sheet.cursor = 1
gamepad.apply(g, ("dpad", "down"))
gamepad.apply(g, ("face_tap", 0, 0, "y"))
expect("down, A: the action list", sheet.picking, (0, "action"))
for _ in range(4):
    gamepad.apply(g, ("dpad", "down"))
gamepad.apply(g, ("face_tap", 1, 1, "a"))
expect("down four, A: Healing potion", G.gambits_of(c)[0][1], "potion")
gamepad.apply(g, ("face_tap", 1, 1, "a"))
gamepad.apply(g, ("escape",))
expect("Back closes the list, not the inventory", (sheet.picking, g.inventory_char, g.camp), (None, 3, None))
gamepad.apply(g, ("r2",))
expect("R2: next character, still gambits", (g.inventory_char, g.inventory_page), (0, 3))

# Drawn (a mage at level 8: more than a page), and a list open.
from PIL import Image
gg = Game(load_level(D, 1), Player(X, Y, F), data_dir=D, load_graphics=True)
hud = H.load_hud_graphics(D)
mage = gg.party[2]
mage.levels = [8, 0, 0]
mage.gambits = [["single", "spell:4"], ["distant", "spell:13"], ["hp30", "potion"], ["ally50", "spell:27"],
                ["poisoned", "spell:42"], ["multiple", "spell:11"], ["paralysed", "spell:39"], ["", ""]]
mage.gambits_on = True
shots = []
s = G.Sheet(cursor=4)
for setup in (None, "scroll", "pick"):
    if setup == "scroll":
        s.scroll(mage, 6)
    elif setup == "pick":
        s.top = 0
        s.activate(mage, 2)
    buf = bytearray(gg.gfx.playfield)
    H.draw_gambits_page(buf, hud, mage, s)
    im = Image.frombytes("P", (320, 200), bytes(buf))
    im.putpalette([v for rgb in gg.gfx.palette for v in rgb])
    shots.append(im.convert("RGB").crop((176, 0, 320, 168)))
sheet_img = Image.new("RGB", (144 * 3 + 8, 168))
for i, im in enumerate(shots):
    sheet_img.paste(im, (i * 148, 0))
os.makedirs(os.path.join(OUT, "gambits"), exist_ok=True)
sheet_img.resize((sheet_img.width * 3, 168 * 3), Image.NEAREST).save(os.path.join(OUT, "gambits", "page.png"))
sys.exit(1 if fails else 0)
