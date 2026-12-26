"""(our fix) A script that turns what's flying through its square (command -24, -11): the Azure Tower's third level in
EOB2, where the plates in the middle room choose the pad a thrown item comes down on. It went on straight before, down
the corridor to the last pad."""
from _env import DATA, DATA2
import sys

import games
from script import ON_ENTER

if not DATA2:
    print("skip: no EOB2")
    sys.exit(0)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


games.select("eob2")
from assets import load_level
from game import Game, Player

PLATE = 36                                  # a plate that's down
g = Game(load_level(DATA2, 12), Player(19, 20, 0), data_dir=DATA2, load_graphics=False)
L = g.level
before = [row[:] for row in L.faces]
at = lambda x, y: L.faces[y][x][0]
stones = iter([i for i, it in enumerate(g.items.items) if i and it.type == 16 and 0 <= it.level])


def throw(x, y, facing, plate, side):
    g.player.x, g.player.y = plate
    g.run_script(plate[1] * 32 + plate[0], ON_ENTER)
    item = next(stones)
    it = g.items.items[item]
    if it.level == g.level_number and it.block > 0:
        g.items.take(it.block, 0, item)
    g.hand = item
    g.player.x, g.player.y, g.player.facing = x, y, facing
    g.throw_hand(side)
    for _ in range(40):
        g._step_flights()
    return it.block % 32, it.block // 32


for n, (x, y, facing, pads) in enumerate(((17, 19, 2, 15), (19, 15, 0, 21))):
    for k, row in enumerate((17, 15, 19)):
        plate = (18, 16 + (row - 15) // 2)
        expect(f"plate {plate}, thrown {'south' if facing == 2 else 'north'}: the pad", throw(x, y, facing, plate, k & 1), (pads, row))
        expect("... goes down", at(pads, row), PLATE)
expect("all six down", [at(x, y) for x in (15, 21) for y in (15, 17, 19)], [PLATE] * 6)
changed = [(x, y) for y in range(32) for x in range(32) if L.faces[y][x] != before[y][x]
           and not (15 <= x <= 21 and 15 <= y <= 19)]
expect("and something opens", bool(changed), True)
print("     ", [(c, before[c[1]][c[0]], L.faces[c[1]][c[0]]) for c in changed])

# only what's in the script's own square turns
class Host:                                 # noqa: E303
    pass


from script import ScriptRunner
r = object.__new__(ScriptRunner)
h = r.host = Host()
mk = lambda b, d: type("F", (), {"block": b, "direction": d})()
h.flying = [mk(5, 3), mk(6, 3)]
r.data, r.block = bytes((0xF5, 1)), 5
expect("two bytes read", r.op_turn(0), 2)
expect("only what's in the square", [f.direction for f in h.flying], [0, 3])
print("FAILS:", fails)
sys.exit(1 if fails else 0)
