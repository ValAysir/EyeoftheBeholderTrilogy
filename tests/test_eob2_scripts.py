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

"""EOB2's level scripts (trilogy build, step E3): the interpreter choosing EOB2's
commands by the game's rules, reading every EOB2 script, each EOB2 command on a
fake host, and the game as EOB2's host. Parts needing EOB2's data skip without
EOB2_DATA."""
from _env import SRC, DATA, OUT, DATA2  # (paths: see _env.py)
import sys

import games
import script as S

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


class Host:
    """A fake host: records what the script asks for."""

    def __init__(self):
        self.notes, self.shown, self.flags = [], [], [0] * 18
        self.level_number = 1

    def note(self, text):
        self.notes.append(text)

    def show(self, text, colour=None):
        self.shown.append(text)


def b(*vals):
    """Script bytes from signed values."""
    return bytes(v & 0xFF for v in vals)


# --- Task 1: the command set follows the game's rules
games.select("eob2")
try:
    h = Host()
    h.wait_ticks = lambda t: setattr(h, "waited", t)
    r = S.ScriptRunner(h, b(-27, 3, 0, -15), {5: (0xF8, 0)})
    expect("EOB2 runner has EOB2's rules", r.rules.script_v2, True)
    r.run(5, 1)
    expect("EOB2: -27 (delay) is a command", getattr(h, "waited", None), 3)
finally:
    games.select("eob1")
h = Host()
r = S.ScriptRunner(h, b(-27, 3, 0, -15), {5: (0xF8, 0)})
r.run(5, 1)
expect("EOB1: -27 isn't a command (skipped)", [n for n in h.notes if "delay" in n], [])

# --- Task 2: reading scripts
import hashlib
import assets
out = []
for n in range(1, 13):
    i = assets.load_level_info(DATA, n)
    starts = sorted(o for _f, o in i.triggers.values())
    for blk, (f, o) in sorted(i.triggers.items()):
        later = [x for x in starts if x > o]
        out.append((n, blk, S.decode(bytes(i.script), o, later[0] if later else len(i.script))))
expect("EOB1: decode gives the same ops as before E3", (hashlib.sha1(repr(out).encode()).hexdigest(), len(out)),
       ("d3f841efe3eda40ae50a406447e644e3824e0777", 871))

expect("string_at: 0xFFFF is no string (review focus 2)", S.string_at(b"\x04\x00ab\0cd\0", 0xFFFF), None)
expect("string_at: index 1", S.string_at(b"\x04\x00ab\0cd\0", 1), "cd")
expect("string_at: past the table is empty (review focus 2)", S.string_at(b"\x04\x00ab\0cd\0", 9), "")

if DATA2:
    games.select("eob2")
    try:
        problems = []
        for n in range(1, 17):
            info = assets.load_level_info(DATA2, n)
            data = bytes(info.script)
            table = int.from_bytes(data[0:2], "little")
            ops, error = S.walk(data, 2, table, v2=True)
            if error:
                problems.append((n, "unreadable", error))
            starts = {pos for pos, _op, _d, _j in ops}
            ends = {table, len(data)}
            for blk, (_f, o) in info.triggers.items():
                if o not in starts:
                    problems.append((n, "trigger", blk, o))
            for pos, op, detail, jumps in ops:
                for t in jumps:
                    if t not in starts and t not in ends:
                        problems.append((n, "jump", pos, op, t))
                count = data[table:].count(b"\0")             # (the table holds empty strings too)
                for idx in S.string_indexes(op, detail):
                    if idx != 0xFFFF and idx >= count:
                        problems.append((n, "string", pos, idx))
        expect("every EOB2 script reads cleanly: triggers, jumps and strings land", problems[:8], [])
    finally:
        games.select("eob1")
else:
    print("skip: EOB2_DATA not set")

# --- Task 3: EOB2's commands, on a fake host
from types import SimpleNamespace
from party import Character
import rules as R


