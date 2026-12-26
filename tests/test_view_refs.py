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

"""Our views against ScummVM's (trilogy build, step E2). tests/data/view_refs.json
holds SHA-1s of views ScummVM drew (tools/reference_harness/view_refs.py makes
it); this draws the same views with our code and compares. A game whose data
folder isn't set is skipped. Each EOB2 step switches on more draw flags."""
from _env import SRC, DATA, OUT, DATA2  # (paths: see _env.py)
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(SRC) / "tools" / "reference_harness"))
import view_refs as V

# Draw flags (drawSceneShapes) checked per game: see view_refs.FLAG_SETS.
CHECKED = {"eob1": V.FLAG_SETS, "eob2": V.FLAG_SETS}

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


REFS = json.loads((Path(SRC) / "tests" / "data" / "view_refs.json").read_text())
for game, data in (("eob1", DATA), ("eob2", DATA2)):
    if not data:
        print(f"skip {game}: its data folder isn't set")
        continue
    refs = REFS.get(game, {"views": {}, "palettes": {}})
    expect(f"{game}: references present", len(refs["views"]) > 0, True)
    checked = set(CHECKED[game])
    by_flags, bad = {}, []
    for key, sha in sorted(refs["views"].items()):
        level, sub, block, facing, flags = map(int, key.split("/"))
        if flags not in checked:
            continue
        ours = hashlib.sha1(V.our_view(data, game, level, sub, block, facing, flags)).hexdigest()
        same, total = by_flags.get(flags, (0, 0))
        by_flags[flags] = (same + (ours == sha), total + 1)
        if ours != sha:
            bad.append(key)
    for flags, (same, total) in sorted(by_flags.items()):
        expect(f"{game}: views with flags 0x{flags:02X} as ScummVM's", f"{same}/{total}", f"{total}/{total}")
    if checked:
        pal_bad = [k for k, sha in refs["palettes"].items()
                   if hashlib.sha1(V.our_palette(data, game, *map(int, k.split("/")))).hexdigest() != sha]
        expect(f"{game}: palettes as ScummVM's", pal_bad, [])
    if bad:
        print("   first differences:", bad[:10])

print("FAILS:", fails)
sys.exit(1 if fails else 0)
