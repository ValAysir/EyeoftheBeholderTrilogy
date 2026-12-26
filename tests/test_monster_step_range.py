"""(our change, 15 Dec) A monster's movement sound only from nearby (within MONSTER_STEP_RANGE
squares, 4): EOB2's Silver Tower will-o'-wisps hummed from across the level, five times a second
(the original's walkMonsterNextStep plays it from up to 15 squares). Attack sounds and other
environmental sounds keep the original's range. Needs EOB2_DATA (EOB1 part: EOB_DATA)."""
from _env import SRC, DATA, DATA2  # (paths: see _env.py)
import os
import sys
sys.path.insert(0, SRC)
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL") + " " + label, got, "" if ok else f"(wanted {want!r})")


if not DATA2:
    print("skip: EOB2_DATA needed")
    sys.exit(0)

import games
import audio
import monsters
import assets as A
from game import Game, find_start

expect("the range is 4 squares", monsters.MONSTER_STEP_RANGE, 4)


def heard_turns(gid, data, n):
    """Each monster turning on the spot (a step that always succeeds): the movement sounds heard,
    as (distance, heard?)."""
    games.select(gid)
    lvl = A.load_level(data, n, 0) if gid == "eob2" else A.load_level(data, n)
    g = Game(lvl, find_start(lvl, n), data_dir=data)
    heard = []
    real = audio.env_sound
    audio.env_sound = lambda game, track, block: heard.append(block)
    try:
        party = g.player.y * 32 + g.player.x
        out = []
        for m in g.monsters.monsters:
            if m.hp <= 0 or not m.block or m.kind.sound_move <= 0:
                continue
            heard.clear()
            g.mover.next_step(m, -1, (m.dir + 1) & 3)
            out.append((audio._block_distance(party, m.block), bool(heard)))
        return out
    finally:
        audio.env_sound = real


for gid, data, n in (("eob2", DATA2, 9), ("eob1", DATA, 1)):
    if not data:
        continue
    res = heard_turns(gid, data, n)
    expect(f"{gid} level {n}: some monsters near and some far (the test sees both)",
           (any(d <= 4 for d, _ in res), any(d > 4 for d, _ in res)), (True, True))
    expect(f"{gid} level {n}: heard only within 4 squares", [(d, h) for d, h in res if h != (d <= 4)], [])
games.select("eob1")

print("FAILED" if fails else "all ok", fails)
sys.exit(1 if fails else 0)
