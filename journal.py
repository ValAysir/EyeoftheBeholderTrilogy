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

"""
journal.py - The party's journal (our addition): Quests and Side Quests.

Quests are the main story: "Vanquish the Evil beneath Waterdeep" (from the
start) and "Lost Dwarves" (once the party meets Taghor or the dwarves'
camp), each a list of objectives that are added and ticked off as the
story goes. What they hang on (FACTS) comes mostly from the global flags
the original's conversations set (npc.py), so a save from before the
journal shows the right state; the rest are things we note as they
happen (Journal.note: Shindia telling of the potion, the prince freed, a
stone portal used once the party has the medallion) or see the party
carrying (the Dwarven Healing Potion, the Wand of Silvias) - these stay
noted once seen.

Side quests are EOB1's special quests, one on each of levels 1-11. The
original's level scripts all finish one the same way: if global flag N
(N = the level) isn't set, say "special quest for this level!", play
sound 28 and set global flag N. So a side quest is done exactly when
`game.flags[17]` has bit N - nothing to hook, and it's in the original
save format already. (Level 12 sets flag 12 too, but as Xanathar dies,
before the ending: that's the main story, not a side quest.)

An entry is written when the party first comes within DISCOVER_RANGE
squares of a square whose script can finish the quest - the carvings,
idols, niches, traps or levers. Those squares (SITES) were found by
following every branch of each level's script from every square
(quest_sites(), checked against the table by tests/test_journal.py).

The hints are ours (the original has no quest texts): they point at the
place without giving the answer away.

Pure Python, no Pygame.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

DISCOVER_RANGE = 2                   # squares (either way) from a quest's site
DONE_SOUND = 28                      # (what the original plays on finishing one)
QUEST_MESSAGE = b"special quest for this level!"
MSG_NEW_ENTRY = "New entry in the journal: {}."
MSG_UPDATED = "The journal has been updated."

@dataclass(frozen=True)
class Objective:
    key: str
    text: str
    added: tuple                     # shown once any of these facts holds (() = from the start)
    done: str                        # ticked off when this fact holds
    count: tuple = ()                # (our addition) (prefix, total): until ticked, "(n/total)" - n the
                                     # facts that start with prefix


@dataclass(frozen=True)
class Quest:
    key: str
    title: str
    start: str | None                # written down when this fact holds (None = from the start)
    objectives: tuple


@dataclass(frozen=True)
class SideQuest:
    level: int
    title: str
    hint: str
    sites: tuple                     # (x, y) squares on `level` whose scripts finish it
    key: object = None               # (trilogy build) its key in the journal (None: the level - EOB1)
    more_sites: tuple = ()           # (trilogy build) (level, x, y) sites on other levels
    done_flags: tuple = ()           # (trilogy build) (flags index, bits): every one set ...
    done_events: tuple = ()          # ... and every one of these noted (none of either: global flag `level`)
    done_walls: tuple = ()           # (E11b) (level, block, side, start): each wall changed from `start`
                                     # (side -1: any side) - noted by the game as "wall:<level>:<block>:<side>"
    found: tuple = ()                # (EOB3) written down too once any of these facts holds

    @property
    def id(self):
        return self.level if self.key is None else self.key

    def all_sites(self):
        return tuple((self.level, x, y) for x, y in self.sites) + tuple(self.more_sites)


def _content():
    """(trilogy build) The current game's journal content (games/<game>/journal_data)."""
    import games
    return games.current().journal or _EMPTY


class _EMPTY:                        # (a game with no journal content yet)
    FLAG_FACTS = DERIVED_FACTS = MAIN_QUESTS = SIDE_QUESTS = ()


def __getattr__(name):
    """(trilogy build) The content's names (FLAG_FACTS, MAIN_QUESTS, SIDE_QUESTS,
    F_* ...), for the game selected; BY_LEVEL / BY_KEY built from it."""
    if name == "BY_KEY":
        return {q.id: q for q in _content().SIDE_QUESTS}
    if name == "BY_LEVEL":
        return {q.level: q for q in _content().SIDE_QUESTS if q.key is None}
    try:
        return getattr(_content(), name)
    except AttributeError:
        raise AttributeError(f"module 'journal' has no attribute {name!r}") from None





