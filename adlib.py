# Eye of the Beholder clone in Python
# Copyright (C) 2026 The EOB Python clone authors
#
# Portions of this file are based on ScummVM's kyra engine
# (https://www.scummvm.org), Copyright (C) the ScummVM Team, licensed
# under the GNU General Public License version 3 or later. The AdLib
# driver itself (engines/kyra/sound/drivers/adlib.cpp) is also available
# under the GNU Lesser General Public License 2.1 or later.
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
adlib.py - Westwood's AdLib sound driver, as used by Eye of the Beholder.

The game's music and sound effects are not recordings: they are small
programs (SOUND.DAT for the intro music, ADLIB.DAT for everything else)
that a driver runs 72 times a second, writing to the registers of the
AdLib card's OPL2 chip. This is a port of ScummVM's AdLibDriver (driver
version 1, as EOB1 uses), with the same safety checks. The register
writes go to an opl.OPL chip, which turns them into sound.

A sound data file starts with 120 bytes mapping track numbers to program
numbers; then come the programs: a table of 16-bit offsets (150 programs,
then the instruments) followed by the bytecode.

Each of the ten driver channels (nine OPL voices plus a control channel)
runs one program. An opcode byte below 0x80 is a note (followed by its
duration); 0x80 and up call one of the functions in OPCODES.
"""

from __future__ import annotations

CALLBACKS_PER_SECOND = 72
NUM_PROGRAMS = 150            # driver version 1 (AdLibDriver.num_programs: by version)

REG_OFFSET = (0x00, 0x01, 0x02, 0x08, 0x09, 0x0A, 0x10, 0x11, 0x12)
FREQ_TABLE = (0x0134, 0x0147, 0x015A, 0x016F, 0x0184, 0x019C, 0x01B4, 0x01CE, 0x01E9,
              0x0207, 0x0225, 0x0246)

_TABLE2_1 = tuple(0x50 - (i >> 1) for i in range(130))
_TABLE2_2 = tuple(range(0x60)) + tuple(range(0x60, 0x80))
_TABLE2_2 = _TABLE2_2[:0x5F] + (0x6F,) + _TABLE2_2[0x60:]      # (sic: 0x6F at 0x5F)
_TABLE2_3 = tuple(0x40 - i // 3 for i in range(130))
_TABLE2 = (_TABLE2_1, _TABLE2_2, _TABLE2_1, _TABLE2_2, _TABLE2_3, _TABLE2_2)

PITCH_BEND_TABLES = (
    (0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F, 0x10,
     0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x19, 0x1A, 0x1B, 0x1C, 0x1D, 0x1E, 0x1F, 0x20, 0x21),
    (0x00, 0x01, 0x02, 0x03, 0x04, 0x06, 0x07, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F, 0x10, 0x11,
     0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x18, 0x1A, 0x1B, 0x1C, 0x1D, 0x1E, 0x1F, 0x20, 0x22, 0x24),
    (0x00, 0x01, 0x02, 0x03, 0x04, 0x06, 0x08, 0x09, 0x0A, 0x0C, 0x0D, 0x0E, 0x0F, 0x11, 0x12, 0x13,
     0x14, 0x15, 0x16, 0x17, 0x19, 0x1A, 0x1C, 0x1D, 0x1E, 0x1F, 0x20, 0x21, 0x22, 0x24, 0x25, 0x26),
    (0x00, 0x01, 0x02, 0x03, 0x04, 0x06, 0x08, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F, 0x11, 0x12, 0x13,
     0x14, 0x15, 0x16, 0x17, 0x18, 0x1A, 0x1C, 0x1D, 0x1E, 0x1F, 0x20, 0x21, 0x23, 0x25, 0x27, 0x28),
    (0x00, 0x01, 0x02, 0x03, 0x04, 0x06, 0x08, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F, 0x11, 0x13, 0x15,
     0x16, 0x17, 0x18, 0x19, 0x1B, 0x1D, 0x1F, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x28, 0x2A),
    (0x00, 0x01, 0x02, 0x03, 0x05, 0x07, 0x09, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F, 0x10, 0x11, 0x13, 0x15,
     0x16, 0x17, 0x18, 0x19, 0x1B, 0x1D, 0x1F, 0x20, 0x21, 0x22, 0x23, 0x25, 0x27, 0x29, 0x2B, 0x2D),
    (0x00, 0x01, 0x02, 0x03, 0x05, 0x07, 0x09, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F, 0x10, 0x11, 0x13, 0x15,
     0x16, 0x17, 0x18, 0x1A, 0x1C, 0x1E, 0x21, 0x24, 0x25, 0x26, 0x27, 0x29, 0x2B, 0x2D, 0x2F, 0x30),
    (0x00, 0x01, 0x02, 0x04, 0x06, 0x08, 0x0A, 0x0C, 0x0D, 0x0E, 0x0F, 0x10, 0x11, 0x13, 0x15, 0x18,
     0x19, 0x1A, 0x1C, 0x1D, 0x1F, 0x21, 0x23, 0x25, 0x26, 0x27, 0x29, 0x2B, 0x2D, 0x2F, 0x30, 0x32),
    (0x00, 0x01, 0x02, 0x04, 0x06, 0x08, 0x0A, 0x0D, 0x0E, 0x0F, 0x10, 0x11, 0x12, 0x14, 0x17, 0x1A,
     0x19, 0x1A, 0x1C, 0x1E, 0x20, 0x22, 0x25, 0x28, 0x29, 0x2A, 0x2B, 0x2D, 0x2F, 0x31, 0x33, 0x35),
    (0x00, 0x01, 0x03, 0x05, 0x07, 0x09, 0x0B, 0x0E, 0x0F, 0x10, 0x12, 0x14, 0x16, 0x18, 0x1A, 0x1B,
     0x1C, 0x1D, 0x1E, 0x20, 0x22, 0x24, 0x26, 0x29, 0x2A, 0x2C, 0x2E, 0x30, 0x32, 0x34, 0x36, 0x39),
    (0x00, 0x01, 0x03, 0x05, 0x07, 0x09, 0x0B, 0x0E, 0x0F, 0x10, 0x12, 0x14, 0x16, 0x19, 0x1B, 0x1E,
     0x1F, 0x21, 0x23, 0x25, 0x27, 0x29, 0x2B, 0x2D, 0x2E, 0x2F, 0x31, 0x32, 0x34, 0x36, 0x39, 0x3C),
    (0x00, 0x01, 0x03, 0x05, 0x07, 0x0A, 0x0C, 0x0F, 0x10, 0x11, 0x13, 0x15, 0x17, 0x19, 0x1B, 0x1E,
     0x1F, 0x20, 0x22, 0x24, 0x26, 0x28, 0x2B, 0x2E, 0x2F, 0x30, 0x32, 0x34, 0x36, 0x39, 0x3C, 0x3F),
    (0x00, 0x02, 0x04, 0x06, 0x08, 0x0B, 0x0D, 0x10, 0x11, 0x12, 0x14, 0x16, 0x18, 0x1B, 0x1E, 0x21,
     0x22, 0x23, 0x25, 0x27, 0x29, 0x2C, 0x2F, 0x32, 0x33, 0x34, 0x36, 0x38, 0x3B, 0x34, 0x41, 0x44),
    (0x00, 0x02, 0x04, 0x06, 0x08, 0x0B, 0x0D, 0x11, 0x12, 0x13, 0x15, 0x17, 0x1A, 0x1D, 0x20, 0x23,
     0x24, 0x25, 0x27, 0x29, 0x2C, 0x2F, 0x32, 0x35, 0x36, 0x37, 0x39, 0x3B, 0x3E, 0x41, 0x44, 0x47),
)


def _s8(v: int) -> int:
    v &= 0xFF
    return v - 0x100 if v & 0x80 else v


def _s16(v: int) -> int:
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def _clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def _advance(timer: int, tempo: int) -> tuple[int, bool]:
    """Add tempo to an 8-bit timer; True when it wraps (time to act)."""
    t = timer + tempo
    return t & 0xFF, t > 0xFF


class Channel:
    __slots__ = ("lock", "opExtraLevel2", "dataptr", "duration", "repeatCounter", "baseOctave",
                 "priority", "dataptrStack", "baseNote", "slideTempo", "slideTimer", "slideStep",
                 "vibratoStep", "vibratoStepRange", "vibratoStepsCountdown", "vibratoNumSteps",
                 "vibratoDelay", "vibratoTempo", "vibratoTimer", "vibratoDelayCountdown",
                 "opExtraLevel1", "spacing2", "baseFreq", "tempo", "timer", "regAx", "regBx",
                 "primaryEffect", "secondaryEffect", "fractionalSpacing", "opLevel1", "opLevel2",
                 "opExtraLevel3", "twoChan", "unk39", "unk40", "spacing1", "durationRandomness",
                 "secondaryEffectTempo", "secondaryEffectTimer", "secondaryEffectSize",
                 "secondaryEffectPos", "secondaryEffectRegbase", "secondaryEffectData", "tempoReset",
                 "rawNote", "pitchBend", "volumeModifier")

    def __init__(self):
        self.opExtraLevel2 = 0
        self.clear()

    def clear(self):
        """initChannel's memset: everything zero except opExtraLevel2."""
        keep = self.opExtraLevel2
        for name in self.__slots__:
            setattr(self, name, 0)
        self.dataptr = None
        self.dataptrStack = []
        self.primaryEffect = None
        self.secondaryEffect = None
        self.lock = False
        self.opExtraLevel2 = keep
        self.tempo = 0xFF
        self.spacing1 = 1


