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
speech - (our addition) the party's own remarks in EOB1, in the chat box EOB2's scripts use (Game.character_said).

The lines are each game's data (games/eob1/speech_data.LINES): where one is said, what must (not) be so, and who can
say it - anyone, or someone with a high enough ability. Each is said once a game (Game.said, kept in a save's extras).
With nobody able to say it, it waits: a character who joins later may. Lines wait for one another, and for an open
inventory, letter, dialog or camp.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

CHECK_MS = 250
PAUSE_MS = 700                   # a breath before a line, and between two
READ_MS_PER_LETTER = 65          # a long line stays longer than the box's usual five seconds


@dataclass(frozen=True)
class Line:
    key: str                     # its name in a save: never change one
    level: int
    text: str
    # when: all of these that are given (none: as soon as the party's on the level)
    at: tuple = ()               # squares (x, y), or (x, y, facing) - standing there, looking that way
    near_item: tuple = ()        # (item type, (x, y)[, value]): it still lies there, and the party's there or beside it
    lies: tuple = ()             # (item type, (x, y)): it still lies there, wherever the party is
    have: int = 0                # someone carries an item of this type (or it's in hand)
    wall_ahead: int = 0          # the wall looked at, right ahead, is this one (its number on the level)
    clear: tuple = ()            # no monster on this square
    start: bool = False          # as a new game starts, before the first step
    happened: str = ""           # just now: "turned" (a script turned the party), "read:<text>" (a script's message),
                                 # "global:<n>" (that global flag was set)
    fact: str = ""               # the journal knows this
    flag: int = -1               # this flag of the level's is set ...
    if_global: int = -1          # ... this global one
    unless_flag: tuple = ()      # not once one of these flags of the level's is set
    unless_global: tuple = ()    # ... or of these global ones
    # who: anyone, or
    ability: str = ""            # with this ability ("wisdom") ...
    least: int = 0               # ... of at least this
    most: int = 99               # ... of at most this
    cls: int = 0                 # of this class (party.CLASS_TYPES' numbers: MAGE, CLERIC), among others or not
    below: int = 99              # ... under this level in it
    race: int = -1


MAGE, CLERIC = 1, 2
DWARF = 3
EVENT_MS = 6000                  # how long "just now" is (of play in which they could speak)


def _beside(game, x: int, y: int) -> bool:
    """The party is on the square, or next to it with nothing between."""
    p = game.player
    if (p.x, p.y) == (x, y):
        return True
    for facing in range(4):
        if game.level.ahead(p.x, p.y, facing) == (x, y):
            return game.can_move(p.x, p.y, facing)
    return False


def _lies(game, kind: int, square: tuple, value=None) -> bool:
    items = game.items
    return items is not None and any(items.items[i].type == kind and value in (None, items.items[i].value)
                                     for i in items.ring(square[1] * 32 + square[0]))


def _carried(game, kind: int) -> bool:
    items = game.items
    if items is None:
        return False
    held = [i for c in game.party if c.present for i in c.inventory] + [game.hand]
    return any(items.items[i].type == kind for i in held if 0 < i < len(items.items))


def _due(game, line: Line) -> bool:
    p = game.player
    here, everywhere = game.flags[line.level], game.flags[17]
    if line.start and game.total_steps != 0:
        return False
    if any(here >> n & 1 for n in line.unless_flag) or any(everywhere >> n & 1 for n in line.unless_global):
        return False
    if (line.flag >= 0 and not here >> line.flag & 1) or (line.if_global >= 0 and not everywhere >> line.if_global & 1):
        return False
    if line.happened and line.happened not in game.speech_events:
        return False
    if line.at and (p.x, p.y) not in line.at and (p.x, p.y, p.facing) not in line.at:
        return False
    if line.near_item and not (_lies(game, *line.near_item) and _beside(game, *line.near_item[1])):
        return False
    if line.lies and not _lies(game, *line.lies):
        return False
    if line.have and not _carried(game, line.have):
        return False
    if line.wall_ahead:
        x, y = game.level.ahead(p.x, p.y, p.facing)
        if game.level.face(x, y, p.facing ^ 2) != line.wall_ahead:
            return False
    if line.clear and game.monsters is not None and game.monsters.count(line.clear[1] * 32 + line.clear[0]):
        return False
    journal = getattr(game, "journal", None)
    if line.fact and (journal is None or line.fact not in journal.facts(game.flags)):
        return False
    return True


def speakers(game, line: Line) -> list:
    """Who can say it: conscious, not held or stone, and the kind it takes."""
    import rules
    from party import CLASS_TYPES

    def fits(c) -> bool:
        if line.ability and not line.least <= getattr(c, line.ability) <= line.most:
            return False
        if line.cls and not any(t == line.cls and c.levels[k] < line.below for k, t in enumerate(CLASS_TYPES[c.cls])):
            return False
        return line.race < 0 or c.race == line.race
    return [i for i, c in enumerate(game.party) if rules.test_character(c, 0x0D) and c.name and fits(c)]


def happened(game, what: str) -> None:
    """Something a line may be about (see Line.happened)."""
    game.speech_events[what] = EVENT_MS


def _watch_flags(game) -> None:
    """The global flags set since the last look (those a loaded game comes with aren't news)."""
    now, before = game.flags[17], game.speech_flags
    game.speech_flags = now
    if before is not None:
        for n in range(32):
            if (now & ~before) >> n & 1:
                happened(game, f"global:{n}")


def update(game, dt_ms: int) -> None:
    """(Each frame of play.) Says the next line that's due - by any one of those who can."""
    import games
    lines = games.current().speech
    if not lines:
        return
    _watch_flags(game)
    if (game.chat is not None or game.inventory_char is not None or game.parchment is not None
            or game.waiting_dialogs):
        game.speech_clock = PAUSE_MS
        return
    game.speech_clock -= dt_ms
    if game.speech_clock <= 0:
        game.speech_clock = CHECK_MS
        for line in lines:
            if line.level != game.level_number or line.key in game.said or not _due(game, line):
                continue
            who = speakers(game, line)
            if who:
                say(game, random.choice(who), line)
                break
    game.speech_events = {k: ms - dt_ms for k, ms in game.speech_events.items() if ms > dt_ms}


def say(game, index: int, line: Line) -> None:
    game.said.add(line.key)
    text = f'{game.party[index].name}: "{line.text}"'
    game.show(text)                                      # (the message log has it too, as EOB2's)
    game.character_said(index, text)
    who, quote, ms = game.chat
    game.chat = (who, quote, max(ms, len(line.text) * READ_MS_PER_LETTER))
