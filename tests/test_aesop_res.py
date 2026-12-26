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


"""(EOB3 step E3-1) aesop.res: EYE.RES's directory, entries and name tables, checked against
DAESOP's listing (tests/fixtures/eob3_ref.json). Skips without EOB3_DATA."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
import hashlib
import json
import sys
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

from aesop.res import ResFile, ResError

REF = json.loads((Path(SRC) / "tests" / "fixtures" / "eob3_ref.json").read_text())
sha1 = lambda s: hashlib.sha1(s.encode("latin-1")).hexdigest()

res = ResFile(Path(DATA3) / "EYE.RES")
expect("count", res.count, 2449)
expect("blocks", res.dir_blocks, 20)
e = res.entry(res.find("start"))
expect("start", (e.num, e.size, e.attributes, len(e.data)), (2388, 735, 16, 735))
expect("impt", res.find("start.IMPT"), 2386)
expect("names", [res.entry(n).name for n in (5, 19, 334, 1322, 1380, 1382)],
       ["Mausoleum 1", "Portrait 0", "Title palette", "main menu", "xfer", "kernel"])
expect("unknown name", res.find("no such thing"), None)
expect("msg 250", res.message_names[250], "enter game")
expect("rt", "create_program" in res.runtime_functions, True)
expect("rt count", len(res.runtime_functions), 135)
expect("code objects", len(res.code_objects()), 376)
expect("listing", sha1("\n".join(f"{n}|{x.size}|{x.attributes}|{x.name.rstrip()}" for n in res.numbers()
                               for x in [res.entry(n)])), REF["resources"]["listing_sha1"])
try:
    res.entry(99999)
    expect("missing entry", "no error", "KeyError")
except KeyError:
    expect("missing entry", "KeyError", "KeyError")

# Review Focus 1: a truncated / foreign file is a ResError naming the path
for label, content in (("truncated", b"AESOP/16 V1.00\0\0" + b"\0" * 8),
                       ("foreign", b"MZ" + b"\0" * 200),
                       ("empty", b"")):
    bad = Path(OUT) / f"bad_{label}.res"
    bad.write_bytes(content)
    try:
        ResFile(bad)
        expect(label, "no error", "ResError")
    except ResError as err:
        expect(label + " names path", str(bad) in str(err), True)
    except Exception as err:      # noqa: BLE001
        expect(label, type(err).__name__, "ResError")
try:
    ResFile(Path(OUT) / "nope.res")
    expect("missing file", "no error", "ResError")
except ResError:
    expect("missing file", "ResError", "ResError")

print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