@dataclass
class Journal:
    """What the party has written down: the side quests found (by level).
    Done-ness comes from the game's flags (see done())."""
    side_found: list[int] = field(default_factory=list)      # levels, in the order found
    events: set = field(default_factory=set)                 # story facts we noted (see note())
    seen: set | None = None          # what's been announced (None: nothing yet - the
                                     # first update() takes in what's there quietly)
    content: object = field(default=None, repr=False, compare=False)     # (EOB3) its own content, whatever game
                                     # is selected (None: the selected game's)

    def _c(self):
        return _content() if self.content is None else self.content

    def visit(self, level: int, x: int, y: int) -> SideQuest | None:
        """The party stands on (x, y) of `level`: a newly found side quest, or None."""
        for q in self._c().SIDE_QUESTS:
            if q.id in self.side_found:
                continue
            if self.events.intersection(q.found) or any(
                    lv == level and abs(x - sx) <= DISCOVER_RANGE and abs(y - sy) <= DISCOVER_RANGE
                    for lv, sx, sy in q.all_sites()):
                self.side_found.append(q.id)
                return q
        return None

    def side_quests(self, flags) -> list[tuple[SideQuest, bool]]:
        """The side quests written down, by level: (quest, done)."""
        by_key = {q.id: q for q in self._c().SIDE_QUESTS}
        found = [by_key[k] for k in self.side_found if k in by_key]
        found.sort(key=lambda q: (q.level, str(q.id)))
        return [(q, done(flags, q, self.events)) for q in found]

    # -- the main story --
    def note(self, event: str) -> None:
        """Something happened that no flag records (npc.py, game.py)."""
        self.events.add(event)

    def portal_used(self, flags) -> None:
        """A stone portal took the party: counts once the dwarves gave the medallion."""
        bit = getattr(self._c(), "F_ARMUN_HELPED", 0)     # (EOB1's: the medallion)
        if bit and _flags17(flags) & bit:
            self.note("portal")

    def carrying(self, carried) -> None:
        """What the party carries, as (type, value) pairs: the potion and
        the wand are noted once seen."""
        for t, v in carried:
            c = self._c()
            if t == getattr(c, "POTION_TYPE", None):
                self.note("potion")
            elif t == getattr(c, "WAND_TYPE", None) and v == getattr(c, "WAND_SILVIAS", None):
                self.note("wand")

    def facts(self, flags) -> set:
        f17 = _flags17(flags)
        out = set(self.events)
        c = self._c()
        out.update(name for name, bits in c.FLAG_FACTS if f17 & bits)
        out.update(name for name, any_of in c.DERIVED_FACTS if out.intersection(any_of))
        return out

    def quests(self, flags) -> list:
        """The quests written down: [(quest, done, [(objective, done)])]
        with only the objectives added so far."""
        facts = self.facts(flags)
        out = []
        for q in self._c().MAIN_QUESTS:
            if q.start is not None and q.start not in facts:
                continue
            objs = [(o, o.done in facts) for o in q.objectives if not o.added or facts.intersection(o.added)]
            objs = [(_counted(o, facts), d) if o.count and not d else (o, d) for o, d in objs]
            out.append((q, all(d for _, d in objs) and len(objs) == len(q.objectives), objs))
        return out

    def update(self, flags, carried=()) -> list[str]:
        """Take in what's new; the messages to show (a new quest, or an
        objective added or done)."""
        self.carrying(carried)
        now = set()
        new_quests = []
        for q, _d, objs in self.quests(flags):
            now.add("q:" + q.key)
            if self.seen is not None and "q:" + q.key not in self.seen:
                new_quests.append(q.title)
            for o, d in objs:
                now.add(f"o:{q.key}:{o.key}")
                if d:
                    now.add(f"d:{q.key}:{o.key}")
        if self.seen is None:
            self.seen = now
            return []
        changed = now - self.seen
        self.seen |= now
        if new_quests:
            return [MSG_NEW_ENTRY.format(t) for t in new_quests]
        return [MSG_UPDATED] if changed else []

    def to_json(self) -> dict:
        return {"side": list(self.side_found), "events": sorted(self.events),
                "seen": None if self.seen is None else sorted(self.seen)}

    @classmethod
    def from_json(cls, data, content=None) -> "Journal":
        j = cls(content=content)
        if isinstance(data, dict):
            keys = {str(q.id): q.id for q in j._c().SIDE_QUESTS}
            j.side_found = [keys[str(v)] for v in data.get("side", []) if str(v) in keys]
            j.events = {str(e) for e in data.get("events", [])}
            seen = data.get("seen")
            j.seen = None if seen is None else {str(e) for e in seen}
        return j


