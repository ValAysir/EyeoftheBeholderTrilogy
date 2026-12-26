"""Item table and saves: a save pads the 500 records with unused ones
(square -1, as ScummVM does), so items made after loading go into free
records and not past the end (where the next save would lose them - the
crash when Taghor joined: his bones were looked for among lost items).
Older saves padded with zeros: those records count as free on loading,
and carried items that were lost are taken out."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys, pathlib, shutil
sys.path.insert(0, SRC)
import saveload, npc
import items as I
from game import Game, Player
from assets import load_level

D = DATA
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


saveload.SAVE_DIR = pathlib.Path(OUT) / "saves_items"
shutil.rmtree(saveload.SAVE_DIR, ignore_errors=True)
g = Game(load_level(D, 1), Player(10, 15, 0), data_dir=D)
n0 = len(g.items.items)
saveload.save_slot(g, 0, "items")
g2 = saveload.load_slot(D, 0)
free = sum(1 for it in g2.items.items[1:] if it.block == I.FREE)
expect("after a save and load: 500 records, the padding free", (len(g2.items.items), free >= 500 - n0),
       (500, True))
made = [g2.items.duplicate(g2.party[0].inventory[0]) for _ in range(3)]
expect("new items go into free records (below 500)", all(0 < m < 500 for m in made), True)
g2.party[3].inventory[5] = made[0]
saveload.save_slot(g2, 1, "items2")
g3 = saveload.load_slot(D, 1)
expect("... and survive the next save", g3.party[3].inventory[5], made[0])

# An older save: padding written as zeros, and a character carrying item 500 (lost).
g4 = saveload.load_slot(D, 1)
g4.party[3].inventory[4] = 500
g4.party[3].inventory[11] = 501
for it in g4.items.items[n0:]:                     # (what our older saves wrote)
    it.name_unid = it.name_id = it.flags = it.icon = it.type = it.pos = it.block = 0
    it.next = it.prev = it.level = it.value = 0
saveload.save_slot(g4, 2, "old style")
g5 = saveload.load_slot(D, 2)
expect("zero records count as free on loading", all(it.block == I.FREE for it in g5.items.items[n0 + 3:]), True)
expect("lost items taken out of the inventory", (g5.party[3].inventory[4], g5.party[3].inventory[11]), (0, 0))
expect("the rest of it kept", g5.party[3].inventory[5], made[0])

# Taghor's join looks for his bones in everyone's inventory: no trouble now.
g5.party[3].inventory[6] = 600                     # (even a bad entry left in memory)
expect("the bones search skips bad entries", npc.delete_party_items(g5, npc.TYPE_BONES, 7), False)

# The table never grows past 500.
g6 = saveload.load_slot(D, 0)
for it in g6.items.items[1:]:
    if it.block == I.FREE:
        it.block = 0
expect("table full: no item made", g6.items.duplicate(g6.party[0].inventory[0]), 0)
expect("... still 500 records", len(g6.items.items), 500)
sys.exit(1 if fails else 0)
