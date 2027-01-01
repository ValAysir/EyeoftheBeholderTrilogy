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
game.py - Game logic and entry point.

Contains the party controller, the world rules (doors, wall clicks, level
scripts, moving between levels) and the main loop. File parsing lives in
assets.py, the script bytecode in script.py, and drawing in renderer.py.

Run:
    python game.py                                 # the launcher (launcher.py)
    python game.py --data-dir path/to/EYE          # the launcher, with that folder
    python game.py --data-dir path/to/EYE --menu   # options skip the launcher:
    python game.py --data-dir path/to/EYE --last            # continue the last save
    python game.py --data-dir path/to/EYE --continue        # resume EOBDATA.SAV
    python game.py --data-dir path/to/EYE --level 2 --skip-title
    python game.py --fullscreen --size 1920x1080 --smooth --aspect --no-map
    python game.py --launcher                      # the launcher, even if told to skip it
    python game.py --help                          # everything

    F11 or Alt+Enter switches between a window and full screen at any time.

Controls:
    W / Up      move forward          Q / Left   turn left
    S / Down    move backward         E / Right  turn right
    A / D       strafe left / right   Space      use the wall ahead
    Mouse       in the view: click the floor near you or ahead to pick up / put
                down items, the upper view to throw what you hold, the wall
                ahead for buttons, levers and niches. The arrow buttons move.
                Click a portrait to open that character's inventory; click a
                hand slot to swap the held item into that hand. In the
                inventory: click slots to take / put items, the arrows for
                the next character, the corner for the stats page, and the
                portrait to close it.
    I           open / close the inventory   Tab  next character's inventory
    PageDown/Up (developer) jump to the next / previous level
    Esc         close what's open (letter, spellbook...), else the camp menu
                (close the window; Camp > Game Options > Quit Game goes back to the main menu)
    C           the camp menu
    F5 / F8     quick save / quick load (a slot of its own, also in the Load menu)
    F11         full screen / window (or Alt+Enter)
    T           print ASCII map
