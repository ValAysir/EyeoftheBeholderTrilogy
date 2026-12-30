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

"""games.eob2 - Eye of the Beholder II: The Legend of Darkmoon (PC DOS, 1991): its
GameDef. Playable from step E12 (docs/TRILOGY_DESIGN.md)."""
from pathlib import Path

from games import GameDef, Rules
from games.eob2 import tables
from games.eob2.levels import parse_level_file


_ITEM_LISTS = (                          # CharacterGenerator::finish (GI_EOB2): itemList0-3
    (3, 36, 0, 17, -1, 0, 0, 56, 1, 17, 31, 0, 1, 23, 1, 17, 31, 1, 1),
    (1, 2, 0, 17, -1, 0, 0),
    (2, 56, 1, 17, 31, 0, 1, 23, 1, 17, 31, 0, 1),
    (2, 1, 1, 17, 31, 1, 1, 1, 0, 17, 31, 2, 1),
)
_ITEM_LIST_INDEX = (0, 0, 0, 1, 2, 3, 0, 0, 0, 0, 3, 2, 0, 0, 2)


def start_items(party, items, rng) -> None:
    """CharacterGenerator::finish (GI_EOB2): a rolled pair of items by class,
    a weapon or holy symbol by class flags, two rations, a waterskin-like 24 / 2,
    the mage's and cleric's things, and Khelben's coin (93) for the first."""
    import rules
    from party import create_inventory_item as make
    flags = tables.CLASS_MODIFIER_FLAGS
    for i, c in enumerate(party):
        df = _ITEM_LISTS[_ITEM_LIST_INDEX[c.cls]]
        v1 = rules.roll_dice(rng, 1, df[0], -1)
        pos = 1 + v1 * 6
        for _ in range(2):
            if df[pos] == -1:
                break
            make(items, c, df[pos], df[pos + 1], df[pos + 2])
            pos += 3
        m = flags[c.cls]
        v1 = rules.roll_dice(rng, 1, 2, -1)
        ival = itype = 0
        if m & 0x31:
            if (c.race_sex >> 1) == 3:
                itype, ival = 22, 1
            elif v1 == 0:
                itype, ival = 5, 1
            else:
                itype = 34
        elif m & 0x04:
            itype = 26
            if v1:
                ival = 1
        elif m & 0x08:
            ival = 1
            itype = 22 if (c.race_sex >> 1) == 3 else 5
        elif v1 == 0:
            itype = 3
        else:
            itype, ival = 4, 1
        make(items, c, itype, ival, 0)
        make(items, c, 10, -1, 2)
        make(items, c, 10, -1, 2)
        make(items, c, 24, 2, 2)
        if m & 2:
            make(items, c, 7, -1, 1)
            make(items, c, 21, 4, 2)
            make(items, c, 21, 13, 2)
        if m & 0x14:
            make(items, c, 27 if c.cls == 2 else 8, -1, 1)
            make(items, c, 20, 49, 1)
        if m & 8:
            make(items, c, 6, -1, 1)
        if i == 0:
            make(items, c, 93, -1, 2)


def rest_npc(game) -> list:
    """DarkMoonEngine::restParty_npc: Insal the thief may leave with some of the
    party's things (npc_eob2.rest_npc)."""
    import npc_eob2
    return npc_eob2.rest_npc(game)


def kill_monster_extra(game, m) -> bool:
    """DarkMoonEngine::killMonsterExtra. On level 16's second sub-level a monster
    of that sub-level with caps flag 4 is Dran or the dragon: Dran (type 0)
    becomes the dragon (type 1, the next sheet, 150 hp, remote weapon 0,
    unlimited ranged attacks) and stays; the dragon's death ends the game.
    True: remove the monster.
    (E4: the transformation's picture and the finale are step E8 - noted; the
    dragon is removed and the game goes on until then. (Our addition) hp_max
    becomes 150 too, so the hit points never exceed it. Without a type 1 on
    the sub-level, Dran just dies, with a note.)"""
    if not (game.level_number == 16 and getattr(game.level, "sub", 0) == 1 and m.sub == 1
            and m.kind.caps_flags & 4):
        return True
    if m.type == 0:  # (Dran)
        props = getattr(game.level.info, "monster_props", None) or {}
        if 1 not in props:
            game.note("Dran's death: no dragon (type 1) on this sub-level")
            return True
        from monsters import monster_type_from_props
        m.type, m.level_kind = 1, monster_type_from_props(props[1])
        m.shape += 1
        m.hp = m.hp_max = 150
        m.cur_ranged_weapon, m.ranged_attacks = 0, 255
        import sequences_eob2
        game.play_scene("dran", sequences_eob2.dran_transformation)
        return False
    journal = getattr(game, "journal", None)     # (E11b, our addition) the journal: Dran defeated
    if journal is not None:
        journal.note("dran")
    game.finale_due = True                       # (the dragon: _playFinale; the run loop ends)
    return True


