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
aesop.res - an AESOP resource file (EYE.RES): its directory, its entries, and the
five special name tables. Ported from Thirdeye resources/res.cpp
(github.com/psi29a/thirdeye, GPLv3) and DAESOP's dictionary reader.

    res = ResFile("EYE.RES")
    res.entry(res.find("start")).data      # a resource's bytes
    res.message_names[250]                 # "enter game"

Layout: a 40-byte header ("AESOP/16 V1.00"), then a chain of directory blocks,
each {u32 next, u8 attributes[128], u32 entry offsets[128]}; entry number =
block * 128 + slot. Each entry is a 12-byte header {u32 time, u32 attributes,
u32 size} and its data. Entries 0-4 are dictionaries: u16 bucket count, u32
bucket offsets (from the dictionary's start, 0 = empty), each bucket a list of
{u16 length, bytes incl. NUL} key/value pairs ending with a 0 length.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

SIGNATURE = b"AESOP/16 V1.00\x00"
HEADER = struct.Struct("<16sIIIII")
BLOCK_ITEMS = 128
BLOCK_SIZE = 4 + BLOCK_ITEMS + 4 * BLOCK_ITEMS
SPECIAL_NAMES = ("Special table 0: Resource names", "Special table 1", "Special table 2",
                 "Special table 3: Low level functions", "Special table 4: Message names")


class ResError(Exception):
    """The file isn't a readable AESOP resource file."""


@dataclass(frozen=True)
class Entry:
    num: int
    name: str
    attributes: int
    size: int
    data: bytes


class ResFile:
    def __init__(self, path) -> None:
        self.path = Path(path)
        self._patched: dict[int, bytes] = {}      # (Portraits) resources replaced in memory
        try:
            self._raw = self.path.read_bytes()
        except OSError as err:
            raise ResError(f"{self.path}: can't read it ({err.strerror or err})") from err
        try:
            self._read()
        except ResError:
            raise
        except (struct.error, IndexError, UnicodeDecodeError, ValueError) as err:
            raise ResError(f"{self.path}: damaged AESOP resource file ({err})") from err

    # ---- reading ----
    def _read(self) -> None:
        raw = self._raw
        if len(raw) < HEADER.size or raw[:15] != SIGNATURE:
            raise ResError(f"{self.path}: not an AESOP resource file")
        _sig, _size, _lost, first, _created, _modified = HEADER.unpack_from(raw, 0)
        self._offsets: dict[int, int] = {}
        block, nblocks, seen = first, 0, set()
        while block:
            if block in seen or block + BLOCK_SIZE > len(raw):
                raise ResError(f"{self.path}: damaged directory (block at {block})")
            seen.add(block)
            nxt = struct.unpack_from("<I", raw, block)[0]
            for slot, off in enumerate(struct.unpack_from(f"<{BLOCK_ITEMS}I", raw, block + 4 + BLOCK_ITEMS)):
                if off:
                    if off + 12 > len(raw):
                        raise ResError(f"{self.path}: damaged entry {nblocks * BLOCK_ITEMS + slot}")
                    self._offsets[nblocks * BLOCK_ITEMS + slot] = off
            nblocks += 1
            block = nxt
        self.dir_blocks = nblocks
        if any(n not in self._offsets for n in range(5)):
            raise ResError(f"{self.path}: the name tables are missing")
        names = self._dictionary(0)
        self._by_name = {k: int(v) for k, v in names}
        self._names = {n: SPECIAL_NAMES[n] for n in range(5)}
        for k, v in names:
            self._names[int(v)] = k
        # runtime function name -> its number; send_message/pass_message have none (-1): the
        # interpreter does them itself
        self.runtime_functions: dict[str, int] = {k.removeprefix("C:"): int(v) if v else -1
                                                  for k, v in self._dictionary(3)}
        self.message_names: dict[int, str] = {int(v): k for k, v in self._dictionary(4)}
        self.sources = dict(self._dictionary(2))       # resource name -> original source file

    def _header(self, num: int) -> tuple[int, int, int]:
        off = self._offsets[num]
        _time, attributes, size = struct.unpack_from("<III", self._raw, off)
        if off + 12 + size > len(self._raw):
            raise ResError(f"{self.path}: entry {num} runs past the end of the file")
        return off + 12, attributes, size

    def dictionary(self, num: int) -> list[tuple[str, str]]:
        """A dictionary resource's key/value pairs (tables 0-4, the .IMPT/.EXPT of code)."""
        return self._dictionary(num)

    def _dictionary(self, num: int) -> list[tuple[str, str]]:
        start, _attr, size = self._header(num)
        raw = self._raw
        buckets = struct.unpack_from("<H", raw, start)[0]
        pairs: list[tuple[str, str]] = []
        for i in range(buckets):
            rel = struct.unpack_from("<I", raw, start + 2 + 4 * i)[0]
            if not rel:
                continue
            p, strings = start + rel, []
            while True:
                n = struct.unpack_from("<H", raw, p)[0]
                p += 2
                if not n:
                    break
                strings.append(raw[p:p + n].split(b"\0", 1)[0].decode("latin-1"))
                p += n
            pairs.extend(zip(strings[0::2], strings[1::2]))
        return pairs

    # ---- the public view ----
    @property
    def count(self) -> int:
        return len(self._offsets)

    def numbers(self) -> list[int]:
        return sorted(self._offsets)

    def find(self, name: str) -> int | None:
        return self._by_name.get(name)

    def name(self, num: int) -> str:
        return self._names.get(num, "")

    def entry(self, num: int) -> Entry:
        if num not in self._offsets:
            raise KeyError(num)
        start, attributes, size = self._header(num)
        if num in self._patched:
            data = self._patched[num]
            return Entry(num, self._names.get(num, ""), attributes, len(data), data)
        return Entry(num, self._names.get(num, ""), attributes, size, self._raw[start:start + size])

    def patch(self, num: int, data: bytes) -> None:
        """Replace resource `num`'s bytes for this run (the file is never written)."""
        self.entry(num)
        self._patched[num] = bytes(data)

    def data(self, name: str) -> bytes:
        num = self.find(name)
        if num is None:
            raise KeyError(name)
        return self.entry(num).data

    def code_objects(self) -> list[str]:
        """The names of the code resources (each has a <name>.IMPT import table)."""
        return sorted(n[:-5] for n in self._by_name if n.endswith(".IMPT") and n[:-5] in self._by_name)
