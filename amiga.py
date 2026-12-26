# Eye of the Beholder clone in Python
# Copyright (C) 2026 The EOB Python clone authors
#
# Portions of this file are based on ScummVM's kyra engine and its Paula
# emulation (https://www.scummvm.org), Copyright (C) the ScummVM Team,
# licensed under the GNU General Public License version 3 or later.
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
amiga.py - The Amiga version's music and sound effects.

The Amiga Eye of the Beholder plays sampled sounds through the Amiga's
four-voice sound chip (Paula), driven by Westwood's "AudioMaster II"
driver. ScummVM's port of that driver (kyra/sound/drivers/audiomaster2.cpp)
and of Paula (audio/mods/paula.cpp) are followed here:

Files. The sounds come in .CPS containers (Westwood's header, then the data
stored, RLE-packed (method 3) or LCW-packed (method 4)). Inside are IFF
forms of three kinds, each a named "resource":

    8SVX  a sampled sound (one-shot part, looping part, sample rate,
          octaves for instruments)
    INST  an instrument: a sample, plus volume (VLUM) and pitch (PTCH)
          envelopes run 50 times a second
    SMUS  a song: tempo, instruments, and up to four tracks of notes

Resources are found by name, and a shorter name matches the start of a
longer one ("flute" finds "flute3c"); they're kept in two chains (playing
and stored), most recently used first, which decides which of several
matches wins. A resource loaded under a name that's already taken (or that
starts one) is thrown away. All this is kept exactly, since the game's
sounds rely on it.

Sound sets (EOB1, kEoB1SoundFiles*Amiga): the intro set (its instruments,
the intro song NEWINTRO1 and the character creation song CHARGEN1), the
in-game set (SFX1-4, HUM1, plus each level's monster sounds and
LEVELSAMn), and the ending (FINALE).

Sound effects. The game's sound numbers map to names (kEoB1SoundMapAmiga).
At full volume "<name>1.SAM" is played (the plain sample); further away
"<name>1".."<name>4", instruments whose volume envelopes make them
quieter; anything else the first resource whose name starts with <name>.

