"""The party's remarks in EOB1 (speech.py, games/eob1/speech_data.py), level 1's four lines: where, who, once, saved."""
from _env import SRC, DATA, OUT  # (paths: see _env.py)
import os
import sys
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, SRC)
import games
import saveload
import speech
from assets import load_level
from game import Game, Player

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


games.select("eob1")
_TEXT = {l.key: l.text for l in games.current().speech}
START, BONES, SECRET = (_TEXT[k] for k in ("1-start", "1-bones", "1-secret"))
SWITCH = _TEXT.get("1-switch")              # (the user took this line out: its checks only if it's back)


def make(x=10, y=15, facing=0, steps=1, wis=10, dex=10):
    g = Game(load_level(DATA, 1), Player(x, y, facing), data_dir=DATA, load_graphics=False)
    for m in g.monsters.monsters:
        m.block, m.hp = 0, 0
    g.total_steps = steps
    for c in g.party:
        c.wisdom, c.dexterity = wis, dex
    return g


def run(g, ms=1500):
    """Every line said in that time, with who said it."""
    heard = []
    last = g.chat
    for _ in range(ms // 50):
        g.update(50)
        if g.chat is not None and (last is None or g.chat[1] != last[1]):
            heard.append((g.chat[0], g.chat[1]))
        last = g.chat
    return heard


texts = lambda heard: [t for _, t in heard]

g = make(steps=0)
expect("nothing the very first moment", texts(run(g, 500)), [])
h = run(g)
expect("a new game: there's only one way to go", texts(h), [START])
expect("... logged with the speaker's name", g.messages[-1], f'{g.party[h[0][0]].name}: "{START}"')
g.chat = None
expect("... once", texts(run(g, 9000)), [])
expect("not in a game under way that comes by the start", texts(run(make(steps=5))), [])

# -- the bones
g = make(13, 14)
expect("the bones: nobody wise enough, nothing", texts(run(g)), [])
g.party[2].wisdom = 14
expect("... 14 isn't", texts(run(g)), [])
g.party[2].wisdom = 15
expect("... 15 is, from the square beside, and it's them", run(g), [(2, BONES)])
expect("... on the screen long enough to read (some of it gone by here)", g.chat[2] >= 65 * len(BONES) - 1300, True)
expect("on their square", texts(run(make(14, 14, wis=18))), [BONES])
expect("two squares off: not yet", texts(run(make(12, 15, wis=18))), [])
g = make(14, 14, wis=18)
bones = next(i for i in g.items.ring(14 * 32 + 14) if g.items.items[i].type == 33)
expect("(they are the halfling's)", g.items.name(bones), "Halfling Bones")
g.items.items[bones].type = 18
expect("already taken: nothing", texts(run(g)), [])
g = make(14, 14, wis=10)
g.party[1].wisdom = 17
g.party[1].hp = -3
expect("the wise one unconscious: nothing", texts(run(g)), [])

# -- the hidden buttons
for x, y in ((23, 12), (15, 19), (9, 21), (8, 23)):
    g = make(x, y)
    wall = next((f for f in range(4) for bx, by in [g.level.ahead(x, y, f)] if g.level.faces[by][bx][f ^ 2] == 60), None)
    expect(f"({x}, {y}) faces a hidden button", wall is not None, True)
    g.party[0].dexterity = 15
    expect("... the nimble one sees it", run(g), [(0, SWITCH)] if SWITCH else [])
g.chat = None
g.player.x, g.player.y = 15, 19
expect("... the first only", texts(run(g)), [])
expect("dexterity 14: nothing", texts(run(make(23, 12, dex=14))), [])
g = make(23, 12, 2, dex=18)
g.flags[1] |= 1 << 5
expect("one pressed already: nothing", texts(run(g)), [])

# -- the niche
expect("before the niche, looking at it", texts(run(make(12, 25, 0))), [SECRET])
expect("... looking away: nothing", texts(run(make(12, 25, 2))), [])
g = make(12, 25, 0)
g.flags[17] |= 2
expect("... the special quest done: nothing", texts(run(g)), [])

# -- it waits, it's kept
g = make(12, 25, 0)
g.inventory_char = 0
expect("the inventory open: it waits", texts(run(g)), [])
g.inventory_char = None
expect("... and is said after", texts(run(g)), [SECRET])
extras = saveload.extras_of(g)
g2 = make(12, 25, 0)
g2.said = set(extras["said"])
expect("kept in a save", (extras["said"], texts(run(g2))), (["1-secret"], []))
g = Game(load_level(DATA, 2), Player(12, 25, 0), data_dir=DATA, load_graphics=False)
expect("another level: nothing", texts(run(g)), [])
if os.environ.get("EOB2_DATA"):
    games.select("eob2")
    expect("EOB2 has only its own scripts' lines", games.current().speech, ())
    games.select("eob1")
print("FAILS:", fails)
sys.exit(1 if fails else 0)
