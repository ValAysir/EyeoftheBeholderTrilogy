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
pak.py - Reader for Westwood .PAK archives (Eye of the Beholder 1, PC).

EOB1 ships its data inside EYE.PAK and EOBDATA1-6.PAK. No unpacking step is
needed: the game reads files straight out of the archives through PakLibrary.
An optional command line also extracts them to disk for inspection.

------------------------------------------------------------------------------
PAK format (little-endian)
------------------------------------------------------------------------------
The file starts with a directory, a list of entries:
    u32   offset of this file's data from the start of the archive
    char  filename, NUL-terminated (DOS 8.3, upper case)
The directory ends when the next offset is 0 or equals the archive size
(some archives end with an offset and an empty name). Each file's data runs
from its offset to the next entry's offset (or the end of the archive).
------------------------------------------------------------------------------

Usage:
    python pak.py list    path/to/EYE              # list contents of every PAK
    python pak.py extract path/to/EYE  out_dir     # unpack everything
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path


class PakArchive:
    """One .PAK file, read fully into memory (they are all small)."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        self.entries: dict[str, tuple[int, int]] = {}  # NAME -> (offset, size)
        self._read_directory()

    def _read_directory(self) -> None:
        data, size = self.data, len(self.data)
        pos = 0
        names_offsets: list[tuple[str, int]] = []
        while pos + 4 <= size:
            (offset,) = struct.unpack_from("<I", data, pos)
            pos += 4
            if offset == 0 or offset >= size:
                break
            end = data.index(b"\0", pos)
            name = data[pos:end].decode("ascii", "replace").upper()
            pos = end + 1
            if not name:
                break
            names_offsets.append((name, offset))
            # The directory can't extend past the first file's data.
            if pos >= names_offsets[0][1]:
                break

        for i, (name, offset) in enumerate(names_offsets):
            nxt = names_offsets[i + 1][1] if i + 1 < len(names_offsets) else size
            self.entries[name] = (offset, nxt - offset)

    def names(self) -> list[str]:
        return list(self.entries)

    def read(self, name: str) -> bytes:
        offset, size = self.entries[name.upper()]
        return self.data[offset:offset + size]


class PakLibrary:
    """All PAK archives in a game folder, plus any loose files next to them.

    Loose files take priority, so you can drop a modified LEVEL1.MAZ into the
    folder to override the archived one (the original engine works the same way).
    """

    def __init__(self, game_dir: str | Path):
        self.game_dir = Path(game_dir)
        self.archives: list[PakArchive] = []
        self.loose: dict[str, Path] = {}
        if not self.game_dir.is_dir():
            raise FileNotFoundError(f"Game folder not found: {self.game_dir}")
        for p in sorted(self.game_dir.iterdir()):
            if not p.is_file():
                continue
            if p.suffix.upper() == ".PAK":
                self.archives.append(PakArchive(p))
            else:
                self.loose[p.name.upper()] = p

    def has(self, name: str) -> bool:
        name = name.upper()
        return name in self.loose or any(name in a.entries for a in self.archives)

    def read(self, name: str) -> bytes:
        name = name.upper()
        if name in self.loose:
            return self.loose[name].read_bytes()
        for archive in self.archives:
            if name in archive.entries:
                return archive.read(name)
        raise FileNotFoundError(f"{name} not found in {self.game_dir}")

    def where(self, name: str) -> str:
        """Which archive (or loose file) a name comes from, for debugging."""
        name = name.upper()
        if name in self.loose:
            return "loose file"
        for archive in self.archives:
            if name in archive.entries:
                return archive.path.name
        return "missing"


def _main(argv: list[str]) -> None:
    if len(argv) < 2 or argv[0] not in ("list", "extract"):
        print(__doc__)
        return
    lib = PakLibrary(argv[1])
    if argv[0] == "list":
        for archive in lib.archives:
            print(f"{archive.path.name}: {len(archive.entries)} files")
            for name, (_off, size) in archive.entries.items():
                print(f"    {name:<14}{size:>8}")
    else:
        out = Path(argv[2] if len(argv) > 2 else "extracted")
        out.mkdir(parents=True, exist_ok=True)
        count = 0
        for archive in lib.archives:
            for name in archive.names():
                (out / name).write_bytes(archive.read(name))
                count += 1
        print(f"Extracted {count} files to {out}")


if __name__ == "__main__":
    _main(sys.argv[1:])