Playing. A song is rendered as it plays (50 driver interrupts a second,
the four Paula voices mixed in stereo: voices 0 and 3 right, 1 and 2 left,
through the A1200's LED filter, as ScummVM sets it up). A sound effect is
rendered once, alone, the first time it's needed, and then played on the
Amiga voice the driver would pick (a free one, else the one due to finish
first).
"""

from __future__ import annotations

import math
import struct

from formats import lcw_decompress

RATE = 44100
PAULA_CLOCK = 7093790 // 2                 # kPalPaulaClock
INT_SAMPLES = RATE // 50                   # the driver runs 50 times a second
PANNING = (191, 63, 63, 191)               # voices 0 and 3 right, 1 and 2 left
MASTER_VOLUME = 192                        # ScummVM's default music / sfx volume

TYPE_SMUS, TYPE_INST, TYPE_8SVX = 1, 2, 4

# --- The game's tables (EOB1 Amiga) ----------------------------------------------------------

def _t():
    """(trilogy build, E10b) The current game's Amiga tables (games/*/amiga_data.py)."""
    import games
    return games.T.AMIGA


def all_files() -> tuple[str, ...]:
    """Every Amiga sound file the game uses (the level samples: one per level of the current game)."""
    import games
    t = _t()
    files = {f for names in t.sets.values() for f in names}
    if t.level_loader == "eob2":               # (trilogy build) snd_loadAmigaSounds, EOB2
        files |= set(t.out_files) | {n.upper() + ".CPS" for n in t.level_sounds_1 if n}
        files |= {f"LEVEL{n}{s}.SAM" for n in range(1, games.current().num_levels + 1) for s in ("", "A")}
        return tuple(sorted(files))
    return tuple(sorted(files
                        | {n.upper() + ".CPS" for n in t.level_sounds_1 + t.level_sounds_2 if n}
                        | {f"LEVELSAM{i}.CPS" for i in range(1, games.current().num_levels + 1)}))


def amiga_volume(sound: int, dist: int) -> int:
    """snd_processEnvironmentalSoundEffect's volume on the Amiga: which of
    the quieter versions (1-4) to play."""
    if not dist:
        return 1
    return dist if sound != 13 else min(dist, 4)


# --- Files ---------------------------------------------------------------------------------------

def _rle3(src: bytes, size: int) -> bytes:
    """Screen::decodeFrame3 (the Amiga variant: run lengths little-endian)."""
    out = bytearray()
    i = 0
    while len(out) < size and i < len(src):
        code = src[i] - 256 if src[i] > 127 else src[i]
        i += 1
        if code == 0:
            n = src[i] | (src[i + 1] << 8)
            out += bytes((src[i + 2],)) * n
            i += 3
        elif code < 0:
            out += bytes((src[i],)) * -code
            i += 1
        else:
            out += src[i:i + code]
            i += code
    return bytes(out[:size])


def unpack_container(data: bytes) -> bytes:
    """SoundAmiga_EoB::loadSoundFile: the .CPS wrapper around the IFF data."""
    method = data[2]
    size = struct.unpack_from("<I", data, 4)[0]
    body = bytes(data[10:10 + 64000])
    if method == 0:
        return body[:size]
    if method == 3:
        return _rle3(body, size)
    if method == 4:
        return lcw_decompress(body, size)
    raise ValueError(f"unknown packing method {method}")


def iff_forms(data: bytes):
    """The FORMs of a resource file, as (type, [(chunk id, data), ...])."""
    p = 0
    while p + 8 < len(data):
        if data[p:p + 4] != b"FORM":
            break
        length = struct.unpack_from(">I", data, p + 4)[0]
        form_type = data[p + 8:p + 12]
        q, end, chunks = p + 12, min(len(data), p + 8 + length), []
        while q + 8 <= end:
            cid = data[q:q + 4]
            cl = struct.unpack_from(">I", data, q + 4)[0]
            chunks.append((cid, data[q + 8:q + 8 + cl]))
            q += 8 + cl + (cl & 1)
        yield form_type, chunks
        p += 8 + length + (length & 1)


def _cstr(b: bytes) -> str:
    return b.split(b"\0", 1)[0].decode("latin-1")


# --- Resources (SoundResource and its kinds) -------------------------------------------------------

class Resource:
    kind = 0

    def __init__(self, bank):
        self.bank = bank
        self.name = ""
        self.ref = 1
        self.playing = False
        self.master = 64

    def open(self):
        self.ref += 1

    def close(self):
        self.ref -= 1
        if self.ref == 0:
            self.bank.deinit(self)
            self.release()

    def release(self):
        pass

    def prepare(self):
        pass

    def interrupt(self, drv):
        """A sound effect: started on the next interrupt, then done."""
        self.playing = False
        unit = drv.request_free_unit()
        self.setup_sound_effect(unit, drv.sync, drv.tempo)

    def setup_music_note(self, unit, note, volume):
        pass

    def setup_sound_effect(self, unit, sync, tempo):
        pass

    def set_master_volume(self, volume):
        self.master = volume >> 2


# Note periods (SoundResource8SVX::_periods).
_PERIODS = (
    0x0006ae3f, 0x00064e42, 0x0005f3a8, 0x00059e23, 0x00054d6c, 0x0005013c, 0x0004b953, 0x00047573,
    0x00043563, 0x0003f8eb, 0x0003bfd7, 0x000389f8, 0x0003571f, 0x00032721, 0x0002f9d4, 0x0002cf11,
    0x0002a6b6, 0x0002809e, 0x00025ca9, 0x00023ab9, 0x00021ab1, 0x0001fc75, 0x0001dfeb, 0x0001c4fc,
    0x0001ab8f, 0x00019390, 0x00017cea, 0x00016788, 0x0001535b, 0x0001404f, 0x00012e54, 0x00011d5c,
    0x00010d58, 0x0000fe3a, 0x0000eff5, 0x0000e27e, 0x0000d5c7, 0x0000c9c8, 0x0000be75, 0x0000b3c4,
    0x0000a9ad, 0x0000a027, 0x0000972a, 0x00008eae, 0x000086ac, 0x00007f1d, 0x000077fa, 0x0000713f,
    0x00006ae3, 0x000064e4, 0x00005f3a, 0x000059e2, 0x000054d6, 0x00005013, 0x00004b95, 0x00004757,
    0x00004356, 0x00003f8e, 0x00003bfd, 0x0000389f, 0x00003571, 0x00003272, 0x00002f9d, 0x00002cf1,
    0x00002a6b, 0x00002809, 0x000025ca, 0x000023ab, 0x000021ab, 0x00001fc7, 0x00001dfe, 0x00001c4f,
    0x00001ab8, 0x00001939, 0x000017ce, 0x00001678, 0x00001535, 0x00001404, 0x000012e5, 0x000011d5,
    0x000010d5, 0x00000fe3, 0x00000eff, 0x00000e27, 0x00000d5c, 0x00000c9c, 0x00000be7, 0x00000b3c,
    0x00000a9a, 0x00000a02, 0x00000972, 0x000008ea, 0x0000086a, 0x000007f1, 0x0000077f, 0x00000713,
    0x000006ae, 0x0000064e, 0x000005f3, 0x0000059e, 0x0000054d, 0x00000501, 0x000004b9, 0x00000475,
    0x00000435, 0x000003f8, 0x000003bf, 0x00000389, 0x00000357, 0x00000327, 0x000002f9, 0x000002cf,
    0x000002a6, 0x00000280, 0x0000025c, 0x0000023a, 0x0000021a, 0x000001fc, 0x000001df, 0x000001c4,
    0x000001ab, 0x00000193, 0x0000017c, 0x00000167, 0x00000153, 0x00000140, 0x0000012e, 0x0000011d,
)

_U32 = 0xFFFFFFFF


class Sample(Resource):
    """SoundResource8SVX."""
    kind = TYPE_8SVX

    def __init__(self, bank):
        super().__init__(bank)
        self.once = self.repeat = self.per_cycle = 0
        self.rate = self.blocks = 0
        self.track_volume = 0
        self.data: list[int] = []

    def load_header(self, d):
        self.once, self.repeat, self.per_cycle, self.rate, self.blocks, fmt, self.track_volume = \
            struct.unpack_from(">IIIHBBI", d)

    def load_data(self, d):
        self.data = [b - 256 if b > 127 else b for b in d]

    def setup_music_note(self, unit, note, volume):
        no, nr = self.once, self.repeat
        rt = PAULA_CLOCK
        offs = 0
        if self.repeat and self.per_cycle:
            octave = self.blocks
            rt = (_PERIODS[note] << 13) & _U32
            rt //= self.per_cycle
            while rt >= 0x4000000 and octave > 1:
                offs += no + nr
                no <<= 1
                nr <<= 1
                rt >>= 1
                rt //= self.per_cycle
                octave -= 1
            while octave > 1 and rt >= 0x46000:
                offs += no + nr
                no <<= 1
                nr <<= 1
                rt >>= 1
                octave -= 1
            rt >>= 13
        elif self.rate:
            rt //= self.rate
        unit.data = (self.data, offs)
        unit.data_repeat = (self.data, offs + no) if nr else None
        unit.len_once, unit.len_repeat = no, nr
        unit.rate = unit.period = rt & 0xFFFF
        unit.volume_setting = unit.output_volume = volume & 0xFFFF
        self.setup_envelopes(unit)

    def setup_sound_effect(self, unit, sync, tempo):
        if unit is None:
            return
        rate = self.rate or 2000
        unit.start_tick = sync
        unit.rate = unit.period = (PAULA_CLOCK // rate) & 0xFFFF
        no, nr, offs = self.once, self.repeat, 0
        for _ in range(self.blocks - 1):
            offs += no + nr
            no <<= 1
            nr <<= 1
        unit.data = (self.data, offs)
        unit.data_repeat = (self.data, offs + no) if nr else None
        unit.len_once, unit.len_repeat = no, nr
        unit.end_tick = _U32 if self.repeat else ((tempo * self.once * 60) // rate + sync) & _U32
        tv = self.track_volume >> 2 if self.track_volume >= 0xFFFF else 0x4000
        unit.volume_setting = unit.output_volume = ((tv * self.master) // 64) & 0xFFFF
        self.setup_envelopes(unit)

    def setup_envelopes(self, unit):
        unit.transpose_data = None
        unit.level_data = None


class Instrument(Resource):
    """SoundResourceINST: a sample with envelopes."""
    kind = TYPE_INST

    def __init__(self, bank):
        super().__init__(bank)
        self.sample = None
        self.transpose = None
        self.level = None

    def load_samples(self, d):
        if self.sample is not None:
            self.sample.close()
        res = self.bank.get(_cstr(d), restart=False)
        if res is not None:
            res.open()
        self.sample = res

    def release(self):
        if self.sample is not None:
            self.sample.close()

    def setup_music_note(self, unit, note, volume):
        self.sample.setup_music_note(unit, note, volume)
        self.setup_envelopes(unit)

    def setup_sound_effect(self, unit, sync, tempo):
        if unit is None:
            return
        if self.sample is not None:
            self.sample.setup_sound_effect(unit, sync, tempo)
        self.setup_envelopes(unit)

    def setup_envelopes(self, unit):
        if self.transpose is not None:
            unit.transpose_data = (self.transpose, 0)
            unit.transpose_duration = 0
            unit.transpose_para = 0
        else:
            unit.transpose_data = None
        if self.level is not None:
            unit.level_data = (self.level, 0)
            unit.level_duration = 0
            unit.level_para = 0
        else:
            unit.level_data = None


_DURATIONS = (
    0x6900, 0x3480, 0x1a40, 0x0d20, 0x0690, 0x0348, 0x01a4, 0x00d2,
    0x9d80, 0x4ec0, 0x2760, 0x13b0, 0x09d8, 0x04ec, 0x0276, 0x013b,
    0x4600, 0x2300, 0x1180, 0x08c0, 0x0460, 0x0230, 0x0118, 0x008c,
    0x6900, 0x3480, 0x1a40, 0x0d20, 0x0690, 0x0348, 0x01a4, 0x00d2,
    0x5400, 0x2a00, 0x1500, 0x0a80, 0x0540, 0x02a0, 0x0150, 0x00a8,
    0x7e00, 0x3f00, 0x1f80, 0x0fc0, 0x07e0, 0x03f0, 0x01f8, 0x00fc,
    0x5a00, 0x2d00, 0x1680, 0x0b40, 0x05a0, 0x02d0, 0x0168, 0x00b4,
    0x8700, 0x4380, 0x21c0, 0x10e0, 0x0870, 0x0438, 0x021c, 0x010e,
)


class _Track:
    def __init__(self, data):
        self.data = data
        self.pos = 0
        self.instrument = None
        self.volume = 128
        self.sync = 0

    def set_instrument(self, instr):
        if self.instrument is not None:
            self.instrument.close()
        self.instrument = instr
        instr.open()


class Song(Resource):
    """SoundResourceSMUS."""
    kind = TYPE_SMUS

    def __init__(self, bank):
        super().__init__(bank)
        self.tempo = 0
        self.tracks: list[_Track] = []
        self.instruments: list[Resource] = []
        self.play_flags = 0

    def load_header(self, d):
        self.tempo = struct.unpack_from(">H", d)[0] // 68

    def load_instrument(self, d):
        res = self.bank.get(_cstr(d[4:]), restart=False)
        if res is not None:
            res.open()
            self.instruments.append(res)

    def release(self):
        for t in self.tracks:
            if t.instrument is not None:
                t.instrument.close()
        for i in self.instruments:
            i.close()

    def prepare(self):
        self.play_flags = 0
        for t in self.tracks:
            t.pos = 0
            t.set_instrument(self.instruments[0])
            self.play_flags = (self.play_flags << 1) | 1

    def set_sync(self, sync):
        for t in self.tracks:
            t.sync = sync

    def interrupt(self, drv):
        for i, t in enumerate(self.tracks):
            if not self._parse(drv, t):
                self.play_flags &= ~(1 << i)
        if not self.play_flags:
            self.playing = False

    def _parse(self, drv, t) -> bool:
        duration = 0
        d = t.data
        while t.sync <= drv.sync:
            if t.pos >= len(d):
                return False
            cmd, para = d[t.pos], d[t.pos + 1] if t.pos + 1 < len(d) else 0
            t.pos += 2
            if cmd <= 0x80:
                if para & 0x80:
                    continue
                duration += _DURATIONS[para & 0x3F]
                if para & 0x40:
                    continue
                if cmd < 0x80:
                    unit = drv.request_free_unit()
                    if unit is not None:
                        unit.start_tick = t.sync
                        unit.end_tick = (unit.start_tick + duration) & _U32
                        t.instrument.setup_music_note(unit, cmd, self.master * t.volume)
                t.sync += duration
                duration = 0
            elif cmd == 0x81:
                if para < len(self.instruments):
                    t.set_instrument(self.instruments[para])
            elif cmd == 0x84:
                t.volume = para
            elif cmd == 0xFF:
                return False
        return True


# --- The resource manager -------------------------------------------------------------------------

class Bank:
    """AudioMaster2ResourceManager: the playing and stored chains."""

    def __init__(self, driver=None):
        self.driver = driver
        self.playing: list[Resource] = []
        self.storage: list[Resource] = []
        self.master = {TYPE_SMUS: MASTER_VOLUME, TYPE_INST: 0, TYPE_8SVX: MASTER_VOLUME}

    def load_file(self, data: bytes) -> None:
        """loadResourceFile: every form in the (unpacked) file."""
        for form_type, chunks in iff_forms(data):
            res = None
            if form_type == b"INST":
                res = Instrument(self)
                for cid, d in chunks:
                    if cid == b"NAME":
                        res.name = _cstr(d)
                    elif cid == b"SAMP":
                        res.load_samples(d)
                    elif cid == b"VLUM":
                        res.level = bytes(d)
                    elif cid == b"PTCH":
                        res.transpose = bytes(d)
            elif form_type == b"SMUS":
                res = Song(self)
                for cid, d in chunks:
                    if cid == b"SHDR":
                        res.load_header(d)
                    elif cid == b"NAME":
                        res.name = _cstr(d)
                    elif cid == b"TRAK":
                        res.tracks.append(_Track(bytes(d)))
                    elif cid == b"INS1":
                        res.load_instrument(d)
            elif form_type == b"8SVX":
                res = Sample(self)
                for cid, d in chunks:
                    if cid == b"VHDR":
                        res.load_header(d)
                    elif cid == b"NAME":
                        res.name = _cstr(d)
                    elif cid == b"BODY":
                        res.load_data(d)
            if res is not None:
                self.init_resource(res)
        for kind, vol in self.master.items():
            self.set_master_volume(kind, vol)

    def set_master_volume(self, kind, volume):
        self.master[kind] = volume
        for r in self.playing + self.storage:
            if r.kind == kind:
                r.set_master_volume(volume)

    def init_resource(self, res):
        old = self.retrieve(res.name)
        if old is not None:
            res.close()                       # names are unique: the newcomer goes
            res = old
        self.link(res, restart=False)

    def deinit(self, res):
        for chain in (self.playing, self.storage):
            if res in chain:
                chain.remove(res)
                return

    def retrieve(self, name: str):
        """Take the first resource whose name starts with `name`."""
        if not name:
            return None
        key = name.lower()
        for chain in (self.playing, self.storage):
            for r in chain:
                if r.name.lower().startswith(key):
                    chain.remove(r)
                    return r
        return None

    def link(self, res, restart: bool):
        if res.kind == TYPE_SMUS:
            self.stop_chain()
            res.prepare()
        if restart:
            res.playing = True
            self.playing.insert(0, res)
            if res.kind == TYPE_SMUS and self.driver is not None:
                self.driver.sync_song(res)
        else:
            self.storage.insert(0, res)

    def get(self, name: str, restart: bool):
        """getResource: kRestart starts it playing."""
        if not name:
            return None
        res = self.retrieve(name)
        if res is None:
            return None
        if not restart:
            res.playing = False
        self.link(res, restart)
        return res

    def release(self, name: str):
        self.stop_chain()
        res = self.retrieve(name)
        if res is None:
            return
        res.playing = False
        res.close()

    def stop_chain(self):
        for r in self.playing:
            r.playing = False
        if self.driver is not None:
            self.driver.stop_channels()

    def flush(self):
        self.stop_chain()
        while self.playing:
            r = self.playing[0]
            self.deinit(r)
            r.close()
        while self.storage:
            r = self.storage[0]
            self.deinit(r)
            r.close()

    def interrupt(self, drv):
        i = 0
        while i < len(self.playing):
            r = self.playing[i]
            r.interrupt(drv)
            if r.playing:
                i += 1
            else:
                del self.playing[i]
                self.storage.insert(0, r)


# --- The driver and the sound chip ------------------------------------------------------------------

class _Unit:
    def __init__(self):
        self.flags = 0
        self.data = self.data_repeat = None
        self.len_once = self.len_repeat = 0
        self.start_tick = self.end_tick = 0
        self.transpose_data = None
        self.rate = self.period = 0
        self.transpose_para = self.transpose_duration = 0
        self.level_data = None
        self.volume_setting = self.output_volume = 0
        self.level_para = self.level_duration = 0
        self.fade = -1


class _Voice:
    def __init__(self, panning):
        self.data = None                       # (sample list, start)
        self.data_repeat = None
        self.length = self.length_repeat = 0
        self.period = 0
        self.volume = 0
        self.offset = 0                        # 16.16 fixed point
        self.panning = panning


def _a0(rate, cutoff):
    """Paula::filterCalculateA0."""
    if cutoff >= rate / 2:
        return 1.0
    omega = math.tan(math.pi * cutoff / rate) * 2
    return 1 / (1 + 1 / omega)


class Driver:
    """AudioMaster2Internal with its IO manager, on an emulated Paula."""

    def __init__(self):
        self.units = [_Unit() for _ in range(8)]
        self.chain: list[_Unit] = []
        self.channels: list[_Unit | None] = [None] * 4
        self.voices = [_Voice(p) for p in PANNING]
        self.sync = 1
        self.tempo = 1
        self.bank = Bank(self)
        self.duration = 0
        self.scale = PAULA_CLOCK / RATE
        self.a0 = _a0(RATE, 7000)              # the LED filter (A1200 mode)
        self.filt = [[0.0, 0.0, 0.0], [0.0, 0.0, 0.0]]

    # -- the IO manager --
    def request_free_unit(self):
        for u in self.units:
            if u.flags & 2:
                continue
            u.flags = 7
            self.chain.insert(0, u)
            return u
        return None

    def deploy_channels(self):
        chain, self.chain = self.chain, []
        for cur in chain:
            if not cur.flags & 1:
                cur.flags &= ~2
                continue
            chan, lowest, free = 3, _U32 + 1, False
            for i in (3, 2, 1, 0):
                u = self.channels[i]
                if u is None:
                    chan, free = i, True
                    break
                if u.end_tick < lowest:
                    lowest, chan = u.end_tick, i
            if not free:
                self.channels[chan].flags &= ~2
            self.channels[chan] = cur

    def sync_song(self, song):
        self.tempo = song.tempo
        song.set_sync(self.sync)
        self.duration = 0

    def stop_channels(self):
        for i in range(4):
            if self.channels[i] is not None:
                self.channels[i].end_tick = 0
                self.voices[i].data = None
        self.chain = []

    # -- interrupt --
    def interrupt(self):
        self.duration += 1
        self.sync = (self.sync + self.tempo) & _U32
        self.bank.interrupt(self)
        self.deploy_channels()
        self._update_device()

    def _update_device(self):
        for i in (3, 2, 1, 0):
            unit = self.channels[i]
            if unit is None:
                continue
            v = self.voices[i]
            if self.sync > unit.end_tick:
                self.channels[i] = None
                unit.flags &= ~2
                v.data = None
                continue
            if unit.transpose_data is not None:
                unit.period = (unit.period + unit.transpose_para) & 0xFFFF
                buf, p = unit.transpose_data
                old = unit.transpose_duration
                unit.transpose_duration = (old - 1) & 0xFF
                if old <= 1:
                    stop = False
                    while True:
                        para = buf[p]; p += 1
                        if para == 0xFF:
                            para = buf[p]; p += 1
                            if para == 0:
                                unit.flags &= ~2
                                v.data = None
                                stop = True
                                break
                            if para == 1:
                                unit.transpose_data = None
                                break
                            unit.period = (buf[p] << 8) | buf[p + 1]
                            p += 2
                        elif para == 0xFE:
                            para = buf[p]; p += 1
                            p -= (para + 1) << 1
                        else:
                            unit.transpose_duration = para
                            unit.transpose_para = buf[p]; p += 1
                            unit.transpose_data = (buf, p)
                            break
                    if stop:
                        continue
            if unit.level_data is not None:
                unit.output_volume = (unit.output_volume + unit.level_para) & 0xFFFF
                buf, p = unit.level_data
                old = unit.level_duration
                unit.level_duration = (old - 1) & 0xFF
                if old <= 1:
                    stop = False
                    while True:
                        para = buf[p]; p += 1
                        if para == 0xFF:
                            para = buf[p]; p += 1
                            if para == 0:
                                unit.flags &= ~2
                                v.data = None
                                stop = True
                                break
                            unit.level_data = None
                            break
                        if para == 0xFE:
                            para = buf[p]; p += 1
                            p -= (para + 1) << 1
                            continue
                        para2 = buf[p]; p += 1
                        if para2 & 0x80:
                            para2 = (unit.output_volume + ((para2 - 0xC0) << 8)) & 0xFFFF
                        else:
                            para2 = min(0x4000, (unit.volume_setting * para2) >> 6) & 0xFFFF
                        if not para:
                            unit.output_volume = para2
                            continue
                        unit.level_duration = para
                        if para == 1:
                            unit.output_volume = para2
                            unit.level_para = 0
                        else:
                            va = ((para2 - unit.output_volume + 0x8000) & 0xFFFF) - 0x8000
                            unit.level_para = int(va / para)
                        unit.level_data = (buf, p)
                        break
                    if stop:
                        continue
            if unit.flags & 4:
                unit.flags &= ~4
                v.period = unit.period - 0x10000 if unit.period > 0x7FFF else unit.period
                v.volume = (unit.output_volume >> 8) & 0xFF
                if unit.len_once:
                    # setChannelData
                    v.data, v.length, v.offset = unit.data, unit.len_once, 0
                    v.data_repeat, v.length_repeat = unit.data_repeat, unit.len_repeat
                elif unit.len_repeat:
                    v.data_repeat = unit.data_repeat
                    v.length_repeat = 2 * unit.len_repeat
            elif unit.transpose_data is not None or unit.level_data is not None:
                v.period = unit.period - 0x10000 if unit.period > 0x7FFF else unit.period
                v.volume = (unit.output_volume >> 8) & 0xFF

    # -- Paula --
    def render(self, n_blocks: int = 1, stereo: bool = True):
        """Run the driver for `n_blocks` interrupts; returns the samples
        (interleaved left/right if stereo). Paula::readBufferIntern."""
        out_l: list[float] = []
        out_r: list[float] = []
        for _ in range(n_blocks):
            self.interrupt()
            left = [0.0] * INT_SAMPLES
            right = [0.0] * INT_SAMPLES
            for v in self.voices:
                if v.data is None or v.period <= 0:
                    continue
                v.volume = min(0x40, v.volume)
                gl = v.volume * (255 - v.panning) / 128.0
                gr = v.volume * v.panning / 128.0
                step = int(self.scale / v.period * 65536)       # doubleToFrac
                if step <= 0:
                    continue
                need = INT_SAMPLES
                pos = self._mix(v, left, right, 0, need, step, gl, gr)
                need -= pos
                if v.offset >= v.length << 16:
                    v.offset -= v.length << 16
                    v.data, v.length = v.data_repeat, v.length_repeat
                if need > 0 and v.length > 2 and v.data is not None:
                    while need > 0:
                        m = self._mix(v, left, right, pos, need, step, gl, gr)
                        pos += m
                        need -= m
                        if v.offset >= v.length << 16:
                            v.offset -= v.length << 16
            out_l += left
            out_r += right
        return self._filter_out(out_l, out_r, stereo)

    @staticmethod
    def _mix(v, left, right, pos, need, step, gl, gr) -> int:
        """mixBuffer: samples from the voice until `need` are made or the
        sample (part) ends; returns how many were made. Positions are
        16.16 fixed point, as Paula's."""
        buf, start = v.data
        end = min(v.length, len(buf) - start) << 16
        off = v.offset
        if off >= end:
            if end < v.length << 16:
                v.offset = max(off, v.length << 16)   # (the sample data ran short)
            return 0
        m = min(need, -(-(end - off) // step))
        if gl or gr:
            base = start
            vals = [buf[base + ((off + k * step) >> 16)] for k in range(m)]
            for k, s in enumerate(vals, pos):
                left[k] += s * gl
                right[k] += s * gr
        v.offset = off + m * step
        if v.offset >= end and end < v.length << 16:
            v.offset = v.length << 16
        return m

    def _filter_out(self, left, right, stereo):
        a = self.a0
        b = 1 - a
        res = []
        for ch, data in enumerate((left, right)):
            s1, s2, s3 = self.filt[ch]
            out = [0] * len(data)
            for k, x in enumerate(data):
                s1 = a * x + b * s1
                s2 = a * s1 + b * s2
                s3 = a * s2 + b * s3
                out[k] = s3
            self.filt[ch] = [s1, s2, s3]
            res.append(out)
        if stereo:
            inter = [0] * (2 * len(left))
            inter[0::2] = [max(-32768, min(32767, int(x))) for x in res[0]]
            inter[1::2] = [max(-32768, min(32767, int(x))) for x in res[1]]
            return inter
        return [max(-32768, min(32767, int(l + r) // 2)) for l, r in zip(*res)]

    def busy(self) -> bool:
        return bool(self.bank.playing) or any(c is not None for c in self.channels) \
            or any(v.data is not None for v in self.voices)


# --- What the game uses ---------------------------------------------------------------------------

class SongPlayer:
    """A song being rendered (for audio.py's music stream)."""
    stereo = True

    def __init__(self, files: list[bytes], song: str):
        self.drv = Driver()
        for data in files:
            self.drv.bank.load_file(data)
        self.ok = self.drv.bank.get(song, restart=True) is not None
        self.blocks = 0

    def next_chunk(self, seconds: float = 0.5):
        """The next stretch of samples, or None once the song has ended."""
        if not self.ok or (self.blocks > 2 and not self.drv.busy()):
            return None
        n = max(1, int(seconds * 50))
        self.blocks += n
        return self.drv.render(n)


def render_effect(res: Resource, max_seconds: float = 8.0) -> list[int]:
    """A sound effect on its own (mono), from start to end."""
    drv = Driver()
    if res.kind == TYPE_SMUS:                  # a song (EOB2's themes): from its start, at its tempo (bank.link)
        res.prepare()
        drv.sync_song(res)
    res.playing = True
    drv.bank.playing.append(res)
    out = []
    try:
        for _ in range(int(max_seconds * 50)):
            out += drv.render(1, stereo=False)
            if not drv.busy():
                break
    finally:
        drv.bank.playing.clear()
        res.playing = False
    while out and -4 < out[-1] < 4:
        out.pop()
    return out


class AmigaSound:
    """The game's side of SoundAmiga_EoB: the sound sets, the level sounds,
    and sound numbers to the samples to play."""

    def __init__(self, read_file):
        self.read_file = read_file             # name -> bytes | None
        self.bank = Bank()
        self.set = None
        self.level = -1
        self.cache: dict[int, tuple] = {}         # id(resource) -> (resource, samples)
        self.files: dict[str, bytes] = {}
        self.sub = 0
        self.map: list[str] | None = None        # (trilogy build) EOB2: _amigaSoundMap, changed by levels
        self.cur_file = -1                       # (EOB2) _amigaCurSoundFile
        self.cur_index = 0                       # (EOB2) _amigaCurSoundIndex
        self.extra = None                        # (our addition) the in-game banks, for substitutes

    @staticmethod
    def available(read_file) -> bool:
        return not AmigaSound.missing(read_file)

    @staticmethod
    def missing(read_file) -> list:
        """The Amiga sound's files that aren't there (none: it can be used)."""
        t = _t()
        return [f for f in t.sets["ingame"] + t.sets["intro"] if read_file(f) is None]

    def _file(self, name: str) -> bytes | None:
        if name not in self.files:
            raw = self.read_file(name)
            try:
                self.files[name] = unpack_container(bytes(raw)) if raw else None
            except Exception as exc:                     # a damaged file: no sound from it
                print(f"[audio] {name}: {exc}")
                self.files[name] = None
        return self.files[name]

    def _load(self, name: str) -> None:
        data = self._file(name)
        if data:
            self.bank.load_file(data)

    def select_set(self, name: str) -> None:
        """selectAudioResourceSet."""
        if name == self.set:
            return
        self.bank.flush()
        self.cache.clear()
        for f in _t().sets.get(name, ()):
            self._load(f)
        self.set = name
        self.level = -1
        # (trilogy build) EOB2's level state starts over with the set's resources (our fix:
        # ScummVM keeps _amigaCurSoundFile across the flush, so a save loaded on the level
        # group it left would lack the NPC themes)
        self.map = list(_t().sound_map)
        self.cur_file, self.cur_index, self.sub = -1, 0, 0

    def context(self) -> str:
        """(trilogy build) Where the sound is asked for, for the substitutes:
        "intro", "finale", or "L<level>[a]" in play."""
        if self.set != "ingame":
            return self.set or ""
        return f"L{self.level}{'a' if self.sub else ''}"

    def named_effect(self, name: str, volume: int = 0xFF):
        """(trilogy build, our addition) A substitute's samples: a sample of the
        loaded set, "@N" (what slot N holds now), or one of the in-game banks
        (loaded on the side for the intro and finale, which have none)."""
        if not name:                               # ("" = quiet on purpose)
            return None
        if name.startswith("@"):
            name = self.slots()[int(name[1:])]
            if not name or name == "x":
                return None
        res = self._lookup(self.bank, name, volume)
        if res is None:
            if self.extra is None:
                self.extra = Bank()
                for f in _t().sets.get("ingame", ()):
                    data = self._file(f)
                    if data:
                        self.extra.load_file(data)
            res = self._lookup(self.extra, name, volume)
            if res is not None:
                res.playing = False
                if res in self.extra.playing:
                    self.extra.playing.remove(res)
                    self.extra.storage.insert(0, res)
                entry = self.cache.get(id(res))
                if entry is None or entry[0] is not res:
                    entry = self.cache[id(res)] = (res, render_effect(res))
                return entry[1]
            return None
        return self._render(res)

    def _lookup(self, bank, name: str, volume: int, suffix: str | None = None):
        """playSoundEffect's search: name + suffix at full volume, else
        name + volume (1-4), else the bare name."""
        res = None
        if volume == 255:
            res = bank.get(name + (suffix if suffix is not None else _t().effect_suffix), restart=True)
            if res is None:
                volume = 1
        if res is None:
            wanted = f"{name}{volume}" if 0 < volume < 5 else name
            res = bank.get(wanted, restart=True)
            if res is None:
                res = bank.get(name, restart=True)
        return res

    def slots(self) -> tuple:
        """(trilogy build) The sound map now (EOB2's changes with the level)."""
        return tuple(self.map if self.map is not None else _t().sound_map)

    def fades(self, track: int) -> bool:
        """(trilogy build) EOB2's sound 2 is beginFadeOut(60), not an effect."""
        return _t().level_loader == "eob2" and track == 2

    def load_level(self, level: int, sub: int = 0) -> None:
        """snd_loadAmigaSounds (EOB1's; EOB2's: _load_level_eob2)."""
        if _t().level_loader == "eob2":
            if self.set != "ingame" or (level, sub) == (self.level, self.sub):
                return
            self._load_level_eob2(level, sub)
            self.level, self.sub = level, sub
            return
        if self.set != "ingame" or level == self.level:
            return
        old = self.level
        if old != -1:
            self.bank.release(f"L{old}M1A1")
            self.bank.release(f"L{old}M2A1")
            for i in range(1, 5):
                self.bank.release(f"L{old}M1M{i}")
                self.bank.release(f"L{old}M2M{i}")
            for i in range(2):
                for table in (_t().level_sounds_1, _t().level_sounds_2):
                    if table[old * 2 + i]:
                        self.bank.release(table[old * 2 + i])
        for i in range(2):
            for table in (_t().level_sounds_1, _t().level_sounds_2):
                if table[level * 2 + i]:
                    self._load(table[level * 2 + i].upper() + ".CPS")
        self._load(f"LEVELSAM{level}.CPS")
        self.level = level

    def _load_level_eob2(self, level: int, sub: int) -> None:
        """(trilogy build) DarkMoonEngine::snd_loadAmigaSounds (darkmoon.cpp:621-700)."""
        t = _t()
        m = self.map
        s8 = lambda v: v - 256 if v > 127 else v
        index1 = t.sound_index_1
        file_num = t.sound_index_2[level]
        if file_num != self.cur_file:              # the level group's NPC themes, 52-67
            for i in range(52, 68):
                if m[i]:
                    self.bank.release(m[i])
                    m[i] = ""
            self._load(t.out_files[file_num])
            self.cur_file = file_num
            cnt = i = 0
            while i < file_num + 1:
                if not t.map_extra[cnt]:
                    i += 1
                cnt += 1
            for i in range(52, 68):
                if not t.map_extra[cnt]:
                    m[i] = ""
                    break
                m[i] = t.map_extra[cnt]
                cnt += 1
        if level == 10 or (level == 8 and sub):
            return
        idx = i = 0
        while i != level:
            if s8(index1[idx]) == -1:
                i += 1
            idx += 1
        if sub:
            idx += 4
        cur = self.cur_index
        if cur:                                    # what the level before loaded
            for i in range(4):
                vc, vn = s8(index1[cur + i]), s8(index1[idx + i])
                if vc < 0:
                    continue
                if i < 2:
                    for ii in range(1, 5):
                        self.bank.release(f"{t.level_sounds_2[vc]}{ii}")
                else:
                    if vc != vn:
                        self.bank.release(f"{t.level_sounds_1[vc]}.SAM")
                    self.bank.release(f"{t.level_sounds_2[vc]}1")
        for i in range(4):
            vc = s8(index1[cur + i]) if cur else -5
            vn = s8(index1[idx + i])
            if vn >= 0 and vn != vc:
                if i < 2 and vc >= 0 and cur:
                    self.bank.release(f"{t.level_sounds_1[s8(index1[cur])]}.SAM")
                self._load(f"{t.level_sounds_1[vn]}.CPS".upper())
                m[36 + i] = t.level_sounds_2[vn]
            elif vn == -2:
                m[36 + i] = ""
            elif vn == -3:
                m[36 + i] = m[35 + i]
        self._load(f"LEVEL{level}A.SAM" if sub else f"LEVEL{level}.SAM")
        self.cur_index = idx

    def song_files(self, track: int):
        """The files to render a song from, and its name (or None)."""
        song = _t().songs.get((self.set, track))
        if song is None:
            return None
        return [d for d in (self._file(f) for f in _t().sets[self.set]) if d], song

    def effect(self, track: int, volume: int = 0xFF):
        """SoundAmiga_EoB::playSoundEffect: the samples for a sound number
        (mono), or None."""
        t = _t()
        if t.level_loader == "eob2" and self.set == "intro" and track == 14:
            return self._render(self.bank.get("TELEPORT.SAM", restart=True))   # playSoundEffect, EOB2
        sound_map = self.map if self.map is not None else t.sound_map
        if self.set != "ingame" or not 0 <= track < len(sound_map) or self.fades(track):
            return None
        name = sound_map[track]
        if not name:
            return None
        # (trilogy build) EOB2: ".SAM", and ".SMUS" for the NPC themes (52-67)
        suffix = ".SMUS" if t.level_loader == "eob2" and 51 < track < 68 else t.effect_suffix
        return self._render(self._lookup(self.bank, name, volume, suffix))

    def _render(self, res):
        if res is None:
            return None
        # (it would start on the next interrupt and go back to storage)
        if res in self.bank.playing:
            self.bank.playing.remove(res)
            res.playing = False
            self.bank.storage.insert(0, res)
        # (the cache keeps the resource too, so its id can't be reused)
        entry = self.cache.get(id(res))
        if entry is None or entry[0] is not res:
            # (an NPC theme is a short song: longer than an effect)
            entry = self.cache[id(res)] = (res, render_effect(res, 60.0 if res.kind == TYPE_SMUS else 8.0))
        return entry[1]


def encounter_melodies(t, level: int) -> dict:
    """(trilogy build, our addition) EOB2's encounter melodies on a level: sound slot
    (52-67) -> its name in the level group's .OUT file, as snd_loadAmigaSounds lays them
    out ("x", a slot the original leaves empty, left out). EOB1: none."""
    if not t.map_extra or not 0 <= level < len(t.sound_index_2):
        return {}
    file_num = t.sound_index_2[level]
    cnt = i = 0
    while i < file_num + 1:
        if not t.map_extra[cnt]:
            i += 1
        cnt += 1
    out = {}
    for slot in range(52, 68):
        name = t.map_extra[cnt] if cnt < len(t.map_extra) else ""
        if not name:
            break
        if name != "x":
            out[slot] = name
        cnt += 1
    return out
