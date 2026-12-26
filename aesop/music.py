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
aesop.music - an XMIDI song played through AIL's AdLib driver on our OPL2 chip
(EOB3 step E3-5): a Stream renders as many samples as asked, keeping its place,
its FOR/NEXT loops and its sounding notes (each note-on ends after its duration).
"""
from __future__ import annotations

import array

import opl
from aesop.miles_adlib import Driver
from aesop.xmidi import parse, TICKS_PER_SECOND

RATE = 44100
TAIL_SECONDS = 1.5             # after the last event: the notes' release
CC_FOR, CC_NEXT = 116, 117


class Stream:
    def __init__(self, data: bytes, timbres, rate: int = RATE, volume: int = 100) -> None:
        self.song = parse(data)[0]
        self.rate = rate
        self.chip = opl.OPL(rate)
        self.driver = Driver(self.chip, timbres)
        self.driver.set_volume(volume)
        self.events = self.song.events
        self.i = 0
        self.wait = self.events[0].delta if self.events else 0
        self.tick = 0
        self.notes: list[tuple[int, int, int]] = []        # (end tick, channel, note)
        self.loops: list[list[int]] = []                   # [index after FOR, count left]
        self.ended = not self.events
        self.tail = int(TAIL_SECONDS * TICKS_PER_SECOND)
        self.finished = False
        self._acc = 0

    def _events_now(self) -> None:
        ev = self.events
        drv = self.driver
        while not self.ended and self.wait <= 0:
            e = ev[self.i]
            self.i += 1
            hi = e.status & 0xF0
            if e.meta == 0x2F:
                self.ended = True
                break
            if hi == 0x90:
                drv.send(e.status, e.d1, e.d2)
                if e.d2:
                    self.notes.append((self.tick + e.duration, e.status & 0x0F, e.d1))
            elif hi == 0xB0 and e.d1 == CC_FOR:
                self.loops.append([self.i, e.d2])
            elif hi == 0xB0 and e.d1 == CC_NEXT:
                if self.loops and e.d2 >= 64:
                    top = self.loops[-1]
                    if top[1] == 0:                           # forever
                        self.i = top[0]
                    else:
                        top[1] -= 1
                        if top[1] == 0:
                            self.loops.pop()
                        else:
                            self.i = top[0]
                elif self.loops:
                    self.loops.pop()
            elif e.status < 0xF0:
                drv.send(e.status, e.d1, e.d2)
            if self.i >= len(ev):
                self.ended = True
                break
            self.wait = ev[self.i].delta

    def _tick(self) -> None:
        if self.notes:
            still = []
            for end, ch, note in self.notes:
                if end <= self.tick:
                    self.driver.note_off(ch, note)
                else:
                    still.append((end, ch, note))
            self.notes = still
        self._events_now()
        self.tick += 1
        self.wait -= 1
        if self.ended and not self.notes:
            self.tail -= 1
            if self.tail <= 0:
                self.finished = True

    def render(self, n: int) -> array.array:
        """Up to n more samples (fewer, or none, once the song has finished)."""
        out = array.array("h")
        while len(out) < n and not self.finished:
            self._tick()
            self._acc += self.rate
            k = self._acc // TICKS_PER_SECOND
            self._acc -= k * TICKS_PER_SECOND
            out.extend(self.chip.render(k))
        return out

    def stop(self) -> None:
        self.driver.all_off()
        self.finished = True
