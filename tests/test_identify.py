"""(our addition) Identify: a 1st level mage spell every mage knows. Cast on
one character, everything they carry is identified (the Orb of Knowledge's
identify, for one character)."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import pathlib
import shutil
import sys
sys.path.insert(0, SRC)
import camp
import gambits
import gamepad
import inventory
import saveload
import spells
from game import Game, Player
from assets import load_level
from items import FLAG_IDENTIFIED

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


expect("in the mage list", (spells.MAGE_LIST[26], spells.MAGE_LEVELS[25]), ("Identify", 1))
expect("as a spell: 53, named", (spells.SPELLS[53].name, spells.spell_number(0, 26), spells.list_number(53)),
       ("identify", 53, (0, 26)))
expect("mage 26 isn't the cleric's Bless", spells.spell_number(0, 26) != spells.spell_number(1, 1), True)
expect("asks on whom", bool(spells.SPELLS[53].flags & 0x20), True)

g = Game(load_level(DATA, 1), Player(10, 15, 0), data_dir=DATA)
g.monsters.monsters.clear()
mage, fighter = g.party[2], g.party[0]
expect("not in the original's spellbook bits", mage.mage_spells_known & spells.IDENTIFY_KNOWN, 0)

# --- memorising it ------------------------------------------------------------------------
g.open_camp()
labels = [b.label for b in g.camp.view.buttons]
while g.camp.view.highlight != labels.index("Memorize Spells"):
    gamepad.apply(g, ("dpad", "down"))
gamepad.apply(g, ("face_tap", 1, 1, "a"))
v = g.camp.view
print("   ", v.info, mage.mage_spells[:10], mage.levels)
names = [line.split("  ")[0].strip() for line in v.lines]
print("   1st level list:", names)
expect("on the 1st level page", any(n.startswith("Identify") for n in names), True)
for _ in range(names.index(next(n for n in names if n.startswith("Identify")))):
    gamepad.apply(g, ("dpad", "down"))
gamepad.apply(g, ("face_tap", 1, 1, "a"))
while g.camp is not None:
    g.camp_event("key", key="esc")
expect("chosen (to learn on resting)", -26 in mage.mage_spells, True)
for i, s in enumerate(mage.mage_spells):
    if s == -26:
        mage.mage_spells[i] = 26                    # (learnt - as a rest does)

# --- saving -------------------------------------------------------------------------------
saveload.SAVE_DIR = pathlib.Path(OUT) / "saves_identify"
shutil.rmtree(saveload.SAVE_DIR, ignore_errors=True)
rec = saveload._char_record(mage)
expect("the original's record: no 26 in the mage list", 26 in rec[57:87] or 230 in rec[57:87], False)
saveload.save_slot(g, 0, "identify")
back = saveload.load_slot(DATA, 0)
expect("saved and loaded: memorised", 26 in back.party[2].mage_spells, True)

# --- casting ------------------------------------------------------------------------------
sword = g.items.duplicate(next(i for i in range(1, len(g.items.items)) if g.items.items[i].type == 1))
g.items.items[sword].value, g.items.items[sword].flags = 2, g.items.items[sword].flags & ~FLAG_IDENTIFIED
fighter.inventory[5] = sword
mage_sword = g.items.duplicate(sword)
mage.inventory[6] = mage_sword
before = g.items.name(sword)
spells.open_book(g, 2, 0)
b = g.book
where = mage.mage_spells.index(26)
b.level, b.offset = 0, 0
spells.click_line(g, where % 10)
expect("cast: asks on whom", b.casting, 53)
spells.choose_target(g, 0)
expect("the fighter's sword identified", bool(g.items.items[sword].flags & FLAG_IDENTIFIED), True)
expect("... its name says so", g.items.name(sword) != before, True)
expect("the mage's own: not", bool(g.items.items[mage_sword].flags & FLAG_IDENTIFIED), False)
expect("the message", g.messages[-1], spells.MSG_IDENTIFIED.format(fighter.name))
expect("used up", 26 in mage.mage_spells, False)

# --- gambits ------------------------------------------------------------------------------
keys = [k for k, _ in gambits.actions_for(mage)]
expect("a gambit action for mages", "spell:53" in keys, True)
expect("... not for clerics", "spell:53" in [k for k, _ in gambits.actions_for(g.party[3])], False)
expect("Bless still Bless", gambits.ACTION_NAMES["spell:26"], "Bless")

print("FAILS:", fails)
sys.exit(1 if fails else 0)
