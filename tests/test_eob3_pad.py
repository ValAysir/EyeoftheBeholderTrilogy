# Eye of the Beholder clone in Python
# Copyright (C) 2026 The EOB Python clone authors
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""(EOB3 step E3-8a, task 1) The pad on EOB3's screens: gamepad.Pad's actions turned into
the keys and clicks a player would make - walking, the hands, the inventory's slots, the
menus' live buttons - and the scripts' live click regions. Pure: no game files needed."""
from _env import SRC  # (paths: see _env.py)
import sys

sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


from eob3_pad import Mapper, PORTRAITS, HANDS, CAMP, VIEW_AREAS, PACK, BODY, HEADER, PREV, NEXT, PLATE, CORNER

D, INV, MENU = "dungeon", "inventory", "menu"
m = Mapper()
DUNGEON_LIVE = [*PORTRAITS, *HANDS, CAMP, *VIEW_AREAS, *PACK, *BODY]     # (the pack is listened to always)
expect("screen: dungeon (the pack's slots are listened to always)", m.screen(DUNGEON_LIVE), D)
expect("screen: inventory (its header)", m.screen(DUNGEON_LIVE + [HEADER]), INV)
expect("screen: menu (the game says so)", m.screen(DUNGEON_LIVE, in_menu=True), MENU)
expect("walk", m.apply(("move_forward",), D), [("key", "up")])
expect("turn: Home / PgUp (EOB3's turn keys)", (m.apply(("turn_left",), D), m.apply(("turn_right",), D)),
       ([("key", "home")], [("key", "page up")]))
expect("D-pad left/right: turn too", (m.apply(("dpad", "left"), D), m.apply(("dpad", "right"), D)),
       ([("key", "home")], [("key", "page up")]))
expect("D-pad walks too", m.apply(("dpad", "down"), D), [("key", "down")])
expect("L1/R1: sidestep (EOB3's left/right arrows)", (m.apply(("strafe_left",), D), m.apply(("strafe_right",), D)),
       ([("key", "left")], [("key", "right")]))
expect("dungeon frame: the row", m.frame(D), (185, 2, 318, 42))
expect("Y tap: row 0, first character's top hand, a right click", m.apply(("face_tap", 0, 0, "y"), D),
       [("click", 231, 18, "right")])
expect("A hold: the second's bottom hand pressed", m.apply(("face_hold", 1, 1, "a"), D), [("press", 303, 34)])
expect("... released when the button comes up", (m.release(), m.release()), ([("release",)], []))
expect("L2: row 1", (m.apply(("l2",), D), m.row), ([], 1))
expect("L2 again: no NPC row -> back to row 0", (m.apply(("l2",), D), m.row), ([], 0))
expect("R2: the row above, round to the last", (m.apply(("r2",), D), m.row, m.apply(("r2",), D), m.row), ([], 1, [], 0))
expect("Start: the chosen character's portrait (A chose the second)", m.apply(("inventory",), D), [("click", 272, 26, "left")])
m.apply(("face_tap", 0, 0, "y"), D)
expect("... Y chose the first", m.apply(("inventory",), D), [("click", 200, 26, "left")])
expect("Back: CAMP", m.apply(("escape",), D), [("click", 304, 188, "left")])
expect("flick up: the wall ahead", m.apply(("flick", "up"), D), [("click", 88, 75, "left")])
expect("flick left: the wall's left part", m.apply(("flick", "left"), D), [("click", 45, 75, "left")])
expect("flick down: the floor near left", m.apply(("flick", "down"), D), [("click", 43, 110, "left")])
m.row = 1
expect("an NPC row with someone: L2 reaches it", (m.apply(("l2",), D, rows=[0, 1, 2]), m.row), ([], 2))
expect("... its hands", m.apply(("face_tap", 0, 0, "y"), D, rows=[0, 1, 2]), [("click", 231, 122, "right")])
expect("the NPCs gone: back to row 0", (m.apply(("move_forward",), D), m.row), ([("key", "up")], 0))

expect("inventory: frame on the first pack slot", m.frame(INV), PACK[0])
expect("right: the slot beside", (m.apply(("dpad", "right"), INV), m.frame(INV)), ([], PACK[1]))
expect("down: the slot below", (m.apply(("move_backward",), INV), m.frame(INV)), ([], PACK[3]))
m.apply(("dpad", "up"), INV)
expect("face tap: take it (a left click)", m.apply(("face_tap", 0, 0, "y"), INV), [("click", 206, 47, "left")])
m.look.usable = lambda rect: True
expect("... a book, potion...: used where it lies", m.apply(("face_tap", 0, 0, "y"), INV), [("click", 206, 47, "right")])
m.look.holding = lambda: True
expect("... with an item held: put there", m.apply(("face_tap", 0, 0, "y"), INV), [("click", 206, 47, "left")])
m.look = type(m.look)()
expect("B: closes the inventory", m.apply(("face_tap", 1, 0, "b"), INV), [("click", 248, 18, "left")])
expect("face hold: take it", m.apply(("face_hold", 1, 1, "a"), INV), [("press", 206, 47)])
m.release()
expect("R2: next character", m.apply(("r2",), INV), [("click", 306, 42, "left")])
expect("L2: previous", m.apply(("l2",), INV), [("click", 283, 42, "left")])
expect("L1: the page", m.apply(("strafe_left",), INV), [("click", 310, 157, "left")])
expect("Start: close (the header)", m.apply(("inventory",), INV), [("click", 248, 18, "left")])
for _ in range(8):
    m.apply(("dpad", "right"), INV)
expect("right from the pack: on into the body slots", m.frame(INV) in BODY + [PLATE, PREV, NEXT, CORNER], True)

expect("menu: no frame of ours (the game highlights)", m.frame(MENU), None)
expect("menu: the stick and D-pad are arrow keys", (m.apply(("move_backward",), MENU), m.apply(("dpad", "up"), MENU)),
       ([("key", "down")], [("key", "up")]))
expect("A / Start: Enter", (m.apply(("face_tap", 1, 1, "a"), MENU), m.apply(("inventory",), MENU)),
       ([("key", "return")], [("key", "return")]))
expect("B / Back: Esc", (m.apply(("face_tap", 1, 0, "b"), MENU), m.apply(("escape",), MENU)),
       ([("key", "escape")], [("key", "escape")]))
expect("X / Y in a menu: nothing", m.apply(("face_tap", 0, 0, "y"), MENU), [])

# (pad swap) L2+R2 held: the frame on a box, A right-clicks names, B lets go
import eob3_pad as P
m = P.Mapper()
rc = lambda i: [("click",) + P.centre(P.NAMES[i]) + ("right",)]
expect("swap: frame on the chosen box", (m.apply(("swap",), D), m.swap, m.frame(D)), ([], True, P.BOXES3[0]))
m.apply(("dpad", "right"), D)
expect("D-pad right: the next box", m.frame(D), P.BOXES3[1])
for d in ("down", "down", "down"):
    m.apply(("dpad", d), D, rows=[0, 1])
expect("rows not drawn skipped (no row 2)", m.frame(D), P.BOXES3[3])
expect("A: right-click the name", (m.apply(("face_tap", 1, 1, "a"), D), m.swap_first), (rc(3), 3))
m.apply(("dpad", "up"), D)
expect("second A: the other name, swap ends", (m.apply(("face_tap", 1, 1, "a"), D), m.swap), (rc(1), False))
m.apply(("swap",), D)
m.apply(("face_tap", 1, 1, "a"), D)
expect("B after one pick: that name again (EOB3 lets go), swap ends", (m.apply(("face_tap", 1, 0, "b"), D), m.swap), (rc(0), False))
m.apply(("swap",), D)
expect("Back before a pick: nothing sent, swap ends", (m.apply(("escape",), D), m.swap), ([], False))
m.apply(("swap",), D)
expect("other buttons wait while picking", (m.apply(("face_tap", 0, 0, "y"), D), m.apply(("move_forward",), D)), ([], []))
expect("the same box twice: two clicks, swap ends", (m.apply(("face_tap", 1, 1, "a"), D) + m.apply(("face_tap", 1, 1, "a"), D), m.swap),
       (rc(m.swap_at) * 2, False))
m.apply(("swap",), D)
m.apply(("face_tap", 1, 1, "a"), D)
first = m.swap_first
m.apply(("swap",), D)
expect("(final review) the chord again during a swap keeps the first pick", (m.swap, m.swap_first), (True, first))
m.apply(("escape",), D)
m.apply(("swap",), D)
expect("swap ignored outside the dungeon, and left there", (m.apply(("swap",), INV), m.apply(("dpad", "down"), MENU), m.swap),
       ([], [("key", "down")], False))

# (final review) the spell panel: its own screen, a frame stepped over its tabs, lines and ABORT
import eob3_pad as P
expect("the spell panel's region: the spells screen", m.screen([P.SPELLS]), "spells")
m = P.Mapper()
m.look.spells = lambda: (2, 2, 9, 0)                      # (level 3's tab, two spells on it)
expect("spells: the frame starts on the first line", m.frame("spells"), P.SPELL_LINES[0])
walk = []
for _ in range(3):
    m.apply(("dpad", "down"), "spells"); walk.append(m.frame("spells"))
expect("spells: down the memorised ones, ABORT SPELL, round", walk, [P.SPELL_LINES[1], P.SPELL_ABORT, P.SPELL_LINES[0]])
expect("spells: right / left, the next / previous level", (m.apply(("dpad", "right"), "spells"), m.apply(("turn_left",), "spells")),
       ([("click",) + P.centre(P.SPELL_TABS[3]) + ("left",)], [("click",) + P.centre(P.SPELL_TABS[1]) + ("left",)]))
expect("spells: A clicks the framed target", m.apply(("face_tap", 0, 0, "a"), "spells"), [("click",) + P.centre(m.frame("spells")) + ("left",)])
expect("spells: B / Back, ABORT SPELL", (m.apply(("face_tap", 1, 0, "b"), "spells"), m.apply(("escape",), "spells")),
       ([("click",) + P.centre(P.SPELL_ABORT) + ("left",)],) * 2)
expect("spells: the stick doesn't walk", m.apply(("move_forward",), "spells"), [])

# (play test 2) EOB3 asks for a character; the memorise page; flicks that know the floor
T = "target"
m = P.Mapper()
expect("target: the frame on the first box", m.frame(T), P.BOXES3[0])
m.apply(("dpad", "right"), T); m.apply(("move_backward",), T)
expect("target: moved to the fourth; A picks the portrait", (m.frame(T), m.apply(("face_tap", 1, 1, "a"), T)),
       (P.BOXES3[3], [("click",) + P.centre(P.PORTRAITS[3]) + ("left",)]))
expect("target: B cancels", m.apply(("face_tap", 1, 0, "b"), T), [("key", "escape")])
m.look.spell_page = lambda: True
expect("memorise: A adds, X takes away", (m.apply(("face_tap", 1, 1, "a"), MENU), m.apply(("face_tap", 0, 1, "x"), MENU)),
       ([("move", 10, 199), ("key", "return")], [("move", 26, 199), ("key", "return")]))
m.look.save_name = lambda: "Level 3 30 Dec 18:12"
expect("naming a save, nothing typed: a name, Enter", m.apply(("face_tap", 1, 1, "a"), MENU),
       [("text", "Level 3 30 Dec 18:12"), ("key", "return")])
m.look.camp_menu = lambda: True
expect("the camp: B breaks camp", m.apply(("face_tap", 1, 0, "b"), MENU), [("text", "b")])
fl = lambda way: m.apply(("flick", way), D)[0][1:3]
m.look.floor = lambda ahead, side: (ahead, side) in ((True, 1), (False, 1))
expect("flick right: the item ahead there; left: the wall", (fl("right"), fl("left")), (P.centre(P.FAR_RIGHT), P.centre(P.WALL_LEFT)))
expect("flick down: whichever side has something", fl("down"), P.centre(P.NEAR_RIGHT))
expect("flick up at a wall: the wall", fl("up"), P.centre(P.WALL))
m.look.open_ahead = lambda: True
expect("flick up, nothing there but an item: the item", fl("up"), P.centre(P.FAR_RIGHT))
m.look.holding = lambda: True
expect("an item held: left puts it ahead, up throws", (fl("left"), fl("up")), (P.centre(P.FAR_LEFT), P.centre(P.UP_RIGHT)))

# (final review) controllers survive the launcher's pygame.quit (the subsystem re-opened)
import pygame
import controllers
pygame.init()
controllers.shared()
pygame.quit()
pygame.init()
c2 = controllers.shared()
from controllers import _sdl_controller
expect("after pygame.quit/init: the controller subsystem on again",
       _sdl_controller is None or bool(_sdl_controller.get_init()), True)
pygame.quit()

# the scripts' live click regions
from aesop.events import EventSystem as Events


class Objs:
    list = [0] * 4000

    def lookup(self, i):
        return -1


ev = Events(Objs())
a = ev.assign_window(1, 10, 10, 20, 20)
b = ev.assign_window(2, 10, 10, 20, 20)
c = ev.assign_window(3, 50, 50, 60, 60)
d = ev.assign_window(4, 0, 0, 5, 5)
ev.notify(1, 1, 11, a)
ev.notify(2, 1, 13, b)
ev.notify(4, 1, 2, d)                          # (a mouse-move listener: not a click)
expect("live: listened windows, once each", ev.live_regions(), [(10, 10, 20, 20)])
print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
