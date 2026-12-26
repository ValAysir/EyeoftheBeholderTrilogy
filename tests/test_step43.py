"""(our additions - step 43)
An autosave on arriving at another level; the journal's Log page; Rest
Until Healed; the looked-at item described in the message lines (scrolls
name their spell); the controller's rumble; the whole party's gambit
switch; the controller's button symbols on the hands; experience for picked locks and
forced doors."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import pathlib
import shutil
import sys
sys.path.insert(0, SRC)
import camp
import gambits
import game as game_mod
import gamepad
import iteminfo
import menus
import rules
import saveload
from game import Game, Player
from assets import load_level

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


g = Game(load_level(DATA, 1), Player(10, 15, 0), data_dir=DATA)
g.rng.seed(1)
items = g.items


def first_of_type(t):
    return next(i for i in range(1, len(items.items)) if items.items[i].type == t)


# --- the autosave -------------------------------------------------------------------------
saveload.SAVE_DIR = pathlib.Path(OUT) / "saves_step43"
shutil.rmtree(saveload.SAVE_DIR, ignore_errors=True)
expect("no autosave yet", saveload.has_auto_save(), False)
expect("not due at the start", g.autosave_due, False)
g.jump_level(2)
expect("another level: an autosave is due", (g.level_number, g.autosave_due), (2, True))
expect("auto_save writes it", (saveload.auto_save(g), saveload.has_auto_save()), (True, True))
expect("... in its own file", saveload.slot_file(saveload.AUTO_SLOT).name, "AUTO.SAV")
expect("... the six slots untouched", saveload.slot_names(), [None] * 6)
expect("... and it's the latest (Continue)", saveload.latest_slot()[0], saveload.AUTO_SLOT)
loaded = saveload.load_slot(DATA, saveload.AUTO_SLOT)
expect("... loads: level 2", loaded.level_number, 2)
view = menus.SlotView("Load", [None] * 6, quick=False, auto=True)
expect("the load menu: an Autosave button", view.buttons(), [0, 1, 2, 3, 4, 5, menus.AUTO_BUTTON, 6])
both = menus.SlotView("Load", [None] * 6, quick=True, auto=True)
qx, _, qw, _ = both.slot_rect(menus.QUICK_BUTTON)
ax, _, aw, _ = both.slot_rect(menus.AUTO_BUTTON)
cx = both.slot_rect(6)[0]
expect("with a quick save: side by side, before Cancel", qx + qw <= ax and ax + aw <= cx, True)
g.jump_level(1)
g.autosave_due = False

# --- the log ------------------------------------------------------------------------------
for i in range(150):
    g.show(f"Line {i}.")
expect("the messages kept", len(g.messages), game_mod.MESSAGES_KEPT)
jv = camp.JournalView(g)
jv.show_tab(camp.TAB_LOG)
lines = jv.lines()
expect("the Log page: every message", (len(lines), lines[-1][0]), (game_mod.MESSAGES_KEPT, "Line 149."))
expect("... opened at its end", jv.top, len(lines) - jv.rows())
jv.scroll(-5)
expect("... scrolls back", jv.top, len(lines) - jv.rows() - 5)
expect("three tabs", [t.label for t in jv.tabs], ["Quests", "Side Quests", "Log"])

# --- Rest Until Healed --------------------------------------------------------------------
labels = [b.label for b in camp._camp_buttons()]
expect("the camp menu: after Rest Party", labels[:2], ["Rest Party", camp.S_REST_HEALED])
g.monsters.monsters.clear()
hurt = g.party[0]
hurt.hp = hurt.hp_max - 3
g.open_camp()
c = g.camp
at = next(i for i, b in enumerate(c.view.buttons) if b.value == "rest_healed")
bx, by, bw, bh = c.view.buttons[at].rect
g.camp_event("click", (bx + 3, by + 3))
asked = []
for _ in range(200000):
    if g.camp is None or isinstance(g.camp.view, camp.MenuView):
        break
    if isinstance(g.camp.view, camp.TextBoxView):      # (a question, or "fully rested")
        asked.append(g.camp.view.message)
        g.camp_event("key", key="enter")
    else:
        g.camp.tick(50)
expect("rested until healed", hurt.hp, hurt.hp_max)
expect("... without being asked about healers or going on", [a for a in asked if "heal" in a.lower()], [])
while g.camp is not None:
    g.camp_event("key", key="esc")

# --- Rest Party: for spells only (and no "needs rest" after it) ------------------------------
def rest_with(value):
    """Rest from the camp menu's button `value`; the questions and boxes on the way."""
    c = g.camp
    at = next(i for i, b in enumerate(c.view.buttons) if b.value == value)
    bx, by, bw, bh = c.view.buttons[at].rect
    g.camp_event("click", (bx + 3, by + 3))
    seen = []
    for _ in range(200000):
        if g.camp is None or isinstance(g.camp.view, camp.MenuView):
            break
        if isinstance(g.camp.view, camp.TextBoxView):
            seen.append(g.camp.view.message)
            g.camp_event("key", key="enter")
        else:
            g.camp.tick(50)
    return seen


