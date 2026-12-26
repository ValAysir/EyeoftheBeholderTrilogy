"""Camp > Game Options > Quit Game, Yes: back to the main menu (the
game's menu_request); No: the game goes on."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys
sys.path.insert(0, SRC)
import camp
from game import Game, Player
from assets import load_level

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


def press(g, label):
    for _ in range(3):
        g.update(55)
    b = next(b for b in g.camp.view.buttons if b.label.strip().lower().startswith(label.lower()))
    g.camp_event("click", (b.rect[0] + 3, b.rect[1] + 3))
    for _ in range(3):
        g.update(55)


for answer, want in (("yes", True), ("no", False)):
    g = Game(load_level(DATA, 1), Player(10, 15, 0), data_dir=DATA)
    g.monsters.monsters.clear()
    g.open_camp()
    press(g, "Game Options")
    press(g, "Quit Game")
    press(g, answer)
    expect(f"quit, {answer}: back to the menu?", g.menu_request, want)
sys.exit(1 if fails else 0)
