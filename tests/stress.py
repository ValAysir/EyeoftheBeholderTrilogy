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

"""Run every level script of a game on a fresh game, with every kind of event,
then let the world run a little (five updates): it must not fail.

    python stress.py [--game eob1|eob2] [--quick] [--fights | --spells]

--quick runs each trigger only with the events its flags allow, and the timer
event. (trilogy build) EOB2: every level and sub-level; a script dialogue's
question is answered with its first button, up to 20 times, so the script goes
on. Prints the runs, the errors and what scripts reported as not done.

--fights (trilogy build, step E4) instead fights each level's and sub-level's
first three monster groups: the party beside one, the front rank attacking,
300 updates, checking after each that no square holds monsters of two sizes
or more than it has room for (4 small, 2 medium, 1 big) - unless the level began so.

--spells (trilogy build, step E5): on each level and sub-level with a monster
group, beside its first group, every spell of the game's lists is cast in turn
(as from a scroll, by the party's mage or cleric at level 12, on the caster when
it asks for a character), each followed by 20 updates with the same square
check."""
from __future__ import annotations

import argparse
import collections
import sys
import traceback

from _env import SRC, DATA, DATA2  # (paths: see _env.py)

sys.path.insert(0, SRC)

EVENTS = (1, 2, 4, 8, 0x10, 0x20, 0x40, 0x80)


def _answer(g, times: int = 40) -> None:
    """Click the first button of each script dialogue or (E6) NPC conversation
    that waits (EOB2); one waiting a moment (no buttons yet) gets a tick."""
    import npc
    import scriptdialog
    for _ in range(times):
        c = g.camp
        if not isinstance(c, (scriptdialog.ScriptDialog, npc.NpcDialog)):
            return
        if not c.ctx.buttons:
            g.update(55)
            continue
        _label, (x, y, w, h) = c.ctx.buttons[0]
        g.camp_event("click", (x + 2, y + 2))


def run(game_id: str, data_dir, quick: bool = False, log=print):
    """(runs, errors, Counter of notes without their level)."""
    import games
    from assets import load_level, load_level_infos
    from game import Game, find_start
    games.select(game_id)
    answer = games.current().rules.script_v2
    runs = errs = 0
    notes = collections.Counter()
    try:
        for lv in range(1, games.current().num_levels + 1):
            for sub in range(max(1, len(load_level_infos(data_dir, lv)))):
                level = load_level(data_dir, lv, sub=sub)
                for block, (flags, off) in list(level.info.triggers.items()):
                    allowed = ((flags & 0xFFF8) >> 3) | 0xE0
                    events = [e for e in EVENTS if e & allowed and (e < 0x20 or e == 0x80)] if quick else EVENTS
                    for ev in events:
                        g = Game(load_level(data_dir, lv, sub=sub), find_start(level, lv), data_dir=data_dir)
                        try:
                            g.run_script(block, ev)
                            if answer:
                                _answer(g)
                            for _ in range(5):
                                g.update(55)
                                if answer:
                                    _answer(g)
                        except Exception:
                            errs += 1
                            if errs < 4:
                                log(f"level {lv} sub {sub} block {block} event {ev}:")
                                log(traceback.format_exc())
                        runs += 1
                        for n in g._notes:
                            notes[n.split(": ", 1)[1] if ": " in n else n] += 1
    finally:
        games.select("eob1")
    return runs, errs, notes