def script(cmds, strings=()):
    """An EOB2 script: the string table's place, the commands (from 2), the strings."""
    body = b(*cmds)
    table = 2 + len(body)
    return table.to_bytes(2, "little") + body + b"".join(x.encode() + b"\0" for x in strings)


class Host2(Host):
    def __init__(self, party=None):
        super().__init__()
        self.party = party if party is not None else [Character(flags=1, name="Ann", hp=10, hp_max=10)]
        self.player = SimpleNamespace(x=3, y=2, facing=1)
        self.items, self.hand, self.flying = None, 0, []
        self.changed, self.sets, self.paused = [], [], []
        self.level = SimpleNamespace(sub=0)

    def change_level(self, *args):
        self.changed.append(args)

    def load_monster_set(self, *args):
        self.sets.append(args)

    def set_hand(self, item):
        self.hand = item

    def pause_script(self, kind, arg, resume):
        self.paused.append((kind, arg, resume))
        return True


def run2(cmds, strings=(), host=None, event=1):
    games.select("eob2")
    try:
        host = host or Host2()
        r = S.ScriptRunner(host, script(cmds, strings), {9: (0xF8, 2)})
        r.run(9, event)
        return host, r
    finally:
        games.select("eob1")


SET_G0 = (-9, -16, 0)                    # set global flag 0: the "true" path
def cond(tokens, host=None):
    """Run `if tokens` -> set global flag 0; True if the condition held."""
    body = [-18] + list(tokens) + [-18]
    false_at = 2 + len(body) + 2 + len(SET_G0) + 1          # past the true path's end
    host, _r = run2(body + [false_at & 0xFF, false_at >> 8] + list(SET_G0) + [-15, -15], host=host)
    return bool(host.flags[17] & 1)


h, _ = run2([-8, 0, 0, 15, 0, -15], ["Hello %s"])
expect("message: the string, %s the one able to act", h.shown, ["Hello Ann"])
h, _ = run2([-8, 0, 0, 15, 0, -15], ["Hello %s"], Host2([Character(flags=1, name="Bo", hp=-10)] * 6))
expect("message: everyone dead - no name, no hang (review focus 1)", h.shown, ["Hello "])
h, _ = run2([-8, 1, 0, 15, 0, -8, 0xFF, 0xFF, 15, 0, -15], ["a", "b"])
expect("message: index 1; 0xFFFF shows nothing", h.shown, ["b", ""])

calls = []
orig = R.calc_and_inflict_damage
R.calc_and_inflict_damage = lambda g, ci, *a: calls.append((ci,) + a)
try:
    run2([-13, 0, 2, 6, 1, 3, 4, 5, -15])
    expect("damage: 7 bytes; flags and saving throw passed", calls, [(0, 2, 6, 1, 3, 4, 5)])
    calls.clear()
    run2([-13, -1, 1, 4, 0, 0, 5, 1, -15], host=Host2([Character(flags=1)] * 3))
    expect("damage: -1 means each character", [c[0] for c in calls], [0, 1, 2])
finally:
    R.calc_and_inflict_damage = orig

expect("if: literals and ==", cond([-46, 5, 0, -46, 5, 0, -1]), True)
expect("if: literals and != (false)", cond([-46, 5, 0, -46, 5, 0, -2]), False)
expect("if: facing (1)", cond([-19, -46, 1, 0, -1]), True)
hf = Host2(); hf.flags[1] = 1 << 3
expect("if: level flag 3", cond([-17, 3], hf), True)
hf = Host2(); hf.flags[17] = 1 << 4
expect("if: global flag 4", cond([-16, 4], hf), True)
expect("if: how many can act (1)", cond([-24, -46, 1, 0, -1]), True)
expect("if: the party on block 67", cond([-15, 0, 67, 0]), True)
expect("if: the event (1)", cond([-32, -46, 1, 0, -1]), True)
hr = Host2([Character(flags=1, name="Elf", race_sex=2, hp=5)] + [Character()] * 5)
h, _ = run2([-18, -35, 1, -18, 10, 0, -8, 0, 0, 15, 0, -15], ["%s steps up"], hr)
expect("if: race 1 picks that character for the message", h.shown, ["Elf steps up"])