def rest_abort(game) -> bool:
    """(E8) restParty_extraAbortCondition: resting on level 3 brings the
    nightmare, and the rest ends there - every time."""
    if game.level_number != 3:
        return False
    import sequences_eob2
    game.play_scene("nightmare", sequences_eob2.nightmare)
    return True


def defeat_extra(game) -> bool:
    """(E8) checkPartyStatusExtra: with script flag 0x100000 Kheldran comes
    (seq_kheldran) before the defeat's question."""
    if not game.flags[17] & 0x100000:
        return False
    import sequences_eob2
    game.play_scene("kheldran", sequences_eob2.kheldran)
    return True


def finale(game) -> bool:
    """(E8) The dragon is dead: play ends (_playFinale, _runFlag false) and
    the finale follows, full screen (end_sequence). With the inventory open
    it waits until that's closed (our change: the original's run loop ends
    at once). (E9) First the final save for a party transfer
    (saveGameStateIntern(-1)): saves/eob2/EOBDATA.SAV, EOB2's own layout."""
    if game.inventory_char is not None:
        return False
    if game.data_dir:
        import saveload
        saveload.final_save(game)
    game.ending = True
    game.menu_request = True
    return True


def end_sequence(seq, game, skipper):
    """(E8) The Darkmoon finale (sequences_eob2.finale), with the party's faces."""
    import hud
    import sequences_eob2
    gfx = hud.load_hud_graphics(game.data_dir)
    return sequences_eob2.finale(seq, game.party, lambda c: hud.character_face(gfx, c), skip=skipper,
                                 reset_skip=skipper.reset)


def intro(seq, skip=lambda: False):
    """(E8) EOB2's intro: sequences_eob2.intro (seq_playIntro)."""
    import sequences_eob2
    return sequences_eob2.intro(seq, skip)


def boss_fight(game) -> bool:
    """(E11a, our addition) Dran's fight: the party in his lair (level 16's
    sub-level) until the dragon dies (finale_due). (Dran and the dragon come
    by the lair's script, so the lair itself is the fight.)"""
    level = getattr(game, "level", None)
    return (game.level_number == 16 and getattr(level, "sub", 0) == 1
            and not getattr(game, "finale_due", False))


from games.eob2 import journal_data          # (E11b) the journal's content


def recognise(path: Path) -> bool:
    """EOB2's data folder: loose files (no PAK archives), with its first level and wall set."""
    from assets import read_game_file
    return (all(read_game_file(path, n) is not None for n in ("LEVEL1.INF", "DUNG.VCN", "FONT6.FNT"))
            and not (Path(path) / "EOBDATA1.PAK").exists())


# (our addition) The places by the cluebook's names, for the saves and the journal. Levels 3's
# two sub-levels are two places (the gargoyles' catacomb, then the giant ants').
PLACES = {1: "Catacomb Level 1", 2: "Catacomb Level 2", 3: "Catacomb Level 3", (3, 1): "Catacomb Level 4",
          4: "Forest", 5: "Temple Level 1", 6: "Temple Level 2", 7: "Silver Tower Level 1",
          8: "Silver Tower Level 2", 9: "Silver Tower Level 3", 10: "Azure Tower Level 1",
          11: "Azure Tower Level 2", 12: "Azure Tower Level 3", 13: "Azure Tower Level 4",
          14: "Frost Giant Prison", 15: "Crimson Tower Level 1", 16: "Crimson Tower Level 2"}


GAME = GameDef(
    id="eob2",
    title="Eye of the Beholder II: The Legend of Darkmoon",
    short="EOB 2",
    tables=tables,
    num_levels=16,
    final_monster_type=-1,          # (not known yet: set when EOB2's ending is added)
    save_size=46891,                # EOBDATA0-5.SAV
    recognise=recognise,
    marker_file="LEVEL1.INF",
    launcher_palette="DUNG.PAL",
    start=(4, 0, 11, 5, 2),         # startupNew: level 4 sub 0, block 171, facing south
    rules=Rules(script_v2=True, script_timer_event=0x80, timer_frees_monster_slot=False, replace_monster_v2=True,
                monsters_v2=True, combat_v2=True, spells_v2=True, npcs_v2=True),
    kill_monster_extra=kill_monster_extra,
    rest_npc=rest_npc,
    start_items=start_items,
    intro=intro,
    finale=finale,
    end_sequence=end_sequence,
    boss_fight=boss_fight,
    journal=journal_data,
    rest_abort=rest_abort,
    defeat_extra=defeat_extra,
    parse_level=parse_level_file,
    places=PLACES,
    playable=True,                # (E12)
)
