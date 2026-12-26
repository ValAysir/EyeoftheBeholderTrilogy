"""The party's remarks on EOB1's levels 2-12 (games/eob1/speech_data.py): each at its place, by those who can say it, not
otherwise; and in a script's own run (the spinner, the sign, the dwarves and drow turned)."""
from _env import SRC, DATA, OUT  # (paths: see _env.py)
import os
import sys
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, SRC)
import games
from assets import load_level
from game import Game, Player, ON_ENTER
from party import CLASS_TYPES

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


games.select("eob1")
TEXT = {l.key: l.text for l in games.current().speech}
FIGHTER = next(i for i, t in enumerate(CLASS_TYPES) if t[0] == 0 and all(v < 0 for v in t[1:]))
of_class = lambda want: next(i for i, t in enumerate(CLASS_TYPES) if t[0] == want and all(v < 0 for v in t[1:]))


def make(level, x, y, facing=0, monsters=False, **who):
    g = Game(load_level(DATA, level), Player(x, y, facing), data_dir=DATA, load_graphics=False)
    if not monsters:
        for m in g.monsters.monsters:
            m.block, m.hp = 0, 0
    g.total_steps = 9
    for c in g.party:
        c.strength, c.dexterity, c.intelligence, c.wisdom = 16, 10, 10, 10
        c.cls, c.race_sex, c.hp, c.hp_max = FIGHTER, 0, 50, 50
    for k, v in who.items():
        setattr(g.party[1], k, v)
    return g