h, r = run2([-20, -27, 7, 1, 0x2A, 0x01, 0xFF] + list(SET_G0) + [-15])
expect("change level: level 7 sub 1, block 298, facing kept", h.changed, [(7, 298, None, 1)])
expect("... and the script stops (review focus 4)", h.flags[17] & 1, 0)
h, _ = run2([-20, 0, 2, 1] + list(b"SPIDER".ljust(13, b"\0")) + list(SET_G0) + [-15])
expect("monster set: slot 1, its name and layout; 16 bytes", (h.sets, h.flags[17] & 1), ([(1, "SPIDER", 2)], 1))

hw = Host2(); waits, draws = [], []
hw.wait_ticks, hw.redraw = waits.append, lambda: draws.append(1)
run2([-27, 4, 0, -28, -15], host=hw)
expect("delay and draw scene", (waits, draws), ([4], [1]))

h, r = run2([-29, -40, 7, 0, 0, 0, 1, 0, 0xFF, 0xFF, -18, -28, -46, 2, 0, -1, -18, 23, 0] + list(SET_G0) + [-15, -15],
            ["Yes", "No"])
kind, arg, resume = h.paused[0]
expect("dialogue: a choice waits, with its text and buttons", (kind, arg), ("dialogue", ("choice", (7, ["Yes", "No"]))))
games.select("eob2")
resume(2)
games.select("eob1")
expect("... and the answer (2) is the dialogue result", h.flags[17] & 1, 1)
h, _ = run2([-29, -45] + list(b"OTTO".ljust(13, b"\0")) + [1, 8, 0, 16, 0, 2, 0, -15])
expect("dialogue: a picture", h.paused[0][:2], ("dialogue", ("picture", ("OTTO", 1, 8, 16, 2))))
h, _ = run2([-30, 3, 0, -15])
expect("special event 3 waits", h.paused[0][:2], ("special", 3))
hs = Host2()
hs.started = []
hs.start_sequence = lambda kind, then=None: hs.started.append(kind) or True
h, _ = run2([-26, 5, -26, -3] + list(SET_G0) + [-15], host=hs)
expect("sequences: -3 is the finale (E8: no xdeath, no note) and stops the script; 5 is unknown",
       (len(h.notes), h.started, h.flags[17] & 1), (1, ["finale"], 0))

if DATA2:
    from items import load_items
    games.select("eob2")
    try:
        world = load_items(DATA2)
        world.enter_level(1)
        hi = Host2(); hi.items, hi.level_number = world, 1
        tmpl = next(i for i, it in enumerate(world.items) if i and it.block)
        before = sum(1 for it in world.items if it.block)
        h, _ = run2([-22, tmpl & 0xFF, tmpl >> 8, 0xFF, 0xFF, 0, 1, 42, -15], host=hi)
        expect("create item: into the empty hand, with its value", (bool(hi.hand), world.items[hi.hand].value), (True, 42))
        h, _ = run2([-22, tmpl & 0xFF, tmpl >> 8, 0xFE, 0xFF, 0, 0, -15], host=hi)
        expect("create item 0xFFFE: onto the party's square", world.count(2 * 32 + 3) >= 1, True)
        blk = next(b_ for b_ in world.queues if world.queues[b_])
        n = world.count(blk)
        h, _ = run2([-6, -11, -21, blk & 0xFF, blk >> 8, 0, 5, 100, 0, -15], host=hi)
        moved = [i for i, it in enumerate(world.items) if it.level == 5 and it.block == 100]
        expect("move: items to another level", (len(moved) >= n, world.count(blk)), (True, 0))
    finally:
        games.select("eob1")