class AdLibDriver:
    """The sound driver. `opl` receives write(reg, value) calls; call
    callback() 72 times a second."""

    def __init__(self, opl, data: bytes, version: int = 1):
        self.opl = opl
        # (trilogy build) the driver's version (SoundPC_v1: EOB1 1, EOB2 2): the
        # number of programs before the instruments, and how jumps count
        self.version = version
        self.num_programs = 150 if version == 1 else (500 if version == 4 else 250)
        self.track_entries = bytes(data[:120])
        self.data = bytearray(data[120:])
        self.size = len(self.data)
        self.channels = [Channel() for _ in range(10)]
        self.curChannel = 0
        self.curRegOffset = 0
        self.soundTrigger = 0
        self.rnd = 0x1234
        self.tempo = 0
        self.programStartTimeout = 0
        self.callbackTimer = 0xFF
        self.beatDivider = self.beatDivCnt = self.beatCounter = self.beatWaiting = 0
        self.opLevelBD = self.opLevelHH = self.opLevelSD = self.opLevelTT = self.opLevelCY = 0
        self.opExtraLevel1HH = self.opExtraLevel2HH = self.opExtraLevel1CY = self.opExtraLevel2CY = 0
        self.opExtraLevel2TT = self.opExtraLevel1TT = self.opExtraLevel1SD = self.opExtraLevel2SD = 0
        self.opExtraLevel1BD = self.opExtraLevel2BD = 0
        self.tablePtr1 = self.tablePtr2 = None
        self.syncJumpMask = 0
        # The original driver has no volume control; 255 gives exactly its levels.
        self.musicVolume = 255
        self.sfxVolume = 255
        self.sfxPointer = None
        self.sfxPriority = self.sfxVelocity = 0
        self.programQueue = [(None, 0, 0)] * 16      # (data offset, track id, volume)
        self.programQueueStart = self.programQueueEnd = 0
        self.retrySounds = False
        self.vibratoAndAMDepthBits = 0
        self.rhythmSectionBits = 0
        self.reset_adlib_state()
        self.set_volume(255)

    def set_volume(self, volume: int) -> None:
        """setMusicVolume (EOB1 uses one volume for music and effects)."""
        self.musicVolume = self.sfxVolume = volume
        for n in range(9):
            ch = self.channels[n]
            ch.volumeModifier = volume
            self.write(0x40 + REG_OFFSET[n], self.op_level1(ch))
            self.write(0x43 + REG_OFFSET[n], self.op_level2(ch))

    # -- the game's side (SoundPC_v1) ------------------------------------------------
    def play_track(self, track: int, volume: int = 0xFF) -> bool:
        """Start a track by number (SoundPC_v1::play)."""
        sound_id = self.track_entries[track] if 0 <= track < 120 else 0xFF
        if sound_id == 0xFF:
            return False
        self.start_sound(sound_id, volume)
        return True

    def busy(self) -> bool:
        return any(c.dataptr is not None for c in self.channels)

    # -- helpers -----------------------------------------------------------------------
    def write(self, reg: int, val: int) -> None:
        self.opl.write(reg & 0xFF, val & 0xFF)

    def check(self, ptr, n):
        """checkDataOffset: ptr + n if that stays inside the data, else None."""
        if ptr is not None and -ptr <= n <= self.size - ptr:
            return ptr + n
        return None

    def get_program(self, prog_id: int):
        if prog_id < 0 or prog_id >= self.size // 2:
            return None
        off = self.data[2 * prog_id] | (self.data[2 * prog_id + 1] << 8)
        if off == 0 or off >= self.size:
            return None
        return off

    def get_instrument(self, instrument_id: int):
        return self.get_program(self.num_programs + instrument_id)

    def _u16le(self, p):
        return self.data[p] | (self.data[p + 1] << 8)

    # -- starting sounds --------------------------------------------------------------------
    def start_sound(self, track: int, volume: int) -> None:
        ptr = self.get_program(track)
        if ptr is None:
            return
        self.programQueue[self.programQueueEnd] = (ptr, track, volume)
        self.programQueueEnd = (self.programQueueEnd + 1) & 15

    def stop_all_channels(self) -> None:
        for n in range(10):
            self.curChannel = n
            ch = self.channels[n]
            ch.priority = 0
            ch.dataptr = None
            if n != 9:
                self.note_off(ch)
        self.retrySounds = False
        self.programQueueStart = self.programQueueEnd = 0
        self.programQueue[0] = (None, 0, 0)
        self.programStartTimeout = 0

    def callback(self) -> None:
        if self.programStartTimeout:
            self.programStartTimeout -= 1
        else:
            self.setup_programs()
        self.execute_programs()
        self.callbackTimer, wrapped = _advance(self.callbackTimer, self.tempo)
        if wrapped:
            self.beatDivCnt = (self.beatDivCnt - 1) & 0xFF
            if not self.beatDivCnt:
                self.beatDivCnt = self.beatDivider
                self.beatCounter = (self.beatCounter + 1) & 0xFF

    def setup_programs(self) -> None:
        ptr, track, volume = self.programQueue[self.programQueueStart]
        if self.programQueueStart == self.programQueueEnd and ptr is None:
            return
        retry = None
        if track == 0:
            self.retrySounds = True
        elif self.retrySounds:
            retry = (ptr, track, volume)
        self.programQueue[self.programQueueStart] = (None, 0, 0)
        self.programQueueStart = (self.programQueueStart + 1) & 15

        if self.check(ptr, 2) is None:
            return
        chan = self.data[ptr]
        if chan > 9 or (chan < 9 and self.check(ptr, 4) is None):
            return
        channel = self.channels[chan]
        self.adjust_sfx_data(ptr, volume)
        ptr += 1
        priority = self.data[ptr]
        ptr += 1
        if priority >= channel.priority:
            channel.clear()
            channel.priority = priority
            channel.dataptr = ptr
            channel.tempo = 0xFF
            channel.timer = 0xFF
            channel.duration = 1
            channel.volumeModifier = self.musicVolume if chan <= 5 else self.sfxVolume
            self.init_adlib_channel(chan)
            self.programStartTimeout = 2
            retry = None
        if retry is not None:
            self.start_sound(retry[1], retry[2])

    def adjust_sfx_data(self, ptr: int, volume: int) -> None:
        d = self.data
        if self.sfxPointer is not None:
            d[self.sfxPointer + 1] = self.sfxPriority
            d[self.sfxPointer + 3] = self.sfxVelocity
            self.sfxPointer = None
        if d[ptr] == 9:
            return
        self.sfxPointer = ptr
        self.sfxPriority = d[ptr + 1]
        self.sfxVelocity = d[ptr + 3]
        if volume != 0xFF:
            new_val = ((self.sfxVelocity << 2) ^ 0xFF) * volume
            d[ptr + 3] = ((new_val >> 10) ^ 0x3F) & 0xFF
            d[ptr + 1] = (new_val >> 11) & 0xFF

    # -- running the programs ---------------------------------------------------------------
    def execute_programs(self) -> None:
        chans = self.channels
        if self.syncJumpMask:
            n = 9
            while n >= 0:
                if (self.syncJumpMask & (1 << n)) and chans[n].dataptr is not None and not chans[n].lock:
                    break
                n -= 1
            if n < 0:
                for k in range(9, -1, -1):
                    if self.syncJumpMask & (1 << k):
                        chans[k].lock = False

        for n in range(9, -1, -1):
            self.curChannel = n
            ch = chans[n]
            if ch.dataptr is None:
                continue
            if ch.lock and (self.syncJumpMask & (1 << n)):
                continue
            self.curRegOffset = 0 if n == 9 else REG_OFFSET[n]
            if ch.tempoReset:
                ch.tempo = self.tempo

            result = 1
            ch.timer, wrapped = _advance(ch.timer, ch.tempo)
            if wrapped:
                ch.duration = (ch.duration - 1) & 0xFF
                if ch.duration:
                    if ch.duration == ch.spacing2:
                        self.note_off(ch)
                    if ch.duration == ch.spacing1 and n != 9:
                        self.note_off(ch)
                else:
                    result = 0

            d = self.data
            while result == 0 and ch.dataptr is not None:
                opcode = 0xFF
                if self.check(ch.dataptr, 1) is not None:
                    opcode = d[ch.dataptr]
                    ch.dataptr += 1
                if opcode & 0x80:
                    opcode = _clip(opcode & 0x7F, 0, len(OPCODES) - 1)
                    func, nvalues = OPCODES[opcode]
                    if self.check(ch.dataptr, nvalues) is None:
                        result = self.op_stop_channel(ch, ch.dataptr)
                        break
                    values = ch.dataptr
                    ch.dataptr += nvalues
                    result = func(self, ch, values)
                else:
                    if self.check(ch.dataptr, 1) is None:
                        result = self.op_stop_channel(ch, ch.dataptr)
                        break
                    duration = d[ch.dataptr]
                    ch.dataptr += 1
                    self.setup_note(opcode, ch)
                    self.note_on(ch)
                    self.setup_duration(duration, ch)
                    result = 1 if duration != 0 else 0

            if result == 1:
                if ch.primaryEffect is not None:
                    ch.primaryEffect(self, ch)
                if ch.secondaryEffect is not None:
                    ch.secondaryEffect(self, ch)

    # -- the OPL side ------------------------------------------------------------------------
    def reset_adlib_state(self) -> None:
        self.rnd = 0x1234
        self.write(0x01, 0x20)
        self.write(0x08, 0x00)
        self.write(0xBD, 0x00)
        self.channels[9].clear()
        for n in range(8, -1, -1):
            self.write(0x40 + REG_OFFSET[n], 0x3F)
            self.write(0x43 + REG_OFFSET[n], 0x3F)
            self.channels[n].clear()

    def note_off(self, ch: Channel) -> None:
        if self.curChannel >= 9:
            return
        if self.rhythmSectionBits and self.curChannel >= 6:
            return
        ch.regBx &= 0xDF
        self.write(0xB0 + self.curChannel, ch.regBx)

    def init_adlib_channel(self, chan: int) -> None:
        if chan >= 9:
            return
        if self.rhythmSectionBits and chan >= 6:
            return
        off = REG_OFFSET[chan]
        self.write(0x60 + off, 0xFF)
        self.write(0x63 + off, 0xFF)
        self.write(0x80 + off, 0xFF)
        self.write(0x83 + off, 0xFF)
        self.write(0xB0 + chan, 0x00)
        self.write(0xB0 + chan, 0x20)

    def random(self) -> int:
        self.rnd = (self.rnd + 0x9248) & 0xFFFF
        low = self.rnd & 7
        self.rnd = ((self.rnd >> 3) | (low << 13)) & 0xFFFF
        return self.rnd

    def setup_duration(self, duration: int, ch: Channel) -> None:
        if ch.durationRandomness:
            ch.duration = (duration + (self.random() & ch.durationRandomness)) & 0xFF
            return
        if ch.fractionalSpacing:
            ch.spacing2 = ((duration >> 3) * ch.fractionalSpacing) & 0xFF
        ch.duration = duration

    def setup_note(self, raw_note: int, ch: Channel, flag: bool = False) -> None:
        if self.curChannel >= 9:
            return
        ch.rawNote = raw_note
        note = _s8((raw_note & 0x0F) + ch.baseNote)
        octave = ((raw_note + ch.baseOctave) >> 4) & 0x0F
        if note >= 12:
            octave += note // 12
            note %= 12
        elif note < 0:
            octaves = -(note + 1) // 12 + 1
            octave -= octaves
            note += 12 * octaves
        freq = (FREQ_TABLE[note] + ch.baseFreq) & 0xFFFF
        if ch.pitchBend or flag:
            idx = _clip(raw_note & 0x0F, 0, 11)
            if ch.pitchBend >= 0:
                freq += PITCH_BEND_TABLES[idx + 2][_clip(ch.pitchBend, 0, 31)]
            else:
                freq -= PITCH_BEND_TABLES[idx][_clip(-ch.pitchBend, 0, 31)]
            freq &= 0xFFFF
        ch.regAx = freq & 0xFF
        ch.regBx = ((ch.regBx & 0x20) | ((octave << 2) & 0xFF) | ((freq >> 8) & 0x03)) & 0xFF
        self.write(0xA0 + self.curChannel, ch.regAx)
        self.write(0xB0 + self.curChannel, ch.regBx)

    def setup_instrument(self, reg_offset: int, p: int, ch: Channel) -> None:
        if self.curChannel >= 9:
            return
        if self.check(p, 11) is None:
            return
        d = self.data
        self.write(0x20 + reg_offset, d[p])
        self.write(0x23 + reg_offset, d[p + 1])
        temp = d[p + 2]
        self.write(0xC0 + self.curChannel, temp)
        ch.twoChan = temp & 1
        self.write(0xE0 + reg_offset, d[p + 3])
        self.write(0xE3 + reg_offset, d[p + 4])
        ch.opLevel1 = d[p + 5]
        ch.opLevel2 = d[p + 6]
        self.write(0x40 + reg_offset, self.op_level1(ch))
        self.write(0x43 + reg_offset, self.op_level2(ch))
        self.write(0x60 + reg_offset, d[p + 7])
        self.write(0x63 + reg_offset, d[p + 8])
        self.write(0x80 + reg_offset, d[p + 9])
        self.write(0x83 + reg_offset, d[p + 10])

    def note_on(self, ch: Channel) -> None:
        if self.curChannel >= 9:
            return
        ch.regBx |= 0x20
        self.write(0xB0 + self.curChannel, ch.regBx)
        shift = 9 - _clip(_s8(ch.vibratoStepRange), 0, 9)
        freq = ((ch.regBx << 8) | ch.regAx) & 0x3FF
        ch.vibratoStep = (freq >> shift) & 0xFF
        ch.vibratoDelayCountdown = ch.vibratoDelay

    def adjust_volume(self, ch: Channel) -> None:
        if self.curChannel >= 9:
            return
        self.write(0x43 + REG_OFFSET[self.curChannel], self.op_level2(ch))
        if ch.twoChan:
            self.write(0x40 + REG_OFFSET[self.curChannel], self.op_level1(ch))

    @staticmethod
    def _level3(ch: Channel) -> int:
        level3 = ((ch.opExtraLevel3 ^ 0x3F) * ch.volumeModifier) & 0xFFFF
        if level3:
            level3 = ((level3 + 0x3F) & 0xFFFF) >> 8
        return level3 ^ 0x3F

    def op_level1(self, ch: Channel) -> int:
        value = ch.opLevel1 & 0x3F
        if ch.twoChan:
            value = (value + ch.opExtraLevel1 + ch.opExtraLevel2 + self._level3(ch)) & 0xFF
        value = min(value, 0x3F)
        if not ch.volumeModifier:
            value = 0x3F
        return value | (ch.opLevel1 & 0xC0)

    def op_level2(self, ch: Channel) -> int:
        value = ch.opLevel2 & 0x3F
        value = (value + ch.opExtraLevel1 + ch.opExtraLevel2 + self._level3(ch)) & 0xFF
        value = min(value, 0x3F)
        if not ch.volumeModifier:
            value = 0x3F
        return value | (ch.opLevel2 & 0xC0)

    # -- effects ---------------------------------------------------------------------------------
    def effect_slide(self, ch: Channel) -> None:
        if self.curChannel >= 9:
            return
        ch.slideTimer, go = _advance(ch.slideTimer, ch.slideTempo)
        if not go:
            return
        freq = ((ch.regBx & 0x03) << 8) | ch.regAx
        octave = ch.regBx & 0x1C
        note_on = ch.regBx & 0x20
        freq = _s16(freq + _clip(ch.slideStep, -0x3FF, 0x3FF))
        if ch.slideStep >= 0 and freq >= 734:
            freq >>= 1
            if not freq & 0x3FF:
                freq += 1
            octave = (octave + 4) & 0xFF
        elif ch.slideStep < 0 and freq < 388:
            if freq < 0:
                freq = 0
            freq = _s16(freq << 1)
            if not freq & 0x3FF:
                freq -= 1
            octave = (octave - 4) & 0xFF
        ch.regAx = freq & 0xFF
        ch.regBx = note_on | (octave & 0x1C) | ((freq >> 8) & 0x03)
        self.write(0xA0 + self.curChannel, ch.regAx)
        self.write(0xB0 + self.curChannel, ch.regBx)

    def effect_vibrato(self, ch: Channel) -> None:
        if self.curChannel >= 9:
            return
        if ch.vibratoDelayCountdown:
            ch.vibratoDelayCountdown -= 1
            return
        ch.vibratoTimer, go = _advance(ch.vibratoTimer, ch.vibratoTempo)
        if go:
            ch.vibratoStepsCountdown = (ch.vibratoStepsCountdown - 1) & 0xFF
            if not ch.vibratoStepsCountdown:
                ch.vibratoStep = _s16(-ch.vibratoStep)
                ch.vibratoStepsCountdown = ch.vibratoNumSteps
            freq = ((ch.regBx << 8) | ch.regAx) & 0x3FF
            freq = (freq + ch.vibratoStep) & 0xFFFF
            ch.regAx = freq & 0xFF
            ch.regBx = ((ch.regBx & 0xFC) | (freq >> 8)) & 0xFF
            self.write(0xA0 + self.curChannel, ch.regAx)
            self.write(0xB0 + self.curChannel, ch.regBx)

    def effect_secondary1(self, ch: Channel) -> None:
        if self.curChannel >= 9:
            return
        ch.secondaryEffectTimer, go = _advance(ch.secondaryEffectTimer, ch.secondaryEffectTempo)
        if go:
            ch.secondaryEffectPos = _s8(ch.secondaryEffectPos - 1)
            if ch.secondaryEffectPos < 0:
                ch.secondaryEffectPos = ch.secondaryEffectSize
            self.write(ch.secondaryEffectRegbase + self.curRegOffset,
                       self.data[ch.secondaryEffectData + ch.secondaryEffectPos])

    # -- opcodes (each gets the channel and the offset of its parameters) ----------------------------
    def op_set_repeat(self, ch, v):
        ch.repeatCounter = self.data[v]
        return 0

    def op_check_repeat(self, ch, v):
        ch.repeatCounter = (ch.repeatCounter - 1) & 0xFF
        if ch.repeatCounter:
            add = _s16(self._u16le(v))
            target = self.check(ch.dataptr, add)
            if target is not None:
                ch.dataptr = target
        return 0

    def op_setup_program(self, ch, v):
        prog = self.data[v]
        if prog == 0xFF:
            return 0
        ptr = self.get_program(prog)
        if self.check(ptr, 2) is None:
            return 0
        chan = self.data[ptr]
        priority = self.data[ptr + 1]
        ptr += 2
        if chan > 9:
            return 0
        ch2 = self.channels[chan]
        if priority >= ch2.priority:
            backup = ch.dataptr
            self.programStartTimeout = 2
            ch2.clear()
            ch2.priority = priority
            ch2.dataptr = ptr
            ch2.tempo = 0xFF
            ch2.timer = 0xFF
            ch2.duration = 1
            ch2.volumeModifier = self.musicVolume if chan <= 5 else self.sfxVolume
            self.init_adlib_channel(chan)
            ch.dataptr = backup
        return 0

    def op_set_note_spacing(self, ch, v):
        ch.spacing1 = self.data[v]
        return 0

    def op_jump(self, ch, v):
        add = _s16(self._u16le(v))
        if self.version == 1:
            ch.dataptr = self.check(0, add - 191)
        else:                                       # (version 2 on: from the command's end)
            ch.dataptr = self.check(ch.dataptr, add)
        if ch.dataptr is None:
            return self.op_stop_channel(ch, v)
        if self.syncJumpMask & (1 << self.channels.index(ch)):
            ch.lock = True
        return 0

    def op_jump_to_subroutine(self, ch, v):
        add = _s16(self._u16le(v))
        if len(ch.dataptrStack) >= 4:
            return 0
        ch.dataptrStack.append(ch.dataptr)
        if self.version < 3:
            ch.dataptr = self.check(0, add - 191)
        else:
            ch.dataptr = self.check(ch.dataptr, add)
        if ch.dataptr is None:
            ch.dataptr = ch.dataptrStack.pop()
        return 0

    def op_return_from_subroutine(self, ch, v):
        if not ch.dataptrStack:
            return self.op_stop_channel(ch, v)
        ch.dataptr = ch.dataptrStack.pop()
        return 0

    def op_set_base_octave(self, ch, v):
        ch.baseOctave = _s8(self.data[v])
        return 0

    def op_stop_channel(self, ch, v):
        ch.priority = 0
        if self.curChannel != 9:
            self.note_off(ch)
        ch.dataptr = None
        return 2

    def op_play_rest(self, ch, v):
        self.setup_duration(self.data[v], ch)
        self.note_off(ch)
        return 1 if self.data[v] != 0 else 0

    def op_write_adlib(self, ch, v):
        self.write(self.data[v], self.data[v + 1])
        return 0

    def op_setup_note_and_duration(self, ch, v):
        self.setup_note(self.data[v], ch)
        self.setup_duration(self.data[v + 1], ch)
        return 1 if self.data[v + 1] != 0 else 0

    def op_set_base_note(self, ch, v):
        ch.baseNote = _s8(self.data[v])
        return 0

    def op_setup_secondary_effect1(self, ch, v):
        d = self.data
        ch.secondaryEffectTimer = ch.secondaryEffectTempo = d[v]
        ch.secondaryEffectSize = ch.secondaryEffectPos = _s8(d[v + 1])
        ch.secondaryEffectRegbase = d[v + 2]
        ch.secondaryEffectData = self._u16le(v + 3) - 191
        ch.secondaryEffect = AdLibDriver.effect_secondary1
        start = ch.secondaryEffectData + ch.secondaryEffectSize
        if start < 0 or start >= self.size:
            ch.secondaryEffect = None
        return 0

    def op_stop_other_channel(self, ch, v):
        n = self.data[v]
        if n > 9:
            return 0
        backup = ch.dataptr
        ch2 = self.channels[n]
        ch2.duration = 0
        ch2.priority = 0
        ch2.dataptr = None
        ch.dataptr = backup
        return 0

    def op_wait_for_end_of_program(self, ch, v):
        ptr = self.get_program(self.data[v])
        if ptr is None:
            return 0
        chan = self.data[ptr]
        if chan > 9 or self.channels[chan].dataptr is None:
            return 0
        ch.dataptr -= 2
        return 2

    def op_setup_instrument(self, ch, v):
        ins = self.get_instrument(self.data[v])
        if ins is None:
            return 0
        self.setup_instrument(self.curRegOffset, ins, ch)
        return 0

    def op_setup_slide(self, ch, v):
        ch.slideTempo = self.data[v]
        ch.slideStep = _s16((self.data[v + 1] << 8) | self.data[v + 2])
        ch.primaryEffect = AdLibDriver.effect_slide
        ch.slideTimer = 0xFF
        return 0

    def op_remove_slide(self, ch, v):
        ch.primaryEffect = None
        ch.slideStep = 0
        return 0

    def op_set_base_freq(self, ch, v):
        ch.baseFreq = self.data[v]
        return 0

    def op_setup_vibrato(self, ch, v):
        d = self.data
        ch.vibratoTempo = d[v]
        ch.vibratoStepRange = d[v + 1]
        ch.vibratoStepsCountdown = (d[v + 2] + 1) & 0xFF
        ch.vibratoNumSteps = (d[v + 2] << 1) & 0xFF
        ch.vibratoDelay = d[v + 3]
        ch.primaryEffect = AdLibDriver.effect_vibrato
        return 0

    def op_set_priority(self, ch, v):
        ch.priority = self.data[v]
        return 0

    def op_set_beat(self, ch, v):
        self.beatDivider = self.beatDivCnt = self.data[v] >> 1
        self.callbackTimer = 0xFF
        self.beatCounter = self.beatWaiting = 0
        return 0

    def op_wait_for_next_beat(self, ch, v):
        mask = self.data[v]
        if (self.beatCounter & mask) and self.beatWaiting:
            self.beatWaiting = 0
            return 0
        if not (self.beatCounter & mask):
            self.beatWaiting = (self.beatWaiting + 1) & 0xFF
        ch.dataptr -= 2
        ch.duration = 1
        return 2

    def op_set_extra_level1(self, ch, v):
        ch.opExtraLevel1 = self.data[v]
        self.adjust_volume(ch)
        return 0

    def op_setup_duration(self, ch, v):
        self.setup_duration(self.data[v], ch)
        return 1 if self.data[v] != 0 else 0

    def op_play_note(self, ch, v):
        self.setup_duration(self.data[v], ch)
        self.note_on(ch)
        return 1 if self.data[v] != 0 else 0

    def op_set_fractional_spacing(self, ch, v):
        ch.fractionalSpacing = self.data[v] & 7
        return 0

    def op_set_tempo(self, ch, v):
        self.tempo = self.data[v]
        return 0

    def op_remove_secondary1(self, ch, v):
        ch.secondaryEffect = None
        return 0

    def op_set_channel_tempo(self, ch, v):
        ch.tempo = self.data[v]
        return 0

    def op_set_extra_level3(self, ch, v):
        ch.opExtraLevel3 = self.data[v]
        return 0

    def op_set_extra_level2(self, ch, v):
        n = self.data[v]
        if n > 9:
            return 0
        backup = self.curChannel
        self.curChannel = n
        ch2 = self.channels[n]
        ch2.opExtraLevel2 = self.data[v + 1]
        self.adjust_volume(ch2)
        self.curChannel = backup
        return 0

    def op_change_extra_level2(self, ch, v):
        n = self.data[v]
        if n > 9:
            return 0
        backup = self.curChannel
        self.curChannel = n
        ch2 = self.channels[n]
        ch2.opExtraLevel2 = (ch2.opExtraLevel2 + self.data[v + 1]) & 0xFF
        self.adjust_volume(ch2)
        self.curChannel = backup
        return 0

    def op_set_am_depth(self, ch, v):
        if self.data[v] & 1:
            self.vibratoAndAMDepthBits |= 0x80
        else:
            self.vibratoAndAMDepthBits &= 0x7F
        self.write(0xBD, self.vibratoAndAMDepthBits)
        return 0

    def op_set_vibrato_depth(self, ch, v):
        if self.data[v] & 1:
            self.vibratoAndAMDepthBits |= 0x40
        else:
            self.vibratoAndAMDepthBits &= 0xBF
        self.write(0xBD, self.vibratoAndAMDepthBits)
        return 0

    def op_change_extra_level1(self, ch, v):
        ch.opExtraLevel1 = (ch.opExtraLevel1 + self.data[v]) & 0xFF
        self.adjust_volume(ch)
        return 0

    def op_clear_channel(self, ch, v):
        n = self.data[v]
        if n > 9:
            return 0
        backup = self.curChannel
        self.curChannel = n
        ptr_backup = ch.dataptr
        ch2 = self.channels[n]
        ch2.duration = ch2.priority = 0
        ch2.dataptr = None
        ch2.opExtraLevel2 = 0
        if n != 9:
            off = REG_OFFSET[n]
            self.write(0xC0 + n, 0x00)
            self.write(0x43 + off, 0x3F)
            self.write(0x83 + off, 0xFF)
            self.write(0xB0 + n, 0x00)
        self.curChannel = backup
        ch.dataptr = ptr_backup
        return 0

    def op_change_note_randomly(self, ch, v):
        if self.curChannel >= 9:
            return 0
        mask = (self.data[v] << 8) | self.data[v + 1]
        note = ((ch.regBx & 0x1F) << 8) | ch.regAx
        note = (note + (mask & self.random())) & 0xFFFF
        note |= (ch.regBx & 0x20) << 8
        self.write(0xA0 + self.curChannel, note & 0xFF)
        self.write(0xB0 + self.curChannel, (note & 0xFF00) >> 8)
        return 0

    def op_remove_vibrato(self, ch, v):
        ch.primaryEffect = None
        return 0

    def op_pitch_bend(self, ch, v):
        ch.pitchBend = _s8(self.data[v])
        self.setup_note(ch.rawNote, ch, True)
        return 0

    def op_reset_to_global_tempo(self, ch, v):
        ch.tempo = self.tempo
        return 0

    def op_nop(self, ch, v):
        return 0

    def op_set_duration_randomness(self, ch, v):
        ch.durationRandomness = self.data[v]
        return 0

    def op_change_channel_tempo(self, ch, v):
        ch.tempo = _clip(ch.tempo + _s8(self.data[v]), 1, 255)
        return 0

    def op_callback46(self, ch, v):
        entry = self.data[v + 1]
        if entry + 2 > len(_TABLE2):
            return 0
        self.tablePtr1 = _TABLE2[entry]
        self.tablePtr2 = _TABLE2[entry + 1]
        if self.data[v] == 2:
            self.write(0xA0, self.tablePtr2[0])
        return 0

    def op_setup_rhythm_section(self, ch, v):
        d = self.data
        backup_ch, backup_off = self.curChannel, self.curRegOffset
        self.curChannel, self.curRegOffset = 6, REG_OFFSET[6]
        ins = self.get_instrument(d[v])
        if ins is not None:
            self.setup_instrument(self.curRegOffset, ins, ch)
        self.opLevelBD = ch.opLevel2
        self.curChannel, self.curRegOffset = 7, REG_OFFSET[7]
        ins = self.get_instrument(d[v + 1])
        if ins is not None:
            self.setup_instrument(self.curRegOffset, ins, ch)
        self.opLevelHH = ch.opLevel1
        self.opLevelSD = ch.opLevel2
        self.curChannel, self.curRegOffset = 8, REG_OFFSET[8]
        ins = self.get_instrument(d[v + 2])
        if ins is not None:
            self.setup_instrument(self.curRegOffset, ins, ch)
        self.opLevelTT = ch.opLevel1
        self.opLevelCY = ch.opLevel2
        self.channels[6].regBx = d[v + 3] & 0x2F
        self.write(0xB6, self.channels[6].regBx)
        self.write(0xA6, d[v + 4])
        self.channels[7].regBx = d[v + 5] & 0x2F
        self.write(0xB7, self.channels[7].regBx)
        self.write(0xA7, d[v + 6])
        self.channels[8].regBx = d[v + 7] & 0x2F
        self.write(0xB8, self.channels[8].regBx)
        self.write(0xA8, d[v + 8])
        self.rhythmSectionBits = 0x20
        self.curChannel, self.curRegOffset = backup_ch, backup_off
        return 0

    def op_play_rhythm_section(self, ch, v):
        bits = self.data[v]
        self.write(0xBD, (self.rhythmSectionBits & ~(bits & 0x1F)) | 0x20)
        self.rhythmSectionBits |= bits
        self.write(0xBD, self.vibratoAndAMDepthBits | 0x20 | self.rhythmSectionBits)
        return 0

    def op_remove_rhythm_section(self, ch, v):
        self.rhythmSectionBits = 0
        self.write(0xBD, self.vibratoAndAMDepthBits)
        return 0

    # Rhythm levels: (ops bit, register, level attribute, extra-level-1, extra-level-2)
    _RHYTHM = ((1, 0x51, "opLevelHH", "opExtraLevel1HH", "opExtraLevel2HH"),
               (2, 0x55, "opLevelCY", "opExtraLevel1CY", "opExtraLevel2CY"),
               (4, 0x52, "opLevelTT", "opExtraLevel1TT", "opExtraLevel2TT"),
               (8, 0x54, "opLevelSD", "opExtraLevel1SD", "opExtraLevel2SD"),
               (16, 0x53, "opLevelBD", "opExtraLevel1BD", "opExtraLevel2BD"))

    def op_set_rhythm_level2(self, ch, v):
        ops, val = self.data[v], self.data[v + 1]
        for bit, reg, lvl, ex1, ex2 in self._RHYTHM:
            if ops & bit:
                setattr(self, ex2, val)
                self.write(reg, _clip(_s16(val + getattr(self, lvl) + getattr(self, ex1) + val), 0, 0x3F))
        return 0

    def op_change_rhythm_level1(self, ch, v):
        ops, val = self.data[v], self.data[v + 1]
        for bit, reg, lvl, ex1, ex2 in self._RHYTHM:
            if ops & bit:
                setattr(self, ex1, _clip(_s16(val + getattr(self, lvl) + getattr(self, ex1) + getattr(self, ex2)),
                                         0, 0x3F))
                self.write(reg, getattr(self, ex1))
        return 0

    def op_set_rhythm_level1(self, ch, v):
        ops, val = self.data[v], self.data[v + 1]
        for bit, reg, lvl, ex1, ex2 in self._RHYTHM:
            if ops & bit:
                setattr(self, ex1, val)
                self.write(reg, _clip(_s16(val + getattr(self, lvl) + getattr(self, ex2)), 0, 0x3F))
        return 0

    def op_set_sound_trigger(self, ch, v):
        self.soundTrigger = self.data[v]
        return 0

    def op_set_tempo_reset(self, ch, v):
        ch.tempoReset = self.data[v]
        return 0

    def op_callback56(self, ch, v):
        ch.unk39 = self.data[v]
        ch.unk40 = self.data[v + 1]
        return 0


