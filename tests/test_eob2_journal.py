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

"""(trilogy build) Step E11b: EOB2's journal - each game's content in its own
package, EOB2's side quests (Darkmoon's puzzles that set a task) and main
quests. The EOB2 parts skip without EOB2_DATA."""
from _env import SRC, DATA, OUT, DATA2  # (paths: see _env.py)
import sys

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if ok or len(repr(got)) < 300 else repr(got)[:300],
          "" if ok else f"(wanted {want!r})"[:400])


import games
import journal as J

# --- Task 1: the journal's content per game ----------------------------------------------------------

# EOB1's, as it was before E11b (pinned).
EOB1_SIDE_TITLES = ('The Guarded Niche', 'Daggers in Stone', 'The Watching Idols', 'Leave No Trace', 'The Pantry', 'The Nest', 'Three Keyholes', 'The Dart Traps', 'Through the Wall', 'The Drow Hoard', 'The Lever Room')
EOB1_MAIN_TITLES = ('Vanquish the Evil beneath Waterdeep', 'Lost Dwarves')

games.select("eob1")
content = getattr(games.current(), "journal", None)
expect("EOB1's journal content is games/eob1/journal_data", getattr(content, "__name__", None),
       "games.eob1.journal_data")
expect("EOB1's side and main quests unchanged",
       (tuple(q.title for q in getattr(content, "SIDE_QUESTS", ())),
        tuple(q.title for q in getattr(content, "MAIN_QUESTS", ()))), (EOB1_SIDE_TITLES, EOB1_MAIN_TITLES))
old = J.Journal.from_json({"side": [3, 5], "events": [], "seen": None})
flags = [0] * 18
flags[17] = 1 << 3
expect("an old EOB1 journal loads, quests by level (Review Focus 2)",
       (old.side_found, [(q.level, d) for q, d in old.side_quests(flags)]), ([3, 5], [(3, True), (5, False)]))

# --- Task 2: EOB2's side quests ---------------------------------------------------------------------