# --- Task 4: the game hosts EOB2's levels
if DATA2:
    import random as _random
    from game import Game, find_start, TICK_MS
    from scene import SceneBuilder
    games.select("eob2")
    try:
        bad = []
        for n in range(1, 17):
            for sub in range(len(assets.load_level_infos(DATA2, n))):
                try:
                    lvl = assets.load_level(DATA2, n, sub)
                    g = Game(lvl, find_start(lvl, n), data_dir=DATA2, load_graphics=True)
                    view = SceneBuilder(g.level, g.gfx, g.item_gfx, g).render(g.player.x, g.player.y, g.player.facing)
                    for _ in range(20):
                        g.update(55)
                    if not any(view):
                        bad.append((n, sub, "empty view"))
                except Exception as e:
                    bad.append((n, sub, repr(e)[:120]))
        expect("a Game on every EOB2 level and sub-level: made, drawn, 20 updates", bad, [])

        g = Game(assets.load_level(DATA2, 1, 0), find_start(assets.load_level(DATA2, 1, 0), 1), data_dir=DATA2,
                 load_graphics=True)
        x, y = g.player.x, g.player.y
        g.level.set_face(x, y, 0, 77)
        facing = g.player.facing
        g.change_level(1, y * 32 + x, None, 1)
        expect("sub-level 1 of the same level keeps its changed wall (review focus 3)",
               (g.level.sub, g.level.face(x, y, 0), g.player.facing), (1, 77, facing))
        expect("... and has its own monster sheet", "SPIDER" in (g.monster_gfx.shapes[0].key or ""), True)

        g.load_monster_set(1, "SPIDER", 2)
        expect("load_monster_set: the sheet into slot 1 (loadMonsterShapes)",
               "SPIDER" in (g.monster_gfx.shapes[18].key or ""), True)

        lvl4 = assets.load_level(DATA2, 4, 0)
        g = Game(lvl4, find_start(lvl4, 4), data_dir=DATA2)
        ran = []
        g.run_script = lambda block, event: ran.append((block, event))
        limit = 180 * 18 * TICK_MS
        t = 0
        while t + 1000 < limit:
            g.update(1000); t += 1000
        expect("level 4's timer: not before 180 x 18 ticks", [r for r in ran if r[0] == 437], [])
        g.update(limit - t + 10)
        expect("... then block 437's script, event 0x80", (437, 0x80) in ran, True)
    finally:
        games.select("eob1")

