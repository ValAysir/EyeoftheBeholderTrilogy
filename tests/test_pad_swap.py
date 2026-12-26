"""(our addition) The pad's swap, all three games: L2/R2 act when let go; both held 2 s give
("swap",) (gamepad.Pad); EOB1/2's pick mode on the target highlight and the swap's log lines
(gamepad.apply, actions.name_clicked)."""
from _env import SRC  # (paths: see _env.py)
import sys
sys.path.insert(0, SRC)
from gamepad import Pad, SWAP_HOLD_MS

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL") + " " + label, got, "" if ok else f"(wanted {want!r})")


p = Pad()
p.axis("lefttrigger", 0.9)
a = p.tick(0)
p.axis("lefttrigger", 0.0)
expect("single trigger fires on release (L2)", (a, p.tick(0)), ([], [("l2",)]))
p.axis("righttrigger", 0.9)
a = p.tick(0)
p.axis("righttrigger", 0.0)
expect("single trigger fires on release (R2)", (a, p.tick(0)), ([], [("r2",)]))

p = Pad()
p.axis("lefttrigger", 1.0); p.axis("righttrigger", 1.0)
got = [p.tick(SWAP_HOLD_MS - 1), p.tick(1), p.tick(500)]
p.axis("lefttrigger", 0.0); p.axis("righttrigger", 0.0)
got.append(p.tick(0))
expect("chord: swap after 2 s, once, nothing on release", got, [[], [("swap",)], [], []])

p = Pad()
p.axis("lefttrigger", 1.0); p.axis("righttrigger", 1.0)
p.tick(1000)
p.axis("lefttrigger", 0.0); p.axis("righttrigger", 0.0)
expect("chord released early: nothing", p.tick(0), [])

p = Pad()
p.axis("lefttrigger", 1.0)
a = p.tick(3000)
p.axis("righttrigger", 1.0)
expect("chord counts from the second trigger", (a, p.tick(SWAP_HOLD_MS - 1), p.tick(1)), ([], [], [("swap",)]))

p = Pad()
p.axis("lefttrigger", 1.0); p.axis("righttrigger", 1.0)
p.tick(1000)
p.release_all()
expect("unplugged mid-chord: nothing", (p.tick(2000), p.tick(0)), ([], []))
# --- EOB1 (and EOB2): the swap in a game ----------------------------------------------------
from _env import DATA, DATA2  # noqa: E402
import gamepad  # noqa: E402
import actions  # noqa: E402
from game import Game, Player  # noqa: E402
from assets import load_level  # noqa: E402


def a_game(data):
    lv = load_level(data, 1)
    for y in range(3, 31):
        for x in range(1, 31):
            if all(lv.faces[y][x][f] == 0 for f in range(4)):
                g = Game(lv, Player(x, y, 2), data_dir=data)
                g.monsters.monsters.clear()
                return g


g = a_game(DATA)
names = [c.name for c in g.party]
actions.name_clicked(g, 0)
first = g.messages[-1]
actions.name_clicked(g, 1)
expect("mouse swap logs, and swaps", (first, g.messages[-1], [c.name for c in g.party[:2]]),
       (f"Swapping {names[0]}...", f"...with {names[1]}", [names[1], names[0]]))
n = len(g.messages)
actions.name_clicked(g, 0); actions.name_clicked(g, 0)
expect("same twice: one line, no swap state", (len(g.messages) - n, g.swapping), (1, None))


def pad_swap(g):
    """swap; A on box 0; D-pad right; A -> boxes 0 and 1 change places."""
    gamepad.apply(g, ("swap",))
    mode = (g.pad_swap, g.pad_target)
    gamepad.apply(g, ("face_tap", 1, 1, "a"))
    picked = g.swapping
    gamepad.apply(g, ("dpad", "right"))
    gamepad.apply(g, ("face_tap", 1, 1, "a"))
    return mode, picked, (g.pad_swap, g.pad_target, g.swapping)


g = a_game(DATA)
names = [c.name for c in g.party]
mode, picked, after = pad_swap(g)
expect("pad swap: mode on box 0, A picks, D-pad + A swaps and ends",
       (mode, picked, after, [c.name for c in g.party[:2]], g.messages[-1]),
       ((True, 0), 0, (False, None, None), [names[1], names[0]], f"...with {names[1]}"))
gamepad.apply(g, ("swap",))
expect("the highlight shown in swap mode", gamepad.target_shown(g), 0)
gamepad.apply(g, ("face_tap", 1, 1, "a"))
n = len(g.messages)
gamepad.apply(g, ("escape",))
expect("B/Back after a pick cancels: no line, mode off",
       (g.swapping, len(g.messages) - n, g.pad_swap, gamepad.target_shown(g), g.camp), (None, 0, False, None, None))
g.party[3].flags &= ~1
gamepad.apply(g, ("swap",))
seen = set()
for d in ("right", "down", "left", "down", "right", "down", "right"):
    gamepad.apply(g, ("dpad", d))
    seen.add(g.pad_target)
expect("absent characters skipped", 3 in seen, False)
gamepad.apply(g, ("inventory",))
expect("inventory ends swap mode", g.pad_swap, False)

# (final review) the chord does nothing with the spellbook open; a swap finished or let go by
# the mouse or Esc ends the pad's swap mode too
g = a_game(DATA)
g.pad_row = 1
g.party[2].mage_spells[:3] = [1, 4, 1]
gamepad.apply(g, ("face_tap", 0, 1, "x"))
book_open = g.book is not None
gamepad.apply(g, ("swap",))
expect("chord ignored with the book open", (book_open, g.pad_swap), (True, False))
g = a_game(DATA)
gamepad.apply(g, ("swap",))
gamepad.apply(g, ("face_tap", 1, 1, "a"))
actions.name_clicked(g, 1)
expect("a mouse click finishing the swap ends pad swap mode", (g.pad_swap, gamepad.target_shown(g)), (False, None))
gamepad.apply(g, ("swap",))
gamepad.apply(g, ("face_tap", 1, 1, "a"))
g.escape()
expect("Esc after a pick ends pad swap mode", (g.swapping, g.pad_swap, g.camp), (None, False, None))

if DATA2:
    import games  # noqa: E402
    games.select("eob2")
    try:
        g2 = a_game(DATA2)
        n2 = [c.name for c in g2.party]
        pad_swap(g2)
        expect("EOB2 pad swap", [c.name for c in g2.party[:2]], [n2[1], n2[0]])
    finally:
        games.select("eob1")
print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
