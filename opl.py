# Eye of the Beholder clone in Python
# Copyright (C) 2026 The EOB Python clone authors
#
# A port of the YM3812 (OPL2) emulator ScummVM ships as
# audio/softsynth/opl/mame.cpp: Tatsuyuki Satoh's fmopl from MAME 0.37a,
# by way of AdPlug (LGPL), Copyright (C) the ScummVM Team and the
# original authors, licensed under the GNU General Public License
# version 3 or later.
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
opl.py - The AdLib card's sound chip (Yamaha YM3812, "OPL2"), in software.

Nine voices, each two "operators" (a sine-wave oscillator with its own
volume envelope); the first can modulate the second's phase (FM) or both
can simply be added. The chip is controlled by writing registers; write()
does that and render(n) produces n samples (16-bit signed, mono).

This follows ScummVM's MAME-based emulator step for step, with the same
integer tables, so the output matches it sample for sample. For speed in
Python, render() runs one voice at a time over the whole block (the voices
don't affect each other between register writes) with everything in
local variables.
"""

from __future__ import annotations

import math
import random

CLOCK = 3579545

# -- table sizes and fixed-point layout (high-quality settings) --
ENV_BITS = 16
EG_ENT = 4096
EG_OFF = (2 * EG_ENT) << ENV_BITS
EG_DED = EG_OFF
EG_DST = EG_ENT << ENV_BITS
EG_AED = EG_DST
EG_AST = 0
EG_STEP = 96.0 / EG_ENT
FREQ_BITS = 24
FREQ_RATE = 1 << (FREQ_BITS - 20)
TL_BITS = FREQ_BITS + 2
OPL_OUTSB = TL_BITS + 3 - 16
OPL_MAXOUT = 0x7FFF << OPL_OUTSB
OPL_MINOUT = -(0x8000 << OPL_OUTSB)
SIN_ENT_SHIFT = 11
SIN_ENT = 1 << SIN_ENT_SHIFT
SIN_SHIFT = 24 - SIN_ENT_SHIFT
SIN_MASK = SIN_ENT - 1
VIB_ENT = AMS_ENT = 512
VIB_SHIFT = AMS_SHIFT = 32 - 9
VIB_RATE_SHIFT = 8
VIB_RATE = 1 << VIB_RATE_SHIFT
TL_MAX = EG_ENT * 2
ARRATE = 141280
DRRATE = 1956000
ENV_OFF = EG_ENT - 1          # envelope output at or above this = silent
M32 = 0xFFFFFFFF

ENV_MOD_RR, ENV_MOD_DR, ENV_MOD_AR = 0, 1, 2

SLOT_ARRAY = (0, 2, 4, 1, 3, 5, -1, -1, 6, 8, 10, 7, 9, 11, -1, -1,
              12, 14, 16, 13, 15, 17, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1)

_KSL_SEED = (
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, .75, 1.125, 1.5, 1.875, 2.25, 2.625, 3,
    0, 0, 0, 0, 0, 1.125, 1.875, 2.625, 3, 3.75, 4.125, 4.5, 4.875, 5.25, 5.625, 6,
    0, 0, 0, 1.875, 3, 4.125, 4.875, 5.625, 6, 6.75, 7.125, 7.5, 7.875, 8.25, 8.625, 9,
    0, 0, 3, 4.875, 6, 7.125, 7.875, 8.625, 9, 9.75, 10.125, 10.5, 10.875, 11.25, 11.625, 12,
    0, 3, 6, 7.875, 9, 10.125, 10.875, 11.625, 12, 12.75, 13.125, 13.5, 13.875, 14.25, 14.625, 15,
    0, 6, 9, 10.875, 12, 13.125, 13.875, 14.625, 15, 15.75, 16.125, 16.5, 16.875, 17.25, 17.625, 18,
    0, 9, 12, 13.875, 15, 16.125, 16.875, 17.625, 18, 18.75, 19.125, 19.5, 19.875, 20.25, 20.625, 21)
KSL_TABLE = tuple(int(db / (EG_STEP / 2)) for db in _KSL_SEED)
SL_TABLE = tuple(int(db * ((3 / EG_STEP) * (1 << ENV_BITS))) + EG_DST
                 for db in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 31))
MUL_TABLE = (1, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 20, 24, 24, 30, 30)


def _build_tables():
    tl = [0] * (TL_MAX * 2)
    for t in range(EG_ENT - 1):
        v = int(((1 << TL_BITS) - 1) / math.pow(10.0, EG_STEP * t / 20))
        tl[t] = v
        tl[TL_MAX + t] = -v
    # Sine wave as offsets into the level table (+ = positive half).
    sin0 = [0] * SIN_ENT
    sin0[0] = sin0[SIN_ENT // 2] = EG_ENT - 1
    for s in range(1, SIN_ENT // 4 + 1):
        pom = math.sin(2 * math.pi * s / SIN_ENT)
        pom = 20 * math.log10(1 / pom)
        j = int(pom / EG_STEP)
        sin0[s] = sin0[SIN_ENT // 2 - s] = j
        sin0[SIN_ENT // 2 + s] = sin0[SIN_ENT - s] = TL_MAX + j
    waves = [sin0, [0] * SIN_ENT, [0] * SIN_ENT, [0] * SIN_ENT]
    for s in range(SIN_ENT):
        waves[1][s] = sin0[s] if s < SIN_ENT // 2 else EG_ENT
        waves[2][s] = sin0[s % (SIN_ENT // 2)]
        waves[3][s] = EG_ENT if (s // (SIN_ENT // 4)) & 1 else waves[2][s]
    env = [0] * (2 * EG_ENT + 1)
    for i in range(EG_ENT):
        env[i] = int(math.pow((EG_ENT - 1 - i) / EG_ENT, 8) * EG_ENT)
        env[(EG_DST >> ENV_BITS) + i] = i
    env[EG_OFF >> ENV_BITS] = EG_ENT - 1
    ams = [0] * (AMS_ENT * 2)
    vib = [0] * (VIB_ENT * 2)
    for i in range(AMS_ENT):
        pom = (1.0 + math.sin(2 * math.pi * i / AMS_ENT)) / 2
        ams[i] = int((1.0 / EG_STEP) * pom)
        ams[AMS_ENT + i] = int((4.8 / EG_STEP) * pom)
    for i in range(VIB_ENT):
        pom = VIB_RATE * 0.06 * math.sin(2 * math.pi * i / VIB_ENT)
        vib[i] = int(VIB_RATE + pom * 0.07)
        vib[VIB_ENT + i] = int(VIB_RATE + pom * 0.14)
    return tl, [tuple(w) for w in waves], env, ams, vib


TL_TABLE, WAVES, ENV_CURVE, AMS_TABLE, VIB_TABLE = _build_tables()


class Slot:
    __slots__ = ("TL", "TLL", "KSR", "AR", "DR", "SL", "RR", "ksl", "ksr", "mul", "Cnt", "Incr",
                 "eg_typ", "evm", "evc", "eve", "evs", "evsa", "evsd", "evsr", "ams", "vib", "wave")

    def __init__(self):
        self.TL = self.TLL = self.KSR = 0
        self.AR = self.DR = -1           # index into the rate table; -1 = rate 0
        self.RR = 0
        self.SL = 0
        self.ksl = self.ksr = self.mul = self.Cnt = self.Incr = 0
        self.eg_typ = self.evm = 0
        self.evc = EG_OFF
        self.eve = EG_OFF + 1
        self.evs = self.evsa = self.evsd = self.evsr = 0
        self.ams = self.vib = 0
        self.wave = 0

    def key_on(self):
        self.Cnt = 0
        self.evm = ENV_MOD_AR
        self.evs = self.evsa
        self.evc = EG_AST
        self.eve = EG_AED

    def key_off(self):
        if self.evm > ENV_MOD_RR:
            # (ScummVM's workaround for notes keyed off right after keying on)
            if self.evm == ENV_MOD_AR and self.evc == EG_AST:
                self.evc = EG_DED
            elif not (self.evc & EG_DST):
                self.evc = EG_DST
            self.eve = EG_DED
            self.evs = self.evsr
            self.evm = ENV_MOD_RR


class Voice:
    __slots__ = ("slots", "CON", "FB", "op1_out", "block_fnum", "kcode", "fc", "ksl_base", "keyon")

    def __init__(self):
        self.slots = (Slot(), Slot())
        self.CON = self.FB = 0
        self.op1_out = [0, 0]
        self.block_fnum = self.kcode = self.fc = self.ksl_base = self.keyon = 0


def _next_phase(evm, evc, eve, evs, SL, eg_typ, evsd, evsr):
    """The envelope reached the end of a phase: on to the next one."""
    if evm == ENV_MOD_AR:
        return ENV_MOD_DR, EG_DST, SL, evsd
    if evm == ENV_MOD_DR:
        if eg_typ:
            return evm, SL, EG_DED, 0
        return ENV_MOD_RR, SL, EG_DED, evsr
    return evm, EG_OFF, EG_OFF + 1, 0


class OPL:
    """One emulated YM3812 producing `rate` samples a second."""

    def __init__(self, rate: int = 22050, seed: int = 1):
        self.rate = rate
        self.rng = random.Random(seed)
        self.voices = [Voice() for _ in range(9)]
        freqbase = (CLOCK / rate) / 72 if rate else 0
        self.AR_TABLE = [0] * 76
        self.DR_TABLE = [0] * 76
        for i in range(4, 61):
            r = freqbase
            if i < 60:
                r *= 1.0 + (i & 3) * 0.25
            r *= 1 << ((i >> 2) - 1)
            r *= float(EG_ENT << ENV_BITS)
            self.AR_TABLE[i] = int(r / ARRATE)
            self.DR_TABLE[i] = int(r / DRRATE)
        for i in range(60, 76):
            self.AR_TABLE[i] = EG_AED - 1
            self.DR_TABLE[i] = self.DR_TABLE[60]
        self.FN_TABLE = [int(freqbase * fn * FREQ_RATE * (1 << 7) / 2) for fn in range(1024)]
        self.amsIncr = int(AMS_ENT * (1 << AMS_SHIFT) / rate * 3.7 * (CLOCK / 3600000)) if rate else 0
        self.vibIncr = int(VIB_ENT * (1 << VIB_SHIFT) / rate * 6.4 * (CLOCK / 3600000)) if rate else 0
        self.amsCnt = self.vibCnt = 0
        self.ams_base = self.vib_base = 0
        self.rhythm = 0
        self.wavesel = 0
        self.mode = 0
        self.reset()

    # -- registers ------------------------------------------------------------------
    def reset(self) -> None:
        self.mode = 0
        self.write(0x01, 0)
        self.write(0x02, 0)
        self.write(0x03, 0)
        self.write(0x04, 0)
        for r in range(0xFF, 0x1F, -1):
            self.write(r, 0)
        for v in self.voices:
            for s in v.slots:
                s.wave = 0
                s.evc = EG_OFF
                s.eve = EG_OFF + 1
                s.evs = 0

    def _calc_fc(self, v: Voice, s: Slot) -> None:
        s.Incr = (v.fc * s.mul) & M32
        ksr = v.kcode >> s.KSR
        if s.ksr != ksr:
            s.ksr = ksr
            s.evsa = self.AR_TABLE[s.AR + ksr] if s.AR >= 0 else 0
            s.evsd = self.DR_TABLE[s.DR + ksr] if s.DR >= 0 else 0
            s.evsr = self.DR_TABLE[s.RR + ksr]
        s.TLL = s.TL + (v.ksl_base >> s.ksl)

    def _slot(self, r):
        n = SLOT_ARRAY[r & 0x1F]
        if n < 0:
            return None, None
        v = self.voices[n >> 1]
        return v, v.slots[n & 1]

    def write(self, r: int, val: int) -> None:
        """OPLWriteReg."""
        top = r & 0xE0
        if top == 0x00:
            if (r & 0x1F) == 0x01:
                self.wavesel = val & 0x20
                if not self.wavesel:
                    for v in self.voices:
                        v.slots[0].wave = v.slots[1].wave = 0
            return                                   # (timers aren't needed here)
        if top == 0x20:
            v, s = self._slot(r)
            if s is None:
                return
            s.mul = MUL_TABLE[val & 0x0F]
            s.KSR = 0 if val & 0x10 else 2
            s.eg_typ = (val & 0x20) >> 5
            s.vib = val & 0x40
            s.ams = val & 0x80
            self._calc_fc(v, s)
            return
        if top == 0x40:
            v, s = self._slot(r)
            if s is None:
                return
            ksl = val >> 6
            s.ksl = 3 - ksl if ksl else 31
            s.TL = int((val & 0x3F) * (0.75 / EG_STEP))
            if not self.mode & 0x80:
                s.TLL = s.TL + (v.ksl_base >> s.ksl)
            return
        if top == 0x60:
            v, s = self._slot(r)
            if s is None:
                return
            ar, dr = val >> 4, val & 0x0F
            s.AR = ar << 2 if ar else -1
            s.evsa = self.AR_TABLE[s.AR + s.ksr] if s.AR >= 0 else 0
            if s.evm == ENV_MOD_AR:
                s.evs = s.evsa
            s.DR = dr << 2 if dr else -1
            s.evsd = self.DR_TABLE[s.DR + s.ksr] if s.DR >= 0 else 0
            if s.evm == ENV_MOD_DR:
                s.evs = s.evsd
            return
        if top == 0x80:
            v, s = self._slot(r)
            if s is None:
                return
            sl, rr = val >> 4, val & 0x0F
            s.SL = SL_TABLE[sl]
            if s.evm == ENV_MOD_DR:
                s.eve = s.SL
            s.RR = rr << 2
            s.evsr = self.DR_TABLE[s.RR + s.ksr]
            if s.evm == ENV_MOD_RR:
                s.evs = s.evsr
            return
        if top == 0xA0:
            if r == 0xBD:
                self._write_bd(val)
                return
            if (r & 0x0F) > 8:
                return
            v = self.voices[r & 0x0F]
            if not r & 0x10:
                block_fnum = (v.block_fnum & 0x1F00) | val
            else:
                keyon = (val >> 5) & 1
                block_fnum = ((val & 0x1F) << 8) | (v.block_fnum & 0xFF)
                if v.keyon != keyon:
                    v.keyon = keyon
                    if keyon:
                        v.op1_out[0] = v.op1_out[1] = 0
                        v.slots[0].key_on()
                        v.slots[1].key_on()
                    else:
                        v.slots[0].key_off()
                        v.slots[1].key_off()
            if v.block_fnum != block_fnum:
                block_rv = 7 - (block_fnum >> 10)
                fnum = block_fnum & 0x3FF
                v.block_fnum = block_fnum
                v.ksl_base = KSL_TABLE[block_fnum >> 6]
                v.fc = self.FN_TABLE[fnum] >> block_rv
                v.kcode = block_fnum >> 9
                if (self.mode & 0x40) and block_fnum & 0x100:
                    v.kcode |= 1
                self._calc_fc(v, v.slots[0])
                self._calc_fc(v, v.slots[1])
            return
        if top == 0xC0:
            if (r & 0x0F) > 8:
                return
            v = self.voices[r & 0x0F]
            fb = (val >> 1) & 7
            v.FB = 9 - fb if fb else 0
            v.CON = val & 1
            return
        if top == 0xE0:
            v, s = self._slot(r)
            if s is None:
                return
            if self.wavesel:
                s.wave = val & 3

    def _write_bd(self, val: int) -> None:
        rkey = self.rhythm ^ val
        self.ams_base = AMS_ENT if val & 0x80 else 0
        self.vib_base = VIB_ENT if val & 0x40 else 0
        self.rhythm = val & 0x3F
        if self.rhythm & 0x20:
            v6, v7, v8 = self.voices[6], self.voices[7], self.voices[8]
            if rkey & 0x10:
                if val & 0x10:
                    v6.op1_out[0] = v6.op1_out[1] = 0
                    v6.slots[0].key_on()
                    v6.slots[1].key_on()
                else:
                    v6.slots[0].key_off()
                    v6.slots[1].key_off()
            for bit, slot in ((0x08, v7.slots[1]), (0x04, v8.slots[0]), (0x02, v8.slots[1]),
                              (0x01, v7.slots[0])):
                if rkey & bit:
                    if val & bit:
                        slot.key_on()
                    else:
                        slot.key_off()

    # -- sound -------------------------------------------------------------------------
    def render(self, n: int) -> list[int]:
        """The next n samples."""
        if n <= 0:
            return []
        out = [0] * n
        # The low-frequency oscillators (tremolo and vibrato) for this block.
        ams_list = vib_list = None
        a_cnt, v_cnt = self.amsCnt, self.vibCnt
        if any(s.ams for v in self.voices for s in v.slots):
            ai, base = self.amsIncr, self.ams_base
            ams_list = [AMS_TABLE[base + ((((a_cnt + ai * (i + 1)) & M32) >> AMS_SHIFT))] for i in range(n)]
        if any(s.vib for v in self.voices for s in v.slots):
            vi, base = self.vibIncr, self.vib_base
            vib_list = [VIB_TABLE[base + ((((v_cnt + vi * (i + 1)) & M32) >> VIB_SHIFT))] for i in range(n)]
        self.amsCnt = (a_cnt + self.amsIncr * n) & M32
        self.vibCnt = (v_cnt + self.vibIncr * n) & M32

        rhythm = self.rhythm & 0x20
        last = 6 if rhythm else 9
        for v in self.voices[:last]:
            self._render_voice(v, out, n, ams_list, vib_list)
        if rhythm:
            self._render_rhythm(out, n, ams_list, vib_list)
        lo, hi, sh = OPL_MINOUT, OPL_MAXOUT, OPL_OUTSB
        return [(lo if x < lo else hi if x > hi else x) >> sh for x in out]

    @staticmethod
    def _silent(s: Slot) -> bool:
        return s.evc >= EG_OFF and s.evs == 0

    def _render_voice(self, v: Voice, out, n, ams_list, vib_list) -> None:
        s1, s2 = v.slots
        if self._silent(s1) and self._silent(s2):
            v.op1_out[0] = v.op1_out[1] = 0
            return
        tl, env_curve, nxt = TL_TABLE, ENV_CURVE, _next_phase
        # slot 1
        evm1, evc1, eve1, evs1 = s1.evm, s1.evc, s1.eve, s1.evs
        tll1, cnt1, inc1 = s1.TLL, s1.Cnt, s1.Incr
        am1 = ams_list if s1.ams else None
        vb1 = vib_list if s1.vib else None
        w1 = WAVES[s1.wave]
        sl1, typ1, evsd1, evsr1 = s1.SL, s1.eg_typ, s1.evsd, s1.evsr
        # slot 2
        evm2, evc2, eve2, evs2 = s2.evm, s2.evc, s2.eve, s2.evs
        tll2, cnt2, inc2 = s2.TLL, s2.Cnt, s2.Incr
        am2 = ams_list if s2.ams else None
        vb2 = vib_list if s2.vib else None
        w2 = WAVES[s2.wave]
        sl2, typ2, evsd2, evsr2 = s2.SL, s2.eg_typ, s2.evsd, s2.evsr
        fb_shift = v.FB
        con = v.CON
        o0, o1 = v.op1_out
        for i in range(n):
            # -- slot 1 (modulator, or a second carrier when con = 1) --
            evc1 += evs1
            if evc1 >= eve1:
                evm1, evc1, eve1, evs1 = nxt(evm1, evc1, eve1, evs1, sl1, typ1, evsd1, evsr1)
            env = tll1 + env_curve[evc1 >> 16]
            if am1 is not None:
                env += am1[i]
            if env < 4095:
                if vb1 is not None:
                    cnt1 = (cnt1 + (((inc1 * vb1[i]) & 0xFFFFFFFF) >> 8)) & 0xFFFFFFFF
                else:
                    cnt1 = (cnt1 + inc1) & 0xFFFFFFFF
                if fb_shift:
                    f = (o0 + o1) >> fb_shift
                    o1 = o0
                    o0 = tl[w1[((cnt1 + f) >> 13) & 2047] + env]
                    m = o0
                else:
                    m = tl[w1[(cnt1 >> 13) & 2047] + env]
            else:
                o1 = o0
                o0 = 0
                m = 0
            if con:
                out[i] += m
                m = 0
            # -- slot 2 (carrier) --
            evc2 += evs2
            if evc2 >= eve2:
                evm2, evc2, eve2, evs2 = nxt(evm2, evc2, eve2, evs2, sl2, typ2, evsd2, evsr2)
            env = tll2 + env_curve[evc2 >> 16]
            if am2 is not None:
                env += am2[i]
            if env < 4095:
                if vb2 is not None:
                    cnt2 = (cnt2 + (((inc2 * vb2[i]) & 0xFFFFFFFF) >> 8)) & 0xFFFFFFFF
                else:
                    cnt2 = (cnt2 + inc2) & 0xFFFFFFFF
                out[i] += tl[w2[((cnt2 + m) >> 13) & 2047] + env]
        s1.evm, s1.evc, s1.eve, s1.evs, s1.Cnt = evm1, evc1, eve1, evs1, cnt1
        s2.evm, s2.evc, s2.eve, s2.evs, s2.Cnt = evm2, evc2, eve2, evs2, cnt2
        v.op1_out[0], v.op1_out[1] = o0, o1

    # The rhythm section (bass drum, snare, tom, cymbal, hi-hat) is rarely
    # used; it is done sample by sample, as in OPL_CALC_RH.
    def _env(self, s: Slot, am) -> int:
        s.evc += s.evs
        if s.evc >= s.eve:
            s.evm, s.evc, s.eve, s.evs = _next_phase(s.evm, s.evc, s.eve, s.evs, s.SL, s.eg_typ,
                                                     s.evsd, s.evsr)
        return s.TLL + ENV_CURVE[s.evc >> 16] + (am if s.ams else 0)

    @staticmethod
    def _op(s: Slot, env: int, con: int) -> int:
        return TL_TABLE[WAVES[s.wave][((s.Cnt + con) >> SIN_SHIFT) & SIN_MASK] + env]

    def _render_rhythm(self, out, n, ams_list, vib_list) -> None:
        v6, v7, v8 = self.voices[6], self.voices[7], self.voices[8]
        s71, s72 = v7.slots
        s81, s82 = v8.slots
        for i in range(n):
            am = ams_list[i] if ams_list else 0
            vib = vib_list[i] if vib_list else VIB_RATE
            noise = self.rng.getrandbits(1) * (EG_ENT >> 4)
            # bass drum: an ordinary FM voice, louder
            s = v6.slots[0]
            env = self._env(s, am)
            fb2 = 0
            if env < ENV_OFF:
                s.Cnt = (s.Cnt + ((((s.Incr * vib) & M32) >> VIB_RATE_SHIFT) if s.vib else s.Incr)) & M32
                if v6.FB:
                    f = (v6.op1_out[0] + v6.op1_out[1]) >> v6.FB
                    v6.op1_out[1] = v6.op1_out[0]
                    fb2 = v6.op1_out[0] = self._op(s, env, f)
                else:
                    fb2 = self._op(s, env, 0)
            else:
                v6.op1_out[1] = v6.op1_out[0]
                v6.op1_out[0] = 0
            s = v6.slots[1]
            env = self._env(s, am)
            if env < ENV_OFF:
                s.Cnt = (s.Cnt + ((((s.Incr * vib) & M32) >> VIB_RATE_SHIFT) if s.vib else s.Incr)) & M32
                out[i] += self._op(s, env, fb2) * 2
            env_sd = self._env(s72, am) + noise
            env_tam = self._env(s81, am)
            env_top = self._env(s82, am)
            env_hh = self._env(s71, am) + noise
            s71.Cnt = (s71.Cnt + ((((s71.Incr * vib) & M32) >> (VIB_RATE_SHIFT - 1)) if s71.vib else 2 * s71.Incr)) & M32
            s72.Cnt = (s72.Cnt + ((((v7.fc * vib) & M32) >> (VIB_RATE_SHIFT - 3)) if s72.vib else (v7.fc * 8) & M32)) & M32
            s81.Cnt = (s81.Cnt + ((((s81.Incr * vib) & M32) >> VIB_RATE_SHIFT) if s81.vib else s81.Incr)) & M32
            s82.Cnt = (s82.Cnt + ((((v8.fc * 3 * vib) & M32) >> (VIB_RATE_SHIFT - 4)) if s82.vib else (v8.fc * 48) & M32)) & M32
            tone8 = self._op(s82, noise, 0)
            if env_sd < ENV_OFF:
                out[i] += self._op(s71, env_sd, 0) * 8
            if env_tam < ENV_OFF:
                out[i] += self._op(s81, env_tam, 0) * 2
            if env_top < ENV_OFF:
                out[i] += self._op(s72, env_top, tone8) * 2
            if env_hh < ENV_OFF:
                out[i] += self._op(s72, env_hh, tone8) * 2
