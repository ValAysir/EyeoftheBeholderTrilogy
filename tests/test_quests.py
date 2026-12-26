"""The journal's Quests (our addition): the main story's two quests and their
objectives, added and ticked off as the real conversations play out (the
NPC dialogues driven with clicks, as in test_npc), the potion and the
wand noted once carried, a stone portal counted once the dwarves gave
the medallion, saving and loading, the page, and a save from before the
journal (flags only) showing the right state."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys
sys.path.insert(0, SRC)
import camp
import journal as J
import npc
from game import Game, Player
from assets import load_level

D = DATA
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


def make(lv, block, facing, like=None):
    g = Game(load_level(D, lv), Player(block % 32, block // 32, facing), data_dir=D)
    g.monsters.monsters.clear()
    if like is not None:                      # (the same party, items, flags and journal)
        g.party, g.items, g.flags, g.journal = like.party, like.items, like.flags, like.journal
    return g


def click(g, label):
    for name, (x, y, w, h) in g.camp.ctx.buttons:
        if name == label:
            g.camp_event("move", (x + 3, y + 3))
            g.camp_event("click", (x + 3, y + 3))
            return
    raise AssertionError(f"no button {label!r}; have {[n for n, _ in g.camp.ctx.buttons]}")


def talk(g, block, choices):
    g.run_script(block, 1)
    assert isinstance(g.camp, npc.NpcDialog), "no NPC"
    choices = list(choices)
    for _ in range(200):
        if not isinstance(g.camp, npc.NpcDialog):
            break
        g.update(55)
        if not isinstance(g.camp, npc.NpcDialog):
            break
        labels = [b for b, _ in g.camp.ctx.buttons]
        click(g, "MORE" if labels == ["MORE"] else choices.pop(0))
    assert not choices, choices


def state(g):
    """{quest key: (done, [(objective key, done)])}"""
    return {q.key: (d, [(o.key, od) for o, od in objs]) for q, d, objs in g.journal.quests(g.flags)}


# A new game: the main quest, one objective; nothing announced for it.
g = make(4, 432, 0)
g.update_journal()
expect("start: the main quest, Descend Deeper", state(g), {"waterdeep": (False, [("deeper", False)])})
expect("... quietly", [m for m in g.messages if "journal" in m], [])

# Taghor (level 4): Lost Dwarves begins - even just leaving him.
talk(g, 432, ["Leave"])
expect("Taghor: Lost Dwarves", state(g)["dwarves"], (False, [("find", False), ("prince", False)]))
expect("... announced", g.messages[-1], J.MSG_NEW_ENTRY.format("Lost Dwarves"))

# Armun (level 5): found the dwarves; helping him gives the medallion -> Use the Stone Portal.
g5 = make(5, 335, 1, like=g)
talk(g5, 335, ["Hear proposal", "Help him", "no"])
expect("Armun helped: dwarves found", state(g5)["dwarves"][1][0], ("find", True))
expect("... the portal objective", state(g5)["waterdeep"][1], [("deeper", False), ("portal", False)])
expect("... announced", g5.messages[-1], J.MSG_UPDATED)

# A stone portal takes the party.
g5.pause_script("portal", 0, lambda: None)
expect("portal used: done", state(g5)["waterdeep"][1][1], ("portal", True))

# The dark-robed figure (level 6): the rest of the main quest.
g6 = make(6, 506, 0, like=g5)
talk(g6, 506, [])
expect("the speech", state(g6)["waterdeep"],
       (False, [("deeper", True), ("portal", True), ("drow", False), ("wand", False), ("xanathar", False)]))

# Shindia (level 10), heard out: the drow stopped, the potion told of.
g10 = make(10, 821, 0, like=g6)
talk(g10, 821, ["Hear her out"])
expect("Shindia: drow stopped", dict(state(g10)["waterdeep"][1])["drow"], True)
expect("... the potion objective", state(g10)["dwarves"][1][2:], [("potion", False)])

# Prince Keirgar (level 10): freed (he goes his own way).
talk(g10, 912, ["Free Him", "no"])
expect("prince freed", dict(state(g10)["dwarves"][1])["prince"], True)

# The potion picked up: found, and Save the King added.
g10.set_hand(g10.items.duplicate(52))
expect("potion carried", state(g10)["dwarves"][1][2:], [("potion", True), ("king", False)])
g10.set_hand(0)

# Saved and loaded, mid-story.
import saveload, shutil, pathlib
saveload.SAVE_DIR = pathlib.Path(OUT) / "saves_quests"
shutil.rmtree(saveload.SAVE_DIR, ignore_errors=True)
saveload.save_slot(g10, 0, "quests")
g2 = saveload.load_slot(D, 0)
expect("saved and loaded", state(g2), state(g10))
n = len(g2.messages)
g2.update_journal()
expect("... nothing re-announced", g2.messages[n:], [])

# The king woken (flag), the wand carried, Xanathar dead (flag 12): all done.
g10.flags[17] |= J.F_KING_AWAKE | J.F_XANATHAR_DEAD
g10.set_hand(g10.items.duplicate(32))
expect("all done", {k: d for k, (d, _) in state(g10).items()}, {"waterdeep": True, "dwarves": True})

# A save from before the journal: flags only.
old = make(5, 335, 1)
old.journal = J.Journal()
old.flags[17] |= J.F_ARMUN_HELPED | J.F_SPEECH_HEARD
old.update_journal()
expect("flags only", state(old), {"waterdeep": (False, [("deeper", True), ("portal", False), ("drow", False),
                                                       ("wand", False), ("xanathar", False)]),
                                  "dwarves": (False, [("find", True), ("prince", False)])})

# The page (the loaded game: part way through).
v = camp.JournalView(g2)
expect("opens on Quests", v.tab, 0)
lines = v.lines()
for t, k in lines:
    print("   ", k.ljust(5), t)
expect("lines fit", max(len(t) for t, _ in lines) <= v.LINE_CHARS, True)
expect("the page", [(t, k) for t, k in lines[:4]],
       [("Vanquish the Evil beneath", "title"), ("Waterdeep", "title"),
        (" [X] Descend Deeper", "done"), (" [X] Use the Stone Portal", "done")])
expect("open objectives", [t for t, k in lines if k == "hint"],
       [" [ ] Find the Wand of", "     Silvias", " [ ] Defeat Xanathar", " [ ] Save the King"])

# Drawn (classic look), for a look.
from hud import load_hud_graphics
from PIL import Image
import os
hud = load_hud_graphics(D)
gg = Game(load_level(D, 5), Player(15, 10, 1), data_dir=D, load_graphics=True)
buf = bytearray(gg.gfx.playfield)
v.draw(buf, hud)
img = Image.frombytes("P", (320, 200), bytes(buf))
img.putpalette([c for rgb in gg.gfx.palette for c in rgb])
os.makedirs(os.path.join(OUT, "journal"), exist_ok=True)
img.convert("RGB").crop((0, 0, 176, 144)).resize((528, 432), Image.NEAREST).save(
    os.path.join(OUT, "journal", "quests.png"))
sys.exit(1 if fails else 0)