def run(g, ms=1600):
    heard = []
    last = g.chat
    for _ in range(ms // 50):
        g.update(50)
        if g.chat is not None and (last is None or g.chat[1] != last[1]):
            heard += [(g.chat[0], k) for k, t in TEXT.items() if t == g.chat[1]]
        last = g.chat
    return heard


keys = lambda heard: [k for _, k in heard]
AT = lambda x, y: y * 32 + x

# -- level 2
g = make(2, 19, 27, 0, dexterity=15)
g.run_script(AT(19, 27), ON_ENTER)
expect("2: the spinner turned them, and the nimble one noticed", (g.player.facing, run(g)), (1, [(1, "2-turned")]))
g = make(2, 19, 27)
g.run_script(AT(19, 27), ON_ENTER)
expect("2: ... nobody nimble", run(g), [])
run(g, 6000)
g.party[1].dexterity = 15
expect("2: ... nor long after", (run(g), g.speech_events), ([], {}))
g = make(2, 6, 18, 2, strength=12)
expect("2: before the sign: not till it's read", run(g), [])
g.run_script(AT(6, 19), 0x40)
expect("2: Death Section, read (strength 12)", run(g), [(1, "2-death")])
g = make(2, 6, 18, 2, strength=13)
g.run_script(AT(6, 19), 0x40)
expect("2: ... strength 13: nothing", run(g), [])
expect("2: the stone dagger, a mage", run(make(2, 13, 21, cls=of_class(1))), [(1, "2-dagger")])
expect("2: ... no mage", run(make(2, 13, 21)), [])

# -- level 3
expect("3: into the museum", keys(run(make(3, 11, 19, 2))), ["3-museum"])
expect("3: ... not outside it", keys(run(make(3, 11, 16, 2))), [])
g = make(3, 11, 19, 2)
g.flags[3] |= 1 << 4
expect("3: ... nor once they woke", keys(run(g)), [])
g = make(3, 6, 5, 1)
expect("3: the idol, its eye out", keys(run(g)), [])
for (x, y), side in (((7, 5), 3), ((11, 7), 0), ((5, 9), 2), ((9, 11), 1)):
    expect(f"3: an idol at ({x},{y})", g.level.face(x, y, side), 32)
g.flags[3] |= 1 << 19
expect("3: all four in: take them out?", keys(run(g)), ["3-eyes"])
g = make(3, 6, 5, 1)
g.flags[3] |= 1 << 19
g.flags[17] |= 1 << 3
expect("3: ... done already", keys(run(g)), [])

# -- level 4
g = make(4, 16, 13, cls=of_class(2))
g.party[1].levels[0] = 6
expect("4: spiders, a 6th level cleric", run(g), [(1, "4-spiders")])
g = make(4, 16, 20, cls=of_class(2))
g.party[1].levels[0] = 7
expect("4: ... 7th level: can neutralize", run(g), [])

# -- level 5
DWARF_M = 3 << 1
expect("5: a rune of passage, a dwarf", run(make(5, 23, 14, 1, race_sex=DWARF_M)), [(1, "5-rune")])
expect("5: ... no dwarf", run(make(5, 23, 14, 1)), [])
expect("5: ... looking away", run(make(5, 23, 14, 3, race_sex=DWARF_M)), [])
g = make(5, 17, 9, race_sex=DWARF_M)
expect("5: the camp before Armun", run(g), [])
g.flags[17] |= 0x8000
expect("5: ... after him", run(g), [(1, "5-kin")])
g = make(5, 16, 10, race_sex=DWARF_M)
g.flags[17] |= 0x8000
expect("5: ... not right beside him", run(g), [])
g = make(5, 17, 9, monsters=True, race_sex=DWARF_M)
g.said.add("5-kin")
run(g, 300)
g.mover.turn_friendly_hostile()
expect("5: the dwarves turned", run(g), [(1, "5-hostile")])
g = make(5, 17, 9, race_sex=DWARF_M)
g.flags[17] |= 0x40000 | 0x8000
expect("5: ... a game loaded after that: no news", run(g), [])

# -- level 6
g = make(6, 13, 16, 2, monsters=True)
egg = next(i for i, it in enumerate(g.items.items) if it.type == 49)
g.party[0].inventory[2] = egg
for m in g.monsters.monsters:
    if m.block != AT(13, 17):
        m.block, m.hp = 0, 0
    else:
        m.mode = 7
expect("6: the nest, guarded", keys(run(g)), [])
for m in g.monsters.monsters:
    m.block, m.hp = 0, 0
g.chat = None
expect("6: ... free, an egg in hand", keys(run(g)), ["6-nest"])
expect("6: ... no eggs found yet", keys(run(make(6, 13, 17))), [])
g = make(6, 26, 15)
run(g, 300)
g.flags[17] |= 0x1000000
expect("6: the robed figure has spoken", keys(run(g)), ["6-wand"])

# -- level 7
g = make(7, 1, 19)
run(g, 300)
g.flags[17] |= 0x8400000
expect("7: the patrol attacked", keys(run(g)), ["7-hostile"])
g = make(7, 5, 5, monsters=True)
run(g, 300)
g.mover.turn_friendly_hostile()
expect("7: ... or a drow struck", keys(run(g)), ["7-hostile"])

# -- level 11
import journal
def with_journal(g, *facts):
    if g.journal is None:
        g.journal = journal.Journal()
    for f in facts:
        g.journal.note(f)
    return g


expect("11: the lever room, Shindia heard out", keys(run(with_journal(make(11, 24, 9), "potion_told"))), ["11-place"])
expect("11: ... not heard", keys(run(with_journal(make(11, 24, 9)))), [])
expect("11: the levers' end, intelligence 18", run(with_journal(make(11, 24, 16, intelligence=18))), [(1, "11-levers")])
expect("11: ... 17", run(with_journal(make(11, 24, 16, intelligence=17))), [])
g = make(11, 24, 16)
for y in range(9, 17):                   # (the special quest: the second and seventh levers unlike the others, and a scroll)
    faces = list(g.level.faces[y][25])
    faces[3] = 43 if y in (10, 15) else 44
    g.level.faces[y][25] = tuple(faces)
scroll = next(i for i, it in enumerate(g.items.items) if it.type == 34 and it.level != 11)
g.items.items[scroll].level = 11
g.items.place(scroll, AT(24, 17), 8)
g.run_script(AT(25, 12), 0x40)         # (looked at only as a lever is pulled: one off the pattern, and back)
expect("11: (one lever off: not yet)", bool(g.flags[17] >> 11 & 1), False)
g.run_script(AT(25, 12), 0x40)
expect("11: (what they say is so: the special quest)", bool(g.flags[17] >> 11 & 1), True)
g = with_journal(make(11, 24, 16), "potion_told")
potion = next(i for i in g.items.ring(AT(24, 17)) if g.items.items[i].type == 6)
g.items.take(AT(24, 17), 0, potion)
g.party[2].inventory[5] = potion
expect("11: the potion taken (and no longer 'nearby')", keys(run(g, 12000)), ["11-potion"])

# -- level 12
expect("12: the pedestals, intelligence 17", run(make(12, 8, 15, 3, intelligence=17)), [(1, "12-pedestals")])
expect("12: ... 16", run(make(12, 8, 15, 3, intelligence=16)), [])
expect("12: before Xanathar's door", keys(run(make(12, 26, 7, 1))), ["12-boss"])
g = make(12, 26, 7, 1)
g.flags[17] |= 0x2000000
expect("12: ... met already", keys(run(g)), [])

# -- everyone who can has their turn
who = set()
for n in range(60):
    g = make(12, 26, 7, 1)
    who.update(i for i, _k in run(g, 1300))
expect("anyone may say it: over sixty games, all of them", who, {i for i, c in enumerate(g.party) if c.present})
who = set()
for n in range(60):
    g = make(12, 8, 15, 3, intelligence=17)
    g.party[3].intelligence = 18
    who.update(i for i, _k in run(g, 1300))
expect("two can: both do", who, {1, 3})
expect("no two lines share a key", len(TEXT), len(games.current().speech))
print("FAILS:", fails)
sys.exit(1 if fails else 0)
