"""The camp's compact menus and the journal (our additions): the camp menu
has the journal among the original's entries, in slimmer buttons; the
journal opens (by key, click or pad) on a blank page and closes again; the
original layout comes back with camp.COMPACT = False."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys
sys.path.insert(0, SRC)
import camp
import gamepad
from game import Game, Player
from assets import load_level

D = DATA
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


def settle(g, n=3):
    for _ in range(n):
        g.update(55)


g = Game(load_level(D, 1), Player(10, 15, 0), data_dir=D)
g.monsters.monsters.clear()
g.open_camp()
v = g.camp.view
labels = [b.label for b in v.buttons]
expect("camp menu entries", labels, ["Rest Party", "Rest Until Healed", "Memorize Spells", "Pray for Spells", "Scribe Scrolls",
                                     "Journal", "Preferences", "Game Options", "Exit"])
expect("slim buttons, inside the menu", all(b.rect[3] == 11 and b.rect[1] + b.rect[3] <= camp.MENU_AREA[3] - 4
                                            for b in v.buttons), True)
expect("none overlap", all(a.rect[1] + a.rect[3] <= b.rect[1] for a, b in zip(v.buttons[:-2], v.buttons[1:-1])),
       True)

# By keys: down to Journal, Enter.
for _ in range(5):
    g.camp_event("key", key="down")
g.camp_event("key", key="enter")
settle(g)
expect("Enter on Journal: the journal", type(g.camp.view).__name__, "JournalView")
g.camp_event("key", key="esc")
settle(g)
expect("Esc: back to the camp menu", (type(g.camp.view).__name__, g.camp.view.title), ("MenuView", camp.TITLE_CAMP))

# By mouse: click the button, then Exit.
jb = next(b for b in g.camp.view.buttons if b.value == "journal")
x, y, w, h = jb.rect
g.camp_event("click", (x + 5, y + 5))
settle(g)
expect("click Journal", type(g.camp.view).__name__, "JournalView")
ex = g.camp.view.buttons[0].rect
g.camp_event("click", (ex[0] + 3, ex[1] + 3))
settle(g)
expect("click Exit: back", type(g.camp.view).__name__, "MenuView")

# The other entries still do what they did (values unchanged): Game Options.
gb = next(b for b in g.camp.view.buttons if b.label == "Game Options")
g.camp_event("click", (gb.rect[0] + 5, gb.rect[1] + 5))
settle(g)
expect("Game Options still opens its menu", g.camp.view.title, camp.TITLE_OPTIONS)
g.camp_event("key", key="esc"); settle(g)
g.camp_event("key", key="esc"); settle(g)
expect("closed", g.camp, None)

# With the pad: Back opens the camp, D-pad down x5, A, B.
gamepad.apply(g, ("escape",)); settle(g)
for _ in range(5):
    gamepad.apply(g, ("dpad", "down"))
gamepad.apply(g, ("face_tap", 1, 1, "a")); settle(g)
expect("pad: the journal", type(g.camp.view).__name__ if g.camp else None, "JournalView")
gamepad.apply(g, ("face_tap", 1, 0, "b")); settle(g)
gamepad.apply(g, ("escape",)); settle(g)
expect("pad: out again", g.camp, None)

# --- Side quests ---------------------------------------------------------------------------
import journal as J
from assets import load_level as _ll

# The table's sites are what the level scripts say (every branch followed).
for q in J.SIDE_QUESTS:
    lv = _ll(D, q.level)
    gg = Game(lv, Player(10, 15, 0), data_dir=D)
    traced = [(b % 32, b // 32) for b in J.quest_sites(bytes(lv.info.script), lv.info.triggers, gg.runner)]
    expect(f"level {q.level} sites match the script", tuple(traced), q.sites)
lv12 = _ll(D, 12)
expect("level 12 has no special quest message", bytes(lv12.info.script).find(J.QUEST_MESSAGE), -1)

# Found by walking near a site; done when the level's global flag is set.
g = Game(_ll(D, 5), Player(1, 1, 0), data_dir=D)
g.monsters.monsters.clear()
q5 = J.BY_LEVEL[5]
g.player.x, g.player.y = 1, 1
g.mark_visited()
expect("far away: nothing written", g.journal.side_found, [])
sx, sy = q5.sites[0]
g.player.x, g.player.y = sx + 2, sy
g.mark_visited()
expect("two squares away: written", g.journal.side_found, [5])
expect("... and announced", g.messages[-1], J.MSG_NEW_ENTRY.format(q5.title))
g.mark_visited()
expect("only once", (g.journal.side_found, g.messages.count(J.MSG_NEW_ENTRY.format(q5.title))), ([5], 1))
expect("not done yet", g.journal.side_quests(g.flags), [(q5, False)])
g.flags[17] |= 1 << 5                               # (what the level's script does on finishing it)
expect("done once flag 5 is set", g.journal.side_quests(g.flags), [(q5, True)])
g.journal.visit(2, *J.BY_LEVEL[2].sites[2])
expect("listed by level", [q.level for q, _ in g.journal.side_quests(g.flags)], [2, 5])

# Through the real script: the pantry (level 5) - five rations in the niche.
import saveload, shutil, pathlib
saveload.SAVE_DIR = pathlib.Path(OUT) / "saves_journal"
shutil.rmtree(saveload.SAVE_DIR, ignore_errors=True)
saveload.save_slot(g, 0, "journal")
g2 = saveload.load_slot(D, 0)
expect("saved and loaded: the journal", (g2.journal.side_found, J.done(g2.flags, 5)), ([5, 2], True))

# The page.
v = camp.JournalView(g)
expect("opens on Quests (the main quest is always there)", v.tab, 0)
v.tab = 1
lines = v.lines()
print("  page:", [t for t, _ in lines][:8])
expect("entries: level 2 open, level 5 done", [t for t, k in lines if k in ("title", "done")],
       ["[ ] Level 2: Daggers in", "    Stone", "[X] Level 5: The Pantry"])
v.tab = 0
expect("Quests: the main quest", v.lines()[0], ("Vanquish the Evil beneath", "title"))
for lv in range(1, 12):
    g.journal.visit(lv, *J.BY_LEVEL[lv].sites[0])
v.tab = 1
n = len(v.lines())
v.scroll(1000)
expect("all eleven: scrolls to the end", v.top, n - v.rows())
v.scroll(-1000)
expect("... and back", v.top, 0)

# In the camp: left/right switch section, up/down scroll.
g.open_camp(); settle(g)
for _ in range(5):                      # (past Rest Party, Rest Until Healed, the three spell lines)
    g.camp_event("key", key="down")
g.camp_event("key", key="enter"); settle(g)
jv = g.camp.view
g.camp_event("key", key="right")
expect("right: Side Quests", jv.tab, 1)
g.camp_event("key", key="down"); g.camp_event("key", key="down")
expect("down scrolls", jv.top, 2)
g.camp_event("key", key="left")
expect("left: the other section", (jv.tab, jv.top), (0, 0))
g.camp_event("key", key="esc"); settle(g)
g.camp_event("key", key="esc"); settle(g)

# The original layout.
camp.COMPACT = False
bs = camp._main_buttons(camp.MAIN)
expect("COMPACT off: the original's buttons", [b.rect for b in bs[:2]] + [bs[-1].rect],
       [(12, 20, 158, 14), (12, 37, 158, 14), (128, 122, 40, 14)])
expect("... and the original's menu (no room for the journal)", [b.label for b in camp._camp_buttons()],
       list(camp.MAIN) + ["Exit"])
camp.COMPACT = True

# With the enhanced graphics' narrower font, lines as long as the page holds.
import hud as H
jv = camp.JournalView(None)
jv.entries = lambda tab: [("Level 2: Daggers in Stone", False,
                           "Daggers are carved into the walls of this level. Perhaps they want to meet their like.")]
jv.tab = 1
classic = jv.lines()
jv.font = H.Font(b"", 6, 8, (), "FONT6")
H.TEXT_WIDTH = lambda f, t: len(t) * 4
wide = jv.lines()
H.TEXT_WIDTH = None
expect("journal: fewer, longer lines with a narrower font", (len(wide) < len(classic),
       max(len(t) for t, _ in wide) > jv.LINE_CHARS), (True, True))
sys.exit(1 if fails else 0)
