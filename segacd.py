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
segacd.py - EOB1's Sega CD music (our addition; the launcher's Music: Sega CD).

The Sega CD version's music is plain CD audio. It's played here from the player's own copy of the
US disc - its .cue file and its .bin tracks, in a "segacd" folder beside EOB1's files (or one folder
down) - straight from the .bin files: nothing is converted or copied. A track is handed to
Pygame's music player as a WAV stream (CD audio: 44.1 kHz, 16-bit, stereo, little-endian), from
its INDEX 01 (the 2-second pregap left out).

Which track plays when is ScummVM's (kyra: snd_playLevelScore, snd_updateLevelScore, the camp,
character creation, the title): see SegaCDMusic. The Sega CD intro and ending are films with
their own soundtrack timed to their pictures; under our PC intro the title track plays, and the
ending keeps the original's music.
"""

from __future__ import annotations

import io
import re
import struct
from pathlib import Path

FOLDER = "segacd"
SECTOR = 2352
RATE, CHANNELS, BITS = 44100, 2, 16

# the levels' tracks (snd_playLevelScore's table, by level number)
LEVEL_TRACKS = (7, 7, 7, 7, 6, 6, 6, 4, 4, 4, 5, 5, 10)
CUE_TRACKS = {"title": 2, "story": 2, "credits": 2, "waterdeep": 2, "chargen": 8, "camp": 11}
LOOPING = ("chargen", "camp")
DWARVES_LEVEL, DWARVES_TRACK = 5, 12           # snd_updateLevelScore: level 5's dwarves


def find_disc(data_dir) -> Path | None:
    """The .cue file in <data_dir>/segacd (any case) or a folder inside it; None if there's none.
    With more than one, the one named USA."""
    if not data_dir:
        return None
    base = Path(data_dir)
    try:
        folder = next((p for p in base.iterdir() if p.is_dir() and p.name.lower() == FOLDER), None)
    except OSError:
        return None
    if folder is None:
        return None
    cues = sorted(p for p in folder.glob("*.cue")) + sorted(folder.glob("*/*.cue"))
    if not cues:
        return None
    return next((c for c in cues if "usa" in c.name.lower()), cues[0])


class _Track:
    def __init__(self, path: Path, offset: int, size: int):
        self.path, self.offset, self.size = path, offset, size


class Disc:
    """A .cue sheet's audio tracks: number -> (its .bin, where INDEX 01 starts, its size); and the
    data track (the first non-audio one: the disc's files), as data_path / data_offset / data_sector."""

    def __init__(self, cue):
        self.cue = Path(cue)
        self.tracks: dict[int, _Track] = {}
        self.data_path: Path | None = None
        self.data_offset = 0
        self.data_sector = SECTOR
        current_file, number, audio, mode = None, None, False, ""
        for line in self.cue.read_text(errors="replace").splitlines():
            line = line.strip()
            m = re.match(r'FILE\s+"(.+)"\s+\S+', line, re.I)
            if m:
                current_file = self.cue.parent / m.group(1)
                continue
            m = re.match(r"TRACK\s+(\d+)\s+(\S+)", line, re.I)
            if m:
                number, audio, mode = int(m.group(1)), m.group(2).upper() == "AUDIO", m.group(2).upper()
                continue
            m = re.match(r"INDEX\s+01\s+(\d+):(\d+):(\d+)", line, re.I)
            if m and not audio and current_file is not None and current_file.is_file() and self.data_path is None:
                mm, ss, ff = (int(v) for v in m.groups())
                self.data_sector = 2048 if mode.endswith("/2048") else SECTOR
                self.data_offset = ((mm * 60 + ss) * 75 + ff) * self.data_sector
                self.data_path = current_file
            if m and audio and current_file is not None and current_file.is_file():
                mm, ss, ff = (int(v) for v in m.groups())
                offset = ((mm * 60 + ss) * 75 + ff) * SECTOR
                size = max(0, current_file.stat().st_size - offset) & ~3
                self.tracks[number] = _Track(current_file, offset, size)


# --- The disc's files (ISO9660 on the data track) ---------------------------------------------------

def _sector(fh, disc, n: int) -> bytes:
    """The 2048 data bytes of logical sector n of the data track."""
    fh.seek(disc.data_offset + n * disc.data_sector + (16 if disc.data_sector == SECTOR else 0))
    return fh.read(2048)


def _records(block: bytes):
    """The (name, lba, size, is_dir) of each directory record in a block of a directory."""
    pos = 0
    while pos < len(block):
        n = block[pos]
        if n == 0:                                   # (records don't cross sectors: skip to the next)
            pos = (pos // 2048 + 1) * 2048
            continue
        rec = block[pos:pos + n]
        pos += n
        if len(rec) < 34:
            continue
        lba, size = struct.unpack_from("<I", rec, 2)[0], struct.unpack_from("<I", rec, 10)[0]
        name = rec[33:33 + rec[32]]
        if name in (b"\0", b"\1"):
            continue
        yield (name.decode("latin-1").split(";")[0].rstrip(".").upper(), lba, size, bool(rec[25] & 2))


def read_file(disc: Disc, name: str) -> bytes | None:
    """A file from the disc's root folder (or one folder down), or None. (Not found, no data track,
    or not an ISO9660 disc: None.)"""
    if disc.data_path is None:
        return None
    want = name.upper()
    try:
        with open(disc.data_path, "rb") as fh:
            pvd = _sector(fh, disc, 16)
            if pvd[1:6] != b"CD001":
                return None
            root_lba, root_size = struct.unpack_from("<I", pvd, 156 + 2)[0], struct.unpack_from("<I", pvd, 156 + 10)[0]

            def listing(lba, size):
                return b"".join(_sector(fh, disc, lba + i) for i in range((size + 2047) // 2048))[:size]

            folders = [(root_lba, root_size)]
            for lba, size in folders:
                for nm, flba, fsize, is_dir in _records(listing(lba, size)):
                    if is_dir and len(folders) < 16:
                        folders.append((flba, fsize))
                    elif not is_dir and nm == want:
                        return b"".join(_sector(fh, disc, flba + i) for i in range((fsize + 2047) // 2048))[:fsize]
    except (OSError, struct.error):
        return None
    return None


# --- The faces (FACE and the palettes in MPROG) -----------------------------------------------------

FACE_COUNT = 53                       # 0-43 the player faces, 44-52 EOB1's NPCs Anya..Keirgar (faces.py's pool)
FACE_PALETTE = 7                      # the HUD's face palette (ScummVM: sega_selectPalette(7, 3))
PALETTE_TABLE, PALETTE_COUNT = 0x3E2C, 60     # in MPROG (US disc): 16 big-endian words each


class Faces:
    """The disc's faces: `pictures` - 32x32 colour indices (1024 bytes, rows), `palette` - 16 (r, g, b)."""

    def __init__(self, pictures: list[bytes], palette: list[tuple]):
        self.pictures, self.palette = pictures, palette


def _decode_face(data: bytes) -> bytes:
    """A 32x32 sprite of 16 8x8 tiles of 4 bits a pixel, stored column by column."""
    out = bytearray(1024)
    for t in range(16):
        col, row = divmod(t, 4)
        base = t * 32
        for y in range(8):
            o = (row * 8 + y) * 32 + col * 8
            for x in range(4):
                b = data[base + y * 4 + x]
                out[o + x * 2], out[o + x * 2 + 1] = b >> 4, b & 15
    return bytes(out)


def faces(disc: Disc, palette: int = FACE_PALETTE) -> Faces | None:
    """The disc's faces, or None (no disc files, a different disc, a palette not in the table)."""
    if not 0 <= palette < PALETTE_COUNT:
        return None
    face, mprog = read_file(disc, "FACE"), read_file(disc, "MPROG")
    count = min(FACE_COUNT, len(face or b"") // 512)
    if not face or not mprog or count < 1:
        return None
    at = PALETTE_TABLE + palette * 32
    if len(mprog) < at + 32:
        return None
    words = struct.unpack_from(">16H", mprog, at)
    if any(w & 0xF111 for w in words):                # (not a palette: another version of the program)
        return None
    pal = [(((w >> 1) & 7) * 255 // 7, ((w >> 5) & 7) * 255 // 7, ((w >> 9) & 7) * 255 // 7) for w in words]
    return Faces([_decode_face(face[i * 512:(i + 1) * 512]) for i in range(count)], pal)


class _WavStream(io.RawIOBase):
    """A WAV file made of a header and a piece of a .bin file, read on demand."""

    def __init__(self, track: _Track):
        n = track.size
        self.header = (b"RIFF" + struct.pack("<I", 36 + n) + b"WAVEfmt "
                       + struct.pack("<IHHIIHH", 16, 1, CHANNELS, RATE, RATE * CHANNELS * BITS // 8,
                                     CHANNELS * BITS // 8, BITS)
                       + b"data" + struct.pack("<I", n))
        self.track = track
        self.length = len(self.header) + n
        self.pos = 0
        self.fh = open(track.path, "rb")

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=io.SEEK_SET):
        base = {io.SEEK_SET: 0, io.SEEK_CUR: self.pos, io.SEEK_END: self.length}[whence]
        self.pos = max(0, min(self.length, base + offset))
        return self.pos

    def readinto(self, buf):
        want = min(len(buf), self.length - self.pos)
        if want <= 0:
            return 0
        out = bytearray()
        h = len(self.header)
        if self.pos < h:
            part = self.header[self.pos:self.pos + want]
            out += part
        rest = want - len(out)
        if rest > 0:
            self.fh.seek(self.track.offset + self.pos + len(out) - h)
            out += self.fh.read(rest)
        buf[:len(out)] = out
        self.pos += len(out)
        return len(out)

    def close(self):
        try:
            self.fh.close()
        finally:
            super().close()


class CDTrack:
    """One of the disc's tracks as a music source (the jukebox opens it as a WAV stream: open_stream). Tracks
    are equal by disc and number, so asking for the one that's playing lets it go on."""

    def __init__(self, disc: Disc, number: int):
        self.disc, self.number = disc, number

    def __eq__(self, other):
        return isinstance(other, CDTrack) and other.disc.cue == self.disc.cue and other.number == self.number

    def __hash__(self):
        return hash((str(self.disc.cue), self.number))

    def __str__(self):
        return f"Sega CD track {self.number}"

    def open_stream(self):
        return _WavStream(self.disc.tracks[self.number])


class SegaCDMusic:
    """The jukebox's music source for Sega CD (MusicFiles' interface): (CDTrack, loops) or None."""

    follows_block = True               # (level 5's dwarves: the track changes as the party moves)

    def __init__(self, disc: Disc):
        self.disc = disc
        self.files = {f"track{n:02d}": n for n in disc.tracks}    # (how many: the startup line)

    def __bool__(self):
        return bool(self.disc.tracks)

    def _track(self, number, loops):
        return (CDTrack(self.disc, number), loops) if number in self.disc.tracks else None

    def find(self, names):
        return None                    # (EOB2's encounter melodies: not on this disc)

    def for_cue(self, cue: str):
        n = CUE_TRACKS.get(cue)
        return self._track(n, -1 if cue in LOOPING else 0) if n else None

    def for_level(self, number: int, boss: bool = False, block: int | None = None):
        if not 0 <= number < len(LEVEL_TRACKS):
            return None
        track = LEVEL_TRACKS[number]
        if number == DWARVES_LEVEL and block is not None:
            x, y = block & 0x1F, (block >> 5) & 0x1F
            inside = 14 <= x < 20 and 7 <= y < 15
            if (inside and (x, y) != (14, 14)) or (x, y) == (17, 6):
                track = DWARVES_TRACK
        return self._track(track, -1)
