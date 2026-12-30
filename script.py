# Eye of the Beholder clone in Python
# Copyright (C) 2026 The EOB Python clone authors
#
# Portions of this file are based on ScummVM's kyra engine
# (https://www.scummvm.org), Copyright (C) the ScummVM Team, licensed
# under the GNU General Public License version 3 or later.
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
script.py - Interpreter for EOB1 level scripts (the bytecode in LEVELn.INF).

How level scripts work
----------------------
Squares can have a script attached (LevelInfo.triggers). An event on that
square runs it, if the square's trigger flags allow that kind of event:

    0x01 party enters        0x02 party leaves       0x04 item put down
    0x08 item picked up      0x10 thrown item hits    0x20 timer
    0x40 wall clicked        0x80 (always allowed)
Bits 3-7 of a square's flags enable events 0x01-0x10; 0x20-0x80 are
always allowed.

The script is a byte stream. Bytes -1..-26 (as signed bytes) are commands;
anything else between commands is skipped. Each command reads its own
arguments. Conditions are small stack programs (command -18, "if"), ending
in a jump taken when the result is false. Strings are inline, NUL-ended.

What's implemented
------------------
Everything about the world and its items: walls, doors, flags, messages,
moving the party, turning it, changing level, jumps and subroutines,
creating / deleting / moving / launching items, and conditions about items
on squares or in hand. The sequence command shows Xanathar's death, the portal
or an NPC encounter (npc.py); for the portal and the NPCs the script waits
(it's suspended and the host resumes it when the sequence is over), since
what follows often depends on the flags the conversation set. Anything
skipped is reported through host.note().
"""

from __future__ import annotations

import random
import struct

# Event kinds (the `flags` argument to ScriptRunner.run).
ON_ENTER, ON_LEAVE, ON_ITEM_DROP, ON_ITEM_TAKE = 0x01, 0x02, 0x04, 0x08
ON_HIT, ON_TIMER, ON_CLICK = 0x10, 0x20, 0x40
ON_ITEM_USED = 0x100          # (EOB2) an item used facing the square (gui_processWeaponSlotClickRight)

MAX_STEPS = 20000      # guard against scripts that never end

# Where a script-launched object starts in its square, by direction x side.
_LAUNCH_POS = (2, 3, 0, 2, 1, 0, 3, 1)


def s8(v: int) -> int:
    return v - 256 if v > 127 else v


class ScriptRunner:
    """Runs one level's script against a host (the Game).

    The host provides:
        level            - assets.Level (faces are changed in place)
        level_number     - current level, 1-12
        player           - .x, .y, .facing
        flags            - list of 18 ints: [level] bits per level, [17] global
        items, hand, flying, set_hand(item), launch(item, block, pos, dir, by_party),
        inventory_char   - character shown on the inventory screen (None = closed)
        party            - list of party.Character
        open_door(block) / close_door(block) / door_switch(block)
        move_party(block)                       - runs leave/enter scripts
        change_level(level, block, facing)      - facing None = keep
        show(text)                              - print a message
        note(text)                              - report something skipped
    """

    def __init__(self, host, script: bytes, triggers: dict[int, tuple[int, int]]):
        import games
        self.rules = games.current().rules      # (trilogy build) EOB2's command set: rules.script_v2
        self.host = host
        self.data = script
        self.triggers = triggers
        self.stack: list[int] = []
        self.calls: list[int] = []
        self.abort = False
        self.abort_after_sub = False
        self.last_flags = 0
        self.dialogue_result = 0
        self.prevent_rest = False
        self.active = -1                      # (EOB2) the character a condition picked (_activeCharacter)
        self._pause = None                    # (kind, arg): wait for the host

    # -- Entry point ---------------------------------------------------------------

    def run(self, block: int, event: int) -> bool:
        """Run the script attached to `block` for an event. True if it ran."""
        trig = self.triggers.get(block)
        if not trig:
            return False
        flags, offset = trig
        allowed = ((flags & 0xFFF8) >> 3) | 0xE0     # (EOB2's flags are 16-bit: run())
        if not event & allowed:
            return False

        self.abort = self.abort_after_sub = False
        self.dialogue_result = 0
        self.active = -1
        self.last_flags = event
        self.block = block                            # (E11b) the block a pause resumes in
        self._execute(offset, offset, 0)
        return True

    def _execute(self, pos: int, offset: int, steps: int) -> None:
        while not self.abort and not self.abort_after_sub:
            if not 0 <= pos < len(self.data):
                self.host.note(f"script ran off the end at {pos}")
                break
            steps += 1
            if steps > MAX_STEPS:
                self.host.note(f"script at {offset} didn't finish; stopped")
                break
            cmd = s8(self.data[pos])
            pos += 1
            if not (-31 if self.rules.script_v2 else -27) < cmd < 0:      # (_commandMin)
                continue
            handler = (self._ops_v2 if self.rules.script_v2 else self._ops)[-(cmd + 1)]
            pos = handler(self, pos)
            if self._pause is not None:
                # The original waits for a sequence (an NPC's conversation,
                # the portal) and carries on after it; here the host shows
                # it and calls back to resume.
                kind, arg = self._pause
                self._pause = None
                snap = (pos, offset, steps, list(self.stack), list(self.calls), self.abort,
                        self.abort_after_sub, self.last_flags, self.dialogue_result, self.active,
                        getattr(self, "block", None))
                pause = getattr(self.host, "pause_script", None)
                if pause is not None and pause(kind, arg, lambda result=None: self._resume(snap, result)):
                    return

    def _resume(self, snap, result=None) -> None:
        """Carry on after a pause. `result` (EOB2: a dialogue's answer, a chosen
        character) becomes the dialogue result (_dlgResult)."""
        (pos, offset, steps, stack, calls, self.abort, self.abort_after_sub, self.last_flags,
         self.dialogue_result, self.active, self.block) = snap
        if result is not None:
            self.dialogue_result = result
        self.stack, self.calls = stack, calls
        self._execute(pos, offset, steps)

    # -- Little readers -----------------------------------------------------------

    def _u8(self, p):  return self.data[p]
    def _s8(self, p):  return s8(self.data[p])
    def _u16(self, p): return struct.unpack_from("<H", self.data, p)[0]
    def _s16(self, p): return struct.unpack_from("<h", self.data, p)[0]

    def _faces(self, block):
        lvl = self.host.level
        x, y = block % 32, block // 32
        return lvl, x, y

    def _get_wall(self, block, side):
        lvl, x, y = self._faces(block)
        return lvl.faces[y][x][side] if lvl.in_bounds(x, y) else 0

    def _set_wall(self, block, side, value):
        lvl, x, y = self._faces(block)
        if lvl.in_bounds(x, y):
            f = list(lvl.faces[y][x])
            f[side] = value & 0xFF
            lvl.faces[y][x] = tuple(f)

    def _set_all_walls(self, block, value):
        lvl, x, y = self._faces(block)
        if lvl.in_bounds(x, y):
            lvl.faces[y][x] = (value & 0xFF,) * 4

    # -- Commands (one method per opcode, in opcode order) ------------------------
    # Each takes the position after the command byte and returns where the
    # next command starts.

    def op_set_wall(self, p):                         # -1
        sub = self._s8(p); p += 1
        if sub == -23:                                # one side of a block
            self._set_wall(self._u16(p), self._u8(p + 2), self._u8(p + 3)); p += 4
        elif sub == -19:                              # party facing
            self.host.player.facing = self._u8(p) & 3; p += 1
        elif sub == -9:                               # all sides of a block
            self._set_all_walls(self._u16(p), self._u8(p + 2)); p += 3
        return p

    def op_toggle_wall(self, p):                      # -2
        sub = self._s8(p); p += 1
        if sub == -23:                                # swap one side between a and b
            block, side, a, b = self._u16(p), self._u8(p + 2), self._u8(p + 3), self._u8(p + 4)
            self._set_wall(block, side, b if self._get_wall(block, side) == a else a); p += 5
        elif sub == -22:                              # press a door's switch
            self.host.door_switch(self._u16(p)); p += 2
        elif sub == -9:                               # swap all sides
            block, a, b = self._u16(p), self._u8(p + 2), self._u8(p + 3)
            self._set_all_walls(block, b if self._get_wall(block, 0) == a else a); p += 4
        return p

    def op_open_door(self, p):                        # -3
        self.host.open_door(self._u16(p))
        return p + 2

    def op_close_door(self, p):                       # -4
        self.host.close_door(self._u16(p))
        return p + 2

    def op_replace_monster(self, p):                  # -5
        mover = getattr(self.host, "mover", None)
        if mover is not None:
            d = self.data
            mover.replace_monster(d[p + 1], self._u16(p + 2), d[p + 4], self._s8(p + 5), d[p + 6],
                                  d[p + 7], d[p + 8], d[p + 9], self._u16(p + 10), self._u16(p + 12))
        return p + 14

    def op_move(self, p):                             # -6
        what = self._s8(p); p += 1
        src = 0
        if what != -15:
            src = self._u16(p); p += 2
        dst = self._u16(p); p += 2
        if what == -24:                               # teleport the party
            saved = (self.last_flags, self.abort, self.dialogue_result, len(self.calls))
            self.host.move_party(dst)
            self.last_flags, self.abort, self.dialogue_result, depth = saved
            if not self.abort_after_sub:
                del self.calls[depth:]
        elif what == -13:                             # move the monsters on src to dst
            mover = getattr(self.host, "mover", None)
            if mover is not None:
                mover.move_block_monsters(src, dst)
        elif what == -11:                             # move every item src -> dst
            items = self.host.items
            if items is not None:
                while True:
                    item = items.count(src, count=False)
                    if not item:
                        break
                    pos = items.items[item].pos
                    items.take(src, 0, item)
                    items.place(item, dst, pos)
                for fo in self.host.flying:
                    if fo.block == src:
                        fo.block = dst
        return p

    def op_move_inventory_item(self, p):              # -7
        # A small item leaves a character and lands on a square (a trap that
        # steals or knocks something away). Follows the original exactly:
        # outside the inventory screen only the hands can be picked.
        from games import T
        host = self.host
        who, block, spot = self._s8(p), self._u16(p + 1), self._u8(p + 3)
        if host.items is None or not any(c.present for c in host.party):
            return p + 4
        c = random.randint(0, 5) if who == -1 else who
        while not host.party[c].present:
            c = (c + 1) % 5
        inv_open = host.inventory_char is not None
        if inv_open and host.inventory_char == c:
            return p + 4
        slot = random.randint(1, 27)
        item = 0
        for _ in range(27):
            if (not inv_open and slot > 1) or slot == 16:
                continue
            item = host.party[c].inventory[slot] if slot < 27 else 0
            if item and T.ITEM_SHAPE_MAP[host.items.items[item].icon] >= 15:
                break
            item = 0
            slot = (slot + 1) % 27
        if item:
            host.party[c].inventory[slot] = 0
            host.items.place(item, block, spot)
        return p + 4

    def op_message(self, p):                          # -8
        end = self.data.index(b"\0", p)
        text = self.data[p:end].decode("cp437", "replace")
        self.host.show(text)
        self._happened("read:" + text)
        return end + 1 + 2                            # + text colour bytes

    def _happened(self, what: str) -> None:
        """(our addition) News for the party's remarks (speech.py)."""
        if getattr(self.host, "speech_events", None) is not None:
            import speech
            speech.happened(self.host, what)

    def op_set_flag(self, p):                         # -9
        sub = self._s8(p); p += 1
        if sub == -47:
            self.prevent_rest = False
        elif sub == -28:
            self.dialogue_result = 1
        elif sub == -17:
            self.host.flags[self.host.level_number] |= 1 << self._u8(p); p += 1
        elif sub == -16:
            self.host.flags[17] |= 1 << self._u8(p); p += 1
        elif sub == -13:                              # set a flag on a monster (wakes it)
            world = getattr(self.host, "monsters", None)
            index, bit = self._u8(p), self._u8(p + 1); p += 2
            if world is not None and index < len(world.monsters):
                world.monsters[index].flags |= 1 << bit
                world.monsters[index].mode = 0
        return p

    def op_sound(self, p):                            # -10
        import audio
        snd, block = self._u8(p), self._u16(p + 1)
        if block:
            audio.env_sound(self.host, snd, block)
        else:
            audio.play(snd)
        return p + 3

    def op_clear_flag(self, p):                       # -11
        sub = self._s8(p); p += 1
        if sub == -47:
            self.prevent_rest = True
        elif sub == -28:
            self.dialogue_result = 0
        elif sub == -17:
            self.host.flags[self.host.level_number] &= ~(1 << self._u8(p)); p += 1
        elif sub == -16:
            self.host.flags[17] &= ~(1 << self._u8(p)); p += 1
        return p

    def op_change_hp(self, p):                        # -12
        """Heal (or hurt, without the splat) one character, or all (-1)."""
        import rules
        who, points = self._s8(p), self._s8(p + 1)
        for ci in (range(len(self.host.party)) if who == -1 else (who,)):
            rules.modify_hit_points(self.host, ci, points)
        return p + 2

    def op_damage(self, p):                           # -13
        """Traps: damage one character, or the whole party (-1). EOB1
        uses `times` dice of `pips` sides plus a base, or with no dice
        just a flat amount. Damage to the whole party counts as a fall,
        which a ring of feather fall prevents."""
        import rules
        who, times, pips, base = (self._s8(p + i) for i in range(4))
        flags = rules.DMG_FALL if who == -1 else 0
        if not pips:
            base, times = times, 0
        for ci in (range(len(self.host.party)) if who == -1 else (who,)):
            rules.calc_and_inflict_damage(self.host, ci, times, pips, base, flags)
        return p + 4

    def op_jump(self, p):                             # -14
        return self._u16(p)

    def op_end(self, p):                              # -15
        self.abort = True
        self.calls.clear()
        return p

    def op_return(self, p):                           # -16
        if self.calls:
            return self.calls.pop()
        self.abort = True
        return p

    def op_call(self, p):                             # -17
        if len(self.calls) < 10:
            self.calls.append(p + 2)
            return self._u16(p)
        return p + 2

    def op_if(self, p):                               # -18
        st = self.stack
        st.clear()
        host = self.host

        def pop():
            return st.pop() if st else 0

        while True:
            cmd = self._s8(p); p += 1
            if cmd == -18:
                break
            k = cmd + 38
            if k == 0:                                # whole party invisible?
                st.append(0)
            elif k == 1:                              # roll dice: count, sides, bonus
                n, sides, bonus = self._u8(p), self._u8(p + 1), self._s8(p + 2); p += 3
                st.append(sum(random.randint(1, sides) for _ in range(n)) + bonus if sides else bonus)
            elif k == 2:                              # anyone of these classes in the party?
                from party import CLASS_FLAGS
                want = self._u8(p); p += 1
                st.append(int(any(c.present and CLASS_FLAGS[c.cls] & want for c in host.party)))
            elif k == 3:                              # anyone of this race in the party?
                want = self._u8(p); p += 1
                st.append(int(any(c.present and c.race == want for c in host.party)))
            elif k == 6:                              # what triggered this script
                st.append(self.last_flags)
            elif k == 13:                             # item in hand: type/number/value
                sub = self._s8(p); p += 1
                it = host.items.items[host.hand] if host.items is not None else None
                if it is None:
                    st.append(0)
                elif sub == -31:
                    st.append(it.type)
                elif sub == -11:
                    st.append(host.hand)
                else:
                    st.append(it.value)
            elif k == 15:                             # wall on a side of a block
                st.append(self._get_wall(self._u16(p + 1), self._u8(p))); p += 3
            elif k == 19:                             # party facing
                st.append(host.player.facing)
            elif k == 21:                             # level flag set?
                st.append(1 if host.flags[host.level_number] & (1 << self._u8(p)) else 0); p += 1
            elif k == 22:                             # global flag set?
                st.append(1 if host.flags[17] & (1 << self._u8(p)) else 0); p += 1
            elif k == 23:                             # party on block?
                b = self._u16(p); p += 2
                st.append(1 if host.player.y * 32 + host.player.x == b else 0)
            elif k == 24:                             # is this exact item on the block?
                item, b = self._s16(p), self._u16(p + 2); p += 4
                st.append(host.items.count(b, item_id=item, count=False) if host.items else 0)
            elif k == 25:                             # monster on block? (the original tests
                b = self._u16(p); p += 2              # bit 0 of the count, so 2 reads as 0)
                world = getattr(host, "monsters", None)
                st.append(world.count(b) & 1 if world is not None else 0)
            elif k == 27:                             # how many items of a type on block
                t, b = self._s8(p), self._u16(p + 1); p += 3
                st.append(host.items.count(b, type_=t) if host.items else 0)
            elif k == 29:                             # north wall of a block
                st.append(self._get_wall(self._u16(p), 0)); p += 2
            elif 30 <= k <= 37:                       # operators
                a, b = pop(), pop()
                st.append(int({30: a or b, 31: a and b, 32: a <= b, 33: a < b,
                               34: a >= b, 35: a > b, 36: a != b, 37: a == b}[k]))
            elif cmd >= 0:                            # literal number
                st.append(cmd)
        if pop():
            return p + 2
        return self._u16(p)

    def op_delete_item(self, p):                      # -19
        c = self._s8(p); p += 1
        host = self.host
        used = getattr(host, "note_used", None)       # (our addition: the journal and the map's marks)
        if used is not None and c == -1 and host.hand:
            used(self.block)
        if c == -1:                                   # the item in hand
            if host.hand and host.items is not None:
                host.items.free(host.hand)
                host.hand = 0
        else:                                         # items (of a type, -2 = all) on a block
            if host.items is not None:
                host.items.delete_on_block(self._u16(p), -1 if c == -2 else c)
            p += 2
        return p

    def op_change_level(self, p):                     # -20
        p += 1                                        # unused byte
        level = self._u8(p)
        block = self._u16(p + 1)
        facing = self._u8(p + 3)
        p += 4
        self.host.change_level(level, block, None if facing == 0xFF else facing & 3)
        self.abort = self.abort_after_sub = True
        self.calls.clear()
        return p

    def op_experience(self, p):                       # -21
        if self._s8(p) == -30:
            import rules
            rules.increase_party_experience(self.host, self._s16(p + 1))
            return p + 3
        return p + 1

    def op_create_item(self, p):                      # -22
        host = self.host
        template, block, spot = self._u16(p), self._u16(p + 2), self._u8(p + 4)
        if host.items is not None:
            item = host.items.duplicate(template)
            if item:
                if block == 0xFFFF and not host.hand:
                    host.set_hand(item)
                elif block != 0xFFFF:
                    host.items.place(item, block & 0x3FF, spot)
                else:
                    host.items.free(item)
        return p + 5

    def op_launch(self, p):                           # -23
        magic = self._s8(p) == -33
        what, block, direction, side = self._u16(p + 1), self._u16(p + 3), self._u8(p + 5), self._u8(p + 6)
        host = self.host
        if magic:                                     # a spell trap (launchMagicObject, by no one)
            import magic as M
            if getattr(host, "flying", None) is not None and getattr(host, "level", None) is not None:
                M.launch(host, -1, what, block, _LAUNCH_POS[(direction & 3) * 2 + (side & 1)], direction & 3)
        elif host.items is not None:
            item = host.items.duplicate(what)
            if item and not host.launch(item, block, _LAUNCH_POS[(direction & 3) * 2 + (side & 1)],
                                        direction & 3, by_party=False):
                host.items.free(item)
        return p + 7

    def op_turn(self, p):                             # -24
        what, amount = self._s8(p), self._s8(p + 1)
        if what == -15:
            self.host.player.facing = (self.host.player.facing + amount) & 3
            self._happened("turned")
        elif what == -11:                                 # what's flying through this script's square
            for fo in list(getattr(self.host, "flying", None) or ()):
                if fo.block == self.block:
                    fo.direction = (fo.direction + amount) & 3
        return p + 2

    def op_identify(self, p):                         # -25
        # The original reads a block number here but doesn't skip it.
        host = self.host
        block = self._u16(p)
        if host.items is not None:
            host.items.identify_block(block)
            if block == host.player.y * 32 + host.player.x:
                import inventory
                inventory.identify_party_items(host)
        return p

    def op_sequence(self, p):                         # -26
        """oeob_sequence: 9 Xanathar's death and the ending, 8 the portal,
        10 the original's copy-protection question (always passed here),
        others an NPC encounter (npc.py). The script waits for the portal
        and the NPCs, and carries on when they're over."""
        what = self._s8(p)
        start = getattr(self.host, "start_sequence", None)
        if what == 9:
            if start is not None:
                start("xdeath")
            self.abort = True
            return p + 1
        if what == 8:
            self._pause = ("portal", 0)
        elif what != 10:
            if 0 <= what <= 7:
                self._pause = ("npc", what)
            else:
                self.host.note(f"unknown sequence {what}")
        return p + 1


    # -- EOB2's commands (trilogy build: rules.script_v2) --------------------------

    def _party(self):
        return list(getattr(self.host, "party", []) or [])

    def op_move_v2(self, p):                          # -6 (oeob_movePartyOrObject, EOB2)
        """EOB2: -31 moves the items of one type, -11 all items, each block with
        its level (-21: this one) so items can go to another level; -13 the
        monsters, -24 the party, as EOB1."""
        what = self._s8(p); p += 1
        item_type = -1
        if what == -31:
            item_type = self._s16(p); p += 2
        if what not in (-31, -11):
            src, dst = self._u16(p), self._u16(p + 2)
            p += 4
            if what == -24:
                saved = (self.last_flags, self.abort, self.dialogue_result, len(self.calls), self.active)
                self.host.move_party(dst)
                self.last_flags, self.abort, self.dialogue_result, depth, self.active = saved
                if not self.abort_after_sub:
                    del self.calls[depth:]
            elif what == -13:
                mover = getattr(self.host, "mover", None)
                if mover is not None:
                    mover.move_block_monsters(src, dst)
            return p
        here = self.host.level_number
        levels = []
        for _ in range(2):
            if self._s8(p) == -21:
                lv = here; p += 1
            else:
                lv = self._s8(p + 1); p += 2
            levels.append((lv, self._u16(p))); p += 2
        (from_level, src), (to_level, dst) = levels
        items = self.host.items
        if items is None:
            return p
        if from_level == here:
            while True:
                item = items.count(src, type_=item_type, count=False)
                if not item:
                    break
                spot = items.items[item].pos
                items.take(src, 0, item)
                if to_level == here:
                    items.place(item, dst, spot)
                else:
                    it = items.items[item]
                    it.level, it.block = to_level, dst
                    if spot < 8:
                        it.pos = spot & 3
            for fo in list(getattr(self.host, "flying", [])):
                if fo.block == src:
                    if to_level == here:
                        fo.block = dst
                    else:
                        self.host.flying.remove(fo)
        else:
            for it in items.items[1:]:
                if it.level == from_level and it.block == src:
                    it.level, it.block = to_level, dst
        return p

    def _speaker(self) -> str:
        """The name a message's %s is: the character a condition picked, or one
        able to act, from a random start (oeob_printMessage_v2). With nobody
        able to act, no name (our fix: the original would look for ever)."""
        import rules
        self.speaker = None                    # (our addition: who it was, for the chat box)
        party = self._party()
        if 0 <= self.active < len(party) and party[self.active] is not None:
            self.speaker = self.active
            return party[self.active].name
        if not party:
            return ""
        c = random.randint(0, 5) % len(party)
        for _ in range(len(party)):
            if rules.test_character(party[c], 3):
                self.speaker = c
                return party[c].name
            c = (c + 1) % len(party)
        return ""

    def op_message_v2(self, p):                       # -8 (oeob_printMessage_v2)
        text = string_at(self.data, self._u16(p)) or ""
        speaker = None
        if "%s" in text:
            text = text.replace("%s", self._speaker(), 1)
            speaker = getattr(self, "speaker", None)
        self.host.show(text)
        said = getattr(self.host, "character_said", None)
        if speaker is not None and said is not None and getattr(self.host, "script_dialogue", None) is None:
            said(speaker, text)                       # (our addition: the chat box)
        if getattr(self.host, "script_dialogue", None) is not None:
            # (inside a dialogue - begin .. restore - printMessage writes in the box's text
            #  area: the guards' lines on level 1)
            self._pause = ("dialogue", ("message", (text,)))
        return p + 4                                  # string, colour, (unused)

    def op_damage_v2(self, p):                        # -13 (oeob_calcAndInflictCharacterDamage, EOB2)
        """EOB2 names the damage's flags and the saving throw (type, effect)."""
        import rules
        who, times, pips, base, flags, save, effect = (self._s8(p + i) for i in range(7))
        for ci in (range(len(self._party())) if who == -1 else (who,)):
            rules.calc_and_inflict_damage(self.host, ci, times, pips, base, flags, save, effect)
        return p + 7

    def op_if_v2(self, p):                            # -18 (oeob_eval_v2)
        import rules
        from party import CLASS_FLAGS
        st = self.stack
        st.clear()
        host = self.host
        party = self._party()
        items = getattr(host, "items", None)

        def pop():
            return st.pop() if st else 0

        def item_of(i):
            return items.items[i] if items is not None and 0 < i < len(items.items) else None

        while True:
            cmd = self._s8(p); p += 1
            if cmd == -18:
                break
            k = cmd + 50
            if k == 0:                                # someone's portrait isn't this one
                want = self._s8(p); p += 1
                a = 0
                for i, c in enumerate(party):
                    if rules.test_character(c, 5) and c.portrait != want:
                        a, self.active = 1, i
                        break
                st.append(a)
            elif k == 4:                              # a number
                st.append(self._s16(p)); p += 2
            elif k == 9:                              # the item last used
                sub = self._s8(p); p += 1
                last = getattr(host, "last_used_item", 0)
                it = item_of(last)
                if sub == -36:
                    kinds = getattr(items, "types", None)
                    st.append(kinds[it.type].extra & 0x7F if it is not None and kinds else 0)
                elif sub == -31:
                    st.append(it.type if it is not None else 0)
                elif sub == -11:
                    st.append(last)
                elif sub == -10:
                    st.append(it.value if it is not None else 0)
            elif k == 12:                             # the whole party invisible?
                st.append(int(all(not (c.flags & 1) or c.effect_flags & 0x40 for c in party)))
            elif k == 13:                             # dice
                n, sides, bonus = self._u8(p), self._u8(p + 1), self._s8(p + 2); p += 3
                st.append(rules.roll_dice(random, n, sides, bonus))
            elif k in (14, 15):                       # someone of a class / race (the active character)
                want = self._s8(p); p += 1
                a, found = random.randint(1, 6), 0
                for _ in range(6):
                    if k == 14 and found:
                        break
                    a = 0 if a + 1 > 5 else a + 1
                    c = party[a] if a < len(party) else None
                    if rules.test_character(c, 5) and (
                            (k == 14 and CLASS_FLAGS[c.cls] & want) or (k == 15 and c.race == want)):
                        self.active, found = a, 1
                st.append(found)
            elif k == 17:                             # the spell being cast
                st.append(getattr(host, "active_spell", 0))
            elif k == 18:                             # what triggered this script
                st.append(self.last_flags)
            elif k == 22:                             # the dialogue's answer
                st.append(self.dialogue_result)
            elif k == 25:                             # the item in hand
                sub = self._s8(p); p += 1
                hand = getattr(host, "hand", 0)
                it = item_of(hand)
                if sub in (-49, -48):                 # its name contains a word
                    n = self._u8(p); p += 1
                    word = bytes(self.data[p:p + n]).split(b"\0")[0].decode("cp437", "replace").upper()
                    p += n
                    names = getattr(items, "names", [])
                    idx = (it.name_id if sub == -49 else it.name_unid) if it is not None else -1
                    st.append(int(0 <= idx < len(names) and word in names[idx].upper()))
                elif sub == -31:
                    st.append(it.type if it is not None else 0)
                elif sub == -11:
                    st.append(hand)
                elif sub == -10:
                    st.append(it.value if it is not None else 0)
            elif k == 26:                             # how many can act
                st.append(sum(1 for c in party if rules.test_character(c, 0x0F)))
            elif k == 27:                             # a wall side
                st.append(self._get_wall(self._u16(p + 1), self._u8(p))); p += 3
            elif k == 31:                             # facing
                st.append(host.player.facing)
            elif k == 33:                             # a level flag
                st.append(1 if host.flags[host.level_number] & (1 << self._u8(p)) else 0); p += 1
            elif k == 34:                             # a global flag
                st.append(1 if host.flags[17] & (1 << self._u8(p)) else 0); p += 1
            elif k == 35:
                sub = self._s8(p); p += 1
                if sub == -11:                        # characters carrying an item of a type and value
                    import npc
                    t, v = self._s16(p), self._s16(p + 2); p += 4
                    st.append(sum(1 for ci, c in enumerate(party) if rules.test_character(c, 1)
                                  and npc._inventory_slot(host, ci, t, v) != -1))
                else:                                 # the party on a block
                    st.append(int(host.player.y * 32 + host.player.x == self._u16(p))); p += 2
            elif k == 36:                             # this item on a block
                item, blk = self._s16(p), self._u16(p + 2); p += 4
                st.append(items.count(blk, item_id=item, count=False) if items is not None else 0)
            elif k == 37:
                first = self._s8(p); p += 1
                world = getattr(host, "monsters", None)
                if first == -1:                       # monsters on a block
                    blk = self._u16(p); p += 2
                    st.append(world.count(blk) & 7 if world is not None else 0)
                else:                                 # monsters of these types on this sub-level
                    total = 0
                    sub_level = getattr(getattr(host, "level", None), "sub", 0)
                    while p < len(self.data) and self._s8(p) != -1:
                        t = self._u8(p); p += 1
                        if world is not None:
                            total += sum(1 for m in world.monsters if m.block and m.type == t
                                         and getattr(m, "sub", 0) == sub_level and m.hp >= 0)
                    p += 1
                    st.append(total)
            elif k == 39:                             # items of a type at a block
                flying, t, blk = self._s8(p), self._s8(p + 1), self._u16(p + 2); p += 4
                st.append(items.count(blk, type_=t, include_flying=bool(flying)) if items is not None else 0)
            elif k == 41:                             # a block's north wall
                st.append(self._get_wall(self._u16(p), 0)); p += 2
            elif 42 <= k <= 49:                       # operators
                a, b2 = pop(), pop()
                st.append(int({42: a or b2, 43: a and b2, 44: a <= b2, 45: a < b2,
                               46: a >= b2, 47: a > b2, 48: a != b2, 49: a == b2}[k]))
        if pop():
            return p + 2
        return self._u16(p)

    def op_change_level_v2(self, p):                  # -20 (oeob_loadNewLevelOrMonsters, EOB2)
        """-27: go to a level and sub-level (the script stops); otherwise load a
        monster set into a slot (loadMonsterShapes)."""
        cmd, index = self._s8(p), self._u8(p + 1)
        if cmd == -27:
            sub, block, facing = self._u8(p + 2), self._u16(p + 3), self._u8(p + 5)
            self.host.change_level(index, block, None if facing == 0xFF else facing & 3, sub)
            self.abort = self.abort_after_sub = True
            self.calls.clear()
            return p + 6
        slot = self._u8(p + 2)
        name = bytes(self.data[p + 3:p + 16]).split(b"\0")[0].decode("ascii", "replace").upper()
        load = getattr(self.host, "load_monster_set", None)
        if load is not None:
            load(slot, name, index)
        else:
            self.host.note(f"monster set {name} into slot {slot}")
        return p + 16

    _ITEM_POS = (0, 1, 2, 3, 1, 3, 0, 2, 3, 2, 1, 0, 2, 0, 3, 1)

    def op_create_item_v2(self, p):                   # -22 (oeob_createItem_v2)
        host = self.host
        template, block, spot, flg = self._u16(p), self._u16(p + 2), self._u8(p + 4), self._u8(p + 5)
        p += 6
        extra = {}
        for bit, field_ in ((1, "value"), (2, "flags"), (4, "icon")):
            if flg & bit:
                extra[field_] = self._s8(p) if field_ == "icon" else self._u8(p); p += 1
        items = host.items
        if items is None:
            return p
        item = items.duplicate(template)
        if not item:
            return p
        for field_, v in extra.items():
            setattr(items.items[item], field_, v)
        here = host.player.y * 32 + host.player.x
        if block == 0xFFFF:
            if not host.hand:
                host.set_hand(item)
            else:
                items.place(item, here, self._ITEM_POS[random.randint(0, 1)])
        elif block == 0xFFFE:
            items.place(item, here, self._ITEM_POS[(host.player.facing << 2) + random.randint(0, 1)])
        else:
            items.place(item, block & 0x3FF, spot)
        return p

    def op_sequence_v2(self, p):                      # -26 (oeob_sequence, EOB2)
        """oeob_sequence, EOB2: -3 the finale (no xdeath; the script stops),
        -2 the portal, -1 the copy-protection question (always passed); 0-2
        its NPCs (npc_eob2.py). The script waits for the portal and the NPCs,
        as EOB1's does."""
        what = self._s8(p)
        if what == -1:                                # the copy protection: always passed
            return p + 1
        if what == -3:                                # the finale (EOB2 has no seq_xdeath)
            start = getattr(self.host, "start_sequence", None)
            if start is not None:
                start("finale")
            self.abort = True
            return p + 1
        if what == -2:                                # seq_portal (the script waits for it)
            self._pause = ("portal", 0)
        elif 0 <= what <= 2:
            self._pause = ("npc", what)
        else:
            self.host.note(f"unknown sequence {what}")
        return p + 1

    def op_delay(self, p):                            # -27 (oeob_delay)
        wait = getattr(self.host, "wait_ticks", None)
        if wait is not None:
            wait(self._u16(p))
        return p + 2

    def op_draw_scene(self, p):                       # -28 (oeob_drawScene)
        redraw = getattr(self.host, "redraw", None)
        if redraw is not None:
            redraw()
        return p

    def op_dialogue(self, p):                         # -29 (oeob_dialogue)
        """The picture dialogues. The script waits (pause_script "dialogue")
        while the host shows each part; a choice's answer comes back as the
        dialogue result."""
        sub = self._s8(p); p += 1
        if sub == -45:                                # drawSequenceBitmap
            name = bytes(self.data[p:p + 13]).split(b"\0")[0].decode("ascii", "replace").upper()
            args = (name, self._u8(p + 13), self._u16(p + 14), self._u16(p + 16), self._u16(p + 18))
            self._pause = ("dialogue", ("picture", args))
            return p + 20
        if sub in (-44, -43, -42):
            self._pause = ("dialogue", ({-44: "restore", -43: "begin", -42: "box"}[sub], ()))
            return p
        if sub == -40:                                # runDialogue: a text and 2 or 3 buttons
            labels = [string_at(self.data, self._u16(p + q)) for q in (2, 4, 6)]
            labels = [x for x in labels if x is not None]
            self._pause = ("dialogue", ("choice", (self._u16(p), labels)))
            return p + 8
        if sub == -8:                                 # printDialogueText
            self._pause = ("dialogue", ("text", (self._u16(p), string_at(self.data, self._u16(p + 2)))))
            return p + 4
        return p

    def op_special_event(self, p):                    # -30 (oeob_specialEvent)
        self._pause = ("special", self._u16(p))
        return p + 2

    _ops = [op_set_wall, op_toggle_wall, op_open_door, op_close_door, op_replace_monster,
            op_move, op_move_inventory_item, op_message, op_set_flag, op_sound,
            op_clear_flag, op_change_hp, op_damage, op_jump, op_end, op_return, op_call,
            op_if, op_delete_item, op_change_level, op_experience, op_create_item,
            op_launch, op_turn, op_identify, op_sequence]

    # EOB2's commands (OpcodeAlt: the _v2 handlers; -27 .. -30 are EOB2's own).
    _ops_v2 = [op_set_wall, op_toggle_wall, op_open_door, op_close_door, op_replace_monster,
               op_move_v2, op_move_inventory_item, op_message_v2, op_set_flag, op_sound,
               op_clear_flag, op_change_hp, op_damage_v2, op_jump, op_end, op_return, op_call,
               op_if_v2, op_delete_item, op_change_level_v2, op_experience,
               op_create_item_v2, op_launch, op_turn, op_identify, op_sequence_v2,
               op_delay, op_draw_scene, op_dialogue, op_special_event]


# --- (our addition) Reading a script without running it ---------------------------------
# For the automap's "something to do here" marks: which trigger blocks want an
# item (in hand, or put on a square) and then change the level.

def _if_tokens(data: bytes, p: int):
    """The tokens of a condition (op_if) from p: [(k, args)] and the position
    after its end marker and jump target."""
    out = []
    while p < len(data):
        cmd = s8(data[p]); p += 1
        if cmd == -18:
            return out, p + 2
        k = cmd + 38
        n = {1: 3, 2: 1, 3: 1, 15: 3, 21: 1, 22: 1, 23: 2, 24: 4, 25: 2, 27: 3, 29: 2}.get(k, 0)
        if k == 13:
            out.append((13, s8(data[p])))
            p += 1
            continue
        if cmd < 0 and 0 <= k <= 37:
            out.append((k, bytes(data[p:p + n])))
        p += n
    return out, p


def string_at(script: bytes, index: int) -> str | None:
    """A script's string (getString): its string table starts at the u16 at the
    script's start, NUL-ended strings one after another. 0xFFFF is no string;
    past the table's end, "" (trilogy build: EOB2's messages and dialogues)."""
    if index == 0xFFFF:
        return None
    if len(script) < 2:
        return ""
    p = int.from_bytes(script[0:2], "little")
    for _ in range(index):
        nul = script.find(b"\0", p)
        if nul < 0:
            return ""
        p = nul + 1
    if p >= len(script):
        return ""
    nul = script.find(b"\0", p)
    return bytes(script[p:nul if nul >= 0 else len(script)]).decode("cp437", "replace")


def _if_tokens_v2(data: bytes, p: int):
    """EOB2's condition (oeob_eval_v2) from p: [(k, args)] by k = cmd + 50, and the
    position after its end marker (-18) and jump target."""
    out = []
    while p < len(data):
        cmd = s8(data[p]); p += 1
        if cmd == -18:
            return out, p + 2
        k = cmd + 50
        if not 0 <= k <= 49:
            continue
        start = p
        if k in (0, 9, 14, 15, 33, 34):
            p += 1
        elif k in (4, 41):
            p += 2
        elif k in (13, 27):
            p += 3
        elif k in (36, 39):
            p += 4
        elif k == 25:
            sub = s8(data[p]); p += 1
            if sub in (-49, -48):
                p += 1 + data[p]
        elif k == 35:
            sub = s8(data[p]); p += 1
            p += 4 if sub == -11 else 2
        elif k == 37:
            first = s8(data[p]); p += 1
            if first == -1:
                p += 2
            else:
                while p < len(data) and s8(data[p]) != -1:
                    p += 1
                p += 1
        out.append((k, bytes(data[start:p])))
    raise ValueError(f"a condition at {p} has no end")


def _walk_v2_op(data: bytes, cmd: int, p: int):
    """One EOB2 command's detail, jump targets and the position after it."""
    u16 = lambda q: int.from_bytes(data[q:q + 2], "little")
    sub = s8(data[p]) if p < len(data) else 0
    if cmd == -1:
        return sub, [], p + 1 + {-23: 4, -19: 1, -9: 3}.get(sub, 0)
    if cmd == -2:
        return sub, [], p + 1 + {-23: 5, -22: 2, -9: 4}.get(sub, 0)
    if cmd in (-3, -4, -14, -17, -24, -27, -30):
        return None, ([u16(p)] if cmd in (-14, -17) else []), p + 2
    if cmd == -5:
        return None, [], p + 14
    if cmd == -6:                                 # oeob_movePartyOrObject, EOB2's layout
        q = p + 1
        if sub == -31:
            q += 2
        if sub in (-31, -11):
            for _ in range(2):
                q += 1 if s8(data[q]) == -21 else 2
                q += 2
        else:
            q += 4
        return sub, [], q
    if cmd == -7:
        return None, [], p + 4
    if cmd == -8:                                 # oeob_printMessage_v2: string, colour, (unused)
        return u16(p), [], p + 4
    if cmd in (-9, -11):
        return sub, [], p + 1 + {-17: 1, -16: 1, -13: 2}.get(sub, 0)
    if cmd == -10:
        return None, [], p + 3
    if cmd == -12:
        return None, [], p + 2
    if cmd == -13:                                # + flags, saving throw, its effect
        return None, [], p + 7
    if cmd in (-15, -16, -28):
        return None, [], p
    if cmd == -18:
        tokens, q = _if_tokens_v2(data, p)
        return tokens, [u16(q - 2)], q
    if cmd == -19:
        return sub, [], p + 1 + (0 if sub == -1 else 2)
    if cmd == -20:                                # -27 change level (+sub), else a monster set
        return sub, [], p + (6 if sub == -27 else 16)
    if cmd == -21:
        return None, [], p + (3 if sub == -30 else 1)
    if cmd == -22:                                # oeob_createItem_v2
        flg = data[p + 5]
        return None, [], p + 6 + bin(flg & 7).count("1")
    if cmd == -23:
        return None, [], p + 7
    if cmd in (-25,):
        return None, [], p
    if cmd == -26:
        return s8(data[p]), [], p + 1
    if cmd == -29:                                # oeob_dialogue
        q = p + 1 + {-45: 20, -40: 8, -8: 4}.get(sub, 0)
        return (sub, bytes(data[p + 1:q])), [], q
    raise ValueError(f"command {cmd}")


def walk(data: bytes, start: int, end: int, v2: bool = True):
    """(trilogy build) Read an EOB2 script from `start` to `end`: ([(position,
    op, detail, jump targets)], error or None). Bytes that aren't commands are
    passed over, as the interpreter does."""
    ops, p = [], start
    try:
        while p < min(end, len(data)):
            pos = p
            cmd = s8(data[p]); p += 1
            if not -31 < cmd < 0:
                continue
            detail, jumps, p = _walk_v2_op(data, cmd, p)
            ops.append((pos, cmd, detail, jumps))
    except (ValueError, IndexError) as e:
        return ops, f"at {p}: {e}"
    return ops, None


def string_indexes(op: int, detail) -> list[int]:
    """The script strings an EOB2 command uses (from walk's detail)."""
    if op == -8:
        return [detail]
    if op == -29:
        sub, args = detail
        u = lambda q: int.from_bytes(args[q:q + 2], "little")
        if sub == -40:
            return [u(2), u(4), u(6)]
        if sub == -8:
            return [u(2)]
    return []


def decode(data: bytes, start: int, end: int, v2: bool | None = None) -> list:
    """The ops of a script from `start` to `end` (a block's own part), as
    (op number, detail): op numbers as the handlers' (-1 set wall ... -26);
    for -18 (if) the detail is the condition's tokens. Stops at anything it
    can't read. (trilogy build) EOB2's scripts (`v2`, by default the current
    game's rules) are read by walk()."""
    if v2 is None:
        import games
        v2 = games.current().rules.script_v2
    if v2:
        return [(op, detail) for _pos, op, detail, _j in walk(data, start, end)[0]]
    ops, p = [], start
    while p < min(end, len(data)):
        cmd = s8(data[p]); p += 1
        if not -27 < cmd < 0:
            continue
        sub = s8(data[p]) if p < len(data) else 0
        if cmd == -1:
            ops.append((cmd, sub)); p += 1 + {-23: 4, -19: 1, -9: 3}.get(sub, 0)
        elif cmd == -2:
            ops.append((cmd, sub)); p += 1 + {-23: 5, -22: 2, -9: 4}.get(sub, 0)
        elif cmd in (-3, -4):
            ops.append((cmd, None)); p += 2
        elif cmd == -5:
            ops.append((cmd, None)); p += 14
        elif cmd == -6:
            ops.append((cmd, sub)); p += 1 + (2 if sub == -15 else 4)
        elif cmd == -7:
            ops.append((cmd, None)); p += 4
        elif cmd == -8:
            try:
                p = data.index(b"\0", p) + 3
            except ValueError:
                break
            ops.append((cmd, None))
        elif cmd in (-9, -11):
            ops.append((cmd, sub)); p += 1 + {-17: 1, -16: 1, -13: 2}.get(sub, 0)
        elif cmd == -10:
            ops.append((cmd, None)); p += 3
        elif cmd == -12:
            ops.append((cmd, None)); p += 2
        elif cmd == -13:
            ops.append((cmd, None)); p += 4
        elif cmd in (-14, -17):
            ops.append((cmd, None)); p += 2
        elif cmd in (-15, -16):
            ops.append((cmd, None))
        elif cmd == -18:
            tokens, p = _if_tokens(data, p)
            ops.append((cmd, tokens))
        elif cmd == -19:
            ops.append((cmd, sub)); p += 1 + (0 if sub == -1 else 2)
        elif cmd == -20:
            ops.append((cmd, None)); p += 5
        elif cmd == -21:
            ops.append((cmd, None)); p += 3 if sub == -30 else 1
        elif cmd == -22:
            ops.append((cmd, None)); p += 5
        elif cmd == -23:
            ops.append((cmd, None)); p += 7
        elif cmd == -24:
            ops.append((cmd, None)); p += 2
        elif cmd == -25:
            ops.append((cmd, None))
        elif cmd == -26:
            ops.append((cmd, None)); p += 1
    return ops


def _tests_item_v2(tokens) -> bool:
    """An EOB2 condition testing for a particular item: the item last used, by type or number
    (9, -31 / -11), the item in hand (25), this item on a block (36), items of a type at a
    block (39), characters carrying an item (35, -11). Not "any item used" or "a melee weapon"
    (9, -36): those are things to break (barrels, windows, statues) - secrets, not puzzles."""
    for k, args in tokens:
        if k in (25, 36, 39) or (k == 9 and args[:1] in (b"\xe1", b"\xf5")) or (k == 35 and args[:1] == b"\xf5"):
            return True
    return False


def wants_item(data: bytes, start: int, end: int) -> bool:
    """Does this part of a script test for an item - the one in hand (its type
    or which it is) or items put on a square - and then change the level (a
    wall, a door, a new item, a flag)? A lock, a socket for a gem, an altar,
    a plate to weigh down."""
    import games
    v2 = games.current().rules.script_v2
    ops = decode(data, start, end, v2)
    if v2:                         # (our fix) EOB2's conditions are its own (k = cmd + 50)
        tests = any(op == -18 and _tests_item_v2(detail) for op, detail in ops)
    else:
        tests = any(op == -18 and any(k in (24, 27) or (k == 13 and a in (-31, -11)) for k, a in detail)
                    for op, detail in ops)
    changes = any(op in (-1, -2, -3, -22) or (op == -9 and detail in (-17, -16)) for op, detail in ops)
    return tests and changes

