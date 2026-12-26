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
aesop.sound - AESOP's digital sound bank (EOB3 step E3-5), after SOUND32.C as
Thirdeye runtime/sound.cpp reads it (github.com/psi29a/thirdeye, GPLv3).

The scripts load banks of clips - raw 8-bit unsigned mono PCM at 8 kHz, one per
EYE.RES resource - with load_sound_block(first, last, table): the table (in the
calling code) is a NUL-terminated list of 32-bit resource numbers; the COMMON
bank (first == 0) fills indexes 0-49, a LEVEL bank 50 on. sound_effect(index)
plays one.
"""
from __future__ import annotations

import struct

COMMON_BASE, LEVEL_BASE = 0, 50
CLIP_RATE = 8000
VOICES = 4                     # the original's physical channels: more at once are dropped


def to_pcm16(clip: bytes, rate_in: int = CLIP_RATE, rate_out: int = 44100, channels: int = 1) -> bytes:
    """Unsigned 8-bit mono -> signed 16-bit little-endian at rate_out (nearest sample),
    each sample repeated for `channels`."""
    if not clip:
        return b""
    n_out = len(clip) * rate_out // rate_in
    pack = struct.Struct("<h").pack
    table = [pack((b - 128) << 8) * channels for b in range(256)]
    return b"".join(table[clip[i * rate_in // rate_out]] for i in range(n_out))


class SoundBank:
    def __init__(self, res) -> None:
        self.res = res
        self.clips: dict[int, bytes] = {}

    def load_block(self, first: int, numbers) -> int:
        """Load the clips of `numbers` (resource numbers) into the COMMON or LEVEL segment,
        clearing only that segment; a missing resource keeps its index (empty)."""
        base = COMMON_BASE if first == 0 else LEVEL_BASE
        end = LEVEL_BASE if base == COMMON_BASE else 1 << 30
        for k in [k for k in self.clips if base <= k < end]:
            del self.clips[k]
        loaded = 0
        for i, num in enumerate(numbers):
            try:
                self.clips[base + i] = self.res.entry(num & 0xFFFF).data
                loaded += 1
            except (KeyError, IndexError):
                pass
        return loaded

    def clip(self, index: int) -> bytes | None:
        c = self.clips.get(index)
        return c if c else None
