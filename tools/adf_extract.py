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

"""tools/adf_extract.py - read the files out of Amiga disk images (.adf) (our
addition: the trilogy build uses the Amiga versions' music, sound and
pictures). AmigaDOS OFS and FFS disks; damaged ones (a directory chain that
loops, a block number past the end) are read as far as they go, and what was
cut short is recorded, so a bad dump can't hang it.

    python tools/adf_extract.py OUT IMAGE...      (disks in order: disk 1 first)

A name found on two disks with different contents keeps the first and says so.
The Workbench folders (c, devs, fonts, l, libs, s), .info icons and Amiga
programs (the game, its installer, a cracker's intro) are left out.
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

BS = 512
ST_DIR, ST_FILE = 2, -3
SKIP_DIRS = {"c", "devs", "fonts", "l", "libs", "s"}
HUNK_HEADER = b"\x00\x00\x03\xf3"      # an Amiga program: not game data, left out


def _long(img: bytes, block: int, off: int) -> int:
    return struct.unpack_from(">I", img, block * BS + (off % BS))[0]


def _name(img: bytes, block: int) -> str:
    n = img[block * BS + BS - 80]
    return img[block * BS + BS - 79:block * BS + BS - 79 + n].decode("latin-1")


def read_adf(data: bytes) -> dict[str, bytes]:
    """Every file on the disk: {path inside the disk (with /): bytes}.
    read_adf.errors lists (path, reason) for what was cut short."""
    read_adf.errors = errors = []
    if data[:3] != b"DOS":
        raise ValueError("not an AmigaDOS disk")
    ffs = data[3] & 1
    blocks = len(data) // BS
    ok = lambda b: 0 < b < blocks
    files: dict[str, bytes] = {}
    seen_dirs: set[int] = set()

    def read_file(path: str, h: int) -> bytes:
        size = _long(data, h, -188)
        out = bytearray()
        if ffs:
            cur, seen = h, set()
            while True:
                count = min(_long(data, cur, 8), 72)
                for i in range(count):
                    d = _long(data, cur, 24 + 4 * (71 - i))
                    if not ok(d):
                        errors.append((path, f"data block {d} past the end"))
                        return bytes(out[:size])
                    out += data[d * BS:(d + 1) * BS]
                ext = _long(data, cur, -8)
                if not ext:
                    break
                if not ok(ext) or ext in seen:
                    errors.append((path, f"extension block {ext} loops or is past the end"))
                    break
                seen.add(ext)
                cur = ext
        else:
            d, seen = _long(data, h, 16), set()
            while d:
                if not ok(d) or d in seen:
                    errors.append((path, f"data block {d} loops or is past the end"))
                    break
                seen.add(d)
                n = min(_long(data, d, 12), BS - 24)
                out += data[d * BS + 24:d * BS + 24 + n]
                d = _long(data, d, 16)
        return bytes(out[:size])

    def walk(block: int, path: str) -> None:
        seen_dirs.add(block)
        for slot in range(72):
            h, chain = _long(data, block, 24 + 4 * slot), set()
            while h:
                if not ok(h) or h in chain:
                    errors.append((path or "/", f"directory chain at block {h} loops or is past the end"))
                    break
                chain.add(h)
                sec = struct.unpack_from(">i", data, h * BS + BS - 4)[0]
                name = _name(data, h)
                full = f"{path}/{name}" if path else name
                if sec == ST_DIR and h not in seen_dirs:
                    walk(h, full)
                elif sec == ST_FILE:
                    files[full] = read_file(full, h)
                h = _long(data, h, -16)

    walk(len(data) // BS // 2, "")
    return files


read_adf.errors = []


def extract(images: list[Path], out: Path, log=print) -> dict[str, str]:
    """Write every disk's files under `out` (disks in order). Returns {name: image}."""
    out = Path(out)
    came: dict[str, str] = {}
    kept: dict[str, bytes] = {}
    for image in images:
        image = Path(image)
        files = read_adf(image.read_bytes())
        for where, why in read_adf.errors:
            log(f"[adf] {image.name}: {where}: {why}")
        for name, data in files.items():
            parts = name.split("/")
            if parts[0].lower() in SKIP_DIRS or name.lower().endswith(".info"):
                continue
            if data[:4] == HUNK_HEADER:
                log(f"[adf] {name}: an Amiga program; left out")
                continue
            if name in kept:
                if kept[name] != data:
                    log(f"[adf] {name}: differs on {image.name}; kept the first")
                continue
            kept[name], came[name] = data, image.name
            dest = out.joinpath(*parts)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
    return came


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 1
    came = extract([Path(a) for a in argv[1:]], Path(argv[0]))
    print(f"{len(came)} files written to {argv[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
