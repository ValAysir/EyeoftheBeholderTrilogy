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
aesop.miles_adlib - AIL's AdLib driver (ADLIB.ADV, Miles Audio Interface Library
version 2) for EOB3's music (step E3-5): MIDI channels on the OPL2's nine voices.
Ported from ScummVM audio/miles_adlib.cpp (GPL), its OPL2 path: 16 virtual voices
over 9 physical ones (a voice beyond 9 waits for priority), timbres from an AIL
global timbre library (STDPATCH.AD), the percussion channel 9 from bank 127.

    timbres = Timbres(open("STDPATCH.AD", "rb").read())
    drv = Driver(chip, timbres); drv.send(0x90, 60, 100)
"""
from __future__ import annotations

import struct

VIRTUAL, PHYSICAL = 16, 9
PERCUSSION_BANK = 127
OP1 = (0x00, 0x01, 0x02, 0x08, 0x09, 0x0A, 0x10, 0x11, 0x12)
OP2 = (0x03, 0x04, 0x05, 0x0B, 0x0C, 0x0D, 0x13, 0x14, 0x15)
UPD_20, UPD_40, UPD_60, UPD_C0, UPD_E0, UPD_A0 = 1, 2, 4, 8, 16, 32
UPD_ALL = 0x3F
CC_PATCH_BANK, CC_PROTECT_VOICE, CC_PROTECT_TIMBRE = 114, 112, 113
CC_MODULATION, CC_VOLUME, CC_PANNING, CC_EXPRESSION, CC_SUSTAIN = 1, 7, 10, 11, 64
CC_RESET_ALL, CC_ALL_NOTES_OFF = 121, 123
PITCH_DEFAULT = 0x2000

FREQ = (
    0x02B2, 0x02B4, 0x02B7, 0x02B9, 0x02BC, 0x02BE, 0x02C1, 0x02C3, 0x02C6, 0x02C9, 0x02CB, 0x02CE,
    0x02D0, 0x02D3, 0x02D6, 0x02D8, 0x02DB, 0x02DD, 0x02E0, 0x02E3, 0x02E5, 0x02E8, 0x02EB, 0x02ED,
    0x02F0, 0x02F3, 0x02F6, 0x02F8, 0x02FB, 0x02FE, 0x0301, 0x0303, 0x0306, 0x0309, 0x030C, 0x030F,
    0x0311, 0x0314, 0x0317, 0x031A, 0x031D, 0x0320, 0x0323, 0x0326, 0x0329, 0x032B, 0x032E, 0x0331,
    0x0334, 0x0337, 0x033A, 0x033D, 0x0340, 0x0343, 0x0346, 0x0349, 0x034C, 0x034F, 0x0352, 0x0356,
    0x0359, 0x035C, 0x035F, 0x0362, 0x0365, 0x0368, 0x036B, 0x036F, 0x0372, 0x0375, 0x0378, 0x037B,
    0x037F, 0x0382, 0x0385, 0x0388, 0x038C, 0x038F, 0x0392, 0x0395, 0x0399, 0x039C, 0x039F, 0x03A3,
    0x03A6, 0x03A9, 0x03AD, 0x03B0, 0x03B4, 0x03B7, 0x03BB, 0x03BE, 0x03C1, 0x03C5, 0x03C8, 0x03CC,
    0x03CF, 0x03D3, 0x03D7, 0x03DA, 0x03DE, 0x03E1, 0x03E5, 0x03E8, 0x03EC, 0x03F0, 0x03F3, 0x03F7,
    0x03FB, 0x03FE, 0xFE01, 0xFE03, 0xFE05, 0xFE07, 0xFE08, 0xFE0A, 0xFE0C, 0xFE0E, 0xFE10, 0xFE12,
    0xFE14, 0xFE16, 0xFE18, 0xFE1A, 0xFE1C, 0xFE1E, 0xFE20, 0xFE21, 0xFE23, 0xFE25, 0xFE27, 0xFE29,
    0xFE2B, 0xFE2D, 0xFE2F, 0xFE31, 0xFE34, 0xFE36, 0xFE38, 0xFE3A, 0xFE3C, 0xFE3E, 0xFE40, 0xFE42,
    0xFE44, 0xFE46, 0xFE48, 0xFE4A, 0xFE4C, 0xFE4F, 0xFE51, 0xFE53, 0xFE55, 0xFE57, 0xFE59, 0xFE5C,
    0xFE5E, 0xFE60, 0xFE62, 0xFE64, 0xFE67, 0xFE69, 0xFE6B, 0xFE6D, 0xFE6F, 0xFE72, 0xFE74, 0xFE76,
    0xFE79, 0xFE7B, 0xFE7D, 0xFE7F, 0xFE82, 0xFE84, 0xFE86, 0xFE89, 0xFE8B, 0xFE8D, 0xFE90, 0xFE92,
    0xFE95, 0xFE97, 0xFE99, 0xFE9C, 0xFE9E, 0xFEA1, 0xFEA3, 0xFEA5, 0xFEA8, 0xFEAA, 0xFEAD, 0xFEAF)
VELOCITY = (82, 85, 88, 91, 94, 97, 100, 103, 106, 109, 112, 115, 118, 121, 124, 127)


class TimbreError(Exception):
    pass


class Timbre:
    __slots__ = ("bank", "patch", "transposition", "r20a", "r40a", "r60a", "r80a", "rE0a", "rC0",
                 "r20b", "r40b", "r60b", "r80b", "rE0b")


class Timbres:
    """An AIL global timbre library: {u8 patch, u8 bank, u32 offset} until 0xFF 0xFF; each timbre
    u16 size (14), s8 transposition, op1 20/40/60/80/E0, C0, op2 20/40/60/80/E0."""

    def __init__(self, data: bytes) -> None:
        self._by = {}
        p = 0
        try:
            while True:
                patch, bank = data[p], data[p + 1]
                p += 2
                if patch == 0xFF and bank == 0xFF:
                    break
                off = struct.unpack_from("<I", data, p)[0]
                p += 4
                if struct.unpack_from("<H", data, off)[0] != 14:
                    continue                     # an OPL3 / unknown timbre size
                t = Timbre()
                t.bank, t.patch = bank, patch
                t.transposition = struct.unpack_from("<b", data, off + 2)[0]
                (t.r20a, t.r40a, t.r60a, t.r80a, t.rE0a, t.rC0,
                 t.r20b, t.r40b, t.r60b, t.r80b, t.rE0b) = data[off + 3: off + 14]
                self._by.setdefault((bank, patch), t)
        except (IndexError, struct.error) as err:
            raise TimbreError(f"damaged timbre library ({err})") from err
        if not self._by:
            raise TimbreError("no timbres")

    def __len__(self) -> int:
        return len(self._by)

    def find(self, bank: int, patch: int):
        return self._by.get((bank, patch))


class _Channel:
    __slots__ = ("bank", "timbre", "program", "bender", "range", "protect", "volume", "expression",
                 "panning", "modulation", "sustain", "active")

    def __init__(self) -> None:
        self.bank, self.timbre, self.program = 0, None, 0
        self.bender, self.range = PITCH_DEFAULT, 12            # AIL 2: pitch range 12
        self.protect, self.volume, self.expression, self.panning = 0, 0x7F, 127, 0x40
        self.modulation = self.sustain = self.active = 0


class _Virtual:
    __slots__ = ("in_use", "channel", "timbre", "physical", "phys", "priority", "original_note",
                 "note", "transposition", "velocity", "sustained")

    def __init__(self) -> None:
        self.in_use = self.physical = self.sustained = False
        self.channel = self.phys = self.original_note = self.note = self.transposition = 0
        self.timbre, self.priority, self.velocity = None, 0, 0


class Driver:
    def __init__(self, chip, timbres: Timbres) -> None:
        self.chip = chip
        self.timbres = timbres
        self.channels = [_Channel() for _ in range(16)]
        self.virtual = [_Virtual() for _ in range(VIRTUAL)]
        self.phys_in_use = [False] * PHYSICAL
        self.phys_virtual = [0] * PHYSICAL
        self.phys_b0 = [0] * PHYSICAL
        self.circular = PHYSICAL                             # circular physical assignment
        self.master = 127                                    # (our music volume, 0-127)
        self.reset()

    def _reg(self, r: int, v: int) -> None:
        self.chip.write(r, v & 0xFF)

    def reset(self) -> None:
        r = self._reg
        r(0x01, 0x20)
        r(0x02, 0)
        r(0x03, 0)
        r(0x04, 0x60)
        r(0x04, 0x80)
        r(0x08, 0)
        r(0xBD, 0xC0)
        for base, val in ((0x20, 1), (0x40, 0x3F), (0x60, 0xFF), (0x80, 0x0F), (0xE0, 0)):
            for v in range(PHYSICAL):
                r(base + OP1[v], val)
                r(base + OP2[v], val)
        for base in (0xA0, 0xB0, 0xC0):
            for v in range(PHYSICAL):
                r(base + v, 0)

    # ---- MIDI in ----
    def send(self, status: int, d1: int = 0, d2: int = 0) -> None:
        cmd, ch = status & 0xF0, status & 0x0F
        if cmd == 0x80:
            self.note_off(ch, d1)
        elif cmd == 0x90:
            self.note_on(ch, d1, d2)
        elif cmd == 0xB0:
            self.control(ch, d1, d2)
        elif cmd == 0xC0:
            self.program(ch, d1)
        elif cmd == 0xE0:
            self.pitch_bend(ch, d1, d2)

    def all_off(self) -> None:
        for i, v in enumerate(self.virtual):
            if v.in_use:
                self._release(i)

    # ---- voices ----
    def _free_virtual(self) -> int:
        for i, v in enumerate(self.virtual):
            if not v.in_use:
                return i
        return -1

    def _free_physical(self) -> int:
        p = self.circular
        for _ in range(PHYSICAL):
            p += 1
            if p >= PHYSICAL:
                p = 0
            if not self.phys_in_use[p]:
                self.circular = p
                return p
        return -1

    def note_on(self, ch: int, note: int, velocity: int) -> None:
        if velocity == 0:
            self.note_off(ch, note)
            return
        t = self.timbres.find(PERCUSSION_BANK, note) if ch == 9 else self.channels[ch].timbre
        if t is None:
            return
        vi = self._free_virtual()
        if vi < 0:
            return
        v = self.virtual[vi]
        if ch != 9:
            v.note, v.transposition = note, t.transposition
        else:
            v.note, v.transposition = t.transposition, 0
        v.in_use, v.channel, v.original_note, v.timbre = True, ch, note, t
        v.velocity = VELOCITY[(velocity & 0x7F) >> 3]
        v.physical, v.sustained, v.priority = False, False, 32767
        p = self._free_physical()
        if p < 0:
            self._priority_sort()
            return
        self.channels[ch].active += 1
        v.physical, v.phys = True, p
        self.phys_in_use[p], self.phys_virtual[p] = True, vi
        self._update(vi, True, UPD_ALL)

    def note_off(self, ch: int, note: int) -> None:
        for i, v in enumerate(self.virtual):
            if v.in_use and v.channel == ch and v.original_note == note:
                if self.channels[ch].sustain >= 64:
                    v.sustained = True
                    continue
                self._release(i)

    def _priority_sort(self) -> None:
        prio = [0] * VIRTUAL
        count = 0
        for i, v in enumerate(self.virtual):
            if v.in_use:
                count += 1
                c = self.channels[v.channel]
                pr = 0xFFFF if c.protect >= 64 else v.priority
                pr = pr - c.active if pr >= c.active else 0
                prio[i] = pr
        while count:
            hi_pr, hi_v, lo_pr, lo_v = 0, 0, 65535, 0
            for i, v in enumerate(self.virtual):
                if v.in_use:
                    pr = prio[i]
                    if not v.physical:
                        if pr >= hi_pr:
                            hi_pr, hi_v = pr, i
                    elif pr <= lo_pr:
                        lo_pr, lo_v = pr, i
            if hi_pr < lo_pr or hi_pr == 0:
                break
            if not self.virtual[lo_v].physical or self.virtual[hi_v].physical:
                break
            p = self.virtual[lo_v].phys
            self._release(lo_v)
            w = self.virtual[hi_v]
            self.channels[w.channel].active += 1
            w.physical, w.phys = True, p
            self.phys_in_use[p], self.phys_virtual[p] = True, hi_v
            self._update(hi_v, True, UPD_ALL)
            count -= 1

    def _release(self, vi: int) -> None:
        v = self.virtual[vi]
        if not v.physical:
            v.in_use = False
            return
        self._update(vi, False, UPD_A0)
        v.physical = v.in_use = False
        self.phys_in_use[v.phys] = False
        c = self.channels[v.channel]
        if c.active:
            c.active -= 1

    def _release_sustain(self, ch: int) -> None:
        for v in self.virtual:
            if v.in_use and v.channel == ch and v.sustained:
                self.note_off(ch, v.original_note)

    def _update(self, vi: int, key_on: bool, flags: int) -> None:
        v = self.virtual[vi]
        if not v.physical:
            return
        c = self.channels[v.channel]
        t = v.timbre
        p = v.phys
        o1, o2 = OP1[p], OP2[p]
        r = self._reg
        if flags & UPD_20:
            a, b = t.r20a, t.r20b
            if c.modulation >= 64:
                a, b = a | 0x40, b | 0x40
            r(0x20 + o1, a)
            r(0x20 + o2, b)
        if flags & UPD_40:
            vol = (c.volume * c.expression * 2) >> 8
            if vol:
                vol += 1
            vol = (vol * v.velocity * 2) >> 8
            if vol:
                vol += 1
            vol = min(vol * self.master // 127, 0x7F)
            v1, v2 = (~t.r40a) & 0x3F, (~t.r40b) & 0x3F
            if t.rC0 & 1:
                v1 = v1 * vol // 127
            v2 = v2 * vol // 127
            r(0x40 + o1, (t.r40a & 0xC0) | ((~v1) & 0x3F))
            r(0x40 + o2, (t.r40b & 0xC0) | ((~v2) & 0x3F))
        if flags & UPD_60:
            r(0x60 + o1, t.r60a)
            r(0x60 + o2, t.r60b)
            r(0x80 + o1, t.r80a)
            r(0x80 + o2, t.r80b)
        if flags & UPD_E0:
            r(0xE0 + o1, t.rE0a)
            r(0xE0 + o2, t.rE0b)
        if flags & UPD_C0:
            r(0xC0 + p, t.rC0)
        if flags & UPD_A0:
            if not key_on:
                r(0xB0 + p, self.phys_b0[p] & 0x1F)
                return
            bender = ((c.bender - 0x2000) >> 5) * c.range
            note = v.note + v.transposition - 24
            while True:
                note += 12
                if note >= 0:
                    break
            note += 12
            while True:
                note -= 12
                if note <= 95:
                    break
            note = ((note << 8) + bender + 8) >> 4
            note -= 12 * 16
            while True:
                note += 12 * 16
                if note >= 0:
                    break
            note += 12 * 16
            while True:
                note -= 12 * 16
                if note <= 96 * 16 - 1:
                    break
            phys_note = note >> 4
            freq = FREQ[((phys_note % 12) << 4) + (note & 0x0F)]
            octave = (phys_note // 12 - 1) & 0xFF
            if freq & 0x8000:
                octave = (octave + 1) & 0xFF
            if octave & 0x80:
                octave = (octave + 1) & 0xFF
                freq >>= 1
            b0 = ((freq >> 8) & 0x03) | ((octave << 2) & 0xFF) | 0x20
            r(0xA0 + p, freq & 0xFF)
            r(0xB0 + p, b0)
            self.phys_b0[p] = b0 & 0xFF

    # ---- controllers ----
    def control(self, ch: int, cc: int, val: int) -> None:
        c = self.channels[ch]
        flags = 0
        if cc == CC_PATCH_BANK:
            c.bank = val
        elif cc == CC_PROTECT_VOICE:
            c.protect = val
        elif cc == CC_MODULATION:
            c.modulation, flags = val, UPD_20
        elif cc == CC_VOLUME:
            c.volume, flags = val, UPD_40
        elif cc == CC_EXPRESSION:
            c.expression, flags = val, UPD_40
        elif cc == CC_PANNING:
            c.panning = val                                     # mono OPL2: no effect
        elif cc == CC_SUSTAIN:
            c.sustain = val
            if val < 64:
                self._release_sustain(ch)
        elif cc == CC_RESET_ALL:
            c.sustain = 0
            self._release_sustain(ch)
            c.modulation, c.expression, c.bender = 0, 127, PITCH_DEFAULT
            flags = UPD_20 | UPD_40 | UPD_A0
        elif cc == CC_ALL_NOTES_OFF:
            for v in self.virtual:
                if v.in_use and v.channel == ch:
                    self.note_off(ch, v.original_note)
        if flags:
            for i, v in enumerate(self.virtual):
                if v.in_use and v.channel == ch:
                    self._update(i, True, flags)

    def program(self, ch: int, patch: int) -> None:
        t = self.timbres.find(self.channels[ch].bank, patch)
        if t is not None:
            self.channels[ch].timbre = t
            self.channels[ch].program = patch

    def pitch_bend(self, ch: int, lo: int, hi: int) -> None:
        if (lo | hi) & 0x80:
            return
        self.channels[ch].bender = lo | (hi << 7)
        for i, v in enumerate(self.virtual):
            if v.in_use and v.channel == ch:
                self._update(i, True, UPD_A0)

    def set_volume(self, percent: int) -> None:
        self.master = max(0, min(127, percent * 127 // 100))
