"""Game controller (gamepad.py, controllers.py): the left stick walks and
turns (with repeat while held, and no flicker at the edge), Start opens
and closes the inventory, Back opens the camp (and backs out like Esc);
face buttons use (tap) or take/put (hold) the chosen row's hands, L2 (down) / R2 (up) pick
the next row, right-stick flicks pick up, drop and throw. Last, with a real
Pygame if there is one: controller events posted into play()."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys
sys.path.insert(0, SRC)
import gamepad
from gamepad import Pad, PUSH, RELEASE, REPEAT_MS, TURN_REPEAT_MS, HOLD_MS

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


p = Pad()


class _Names:
    """p.tick() with one-word actions shown as plain names."""
    def __init__(self, pad):
        self.pad = pad

    def tick(self, dt):
        return [a[0] if len(a) == 1 else a for a in self.pad.tick(dt)]


pad, p = p, _Names(p)
pad.axis("lefty", -1.0)
expect("push up", p.tick(0), ["move_forward"])
expect("held, not yet", p.tick(REPEAT_MS - 1), [])
expect("held, repeats", p.tick(1), ["move_forward"])
expect("and again", p.tick(REPEAT_MS), ["move_forward"])
pad.axis("lefty", -(RELEASE + PUSH) / 2)            # eased off, but past RELEASE: still held
expect("eased off", p.tick(REPEAT_MS), ["move_forward"])
pad.axis("lefty", -RELEASE / 2)
expect("let go", p.tick(REPEAT_MS * 3), [])
pad.axis("lefty", -(RELEASE + PUSH) / 2)            # not pushed far enough to start again
expect("half push", p.tick(0), [])
pad.axis("lefty", 0.0)
pad.axis("leftx", 0.9); pad.axis("lefty", -0.6)     # diagonal: the bigger axis wins
expect("diagonal right", p.tick(0), ["turn_right"])
expect("turns repeat slower", p.tick(REPEAT_MS), [])
expect("turn repeat", p.tick(TURN_REPEAT_MS - REPEAT_MS), ["turn_right"])
pad.axis("leftx", 0.1); pad.axis("lefty", 0.95)     # swung straight round to down
expect("swing to down", p.tick(0), ["move_backward"])
pad.release_all()
expect("unplugged", p.tick(5000), [])
pad.button("start"); pad.button("back"); pad.button("x")
expect("buttons", p.tick(0), ["inventory", "escape"])
expect("X tapped (on release)", (p.tick(HOLD_MS - 50), pad.button_up("x"), p.tick(0))[::2],
       ([], [("face_tap", 0, 1, "x")]))
pad.button("b")
expect("B held", p.tick(HOLD_MS), [("face_hold", 1, 0, "b")])
pad.button_up("b")
expect("... no tap after a hold", p.tick(0), [])
pad.axis("lefttrigger", 0.9)
expect("L2 pulled: nothing yet (it acts when let go)", p.tick(0), [])
expect("L2 kept pulled: nothing", p.tick(500), [])
pad.axis("lefttrigger", 0.0)
expect("L2 let go", p.tick(0), ["l2"])
pad.axis("lefttrigger", 1.0); p.tick(0); pad.axis("lefttrigger", 0.0)
expect("L2 again", p.tick(0), ["l2"])
pad.axis("righttrigger", 1.0); p.tick(0); pad.axis("righttrigger", 0.0)
expect("R2", p.tick(0), ["r2"])
pad.button("lb")
expect("L1: sidestep", p.tick(0), ["strafe_left"])
expect("L1 held: again", p.tick(REPEAT_MS), ["strafe_left"])
pad.button_up("lb")
expect("L1 let go", p.tick(REPEAT_MS * 2), [])
pad.button("dpad_down")
expect("D-pad", p.tick(0), [("dpad", "down")])
expect("D-pad held: waits", p.tick(gamepad.DPAD_DELAY_MS - 1), [])
expect("... then repeats", p.tick(1) + p.tick(gamepad.DPAD_REPEAT_MS), [("dpad", "down")] * 2)
pad.button_up("dpad_down")
expect("D-pad let go", p.tick(1000), [])
flicks = []
for rx, ry in ((-0.7, 0.7), (0, -1), (1, 0), (0.6, -0.8), (0, 1)):
    pad.axis("rightx", rx); pad.axis("righty", ry)
    flicks += p.tick(0)
    expect("flick held: once", p.tick(100), [])
    pad.axis("rightx", 0); pad.axis("righty", 0); p.tick(0)
expect("flicks", [f[1] for f in flicks], ["down_left", "up", "right", "up_right", "down"])

# The actions in a game.
from game import Game, Player
from assets import load_level
D = DATA
level = load_level(D, 1)


def open_spot():
    """A square with two open squares north of it."""
    for y in range(3, 31):
        for x in range(1, 31):
            if all(level.faces[y - k][x][s] == 0 for k in (0, 1, 2) for s in range(4)):
                return x, y


X, Y = open_spot()
print("testing at", (X, Y))
g = Game(level, Player(X, Y, 2), data_dir=D)
g.monsters.monsters.clear()
gamepad.apply(g, "turn_right"); gamepad.apply(g, "turn_right")
gamepad.apply(g, "move_forward")
expect("turned round and stepped", (g.player.x, g.player.y, g.player.facing), (X, Y - 1, 0))
gamepad.apply(g, "move_backward")
expect("stepped back", (g.player.x, g.player.y), (X, Y))
gamepad.apply(g, "inventory")
expect("Start opens the inventory", g.inventory_char, 0)
gamepad.apply(g, "inventory")
expect("Start closes it", g.inventory_char, None)
g.parchment = "A note."
gamepad.apply(g, "escape")
expect("Back closes a letter first", (g.parchment, g.camp is None), (None, True))
gamepad.apply(g, "escape")
expect("Back opens the camp", g.camp is not None, True)
gamepad.apply(g, "move_forward")
expect("no walking in the camp", (g.player.x, g.player.y), (X, Y))
gamepad.apply(g, "escape")
expect("Back leaves the camp", g.camp is None, True)

# The rows of characters.
expect("row shown once the pad is used", g.pad_row, 0)
gamepad.apply(g, "l2")
expect("L2: second row", g.pad_row, 1)
gamepad.apply(g, "l2")
expect("L2: back to the first (no NPCs)", g.pad_row, 0)
gamepad.apply(g, "r2")
expect("R2 (our addition): up, round to the last row", g.pad_row, 1)
gamepad.apply(g, "r2")
expect("R2: up to the first", g.pad_row, 0)
from party import Character
g.party[4] = Character(id=9, flags=1, name="NPC")
gamepad.apply(g, "l2"); gamepad.apply(g, "l2")
expect("with an NPC: third row", g.pad_row, 2)
g.party[4] = Character(id=0, flags=0, name="")
gamepad.apply(g, "l2")
expect("NPC gone: round to the first", g.pad_row, 0)

# Tap = use the hand (the original's right click), hold = take / put (left click).
import actions
used = []
real_use = actions.use_hand
actions.use_hand = lambda game, ci, slot: used.append((ci, slot))
gamepad.apply(g, ("face_tap", 0, 0)); gamepad.apply(g, ("face_tap", 1, 1))
gamepad.apply(g, "l2"); gamepad.apply(g, ("face_tap", 1, 0))
actions.use_hand = real_use
expect("taps used hands (char, hand)", used, [(0, 0), (1, 1), (3, 0)])
gamepad.apply(g, "l2")
weapon, thief = g.party[0].inventory[0], g.party[1].inventory[0]
gamepad.apply(g, ("face_hold", 0, 0))
expect("hold X: the fighter's weapon taken", (g.hand, g.party[0].inventory[0]), (weapon, 0))
gamepad.apply(g, ("face_hold", 1, 0))
expect("hold A with it: swapped into the thief's hand", (g.party[1].inventory[0], g.hand), (weapon, thief))
gamepad.apply(g, ("face_hold", 1, 0))
gamepad.apply(g, ("face_hold", 0, 0))
expect("swapped back", (g.party[0].inventory[0], g.party[1].inventory[0], g.hand), (weapon, thief, 0))

# Flicks: drop, pick up, throw.
gamepad.apply(g, ("face_hold", 0, 0))                # take the weapon
gamepad.apply(g, ("flick", "down_left"))
expect("flick down-left: dropped", g.hand, 0)
gamepad.apply(g, ("flick", "down_right"))
expect("flick down-right: nothing there", g.hand, 0)
gamepad.apply(g, ("flick", "down_left"))
expect("flick down-left: picked up", g.hand, weapon)
gamepad.apply(g, ("flick", "down"))
expect("flick down: dropped", g.hand, 0)
gamepad.apply(g, ("flick", "down"))
expect("flick down: picked up again", g.hand, weapon)
gamepad.apply(g, ("flick", "right"))
expect("flick right: on the square ahead", (g.hand, bool(g.items.queues.get(block_ahead := (Y - 1) * 32 + X))),
       (0, True))
gamepad.apply(g, ("flick", "up_right"))
expect("flick up-right: picked up from ahead", g.hand, weapon)
gamepad.apply(g, ("flick", "up"))
expect("flick up: thrown", (g.hand, len(g.flying)), (0, 1))
expect("the held item shows in the view (pad last used)", g.pad_cursor, True)

# L1 / R1 sidestep in the field.
g.flying.clear()
g.player.x, g.player.y, g.player.facing = X, Y, 1          # facing east: left is north
gamepad.apply(g, "strafe_left")
expect("L1: stepped left (north)", (g.player.x, g.player.y, g.player.facing), (X, Y - 1, 1))
gamepad.apply(g, "strafe_right")
expect("R1: and back", (g.player.x, g.player.y), (X, Y))

# The inventory: the stick moves between slots, face buttons take and put.
gamepad.apply(g, "inventory")
expect("Start: inventory, first backpack slot chosen", (g.inventory_char, g.pad_slot), (0, gamepad.FIRST_SLOT))
gamepad.apply(g, "strafe_left")
expect("no sidestepping in the inventory: L1 turns the page (to gambits)", (g.player.x, g.player.y, g.inventory_page),
       (X, Y, 3))
gamepad.apply(g, "strafe_right")
expect("R1: back to the items", g.inventory_page, 1)
moves = []
for m in ("turn_right", "move_backward", "move_backward", "turn_left", "move_forward", "move_forward",
          "move_forward"):
    gamepad.apply(g, m)
    moves.append(g.pad_slot)
print("  slots visited:", moves)
expect("right from slot 2 is slot 3, down 5, 7", moves[:3], [3, 5, 7])
expect("stops at the top", moves[-1], moves[-2])
g.pad_slot = 2
pack = g.party[0].inventory[2]
print("  backpack slot 2 holds:", g.items.name(pack))
gamepad.apply(g, ("face_tap", 0, 0))
expect("tap: no taking any more (used instead)", (g.hand, g.party[0].inventory[2]), (0, pack))
if g.parchment is not None:                         # (it's something to read: close it)
    gamepad.apply(g, "escape")
gamepad.apply(g, ("face_hold", 0, 0))
expect("hold, empty-handed: took the item", (g.hand, g.party[0].inventory[2]), (pack, 0))
gamepad.apply(g, "move_backward")
expect("the held item shows on the chosen slot", gamepad.held_item_at(g),
       (lambda r: (r[0] + r[2] // 2 + 4, r[1] + r[3] // 2 + 4))(gamepad.slot_rect(g.pad_slot)))
gamepad.apply(g, ("face_hold", 1, 1))
expect("hold: put it in the new slot", (g.hand, g.party[0].inventory[g.pad_slot]), (0, pack))
gamepad.apply(g, "r2")
expect("R2: next character", g.inventory_char, 1)
gamepad.apply(g, "l2")
expect("L2: back", g.inventory_char, 0)
gamepad.apply(g, "inventory")
expect("Start closes it, the item shows in the view again", (g.inventory_char, gamepad.held_item_at(g)),
       (None, gamepad.PAD_ITEM_AT))
# The camp's menus: D-pad = arrows, A = Enter, B = Esc, X / Y = minus / plus.
keys = []
real_camp_event = g.camp_event
g.camp_event = lambda kind, pos=(0, 0), key="": keys.append(key)
g.camp = object.__new__(type("C", (), {}))
for a in (("dpad", "down"), ("dpad", "up"), ("dpad", "left"), ("face_tap", 1, 1, "a"), ("face_tap", 1, 0, "b"),
          ("face_tap", 0, 1, "x"), ("face_tap", 0, 0, "y"), ("escape",), ("move_forward",)):
    gamepad.apply(g, a)
g.camp = None
g.camp_event = real_camp_event
expect("camp keys", keys, ["down", "up", "left", "enter", "esc", "minus", "plus", "esc"])
g.open_camp()
gamepad.apply(g, ("dpad", "down")); gamepad.apply(g, ("dpad", "down")); gamepad.apply(g, ("face_tap", 1, 1, "a"))
print("  camp after down, down + A:", type(g.camp.view).__name__ if g.camp and g.camp.view else None)
for _ in range(2):                                  # Back out of the list, then the camp
    gamepad.apply(g, ("escape",))
    for _ in range(5):
        g.update(55)                                # (it closes on the next frames)
expect("the real camp: in and out with the pad", g.camp, None)

# every slot can be reached by the stick
seen, todo = set(), [2]
while todo:
    s = todo.pop()
    if s in seen:
        continue
    seen.add(s)
    for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        todo.append(gamepad.slot_neighbour(s, *d))
expect("all 27 slots and the plate reachable", len(seen), 28)

# Tap = use the item where it lies: a letter opens.
import actions
g.open_inventory(0)
letter = next((i for i in range(1, len(g.items.items))
               if g.items.items[i].type and actions.kind_of(g, i) == actions.KIND_PARCHMENT), None)
print("  a letter item:", letter, g.items.name(letter) if letter else None)
c0 = g.party[0]
c0.inventory[10] = letter
g.pad_slot = 10
gamepad.apply(g, ("face_tap", 1, 1, "a"))
expect("tap a letter: it's read", g.parchment is not None, True)
pages = 0
while g.parchment is not None and pages < 10:
    gamepad.apply(g, ("face_tap", 1, 1, "a"))
    pages += 1
expect("taps turn its pages and close it", g.parchment, None)
c0.inventory[10] = 0
g.pad_slot = 0                                          # the fighter's weapon
weapon = c0.inventory[0]
gamepad.apply(g, ("face_tap", 1, 1, "a"))
expect("tap a weapon: nothing (no swinging from here)", (c0.slot_status[0], g.hand), (0, 0))

# The plate: carry rations there and press to eat.
ration = next(i for i in range(1, len(g.items.items))
              if g.items.items[i].type and actions.kind_of(g, i) == actions.KIND_FOOD
              and g.items.items[i].value > 0)
c0.inventory[11] = ration
c0.food = 40
g.pad_slot = 11
gamepad.apply(g, ("face_hold", 1, 1, "a"))
expect("rations taken", g.hand, ration)
route = []
for _ in range(12):
    if g.pad_slot == gamepad.SLOT_EAT:
        break
    gamepad.apply(g, "move_forward" if gamepad.slot_rect(g.pad_slot)[1] > 40 else "turn_right")
    route.append(g.pad_slot)
print("  route to the plate:", route)
expect("the stick reaches the plate", g.pad_slot, gamepad.SLOT_EAT)
expect("the held rations show on the plate", gamepad.held_item_at(g)[1] < 60, True)
gamepad.apply(g, ("face_tap", 1, 1, "a"))
expect("tap on the plate: eaten", (g.hand, c0.food > 40), (0, True))
g.close_inventory()

# The spellbook: the mage (second row, first character) holds it in the bottom hand: X.
import spells
g.close_inventory()
g.pad_row = 1
mage = g.party[2]
mage.mage_spells[:3] = [1, 4, 1]                    # (the ready-made mage has nothing memorised)
gamepad.apply(g, ("face_tap", 0, 1, "x"))
expect("tap X: the mage's book opened", (g.book is not None and g.book.char, g.pad_book), (2, (2, 1, "x")))
memorised = [s for s in mage.mage_spells[:10] if s > 0]
print("  mage's level 1 spells:", [spells.MAGE_LIST[s] for s in memorised])
start_sel = g.book.selected
gamepad.apply(g, ("dpad", "down"))
moved = g.book.selected
gamepad.apply(g, ("dpad", "up"))
expect("D-pad down / up moves the choice", (moved != start_sel, g.book.selected), (True, start_sel))
for _ in range(len(memorised)):
    gamepad.apply(g, ("dpad", "down"))
expect("down past the last spell: ABORT SPELL", g.book.selected, 6)
gamepad.apply(g, ("dpad", "down"))
expect("and round to the first", g.book.offset + g.book.selected, 0)
gamepad.apply(g, ("dpad", "right"))
expect("D-pad right: level 2", g.book.level, 1)
gamepad.apply(g, ("dpad", "left"))
expect("D-pad left: back to level 1", g.book.level, 0)
# The inventory opened over the open book: the pad moves in the inventory, not the book.
sel, lvl = g.book.selected, g.book.level
gamepad.apply(g, ("inventory",))
gamepad.apply(g, ("dpad", "down"))
gamepad.apply(g, ("dpad", "right"))
expect("inventory open over the book: the D-pad moves the slot", (g.pad_slot != gamepad.FIRST_SLOT,
       g.book.selected, g.book.level), (True, sel, lvl))
gamepad.apply(g, ("inventory",))
g.pad_slot = None
gamepad.apply(g, ("face_tap", 0, 0, "y"))          # (the mage's other hand: the dagger)
expect("another button doesn't cast", (sum(1 for s in mage.mage_spells[:10] if s > 0), g.book is not None),
       (len(memorised), True))
gamepad.apply(g, ("face_tap", 0, 1, "x"))
left = sum(1 for s in mage.mage_spells[:10] if s > 0)
expect("the same button (X) casts the chosen spell", left, len(memorised) - 1)
print("  messages:", g.messages[-2:])
if g.book is not None and g.book.casting:
    gamepad.apply(g, ("face_tap", 1, 0, "b"))
    expect("a target chosen with B", g.book.casting, 0)
if g.book is not None and g.book.open:
    for _ in range(12):
        if g.book.selected == 6:
            break
        gamepad.apply(g, ("dpad", "down"))
    gamepad.apply(g, ("face_tap", 0, 1, "x"))
    expect("X on ABORT SPELL closes the book", g.book, None)

# A spell that asks "on which character?": a frame on one box - the D-pad moves it, A casts, B aborts.
spells.open_book(g, 2, 0)
g.book.casting = next(i for i, s in enumerate(spells.SPELLS) if s and s.flags & 0x20)
chosen = []
real_choose = spells.choose_target
spells.choose_target = lambda game, ci: (chosen.append(ci), setattr(game.book, "casting", 0))
gamepad.apply(g, ("dpad", "up"))
expect("the frame starts on the caster, up: the box above", g.pad_target, 0)
gamepad.apply(g, ("dpad", "right"))
expect("right: the next column", g.pad_target, 1)
gamepad.apply(g, ("dpad", "right"))
expect("... the edge: stays", g.pad_target, 1)
gamepad.apply(g, ("dpad", "down"))
gamepad.apply(g, ("dpad", "down"))
expect("down, past the last row: stays on it", g.pad_target, 3)
gamepad.apply(g, ("face_tap", 1, 1, "a"))
expect("A: that one's the target", chosen, [3])
g.book.casting = 1
gamepad.apply(g, ("face_tap", 1, 0, "b"))
expect("B: aborted", chosen[-1:], [None])
spells.choose_target = real_choose
expect("target choices are pure", [gamepad.target_neighbour(4, "up", [0, 1, 4]),
                                   gamepad.target_neighbour(0, "down", [0, 1, 5])], [0, 5])

# B in the inventory: backs out (a gambit list first).
g.book = None
gamepad.apply(g, ("inventory",))
gamepad.apply(g, ("face_tap", 1, 0, "b"))
expect("B closes the inventory", g.inventory_char, None)
gamepad.apply(g, ("inventory",))
g.inventory_page = 3
g.gambit_sheet.picking = (0, "cond")
gamepad.apply(g, ("face_tap", 1, 0, "b"))
expect("gambits: B closes the open list first", (g.gambit_sheet.picking, g.inventory_char is not None), (None, True))
gamepad.apply(g, ("face_tap", 1, 0, "b"))
expect("... then the inventory", g.inventory_char, None)
spells.close_book(g)

# Flicks at things on the wall: a door's button off to the right (level 1).
g = Game(load_level(D, 1), Player(16, 10, 2), data_dir=D, load_graphics=True)
g.monsters.monsters.clear()
print("  wall targets:", g.wall_targets())
pressed = []
g.door_switch = lambda block: pressed.append(block)
gamepad.apply(g, ("flick", "left"))
expect("flick left: nothing that way", pressed, [])
gamepad.apply(g, ("flick", "right"))
expect("flick right: the door's button", len(pressed), 1)
gamepad.apply(g, ("flick", "up_right"))
expect("flick up-right reaches it too", len(pressed), 2)

# Through play() with a real Pygame (skipped without one).
try:
    import importlib.util
    real = importlib.util.find_spec("pygame") is not None and "stubs" not in importlib.util.find_spec("pygame").origin
except Exception:
    real = False
if not real:
    print("(no real pygame here: play() part skipped)")
else:
    import os
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    import pygame
    pygame.init()
    import renderer, game as G
    g = Game(load_level(D, 1), Player(X, Y, 0), data_dir=D, load_graphics=True)
    g.monsters.monsters.clear()
    script = {2: [(pygame.CONTROLLERAXISMOTION, dict(axis=pygame.CONTROLLER_AXIS_LEFTY, value=-32767, instance_id=0))],
              3: [(pygame.CONTROLLERAXISMOTION, dict(axis=pygame.CONTROLLER_AXIS_LEFTY, value=0, instance_id=0))],
              5: [(pygame.CONTROLLERAXISMOTION, dict(axis=pygame.CONTROLLER_AXIS_LEFTX, value=32767, instance_id=0))],
              6: [(pygame.CONTROLLERAXISMOTION, dict(axis=pygame.CONTROLLER_AXIS_LEFTX, value=0, instance_id=0))],
              8: [(pygame.CONTROLLERBUTTONDOWN, dict(button=pygame.CONTROLLER_BUTTON_START, instance_id=0))],
              10: [(pygame.CONTROLLERBUTTONDOWN, dict(button=pygame.CONTROLLER_BUTTON_BACK, instance_id=0))],
              12: [(pygame.QUIT, {})]}
    seen = []
    frame = [0]
    orig_draw = renderer.ClassicRenderer.draw

    def draw(self, screen, game):
        frame[0] += 1
        seen.append((frame[0], game.player.x, game.player.y, game.player.facing, game.inventory_char,
                     game.camp is not None))
        for kind, attrs in script.get(frame[0], ()):
            pygame.event.post(pygame.event.Event(kind, attrs))
        orig_draw(self, screen, game)
    renderer.ClassicRenderer.draw = draw
    clock = pygame.time.Clock()
    out = G.play(g, pygame.display.set_mode((960, 600)), clock, None)
    renderer.ClassicRenderer.draw = orig_draw
    states = {f: s[1:] for f, *s in [(x[0], *x) for x in seen]}
    print("frames:", [x for x in seen if x[0] in (2, 3, 4, 6, 7, 9, 11)])
    expect("play() ended by QUIT", out, "quit")
    expect("stick up stepped forward", tuple(states[4][:3]), (X, Y - 1, 0))
    expect("stick right turned right", tuple(states[7][:3]), (X, Y - 1, 1))
    expect("Start opened the inventory", states[9][3], 0)
    expect("Back opened the camp", states[11][4], True)
    pygame.quit()
# A tap in the inventory: uses what can be used where it lies; takes anything else; puts
# what's held (a hold still takes / puts anything).
gt = Game(load_level(DATA, 1), Player(10, 15, 0), data_dir=DATA)
gt.monsters.monsters.clear()
ct = gt.party[0]
sword = ct.inventory[0]
ct.inventory[0], ct.inventory[5], ct.inventory[6] = 0, sword, 0
gamepad.apply(gt, ("inventory",))
gt.pad_slot = 5
gamepad.apply(gt, ("face_tap", 1, 1, "a"))
expect("tap on a weapon in the backpack: taken", (gt.hand, ct.inventory[5]), (sword, 0))
gt.pad_slot = 6
gamepad.apply(gt, ("face_tap", 1, 1, "a"))
expect("tap on an empty slot holding it: put", (gt.hand, ct.inventory[6]), (0, sword))
gt.pad_slot = 6
gamepad.apply(gt, ("face_hold", 1, 1, "a"))
expect("hold: taken too", (gt.hand, ct.inventory[6]), (sword, 0))
gamepad.apply(gt, ("face_hold", 1, 1, "a"))
expect("... and put back", (gt.hand, ct.inventory[6]), (0, sword))
# A scroll in the backpack: a tap takes it (no reading it from there - that crashed).
import actions
scroll = next(i for i in range(1, len(gt.items.items)) if gt.items.items[i].type
              and actions.kind_of(gt, i) == actions.KIND_MAGE_SCROLL)
ct.inventory[7] = scroll
gt.pad_slot = 7
gamepad.apply(gt, ("face_tap", 1, 1, "a"))
expect("tap on a scroll in the backpack: taken, not read", (gt.hand, ct.inventory[7]), (scroll, 0))
gamepad.apply(gt, ("face_tap", 1, 1, "a"))
sys.exit(1 if fails else 0)
