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

"""(our change) EOB2's Medusa Shield ("Polished Shield"), which in the original
only adds armour class: used from a hand it gives the party Reflect, turning
monsters' effects back on them - so the medusae can be turned to stone on the
plates of Azure Tower by their own attack.

The state is on the characters (reflect_ms: Reflect left; reflect_cd_ms: the
shields' cooldown, the same for everyone who was there, so all shields share it)."""
from __future__ import annotations

import games
import rules

SHIELD_TYPE = 57            # ITEMTYPE.DAT: the Polished / Medusa Shield
DURATION_MS = 12000
COOLDOWN_MS = 30000
STONE = 0x20                # a monster's flag: turned to stone (flesh to stone)
PARALYSED_MODE, PARALYSED_TURNS = 10, 15        # a held monster (magicObjectStatusHit)
OWN = object()          # status_attack's source for a character's own doing (a poison drunk): not reflected

MSG_RAISES = "{} raises the shield."
MSG_NOT_READY = "The shield is not ready."
MSG_FADES = "Reflect fades."
MSG_REFLECTED = "Reflected!"


def enabled() -> bool:
    return games.current().id == "eob2"


def is_shield(game, item: int) -> bool:
    return bool(item) and enabled() and game.items is not None and game.items.items[item].type == SHIELD_TYPE


def active(c) -> bool:
    return enabled() and getattr(c, "reflect_ms", 0) > 0 and not c.flags & 8 and c.hp > -10


def is_stone(m) -> bool:
    return enabled() and bool(m.flags & STONE)


def cooldown_left(game) -> int:
    return max((getattr(c, "reflect_cd_ms", 0) for c in game.party), default=0)


def activate(game, ci: int) -> bool:
    if cooldown_left(game) > 0:
        game.show(MSG_NOT_READY)
        return False
    import audio
    game.show(MSG_RAISES.format(game.party[ci].name))
    audio.play(95)
    for c in game.party:
        if c.flags & 1:
            c.reflect_cd_ms = COOLDOWN_MS
            if rules.test_character(c, 3):
                c.reflect_ms = DURATION_MS
    return True


def update(game, dt_ms: int) -> None:
    faded = False
    for c in game.party:
        if getattr(c, "reflect_cd_ms", 0):
            c.reflect_cd_ms = max(0, c.reflect_cd_ms - dt_ms)
        if getattr(c, "reflect_ms", 0):
            c.reflect_ms = max(0, c.reflect_ms - dt_ms)
            faded |= not c.reflect_ms
    if faded:
        game.show(MSG_FADES)


def clear(game) -> None:
    for c in game.party:
        c.reflect_ms = c.reflect_cd_ms = 0


def bounce_status(game, ci: int, status: int, source) -> bool:
    """A monster's (`source`) or a trap's (None) poison, paralysis or petrification meets a character.
    True: Reflect dealt with it."""
    if source is OWN or not active(game.party[ci]):
        return False
    game.show(MSG_REFLECTED)
    if source is not None and source.block:
        if status & rules.FLAG_PETRIFIED:
            source.flags |= STONE                       # (no saving throw: the puzzle must work)
        elif status & rules.FLAG_PARALYSED and not source.kind.immunity_flags & 2:
            source.mode, source.spell_left = PARALYSED_MODE, PARALYSED_TURNS
        game.monsters.changes += 1
    return True


# --- Spells -----------------------------------------------------------------------------

# Monsters' spells whose own effect only looks at the party: what they do to a monster.
PARTY_ONLY = ("monster_cause_critical", "monster_flesh_to_stone", "monster_death_spell", "monster_disintegrate")


def bounce_spell(game, fo) -> bool:
    """A monster's or a trap's spell reaches the party's square. True: someone has Reflect - a
    monster's (fo.source) is turned round, to fly back the way it came."""
    if not any(active(c) for c in game.party if c.flags & 1):
        return False
    game.show(MSG_REFLECTED)
    if fo.source is not None:
        from games import T
        fo.reflected = True
        fo.direction ^= 2
        fo.distance = T.MAGIC_OBJECTS[fo.magic][1]
        fo.flags |= 0x10                            # (it can hit monsters)
    return True


def hit_monsters(game, fo, name: str) -> bool:
    """A reflected spell of PARTY_ONLY reaches a square: what it does to the monsters there.
    True if there were any."""
    import magic
    import spells
    if not game.monsters.count(fo.block):
        return False
    for m in magic.find_block_monsters(game, fo.block, fo.pos, fo.direction, True, True):
        if name == "monster_cause_critical":
            game.combat.damage_monster(m, rules.roll_dice(game.rng, 3, 8, 3), True)
        else:
            spells.status_hit(game, m, 5 if name == "monster_flesh_to_stone" else 4, True, 4)
    return True
