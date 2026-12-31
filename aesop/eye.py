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
aesop.eye - EOB3's own built-ins (EOB3 step E3-3): the natives EYE.EXE added to
AESOP - saving and restoring the world, levels, maze steps, spells' bookkeeping.
Ported from Thirdeye runtime/eye.cpp and savegame/*.cpp (github.com/psi29a/thirdeye,
GPLv3), with the save files read as what they are: AESOP save_range dumps
(aesop.savefiles).

The world lives in the working SAVEGAME folder: ITEMS.TMP holds objects 0-999
(the kernel at 0 with the party's place, the party, every item), LVLnn.TMP
objects 1000-1999 of level nn. restore_range puts each record's object back
in its slot with its statics, then (restoring) sends each "restore".

    rt = EyeRuntime(res, save_dir, host=None)
"""
from __future__ import annotations

import shutil
import struct
from pathlib import Path

from aesop.runtime import Runtime
from aesop.savefiles import (read_range, write_range, read_dir, DIR_SLOTS, EMPTY_NAME, Staged,
                             range_bytes, DEAD)
from aesop.vm import make_addr, STATIC
from aesop.transfer import TransferFile

KERNEL = 1382                 # the kernel's class
CAMP = 1385                   # the camp menu's class: B:active@0, B:outtake@1, B:selecting@5
UI_SCREEN_STATIC = 265        # kernel static: non-zero while a menu/dialog screen is up
MSG_RESTORE = 2
SLOT_NAMES_OBJ = 16000        # a runtime buffer the scripts read slot names from
SLOT_NAME_LEN = 32
SAVE_SLOTS = 24


def ui_screen(objects) -> bool:
    """Is a menu or dialog up instead of the dungeon? (Thirdeye uiScreenActive)"""
    kernel = camp = None
    for i, c in enumerate(objects.list):
        if c == KERNEL and kernel is None:
            kernel = i
        elif c == CAMP and camp is None:
            camp = i
    if kernel is not None:
        s = objects.statics_or_none(kernel)
        if s is not None and len(s) >= UI_SCREEN_STATIC + 2 and (s[UI_SCREEN_STATIC] | s[UI_SCREEN_STATIC + 1] << 8):
            return True
    if camp is not None:                      # camp doesn't touch the kernel's screen (Thirdeye)
        s = objects.statics_or_none(camp)
        base = objects.cls(CAMP).base
        if s is not None and any(base + off < len(s) and s[base + off] for off in (0, 1, 5)):
            return True
    return False


class EyeRuntime(Runtime):
    def __init__(self, res, save_dir, host=None, record: bool = False, **kw) -> None:
        super().__init__(res, host=host, record=record, **kw)
        self.save_dir = Path(save_dir)
        self.slot_names = bytearray(SLOT_NAME_LEN * SAVE_SLOTS)
        self.level_loads: list[int] = []
        self.live_slot: int | None = None          # (aesop.saves3) the slot the live files came from
        self._names_before: bytes | None = None    # the name buffer before write_save_directory
        self._items_failed: set[int] = set()        # slots whose party copy failed this restore
        self.transfer: TransferFile | None = None    # (E3-6) the open party transfer file

    def attach(self, objects, vm) -> None:
        super().attach(objects, vm)
        objects.natives[SLOT_NAMES_OBJ] = self.slot_names

    # ---- restore_range / save_range ----
    def restore_range(self, name: str, first: int, last: int, restoring: bool) -> int:
        """The records of a working file into their slots (first..last); then "restore" to
        each when restoring. Returns how many objects came back."""
        objects, events = self.objects, self.events
        recs = [r for r in read_range(self.save_dir / name) if first <= r.slot <= last]
        if len(recs) != last - first + 1:
            self.unknown.add(f"restore_range/{name}")          # missing, damaged or cut short
        good, empty = {}, set()
        for r in recs:
            if r.cls is None:
                empty.add(r.slot)                              # the file says: nothing here
            elif objects.has_class(self.res.name(r.cls)):
                good[r.slot] = r
            else:
                self.unknown.add(f"restore_range/{name}/class")
        placed = []
        for slot in range(first, min(last + 1, max(len(objects.list), first))):
            if slot not in good and objects.lookup(slot) >= 0:
                if slot not in empty and slot in objects.running:
                    continue          # a damaged or missing record: keep the object that's running
                events.cancel_entity_requests(slot)
                objects.drop(slot)
        for slot, r in sorted(good.items()):
            if objects.lookup(slot) >= 0:
                events.cancel_entity_requests(slot)
            objects.alloc(slot, r.cls, r.data)
            placed.append(slot)
        if restoring:
            for slot in placed:
                if objects.lookup(slot) >= 0:
                    objects.send(slot, MSG_RESTORE, [])
        return len(placed)

    def save_range(self, name: str, first: int, last: int) -> bool:
        try:
            write_range(self.save_dir / name, self.objects, first, last)
            return True
        except OSError:
            self.unknown.add(f"save_range/{name}")
            return False

    @staticmethod
    def level_file(level: int, slot: int | None = None) -> str:
        return f"LVL{level:02d}.TMP" if slot is None else f"LVL{level:02d}_{slot:02d}.BIN"

    def _copy_slot(self, src: str, dst: str) -> bool:
        s = self.save_dir / src
        if not s.is_file():
            return False
        try:
            shutil.copyfile(s, self.save_dir / dst)
        except OSError:
            self.unknown.add(f"copy/{src}")
            return False
        return True

    # ---- the world ----
    def rt_resume_items(self, a):
        first = a[0] if len(a) > 0 else 0
        last = a[1] if len(a) > 1 else 999
        restoring = bool(a[2]) if len(a) > 2 else True
        self.restore_range("ITEMS.TMP", first, last, restoring)
        slot, self.live_slot = self.live_slot, None    # (a quick save or autosave just put in place:
        hook = getattr(self, "on_restored", None)      #  its gambits and automap)
        if slot is not None and hook is not None:
            hook(slot)

    def rt_resume_level(self, a):
        level = a[0] if a else 0
        if 1 <= level <= 14:
            self.level_loads.append(level)
            self.restore_range(self.level_file(level), 1000, 1999, True)

    def rt_change_level(self, a):
        old, new = (a[0], a[1]) if len(a) >= 2 else (0, 0)
        if 1 <= old <= 14:
            self.save_range(self.level_file(old), 1000, 1999)
        if 1 <= new <= 14:
            self.level_loads.append(new)
            self.restore_range(self.level_file(new), 1000, 1999, True)

    def rt_suspend_game(self, a):
        """The live world to the TMP files - ITEMS and the current level in one commit."""
        level = a[0] if a else 0
        txn = Staged(self.save_dir)
        txn.write("ITEMS.TMP", range_bytes(self.objects, 0, 999))
        if 1 <= level <= 14:
            txn.write(self.level_file(level), range_bytes(self.objects, 1000, 1999))
        if not txn.commit():
            self.unknown.add("save_range/suspend_game")
        return 0

    def rt_save_game(self, a):
        """save_game(slot, level): the party and items -> ITEMS_nn.BIN, the live level ->
        LVLll_nn.BIN, every other level's TMP -> LVLxx_nn.BIN; all or nothing. Slot 0 is the
        new game's files: refused (EYE.C). 1 = saved."""
        slot, level = a[0], a[1]
        if not 1 <= slot <= 99 or not 1 <= level <= 14:
            return 0
        txn = Staged(self.save_dir)
        txn.write(f"ITEMS_{slot:02d}.BIN", range_bytes(self.objects, 0, 999))
        txn.write(self.level_file(level, slot), range_bytes(self.objects, 1000, 1999))
        for n in range(1, 15):
            if n != level and (self.save_dir / self.level_file(n)).is_file():
                txn.copy(self.level_file(n), self.level_file(n, slot))
        if txn.commit():
            self._names_before = None
            hook = getattr(self, "on_saved", None)      # (E3-8c) the launcher's Continue
            if hook is not None:
                hook(slot)
            return 1
        self.unknown.add(f"save_range/save_game {slot}")
        if self._names_before is not None:         # the scripts named the slot first: take it back
            self.slot_names[:] = self._names_before
            self._names_before = None
            self._write_dir()
        return 0

    def rt_write_save_directory(self, a):
        """The slot names the scripts typed into (savegame_title's buffer) -> SAVEGAME.DIR.
        The camp names the slot before saving; if that save fails, save_game takes it back."""
        names = read_dir(self.save_dir / "SAVEGAME.DIR")
        before = bytearray(len(self.slot_names))
        for i in range(DIR_SLOTS):
            n = names[i] if i < len(names) else None
            text = (n or EMPTY_NAME).encode("latin-1", "replace")[:SLOT_NAME_LEN - 1]
            before[i * SLOT_NAME_LEN: i * SLOT_NAME_LEN + len(text)] = text
        self._names_before = bytes(before)
        self._write_dir()

    def _write_dir(self) -> None:
        out = bytearray()
        for i in range(DIR_SLOTS):
            raw = bytes(self.slot_names[i * SLOT_NAME_LEN:(i + 1) * SLOT_NAME_LEN])
            name = raw.split(b"\0", 1)[0][:SLOT_NAME_LEN - 1]
            out += (name if name else EMPTY_NAME.encode()) + b"\r\n"
        out += b"\x1a"
        txn = Staged(self.save_dir)
        txn.write("SAVEGAME.DIR", bytes(out))
        if not txn.commit():
            self.unknown.add("save_range/SAVEGAME.DIR")

    def rt_create_initial_binary_files(self, a):
        """The cold boot's reset of the working files; we keep the working copy as it is."""
        return 0

    def rt_restore_items(self, a):
        slot = a[0] if a else 0
        self._items_failed.discard(slot)
        txn = Staged(self.save_dir)
        if (self.save_dir / f"ITEMS_{slot:02d}.BIN").is_file():
            txn.copy(f"ITEMS_{slot:02d}.BIN", "ITEMS.TMP")
        if not txn.pending or not txn.commit():
            self._items_failed.add(slot)            # restore_level_objects won't load this slot
            if txn.pending:
                self.unknown.add(f"copy/ITEMS_{slot:02d}.BIN")
            return 0
        self.restore_range("ITEMS.TMP", 0, 999, True)
        hook = getattr(self, "on_restored", None)      # (E3-8d) the slot's gambits
        if hook is not None:
            hook(slot)
        return 1

    def rt_restore_level_objects(self, a):
        slot, level = a[0], a[1]
        if slot in self._items_failed:
            return 0                       # its party didn't come back: keep this world whole
        if not 1 <= level <= 14 or not (self.save_dir / self.level_file(level, slot)).is_file():
            return 0                       # the slot lacks this level: nothing touched
        txn = Staged(self.save_dir)
        for n in range(1, 15):
            if (self.save_dir / self.level_file(n, slot)).is_file():
                txn.copy(self.level_file(n, slot), self.level_file(n))
        if not txn.commit():
            self.unknown.add(f"copy/levels of slot {slot}")
            return 0
        if 1 <= level <= 14:
            self.level_loads.append(level)
            self.restore_range(self.level_file(level), 1000, 1999, True)
        return 1

    # ---- the save picker's list ----
    def rt_read_save_directory(self, a):
        names = read_dir(self.save_dir / "SAVEGAME.DIR")
        self.slot_names[:] = bytes(len(self.slot_names))
        for i in range(min(SAVE_SLOTS, max(DIR_SLOTS, len(names)))):
            n = names[i] if i < len(names) else None
            text = (n or EMPTY_NAME).encode("latin-1", "replace")[:SLOT_NAME_LEN - 1]
            self.slot_names[i * SLOT_NAME_LEN: i * SLOT_NAME_LEN + len(text)] = text

    def rt_savegame_title(self, a):
        slot = a[0]
        if not 0 <= slot < SAVE_SLOTS:
            return 0
        off = slot * SLOT_NAME_LEN
        if self.slot_names[off] == 0:
            names = read_dir(self.save_dir / "SAVEGAME.DIR")
            n = names[slot] if slot < len(names) else None
            text = (n or EMPTY_NAME).encode("latin-1", "replace")[:SLOT_NAME_LEN - 1]
            self.slot_names[off:off + len(text)] = text
        return make_addr(STATIC, off, SLOT_NAMES_OBJ)

    # ---- resources and strings ----
    def rt_load_resource(self, a):
        from aesop.vm import decode_addr
        first_is_addr = decode_addr(a[0])[0] in (0xA, 0xB)
        dest, num = (a[0], a[1]) if first_is_addr else (a[1], a[0])
        try:
            data = self.res.entry(num & 0xFFFF).data
        except KeyError:
            self.unknown.add("load_resource/resource")
            return 0
        if not self.vm.write_bytes(dest, data):
            self.unknown.add("load_resource/dest")
        return 0

    def rt_string_compare(self, a):
        x, y = self._string(a[0]).lower(), self._string(a[1]).lower()
        return (x > y) - (x < y)

    # ---- the maze ----
    _DX = ((0, 0, 0, 0), (0, 1, 0, -1), (0, 0, 0, 0), (-1, 0, 1, 0), (0, -1, 0, 1), (1, 0, -1, 0))
    _DY = ((0, 0, 0, 0), (-1, 0, 1, 0), (0, 0, 0, 0), (0, -1, 0, 1), (1, 0, -1, 0), (0, 1, 0, -1))
    _SQ = [i * i for i in range(32)]

    def rt_step_FDIR(self, a):
        fdir, d = a[0] & 3, a[1]
        if d == 1:
            fdir = (fdir + 3) & 3
        elif d == 3:
            fdir = (fdir + 1) & 3
        return fdir

    def rt_distance(self, a):
        dx, dy = abs(a[0] - a[2]), abs(a[1] - a[3])
        num = dx * dx + dy * dy
        root = 0
        while root < 31 and self._SQ[root] < num:
            root += 1
        return root

    def rt_seek_direction(self, a):
        dx, dy = a[2] - a[0], a[3] - a[1]
        if dx < 0:
            return 5 if dy > 0 else 7 if dy < 0 else 6
        if dx > 0:
            return 3 if dy > 0 else 1 if dy < 0 else 2
        return 4 if dy > 0 else 0 if dy < 0 else -1

    def _step(self, a, table):
        coord, fdir, mtype, dist = a[0], a[1] & 3, a[2], a[3]
        if not dist:
            return coord
        if mtype == 7:
            coord += table[1][fdir] + table[3][fdir]
        elif mtype == 8:
            coord += 2 * table[1][fdir]
        elif mtype == 9:
            coord += table[1][fdir] + table[5][fdir]
        elif 1 <= mtype <= 6:
            coord += dist * table[mtype - 1][fdir]
        return coord & 31

    def rt_step_X(self, a):
        return self._step(a, self._DX)

    def rt_step_Y(self, a):
        return self._step(a, self._DY)

    def rt_step_square_X(self, a):
        x, r, d = a[0], a[1], a[2]
        if d == 1 and (r & 1):
            x = (x + 1) & 31
        elif d == 3 and not (r & 1):
            x = (x - 1) & 31
        return x

    def rt_step_square_Y(self, a):
        y, r, d = a[0], a[1], a[2]
        if d == 0 and r < 2:
            y = (y - 1) & 31
        elif d == 2 and r >= 2:
            y = (y + 1) & 31
        return y

    def rt_step_region(self, a):
        r, d = a[0], a[1]
        if d in (0, 2):
            r ^= 2
        elif d in (1, 3):
            r ^= 1
        return r

    # ---- spells' bookkeeping ----
    def rt_spell_request(self, a):
        toff = 110 if a[2] else 10
        num = a[3]
        stat = self.vm.read_bytes(a[0], toff + num)
        cnt = self.vm.read_bytes(a[1], toff + num)
        if stat is None or cnt is None:
            return 0
        sb = lambda b: b - 256 if b > 127 else b
        for i in range(num):
            n, h = sb(stat[toff + i]), sb(cnt[toff + i])
            if n != -1 and h < n:
                return 1
        return 0

    def rt_spell_list(self, a):
        lvl, mx = a[2], a[4]
        l = 10 * (lvl - 1)
        base = (110 if a[1] else 10) + l
        cnt = self.vm.read_bytes(a[0], base + 10)
        if cnt is None or mx <= 0:
            return 0
        out = bytearray()
        for i in range(10):
            n = cnt[base + i]
            n = n - 256 if n > 127 else n
            for _ in range(max(0, n)):
                if len(out) >= mx:
                    break
                out.append((i + l) & 0xFF)
        if out:
            self.vm.write_bytes(a[3], bytes(out))
        return len(out)

    def rt_magic_field(self, a):
        p, red, yel, sparkle = a[0], a[1] != 0, a[2] != 0, a[3]
        x = (8, 80)[p & 1] + 176
        y = (2, 54, 106)[(p >> 1) % 3]
        rc, yc = 0x23, 0x37
        if sparkle != -1:
            rc, yc = (rc + sparkle) & 0xFF, (yc + sparkle) & 0xFF
        s = self.screen
        if red != yel:
            c = rc if red else yc
            s.draw_rect(x, y, x + 63, y + 49, c)
        elif red and yel:
            for lp in range(0, 64, 16):
                sx = x + lp
                s.draw_line(sx, y, sx + 7, y, rc)
                s.draw_line(sx + 8, y + 49, sx + 15, y + 49, rc)
                s.draw_line(sx + 8, y, sx + 15, y, yc)
                s.draw_line(sx, y + 49, sx + 7, y + 49, yc)
            for lp in range(1, 48, 12):
                sy = y + lp - 1
                s.draw_line(x, sy + 1, x, sy + 6, yc)
                s.draw_line(x + 63, sy + 7, x + 63, sy + 12, yc)
                s.draw_line(x, sy + 7, x, sy + 12, rc)
                s.draw_line(x + 63, sy + 1, x + 63, sy + 6, rc)

    def rt_arrow_count(self, a):
        """(E3-6) arrow_count(pc): the arrows in the transfer file's character's quiver."""
        return self.transfer.arrow_count(a[0]) if self.transfer is not None and a else 0

    def rt_read_initial_items(self, a):
        return 0

    # ---- (E3-6) the party transfer (aesop/transfer.py) ----
    def rt_open_transfer_file(self, a):
        """open_transfer_file(name): a handle (here the file's length), 0 if there's none.
        The host hands over the bytes: CHARGEN\\CREATE.SAV (our character creation's
        party) or TRANSFER.SAV (an EOB2 save picked for Summon the Heroes)."""
        name = self._string(a[0]).replace("\\", "/").rsplit("/", 1)[-1].upper()
        get = getattr(self.host, "transfer_file", None)
        data = get(name) if get is not None else None
        self.transfer = TransferFile(data) if data else None
        if data:
            self._seed_world()
        return len(data) if data else 0

    NEW_GAME_ITEMS = "ITEMS_00.BIN"     # the new game: the kernel, the levels' objects, the world's
    PARTY_SLOTS = range(32, 36)          # items, the default party (32-35) and the NPCs (36-41)

    def _new_game_records(self) -> list:
        return [r for r in read_range(self.save_dir / self.NEW_GAME_ITEMS) if 0 <= r.slot <= 999]

    def _party_item(self, r) -> bool:
        """A new-game item the default party carries (its first word: the owner's slot)."""
        return (r.cls is not None and r.slot >= 100 and len(r.data) >= 2
                and self.objects.is_a(self.res.name(r.cls), "items")
                and int.from_bytes(r.data[:2], "little") in self.PARTY_SLOTS)

    def _seed_world(self) -> None:
        """The world's items alive before xfer makes the party's (which takes the free item
        slots it sees), so the two never share a slot. Not the default party's things."""
        if self.objects is None:
            return
        for r in self._new_game_records():
            if (100 <= r.slot and r.cls is not None and self.objects.lookup(r.slot) < 0
                    and self.objects.is_a(self.res.name(r.cls), "items") and not self._party_item(r)):
                self.objects.alloc(r.slot, r.cls, r.data)

    def rt_close_transfer_file(self, a):
        self.transfer = None
        return 0

    def rt_player_attrib(self, a):
        return self.transfer.player_attrib(a[0], a[1], a[2]) if self.transfer else 0

    def rt_item_attrib(self, a):
        if self.transfer is None:
            return -1 if a[2] == 1 else 0
        return self.transfer.item_attrib(a[0], a[1], a[2])

    def initial_items(self) -> bytes:
        """ITEMS.TMP for a new party: the new game's file with the live objects (the new
        party, its items, the world's) in their slots from 32 on, and the default party's four
        places and carried items gone. Slots 0-31 (the kernel, made after this, and the levels'
        objects) are the new game's."""
        objects = self.objects
        base = {r.slot: r for r in self._new_game_records()}
        out = bytearray(b"\x1a")
        for slot in range(0, 1000):
            r = base.get(slot)
            if slot >= 32 and objects.lookup(slot) >= 0:      # (0-31: the kernel and the levels'
                                                              # objects, as the new game has them -
                                                              # slot 0 still holds `start` here)
                s = objects.statics(slot)
                out += struct.pack("<HIH", slot, objects.list[slot], len(s)) + bytes(s)
            elif r is None or r.cls is None or slot in self.PARTY_SLOTS or self._party_item(r):
                out += struct.pack("<HIH", slot, DEAD, 0)
            else:
                out += struct.pack("<HIH", slot, r.cls, len(r.data)) + bytes(r.data)
        return bytes(out)

    def rt_write_initial_tempfiles(self, a):
        """EYE.C: the items file (initial_items) and each level's new-game file
        (LVLnn_00.BIN) as its working file - one commit."""
        txn = Staged(self.save_dir)
        txn.write("ITEMS.TMP", self.initial_items())
        for n in range(1, 15):
            if (self.save_dir / self.level_file(n, 0)).is_file():
                txn.copy(self.level_file(n, 0), self.level_file(n))
        if not txn.commit():
            self.unknown.add("save_range/write_initial_tempfiles")
        return 0


