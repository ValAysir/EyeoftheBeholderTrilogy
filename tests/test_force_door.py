"""Stuck doors (clickedDoorPry): the strongest conscious member tries to
force one; a d20 under the chance for their strength opens it for good;
otherwise "tries ... and fails"; with nobody able, "Nobody is able"."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys
sys.path.insert(0, SRC)
import game as GM
from game import DELTAS, Game, Player, turn
from assets import load_level

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


lv = load_level(DATA, 2)
doors = [(x, y, s) for y in range(32) for x in range(32) for s in range(4)
         if lv.special_types[lv.face(x, y, s)] == GM.SPECIAL_PRY]
expect("level 2 has stuck doors", len(doors) > 0, True)
x, y, s = doors[0]
dx, dy = DELTAS[s]


def fresh(roll):
    g = Game(load_level(DATA, 2), Player(x + dx, y + dy, turn(s, 2)), data_dir=DATA)
    g.monsters.monsters.clear()
    import rules
    g._roll = rules.roll_dice
    rules.roll_dice = lambda rng, n, p, inc=0: roll
    return g


import rules
real = rules.roll_dice
g = fresh(1)
g.use_ahead()
for _ in range(40):
    g.update(55)
expect("a low roll: forced (and experience for it - our addition)", g.messages[-2:],
       [GM.MSG_FORCED, GM.MSG_AWARD.format(GM.XP_FORCE_DOOR * g.level_number // 4)])
expect("... open, and stays a door", (g.level.passable(x, y, s), GM.SPECIAL_PRY in
       (g.level.special_types[g.level.face(x, y, s)],)), (True, False))
g = fresh(20)
g.use_ahead()
expect("a high roll: fails", (g.messages[-1:], g.level.passable(x, y, s)), ([GM.MSG_FORCE_FAILED], False))

expect("strength 18 needs under 12", GM.FORCE_DOOR_CHANCE[18], 12)
g = fresh(1)
for c in g.party:
    c.hp = 0
g.use_ahead()
expect("nobody conscious: nobody is able", g.messages[-1:], [GM.MSG_NO_FORCE])
rules.roll_dice = real
sys.exit(1 if fails else 0)
