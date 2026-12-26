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

"""(EOB3 step E3-7, task 2) The films' ACF scripts: every script of the four films decodes
to its end, and every opcode they use is one docs/eob3/cine_acf.md explains. Needs
EOB3_DATA's films."""
from _env import SRC, DATA3  # (paths: see _env.py)
import sys
from pathlib import Path

sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if len(repr(got)) < 300 else repr(got)[:300],
          "" if ok else f"(wanted {want!r})")


def raises(exc, fn):
    try:
        fn()
    except exc:
        return True
    return False


if not DATA3 or not (Path(DATA3) / "INTRO.GFF").is_file():
    print("skip: EOB3_DATA's films needed")
    sys.exit(0)

from aesop.gff import GffFile
from aesop.acf import decode, NAMES, AcfError

doc = (Path(SRC) / "docs" / "eob3" / "cine_acf.md").read_text()
used = set()
for f in ("INTRO.GFF", "FINALE.GFF", "LICH.GFF", "DARK.GFF"):
    g = GffFile(Path(DATA3) / f)
    for n in g.numbers("ACF"):
        prog = decode(g.chunk("ACF", n))
        expect(f"{f} ACF {n}: ends with 0", prog[-1].op, 0)
        expect(f"{f} ACF {n}: every opcode named", sorted({i.op for i in prog} - set(NAMES)), [])
        used |= {i.op for i in prog}
expect("every used opcode in the doc", sorted(op for op in used if f"| {op} |" not in doc), [])
intro = decode(GffFile(Path(DATA3) / "INTRO.GFF").chunk("ACF", 1))
expect("INTRO ACF 1 starts with opcode 3", intro[0].op, 3)
expect("a length past the end", raises(AcfError, lambda: decode(b"\x08\x14\x00\x00")), True)
expect("a zero length", raises(AcfError, lambda: decode(b"\x00\x14")), True)
expect("an odd length", raises(AcfError, lambda: decode(b"\x03\x14\x00\x00")), True)
expect("no end", raises(AcfError, lambda: decode(b"\x02\x05")), True)
print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