mage2 = g.party[2]
slot = 0
known = next(i + 1 for i in range(25) if mage2.mage_spells_known & (1 << i))
mage2.mage_spells[slot] = -known                              # a spell to learn
hurt.hp = max(1, hurt.hp_max - 8)
g.open_camp()
g.camp.need_rest = True                                       # (as memorising sets it)
seen = rest_with(1)
expect("Rest Party: the spell learnt", mage2.mage_spells[slot] > 0, True)
expect("... no healers question", [m for m in seen if "heal" in m.lower()], [])
expect("... ends with the spells back", seen[-1:], [camp.S_SPELLS_BACK])
expect("... the injured not healed up", hurt.hp < hurt.hp_max, True)
expect("... and no 'needs rest' any more", g.camp.need_rest, False)
seen = rest_with(1)
expect("Rest Party with nothing to learn: says so", seen, [camp.S_NO_SPELLS])
g.camp_event("key", key="esc")
expect("leaving the camp: no warning", g.camp is None, True)
hurt.hp = hurt.hp_max

# --- item descriptions --------------------------------------------------------------------
fighter, mage = g.party[0], g.party[2]
halberd = items.duplicate(first_of_type(10))
scroll = next(i for i in range(1, len(items.items)) if items.items[i].type == 34 and items.items[i].value == 13)
info = iteminfo.describe(g, 0, halberd)
expect("a halberd: its name and who it's for", info[0], "Halberd. For fighters and thieves.")
expect("... its dice", info[1], "Damage 1d10 (large: 2d6), two-handed.")
expect("... and the damage a turn with it", info[2].startswith("Damage per turn in hand: "), True)
expect("... the hands as they were", fighter.inventory[0] != halberd, True)
expect("the mage can't use it", iteminfo.describe(g, 2, halberd)[-1], f"{mage.name} can't use it.")
expect("a scroll names its spell", items.name(scroll), "Mage Scroll of Fireball")
expect("every line fits the message window", all(
    len(line) <= 45 for i in range(1, len(items.items)) if items.items[i].type >= 0
    for line in iteminfo.describe(g, 0, i)), True)
secret = items.duplicate(first_of_type(1))
items.items[secret].value, items.items[secret].flags = 3, items.items[secret].flags & ~0x40
known = items.duplicate(secret)
items.items[known].flags |= 0x40
expect("unidentified magic isn't given away", iteminfo._dpt_with(g, 0, secret) != iteminfo._dpt_with(g, 0, known), True)
expect("... and the item is as it was", items.items[secret].value, 3)

fighter.inventory[2] = halberd
expect("nothing looked at: just the messages", g.shown_messages() is g.messages, True)
g.open_inventory(0)
import hud as H
g.hover((H.INV_SLOT_X[2] + 4, H.INV_SLOT_Y[2] + 4))
expect("the mouse over a slot: its item described", g.shown_messages()[-3:],
       ["\x06" + chr(iteminfo.INFO_COLOUR) + line for line in info])
g.hover((5, 5))
expect("... away from it: the messages again", g.shown_messages() is g.messages, True)
g.pad_row, g.pad_slot = 0, 2
expect("the controller's slot", g.looked_item(), halberd)
g.pad_row = None
g.hand = scroll
expect("the held item", g.looked_item(), scroll)
g.hand = 0

