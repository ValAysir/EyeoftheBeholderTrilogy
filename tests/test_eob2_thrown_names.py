"""(our fix, 15 Dec) EOB2's thrown sprites take EOB1's names where they show the same thing, so
redrawn pictures shared in hires/common (numbered after EOB1's THROWN.CPS) fit both games:
EOB2's gold arrows aren't drawn as fireballs, nor its fireball as a magic missile. Sprites EOB1
lacks get new numbers (12, 13) and borrow a look-alike's picture. Needs EOB_DATA and EOB2_DATA."""
from _env import SRC, DATA, DATA2  # (paths: see _env.py)
import os
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, SRC)
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL") + " " + label, got, "" if ok else f"(wanted {want!r})")


if not DATA or not DATA2:
    print("skip: EOB_DATA and EOB2_DATA needed")
    sys.exit(0)

import games
import assets
from drawlist import _shape_keys

K = "items/thrown/size{}/sprite{:02d}"

games.select("eob2")
t2 = assets.load_item_graphics(DATA2).thrown
# EOB2 sheet index -> EOB1 name: rock, dagger, red arrows, gold dart, gold arrow, sparkles,
# fireball, lightning bolt, ice storm, magic missile
for i, n in ((0, 0), (1, 4), (2, 1), (3, 2), (4, 3), (6, 5), (8, 10), (9, 6), (10, 7), (11, 8), (12, 9)):
    expect(f"eob2 sprite {i} is named as EOB1's {n}", t2[0][i].key, K.format(0, n))
    expect(f"eob2 sprite {i}, size 2, is named as EOB1's {n} (size 0 behind it)",
           _shape_keys(t2[2][i])[:2], (K.format(2, n), K.format(0, n)))
for i, n, like in ((5, 12, 3), (7, 13, 5)):
    expect(f"eob2 sprite {i} (no EOB1 match) is {n}, then looks like EOB1's {like}",
           _shape_keys(t2[1][i]), (K.format(1, n), K.format(0, n), K.format(1, like), K.format(0, like)))
nums = (0, 4, 1, 2, 3, 12, 5, 13, 10, 6, 7, 8, 9)
like = {12: 3, 13: 5}
expect("(review) size 0: no fallback to the sprite's old index (a fireball never drawn as a missile)",
       [_shape_keys(t2[0][i]) for i in range(13)],
       [(K.format(0, n),) + ((K.format(0, like[n]),) if n in like else ()) for n in nums])
expect("eob2: every name used once", len({t2[0][i].key for i in range(13)}), 13)

games.select("eob1")
t1 = assets.load_item_graphics(DATA).thrown
expect("eob1 keeps its own numbers", [t1[0][i].key for i in range(12)], [K.format(0, i) for i in range(12)])

# The export names EOB2's files the same way, so a picture redrawn from it fits
import export_assets
with tempfile.TemporaryDirectory() as tmp:
    games.select("eob2")
    x = export_assets.Exporter(DATA2, Path(tmp))
    export_assets.export_items_v2(x)
    root = Path(tmp) / "items" / "thrown" / "size0"
    names = sorted(p.stem for p in root.iterdir())
    expect("export: eob2's thrown files use the shared names", names,
           sorted(f"sprite{n:02d}" for n in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 13)))
games.select("eob1")

print("FAILED" if fails else "all ok", fails)
sys.exit(1 if fails else 0)