"""

from __future__ import annotations
import games

import argparse
from dataclasses import dataclass

import audio

from assets import (EAST, FLAG_DOOR_CLOSED, FLAG_DOOR_OPEN, FLAG_PASSABLE, FLAG_SHAPE,
                    NORTH, SOUTH, SPECIAL_DOOR_SWITCH, SPECIAL_LEVER_OFF, SPECIAL_LEVER_ON,
                    SPECIAL_NICHE, SPECIAL_NO_PRY, SPECIAL_PRY, SPECIAL_SCRIPT,
                    SPECIAL_SCRIPT_2, SPECIAL_SHAPE_2, SPECIAL_WALL_SHAPE, START_FACING,
                    START_LEVEL, START_X, START_Y, WEST, Level, is_door, load_level)
from script import (ON_CLICK, ON_ENTER, ON_HIT, ON_ITEM_DROP, ON_ITEM_TAKE, ON_LEAVE,
                    ON_ITEM_USED, ON_TIMER, ScriptRunner)

# Grid delta for each facing. y grows southwards, as in the .MAZ file.
DELTAS = {NORTH: (0, -1), EAST: (1, 0), SOUTH: (0, 1), WEST: (-1, 0)}

TICK_MS = 55                 # the original's timer tick (about 18 per second)
BOSS_LEVEL = 12              # (our addition) Xanathar's level (games/eob1: boss_fight)
DOOR_STEP_MS = 5 * TICK_MS   # doors move one of their five frames every 5 ticks
MAX_MOVING_DOORS = 3         # the original animates at most three at once
FLIGHT_STEP_MS = 3 * TICK_MS # thrown things move half a square every 3 ticks
TELEPORTER_MS = 10 * TICK_MS # teleporter sparkles pulse every 10 ticks
MAX_FLYING = 10
FLIGHT_DISTANCE = 12         # half-squares a thrown item travels

# Flying objects: (direction, position in square) -> next position;
# 0x80 set = it moves into the next square.
_FLIGHT_NEXT = (0x82, 0x83, 0x00, 0x01, 0x01, 0x80, 0x03, 0x82,
                0x02, 0x03, 0x80, 0x81, 0x81, 0x00, 0x83, 0x02)
# Where a script-launched object starts in its square, by direction x side.
_LAUNCH_POS = (2, 3, 0, 2, 1, 0, 3, 1)

# Messages from the original (EOB1, English).
MSG_BLOCKED = "You can't go that way."
MSG_NO_FORCE = "Nobody is able to force the door."
MSG_CANT_PICK = "This lock cannot be picked."
TYPE_LOCKPICKS, TYPE_KEY = 28, 38
MSG_FORCED = "The party forces the door."
MSG_FORCE_FAILED = "The party tries to force the door and fails."
# clickedDoorPry: the strongest's chance (d20 under this) by strength (up to 18)
FORCE_DOOR_CHANCE = (1, 1, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 10, 11, 12, 13)
MSG_NO_PRY = "No one is able to pry this door open."


def turn(facing: int, steps: int) -> int:
    """Rotate a facing by 90-degree steps (+1 = clockwise / right)."""
    return (facing + steps) % 4


def block_of(x: int, y: int) -> int:
    """The original numbers squares 0-1023, row by row."""
    return y * 32 + x


@dataclass
class Player:
    x: int
    y: int
    facing: int = NORTH


@dataclass
class Flying:
    """A thrown item on its way (the original's flying objects)."""
    item: int
    block: int
    pos: int
    direction: int
    distance: int = FLIGHT_DISTANCE
    starting: bool = True
    thrown_by_party: bool = True
    attacker: int = -1       # who threw or fired it (-1: a trap)
    weapon: int = 0          # the bow or sling that fired it
    source: object = None    # (our change) the monster whose spell it is, and whether
    reflected: bool = False  # Reflect has turned it back (reflect.py)
    # Flying spells (see magic.py): which kind (-1 = an item), behaviour
    # flags, sprite in THROWN.CPS, and the spell whose effect it carries.
    magic: int = -1
    flags: int = 0
    sprite: int = 0
    callback: int = 0


@dataclass
class MovingDoor:
    block: int
    step: int        # +1 opening, -1 closing
    side: int        # which pair of sides holds the door (0 = N/S, 1 = E/W)


class Game:
    """The world state and the actions that change it.

    Works with or without original data: the demo map simply has no scripts
    and no level changes.
    """

    TICK_MS = TICK_MS
    # (our additions, Preferences - for every game this run, kept in the settings)
    pref_rumble = True                 # the controller shakes when a character is hurt
    pref_buttons = "xbox"              # the controller's button symbols on the hands: xbox / playstation / off

    def __init__(self, level: Level, player: Player, data_dir=None, load_graphics=False,
                 party=None, new_party=None, make_party=None):
        import hud
        hud.apply_colours()                # (trilogy build, E12) this game's GUI colours
        self.data_dir = data_dir
        self.load_graphics = load_graphics
        self.player = player
        self.said: set = set()                 # (our addition) the remarks the party has made (speech.py)
        self.speech_events: dict = {}          # what just happened -> ms it stays news
        self.speech_flags = None               # the global flags at the last look
        self.speech_clock = 1000               # ms to the next look for one (a moment after a game starts)
        self.chat = None                       # (our addition) (who, quote, ms left): the chat box
        self.messages: list[str] = []
        self.flags = [0] * 18              # script flags: per level, [17] = global
        self.saved_levels: dict[int, list] = {}   # level -> walls as left
        self.moving_doors: list[MovingDoor] = []
        self.door_clock = 0
        self.timer_clock = 0
        self.steps = 0
        self._notes: set[str] = set()
        # Items: the global item table, what the party holds, what's flying.
        self.items = None
        self.item_gfx = None
        if data_dir and level.info:
            from items import load_items
            self.items = load_items(data_dir)
            if load_graphics:
                from assets import load_item_graphics
                self.item_gfx = load_item_graphics(data_dir)
        # The party: six places (four characters to start, two for NPCs).
        # `party` is a party already playing (a saved game); `new_party` the
        # four characters just made in character creation.
        from party import default_party, start_party
        if party is not None:
            self.party = party
        elif make_party is not None and self.items is not None:     # (trilogy build) a party transferred
            self.party = make_party(self.items)                    # into this game's item table
        elif new_party is not None:
            self.party = start_party(new_party, self.items)
        else:
            import random as _random           # (the ready-made party: the same kit every time)
            self.party = default_party(self.items, _random.Random(0))
        if party is None and self.items is not None:
            import inventory      # starting armour counts, as at the end of character creation
            for ci, c in enumerate(self.party):
                if c.present:
                    inventory.recalc_armor_class(self, ci)
        import rules
        for ci, c in enumerate(self.party):
            # Start clean: no splats or half-finished attacks (as the
            # original does on loading); poison keeps working.
            c.damage_taken = 0
            c.disabled_slots &= ~3
            c.slot_status[0] = c.slot_status[1] = 0
            c.timers, c.events = [0] * 10, [0] * 10
            if c.present and c.flags & rules.FLAG_POISONED:
                rules.set_char_timer(self, ci, rules.POISON_TICKS, rules.EVT_POISON)
        self.hand = 0                      # item on the mouse cursor (0 = none)
        # Inventory screen: which character it shows (None = the normal
        # party boxes) and which page (1 = items, 2 = stats, 3 = gambits - our addition).
        self.inventory_char: int | None = None
        self.inventory_page = 1
        import gambits
        self.gambit_sheet = gambits.Sheet()    # (our addition) the gambit page's cursor
        self.flying: list[Flying] = []
        self.flight_clock = 0
        # Monsters: the current level's, and those of levels left behind.
        self.monsters = None
        self.mover = None
        self.combat = None
        self.monster_gfx = None
        self.saved_monsters: dict = {}
        # Dice, hunger, the game being lost, a note being read, characters
        # changing places.
        import random
        self.rng = random.Random()
        self.food_clock = 0
        self.defeated = False
        self.parchment: str | None = None      # text of a letter being read
        self.book = None                       # the open spellbook (spells.Book)
        self.camp = None                       # the camp menu while it's open (camp.Camp)
        import journal as J
        self.journal = J.Journal()             # (our addition) quests and side quests found
        self.reserve: list = []                # (our addition) those waiting with the cleric (npc.py)
        self.pad_row = None                    # (our addition) the controller's row of characters
        self.pad_swap = False                  # (our addition) the pad picking characters to swap
        self.pad_cursor = False                # (our addition) last input from the controller
        self.pad_slot = None                   # (our addition) the controller's inventory slot
        self.pad_book = None                   # (our addition) (character, hand, face button) that opened the book
        self.pref_music = True
        self.ambient_clock = 0
        self.load_request = None               # a saved game chosen (camp / defeat screen)
        self.waiting_dialogs: list = []         # dialogs waiting for the one showing
        self.god_mode = False                  # (testing) nothing hurts, nobody starves
        self.rumble = None                     # (our addition) (strength, ms) for the main loop to play
        import hitfx
        self.hitfx = hitfx.HitFx()             # (our addition) slashes, and the damage on the monsters
        self.solved: dict[int, set] = {}      # (our addition) per level: puzzle blocks whose script has acted
        self._puzzles: dict = {}
        self.look_slot = None                  # (our addition) the inventory slot under the mouse
        self.autosave_due = False              # (our addition) arrived at another level: autosave
        self.ending = False                    # Xanathar is dead: the ending is showing
        self.finale_due = False                # Xanathar was killed in a fight: the ending next
        self.ending_movie = None               # (step 112) the ending as a movie (hires/<game>/video/Ending.*)
        self.scenes = []                       # (E8) the dialogue-box scenes played (play_scene), in order
        self.ice_storms: list = []             # (our change) magic.IceStorm: the party's, still raging
        self.walls_of_force: list = []         # (EOB2) [level, square, ms left] (spellCallback_start_wallOfForce)
        self.menu_request = False              # back to the main menu
        self.pref_sounds = True
        self.party_effects = 0                 # bless, prayer, detect magic...
        self.explosions: list = []             # magic.Explosion bursts in progress
        self.spell_target = 0
        self.active_spell = 0
        self.parchment_page = 0
        self.swapping: int | None = None       # character picked to change places
        self.swap_flash = 0
        self.teleporter_pulse = 0
        self.teleporter_clock = 0
        self.level = level
        self.gfx = None
        self.runner = None
        # Squares the party has stood on, per level (the automap; our addition).
        self.visited: dict[int, bytearray] = {}
        self.total_steps = self.total_kills = self.play_ms = 0    # (our addition: the Sega CD ending's statistics)
        self._attach_level(level)
        self.mark_visited()

    # -- Messages -------------------------------------------------------------------

    @property
    def message(self) -> str:
        return self.messages[-1] if self.messages else ""

    def message_lines(self, n: int = 2) -> list[str]:
        return self.messages[-n:]

    # (our addition) On the inventory page the message lines describe the
    # item being looked at: the controller's slot, the one under the mouse,
    # or the item held (iteminfo.py).
    def hover(self, pos) -> None:
        """The mouse is at `pos` (original screen coordinates, or None)."""
        import hud as H
        slot = None
        if pos is not None and self.inventory_char is not None and self.inventory_page == 1:
            for i in range(27):
                sx, sy = H.INV_SLOT_X[i], H.INV_SLOT_Y[i]
                if sx - 1 <= pos[0] < sx + 17 and sy - 1 <= pos[1] < sy + 17:
                    slot = i
                    break
        self.look_slot = slot

    def looked_item(self) -> int:
        if self.inventory_char is None or self.inventory_page != 1 or self.items is None:
            return 0
        c = self.party[self.inventory_char]
        slot = self.pad_slot if getattr(self, "pad_row", None) is not None else self.look_slot
        if slot is not None and 0 <= slot < 27 and slot != 16 and c.inventory[slot]:
            return c.inventory[slot]
        return self.hand if self.hand > 0 else 0

    def shown_messages(self) -> list:
        """The messages for the message lines - with the looked-at item's
        description after them while there is one."""
        item = self.looked_item() if ITEM_INFO else 0
        if not item:
            return self.messages
        import iteminfo
        colour = "\x06" + chr(iteminfo.INFO_COLOUR)
        return self.messages + [colour + line for line in iteminfo.describe(self, self.inventory_char, item)]

    def warn(self, text: str) -> None:
        """A message with the warning beep (printWarning)."""
        self.show(text)
        audio.play(79)

    def show(self, text: str) -> None:
        for line in text.replace("\r", "\n").split("\n"):
            if line.strip():
                self.messages.append(line.strip())
        del self.messages[:-MESSAGES_KEPT]
        if PICKED_TEXT in text.lower():        # (our addition: the level's script says a lock was picked)
            self.award(XP_PICK_LOCK)

    def award(self, per_level: int) -> None:
        """(our addition) Experience for the party for a deed the original
        gives none for (a lock picked, a door forced): `per_level` times the
        dungeon level, shared as a monster's is."""
        import rules
        points = per_level * max(1, self.level_number)
        living = sum(1 for c in self.party if rules.test_character(c, 3))
        if not points or not living:
            return
        self.messages.append(MSG_AWARD.format(points // living))
        rules.increase_party_experience(self, points)

    def note(self, text: str) -> None:
        """Something a script asked for that isn't built yet (printed once)."""
        key = f"L{self.level_number}: {text}"
        if key not in self._notes:
            self._notes.add(key)
            print(f"[script] {key}")

    # -- Levels -----------------------------------------------------------------------

    @property
    def level_number(self) -> int:
        return self.level.number

    @property
    def prevent_rest(self) -> int:
        """(E9) The level script's "prevent rest" (EoBInfProcessor::_preventRest),
        kept in EOB2's save file."""
        return int(bool(getattr(self.runner, "prevent_rest", False)))

    @prevent_rest.setter
    def prevent_rest(self, value) -> None:
        if self.runner is not None:
            self.runner.prevent_rest = bool(value)

    def _attach_level(self, level: Level) -> None:
        self.level = level
        keep = self.prevent_rest if getattr(self, "runner", None) is not None else 0
        self.runner = ScriptRunner(self, level.info.script, level.info.triggers) if level.info else None
        if self.runner is not None and keep:   # (EoBInfProcessor keeps _preventRest from level to level)
            self.runner.prevent_rest = True
        self.gfx = None
        if self.load_graphics and self.data_dir and level.info:
            from assets import load_level_graphics, load_level_infos
            # (trilogy build) an EOB2 sub-level replays the earlier ones' decorations (E2)
            earlier = load_level_infos(self.data_dir, level.number)[:level.sub] if level.sub else []
            self.gfx = load_level_graphics(self.data_dir, level.info, earlier=earlier)
        self.timer_clock = 0
        # (trilogy build) EOB2's script timers, each on its own clock (initScriptTimers)
        self.script_timer_clocks = [0] * len(getattr(level.info, "script_timers", []) or [])
        self.steps = 0
        if self.items is not None:
            self.items.enter_level(level.number)
        if level.info and level.info.sound_file:   # (trilogy build) EOB2: loadLevel's loadSoundFile
            audio.use_sound_file(level.info.sound_file + ".ADL", self.data_dir)
        audio.level(level.number, getattr(level, "sub", 0))   # (the Amiga loads its monster sounds)
        self.update_music()                    # (our addition: music files, enhanced version)
        self._attach_monsters(level)

    def _attach_monsters(self, level: Level) -> None:
        """The level's monsters: as the party left them, or as the level starts."""
        import monsters as M
        from games import T
        world = self.saved_monsters.pop(level.number, None)
        extra = getattr(T, "EXTRA_MONSTERS", {}).get(level.number)
        if level.info:
            if extra is not None:                  # (our addition) a third monster sheet, and ours on a new level
                import copy
                level.info = copy.copy(level.info)
                level.info.monster_sets = (list(level.info.monster_sets) + [None, None])[:2] + [extra["sheet"]]
            if world is None:
                world = M.parse_level_monsters(level.info, self.rng)
                if extra is not None:
                    M.add_extra_monsters(world, extra, self.rng)
            else:                              # (E9: monsters from a save take their kind from the level, as
                props = self._monster_props(level)  # parse_level_monsters gives it - EOB2)
                for m in world.monsters:
                    if m.level_kind is None and m.type in props:
                        m.level_kind = M.monster_type_from_props(props[m.type])
            if extra is not None:
                for m in world.monsters:           # (their sheet; a save has room for two)
                    if m.type == extra["type"]:
                        m.shape = 2
            for pair, ticks in level.info.monster_timers:
                if 0 <= pair < 2:
                    world.unit_ticks[pair * 2] = world.unit_ticks[pair * 2 + 1] = ticks
        self.monsters = world or M.MonsterWorld()
        self.mover = M.MonsterMover(self)
        from combat import Combat
        self.combat = Combat(self)
        # Unit timers: even units start a full interval away, odd ones half.
        self.unit_clock = [(t * TICK_MS) // (2 if u & 1 else 1) for u, t in enumerate(self.monsters.unit_ticks)]
        self.idle_clock = 0
        self.monster_gfx = None
        if self.load_graphics and self.data_dir and level.info:
            self.monster_gfx = M.load_monster_graphics(self.data_dir, level.info)

    def _monster_props(self, level: Level) -> dict:
        """(trilogy build) The monster kinds a level's monsters may be: the original keeps one
        table (_monsterProps) that each sub-level's .INF fills in turn, so a sub-level's monsters
        include those its earlier sub-levels placed (a save on 1b: level 1's types 0-7, 1b's .INF
        has only 0). Each sub-level's props over the one before, up to this one."""
        props = {}
        sub = getattr(level, "sub", 0) or 0
        if sub and self.data_dir:
            from assets import load_level_infos
            for info in load_level_infos(self.data_dir, level.number)[:sub]:
                props.update(getattr(info, "monster_props", None) or {})
        props.update(getattr(level.info, "monster_props", None) or {})
        return props

    def load_monster_set(self, slot: int, name: str, layout: int) -> None:
        """(trilogy build) An EOB2 script swaps a monster sheet into slot 0 or 1
        (oeob_loadNewLevelOrMonsters -> loadMonsterShapes)."""
        import copy
        import monsters as M
        info = self.level.info
        if info is None or not 0 <= slot <= 1:
            return
        info = copy.copy(info)
        info.monster_sets = list(info.monster_sets)
        info.monster_sets[slot] = (layout, name)
        self.level.info = info
        if self.load_graphics and self.data_dir:
            self.monster_gfx = M.load_monster_graphics(self.data_dir, info)

    def change_level(self, number: int, block: int, facing: int | None, sub: int = 0) -> None:
        """Go to another level, as the stairs scripts do. Each level keeps
        the state it was left in (doors, levers, changed walls). (trilogy
        build) `sub` is an EOB2 sub-level: going to the other sub-level of the
        same level keeps that level's walls and monsters too."""
        self._finish_doors()
        self.ice_storms.clear()
        for fo in list(self.flying):       # anything in the air lands where it is
            if fo in self.flying:          # (a landing script may have moved the others: EOB2's stairs)
                self._end_flight(fo)
        self.saved_levels[self.level_number] = [list(r) for r in self.level.faces]
        if self.monsters is not None:
            self.saved_monsters[self.level_number] = self.monsters
        new = load_level(self.data_dir, number, sub=sub)
        if new.number != number:
            self.note(f"level {number} could not be loaded")
            return
        if number in self.saved_levels:
            new.faces = [list(r) for r in self.saved_levels[number]]
        self._attach_level(new)
        p = self.player
        p.x, p.y = block % 32, block // 32
        if facing is not None:
            p.facing = facing
        # The original "arrives" with a normal move onto the destination.
        self.move_party(block)
        self.autosave_due = True           # (our addition: the main loop saves to the autosave slot)

    def jump_level(self, number: int) -> bool:
        """Developer shortcut: go to a level where its stairs arrive."""
        if not self.data_dir or not 1 <= number <= games.current().num_levels:
            return False
        if games.current().rules.script_v2:    # (E11a) the stairs table reads EOB1's scripts only
            self.show("(dev) jumping between levels is EOB1's only")
            return False
        if not hasattr(self, "_links"):
            self._links = find_level_links(self.data_dir)
        here = self.level_number
        arrivals = self._links.get((here, number)) or self._links.get((number - 1, number)) \
            or self._links.get((number + 1, number))
        if arrivals:
            block, facing = arrivals[0]
        else:                      # no stairs lead there (level 12): any open square
            start = find_start(load_level(self.data_dir, number))
            block, facing = block_of(start.x, start.y), start.facing
        self.change_level(number, block, facing)
        self.show(f"(dev) jumped to level {number}")
        return True

    # -- Script host interface (used by script.ScriptRunner) ---------------------------

    def _restock_darts(self, block: int) -> None:
        """(our addition) Arm a spent dart trap again when the darts about
        (floors, packs, quivers, the hand, the air) are fewer than the dart
        holes still empty (T.DART_RESTOCK) - darts lost, the quest kept open."""
        import games
        cfg = getattr(games.T, "DART_RESTOCK", None)
        if not cfg or self.level_number != cfg["level"] or block not in cfg["traps"]:
            return
        bit = 1 << cfg["traps"][block]
        if not self.flags[self.level_number] & bit or self.items is None:
            return
        n = cfg["holes_level"]
        if n == self.level_number:
            faces = self.level.faces
        elif n in self.saved_levels:
            faces = self.saved_levels[n]
        else:
            faces = load_level(self.data_dir, n).faces if self.data_dir else None
        if faces is None:
            return
        empty = sum(1 for b in cfg["holes"] if cfg["hole_wall"] in faces[b // 32][b % 32])
        items = self.items.items
        types = cfg["types"]
        mine = [self.hand] + [i for c in self.party for i in c.inventory]
        from party import SLOT_QUIVER
        for c in self.party:
            head = c.inventory[SLOT_QUIVER] if len(c.inventory) > SLOT_QUIVER else 0
            if head:
                mine += self.items.ring_items(head)
        mine += [fo.item for fo in self.flying if fo.magic < 0]
        have = {i for i in mine if 0 < i < len(items) and items[i].type in types}
        have |= {i for i, it in enumerate(items)
                 if i and it.type in types and it.block > 0 and 1 <= it.level <= 16}
        if len(have) < empty:
            self.flags[self.level_number] &= ~bit

    def run_script(self, block: int, event: int) -> None:
        if self.runner:
            if event & ON_ENTER:
                self._restock_darts(block)
            watch = event & (ON_CLICK | ON_ITEM_DROP | ON_HIT | ON_ITEM_USED) and block in self.puzzle_blocks()
            hand = self.hand if watch else 0
            if watch:                          # (our addition: did it change a wall? - the automap's marks;
                before = [list(r) for r in self.level.faces]        #  flags alone don't count: some
            self._resurrection_opened = False                        #  scripts note any click)
            ran = self.runner.run(block, event)
            if ran and event & ON_CLICK:
                self._reserve_after_script(block)
            if watch and ([list(r) for r in self.level.faces] != before
                          or (hand and self.hand != hand)):  # (or it used up the key: a lock of several)
                self.solved.setdefault(self.level_number, set()).add(block)

    _resurrection_opened = False
    def _reserve_after_script(self, block: int) -> None:
        """(our addition, trilogy build) EOB2's altar, its powers spent: those
        waiting there can still be called back (npc.ReserveDialog)."""
        import games
        if not games.current().rules.npcs_v2 or self._resurrection_opened:
            return
        import npc
        import npc_eob2
        if npc_eob2.reserve_place(self, block) and npc.reserve_of(self):
            self.close_inventory()
            self._open_dialog(lambda: npc.ReserveDialog(self))

    # -- (our addition) The automap's marks --------------------------------------------
    # Light blue: items on the floor. Blue: something left to do - a lock, a
    # socket, an altar or a plate that wants an item (its script tests for
    # one and then changes the level: script.wants_item) and hasn't yet done
    # what it does, or a stuck door. Purple: both. A wall's mark goes on the
    # squares the party has stood on beside it.

    MAP_ITEM, MAP_TODO = 1, 2

    def puzzle_blocks(self) -> frozenset:
        info = self.level.info if self.level is not None else None
        if info is None:
            return frozenset()
        cached = self._puzzles.get(self.level_number)
        if cached is None or cached[0] is not info:
            import script
            starts = sorted(o for _f, o in info.triggers.values())
            found = set()
            for b, (_f, start) in info.triggers.items():
                later = [o for o in starts if o > start]
                if script.wants_item(bytes(info.script), start, later[0] if later else len(info.script)):
                    found.add(b)
            cached = self._puzzles[self.level_number] = (info, frozenset(found))
        return cached[1]

    def todo_blocks(self) -> set:
        """Blocks with something left to do (see above)."""
        lvl = self.level
        done = self.solved.get(self.level_number, set())
        out = {b for b in self.puzzle_blocks() if b not in done}
        for y in range(lvl.height):
            for x in range(lvl.width):
                if any(lvl.special_types[f] == SPECIAL_PRY for f in lvl.faces[y][x]):
                    out.add(y * 32 + x)
        return out

    def map_marks(self) -> dict:
        """{block: MAP_ITEM | MAP_TODO} for the automap's squares the party has seen."""
        visited = self.visited_here()
        lvl = self.level
        marks: dict[int, int] = {}
        import journal as J
        key_item = getattr(J._content(), "key_item", None)     # (our addition: EOB2's, marked blue)
        wanted = []
        if self.items is not None:
            for block in list(self.items.queues):
                if not 0 <= block < 1024:
                    continue
                here = [self.items.items[o] for o in self.items.ring(block)]
                if key_item is not None and any(map(key_item, here)):
                    wanted.append(block)
                if visited[block] and any(it.pos < 4 and not (key_item and key_item(it)) for it in here):
                    marks[block] = self.MAP_ITEM
        info = lvl.info
        decorated = {w.wall_id for w in info.walls if w.decoration >= 0 or w.special} if info else set()
        for b in self.todo_blocks():
            if visited[b]:
                marks[b] = marks.get(b, 0) | self.MAP_TODO
                continue
            x, y = b % 32, b // 32
            for side, (dx, dy) in DELTAS.items():
                n = (y + dy) * 32 + (x + dx)
                face = lvl.face(x, y, side) if lvl.in_bounds(x, y) else 0
                if lvl.in_bounds(x + dx, y + dy) and visited[n] and (face in decorated or is_door(face)):
                    marks[n] = marks.get(n, 0) | self.MAP_TODO
        places = getattr(J._content(), "places", None)
        if places is not None and getattr(self, "journal", None) is not None:
            wanted += places(self)
        for b in wanted:                  # (our addition) once the party has been next to it
            x, y = b % 32, b // 32
            if visited[b]:
                marks[b] = marks.get(b, 0) | self.MAP_TODO
                continue
            for side, (dx, dy) in DELTAS.items():
                if not (lvl.in_bounds(x, y) and lvl.in_bounds(x + dx, y + dy)):
                    continue
                n = (y + dy) * 32 + (x + dx)
                face = lvl.face(x, y, side)
                if visited[n] and (not face or face in decorated or is_door(face)):
                    marks[n] = marks.get(n, 0) | self.MAP_TODO
        return marks

    def move_party(self, block: int) -> None:
        """Put the party on a square and run the leave/enter scripts. Nearby
        monsters notice where it was and where it is now (moveParty)."""
        old = block_of(self.player.x, self.player.y)
        if self.mover is not None:
            self.mover.update_all_dests()
        self.player.x, self.player.y = block % 32, block // 32
        number = self.level_number
        self.run_script(old, ON_LEAVE)
        if self.level_number != number:        # the leave script changed level
            return
        self.run_script(block, ON_ENTER)
        if self.mover is not None and self.level_number == number:
            self.mover.update_all_dests()
            self.combat.check_flying()
        if self.level_number == number and block_of(self.player.x, self.player.y) == block:
            import inventory
            inventory.return_thrown_items(self, block)
        self.mark_visited()
        self.steps += 1
        self.total_steps = getattr(self, "total_steps", 0) + 1
        if not getattr(self, "ending", False):     # (our addition) Sega CD's music: level 5's dwarves
            audio.party_moved(self.level_number, block_of(self.player.x, self.player.y))

    def boss_fight(self) -> bool:
        """(our addition) The boss fight is on (its music): the game's rule
        (EOB1: Xanathar has spoken and isn't dead; EOB2: Dran's dragon in its lair)."""
        hook = games.current().boss_fight
        return bool(hook(self)) if hook is not None else False

    def update_music(self) -> None:
        """(our addition) The music files' music for where the party is
        (it goes on if it's already playing). Not once the ending's begun."""
        if getattr(self, "ending", False) or getattr(self, "level", None) is None:
            return
        import segacut
        if segacut.voice_active():              # (a Sega CD voice is on: the music comes back after the conversation)
            return
        audio.level_music(self.level_number, self.boss_fight(), block_of(self.player.x, self.player.y))

    def note_used(self, block: int) -> None:
        """(our addition) A script here took the item in hand."""
        journal = getattr(self, "journal", None)
        if journal is not None:
            journal.note(f"used:{self.level_number}:{block}")

    def mark_visited(self) -> None:
        """The party's square goes on the automap."""
        x, y = self.player.x, self.player.y
        if 0 <= x < 32 and 0 <= y < 32:
            self.visited.setdefault(self.level_number, bytearray(1024))[y * 32 + x] = 1
        journal = getattr(self, "journal", None)
        if journal is not None:                    # (our addition) a side quest's place found
            import journal as J
            q = journal.visit(self.level_number, x, y)
            if q is not None:
                self.show(J.MSG_NEW_ENTRY.format(q.title))
            self.update_journal()

    def _note_puzzle_walls(self, journal) -> None:
        """(E11b, our addition) A side quest's puzzle wall changed from how the
        level starts (a carving singing, a grave dug, the tooth in place): noted.
        Read from this level, or a level left (as the save keeps it)."""
        import journal as J
        for q in J._content().SIDE_QUESTS:
            for lv, block, side, start in q.done_walls:
                faces = self.level.faces if lv == self.level_number else self.saved_levels.get(lv)
                if not faces:
                    continue
                f = faces[block // 32][block % 32]
                if any(v != start for v in f) if side < 0 else f[side] != start:
                    journal.note(J.wall_event(lv, block, side))

    def update_journal(self) -> None:
        """(our addition) The journal takes in the story so far (flags,
        what the party carries) and says if anything was written."""
        journal = getattr(self, "journal", None)
        party = getattr(self, "party", None)
        if journal is not None:                  # (E11b) the levels been on: here, and every one left
            for n in {self.level_number, *self.saved_levels}:
                journal.note(f"level:{n}")
            self._note_puzzle_walls(journal)
            import journal as J
            observe = getattr(J._content(), "observe", None)
            if observe is not None:              # (our addition) the game's own facts
                observe(self, journal)
        if journal is None or party is None:
            return
        carried = []
        items = getattr(self, "items", None)
        if items is not None:
            n = len(items.items)
            held = [i for c in party[:6] if c.present for i in c.inventory]
            held.append(getattr(self, "hand", 0))
            carried = [(items.items[i].type, items.items[i].value) for i in held if 0 < i < n]
        for msg in journal.update(self.flags, carried):
            self.show(msg)

    def visited_here(self) -> bytearray:
        return self.visited.setdefault(self.level_number, bytearray(1024))

    # -- Doors ------------------------------------------------------------------------

    def _door_side(self, block: int) -> int:
        x, y = block % 32, block // 32
        return 0 if self.level.wall_flags[self.level.face(x, y, 0)] & FLAG_SHAPE else 1

    def _bump_door(self, block: int, side: int, step: int) -> None:
        x, y = block % 32, block // 32
        f = list(self.level.faces[y][x])
        f[side] += step
        f[side ^ 2] += step
        self.level.faces[y][x] = tuple(f)

    def _start_door(self, block: int, step: int) -> None:
        """Start a door moving (+1 = open, -1 = close), like the original."""
        x, y = block % 32, block // 32
        if not self.level.in_bounds(x, y):
            return
        side = self._door_side(block)
        flags = self.level.wall_flags[self.level.face(x, y, side)]
        if step < 0 and not flags & FLAG_PASSABLE:     # already closed / closing
            return
        if step > 0 and flags & FLAG_PASSABLE:         # already open
            return
        door = next((d for d in self.moving_doors if d.block == block), None)
        if door is None:
            if len(self.moving_doors) >= MAX_MOVING_DOORS:
                self._jump_door(block, side, step)
                return
            door = MovingDoor(block, step, side)
            self.moving_doors.append(door)
        door.step, door.side = step, side
        # Leave the end position straight away so the first frame shows at once.
        at_end = FLAG_DOOR_CLOSED if step > 0 else FLAG_DOOR_OPEN
        if flags & at_end:
            self._bump_door(block, side, step)
            audio.here(self, 4 if step < 0 else 3)

    def _jump_door(self, block: int, side: int, step: int) -> None:
        x, y = block % 32, block // 32
        for _ in range(5):
            self._bump_door(block, side, step)
            if self.level.wall_flags[self.level.face(x, y, side)] & (FLAG_DOOR_OPEN | FLAG_DOOR_CLOSED):
                break

    def _finish_doors(self) -> None:
        for d in self.moving_doors:
            self._jump_door(d.block, d.side, d.step)
        self.moving_doors.clear()

    def destroy_wall_of_force(self, wall) -> None:
        """destroyWallOfForce: the square's sides open again - on its own level,
        even if the party has left it (our fix: the original clears that square
        on the level the party is on)."""
        level, block, _left = wall
        if wall in self.walls_of_force:
            self.walls_of_force.remove(wall)
        x, y = block & 31, block >> 5
        if level == self.level_number:
            self.level.faces[y][x] = (0, 0, 0, 0)
        elif level in self.saved_levels:
            self.saved_levels[level][y][x] = (0, 0, 0, 0)

    def open_door(self, block: int) -> None:
        self._start_door(block, +1)

    def lock_of(self, block: int):
        """(our addition) What the block's script does with a clicked item:
        "pickable" (lock picks can open it), "unpickable" (a key lock that
        picks can't open - keys only, or picks that always fail: "failed
        lock pick attempt." with no way to "the lock has been picked!"), or
        None (no lock). Read from its script: the original's locks test the
        item in hand's type (keys 38, lock picks 28)."""
        info = self.level.info
        if info is None or block not in info.triggers:
            return None
        start = info.triggers[block][1]
        ends = [o for _f, o in info.triggers.values() if o > start]
        end = min(ends) if ends else len(info.script)
        code = bytes(info.script[start:end])
        if games.current().rules.script_v2:
            # (trilogy build) EOB2's scripts: the hand item's type pushed as a number
            # (e7 e1 d2 <t> 00); success is the message "you pick the lock!"
            import script as S
            hand_is = lambda t: bytes([0xE7, 0xE1, 0xD2, t, 0]) in code
            data = bytes(info.script)
            ops, _err = S.walk(data, start, end)
            picked = any(c == -8 and "pick the lock!" in (S.string_at(data, d) or "") for _p, c, d, _j in ops)
        else:
            hand_is = lambda t: bytes([0xE7, 0xE1, t]) in code      # (hand item's type, == t)
            picked = b"lock has been picked" in code
        if hand_is(TYPE_LOCKPICKS) and picked:
            return "pickable"
        return "unpickable" if hand_is(TYPE_LOCKPICKS) or hand_is(TYPE_KEY) else None

    def find_lockpicks(self):
        """(party index, slot) of lock picks anyone carries - if there's a
        thief in the party to use them - else None."""
        from party import CLASS_FLAGS, SLOT_QUIVER
        if self.items is None or not any(c.present and CLASS_FLAGS[c.cls] & 8 for c in self.party):
            return None
        for ci, c in enumerate(self.party):
            if not c.present:
                continue
            for slot, item in enumerate(c.inventory):
                if item and slot != SLOT_QUIVER and self.items.items[item].type == TYPE_LOCKPICKS:
                    return ci, slot
        return None

    def pick_lock(self, block: int) -> bool:
        """(our addition) A lock clicked with nothing in hand, a thief in the
        party and lock picks in someone's pack: a lock that takes picks gets
        them (its script runs as if they were in hand - succeeding, failing,
        breaking them as the original does; unbroken, they go back); one
        that doesn't: "This lock cannot be picked." at once. False: not a
        lock, or no thief / picks - the click goes on as usual."""
        lock = self.lock_of(block)
        found = self.find_lockpicks() if lock else None
        if found is None:
            return False
        if lock == "unpickable":
            self.show(MSG_CANT_PICK)
            return True
        ci, slot = found
        c = self.party[ci]
        picks = c.inventory[slot]
        c.inventory[slot] = 0
        self.hand = picks
        try:
            self.run_script(block, ON_CLICK)
        finally:
            if self.hand == picks:                     # (not broken: back where they were)
                self.hand = 0
                if not c.inventory[slot]:
                    c.inventory[slot] = picks
                else:
                    self.set_hand(picks, announce=False)
            self.items.changes += 1
        return True

    def force_door(self, block: int, side: int) -> None:
        """The strongest conscious member tries to force a stuck door
        (clickedDoorPry): a d20 under FORCE_DOOR_CHANCE[strength] opens it,
        the door becoming an ordinary one (wall 30 -> 8, else 18)."""
        import rules
        best = None
        for c in self.party[:6]:
            if not rules.test_character(c, 0x0D):
                continue
            if best is None or c.strength + c.strength_ext >= best.strength + best.strength_ext:
                best = c
        import games
        from games import T
        if best is None:
            self.show(games.text("MSG_NO_FORCE", MSG_NO_FORCE))
            return
        if rules.roll_dice(self.rng, 1, 20) < FORCE_DOOR_CHANCE[min(18, best.strength)]:
            self.show(games.text("MSG_FORCED", MSG_FORCED))
            self.award(XP_FORCE_DOOR)
            x, y = block % 32, block // 32
            door = 8 if self.level.face(x, y, side) == T.PRY_DOOR_WALL else 18     # (EOB2's: 51)
            self.level.set_face(x, y, side, door)
            self.level.set_face(x, y, side ^ 2, door)
            self.open_door(block)
        else:
            self.show(games.text("MSG_FORCE_FAILED", MSG_FORCE_FAILED))

    def close_door(self, block: int) -> None:
        if block != block_of(self.player.x, self.player.y):
            self._start_door(block, -1)

    def door_switch(self, block: int) -> None:
        """Press a door's button: reverse a moving door, else open/close it."""
        if block == block_of(self.player.x, self.player.y):
            return
        door = next((d for d in self.moving_doors if d.block == block), None)
        if door:
            step = -door.step
        else:
            x, y = block % 32, block // 32
            side = self._door_side(block)
            step = -1 if self.level.wall_flags[self.level.face(x, y, side)] & FLAG_PASSABLE else 1
        self._start_door(block, step)

    # -- Time ---------------------------------------------------------------------------

    def on_character_damaged(self, ci: int) -> None:
        """rules.inflict_damage calls this: show the splat, and see whether
        that was the last one standing."""
        # (our addition: the controller shakes - harder when the character falls)
        if self.pref_rumble and self.camp is None and 0 <= ci < len(self.party):
            shake = RUMBLE_DOWN if self.party[ci].hp <= 0 else RUMBLE_HIT
            if self.rumble is None or shake[0] > self.rumble[0]:
                self.rumble = shake
        self.check_party_status()

    def _ambient_sound(self, dt_ms: int) -> None:
        """Now and then, dripping water nearby - on the first three levels.
        (trilogy build) EOB2: 27 or 28, on every level (T.AMBIENT_*)."""
        import rules
        from games import T
        self.ambient_clock -= dt_ms
        if self.ambient_clock > 0:
            return
        self.ambient_clock = rules.roll_dice(self.rng, 1, 10, 3) * 18 * TICK_MS
        levels, sounds = T.AMBIENT_LEVELS, T.AMBIENT_SOUNDS
        if (levels is None or self.level_number in levels) and not audio.is_amiga():   # (not on the Amiga)
            here = block_of(self.player.x, self.player.y)
            # (EOB2's pick comes first, as runLoop's arguments: rollDice(1, 2, -1) ? 27 : 28)
            track = sounds[0] if len(sounds) == 1 else sounds[0 if rules.roll_dice(self.rng, 1, 2, -1) else 1]
            audio.env_sound(self, track, (here + rules.roll_dice(self.rng, 1, 12, -1)) & 0x3FF)

    def check_party_status(self) -> bool:
        """Nobody conscious left? Then the game is over (the original
        offers to load a saved game, or quits)."""
        import rules
        if not self.defeated and any(c.present for c in self.party) and rules.party_defeated(self):
            self.defeated = True
            self.hand = 0
            self.inventory_char = None
            self.show("\x06\x06Your party has been defeated.\x06\x0F")
            import games
            extra = games.current().defeat_extra          # (E8: EOB2's Kheldran, checkPartyStatusExtra)
            if extra is not None and extra(self) and self.load_graphics:
                import menus
                self._open_dialog(menus.DefeatDialog)     # (the question after his scene)
            else:
                self._defeat_screen()
        return self.defeated

    CHAT_MS = 5000                             # (our addition) how long the chat box shows a line

    def character_said(self, index: int, text: str) -> None:
        """(our addition) A character's line ('Name: "..."'): the chat box shows its quote with
        their portrait (the enhanced graphics) for CHAT_MS; a new line replaces it."""
        quote = text.split(":", 1)[1].strip() if ":" in text else text
        if len(quote) >= 2 and quote[0] == '"' and quote[-1] == '"':
            quote = quote[1:-1]
        self.chat = (index, quote, self.CHAT_MS)

    def update(self, dt_ms: int) -> None:
        """Advance timers: door animation and timed level scripts."""
        self.play_ms = getattr(self, "play_ms", 0) + dt_ms
        chat = getattr(self, "chat", None)
        if chat is not None:                   # (its time runs on under the camp or a dialog)
            self.chat = (chat[0], chat[1], chat[2] - dt_ms) if chat[2] > dt_ms else None
        self.hitfx.update(dt_ms)
        self._update(dt_ms)
        audio.flush(self)                      # sounds held back this frame play now
        audio.hold_music(self._in_encounter())  # (our addition) the music waits till it's over

    def _in_encounter(self) -> bool:
        """A conversation or a script's scene on screen (an NPC, a dialogue, a map)."""
        import npc
        import scriptdialog as SD
        return isinstance(self.camp, (npc.NpcDialog, SD.ScriptDialog))

    def _update(self, dt_ms: int) -> None:
        import rules
        if any(getattr(e, "freezes", False) for e in self.explosions):
            import magic                       # (a vortex: the world waits for it - cone of cold)
            magic.update_explosions(self, dt_ms)
            return
        if self.camp is not None:              # the world waits while the party camps
            self.camp.tick(dt_ms)
            if self.camp.done:
                self._camp_closed()
            return
        if self.ending:                        # the end: back to the menu once read
            if self.parchment is None:
                self.menu_request = True
            return
        if self.finale_due:                    # (killMonsterExtra -> seq_playFinale)
            import games
            hook = games.current().finale      # (E8: EOB1 the letter, EOB2 the end of play)
            if hook is None or hook(self):
                self.finale_due = False
            return
        rules.update_char_timers(self, dt_ms)
        import reflect
        reflect.update(self, dt_ms)            # (our change: the Medusa Shield)
        if self.walls_of_force:                # (EOB2: updateWallOfForceTimers)
            for w in list(self.walls_of_force):
                w[2] -= dt_ms
                if w[2] <= 0:
                    self.destroy_wall_of_force(w)
        if self.ice_storms:
            import magic
            magic.update_storms(self, dt_ms)
        if self.swapping is not None:
            self.swap_flash = (self.swap_flash + dt_ms) % (18 * TICK_MS)
        self.food_clock += dt_ms
        if self.food_clock >= rules.FOOD_TICKS * TICK_MS:
            self.food_clock = 0
            rules.update_food(self)
        if self.defeated:
            return
        self.teleporter_clock += dt_ms
        if self.teleporter_clock >= TELEPORTER_MS:
            self.teleporter_clock %= TELEPORTER_MS
            self.teleporter_pulse ^= 1
        self.door_clock += dt_ms
        while self.door_clock >= DOOR_STEP_MS:
            self.door_clock -= DOOR_STEP_MS
            for d in list(self.moving_doors):
                self._bump_door(d.block, d.side, d.step)
                x, y = d.block % 32, d.block // 32
                f = self.level.wall_flags[self.level.face(x, y, d.side)]
                audio.here(self, 5 if f & FLAG_DOOR_CLOSED else (4 if d.step < 0 else 3))
                if self.level.wall_flags[self.level.face(x, y, d.side)] & (FLAG_DOOR_OPEN | FLAG_DOOR_CLOSED):
                    self.moving_doors.remove(d)

        self._update_monsters(dt_ms)
        import gambits
        gambits.update(self, dt_ms)                # (our addition) the party's gambits
        import speech
        speech.update(self, dt_ms)                 # (our addition) ... and their remarks (EOB1)
        self._ambient_sound(dt_ms)
        if self.explosions:
            import magic
            magic.update_explosions(self, dt_ms)

        if self.flying:
            self.flight_clock += dt_ms
            while self.flight_clock >= FLIGHT_STEP_MS and self.flying:
                self.flight_clock -= FLIGHT_STEP_MS
                self._step_flights()
        else:
            self.flight_clock = 0

        info = self.level.info
        if not info or not self.runner:
            return
        import games
        rules_ = games.current().rules
        if info.timer_mode & 1 and info.timer_ticks:
            self.timer_clock += dt_ms
            if self.timer_clock >= info.timer_ticks * TICK_MS:
                self.timer_clock = 0
                self.run_script(0, ON_TIMER)
                if self.combat is not None and rules_.timer_frees_monster_slot:
                    self.combat.free_a_slot()
        if info.timer_mode & 1 and getattr(info, "script_timers", None):   # (trilogy build) EOB2's timers
            clocks = self.script_timer_clocks
            for i, (func, ticks) in enumerate(info.script_timers):
                if i >= len(clocks):
                    break
                clocks[i] += dt_ms
                if ticks and clocks[i] >= ticks * 18 * TICK_MS:          # (initScriptTimers: ticks x 18)
                    clocks[i] = 0
                    self.run_script(func, rules_.script_timer_event)
        if info.timer_mode & 2 and info.script_steps and self.steps > info.script_steps:
            self.steps = 0
            self.run_script(0, ON_TIMER)
            if self.combat is not None and rules_.timer_frees_monster_slot:
                self.combat.free_a_slot()

    def monster_close_attack(self, m) -> None:
        """The mover's hook: a monster next to the party strikes."""
        if self.combat is not None:
            self.combat.monster_close_attack(m)

    def _update_monsters(self, dt_ms: int) -> None:
        """The four monster unit timers, and the idle fidgeting every 25 ticks."""
        if self.monsters is None or self.mover is None:
            return
        self.combat.update(dt_ms)
        for unit in range(4):
            self.unit_clock[unit] -= dt_ms
            while self.unit_clock[unit] <= 0:
                self.unit_clock[unit] += max(1, self.monsters.unit_ticks[unit]) * TICK_MS
                self.mover.update_unit(unit)
        self.idle_clock += dt_ms
        while self.idle_clock >= 25 * TICK_MS:
            self.idle_clock -= 25 * TICK_MS
            self.mover.idle_animation()

    # -- Movement rules ------------------------------------------------------

    def can_move(self, x: int, y: int, direction: int) -> bool:
        """Can the party step from (x, y) one block in `direction`?

        Same rule as the original: only the side of the block being entered
        that faces us matters (moving north checks the target's south side),
        and it must have the "passable" flag. Closed doors don't, open ones do.
        """
        nx, ny = self.level.ahead(x, y, direction)
        if not self.level.in_bounds(nx, ny):
            return False
        if self.monsters is not None and self.monsters.count(block_of(nx, ny)):
            return False                    # a monster stands there
        return self.level.passable(nx, ny, turn(direction, 2))

    def _step(self, direction: int) -> bool:
        p = self.player
        if self.can_move(p.x, p.y, direction):
            self.move_party(block_of(*self.level.ahead(p.x, p.y, direction)))
            return True
        if direction == p.facing and self.talk_ahead():
            return False
        audio.play(29)                              # (our addition: just the thump - no "You can't go that way.")
        return False

    # -- Public actions (one key press = one action) --------------------------

    def move_forward(self) -> bool:
        return self._step(self.player.facing)

    def move_backward(self) -> bool:
        return self._step(turn(self.player.facing, 2))

    def strafe_left(self) -> bool:
        return self._step(turn(self.player.facing, -1))

    def strafe_right(self) -> bool:
        return self._step(turn(self.player.facing, 1))

    def talk_ahead(self) -> bool:
        """(our addition) Walking into or clicking monsters that talk
        (T.TALK_AGAIN) while none of them is hostile: their conversation again."""
        import games
        talk = getattr(games.T, "TALK_AGAIN", {}).get(self.level_number)
        if not talk or self.camp is not None or self.monsters is None:
            return False
        block, script_block, bit = talk
        p = self.player
        if block_of(*self.level.ahead(p.x, p.y, p.facing)) != block:
            return False
        here = [m for m in self.monsters.monsters if m.block == block and m.hp > 0]
        if not here or any(m.flags & 1 for m in here):
            return False
        self.flags[self.level_number] &= ~(1 << bit)
        self.run_script(script_block, ON_ENTER)
        return self.camp is not None

    def turn_left(self) -> None:
        self.player.facing = turn(self.player.facing, -1)

    def turn_right(self) -> None:
        self.player.facing = turn(self.player.facing, 1)

    def use_ahead(self) -> bool:
        """Keyboard 'use': like clicking the right spot on the wall ahead."""
        return self.click_wall(None)

    # -- Clicking the view ----------------------------------------------------------

    # The play screen's movement buttons (original 320x200 coordinates).
    ARROWS = {
        "turn_left": (3, 128, 21, 16), "move_forward": (24, 128, 21, 16), "turn_right": (45, 128, 21, 16),
        "strafe_left": (3, 144, 21, 16), "move_backward": (24, 144, 21, 16), "strafe_right": (45, 144, 21, 16),
    }

    CAMP_BUTTON = (289, 177, 31, 21)

    def escape(self) -> None:
        """Esc (or the pad's Back): close a letter, the spellbook or a swap
        first, otherwise open the camp. (our addition)"""
        if self.parchment is not None:
            self.parchment = None
        elif self.inventory_char is not None and self.inventory_page == 3 and self.gambit_sheet.cancel():
            pass                       # (a gambit's choice list closed)
        elif self.book is not None:
            import spells
            if self.book.casting:
                spells.choose_target(self, None)
            else:
                spells.close_book(self)
        elif self.swapping is not None:
            self.swapping = None
            self.end_pad_swap()
        else:
            self.open_camp()           # (quitting: Camp > Game Options > Quit Game)

    def open_camp(self) -> None:
        """The CAMP button (clickedCamp)."""
        if self.defeated or self.parchment is not None or self.camp is not None:
            return
        import camp
        self.end_pad_swap()
        self.inventory_char = None
        self.camp = camp.Camp(self)
        audio.song("camp")                         # (our addition) Sega CD's camp music (else nothing changes)

    def camp_event(self, kind: str, pos=(0, 0), key: str = "") -> None:
        import camp
        if self.camp is not None:
            self.camp.send(camp.Event(kind, pos[0], pos[1], key))
            if self.camp.done:
                self._camp_closed()

    def _camp_closed(self) -> None:
        """The camp (or a dialog) is over: note a game to load or a return
        to the main menu; a party that fell meanwhile gets the defeat screen."""
        c, self.camp = self.camp, None
        then = getattr(c, "then", None)
        if then is not None:
            then()
        self.update_journal()                      # (our addition) after a conversation, a portal...
        self.update_music()                        # (our addition) e.g. Xanathar's had his say: the fight's music
        if getattr(c, "load_slot", None) is not None:
            self.load_request = c.load_slot
        elif getattr(c, "to_main_menu", False):
            self.menu_request = True
        elif self.defeated:
            self._defeat_screen()
        if self.camp is None and self.waiting_dialogs and self.load_request is None \
                and not self.menu_request:
            self._open_dialog(self.waiting_dialogs.pop(0))

    def start_sequence(self, kind: str, then=None) -> bool:
        """An animation over the view (scripts: Xanathar's death, the
        portal). True if it's showing; `then` is called when it's over."""
        if kind == "finale":                   # (E8: EOB2's script -3)
            self.finale_due = True
            return False
        if not self.load_graphics or self.gfx is None:
            if kind == "xdeath":
                self._finale()
            return False
        if kind == "xdeath":
            self.xdth = True                   # (_xdth: the trap's death - the Sega CD ending 55, else 56)
        if kind == "xdeath" and self.ending_movie is not None:     # (step 112: the movie is the outro)
            self._finale()
            return False
        import sequences
        seq = sequences.view_screen(self)
        if kind == "xdeath":
            self._open_dialog(sequences.CutsceneDialog(seq, sequences.xanathar_death(seq),
                                                       then=self._finale))
        elif kind == "portal":
            self._open_dialog(sequences.CutsceneDialog(seq, sequences.portal(seq), then=then))
        else:
            return False
        return True

    def pause_script(self, kind: str, arg, resume) -> bool:
        """A level script waits for a sequence: the portal, or an NPC
        encounter (npc.py). `resume` carries the script on afterwards.
        False if nothing was shown (the script just carries on).
        (trilogy build) EOB2: "dialogue" (part, args) and "special" n."""
        if kind == "dialogue":
            return self._script_dialogue(*arg, resume=resume)
        if kind == "special":
            return self._special_event(arg, resume)
        if kind == "portal":
            journal = getattr(self, "journal", None)
            if journal is not None:                # (our addition) for the journal's quests
                journal.portal_used(self.flags)
            if self.start_sequence("portal", then=resume):
                return True
            self.update_journal()
            return False
        if kind == "npc":
            import npc

            def talk():
                self.close_inventory()             # (our addition) the conversation in its place
                return npc.NpcDialog(self, arg, then=resume)
            self._open_dialog(talk)
            return True
        return False

    # -- (trilogy build) EOB2's script dialogues and special events (scriptdialog.py) ---

    script_dialogue = None

    def _script_dialogue(self, part: str, args, resume) -> bool:
        """One part of a script dialogue (oeob_dialogue). Only a choice and a
        text with a button wait; the rest are drawn and the script goes on."""
        import scriptdialog as SD
        if part == "restore":                      # restoreAfterDialogueSequence
            if self.script_dialogue is not None:
                audio.play(2)
            self.script_dialogue = None
            return False
        if self.script_dialogue is None or part == "begin":
            self.close_inventory()                 # (as the NPC dialogues: the conversation in its place)
            self.script_dialogue = SD.ScriptDialogue(self)
        d = self.script_dialogue
        if part == "picture":
            d.picture(*args)
            return False
        if part == "box":
            d.box()
            return False
        if part == "message":                      # (printMessage in the box: the script goes on,
            gen = d.say(args[0] + "\r", None)     #  unless the box is full and waits for a click)
            try:
                first = next(gen)
            except StopIteration:
                return False

            def rest(view=first):
                while True:
                    ev = yield view
                    try:
                        view = gen.send(ev)
                    except StopIteration as stop:
                        return stop.value
            self._open_dialog(lambda: SD.ScriptDialog(d, rest(), resume))
            return True
        if part == "choice":
            gen = self._coin_choice(d, *args)
        elif part == "text":
            gen = d.text(*args)
        else:
            return False
        self.close_inventory()
        self._open_dialog(lambda: SD.ScriptDialog(d, gen, resume))
        return True

    def _coin_choice(self, d, text_id: int, labels: list):
        """(our addition) Darkmoon's clerics and priest: while the party carries
        Khelben's coin, a "show coin" button too, which they take as an attack."""
        import games
        answer = getattr(games.T, "COIN_DIALOGUES", {}).get((self.level_number, text_id))
        if answer is None or not self._carries(*games.T.COIN_ITEM):
            return (yield from d.choice(text_id, labels))
        res = yield from d.choice(text_id, list(labels) + [games.T.COIN_LABEL])
        return answer if res == len(labels) + 1 else res

    def _carries(self, type_: int, value: int) -> bool:
        """Is an item of that type and value in a character's inventory or the hand?"""
        if self.items is None:
            return False
        items = self.items.items
        held = [self.hand] + [i for c in self.party[:6] if c.present for i in c.inventory]
        return any(0 < i < len(items) and items[i].type == type_ and items[i].value == value for i in held)

    def _special_event(self, n: int, resume) -> bool:
        """oeob_specialEvent."""
        import scriptdialog as SD
        import npc
        import rules
        if n == 0:                                 # the lightning column
            if self.load_graphics and self.gfx is not None and self.gfx.lightning is not None:
                self._open_dialog(lambda: SD.ScriptDialog(SD.ScriptDialogue(self), SD.lightning(self), resume))
                return True
            return False
        if n == 1:                                 # choose a character (charSelectDialogue)
            d = self.script_dialogue or SD.ScriptDialogue(self)
            self.close_inventory()
            self._open_dialog(lambda: SD.ScriptDialog(d, SD.char_select(d.ctx), resume))
            return True
        if n == 2:                                 # characterLevelGain(the dialogue result)
            ci = self.runner.dialogue_result if self.runner is not None else -1
            if 0 <= ci < len(self.party) and self.party[ci].present:
                c = self.party[ci]
                for i in range(3):
                    if rules.CLASS_TYPES[c.cls][i] < 0:
                        continue
                    need = rules.required_experience(c.cls, i, c.levels[i] + 1)
                    if need is None:
                        continue
                    rules.increase_character_experience(self, ci, (need - c.experience[i] + 1)
                                                        * rules.NUM_CLASSES[c.cls])
            return False
        if n == 5:                                 # the party gives up two items
            npc.delete_party_items(self, 46, 5)
            npc.delete_party_items(self, 46, 6)
            return False
        if n == 6:                                 # loadVcnData(0, 0): the walls' graphics again
            if self.load_graphics and self.data_dir and self.level.info:
                from assets import load_level_graphics, load_level_infos
                earlier = load_level_infos(self.data_dir, self.level.number)[:self.level.sub]
                self.gfx = load_level_graphics(self.data_dir, self.level.info, earlier=earlier)
            return False
        if n in (3, 4):                            # the resurrection; Tanglor joins (npc_eob2.py)
            import npc_eob2
            d = self.script_dialogue or SD.ScriptDialogue(self)
            self.close_inventory()
            if n == 3:
                self._resurrection_opened = True   # (our addition: see run_script)
            body = npc_eob2.resurrection_select(d.ctx) if n == 3 else npc_eob2.new_member(d.ctx, 4, True)
            self._open_dialog(lambda: SD.ScriptDialog(d, body, resume if n == 3 else (lambda _r: resume())))
            return True
        self.note(f"special event {n}")
        return False

    def play_scene(self, name: str, make, then=None) -> bool:
        """(trilogy build, E8) A scene in the dialogue box (EOB2's nightmare,
        Kheldran, Dran's transformation): make(dialogue) is its generator; it
        waits its turn behind a dialog that's showing. Without graphics it
        isn't shown (only recorded). True if it will show."""
        self.scenes.append(name)
        if not self.load_graphics or self.gfx is None:
            if then is not None:
                then()
            return False
        import scriptdialog as SD

        def open_it():
            d = SD.ScriptDialogue(self)
            return SD.ScriptDialog(d, make(d), lambda _r: then() if then is not None else None)
        self._open_dialog(open_it)
        return True

    def _open_dialog(self, dialog) -> None:
        """Show a dialog in the camp's place; one that comes while another
        is showing waits its turn. `dialog` may be a function making it."""
        if self.camp is not None:
            self.waiting_dialogs.append(dialog)
            return
        self.camp = dialog() if callable(dialog) else dialog
        if self.camp.done:
            self._camp_closed()

    def _finale(self) -> None:
        """seq_playFinale: Piergeiron's hall, shown as a letter; closing it
        ends the game."""
        import sequences
        if self.ending:
            return
        if self.ending_movie is not None:      # (step 112) the movie after play, in the letter's place
            self.ending = True
            if self.data_dir:
                import saveload
                if saveload.final_save(self) is not None:
                    print(MSG_FINAL_SAVE)
            self.menu_request = True
            return
        audio.song("finale")
        audio.play(20)
        self.ending = True
        if self.data_dir:                      # (the original's final save, for Eye of the Beholder 2)
            import saveload
            if saveload.final_save(self) is not None:
                self.show(MSG_FINAL_SAVE)
        self.show_parchment(sequences.finale_text(self))

    def _defeat_screen(self) -> None:
        if self.load_graphics and self.camp is None:
            import menus
            self.camp = menus.DefeatDialog()

    def _book_click(self, x: int, y: int) -> bool:
        """Clicks while the spellbook is open (or a target is being chosen).
        Returns True if the click was used up."""
        import hud as H
        import spells

        def inside(rect):
            rx, ry, rw, rh = rect
            return rx <= x < rx + rw and ry <= y < ry + rh

        b = self.book
        if b.casting:                          # "Cast spell on which character?"
            for ci, c in enumerate(self.party):
                if c.present and inside((H.BOX_X[ci & 1], H.BOX_Y[ci >> 1], 64, 50)):
                    spells.choose_target(self, ci)
                    return True
            if inside(H.CAST_ABORT_BUTTON):
                spells.choose_target(self, None)
            return True                        # nothing else works meanwhile
        if b.scroll_slot or not b.open:
            return False
        for i, rect in enumerate(H.BOOK_TAB_BUTTONS):
            if inside(rect):
                spells.click_tab(self, i)
                return True
        for i, rect in enumerate(H.BOOK_LINE_BUTTONS):
            if inside(rect):
                spells.click_line(self, i)
                return True
        if inside(H.BOOK_ABORT_BUTTON):
            spells.close_book(self)
            return True
        scroll = H.BOOK_SCROLL_BUTTON             # (EOB2: the list's scroll button)
        if scroll is not None and inside(scroll):
            spells.click_scroll(self, x >= scroll[0] + (scroll[2] >> 1))
            return True
        return False

    def show_parchment(self, text: str) -> None:
        self.parchment, self.parchment_page = text, 0

    def parchment_next(self) -> None:
        """MORE turns the page; OK on the last page closes the letter."""
        import hud as H
        if self.parchment is None:
            return
        if self.parchment_page + 1 < len(H.parchment_pages(self.parchment)):
            self.parchment_page += 1
        else:
            self.parchment = None

    def right_click_screen(self, pos: tuple[int, int]) -> bool:
        """Right click: use what's in a hand, or pick characters to swap
        places by their names. Closes a letter being read."""
        import actions
        import hud as H
        if self.parchment is not None:
            self.parchment_next()
            return True
        if self.defeated or self.inventory_char is not None:
            return False
        x, y = pos
        for ci, c in enumerate(self.party):
            if not c.present:
                continue
            bx, by = H.BOX_X[ci & 1], H.BOX_Y[ci >> 1]
            if bx <= x < bx + 64 and by <= y < by + 8:
                actions.name_clicked(self, ci)
                return True
            if bx + 32 <= x < bx + 63 and by + 8 <= y < by + 41:
                actions.use_hand(self, ci, 0 if y < by + H.SLOT_DY[1] else 1)
                return True
        return False

    def click_screen(self, pos: tuple[int, int]) -> bool:
        """Handle a left click anywhere on the original 320x200 screen."""
        import hud as H
        x, y = pos
        if self.parchment is not None:
            # Only the MORE / OK button does anything.
            bx, by, bw, bh = H.PARCHMENT_OK
            if bx <= x < bx + bw and by <= y < by + bh:
                self.parchment_next()
            return True
        if self.book is not None and self._book_click(x, y):
            return True
        bx, by, bw, bh = self.CAMP_BUTTON
        if bx <= x < bx + bw and by <= y < by + bh:
            self.open_camp()
            return True
        if self.swapping is not None and self.inventory_char is None:
            # Picking the second character by name finishes a swap.
            import actions
            for ci, c in enumerate(self.party):
                bx, by = H.BOX_X[ci & 1], H.BOX_Y[ci >> 1]
                if c.present and bx <= x < bx + 64 and by <= y < by + 8:
                    actions.name_clicked(self, ci)
                    return True

        def inside(rect):
            rx, ry, rw, rh = rect
            return rx <= x < rx + rw and ry <= y < ry + rh

        if x < 176 and y < 120:
            return self.click_view(pos)
        for action, rect in self.ARROWS.items():
            if inside(rect):
                getattr(self, action)()
                return True
        if x < 176 or y >= 168:
            return False

        if self.inventory_char is None:            # the party boxes
            for ci, c in enumerate(self.party):
                if not c.present:
                    continue
                bx, by = H.BOX_X[ci & 1], H.BOX_Y[ci >> 1]
                if inside((bx, by + 8, 32, 33)):     # portrait: open the inventory
                    self.open_inventory(ci)
                    return True
                if inside((bx + 32, by + 8, 31, 33)):  # hand slots
                    self.hand_slot(ci, 0 if y < by + H.SLOT_DY[1] else 1)
                    return True
            return False

        # The inventory screen
        if inside(H.INV_BUTTON_CLOSE):
            self.close_inventory()
        elif inside(H.INV_BUTTON_PREV):
            self.inventory_step(-1)
        elif inside(H.INV_BUTTON_NEXT):
            self.inventory_step(+1)
        elif inside(H.INV_BUTTON_PAGE):
            self.toggle_inventory_page()
        elif self.inventory_page == 3:
            return self.gambit_click(x, y)
        elif self.inventory_page == 1 and inside(H.INV_BUTTON_EAT):
            self.eat()
        elif self.inventory_page == 1:
            for slot in range(27):
                sx, sy = H.INV_SLOT_X[slot], H.INV_SLOT_Y[slot]
                rect = (sx - 1, sy - 1, 10, 10) if slot in (25, 26) else (sx, sy, 16, 16)
                if inside(rect):
                    self.inventory_slot(slot)
                    return True
            return False
        else:
            return False
        return True

    def click_view(self, pos: tuple[int, int]) -> bool:
        """A click inside the 176x120 view, in original screen coordinates.

        The original's click areas: the middle uses the wall ahead; the
        bottom strip is the party's own square (left/right half) and the
        band above it the square ahead, both for picking up and putting
        down items; with an item in hand the upper part throws it.
        """
        # Same order as the original's button list: the wall ahead first
        # (keyholes, buttons, levers, niches); only if that does nothing,
        # the floor areas, then throwing.
        x, y = pos
        if 24 <= x < 152 and 8 <= y < 104 and self.click_wall(pos):
            return True
        if 24 <= x < 152 and 8 <= y < 104 and not self.hand and self.talk_ahead():
            return True
        if 102 <= y < 120:
            return self.floor_click(0 if x < 89 else 1)
        if 72 <= y <= 100:
            return self.floor_click(2 if x < 89 else 3)
        if self.hand and 8 <= y < 56:
            return self.throw_hand(0 if x < 88 else 1)
        return False

    def click_wall(self, pos: tuple[int, int] | None) -> bool:
        """Use the wall ahead. `pos` is in original 320x200 screen
        coordinates, or None for the keyboard, which counts as hitting
        whatever is there. Returns True if the click did something."""
        p = self.player
        ax, ay = self.level.ahead(p.x, p.y, p.facing)
        if not self.level.in_bounds(ax, ay):
            return False
        return self.wall_action(block_of(ax, ay), p.facing, ON_CLICK, pos)

    def wall_action(self, block: int, direction: int, event: int, pos=None) -> bool:
        """Something touches the side of `block` facing back along
        `direction`: a click (ON_CLICK) or a thrown item (ON_HIT).
        Follows the original's specialWallAction."""
        bx, by = block % 32, block // 32
        side = turn(direction, 2)                   # the side facing the clicker/item
        wall = self.level.face(bx, by, side)
        kind = self.level.special_types[wall]
        flags = self.level.wall_flags[wall]
        trig = self.level.info.triggers.get(block, (0, 0))[0] if self.level.info else 0
        if not kind or not event & (((trig & 0xF8) >> 3) | 0xE0):
            return False
        clicked = event == ON_CLICK

        def in_rect(x1, y1, x2, y2):
            return not clicked or pos is None or (x1 <= pos[0] <= x2 and y1 <= pos[1] <= y2)

        def hit_shape():
            return not clicked or self._hit_decoration(wall, pos)

        if kind == SPECIAL_DOOR_SWITCH:
            if not clicked or self._hit_door_button(wall, pos):
                self.door_switch(block)
                if clicked:
                    audio.play(6)
                return True
            if in_rect(40, 16, 136, 88) and flags & FLAG_DOOR_CLOSED:
                self.show(MSG_NO_PRY)
                return True
        elif kind in (SPECIAL_WALL_SHAPE, SPECIAL_SHAPE_2):
            if hit_shape():
                if clicked and self.hand and self.floor_spot(block):
                    self._floor_spot_click(block)
                elif not (clicked and not self.hand and self.pick_lock(block)):
                    self.run_script(block, ON_CLICK)
                return True
        elif kind in (SPECIAL_LEVER_ON, SPECIAL_LEVER_OFF):
            if hit_shape():
                f = list(self.level.faces[by][bx])
                f[side] += 1 if kind == SPECIAL_LEVER_ON else -1
                self.level.faces[by][bx] = tuple(f)
                self.run_script(block, event)
                return True
        elif kind == SPECIAL_PRY:
            if in_rect(40, 16, 136, 88):
                self.force_door(block, side)
                return True
        elif kind == SPECIAL_NO_PRY:
            if in_rect(40, 16, 136, 88) and flags & FLAG_DOOR_CLOSED:
                self.show(MSG_NO_PRY)
                return True
        elif kind in (SPECIAL_SCRIPT, SPECIAL_SCRIPT_2):
            if not (clicked and not self.hand and self.pick_lock(block)):
                self.run_script(block, event)
            return True
        elif kind == SPECIAL_NICHE and clicked:
            if hit_shape():
                self._use_niche(block)
                return True
        return False

    def floor_spot(self, block: int) -> bool:
        """(our addition) A floor spot: something drawn on the floor of a square you can walk
        onto, whose script wants an item (the tropelet seed's soil on Darkmoon level 6)."""
        lvl = self.level
        bx, by = block % 32, block // 32
        if not lvl.in_bounds(bx, by) or block not in self.puzzle_blocks():
            return False
        return any(lvl.special_types[f] in (SPECIAL_WALL_SHAPE, SPECIAL_SHAPE_2) and lvl.wall_flags[f] & 0x0B
                   for f in lvl.faces[by][bx])

    def _floor_spot_click(self, block: int) -> None:
        """(our addition) A floor spot clicked holding an item: its script runs; if it took
        nothing and changed nothing, "Nothing happens." stands for its lines (EOB2 says "the
        floor feels soft here." to any item)."""
        hand = self.hand
        before = [list(r) for r in self.level.faces]
        lines = []
        own = self.__dict__.get("show")       # (a show of the instance's own, e.g. a test's)
        self.show = lambda text, *a, **k: lines.append((text, a, k))
        try:
            self.run_script(block, ON_CLICK)
        finally:
            if own is None:
                del self.show
            else:
                self.show = own
        if self.hand == hand and [list(r) for r in self.level.faces] == before:
            self.show(MSG_NOTHING_HAPPENS)
            return
        for text, a, k in lines:
            self.show(text, *a, **k)

    # -- Items ---------------------------------------------------------------------------

    def item_name(self, item: int) -> str:
        return self.items.name(item) if self.items else "?"

    def set_hand(self, item: int, announce: bool = True) -> None:
        self.hand = item
        if item and self.items is not None:
            self.items.returning.pop(item, None)   # (picked up by hand: no longer a returning throw)
        if item and announce:
            self.show(self.item_name(item) + " taken.")
        if item:
            self.update_journal()                  # (our addition) the potion, the wand

    def floor_click(self, area: int) -> bool:
        """Pick up from / put down on the floor. Areas 0/1 = near left/right
        of the party's square, 2/3 = the square ahead (original
        clickedSceneDropPickupItem)."""
        if self.items is None:
            return False
        from games import T
        p = self.player
        block = block_of(p.x, p.y)
        if area > 1:
            ax, ay = self.level.ahead(p.x, p.y, p.facing)
            if not self.level.in_bounds(ax, ay):
                return True
            block = block_of(ax, ay)
            if not self.level.wall_flags[self.level.face(ax, ay, turn(p.facing, 2))] & 0x0B:
                return True                       # a wall: nothing to reach
        spot = T.DROP_POS_INDEX[(p.facing << 2) + area]
        if self.hand:
            self.items.place(self.hand, block, spot)
            self.hand = 0
            self.run_script(block, ON_ITEM_DROP)
        else:
            item = self.items.take(block, spot)
            if not item:
                return True
            self.set_hand(item)
            self.run_script(block, ON_ITEM_TAKE)
        return True

    def _use_niche(self, block: int) -> None:
        """Put the held item in a wall niche, or take one out (clickedNiche)."""
        from games import T
        from items import MSG_TOO_LARGE, POS_NICHE
        if self.items is None:
            return
        if self.hand:
            if T.ITEM_SHAPE_MAP[self.items.items[self.hand].icon] <= 14:
                self.show(MSG_TOO_LARGE)
            else:
                self.items.place(self.hand, block, POS_NICHE)
                self.run_script(block, ON_ITEM_DROP)
                self.hand = 0
        else:
            item = self.items.take(block, POS_NICHE)
            if item:
                self.run_script(block, ON_ITEM_TAKE)
                self.set_hand(item)

    # -- Inventory ------------------------------------------------------------------------

    def _next_character(self, start: int, step: int) -> int:
        i = start
        for _ in range(6):
            i = (i + step) % 6
            if self.party[i].present:
                return i
        return start

    def end_pad_swap(self) -> None:
        """(our addition) The pad's swap mode over (a character picked is let go)."""
        if self.pad_swap:
            self.pad_swap = False
            self.pad_target = None
            self.swapping = None

    def open_inventory(self, ci: int) -> None:
        self.end_pad_swap()
        if 0 <= ci < len(self.party) and self.party[ci].present:
            self.inventory_char = ci
            self.inventory_page = 1

    def close_inventory(self) -> None:
        self.inventory_char = None
        self.gambit_sheet.picking = None

    def inventory_step(self, step: int) -> None:
        self.gambit_sheet.picking = None
        if self.inventory_char is not None:
            self.inventory_char = self._next_character(self.inventory_char, step)

    def toggle_inventory_page(self) -> None:
        """The page corner: items -> stats -> gambits (our addition) -> items."""
        self.inventory_page_step(+1)

    def inventory_page_step(self, step: int) -> None:
        self.gambit_sheet.picking = None
        self.inventory_page = (self.inventory_page - 1 + step) % 3 + 1

    def gambit_click(self, x: int, y: int) -> bool:
        """(our addition) A click on the gambit page."""
        import gambits
        import hud as H
        c = self.party[self.inventory_char]
        sheet = self.gambit_sheet
        hit = H.gambit_hit(sheet, c, x, y)
        if hit is None:
            return False
        what = hit[0]
        if what == "toggle":
            sheet.activate(c, 0)
        elif what == "all":                    # (the whole party's switch)
            sheet.cursor = sheet.all_field(c)
            sheet.toggle_all(self.party)
        elif what == "field":
            sheet.activate(c, hit[1])
        elif what == "pick":
            sheet.choose(c, hit[1])
        elif what == "back":
            sheet.cancel()
        elif what in ("up", "down"):
            import gambits
            rows = gambits.PICK_ROWS if sheet.picking is not None else gambits.ROWS_SHOWN
            sheet.scroll(c, -rows if what == "up" else rows)
        return True

    def inventory_slot(self, slot: int) -> None:
        import inventory
        if self.inventory_char is not None and self.inventory_page == 1:
            inventory.inventory_slot_click(self, self.inventory_char, slot)

    def eat(self) -> None:
        import inventory
        if self.inventory_char is not None:
            inventory.eat_held_item(self, self.inventory_char)

    def hand_slot(self, ci: int, hand: int) -> None:
        import inventory
        if 0 <= ci < len(self.party) and self.party[ci].present and self.items is not None:
            inventory.hand_slot_click(self, ci, hand)

    # -- Thrown items -------------------------------------------------------------------------

    def throw_hand(self, side: int) -> bool:
        from games import T
        if not self.hand:
            return False
        p = self.player
        start = T.DROP_POS_INDEX[(p.facing << 2) + side]
        if self.launch(self.hand, block_of(p.x, p.y), start, p.facing):
            self.hand = 0
        return True

    def launch(self, item: int, block: int, pos: int, direction: int, by_party: bool = True,
               attacker: int = -1, weapon: int = 0) -> bool:
        """Start an item flying (original launchObject)."""
        if len(self.flying) >= MAX_FLYING or self.items is None:
            return False
        self.items.place(item, block, pos | 4)
        self.flying.append(Flying(item, block, pos, direction, thrown_by_party=by_party,
                                  attacker=attacker, weapon=weapon))
        # Twang for a bow, whoosh for anything else.
        audio.play(26 if self.items.items[weapon or item].type == 7 else 11)
        return True

    def _step_flights(self) -> None:
        from games import T
        for fo in list(self.flying):
            end = fo.distance == 0
            nxt = _FLIGHT_NEXT[(fo.direction << 2) + (fo.pos & 3)]
            block = fo.block
            new_square = bool(nxt & 0x80)
            if new_square:
                x, y = self.level.ahead(block % 32, block // 32, fo.direction)
                block = block_of(x, y) if self.level.in_bounds(x, y) else block
                fo.starting = False
            pos = nxt & 3
            if fo.magic >= 0:
                import magic
                moved = magic.fly_into(self, fo, block, pos)
            else:
                moved = self._fly_into(fo, block, pos)
            if moved:
                if new_square:
                    self.run_script(block, ON_HIT)
                if fo in self.flying and self._flight_hits(fo, block):
                    end = True
            else:
                import magic
                if fo.magic >= 0 and fo.flags & 0x20 and not magic.settles(self, fo) and not self._flight_hits(fo, fo.block):
                    magic.explode(self, fo.block, fo.magic, fo.direction)
                end = True
            if end and fo in self.flying:
                if fo.magic >= 0:
                    import magic
                    if magic.settles(self, fo):          # (our change: the ice storm stays where it comes down)
                        magic.settle_storm(self, fo)
                self._end_flight(fo)

    def _fly_into(self, fo: Flying, block: int, pos: int) -> bool:
        """Move a flying item on, unless the side it meets stops it; then it
        hits that wall (which can press buttons or trigger scripts)."""
        from games import T
        x, y = block % 32, block // 32
        wall_flags = self.level.wall_flags[self.level.face(x, y, turn(fo.direction, 2))]
        small = T.ITEM_SHAPE_MAP[self.items.items[fo.item].icon] >= 15
        if wall_flags & 1 or fo.starting or (wall_flags & 2 and small):
            self.items.take(fo.block, 0, fo.item)
            self.items.place(fo.item, block, pos | 4)
            fo.block, fo.pos = block, pos
            fo.distance -= 1
            return True
        self.wall_action(block, fo.direction, ON_HIT)
        return False

    def _flight_hits(self, fo: Flying, block: int) -> bool:
        """Does it hit something in this square: a monster, or the party
        (for things not thrown by the party)? See combat.flying_hits."""
        if self.combat is not None:
            return self.combat.flying_hits(fo, block, fo.pos)
        return False

    def _end_flight(self, fo: Flying) -> None:
        if fo.magic >= 0:                     # a spell just vanishes
            if fo in self.flying:
                self.flying.remove(fo)
            return
        it = self.items.items[fo.item]
        it.pos &= 3
        self.flying.remove(fo)
        audio.here(self, 18)                  # it lands
        self.run_script(fo.block, ON_ITEM_DROP)
        self._fall_through(fo.item, fo.block)

    def _fall_through(self, item: int, block: int) -> None:
        """(our addition) An item come to rest in a square the party can't stand
        in - one whose script takes them to another level (a pit) - goes where
        they would. The stairs' own scripts hand items back or send them on; a
        pit's didn't, and what fell in was out of reach for good."""
        it = self.items.items[item]
        if it.level != self.level_number or it.block & 0x3FF != block or item not in self.items.ring(block):
            return
        dest = self.level_exit(block)
        if dest is None:
            return
        level, to = dest
        self.items.take(block, 0, item)
        if level == self.level_number:
            self.items.place(item, to, it.pos & 3)
        else:
            it.level, it.block, it.next, it.prev = level, to, 0, 0
            self.items.changes += 1

    def level_exit(self, block: int):
        """(level, block) a square's script sends the party to on entering it,
        when it changes level (stairs, pits); else None. (Read from the script.)"""
        cache = self.level.__dict__.setdefault("_exits", {})    # (kept with the level: each map its own)
        if block not in cache:
            cache[block] = self._find_exit(block)
        return cache[block]

    def _find_exit(self, block: int):
        import script as S
        info = self.level.info
        trig = info.triggers.get(block)
        if not trig or not trig[0] & 8:
            return None
        data = info.script
        offs = sorted(o for _, o in info.triggers.values())
        end = next((o for o in offs if o > trig[1]), len(data))
        ops, _ = S.walk(data, trig[1], end)
        import games
        v2 = games.current().rules.script_v2
        for pos, cmd, _d, _j in ops:
            if cmd == -20 and pos + 6 <= len(data):
                if v2:
                    if data[pos + 1] != 0xE5:
                        continue
                    return data[pos + 2], (data[pos + 4] | data[pos + 5] << 8) & 0x3FF
                return data[pos + 2], (data[pos + 3] | data[pos + 4] << 8) & 0x3FF
        return None

    def _door_button_rect(self, wall: int):
        """Where a door's button can be clicked (x1, y1, x2, y2), or None."""
        from games import T
        slot = 3 if (12 < wall < 23 or wall == 31) else 0
        entry = self.gfx.door_switches.get(slot) if self.gfx is not None else None
        if entry is None:
            return None
        shape, sx, sy = entry
        x1 = sx + T.SHAPE_COORDS[138] - 4
        y1 = sy - 4
        if self.level_number in getattr(T, "SLIDING_DOOR_LEVELS", ()):   # (EOB1's 4-6: doors slide
            x1 += 4 if wall >= 30 else (wall - T.DOOR_XE[wall]) * 9           #  sideways; not EOB2's)
        return x1, y1, x1 + shape.width + 8, y1 + shape.height + 8

    def _decoration_rects(self, wall: int) -> list:
        """Where the decorations on the wall right ahead can be clicked."""
        out = []
        link = self.gfx.wall_decoration[wall] if self.gfx is not None else 0
        while link > 0:
            deco = self.gfx.decorations[link - 1]
            sid = deco.shapes[1]                    # the size drawn on the wall ahead
            shape = self.gfx.deco_shapes.get(sid) if sid >= 0 else None
            if shape:
                x, y, w, h = deco.xs[1], deco.ys[1], shape.width, shape.height
                if deco.flags & 1:
                    x = 176 - x - w
                out.append((x - 4, y - 4, x + w + 8, y + h + 8))
            link = deco.next
        return out

    def _hit_door_button(self, wall: int, pos) -> bool:
        if pos is None or self.gfx is None:
            return True
        r = self._door_button_rect(wall)
        return r is not None and r[0] <= pos[0] <= r[2] and r[1] <= pos[1] <= r[3]

    def _hit_decoration(self, wall: int, pos) -> bool:
        """Was the click on (or near) a decoration on the wall right ahead?"""
        if pos is None or self.gfx is None:
            return True
        return any(x1 <= pos[0] <= x2 and y1 <= pos[1] <= y2 for x1, y1, x2, y2 in self._decoration_rects(wall))

    def wall_targets(self) -> list[tuple[int, int]]:
        """(our addition, for the controller) The points on the wall ahead
        that a click would do something with - its decorations (levers,
        switches, niches...), a door's button, or the wall itself - in
        original screen coordinates. Follows wall_action's tests."""
        p = self.player
        ax, ay = self.level.ahead(p.x, p.y, p.facing)
        if not self.level.in_bounds(ax, ay) or self.gfx is None:
            return []
        block = block_of(ax, ay)
        wall = self.level.face(ax, ay, turn(p.facing, 2))
        kind = self.level.special_types[wall]
        trig = self.level.info.triggers.get(block, (0, 0))[0] if self.level.info else 0
        if not kind or not ON_CLICK & (((trig & 0xF8) >> 3) | 0xE0):
            return []
        flags = self.level.wall_flags[wall]

        def centre(r):
            return ((r[0] + r[2]) // 2, (r[1] + r[3]) // 2)

        if kind == SPECIAL_DOOR_SWITCH:
            r = self._door_button_rect(wall)
            return [centre(r)] if r else []
        if kind in (SPECIAL_WALL_SHAPE, SPECIAL_SHAPE_2, SPECIAL_LEVER_ON, SPECIAL_LEVER_OFF, SPECIAL_NICHE):
            return [centre(r) for r in self._decoration_rects(wall)]
        if kind == SPECIAL_PRY or (kind == SPECIAL_NO_PRY and flags & FLAG_DOOR_CLOSED):
            return [(88, 52)]
        if kind in (SPECIAL_SCRIPT, SPECIAL_SCRIPT_2):
            return [(88, 52)]
        return []


MSG_NOTHING_HAPPENS = "Nothing happens."   # (our addition) a floor spot, the wrong item


def game_from_original_save(data_dir, save: bytes, load_graphics: bool = False) -> Game:
    """Resume an original EOB1 save (EOBDATA.SAV): see saveload.py."""
    import saveload
    game = saveload.load_save(data_dir, save, None, load_graphics)
    game.show("Game restored.")
    return game


def find_level_links(data_dir) -> dict[tuple[int, int], list[tuple[int, int | None]]]:
    """Every stairs/ladder/pit between levels, found by running each level's
    "party enters" scripts in a sandbox for each facing.

    Returns {(from_level, to_level): [(arrival_block, facing), ...]}.
    Used for the developer level-jump keys and for --level N.
    """
    links: dict[tuple[int, int], list] = {}
    for number in range(1, games.current().num_levels + 1):
        base = load_level(data_dir, number)
        if base.number != number:
            continue
        for block in base.info.triggers:
            for facing in range(4):
                g = Game(load_level(data_dir, number), Player(block % 32, block // 32, facing))
                g.note = lambda text: None
                # (trilogy build) EOB2's change_level has a sub-level too
                g.change_level = lambda to, b, f, sub=0, n=number: links.setdefault((n, to), []).append((b, f))
                try:
                    g.run_script(block, ON_ENTER)
                except Exception:              # (a sandbox without the game's items: EOB2's scripts
                    pass                       #  test what the party carries - not a way down)
    return links


def new_game_from(data_dir, made=None, graphics: bool = False, make_party=None) -> "Game":
    """(trilogy build) A new game at the selected game's start (GameDef.start:
    level, sub-level, x, y, facing): the party made in character creation,
    one transferred (make_party(items) -> party), or the ready-made one."""
    import games
    lv, sub, x, y, facing = games.current().start
    level = load_level(data_dir, lv, sub)
    return Game(level, Player(x, y, facing), data_dir=data_dir, load_graphics=graphics,
                new_party=made, make_party=make_party)


def find_start(level: Level, level_number: int | None = None) -> Player:
    """Where the party starts. Level 1 of the original data uses the game's
    own start; otherwise pick an open block nearest the map centre."""
    lv, sub, sx, sy, sf = games.current().start          # (trilogy build: the game's own start)
    if level.info is not None and level_number == lv and getattr(level, "sub", 0) == sub:
        return Player(sx, sy, sf)
    cx, cy = level.width // 2, level.height // 2
    blocks = sorted(((x, y) for y in range(level.height) for x in range(level.width)),
                    key=lambda b: (b[0] - cx) ** 2 + (b[1] - cy) ** 2)
    for x, y in blocks:
        if level.is_open_block(x, y):
            for d in (NORTH, EAST, SOUTH, WEST):
                dx, dy = DELTAS[d]
                if level.in_bounds(x + dx, y + dy) and level.passable(x + dx, y + dy, turn(d, 2)):
                    return Player(x, y, d)
            return Player(x, y, NORTH)
    return Player(cx, cy, NORTH)
def parse_start(text: str) -> Player:
    """Parse '--start x,y,dir' where dir is N/E/S/W or 0-3."""
    x, y, *rest = text.split(",")
    facing = NORTH
    if rest:
        d = rest[0].strip().upper()
        facing = "NESW".index(d) if d in "NESW" else int(d) % 4
    return Player(int(x), int(y), facing)


def portrait_variants() -> dict:
    """(our addition) The extra portraits in the hi-res folders (hud.PORTRAIT_VARIANTS),
    with the enhanced graphics; none with the original's."""
    import renderer as R
    if not R.GRAPHICS.startswith("enhanced"):
        return {}
    import hud
    from hires import Pack
    return hud.find_portrait_variants(Pack(R.EnhancedRenderer.HIRES_DIRS).files)


def intro_pack():
    """(our addition) The enhanced graphics with any replacement full-screen
    picture (screens/...) in the hi-res folders: those (a hires.Pack) - the
    intro is redrawn with them. Otherwise None."""
    import renderer as R
    if not R.GRAPHICS.startswith("enhanced"):
        return None
    from hires import Pack
    pack = Pack(R.EnhancedRenderer.HIRES_DIRS)
    return pack if any(k.startswith("screens/") for k in pack.files) else None


def show_title(screen, clock, data_dir) -> bool:
    """Show the original title screen until a key or click. False if the window closed."""
    import pygame
    from assets import TITLE_IMAGE, load_image
    from renderer import draw_fullscreen, image_to_surface

    from games import T
    name = getattr(T, "TITLE_IMAGE", TITLE_IMAGE)
    if name is None:                              # (trilogy build, E12) EOB2 has none: on to the menu
        return True
    try:
        title = image_to_surface(load_image(data_dir, name))
    except FileNotFoundError as exc:
        print(f"[game] no title screen: {exc}")
        return True

    audio.song("title")                           # the title music (played once)
    from controllers import MenuPad
    pad = MenuPad()                               # (our addition) a controller's button too
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                return True
            pad.handle(event)
        audio.update()
        draw_fullscreen(screen, title)
        pygame.display.flip()
        if pad.keys(clock.tick(30)):
            return True


def launcher_cfg(cfg: dict, game_id: str, data_dir_arg) -> dict:
    """(trilogy build) The settings the launcher opens with: the chosen game,
    and --data-dir (if given) as that game's folder."""
    out = dict(cfg, game=game_id)
    if data_dir_arg:
        out["data_dirs"] = dict(cfg.get("data_dirs") or {}, **{game_id: str(data_dir_arg)})
        if game_id == "eob1":
            out["data_dir"] = str(data_dir_arg)       # (the older single setting is EOB1's)
    return out


def eob3_launch(cfg: dict) -> dict:
    """(E3-8c) The launcher's rows for EOB3: start, start level, god mode, view; (step 107) Movement;
    (step 109) Map panel."""
    lv = cfg.get("start_level", "start")
    return {"start": cfg.get("start", "intro"), "god": bool(cfg.get("god")),
            "start_level": None if lv == "start" else int(lv), "graphics": cfg.get("graphics"),
            "smooth": bool(cfg.get("smooth_moves", False)),
            "map_panel": cfg.get("map_panel", True)}                      # (step 109)


def eob3_folder(cfg: dict, data_dir_arg) -> str | None:
    """(EOB3) The folder with EYE.RES the AESOP engine is given: --data-dir,
    else the launcher's (remembered, or found as the launcher finds it)."""
    if data_dir_arg:
        return str(data_dir_arg)
    import settings
    remembered = settings.data_dir_for(cfg, "eob3")
    import launcher
    return launcher.find_data_dir(remembered, "eob3") or remembered


def main() -> None:
    parser = argparse.ArgumentParser(description="Eye of the Beholder (PC) clone - needs the original game's files")
    parser.add_argument("--data-dir", help="folder with the extracted original files")
    parser.add_argument("--game", choices=sorted(games.REGISTRY),
                        help="(trilogy build) which game: eob1 (Eye of the Beholder) or eob2 (... II); "
                             "default: the last one played")
    parser.add_argument("--level", type=int, default=None,
                        help="start on this level (default: the game's own start)")
    parser.add_argument("--start", help="start position as x,y,dir (e.g. 10,15,N)")
    parser.add_argument("--skip-title", action="store_true",
                        help="go straight to the dungeon (with the ready-made party)")
    parser.add_argument("--default-party", action="store_true",
                        help="skip character creation and play the ready-made party")
    parser.add_argument("--mute", action="store_true", help="no music or sound effects")
    parser.add_argument("--sega-scenes", action="store_true",
                        help="(our addition) the Sega CD cutscene viewer (needs the disc in EOB1's segacd folder)")
    parser.add_argument("--movies", choices=("original", "enhanced", "segacd", "enhanced_segacd"),
                        help="(our addition) enhanced: the intro as hires/<game>/video/Intro.mkv, if it's there; "
                             "segacd / enhanced_segacd: the Sega CD disc's cutscenes (EOB1)")
    parser.add_argument("--amiga", dest="sound", action="store_const", const="amiga",
                        help="the Amiga version's music and sounds (needs its files)")
    parser.add_argument("--adlib", dest="sound", action="store_const", const="adlib",
                        help="the PC version's AdLib music and sounds")
    parser.add_argument("--no-intro", action="store_true", help="show the title picture instead of the intro")
    parser.add_argument("--god", action="store_true",
                        help="god mode (for testing): the party takes no damage and doesn't starve")
    parser.add_argument("--wireframe", action="store_true", help="use the simple wireframe view")
    parser.add_argument("--enhanced", dest="graphics", action="store_const", const="enhanced",
                        help="enhanced (high-resolution) graphics: redrawn pictures, the rest enlarged")
    parser.add_argument("--enhanced-smooth", dest="graphics", action="store_const", const="enhanced_smooth",
                        help="enhanced graphics, enlarging the originals smoothly (Scale2x)")
    parser.add_argument("--enhanced-ui", dest="graphics", action="store_const", const="enhanced_ui",
                        help="enhanced graphics but the 3D view's pictures the original's")
    parser.add_argument("--original-graphics", dest="graphics", action="store_const", const="original",
                        help="the original graphics")
    parser.add_argument("--hires-dir", metavar="DIR", help="folder with redrawn pictures (enhanced graphics)")
    parser.add_argument("--layout", choices=("wide", "wide_16_9", "original"),
                        help="the enhanced graphics' screen: wide (16:10), wide_16_9 or the original's")
    parser.add_argument("--hires-scale", type=int, metavar="N",
                        help="how many times the original size the enhanced graphics draw (default 6)")
    parser.add_argument("--continue", dest="resume", nargs="?", const="", metavar="SAVE",
                        help="resume an original EOB1 save (default: EOBDATA.SAV in the game folder)")
    parser.add_argument("--last", action="store_true", help="continue the last saved game")
    parser.add_argument("--menu", action="store_true", help="go straight to the main menu (no intro)")
    parser.add_argument("--launcher", action="store_true", help="show the launcher")
    parser.add_argument("--no-launcher", action="store_true",
                        help="don't show the launcher (use the options given, or the remembered ones)")
    parser.add_argument("--fullscreen", dest="fullscreen", action="store_const", const=True,
                        help="full screen (F11 or Alt+Enter switches at any time)")
    parser.add_argument("--window", dest="fullscreen", action="store_const", const=False, help="in a window")
    parser.add_argument("--size", metavar="WxH", help="the window's (or full screen's) size, e.g. 1920x1080")
    parser.add_argument("--smooth", dest="scaling", action="store_const", const="smooth",
                        help="scale smoothly to fill the screen")
    parser.add_argument("--sharp", dest="scaling", action="store_const", const="sharp",
                        help="scale by whole numbers only (crisp pixels)")
    parser.add_argument("--aspect", action="store_const", const=True,
                        help="stretch to the 4:3 shape of the original's monitors")
    parser.add_argument("--no-map", dest="map_panel", action="store_const", const=False,
                        help="no map panel beside the game")
    parser.add_argument("--auto-map", dest="map_panel", action="store_const", const="auto",
                        help="a map panel showing only where the party has walked")
    args = parser.parse_args()

    # Imported here so the logic above stays usable without Pygame (tests, tools).
    import sys
    import pygame
    import settings
    from renderer import PANEL_W, ClassicRenderer, Renderer, ascii_map

    pygame.mixer.pre_init(audio.RATE, -16, 2, 1024)
    pygame.init()

    # The launcher: shown when the game is started with no options (or with
    # --launcher), unless it's been told not to show itself.
    cfg = settings.load()
    # (trilogy build) which game: --game, else the last one played
    game_id = args.game or cfg.get("game") or "eob1"
    if game_id not in games.REGISTRY:
        game_id = "eob1"
    games.select(game_id)
    import hud as _hud; _hud.apply_colours()    # (E12) the game's GUI colours
    given = [a for a in sys.argv[1:]
             if a.startswith("--") and a.split("=")[0] not in ("--data-dir", "--launcher", "--game")]
    if args.launcher or (not given and not args.no_launcher and cfg.get("show_launcher", True)):
        import launcher
        chosen = launcher.run(launcher_cfg(cfg, game_id, args.data_dir))
        if chosen is None:
            pygame.quit()
            return
        cfg = chosen
        game_id = cfg.get("game") or game_id
        games.select(game_id)
        import hud as _hud; _hud.apply_colours()    # (E12) the game's GUI colours
        given = []
    import hud as _hud                          # (our addition) Portraits: enhanced / segacd / original
    style = cfg.get("portraits") if cfg.get("portraits") in ("enhanced", "original", "segacd") else "enhanced"
    if style == "segacd" and _hud.find_face_disc() is None:
        print("[faces] Portraits: Sega CD, but no disc in EOB1's segacd folder: the enhanced faces")
        style = "enhanced"
    _hud.FACE_STYLE = style
    if args.sega_scenes or (not given and cfg.get("start") == "scenes"):     # (our addition: segaviewer.py)
        import segaviewer
        cue = _hud.find_face_disc()
        if cue is None:
            print("[sega] no Sega CD disc in EOB1's segacd folder")
        else:
            segaviewer.run(pygame.time.Clock(), cue, muted=cfg.get("sound") == "off", fullscreen=bool(cfg.get("fullscreen")))
        pygame.quit()
        sys.exit(0)
    if not games.current().playable:
        print(f"{games.current().title} isn't playable yet.")
        pygame.quit()
        sys.exit(2)
    if games.current().engine == "aesop":      # (EOB3) its own scripts, on the AESOP interpreter
        folder = eob3_folder(cfg, args.data_dir)
        pygame.quit()
        from aesop import host
        launch = {} if given else eob3_launch(cfg)      # (the launcher's rows, as EOB1/2's below)
        sys.exit(host.run(folder, layout=args.layout, aspect=args.aspect,      # (--layout, --aspect, else the settings)
                          god=args.god or launch.get("god", False), graphics=args.graphics or launch.get("graphics"),
                          start=launch.get("start"), start_level=launch.get("start_level"),
                          smooth=launch.get("smooth", bool(cfg.get("smooth_moves", False))),     # (step 107)
                          map_panel=launch.get("map_panel", cfg.get("map_panel", True)))[0])     # (step 109)
    if not given:
        # the launcher's (or the remembered) choices, as if given as options
        if not args.data_dir:                  # (as the launcher: the remembered folder, else one found)
            import launcher
            args.data_dir = (launcher.find_data_dir(settings.data_dir_for(cfg, game_id), game_id)
                             or settings.data_dir_for(cfg, game_id))
        start = cfg.get("start", "intro")
        args.no_intro = start == "title"
        args.menu = start == "menu"
        args.last = start == "last"
        if start == "original":
            args.resume = ""
        args.skip_title = start == "quick"
        args.movies = args.movies or cfg.get("movies")
        args.music = getattr(args, "music", None) or cfg.get("music", "enhanced")
        args.mute = cfg.get("sound") == "off"
        args.sound = None if args.mute else cfg.get("sound")
        args.god = bool(cfg.get("god"))
        lv = cfg.get("start_level", "start")
        args.level = None if lv == "start" else int(lv)
        args.wireframe = bool(cfg.get("wireframe")) or cfg.get("graphics") == "wireframe"
    if args.data_dir is None:
        import launcher
        args.data_dir = launcher.find_data_dir()
    import segacut                             # (our addition) Movies: Sega CD / Enhanced Sega CD (EOB1's disc)
    args.movies = segacut.configure(args.movies, game_id, _hud.find_face_disc(), bool(args.mute))
    # The enhanced graphics (our addition).
    import paths
    import renderer as R
    R.GRAPHICS = args.graphics or cfg.get("graphics") or "original"
    if R.GRAPHICS == "wireframe":
        args.wireframe, R.GRAPHICS = True, "original"
    import hires as _hires
    _hires.ORIGINAL_VIEW = R.GRAPHICS == "enhanced_ui"          # (our addition: View -> Enhanced UI)
    R.EnhancedRenderer.HIRES_DIRS = tuple(paths.hires_dirs(args.hires_dir or cfg.get("hires_dir"), game_id))
    layout = args.layout or cfg.get("layout") or "wide"        # (our addition: widescreen.py)
    R.LAYOUT = "original" if layout == "original" else "wide"
    R.WideRenderer.ASPECT = "16:9" if layout == "wide_16_9" else "16:10"
    if args.hires_scale:
        R.EnhancedRenderer.SCALE = max(1, args.hires_scale)
    import hud
    hud.PORTRAIT_VARIANTS = portrait_variants() if hud.FACE_STYLE == "enhanced" else {}   # (our addition: extra portraits, e.g. portrait38b)
    # The display: options given win over the remembered settings.
    fullscreen = cfg.get("fullscreen") if args.fullscreen is None else args.fullscreen
    size_key = "fullscreen_size" if fullscreen else "window_size"
    size = cfg.get(size_key)
    if args.size:
        try:
            size = [int(v) for v in args.size.lower().split("x")]
        except ValueError:
            print(f"[game] --size {args.size}: expected WxH")
    map_mode = cfg.get("map_panel", True) if args.map_panel is None else args.map_panel
    ClassicRenderer.SHOW_MAP = bool(map_mode)
    Renderer.AUTO_MAP = map_mode == "auto"
    import display
    disp = display.Display(fullscreen=bool(fullscreen),
                           window_size=None if fullscreen else size,
                           fullscreen_size=size if fullscreen else None,
                           scaling=args.scaling or cfg.get("scaling", "sharp"),
                           aspect=bool(args.aspect if args.aspect is not None else cfg.get("aspect")))
    disp.install()
    ClassicRenderer.SCALE = disp.scale_for(PANEL_W + 24 if ClassicRenderer.SHOW_MAP else 0)

    # (trilogy build) No level chosen: the game's own start (GameDef.start - EOB2's forest,
    # level 4 sub 0, block 171 facing south; EOB1's level 1) - not level 1 for every game.
    start_sub = 0
    if args.level is None:
        args.level, start_sub, sx, sy, sf = games.current().start
        if not args.start:
            args.start = f"{sx},{sy},{sf}"
    level = load_level(args.data_dir, args.level, start_sub)
    player = parse_start(args.start) if args.start else find_start(level, args.level)
    if args.data_dir and level.info and args.level != games.current().start[0] and not args.start:
        # Start where the stairs from the level above arrive.
        arrivals = find_level_links(args.data_dir).get((args.level - 1, args.level))
        if arrivals:
            block, facing = arrivals[0]
            player = Player(block % 32, block // 32, player.facing if facing is None else facing)
    import transitions                         # (our addition) smooth movement, as last chosen
    transitions.ENABLED = bool(settings.load().get("smooth_moves", False))
    import hitfx                               # (our addition) slashes and the damage in the view (Preferences)
    hitfx.ENABLED = bool(settings.load().get("hit_effects", False))
    if not args.mute:
        audio.init(args.data_dir)
        audio.set_backend(args.sound or audio.load_settings().get("sound", "amiga"))
        import combat
        combat.COMBAT_LOG = bool(audio.load_settings().get("combat_log", True))   # (Preferences)
        Game.pref_rumble = bool(audio.load_settings().get("rumble", True))
        style = audio.load_settings().get("buttons", "xbox")
        Game.pref_buttons = style if style in ("xbox", "playstation", "off") else "xbox"
        import segacd
        disc = (segacd.find_disc(args.data_dir) if getattr(args, "music", None) == "segacd"
                and games.current().id == "eob1" else None)
        if disc is not None:                   # (our addition) EOB1's Sega CD music, from the disc
            print(f"[audio] Sega CD music: {audio.use_segacd(disc)} track(s) on {disc.name}")
        elif R.GRAPHICS.startswith("enhanced"):  # (our addition) music files in the hi-res folders
            if getattr(args, "music", None) == "segacd":
                print("[audio] Music: Sega CD, but no disc in the game folder's segacd folder: the music files")
            found = audio.use_music_files(R.EnhancedRenderer.HIRES_DIRS)
            if found:
                print(f"[audio] {found} music file(s) found")
    graphics = bool(args.data_dir) and not args.wireframe
    pygame.display.set_caption("Eye of the Beholder")
    clock = pygame.time.Clock()
    screen = pygame.display.set_mode(ClassicRenderer.window_size() if graphics else Renderer().size)

    hud = None
    if graphics:
        from hud import load_hud_graphics
        hud = load_hud_graphics(args.data_dir)
    import saveload
    saveload.migrate_legacy_saves(paths.save_dir())     # (trilogy build) saves/ -> saves/eob1, once
    saveload.import_original(args.data_dir)

    def new_game(made=None, make_party=None) -> Game:
        return Game(load_level(args.data_dir, args.level, start_sub), Player(player.x, player.y, player.facing),
                    data_dir=args.data_dir, load_graphics=graphics, new_party=made, make_party=make_party)

    game = None
    if args.resume is not None and args.data_dir:
        from pathlib import Path
        from assets import read_game_file
        # (trilogy build, E12) the game's own save files: EOB2's newest of EOBDATA0-5.SAV
        save = Path(args.resume).read_bytes() if args.resume else saveload.latest_original(args.data_dir)
        if save:
            game = game_from_original_save(args.data_dir, save, load_graphics=graphics)
        else:
            names = games.current().tables.ORIGINAL_SAVE_NAMES
            print(f"[game] no {names[0] if len(names) == 1 else names[0] + '-' + names[-1][-5:]} found; "
                  "starting a new game")
    if game is None and args.last and args.data_dir:
        latest = saveload.latest_slot()
        if latest is not None:
            game = saveload.load_slot(args.data_dir, latest[0], load_graphics=graphics)
            if game is not None:
                game.show("Game restored.")
        if game is None:
            print("[game] no saved game to continue")
    if game is None and (args.skip_title or not args.data_dir or not graphics):
        game = new_game()

    # Title, main menu (load / new party / exit), character creation; then
    # play until the window closes, or a defeated party goes back to the menu.
    show_title_first = not args.menu
    while True:
        if game is None:
            if show_title_first:               # the intro (any key or click skips it)
                import sequences
                audio.select_set("intro")
                seq, intro = intro_sequence(args.data_dir, intro_pack())
                if args.no_intro:
                    intro = None
                # (a canvas of just the 320x200 picture - not the map panel's room beside it,
                #  nor a fixed 3x - so the window scales it as big as it fits, centred:
                #  our addition)
                screen = pygame.display.set_mode((320, 200))
                movie = intro_movie(clock, args) if intro is not None else None
                if movie is False:
                    break
                if movie:
                    pass
                elif intro is not None:
                    if not sequences.play_fullscreen(screen, clock, seq, intro, 1):
                        break
                elif not show_title(screen, clock, args.data_dir):
                    break
                screen = pygame.display.set_mode(ClassicRenderer.window_size() if graphics else Renderer().size)
            show_title_first = False
            from games import T as _T
            audio.select_set(_T.MENU_SOUND_SET)    # (trilogy build) EOB2's Amiga: the intro's set
            import menus
            choice, slot = menus.run_main_menu(screen, clock, args.data_dir, hud, ClassicRenderer.SCALE)
            screen = pygame.display.set_mode(ClassicRenderer.window_size() if graphics else Renderer().size)
            if choice == "quit":
                break
            if choice == "intro":                  # (trilogy build, E8) EOB2's RUN INTRODUCTION
                import sequences
                audio.select_set("intro")
                seq, intro = intro_sequence(args.data_dir, intro_pack())
                screen = pygame.display.set_mode((320, 200))
                movie = intro_movie(clock, args)
                if movie is False:
                    break
                if not movie and not sequences.play_fullscreen(screen, clock, seq, intro, 1):
                    break
                screen = pygame.display.set_mode(ClassicRenderer.window_size() if graphics else Renderer().size)
                continue
            if choice == "load":
                game = saveload.load_slot(args.data_dir, slot, load_graphics=graphics)
                if game is None:
                    continue
                game.show("Game restored.")
            elif choice == "transfer":             # (trilogy build) EOB2: an EOB I party carried over
                import transfer
                from menus import main_menu_background
                pal = main_menu_background(args.data_dir)[1]
                got = transfer.run(screen, clock, hud, pal, ClassicRenderer.SCALE)
                screen = pygame.display.set_mode(ClassicRenderer.window_size() if graphics else Renderer().size)
                if got is False:
                    break
                if not got:
                    continue
                chars, old_items, chosen = got
                game = new_game(make_party=lambda items: transfer.make_party(items, chars, old_items, chosen))
            else:
                made = None
                if not args.default_party:
                    import chargen
                    made = chargen.run(screen, clock, args.data_dir, hud, ClassicRenderer.SCALE)
                    screen = pygame.display.set_mode(ClassicRenderer.window_size() if graphics else Renderer().size)
                    if made is False:
                        break
                    if made is None:
                        continue
                game = new_game(made)
        audio.stop_music()                     # (EOB1 has no music in the dungeon)
        audio.select_set("ingame")
        game.god_mode = game.god_mode or args.god
        game.ending_movie = ending_movie_path(args)
        outcome = play(game, screen, clock, new_game)
        if outcome == "quit":
            break
        if isinstance(outcome, tuple):         # a saved game chosen in the camp or after defeat
            game = saveload.load_slot(args.data_dir, outcome[1], load_graphics=graphics)
            if game is not None:
                game.show("Game restored.")
                continue
        movie = play_ending_movie(clock, args, game) if outcome == "menu" and game.ending else None
        if movie is False:                     # (step 112: the window closed during it)
            break
        if outcome == "menu" and game.ending and movie is None:  # (trilogy build: the Amiga version's ending after the letter)
            import sequences
            skipper = sequences.Skipper()
            ending = end_sequence(args.data_dir, game, intro_pack(), skipper)
            if ending is not None:             # (E8: EOB2's finale, full screen; then the main menu)
                screen = pygame.display.set_mode((320, 200))
                if not sequences.play_fullscreen(screen, clock, ending[0], ending[1], 1, skipper=skipper):
                    break
            elif sequences.council_available(args.data_dir):
                if not play_council(clock, args.data_dir, intro_pack()):
                    break
        game = None
        screen = pygame.display.set_mode(ClassicRenderer.window_size() if graphics else Renderer().size)

    pygame.quit()


def intro_movie(clock, args):
    """(our addition) With Movies: Enhanced, the intro as a movie (hires/<game>/video/Intro.*):
    True when it played (or was skipped), False when the window was closed, None when
    there's none to play (or it couldn't be) - the original intro then."""
    import segacut
    if getattr(args, "movies", None) in ("enhanced", "enhanced_segacd"):
        import movies
        import renderer
        path = movies.find(renderer.EnhancedRenderer.HIRES_DIRS, "Intro")
        if path is not None:
            audio.stop_music()
            got = movies.play(clock, path, muted=bool(args.mute))
            if got is not None or not segacut.on():
                return got
    if segacut.on():                            # (the disc's intro: scenes 53 and 54)
        audio.stop_music()
        return segacut.play_intro(clock)
    return None


def intro_sequence(data_dir, pack=None, skip=lambda: False):
    """(trilogy build, E8) The current game's intro (GameDef.intro): a
    SeqScreen and the sequence to run on it."""
    import games
    import sequences
    seq = sequences.SeqScreen(data_dir, record=pack)
    return seq, games.current().intro(seq, skip)


def ending_movie_path(args):
    """(step 112) With Movies: Enhanced, the ending as a movie (hires/<game>/video/Ending.*), else None."""
    import segacut
    if getattr(args, "movies", None) in ("enhanced", "enhanced_segacd"):
        import movies
        import renderer
        path = movies.find(renderer.EnhancedRenderer.HIRES_DIRS, "Ending")
        if path is not None and movies.playable(path):
            return path
    return segacut.ENDING if segacut.on() else None   # (review: else the original's)


def play_ending_movie(clock, args, game):
    """(step 112) Once play has ended with the ending: its movie (in place of EOB1's council and
    EOB2's finale) - True when it played or was skipped, False when the window was closed, None
    when there's none (the original ending then)."""
    path = getattr(game, "ending_movie", None)
    if path is None:
        return None
    import segacut
    if path == segacut.ENDING:                  # (the disc's: 55 the trap, 56 any other death)
        audio.stop_music()
        return segacut.play_ending(clock, bool(getattr(game, "xdth", False)), game)
    import movies
    audio.stop_music()
    return movies.play(clock, path, muted=bool(getattr(args, "mute", False)))


def end_sequence(data_dir, game, pack, skipper):
    """(trilogy build, E8) What plays full screen once play has ended with
    the finale (GameDef.end_sequence: EOB2's Darkmoon finale): a SeqScreen and
    the sequence, or None."""
    import games
    hook = games.current().end_sequence
    if hook is None:
        return None
    import sequences
    seq = sequences.SeqScreen(data_dir, record=pack)
    return seq, hook(seq, game, skipper)


def play_council(clock, data_dir, pack) -> bool:
    """(our addition: the trilogy build) EOB1's council ending
    (EoBAmigaFinalePlayer) in a 320x200 canvas, as the intro; a key, click or
    button ends it. False: the window was closed."""
    import pygame
    import sequences
    seq = sequences.SeqScreen(data_dir, record=pack)
    screen = pygame.display.set_mode((320, 200))
    return sequences.play_fullscreen(screen, clock, seq, sequences.council(seq), 1)


MESSAGES_KEPT = 120             # (our addition: the journal's Log page shows them; EOB keeps what's on screen)
MSG_FINAL_SAVE = "The party is saved for Eye of the Beholder 2: saves/eob1/EOBDATA.SAV"
RUMBLE_HIT, RUMBLE_DOWN = (0.45, 160), (1.0, 450)     # (our addition) a blow lands / a character falls
# (our addition) Experience the original doesn't give: for a lock picked and a
# stuck door forced, this much times the dungeon level, shared by the party.
XP_PICK_LOCK, XP_FORCE_DOOR = 60, 30
PICKED_TEXT = "lock has been picked"       # (what the levels' scripts print)
MSG_AWARD = "Each gains {} xp."
ITEM_INFO = True                # (our addition) the inventory page describes the item looked at
AUTOSAVE = True                 # (our addition) save by itself on arriving at another level
MSG_QUICK_SAVED = "Game saved (quick save)."
MSG_NO_QUICK_SAVE = "There is no quick save yet (F5 saves)."
MSG_CANT_SAVE = "You can't save right now."
MSG_SAVE_FAILED = "The game couldn't be saved."


def mixed_case_names(game) -> None:
    """(our addition) All-capitals names of the party and those waiting with
    the cleric -> "Belwar" (party.mixed_case_name); kept so in saves."""
    from party import mixed_case_name
    for c in list(game.party) + list(getattr(game, "reserve", [])):
        if c is not None and getattr(c, "name", None):
            c.name = mixed_case_name(c.name)


def play(game: Game, screen, clock, new_game):
    """Run the game until the window closes ("quit"), a saved game is to be
    loaded (("load", slot)), or the player goes back to the main menu ("menu")."""
    import pygame
    from renderer import ClassicRenderer, EnhancedRenderer, Renderer, ascii_map, make_renderer
    renderer = make_renderer(game)
    screen = pygame.display.set_mode(renderer.size)
    if isinstance(renderer, EnhancedRenderer):
        mixed_case_names(game)                 # (our addition: the enhanced graphics' font has small letters)
    game.update_music()                        # (our addition: music files, enhanced version)

    # Keys -> Game methods (looked up each time, so a restarted game works too).
    key_actions = {
        pygame.K_w: lambda g: g.move_forward(), pygame.K_UP: lambda g: g.move_forward(),
        pygame.K_s: lambda g: g.move_backward(), pygame.K_DOWN: lambda g: g.move_backward(),
        pygame.K_q: lambda g: g.turn_left(), pygame.K_LEFT: lambda g: g.turn_left(),
        pygame.K_e: lambda g: g.turn_right(), pygame.K_RIGHT: lambda g: g.turn_right(),
        pygame.K_a: lambda g: g.strafe_left(), pygame.K_d: lambda g: g.strafe_right(),
        pygame.K_SPACE: lambda g: g.use_ahead(),
        pygame.K_i: lambda g: g.close_inventory() if g.inventory_char is not None else g.open_inventory(0),
        pygame.K_TAB: lambda g: g.inventory_step(+1),
        # (testing: only in god mode)
        pygame.K_PAGEDOWN: lambda g: g.god_mode and g.jump_level(g.level_number + 1),
        pygame.K_PAGEUP: lambda g: g.god_mode and g.jump_level(g.level_number - 1),
    }

    camp_keys = {pygame.K_ESCAPE: "esc", pygame.K_UP: "up", pygame.K_DOWN: "down", pygame.K_LEFT: "left",
                 pygame.K_RIGHT: "right", pygame.K_RETURN: "enter", pygame.K_KP_ENTER: "enter",
                 pygame.K_SPACE: "enter", pygame.K_PLUS: "plus", pygame.K_KP_PLUS: "plus",
                 pygame.K_EQUALS: "plus", pygame.K_MINUS: "minus", pygame.K_KP_MINUS: "minus",
                 pygame.K_BACKSPACE: "backspace", pygame.K_HOME: "home", pygame.K_END: "end"}

    import saveload
    import gamepad
    import controllers
    pads, pad = controllers.shared(), gamepad.Pad()      # (our addition) game controllers
    import transitions
    slides = transitions.Transitions()                   # (our addition) smooth movement

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            if pads.handle(event, pad):
                continue
            if event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
                game.pad_cursor = False            # the mouse again: the held item follows it
            if event.type == pygame.KEYDOWN and event.key == pygame.K_F8:      # quick load
                if saveload.has_quick_save() and game.data_dir:
                    audio.stop_music()
                    return ("load", saveload.QUICK_SLOT)
                if game.camp is None:
                    game.warn(MSG_NO_QUICK_SAVE)
                continue
            if event.type == pygame.KEYDOWN and event.key == pygame.K_F5:      # quick save
                if game.camp is not None or game.defeated or game.ending or not game.data_dir:
                    if game.camp is None:
                        game.warn(MSG_CANT_SAVE)
                elif saveload.quick_save(game):
                    game.show(MSG_QUICK_SAVED)
                else:
                    game.warn(MSG_SAVE_FAILED)
                continue
            if game.camp is not None:              # the camp (or a dialog) takes all input
                pos = renderer.to_game_coords(event.pos) if isinstance(renderer, ClassicRenderer) \
                    and hasattr(event, "pos") else None
                typing = getattr(getattr(game.camp, "view", None), "editing", None) is not None
                if event.type == pygame.KEYDOWN and typing and event.unicode and event.unicode.isprintable() \
                        and event.key not in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_ESCAPE):
                    game.camp_event("key", key=event.unicode)
                elif event.type == pygame.KEYDOWN and event.key in camp_keys:
                    game.camp_event("key", key=camp_keys[event.key])
                elif event.type == pygame.KEYDOWN:
                    game.camp_event("key", key=event.unicode if event.unicode.isprintable() and event.unicode
                                    else "other")
                elif event.type == pygame.MOUSEBUTTONDOWN and pos and event.button in (1, 3):
                    game.camp_event("click" if event.button == 1 else "rclick", pos)
                elif event.type == pygame.MOUSEMOTION and pos:
                    game.camp_event("move", pos)
                if game.camp is not None and game.camp.quit_game:
                    return "quit"
                continue
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    game.escape()
                elif event.key == pygame.K_t:
                    print(ascii_map(game.level, game.player))
                elif game.parchment is not None:
                    if event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                        game.parchment_next()
                elif game.defeated:
                    if event.key == pygame.K_r and not game.gfx:      # (wireframe view: start again)
                        game = new_game()
                        renderer = Renderer()
                elif event.key == pygame.K_c:
                    game.open_camp()
                elif event.key in key_actions:
                    key_actions[event.key](game)
            elif event.type == pygame.MOUSEMOTION:             # (our addition: the item under the mouse)
                game.hover(renderer.to_game_coords(event.pos) if isinstance(renderer, ClassicRenderer) else None)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and not game.defeated:
                if isinstance(renderer, ClassicRenderer):
                    pos = renderer.to_game_coords(event.pos)
                    if pos:
                        game.click_screen(pos)
                else:
                    game.click_wall(None)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3 and not game.defeated:
                if isinstance(renderer, ClassicRenderer):
                    pos = renderer.to_game_coords(event.pos)
                    if pos:
                        game.right_click_screen(pos)

        dt = clock.tick(60 if slides.anim else 30)  # discrete movement: 30 is enough (a slide: 60)
        for action in pad.tick(dt):
            gamepad.apply(game, action)
            if game.camp is not None and game.camp.quit_game:
                return "quit"
        audio.update()
        game.update(dt)
        if game.rumble is not None:                        # (our addition)
            pads.rumble(*game.rumble)
            game.rumble = None
        if game.autosave_due and game.camp is None:        # (our addition: on arriving at a level)
            game.autosave_due = False
            if game.data_dir and not game.defeated and not game.ending and AUTOSAVE:
                saveload.auto_save(game)
        if game.load_request is not None:
            return ("load", game.load_request)
        if game.menu_request:
            return "menu"
        renderer.draw(screen, game)
        slides.after_draw(screen, renderer, game, pygame.time.get_ticks())   # (our addition: smooth movement)
        if isinstance(renderer, ClassicRenderer):
            renderer.draw_hits(screen, game)                                  # (our addition: hitfx)
        if isinstance(renderer, ClassicRenderer):
            cursor = pygame.mouse.get_pos()
            if game.pad_cursor:                    # (controller: the held item shows in the view)
                cursor = renderer.to_screen_coords(gamepad.held_item_at(game))
            renderer.draw_cursor(screen, game, cursor)
        pygame.display.flip()


if __name__ == "__main__":
    main()
