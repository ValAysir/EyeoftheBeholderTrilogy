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

"""(EOB3 step E3-1) Makes tests/fixtures/eob3_ref.json from Thirdeye's own tools
(build them first with tools/eob3_ref/build.sh): the resource listing and every
code resource's instructions as DAESOP prints them, every "1.10" picture as
Thirdeye's decoder decodes it. Only names, sizes and SHA-1 hashes are kept.

    python tools/eob3_ref/make_fixtures.py /path/to/EOB3/EYE.RES
"""
import hashlib
import json
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BIN = HERE / "bin"
OUT = HERE.parent.parent / "tests" / "fixtures" / "eob3_ref.json"

LISTING = re.compile(r"^\s*(\d+)\s+\d+\s+\(\s*\d+\)\s+(\d+)\s+\w{3} +\d+, \d{4} [\d:]+\s+(\d+)  (.*)$")
DATA_LINES = ("DB", "DW", "DD", "DL")   # DAESOP's guesses at data (inline strings, tables): not instructions
INSTR = re.compile(r"^\s*(\d+) \([0-9a-f]+\): ((?:[0-9a-f]{2} )+)\s*([A-Z_]+)")


def sha1(text: str) -> str:
    return hashlib.sha1(text.encode("latin-1")).hexdigest()


def daesop(*args) -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "out.txt"
        subprocess.run([str(BIN / "daesop"), *args, str(out)], cwd=BIN, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return out.read_text("latin-1").splitlines()


def listing(res: str) -> tuple[list[tuple[int, int, int, str]], int]:
    lines = daesop("-i", res)
    blocks = int(next(l for l in lines if l.startswith("The number of directory blocks:")).split(":")[1])
    rows = []
    for line in lines:
        m = LISTING.match(line)
        if m:
            rows.append((int(m[1]), int(m[2]), int(m[3]), m[4].rstrip()))
    return rows, blocks


def instructions(res: str, name: str) -> str:
    rows = []
    started = False
    for line in daesop("-j", res, name):
        if line.startswith("*** CODE RESOURCE DISASSEMBLER"):
            started = True
        m = INSTR.match(line) if started else None
        if m and m[3] not in DATA_LINES:
            rows.append(f"{int(m[1])}|{m[2].strip()}|{m[3]}")
    return "\n".join(rows)


def raw_entries(path: str) -> dict[int, bytes]:
    d = Path(path).read_bytes()
    first = struct.unpack_from("<I", d, 24)[0]
    out, b, num = {}, first, 0
    while b:
        nxt = struct.unpack_from("<I", d, b)[0]
        for off in struct.unpack_from("<128I", d, b + 132):
            if off:
                size = struct.unpack_from("<I", d, off + 8)[0]
                out[num] = d[off + 12: off + 12 + size]
            num += 1
        b = nxt
    return out


def main(res: str) -> None:
    rows, blocks = listing(res)
    ref = {"resources": {"count": len(rows), "dir_blocks": blocks,
                         "listing_sha1": sha1("\n".join(f"{n}|{s}|{a}|{name}" for n, s, a, name in rows))},
           "code": {}, "bitmaps": {}}
    for _, _, _, name in rows:
        if name.endswith(".IMPT"):
            base = name[:-5]
            ref["code"][base] = sha1(instructions(res, base))
    with tempfile.TemporaryDirectory() as tmp:
        for num, data in sorted(raw_entries(res).items()):
            if data[:4] != b"1.10":
                continue
            f = Path(tmp) / "r.bin"
            f.write_bytes(data)
            text = subprocess.run([str(BIN / "bitmap_dump"), str(f)], check=True,
                                  capture_output=True, text=True).stdout
            for line in text.splitlines():
                parts = line.split()
                if len(parts) == 5:
                    ref["bitmaps"][f"{num}:{parts[0]}"] = [int(parts[1]), int(parts[2]), parts[3], parts[4]]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(ref, indent=1, sort_keys=True))
    print(f"count {ref['resources']['count']}, dir_blocks {blocks}, code {len(ref['code'])}, "
          f"bitmap resources {len({k.split(':')[0] for k in ref['bitmaps']})}, shapes {len(ref['bitmaps'])}")


if __name__ == "__main__":
    main(sys.argv[1])