if DATA2:
    import assets as A
    from game import Game, find_start, ON_CLICK
    games.select("eob2")
    side = {q.id: q for q in J.SIDE_QUESTS}
    expect("EOB2's eight side quests", sorted(side),
           sorted(["graves", "bones", "eye", "thirst", "song", "tooth", "banners", "tentacle"]))
    SITES = {"graves": [(4, 145), (4, 147), (4, 208), (4, 213), (4, 244)], "bones": [(7, 495)], "eye": [(7, 321)],
             "thirst": [(8, 230)], "song": [(8, 466)], "tooth": [(12, 848), (13, 152)],
             "banners": [(13, 345), (15, 648)], "tentacle": [(15, 405), (15, 666)]}
    found_ok, far_ok = [], []
    for key, sites in SITES.items():
        for lv, b in sites:
            j = J.Journal()
            q = j.visit(lv, b % 32 + 2, b // 32)
            found_ok.append((key, lv, b, q is not None and q.id == key))
            fx, fy = b % 32 + 3, b // 32 + 3
            near = any(l2 == lv and abs(fx - b2 % 32) <= 2 and abs(fy - b2 // 32) <= 2 for l2, b2 in sites)
            got = J.Journal().visit(lv, fx, fy)
            far_ok.append((key, lv, b, (got is not None and got.id == key) == near))
    expect("each found within 2 squares of each of its sites", [f for f in found_ok if not f[3]], [])
    expect("... and not from 3 away", [f for f in far_ok if not f[3]], [])

    def flags_with(*sets):
        f = [0] * 18
        for i, bit in sets:
            f[i] |= 1 << bit
        return f

    FLAGGED = {"bones": [(7, 21)], "eye": [(7, 20)], "banners": [(13, 27), (15, 2)],
               "tentacle": [(15, 7)]}
    expect("flag-ticked quests: done with their flags, not without",
           {k: (J.done(flags_with(*v), side[k], ()), J.done(flags_with(), side[k], ())) for k, v in FLAGGED.items()},
           {k: (True, False) for k in FLAGGED})
    def game_at(n, sub, block):
        lv = A.load_level(DATA2, n, sub)
        g = Game(lv, find_start(lv, n), data_dir=DATA2)
        g.monsters.monsters.clear()
        return g

    g7 = game_at(7, 1, 495)
    g7.journal.visit(7, 495 % 32 + 1, 495 // 32)
    expect("on 7a the bones mouth is found too (Review Focus 5)", "bones" in g7.journal.side_found, True)

    # an original save: the tentacle already done - its entry comes ticked, one message at most
    g15 = game_at(15, 0, 405)
    g15.flags[15] |= 1 << 7
    g15.messages.clear()
    g15.journal.update(g15.flags)
    q = g15.journal.visit(15, 405 % 32 + 1, 405 // 32)
    msgs = g15.journal.update(g15.flags)
    expect("a done puzzle found later is written done, with no message storm (Review Focus 1)",
           (q is not None and q.id, [d for qq, d in g15.journal.side_quests(g15.flags) if qq.id == "tentacle"], len(msgs) <= 1),
           ("tentacle", [True], True))
    games.select("eob1")

# --- Task 3: EOB2's main quests ---------------------------------------------------------------------

if DATA2:
    games.select("eob2")

    def story(levels=(), events=()):
        j = J.Journal()
        j.events = {f"level:{n}" for n in levels} | set(events)
        # (the climbs and the story's own steps; the added ones are test_eob2_marks.py's)
        climbs = ("temple", "upper", "catacombs", "silver", "azure", "crimson", "dran")
        out = {}
        for q, _d, objs in j.quests([0] * 18):
            mine = [(o.key, od) for o, od in objs if o.key in climbs]
            total = [o for o in q.objectives if o.key in climbs]
            out[q.key] = (len(mine) == len(total) and all(od for _k, od in mine), mine)
        return out

    expect("EOB2's main quests in order", [q.title for q in J.MAIN_QUESTS],
           ["Answer Khelben's Summons", "The Temple of Darkmoon", "The Three Towers", "Defeat Dran"])
    expect("a fresh game: only Khelben's summons, the temple to find", story([4]),
           {"summons": (False, [("temple", False)])})
    s = story([4, 5])
    expect("in the temple: the summons answered, the temple's quest begun",
           (s["summons"], sorted(s)), ((True, [("temple", True)]), ["summons", "temple"]))
    expect("... the catacombs beneath it done once level 3 is reached",
           story([4, 5, 3])["temple"][1], [("upper", False), ("catacombs", True)])
    s = story([4, 5, 6, 1, 2, 3, 7])
    expect("the towers: the Silver Tower's added on reaching it", s["towers"], (False, [("silver", False)]))
    s = story([5, 6, 3, 7, 9, 10, 14, 15, 16])
    expect("all three towers climbed; Dran to face",
           (s["towers"], s["dran"]), ((True, [("silver", True), ("azure", True), ("crimson", True)]),
                                       (False, [("dran", False)])))
    expect("Dran defeated", story([16], ["dran"])["dran"], (True, [("dran", True)]))

    # the levels come from the game: where it is, and every level the save has a record of
    lv = A.load_level(DATA2, 5)
    g5 = Game(lv, find_start(lv, 5), data_dir=DATA2)
    g5.saved_levels[3] = [list(r) for r in lv.faces]
    g5.update_journal()
    expect("the game notes its level and the levels it has records of",
           sorted(e for e in g5.journal.events if e.startswith("level:")), ["level:3", "level:5"])
    games.select("eob1")

# --- E11b final review: the puzzles' own walls tick the flagless ones -------------------------------

if DATA2:
    games.select("eob2")
    side = {q.id: q for q in J.SIDE_QUESTS}

    def mk(n):
        lv = A.load_level(DATA2, n, 0)
        g = Game(lv, find_start(lv, n), data_dir=DATA2)
        g.monsters.monsters.clear()
        g.pause_script = lambda kind, arg, resume: (resume(None), True)[1]      # (answers at once)
        return g

    def ticked(g, key):
        g.update_journal()
        return J.done(g.flags, side[key], g.journal.events)

    g8 = mk(8)
    gift = next(i for i in range(1, len(g8.items.items)) if g8.items.items[i].type == 18)
    g8.hand = g8.items.duplicate(gift)
    g8.run_script(466, ON_CLICK)
    after_one = ticked(g8, "song")
    for _ in range(4):
        g8.hand = g8.items.duplicate(gift)
        g8.run_script(466, ON_CLICK)
    expect("the singing carving: not after one gift, done when it sings (the fifth)", (after_one, ticked(g8, "song")),
           (False, True))

    g8 = mk(8)
    drink = next(i for i in range(1, len(g8.items.items)) if g8.items.items[i].type == 39)
    other = next(i for i in range(1, len(g8.items.items)) if g8.items.items[i].type == 1)
    g8.hand = g8.items.duplicate(other)
    g8.run_script(230, ON_CLICK)
    wrong = ticked(g8, "thirst")
    g8.hand = g8.items.duplicate(drink)
    g8.run_script(230, ON_CLICK)
    expect("the thirsty carving: not for the wrong item, done when given a drink", (wrong, ticked(g8, "thirst")),
           (False, True))

    g13 = mk(13)
    g13.hand = 414
    g13.run_script(152, ON_CLICK)
    g13.hand = 0
    g13.run_script(152, ON_CLICK)                   # (the tooth snapped off again)
    g12 = mk(12)
    g12.flags, g12.journal = g13.flags, g13.journal
    before = ticked(g12, "tooth")
    g12.hand = 414
    g12.run_script(848, ON_CLICK)
    expect("the tooth in the natural order (13, taken back, then 12): done when it fits in 12",
           (before, ticked(g12, "tooth")), (False, True))

    g4 = mk(4)
    for n, b in enumerate((145, 147, 208, 213, 244)):
        y, x = b // 32, b % 32
        g4.level.faces[y][x] = tuple(61 if v == 60 else v for v in g4.level.faces[y][x])   # (dug, as the script leaves it)
        if n == 3:
            four = ticked(g4, "graves")
    expect("the graves: four dug open, the fifth done (from the graves themselves)", (four, ticked(g4, "graves")),
           (False, True))
    g4b = mk(5)
    g4b.saved_levels[4] = [list(r) for r in g4.level.faces]
    expect("... and from a save's record of level 4, elsewhere", ticked(g4b, "graves"), True)
    games.select("eob1")

print(f"\n{fails} failed")
sys.exit(1 if fails else 0)
