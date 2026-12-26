"""(our additions and fixes - step 48)
The controller reaches the load menu's Autosave and the memorise screen's
Clear; the face button that opened the spellbook is the book's while it's
open; the automap's marks (items, things left to do); spell traps fire."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import pathlib
import shutil
import sys
sys.path.insert(0, SRC)
import camp
import gamepad
import magic
import menus
import saveload
from camp import Event
from game import Game, Player
from assets import load_level
from script import ON_CLICK

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


# --- the load menu: Quick and Auto side by side --------------------------------------------
view = menus.SlotView("Load", [None] * 6, quick=True, auto=True)
gen = menus.select_slot(view)
next(gen)
for _ in range(6):
    gen.send(Event("key", key="down"))
expect("down from the slots: Quick", view.highlight, menus.QUICK_BUTTON)
gen.send(Event("key", key="right"))
expect("right: Auto", view.highlight, menus.AUTO_BUTTON)
gen.send(Event("key", key="left"))
expect("left: Quick again", view.highlight, menus.QUICK_BUTTON)
gen.send(Event("key", key="down"))
expect("down: Auto", view.highlight, menus.AUTO_BUTTON)

g = Game(load_level(DATA, 1), Player(10, 15, 0), data_dir=DATA)
g.monsters.monsters.clear()
saveload.SAVE_DIR = pathlib.Path(OUT) / "saves_step48"
shutil.rmtree(saveload.SAVE_DIR, ignore_errors=True)
saveload.auto_save(g)
g.open_camp()


def go(label):
    labels = [b.label for b in g.camp.view.buttons]
    while g.camp.view.highlight != labels.index(label):
        gamepad.apply(g, ("dpad", "down"))
    gamepad.apply(g, ("face_tap", 1, 1, "a"))
    for _ in range(10):
        g.camp.tick(50)


go("Game Options")
go("Load Game")
for _ in range(6):
    gamepad.apply(g, ("dpad", "down"))
expect("the pad: down to Autosave (no quick save)", g.camp.view.highlight, menus.AUTO_BUTTON)
gamepad.apply(g, ("face_tap", 1, 1, "a"))
for _ in range(10):
    if g.camp is not None:
        g.camp.tick(50)
expect("... A loads it", getattr(g.camp, "load_slot", None), saveload.AUTO_SLOT)
g._camp_closed()
g.load_request = None
while g.camp is not None:
    g.camp_event("key", key="esc")

# --- memorise: the Clear button by keys ----------------------------------------------------
mage = g.party[2]
g.open_camp()
go("Memorize Spells")
if isinstance(g.camp.view, camp.MenuView) and not isinstance(g.camp.view, camp.ListView):
    gamepad.apply(g, ("face_tap", 1, 1, "a"))          # (who: the first mage)
    for _ in range(10):
        g.camp.tick(50)
v = g.camp.view
expect("the memorise list", isinstance(v, camp.ListView), True)
gamepad.apply(g, ("face_tap", 1, 1, "a"))              # take a spell
v = g.camp.view
expect("a spell taken", "0 of" in v.info or v.lines[0].endswith("1"), True)
for _ in range(len(v.lines) + 1):
    gamepad.apply(g, ("dpad", "down"))
v = g.camp.view
expect("down past the spells: the Clear button", (v.highlight_line, v.highlight), (-1, 0))
gamepad.apply(g, ("face_tap", 1, 1, "a"))
v = g.camp.view
expect("A there clears the page", all(line.endswith(" 0") for line in v.lines), True)
gamepad.apply(g, ("dpad", "up"))
expect("up: back to the last spell", g.camp.view.highlight_line, len(v.lines) - 1)
while g.camp is not None:
    g.camp_event("key", key="esc")

# --- the spellbook's button ----------------------------------------------------------------
g.pad_row, g.pad_cursor = 1, True
opened = None
for b in "abxy":
    col, hand = gamepad.FACE_BUTTONS[b]
    gamepad.apply(g, ("face_tap", col, hand, b))
    if g.book is not None:
        opened = b
        break
    g.hand = 0
expect("a face button opened the mage's book", opened is not None, True)
expect("... and is noted", g.pad_book[2], opened)
gamepad.apply(g, "r2")
expect("another row", g.pad_row, 0)
expect("its symbol leaves that row's hands", opened in gamepad.hand_buttons(g).values(), False)
import renderer
expect("... and shows by ABORT SPELL", renderer._book_button(g), (Game.pref_buttons, opened))
col, hand = gamepad.FACE_BUTTONS[opened]
g.book.selected = 6
gamepad.apply(g, ("face_tap", col, hand, opened))
expect("that button on ABORT SPELL (on the other row): the book closes", g.book, None)
gamepad.apply(g, "l2")
gamepad.apply(g, ("face_tap", col, hand, opened))
expect("opened again", g.book is not None, True)
gamepad.apply(g, ("face_hold", col, hand, opened))
expect("held: closed whatever's chosen", g.book, None)
gamepad.apply(g, ("dpad", "up"))
expect("closed: the button is free again", g.pad_book, None)

# --- the automap's marks ------------------------------------------------------------------
g2 = Game(load_level(DATA, 1), Player(10, 15, 0), data_dir=DATA)
expect("level 1's puzzles: the locks and sockets", sorted(g2.puzzle_blocks()), [129, 566, 717, 780])
visited = g2.visited_here()
expect("only the start seen: nothing to do there", [b for b, k in g2.map_marks().items() if k & g2.MAP_TODO], [])
visited[21 * 32 + 13] = 1                          # beside the lock at (13, 22)
expect("the square beside a lock: something to do", g2.map_marks().get(21 * 32 + 13), g2.MAP_TODO)
item_block = next(b for b in g2.items.queues if any(g2.items.items[o].pos < 4 for o in g2.items.ring(b)))
visited[item_block] = 1
expect("a square with an item on the floor", g2.map_marks().get(item_block, 0) & g2.MAP_ITEM, g2.MAP_ITEM)
for o in list(g2.items.ring(21 * 32 + 13)):
    pass
dagger = g2.items.duplicate(next(i for i in range(1, len(g2.items.items)) if g2.items.items[i].type == 5))
g2.items.place(dagger, 21 * 32 + 13, 0)
expect("both: purple", g2.map_marks()[21 * 32 + 13], g2.MAP_ITEM | g2.MAP_TODO)
key = next(i for i in range(1, len(g2.items.items))
           if g2.items.items[i].type == 38 and g2.items.name(i) == "Silver Key")
visited[4 * 32 + 1] = 1
expect("the lock at (1, 4): to do", g2.map_marks().get(4 * 32 + 1, 0) & g2.MAP_TODO, g2.MAP_TODO)
g2.hand = g2.items.duplicate(key)
g2.run_script(129, ON_CLICK)
expect("its key used: done", (129 in g2.solved.get(1, set()), g2.map_marks().get(4 * 32 + 1, 0) & g2.MAP_TODO),
       (True, 0))
g2.hand = g2.items.duplicate(dagger)
g2.run_script(717, ON_CLICK)
expect("a wrong try changes nothing: still to do", 717 in g2.solved.get(1, set()), False)
saveload.save_slot(g2, 1, "marks")
back = saveload.load_slot(DATA, 1)
expect("what's done is saved", back.solved.get(1), {129})
g4 = Game(load_level(DATA, 2), Player(10, 15, 0), data_dir=DATA)
lv = g4.level
stuck = [y * 32 + x for y in range(32) for x in range(32) if any(lv.special_types[f] == 5 for f in lv.faces[y][x])]
expect("level 2's stuck doors: to do", bool(stuck) and set(stuck) <= g4.todo_blocks(), True)
b = stuck[0]
side = next(s_ for s_ in range(4) if lv.special_types[lv.faces[b // 32][b % 32][s_]] == 5)
g4.rng.seed(3)
for _ in range(50):
    if b not in g4.todo_blocks():
        break
    g4.force_door(b, side)
expect("... forced open: done", b in g4.todo_blocks(), False)

# --- spell traps --------------------------------------------------------------------------
g3 = Game(load_level(DATA, 9), Player(7, 15, 0), data_dir=DATA)
g3.monsters.monsters.clear()
g3.runner.run(457, 0xFF)
expect("level 9's plate launches its spell", [(getattr(f, "magic", None), f.block) for f in g3.flying], [(0, 455)])
hp = sum(c.hp for c in g3.party)
for _ in range(60):
    g3.update(55)
expect("... and it hurts the party in its way", sum(c.hp for c in g3.party) < hp, True)

# --- the book's symbol by the chosen line; the camp's chosen character framed ---------------
import drawlist
import hud as H
hud = H.load_hud_graphics(DATA)


class Book:
    level, offset, type, char = 0, 0, 1, 3
    selected = 1


def symbol_at(selected):
    Book.selected = selected
    buf = bytearray(320 * 200)
    hist = drawlist.attach(buf)
    H.draw_spellbook(buf, hud, Book, [1, 2, 0, 0, 0, 0, 0, 0, 0, 0] * 5, False, ["", "BLESS", "CURE LIGHT WNDS"],
                     pad_button=("xbox", "a"))
    return [o[2:4] if False else o for o in hist.ops if o[0] == "image" and "button_xbox_a" in str(o[1])]


on_line = symbol_at(1)
on_abort = symbol_at(6)
expect("the symbol drawn once, by the chosen line", len(on_line), 1)
expect("... and by ABORT SPELL when that's chosen", len(on_abort), 1)
expect("... in different places", str(on_line[0]) != str(on_abort[0]), True)
expect("nothing chosen there: no symbol", symbol_at(4), [])

buf = bytearray(320 * 200)
hist = drawlist.attach(buf)
H.draw_target_select(buf, 2)
keys = [o[1] for o in hist.ops if o[0] == "image" and o[1]]
expect("one character chosen: a double frame", [k if isinstance(k, str) else (k[0] if k else None) for k in keys],
       ["ui/hud/box_select", "ui/hud/box_select_inner"])
x, y = H.BOX_X[0], H.BOX_Y[1]
expect("... yellow outside, white inside", (buf[y * 320 + x], buf[(y + 1) * 320 + x + 1]), (H.YELLOW, H.WHITE))

g5 = Game(load_level(DATA, 1), Player(10, 15, 0), data_dir=DATA)
g5.party[1].cls = g5.party[2].cls                   # two mages
g5.open_camp()
labels = [b.label for b in g5.camp.view.buttons]
while g5.camp.view.highlight != labels.index("Memorize Spells"):
    gamepad.apply(g5, ("dpad", "down"))
gamepad.apply(g5, ("face_tap", 1, 1, "a"))
gamepad.apply(g5, ("dpad", "down"))
expect("which mage?: the pad moves the frame", g5.camp.frame_char, 2)
buf = bytearray(320 * 200)
hist = drawlist.attach(buf)
g5.camp.draw(buf, hud)
expect("... drawn as a recorded frame (seen in the enhanced graphics)",
       any(o[0] == "image" and "box_select" in str(o[1]) for o in hist.ops), True)

print("FAILS:", fails)
sys.exit(1 if fails else 0)
