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

"""(our addition: the trilogy build) tools/adf_extract.py reads the Amiga
versions' disk images (AmigaDOS OFS/FFS) - and survives damaged ones."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import shutil
import struct
import sys
from pathlib import Path
sys.path.insert(0, SRC); sys.path.insert(0, str(Path(SRC) / "tools"))
import adf_extract as A

fails = 0
BS = 512


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


def put(img, block, off, value):
    struct.pack_into(">I", img, block * BS + (off % BS), value & 0xFFFFFFFF)


def disk(files, loop_first=False, bad_data=False):
    """A tiny OFS disk: files = [(name, bytes)], each a header block plus OFS data blocks."""
    img = bytearray(1760 * BS)
    img[:4] = b"DOS\x00"
    put(img, 880, 0, 2); put(img, 880, 12, 72); put(img, 880, -4, 1)
    nxt = 2
    for slot, (name, data) in enumerate(files):
        h = nxt; nxt += 1
        put(img, 880, 24 + 4 * slot, h)
        put(img, h, 0, 2); put(img, h, 4, h); put(img, h, -188, len(data)); put(img, h, -4, -3)
        img[h * BS + BS - 80] = len(name)
        img[h * BS + BS - 79:h * BS + BS - 79 + len(name)] = name.encode()
        if loop_first and slot == 0:
            put(img, h, -16, h)                      # hash chain pointing at itself
        chunks = [data[i:i + 488] for i in range(0, len(data), 488)] or [b""]
        blocks = list(range(nxt, nxt + len(chunks))); nxt += len(chunks)
        put(img, h, 16, blocks[0])
        for k, (b, c) in enumerate(zip(blocks, chunks)):
            put(img, b, 0, 8); put(img, b, 4, h); put(img, b, 8, k + 1); put(img, b, 12, len(c))
            put(img, b, 16, blocks[k + 1] if k + 1 < len(blocks) else (99999 if bad_data else 0))
            img[b * BS + 24:b * BS + 24 + len(c)] = c
    return bytes(img)


big = bytes(range(256)) * 5                           # 1280 bytes: three data blocks
got = A.read_adf(disk([("ONE.CPS", b"hello"), ("TWO.CPS", big)]))
expect("both files", sorted(got), ["ONE.CPS", "TWO.CPS"])
expect("their bytes", (got["ONE.CPS"], got["TWO.CPS"] == big), (b"hello", True))
expect("no errors", A.read_adf.errors, [])

got = A.read_adf(disk([("LOOP.CPS", b"x")], loop_first=True))
expect("a looping chain: read once", list(got), ["LOOP.CPS"])
expect("... and recorded", [e[0] for e in A.read_adf.errors], ["/"])

got = A.read_adf(disk([("BAD.CPS", big)], bad_data=True))
expect("a block past the end: the file stops there", len(got["BAD.CPS"]), 1280)
expect("... and is recorded", [e[0] for e in A.read_adf.errors], ["BAD.CPS"])

try:
    A.read_adf(bytes(1760 * BS))
    expect("not a DOS disk", "read", "ValueError")
except ValueError:
    expect("not a DOS disk", "ValueError", "ValueError")

# extract(): several disks, the same name twice
base = Path(OUT) / "adf"
shutil.rmtree(base, ignore_errors=True)
base.mkdir(parents=True)
d1, d2, d3 = base / "d1.adf", base / "d2.adf", base / "d3.adf"
d1.write_bytes(disk([("A.CPS", b"aaa"), ("same.cps", b"s")]))
d2.write_bytes(disk([("same.cps", b"s"), ("B.CPS", b"bbb")]))
d3.write_bytes(disk([("A.CPS", b"different")]))
logged = []
out = base / "out"
came = A.extract([d1, d2, d3], out, log=logged.append)
expect("every file once", sorted(came), ["A.CPS", "B.CPS", "same.cps"])
expect("the first kept", (out / "A.CPS").read_bytes(), b"aaa")
expect("differs: said", [l for l in logged if "differs" in l], ["[adf] A.CPS: differs on d3.adf; kept the first"])
expect("writes only under out", sorted(p.name for p in base.iterdir()), ["d1.adf", "d2.adf", "d3.adf", "out"])

# Amiga programs (the hunk header 000003F3) aren't game data: left out, and said
prog = base / "prog.adf"
prog.write_bytes(disk([("EOB1", b"\x00\x00\x03\xf3rest"), ("Council.Cps", b"\x00\x00\x03\xf3x"), ("DATA.CPS", b"d")]))
logged = []
came = A.extract([prog], base / "progout", log=logged.append)
expect("programs left out", sorted(came), ["DATA.CPS"])
expect("... and said", sorted(l for l in logged if "program" in l),
       ["[adf] Council.Cps: an Amiga program; left out", "[adf] EOB1: an Amiga program; left out"])

# The user's real disk (if staged): EOB1 disk 3, the [a] dump
real = Path("/mnt/user-data/uploads/EOB/OriginalAssets/Amiga/Eye of the Beholder (1991)(SSI)(Disk 3 of 3)[cr SKR][a].adf")
if real.exists():
    files = A.read_adf(real.read_bytes())
    expect("EOB1 disk 3: DROWELF.CPS", len(files.get("DROWELF.CPS", b"")), 13079)
else:
    print("skip: the Amiga disk images aren't staged")

print("FAILS:", fails)
sys.exit(1 if fails else 0)