# --- Task 5: dialogues and special events in the game
if DATA2:
    from camp import Event
    from scene import SceneBuilder
    import rules as RR
    games.select("eob2")
    try:
        lvl4 = assets.load_level(DATA2, 4, 0)

        def game4():
            g = Game(lvl4, find_start(lvl4, 4), data_dir=DATA2, load_graphics=True)
            for c in g.party:
                if c.present:
                    c.hp = c.hp_max = max(c.hp_max, 5)
            return g

        def run_on(g, cmds, strings=()):
            r = S.ScriptRunner(g, script(cmds, strings), {9: (0xF8, 2)})
            g.runner = r
            r.run(9, 0x80)
            return r

        def click(g, n):
            label, (x, y, w, h) = g.camp.ctx.buttons[n]
            g.camp_event("click", (x + 2, y + 2))

        g = game4()
        g.inventory_char = 0
        pic = list(b"SOUT1".ljust(13, b"\0")) + [0, 0, 0, 0, 0, 0, 0]
        r = run_on(g, [-29, -43, -29, -45] + pic + [-29, -42, -29, -40, 14, 0, 0, 0, 1, 0, 0xFF, 0xFF,
                      -18, -28, -46, 1, 0, -1, -18, 40, 0] + list(SET_G0) + [-29, -44, -15, -29, -44, -15],
                   ["Yes", "No"])
        expect("dialogue: the script waits on a choice", g.camp is not None and bool(getattr(g.camp, "ctx", None)), True)
        expect("... the inventory closed (review focus 5)", g.inventory_char, None)
        page = g.camp.ctx.scene.pages[0]
        expect("... the picture drawn in its frame", any(page[r_ * 320 + 40] for r_ in range(10, 100)), True)
        click(g, 0)
        expect("... the first button: result 1, the script carried on", (r.dialogue_result, g.flags[17] & 1), (1, 1))
        g.update(55)
        expect("... and the dialogue is closed after -44", getattr(g, "script_dialogue", None), None)
        SceneBuilder(g.level, g.gfx, g.item_gfx, g)                 # (the view is still drawable)

        # special event 1: choose a character (charSelectDialogue)
        g = game4()
        r = run_on(g, [-30, 1, 0, -15])
        names = [label for label, _rect in g.camp.ctx.buttons]
        expect("special 1: a button per character able to act, then ABORT",
               names, [c.name for c in g.party if RR.test_character(c, 3)] + ["ABORT"])
        click(g, 1)
        expect("... the second character's place", r.dialogue_result, 1)

        # special event 2: a level gained (characterLevelGain), for the character the result names
        g = game4()
        before = list(g.party[1].levels)
        r = run_on(g, [-9, -28, -30, 2, 0, -15])          # (-9 -28 sets the dialogue result to 1)
        after = g.party[1].levels
        expect("special 2: character 1 gains at least a level in each class (a multi-class's shared"
               " experience can carry one class two levels, as characterLevelGain does)",
               all(a - b_ >= 1 for a, b_ in zip(after, before) if b_) and any(after) , True)

        # special event 5: the party gives up items of type 46, values 5 and 6
        g = game4()
        tmpl = next((i for i, it in enumerate(g.items.items) if i and it.type == 46), 0)
        if tmpl:
            a, b2 = g.items.duplicate(tmpl), g.items.duplicate(tmpl)
            g.items.items[a].value, g.items.items[b2].value = 5, 6
            g.party[0].inventory[2], g.party[0].inventory[3] = a, b2
            run_on(g, [-30, 5, 0, -15])
            expect("special 5: items of type 46 with values 5 and 6 taken", g.party[0].inventory[2:4], [0, 0])
        g = game4()
        notes_before = set(g._notes)
        run_on(g, [-30, 4, 0, -30, 3, 0, -15])
        import scriptdialog as _SD
        expect("special 4 (and 3 after it) wait in a dialog, nothing noted (E6: test_eob2_npcs)",
               (isinstance(g.camp, _SD.ScriptDialog), len(set(g._notes) - notes_before)), (True, 0))
    finally:
        games.select("eob1")

# --- Task 6 (found by the stress test): EOB2's replaceMonster (DarkMoonEngine::replaceMonster)
if DATA2:
    games.select("eob2")
    try:
        lvl = assets.load_level(DATA2, 2, 0)
        g = Game(lvl, find_start(lvl, 2), data_dir=DATA2)
        typ = sorted(lvl.info.monster_props)[0]
        here = g.player.y * 32 + g.player.x
        target = next(y * 32 + x for y in range(32) for x in range(32)
                      if g.level.passable(x, y, 0) and y * 32 + x != here and not g.monsters.count(y * 32 + x))
        g.mover.replace_monster(1, target, 4, 2, typ, 0, 0, 0, 0, 0)
        made = [m for m in g.monsters.monsters if m.block == target]
        expect("replaceMonster: made with the level's own type", [(m.type, m.pos, m.kind.size) for m in made],
               [(typ, 4, lvl.info.monster_props[typ].u30)])
        g.mover.replace_monster(1, target, 1, 2, typ, 0, 0, 0, 0, 0)
        expect("... a square with a monster in its middle takes no more", g.monsters.count(target), 1)
        g.mover.replace_monster(1, here, 1, 2, typ, 0, 0, 0, 0, 0)
        expect("... nor the party's square", g.monsters.count(here), 0)
        g.mover.replace_monster(1, target + 1, 1, 2, 250, 0, 0, 0, 0, 0)
        expect("... nor a type the level doesn't define", g.monsters.count(target + 1), 0)
    finally:
        games.select("eob1")

print("FAILS:", fails)
sys.exit(1 if fails else 0)
