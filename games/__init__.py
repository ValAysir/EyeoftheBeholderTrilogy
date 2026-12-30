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
games - the games this engine runs (our addition: the trilogy build).

One GameDef per game, in its own package (games/eob1, ...). The engine asks
the current game for what differs between the games, instead of naming EOB1:

    from games import T          # the current game's fixed tables
    games.current().num_levels   # its numbers

T is a plain namespace that select() refills, so reading a table costs what
reading a module attribute did. Code must read T.NAME when it runs, never
copy a table at import time (it would keep the first game's).
See docs/TRILOGY_DESIGN.md.
"""
from __future__ import annotations

import types
from dataclasses import dataclass

from games.layout import SaveLayout  # noqa: F401  (E9: re-exported)
from pathlib import Path
from typing import Callable


@dataclass(frozen=True)
class Rules:
    """The small rule differences ScummVM branches on GI_EOB2 for (design 5.1):
    shared code asks `games.current().rules.<flag>`, never the game's id."""
    script_v2: bool             # EOB2's script commands: script_eob.cpp OpcodeAlt (_v2 handlers),
                                # _commandMin (-27 / -31) and the commands' GI_EOB2 argument branches
    script_timer_event: int     # the event a script timer runs with (updateScriptTimers: GI_EOB1 ? 0x20 : 0x80)
    timer_frees_monster_slot: bool  # a script timer frees a monster place (EoBEngine::updateScriptTimersExtra;
                                    # DarkMoonEngine has none)
    replace_monster_v2: bool        # a script's new monster: DarkMoonEngine::replaceMonster (not on the party's
                                    # square, room by size, takes the farthest place if none is free)
    monsters_v2: bool = False       # (E4) sprites_eob.cpp's GI_EOB2 branches: initMonster (1d3 steps to a ranged
                                    # attack), placeMonster (scripts 0x400 / 0x200), getNextMonsterPos,
                                    # findFreeMonsterPos, updateMoveMonster (caps 0x800),
                                    # updateMonsterTryDistanceAttack, updateMonsterTryCloseAttack, walkMonster,
                                    # walkMonsterNextStep (caps 0x1000 doors)
    combat_v2: bool = False         # (E4) eobcommon.cpp's GI_EOB2 combat branches: closeDistanceAttack,
                                    # characterAttackHitTest, calcMonsterDamage; killMonster (drops 1 in 10)
    spells_v2: bool = False         # (E5) magic_eob.cpp's GI_EOB2 branches (castSpell, startSpell, the spell
                                    # callbacks), gui_eob.cpp's spellbook and memorise page, items_eob.cpp's scrolls
    npcs_v2: bool = False           # (E6) DarkMoonEngine's NPCs: runNpcDialogue, drawNpcScene (shape chains),
                                    # resurrectionSelectDialogue (bones are item type 33), specialEvent 3 / 4


@dataclass(frozen=True)
class GameDef:
    id: str                     # "eob1", ...
    title: str                  # the full name
    short: str                  # the launcher's name for it
    tables: types.ModuleType    # the fixed tables (games/<id>/tables.py)
    num_levels: int             # levels in the game (EOB1 12)
    final_monster_type: int     # killing this monster type ends the game (killMonsterExtra)
    save_size: int              # bytes in the original's save file (EOB1 33101)
    recognise: Callable[[Path], bool]   # is this folder the game's data?
    marker_file: str            # a file only this game's folder has (the launcher's search)
    launcher_palette: str       # the palette the launcher draws with
    start: tuple                # a new game's (level, sub-level, x, y, facing)
    parse_level: Callable       # decompressed LEVELn.INF -> [LevelInfo per sub-level]
    rules: Rules                # the rule differences (above)
    kill_monster_extra: Callable = None  # (E4) killMonsterExtra(game, monster) -> True: remove the monster
    rest_npc: Callable = None            # (E6) restParty_npc(game) -> messages, after a rest of over 4 hours
    start_items: Callable = None         # (E7) CharacterGenerator::finish's kit: (party, items, rng) -> None
    intro: Callable = None               # (E8) the intro: (SeqScreen, skip) -> a sequence generator
    finale: Callable = None              # (E8) the final monster is dead: finale(game) -> True once it's begun
    rest_abort: Callable = None          # (E8) restParty_extraAbortCondition: (game) -> True ends the rest
    defeat_extra: Callable = None        # (E8) checkPartyStatusExtra: (game) -> True if it showed something first
    journal: object = None               # (E11b, our addition) the journal's content: games/<game>/journal_data
    speech: tuple = ()                   # (our addition) the party's own remarks (speech.Line)
    boss_fight: Callable = None          # (E11a, our addition) (game) -> True: the boss fight's music
    end_sequence: Callable = None        # (E8) after play ends with the finale: (SeqScreen, game, skipper) -> a
                                         # sequence played full screen (None: nothing more)
    places: dict = None         # (our addition) level (or (level, sub-level)) -> the place's name
    playable: bool = True       # (False while a game is still being added)
    engine: str = "eob"         # (EOB3) "eob": this engine; "aesop": the game runs its own scripts (aesop/)


T = types.SimpleNamespace()
REGISTRY: dict[str, GameDef] = {}
HIRES_COMMON = "common"         # hires/common: redrawn pictures every game shares
on_select: list = []            # called with the game's id after select() (e.g. saveload's folder)
_current: GameDef | None = None


def select(game_id: str) -> GameDef:
    """Make `game_id` the current game: T then holds its tables."""
    global _current
    game = REGISTRY[game_id]
    T.__dict__.clear()
    T.__dict__.update({k: v for k, v in vars(game.tables).items()
                       if not k.startswith("_") and not isinstance(v, types.ModuleType)})
    _current = game
    for hook in on_select:
        hook(game.id)
    return game


def current() -> GameDef:
    return _current


def place_name(level: int, sub: int = 0) -> str:
    """(our addition) What the current game calls a level: the place's name
    (EOB2's "Azure Tower Level 3"), else "Level N"."""
    places = current().places or {}
    return places.get((level, sub)) or places.get(level) or f"Level {level}"


def short_place_name(level: int, sub: int, limit: int) -> str:
    """(our addition) place_name() for a save's name, at most `limit` letters."""
    name = place_name(level, sub)
    if len(name) > limit:
        name = name.replace("Level", "Lvl")
    return name[:limit]


def text(name: str, default: str) -> str:
    """(trilogy build) A line of the game's own wording: the current game's TEXT[name]
    (games/<game>/tables.py) where it has its own, else `default` (EOB1's, in the module)."""
    return getattr(_current.tables, "TEXT", {}).get(name, default)


# Every game, imported plainly so the packaged program (PyInstaller) finds them.
from games import eob1 as _eob1          # noqa: E402
from games import eob2 as _eob2          # noqa: E402
from games import eob3 as _eob3          # noqa: E402

for _g in (_eob1.GAME, _eob2.GAME, _eob3.GAME):
    REGISTRY[_g.id] = _g
select("eob1")
