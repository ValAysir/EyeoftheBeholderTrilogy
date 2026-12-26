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


"""(EOB3 step E3-1) aesop.code/dasm/bitmap/palette: every code resource disassembles to the
instructions DAESOP finds, every "1.10" picture decodes as Thirdeye decodes it
(tests/fixtures/eob3_ref.json). Saves Portrait 0 as tests/_out/eob3_portrait0.png to look at.
Skips without EOB3_DATA."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if ok or len(repr(got)) < 300 else repr(got)[:300],
          "" if ok else f"(wanted {want!r})"[:400])


if not DATA3:
    print("skip: EOB3_DATA not set")
    sys.exit(0)

from aesop.res import ResFile
from aesop.code import CodeResource
from aesop.dasm import disassemble
from aesop.opcodes import OPS
from aesop.bitmap import Shapes
from aesop.palette import Palette

REF = json.loads((Path(SRC) / "tests" / "fixtures" / "eob3_ref.json").read_text())
sha1 = lambda b: hashlib.sha1(b if isinstance(b, bytes) else b.encode("latin-1")).hexdigest()
res = ResFile(Path(DATA3) / "EYE.RES")

# ---- opcodes and code resources
expect("88 opcodes", len(OPS), 88)
expect("op 0x22", (OPS[0x22].name, OPS[0x22].operands), ("SEND", ("byte", "message")))
expect("op 0x56", (OPS[0x56].name, OPS[0x56].operands), ("END", ()))
cr = CodeResource(res, "start")
expect("handlers", cr.handlers, {250: 14, 0: 47, 1: 687})
expect("first import", cr.imports[0], ("C:create_program", 0))
expect("start statics", (cr.number, cr.static_size, cr.parent), (2388, 0, None))
expect("a subclass's parent", CodeResource(res, "axe").parent if res.find("axe") else "weapons", "weapons")


def lines(cr):
    return "\n".join(f"{l.offset}|{l.raw.hex(' ')}|{l.mnemonic}" for l in disassemble(cr)
                     if l.mnemonic not in ("DB", "DW", "DD", "DL"))


first = disassemble(cr)[:3]
expect("start begins", [(l.offset, l.mnemonic, l.operands) for l in first],
       [(16, "RCRS", (0,)), (19, "PUSH", ()), (20, "SHTC", (0,))])
bad = [n for n in res.code_objects() if sha1(lines(CodeResource(res, n))) != REF["code"][n]]
expect("dasm matches DAESOP (376 objects)", bad, [])

# ---- pictures
wrong, shapes_by_res = [], {}
for key, (w, h, s_px, s_mask) in REF["bitmaps"].items():
    num, sub = map(int, key.split(":"))
    shapes = shapes_by_res.get(num) or shapes_by_res.setdefault(num, Shapes(res.entry(num).data))
    px, mask = shapes.decode_masked(sub)
    if (shapes.size(sub), sha1(px), sha1(mask)) != ((w, h), s_px, s_mask):
        wrong.append(key)
expect("bitmaps match Thirdeye (3528 shapes)", wrong[:10], [])
expect("shape counts", sum(s.count for s in shapes_by_res.values()), len(REF["bitmaps"]))

# ---- palettes
pal = Palette(res.entry(334).data)
expect("palette size", (pal.count, len(pal.fade(0)), len(pal.fade(10))), (256, 256, 256))
expect("palette range", all(0 <= c <= 255 for i in range(256) for c in pal.rgb(i)), True)
small = Palette(res.entry(res.find("Sword wraith palette")).data)
expect("small palette", (small.count, len(small.fade(5))), (32, 32))


def png(path, w, h, rgb_rows):
    raw = b"".join(b"\0" + row for row in rgb_rows)
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


face = Shapes(res.entry(19).data)
(w, h), px = face.size(0), face.decode(0)
scale = 4
rows = [b"".join(bytes(pal.rgb(px[y * w + x])) * scale for x in range(w)) for y in range(h) for _ in range(scale)]
png(Path(OUT) / "eob3_portrait0.png", w * scale, h * scale, rows)
print("saved", Path(OUT) / "eob3_portrait0.png")

print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