def _counted(objective, facts):
    """(our addition) The objective with how many of its things are found."""
    prefix, total = objective.count
    n = sum(1 for f in facts if f.startswith(prefix))
    return replace(objective, text=f"{objective.text} ({min(n, total)}/{total})")


def _flags17(flags) -> int:
    return flags[17] if flags and len(flags) > 17 else 0


def done(flags, quest, events=()) -> bool:
    """Is a side quest done? `quest`: a SideQuest, or a level (EOB1's special
    quest: global flag `level`). (trilogy build) A quest's done_flags must all
    be set and its done_events all noted."""
    if isinstance(quest, int) or not (quest.done_flags or quest.done_events or quest.done_walls):
        level = quest if isinstance(quest, int) else quest.level
        return bool(flags[17] & (1 << level)) if flags and len(flags) > 17 else False
    ok_flags = all(flags and len(flags) > i and flags[i] & bits for i, bits in quest.done_flags)
    walls = tuple(wall_event(lv, b, side) for lv, b, side, _start in quest.done_walls)
    return bool(ok_flags) and all(e in events for e in quest.done_events + walls)


def wall_event(level: int, block: int, side: int) -> str:
    """(E11b) The event a changed puzzle wall is noted as."""
    return f"wall:{level}:{block}:{side}"


# --- Finding the sites in the original's scripts ------------------------------------------

def quest_sites(script: bytes, triggers: dict, runner) -> list[int]:
    """The squares (y * 32 + x) whose scripts can reach the special quest
    message, following both ways of every test. `runner` is the level's
    script.ScriptRunner (its ops are used to step over plain commands)."""
    import struct
    from script import s8
    msg = script.find(QUEST_MESSAGE)
    if msg < 0:
        return []
    # (op_if's tests and how many bytes each reads; see ScriptRunner.op_if)
    test_args = {1: 3, 2: 1, 3: 1, 13: 1, 15: 3, 21: 1, 22: 1, 23: 2, 24: 4, 25: 2, 27: 3, 29: 2}

    def reaches(start: int) -> bool:
        seen, todo = set(), [start]
        while todo:
            pc = todo.pop()
            while 0 <= pc < len(script) and pc not in seen:
                seen.add(pc)
                if pc + 1 == msg:
                    return True
                cmd = s8(script[pc])
                p = pc + 1
                if not -27 < cmd < 0:
                    pc = p
                    continue
                name = runner._ops[-(cmd + 1)].__name__
                if name == "op_jump":
                    pc = struct.unpack_from("<H", script, p)[0]
                elif name == "op_call":
                    todo.append(struct.unpack_from("<H", script, p)[0])
                    pc = p + 2
                elif name in ("op_end", "op_return", "op_sequence", "op_change_level"):
                    break
                elif name == "op_if":
                    q = p
                    while s8(script[q]) != -18:
                        q += 1 + test_args.get(s8(script[q]) + 38, 0)
                    q += 1
                    todo.append(struct.unpack_from("<H", script, q)[0])
                    pc = q + 2
                else:
                    try:
                        runner.calls, runner.abort = [], False
                        pc = runner._ops[-(cmd + 1)](runner, p)
                    except Exception:
                        break
        return False

    return sorted(b for b, (_flags, offset) in triggers.items() if reaches(offset))
