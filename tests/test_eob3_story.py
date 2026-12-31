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
"""(our addition) EOB3's changed words (aesop.story3, import_dialogue_eob3.py). Needs EOB3_DATA."""
from _env import DATA3, OUT  # (paths: see _env.py)
import sys
from pathlib import Path

if not DATA3:
    print("skip: EOB3_DATA needed")
    sys.exit(0)

import export_dialogue_eob3 as export
import import_dialogue_eob3 as imp
from aesop import cine, story3, story3_text
from aesop.res import ResFile
from aesop.runtime import Runtime

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, "" if ok else f"{got!r} (wanted {want!r})")


plain = Path(OUT) / "dialogue_plain.txt"
plain.write_text(export.build(DATA3), encoding="utf-8")
expect("the export unedited: nothing changed", imp.build(DATA3, plain), ({}, {}, []))
edited = Path(OUT) / "dialogue_edited.txt"
edited.write_text(plain.read_text(encoding="utf-8").replace("steal the artifact from me", "steal the spoon\n\tfrom me"),
                  encoding="utf-8")
strings, captions, says = imp.build(DATA3, edited)
old = export.strings(DATA3)[1190]
expect("one line edited: that one, its spacing kept", ({n: s for n, (_c, s) in strings.items()}, captions, says),
       ({1190: old.replace("artifact", "spoon")}, {}, []))

here = Path(__file__).resolve().parent.parent / "dialogue_eob3.txt"
if here.is_file():
    strings, captions, _ = imp.build(DATA3, here)
    expect("story3_text is dialogue_eob3.txt's", (strings, captions), (story3_text.STRINGS, story3_text.CAPTIONS))
else:                                   # (not in the repository: it holds the original's whole script)
    print("skip: no dialogue_eob3.txt")
    strings = story3_text.STRINGS
res = ResFile(next(p for p in Path(DATA3).iterdir() if p.name.upper() == "EYE.RES"))
rt = Runtime(res)
expect("the game reads them", {n: rt._string_resource(n) for n in strings}, {n: s for n, (_c, s) in strings.items()})
expect("... and the others as they were", rt._string_resource(1192), export.strings(DATA3)[1192])
expect("another original: its own words", story3.string(1191, "Gib her!"), "Gib her!")

font = story3.font(DATA3)
for name, caps in captions.items():
    film = cine.Film(cine.open_film(DATA3, name + ".GFF"))
    want = {story3.draw(font, text): text for text, _hold in caps.values()}
    up, t = {}, 0
    while not film.finished and t < 300000:
        film.advance(100)
        t += 100
        text = want.get(bytes(film.screen[story3.TOP * 320:]))
        if text:
            up[text] = up.get(text, 0) + 100
    short = {s: ms for s, ms in up.items() if ms < len(s) * imp.READING - 800 or ms > 14500}
    expect(f"{name}: our {len(caps)} captions seen, each long enough to read", (len(up), short), (len(caps), {}))
    expect(f"{name}: none over the strip", [s for s in want.values() if len(story3.lines(font, s)) > 4], [])
print(f"{fails} failure(s)")
sys.exit(1 if fails else 0)