A = AdLibDriver
OPCODES = (
    (A.op_set_repeat, 1), (A.op_check_repeat, 2), (A.op_setup_program, 1), (A.op_set_note_spacing, 1),
    (A.op_jump, 2), (A.op_jump_to_subroutine, 2), (A.op_return_from_subroutine, 0), (A.op_set_base_octave, 1),
    (A.op_stop_channel, 0), (A.op_play_rest, 1), (A.op_write_adlib, 2), (A.op_setup_note_and_duration, 2),
    (A.op_set_base_note, 1), (A.op_setup_secondary_effect1, 5), (A.op_stop_other_channel, 1),
    (A.op_wait_for_end_of_program, 1),
    (A.op_setup_instrument, 1), (A.op_setup_slide, 3), (A.op_remove_slide, 0), (A.op_set_base_freq, 1),
    (A.op_stop_channel, 0), (A.op_setup_vibrato, 4), (A.op_stop_channel, 0), (A.op_stop_channel, 0),
    (A.op_stop_channel, 0), (A.op_stop_channel, 0), (A.op_set_priority, 1), (A.op_stop_channel, 0),
    (A.op_set_beat, 1), (A.op_wait_for_next_beat, 1), (A.op_set_extra_level1, 1), (A.op_stop_channel, 0),
    (A.op_setup_duration, 1), (A.op_play_note, 1), (A.op_stop_channel, 0), (A.op_stop_channel, 0),
    (A.op_set_fractional_spacing, 1), (A.op_stop_channel, 0), (A.op_set_tempo, 1), (A.op_remove_secondary1, 0),
    (A.op_stop_channel, 0), (A.op_set_channel_tempo, 1), (A.op_stop_channel, 0), (A.op_set_extra_level3, 1),
    (A.op_set_extra_level2, 2), (A.op_change_extra_level2, 2), (A.op_set_am_depth, 1),
    (A.op_set_vibrato_depth, 1),
    (A.op_change_extra_level1, 1), (A.op_stop_channel, 0), (A.op_stop_channel, 0), (A.op_clear_channel, 1),
    (A.op_stop_channel, 0), (A.op_change_note_randomly, 2), (A.op_remove_vibrato, 0), (A.op_stop_channel, 0),
    (A.op_stop_channel, 0), (A.op_pitch_bend, 1), (A.op_reset_to_global_tempo, 0), (A.op_nop, 0),
    (A.op_set_duration_randomness, 1), (A.op_change_channel_tempo, 1), (A.op_stop_channel, 0),
    (A.op_callback46, 2),
    (A.op_nop, 0), (A.op_setup_rhythm_section, 9), (A.op_play_rhythm_section, 1),
    (A.op_remove_rhythm_section, 0),
    (A.op_set_rhythm_level2, 2), (A.op_change_rhythm_level1, 2), (A.op_set_rhythm_level1, 2),
    (A.op_set_sound_trigger, 1),
    (A.op_set_tempo_reset, 1), (A.op_callback56, 2), (A.op_stop_channel, 0),
)
del A
