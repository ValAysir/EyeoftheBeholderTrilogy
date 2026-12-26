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

"""games.eob1 - Eye of the Beholder (PC DOS, 1991): its GameDef."""
from pathlib import Path

from games import GameDef, Rules
from games.eob1 import tables


def recognise(path: Path) -> bool:
    """EOB1's data folder: its play screen and font can be read (loose or in the PAKs),
    and its first wall set (BRICK) - EOB2's folder has a PLAYFLD.CPS and FONT6.FNT too."""
    from assets import read_game_file
    return all(read_game_file(path, n) is not None for n in ("PLAYFLD.CPS", "FONT6.FNT", "BRICK.VCN"))


def start_items(party, items, rng) -> None:
    """CharacterGenerator::finish (GI_EOB1): character 0's extra item (template
    35), everyone's ration (10), then four kit entries by class."""
    t = tables
    party[0].inventory[2] = items.duplicate(35)
    for c in party:
        c.inventory[3] = items.duplicate(10)
        for k in range(4):
            idx = t.START_ITEMS_INDEX[(c.cls << 2) + k]
            if idx < 0 or t.START_ITEMS[idx * 2] == -1:
                continue
            template, slot = t.START_ITEMS[idx * 2], t.START_ITEMS[idx * 2 + 1]
            if slot < 0:                              # a free hand
                slot = 0
                while slot < 2 and c.inventory[slot]:
                    slot += 1
            if slot != 2 and c.inventory[slot]:
                continue
            if template == 5 and c.race == 3:         # dwarves get an axe
                template = 36
            if slot == 2:                             # first free backpack slot
                while c.inventory[slot]:
                    slot += 1
            c.inventory[slot] = items.duplicate(template)


def intro(seq, skip=lambda: False):
    """(trilogy build, E8) EOB1's intro: sequences.intro (EoBIntroPlayer)."""
    import sequences
    return sequences.intro(seq)


def finale(game) -> bool:
    """(E8) EOB1's ending: the letter (Game._finale, seq_playFinale)."""
    game._finale()
    return True


def kill_monster_extra(game, m) -> bool:
    """EoBEngine::killMonsterExtra: Xanathar's death ends the game. True: remove it."""
    import games
    if m.type == games.REGISTRY["eob1"].final_monster_type:
        game.finale_due = True
    return True


BOSS_LEVEL = 12                 # (our addition) Xanathar's level; global flag 12 = he's dead


def boss_fight(game) -> bool:
    """(our addition) Xanathar has spoken to the party and isn't dead yet."""
    import npc
    flags = getattr(game, "flags", None) or []
    f = flags[17] if len(flags) > 17 else 0
    return game.level_number == BOSS_LEVEL and bool(f & npc.F_XANATHAR_MET) and not f & (1 << BOSS_LEVEL)


from games.eob1 import journal_data          # (E11b) the journal's content
from games.eob1 import speech_data as _speech   # (our addition) the party's remarks


def parse_level(raw: bytes) -> list:
    """EOB1's LEVELn.INF has one sub-level (trilogy build: GameDef.parse_level)."""
    from assets import parse_level_info
    return [parse_level_info(raw)]


GAME = GameDef(
    id="eob1",
    title="Eye of the Beholder",
    short="EOB 1",
    tables=tables,
    num_levels=12,
    final_monster_type=21,          # Xanathar (killMonsterExtra: the end of the game)
    save_size=33101,                # EOBDATA.SAV
    recognise=recognise,
    marker_file="EOBDATA1.PAK",
    launcher_palette="BRICK.PAL",
    start=(1, 0, 10, 15, 0),        # block 490, facing north (assets.START_*)
    rules=Rules(script_v2=False, script_timer_event=0x20, timer_frees_monster_slot=True, replace_monster_v2=False,
                monsters_v2=False, combat_v2=False),
    kill_monster_extra=kill_monster_extra,
    start_items=start_items,
    intro=intro,
    finale=finale,
    boss_fight=boss_fight,
    speech=_speech.LINES,
    journal=journal_data,
    parse_level=parse_level,
)