# --- the controller's buttons on the hands -------------------------------------------------
g.close_inventory()
expect("no symbols without the controller", gamepad.hand_buttons(g), {})
g.pad_row, g.pad_cursor = 0, True
expect("the row's hands: Y/X the first character's, B/A the second's", gamepad.hand_buttons(g),
       {(0, 0): "y", (0, 1): "x", (1, 0): "b", (1, 1): "a"})
g.pad_row = 1
expect("the next row", sorted(gamepad.hand_buttons(g)), [(2, 0), (2, 1), (3, 0), (3, 1)])
g.open_inventory(0)
expect("not while the inventory is open", gamepad.hand_buttons(g), {})
g.close_inventory()
Game.pref_buttons = "off"
expect("switched off in Preferences", gamepad.hand_buttons(g), {})
Game.pref_buttons = "playstation"
buf = bytearray(320 * 200)
H.draw_hand_buttons(buf, Game.pref_buttons, gamepad.hand_buttons(g))
sx, sy = H.BOX_X[0] + H.SLOT_DX + H.BUTTON_AT[0], H.BOX_Y[1] + H.SLOT_DY[0] + H.BUTTON_AT[1]
expect("drawn in the hand's corner (the triangle's tip)", buf[(sy + 1) * 320 + sx + 3], 4)
expect("nothing drawn elsewhere", sum(1 for v in buf if v), sum(sum(H.button_pixels("playstation", b)[1][i] and
       H.button_pixels("playstation", b)[0][i] != 0 for i in range(49)) for b in "abxy"))
expect("eight pictures, all different", len({H.button_pixels(s_, b) for s_ in ("xbox", "playstation") for b in "abxy"}), 8)
Game.pref_buttons = "xbox"
g.pad_row = 0
g.open_inventory(0)

# --- the whole party's gambit switch ------------------------------------------------------
sheet = gambits.Sheet()
c0 = g.party[0]
expect("on to start with", gambits.party_on(g.party), True)
sheet.cursor = sheet.all_field(c0)
sheet.toggle_all(g.party)
expect("ALL OFF: everyone's off", [x.gambits_on for x in g.party if x.flags & 1], [False] * 4)
c0.gambits_on = True
expect("one back on: the party counts as on", gambits.party_on(g.party), True)
sheet.toggle_all(g.party)
expect("... so the switch turns all off again", any(x.gambits_on for x in g.party if x.flags & 1), False)
sheet.toggle_all(g.party)
expect("ALL ON", all(x.gambits_on for x in g.party if x.flags & 1), True)
sheet.cursor = 0
sheet.move(c0, 1000)
expect("the cursor's last stop: the party's switch", sheet.cursor, sheet.all_field(c0))
expect("where it's drawn", H.gambit_field_rect(sheet, sheet.cursor, c0), H.GAMBIT_ALL)
expect("a click on it", H.gambit_hit(sheet, c0, H.GAMBIT_ALL[0] + 2, H.GAMBIT_ALL[1] + 2), ("all",))

# --- rumble -------------------------------------------------------------------------------
g.rumble = None
rules.inflict_damage(g, 1, 1)
expect("a blow: a short shake", g.rumble, game_mod.RUMBLE_HIT)
g.party[1].hp = 1
rules.inflict_damage(g, 1, 5)
expect("a character falls: a strong one", g.rumble, game_mod.RUMBLE_DOWN)
g.party[1].hp = g.party[1].hp_max
Game.pref_rumble, g.rumble = False, None
rules.inflict_damage(g, 1, 1)
expect("switched off in Preferences", g.rumble, None)
Game.pref_rumble = True

# --- experience for locks and doors -------------------------------------------------------
before = [list(x.experience) for x in g.party[:4]]
g.show("The lock has been picked!")
gained = [sum(x.experience) - sum(b) for x, b in zip(g.party[:4], before)]
expect("a picked lock: experience for everyone", all(v > 0 for v in gained), True)
expect("... and the log says how much", g.messages[-1], game_mod.MSG_AWARD.format(game_mod.XP_PICK_LOCK // 4))

print("FAILS:", fails)
sys.exit(1 if fails else 0)
