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
aesop.xmidi - AIL's Extended MIDI (XMIDI) songs (EOB3 step E3-5), after ScummVM
audio/midiparser_xmidi.cpp (GPL).

    FORM XDIR (INFO: song count) + CAT XMID { FORM XMID { [TIMB] EVNT } ... }
    TIMB: u16 count, then (patch, bank) byte pairs - the timbres the song uses.
    EVNT: events at 120 ticks a second; a delta is a run of bytes < 0x80 added up;
    a note-on carries its duration (a MIDI variable-length number) instead of a
    note-off; controllers 116/117 are FOR/NEXT loops (FOR count 0: forever).
"""
from __future__ import annotations

import struct
from typing import NamedTuple

TICKS_PER_SECOND = 120


class XmidiError(Exception):
    pass


class Event(NamedTuple):
    delta: int
    status: int
    d1: int
    d2: int
    duration: int          # note-ons only
    meta: int              # 0xFF events: the meta type (0x2F: the end), else -1


class Song(NamedTuple):
    timbres: list          # [(bank, patch)]
    events: list           # [Event]
    length: int            # ticks of one pass, to the last note's end


def _chunks(d: bytes, p: int, end: int):
    while p + 8 <= end:
        cid = d[p:p + 4]
        size = struct.unpack_from(">I", d, p + 4)[0]
        yield cid, p + 8, size
        p += 8 + size + (size & 1)


def _vlq(e: bytes, p: int) -> tuple[int, int]:
    v = 0
    while True:
        if p >= len(e):
            raise XmidiError("variable-length number runs past the end")
        b = e[p]
        p += 1
        v = (v << 7) | (b & 0x7F)
        if not b & 0x80:
            return v, p


def _events(e: bytes) -> tuple[list, int]:
    out, p, tick, last = [], 0, 0, 0
    while p < len(e):
        delta = 0
        while p < len(e) and e[p] < 0x80:
            delta += e[p]
            p += 1
        if p >= len(e):
            break
        tick += delta
        st = e[p]
        p += 1
        hi = st >> 4
        dur, meta, d1, d2 = 0, -1, 0, 0
        if hi == 0x9:
            d1, d2 = e[p], e[p + 1]
            dur, p = _vlq(e, p + 2)
            dur = max(1, dur)
            last = max(last, tick + dur)
        elif hi in (0x8, 0xA, 0xB, 0xE):
            d1, d2 = e[p], e[p + 1]
            p += 2
        elif hi in (0xC, 0xD):
            d1 = e[p]
            p += 1
        elif st == 0xFF:
            meta = e[p]
            n, p = _vlq(e, p + 1)
            p += n
        elif st in (0xF0, 0xF7):
            n, p = _vlq(e, p)
            p += n
        else:
            raise XmidiError(f"event 0x{st:02x} at {p - 1}")
        out.append(Event(delta, st, d1, d2, dur, meta))
        if meta == 0x2F:
            break
    return out, max(tick, last)


def parse(data: bytes) -> list[Song]:
    if data[:4] != b"FORM" or len(data) < 12:
        raise XmidiError("not an XMIDI file")
    songs: list[Song] = []

    def walk(p: int, end: int) -> None:
        for cid, q, size in _chunks(data, p, end):
            if cid in (b"FORM", b"CAT "):
                kind = data[q:q + 4]
                if kind == b"XMID" and cid == b"FORM":
                    timbres, events, length = [], [], 0
                    for c2, q2, s2 in _chunks(data, q + 4, q + size):
                        if c2 == b"TIMB":
                            n = struct.unpack_from("<H", data, q2)[0]
                            timbres = [(data[q2 + 3 + 2 * i], data[q2 + 2 + 2 * i]) for i in range(n)]
                        elif c2 == b"EVNT":
                            events, length = _events(data[q2:q2 + s2])
                    songs.append(Song(timbres, events, length))
                else:
                    walk(q + 4, q + size)

    try:
        walk(0, len(data))
    except (IndexError, struct.error) as err:
        raise XmidiError(f"damaged XMIDI ({err})") from err
    if not songs:
        raise XmidiError("no XMID song in the file")
    return songs
