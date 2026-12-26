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

"""(trilogy build) Eye of the Beholder 2's NPCs (rules.npcs_v2): the three
conversations (DarkMoonEngine::runNpcDialogue), their scene
(drawNpcScene), the resurrection (resurrectionSelectDialogue), Tanglor
(specialEvent 4) and Insal the thief at rest (restParty_npc). The
conversation machinery is npc.py's."""
from __future__ import annotations

import audio
import npc
import rules

# kEoB2Npc1Strings, kEoB2Npc2Strings
NPC1_STRINGS = ("talk", "leave")
NPC2_STRINGS = ("release him", "leave")
# kEoB2MenuStringsSpecDOSEnglish (the menu's strings 63 and 64)
S_INSAL_GONE = ("As you awaken, you\rdiscover that Insal\rthe thief is gone!",
                "A quick inventory\rreveals equipment\rhas been stolen!")
S_OK = "OK"
S_ABORT = "ABORT"
TICK_MS = 55                                  # (the original's tick, for delay())


def _delay(ctx, ticks: int):
    """delay(ticks * _tickLength): the conversation waits."""
    left = ticks * TICK_MS
    while left > 0:
        ev = yield ctx.view
        if ev.kind == "tick":
            left -= ev.dt


def draw_scene(ctx, index: int) -> None:
    """drawNpcScene (EOB2): the chain of shapes from T.NPC_SHP_DATA, each cut
    from OUTTAKE.CPS and drawn at (88 + dx - width * 4, 104 + dy - height)."""
    from games import T
    if ctx.scene is None:
        return
    d = T.NPC_SHP_DATA
    i = index
    while i != 0xFF:
        e = d[i * 8:i * 8 + 8]
        x8, y, w8, h, dx, dy, nxt = e[0] | (e[1] << 8), e[2], e[3], e[4], e[5], e[6], e[7]
        shp = ctx.scene.shape(x8, y, w8, h, page=2)
        ctx.scene.draw(0, shp, 88 + dx - (w8 << 2), 104 + dy - h, clip=npc.SCENE)
        i = nxt
    ctx.changed()


def run_npc_dialogue(ctx, index: int):
    """DarkMoonEngine::runNpcDialogue: 0 Insal, 1 Calandra, 2 Shorn."""
    g = ctx.game
    if index == 0:
        audio.play(57)
        if (yield from npc.npc_join_dialogue(ctx, 0, 1, 3, 2)):
            npc.set_flags(g, 0x40)
    elif index == 1:
        audio.play(53)
        ctx.dialogue_box()
        yield from ctx.txt(4, wait=False)
        r = (yield from ctx.run_dialogue(-1, NPC1_STRINGS)) - 1
        if r == 0:
            audio.stop()
            yield from _delay(ctx, 3)
            audio.play(91)
            yield from npc.npc_join_dialogue(ctx, 1, 5, 6, 7)
        elif r == 1:
            npc.set_flags(g, 0x20)
    elif index == 2:
        audio.play(55)
        ctx.dialogue_box()
        yield from ctx.txt(8, wait=False)
        r = (yield from ctx.run_dialogue(-1, NPC2_STRINGS)) - 1
        if r == 0:
            if rules.roll_dice(g.rng, 1, 2, -1):
                yield from ctx.txt(9, label=S_OK)
            else:
                yield from npc.npc_join_dialogue(ctx, 2, 102, 103, 104)
            npc.set_flags(g, 8)
        elif r == 1:
            g.player.facing = 0                # _currentDirection = 0


def resurrection_select(ctx):
    """DarkMoonEngine::resurrectionSelectDialogue (special event 3): the dead
    of the party, the remains carried, ABORT. The script's answer: 0 for
    ABORT, otherwise 1 - a raised character has 1 hp; remains become that NPC
    (with room made first)."""
    g = ctx.game
    others = bool(npc.reserve_of(g))                # (our addition) someone waits here: "Others"
    cands = npc.resurrection_candidates(g)[:8 - others]     # ((our fix) ABORT always among the nine buttons)
    labels = [n for n, _ in cands] + ([npc.S_OTHERS] if others else []) + [S_ABORT]
    r = (yield from ctx.run_dialogue(-1, labels)) - 1
    if others and r == len(cands):
        yield from npc.others_select(ctx)          # (our addition: calling someone back is free)
        return 0
    if r >= len(cands):
        return 0
    who = cands[r][1]
    if who < 0:
        yield from new_member(ctx, -who - 1)
    else:
        g.party[who].hp = 1
    return 1


def new_member(ctx, npc_index: int, wait_if_not: bool = False):
    """prepareForNewPartyMember(33, npc + 1), then initNpc(npc) (special event 4:
    Tanglor; and the resurrection's remains). (our addition) With wait_if_not,
    one who couldn't join (the drop list cancelled) waits at the altar."""
    if (yield from npc.prepare_for_new_party_member(ctx, npc.TYPE_BONES, npc_index + 1)):
        npc.init_npc(ctx.game, npc_index)
        return True
    if wait_if_not:
        npc.send_to_cleric(ctx.game, npc_index)
    return False


def reserve_place(game, block: int) -> bool:
    """(our addition) Is this the square where the reserve waits?"""
    from games import T
    place = getattr(T, "RESERVE_PLACE", None)
    return place is not None and (game.level_number, block) == place


def others_or_leave(ctx):
    """(our addition) The altar's powers are spent but someone waits there:
    Others / Leave."""
    ctx.dialogue_box()
    yield from ctx.print_text(npc.S_OTHERS_PROMPT, wait=False)
    if (yield from ctx.run_dialogue(-1, (npc.S_OTHERS, npc.NPC_STRINGS[5][1]))) == 1:
        yield from npc.others_select(ctx)


def rest_npc(game) -> list[str]:
    """DarkMoonEngine::restParty_npc, after a rest of more than 4 hours that
    nothing interrupted: Insal (portrait -1), alive, in a party of at least
    five, leaves with some of its things. Returns the messages to show (none
    if he stays)."""
    insal, count = -1, 0
    for i, c in enumerate(game.party[:6]):
        if not rules.test_character(c, 1):
            continue
        if rules.test_character(c, 2) and c.portrait == -1:
            insal = i
        count += 1
    if insal < 0 or count < 5:
        return []
    reserve = npc.reserve_of(game)
    size = len(reserve)
    npc.remove_character_from_party(game, insal)
    del reserve[size:]                          # (a thief who ran off doesn't wait at the altar)
    if insal < 4:                               # exchangeCharacters(insal, 5 if present, else 4)
        other = 5 if rules.test_character(game.party[5], 1) else 4
        game.party[insal], game.party[other] = game.party[other], game.party[insal]
    game.flags[17] &= ~6                        # clearScriptFlags(6)
    taken: list[str] = []
    if not npc.strip_party_items(game, 1, 1, 1, 1, taken):
        npc.strip_party_items(game, 2, 1, 1, 1, taken)
    npc.strip_party_items(game, 31, 0, 1, 3, taken)
    npc.strip_party_items(game, 39, 1, 0, 3, taken)
    npc.strip_party_items(game, 47, 0, 1, 2, taken)
    if taken:                                   # (our addition) the log says what went
        game.show("Stolen: " + ", ".join(taken) + ".")
    item = npc.create_item_on_current_block(game, 28)
    if item:
        game.items.items[item].value = 26
    return list(S_INSAL_GONE)