def fight_setup(data_dir, lv: int, sub: int, k: int):
    """A game on that level and sub-level with the party (200 hp each) beside its
    k-th monster group (by the monster table's order), facing it: (game, the
    group's square), or (None, None) when there's no such group or no open
    square beside it."""
    from assets import load_level
    from game import Game, find_start
    level = load_level(data_dir, lv, sub=sub)
    g = Game(level, find_start(level, lv), data_dir=data_dir)
    blocks = []
    for m in g.monsters.monsters:
        if m.block and m.hp > 0 and m.block not in blocks:
            blocks.append(m.block)
    if k >= len(blocks):
        return None, None
    group = blocks[k]
    for d in range(4):
        x, y = g.level.ahead(group % 32, group // 32, d)
        if g.level.in_bounds(x, y) and g.level.is_open_block(x, y) and not g.monsters.count(y * 32 + x):
            g.player.x, g.player.y, g.player.facing = x, y, d ^ 2
            for c in g.party:
                if c.present:
                    c.hp = c.hp_max = 200
            return g, group
    return None, None


def front_attack(g) -> None:
    """The front two use their first hand when it's ready."""
    import actions
    for ci in (0, 1):
        c = g.party[ci]
        if c.present and not c.disabled_slots & 1:
            actions.use_hand(g, ci, 0)


ROOM = {0: 4, 1: 2, 2: 1}                  # monsters a square holds, by size (findFreeMonsterPos)


def occupants(g) -> dict:
    """square -> the monster places on it (living monsters)."""
    out = collections.defaultdict(set)
    for i, m in enumerate(g.monsters.monsters):
        if m.block and m.hp > 0:
            out[m.block].add(i)
    return out


def square_trouble(g, start: dict) -> list:
    """Squares holding monsters of two sizes or more than they have room for,
    or monsters off the map - where a monster moved in: the level data itself
    has some (EOB2's level 9 starts with two big monsters on square 547).
    `start`: occupants() when the fight began."""
    world = g.monsters.monsters
    out = []
    for b, places in occupants(g).items():
        sizes = [world[i].kind.size for i in places]
        crowded = len(set(sizes)) > 1 or len(sizes) > ROOM.get(sizes[0], 4)
        if not 0 < b < 1024 or (crowded and not places <= start.get(b, set())):
            out.append((b, sorted(sizes)))
    return out


def fights(game_id: str, data_dir, groups: int = 3, updates: int = 300, log=print):
    """(runs, errors, Counter of notes): see --fights."""
    import games
    from assets import load_level_infos
    games.select(game_id)
    answer = games.current().rules.script_v2
    runs = errs = 0
    notes = collections.Counter()
    try:
        for lv in range(1, games.current().num_levels + 1):
            for sub in range(max(1, len(load_level_infos(data_dir, lv)))):
                for k in range(groups):
                    g, group = fight_setup(data_dir, lv, sub, k)
                    if g is None:
                        continue
                    start = occupants(g)
                    try:
                        for t in range(updates):
                            front_attack(g)
                            g.update(55)
                            if answer:
                                _answer(g)
                            bad = square_trouble(g, start)
                            if bad:
                                raise AssertionError(f"update {t}: squares {bad[:3]}")
                    except Exception:
                        errs += 1
                        if errs < 4:
                            log(f"level {lv} sub {sub} group {k} (square {group}):")
                            log(traceback.format_exc())
                    runs += 1
                    for n in g._notes:
                        notes[n.split(": ", 1)[1] if ": " in n else n] += 1
    finally:
        games.select("eob1")
    return runs, errs, notes


def cast_any(g, spell: int) -> None:
    """Cast a spell as from a scroll by the party's mage (mage spells) or
    cleric, at level 12, answering "on which character?" with the caster."""
    import spells
    from games import T
    from party import CLASS_TYPES
    kind = 2 if spell > T.CLERIC_OFFSET else 1
    for ci, c in enumerate(g.party):
        if c.present and kind in CLASS_TYPES[c.cls] and c.hp > 0:
            c.levels[CLASS_TYPES[c.cls].index(kind)] = 12
            c.disabled_slots = 0
            spells.use_scroll(g, ci, spell, 0)
            if g.book is not None and g.book.casting:
                spells.choose_target(g, ci)
            return


def spell_stress(game_id: str, data_dir, updates: int = 20, log=print):
    """(runs, errors, Counter of notes): see --spells."""
    import games
    from assets import load_level_infos
    games.select(game_id)
    answer = games.current().rules.script_v2
    runs = errs = 0
    notes = collections.Counter()
    try:
        from games import T
        numbers = [n for n in range(1, len(T.SPELL_FLAGS))
                   if T.SPELL_NAMES[n] and (n <= len(T.MAGE_LIST) - 1 or
                                            T.CLERIC_OFFSET < n <= T.CLERIC_OFFSET + len(T.CLERIC_LIST) - 1)]
        for lv in range(1, games.current().num_levels + 1):
            for sub in range(max(1, len(load_level_infos(data_dir, lv)))):
                g, group = fight_setup(data_dir, lv, sub, 0)
                if g is None:
                    continue
                start = occupants(g)
                for spell in numbers:
                    try:
                        cast_any(g, spell)
                        for t in range(updates):
                            g.update(55)
                            if answer:
                                _answer(g)
                            bad = square_trouble(g, start)
                            if bad:
                                raise AssertionError(f"update {t}: squares {bad[:3]}")
                    except Exception:
                        errs += 1
                        if errs < 4:
                            log(f"level {lv} sub {sub} spell {spell}:")
                            log(traceback.format_exc())
                    runs += 1
                    if g.book is not None and not g.book.open:
                        g.book = None
                for n in g._notes:
                    notes[n.split(": ", 1)[1] if ": " in n else n] += 1
    finally:
        games.select("eob1")
    return runs, errs, notes


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--game", default="eob1", choices=("eob1", "eob2"))
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--fights", action="store_true")
    ap.add_argument("--spells", action="store_true")
    a = ap.parse_args(argv)
    data = DATA2 if a.game == "eob2" else DATA
    if not data:
        print(f"{a.game}: its data folder isn't set")
        return 1
    import io
    import contextlib
    with contextlib.redirect_stdout(io.StringIO()) as quiet:    # (the game's own "[script]" lines)
        log = lambda *x: print(*x, file=sys.stderr)
        if a.spells:
            runs, errs, notes = spell_stress(a.game, data, log=log)
        elif a.fights:
            runs, errs, notes = fights(a.game, data, log=log)
        else:
            runs, errs, notes = run(a.game, data, a.quick, log=log)
    print("runs", runs, "errors", errs, "notes", len(notes))
    for text, count in sorted(notes.items()):
        print(f"   {count:5d}  {text}")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
