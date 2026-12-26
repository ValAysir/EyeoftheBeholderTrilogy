"""(EOB3 step 111) EOB3's icons borrowing EOB1's or EOB2's hi-res pictures where they show the
same thing (aesop.icons3), through the replacements; an EOB3 redraw wins; recoloured variants
keep EOB3's look."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
import os
import shutil
import sys
from pathlib import Path
os.environ["SDL_VIDEODRIVER"] = "dummy"
sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL") + " " + label, got, "" if ok else f"(wanted {want!r})")


if not DATA3:
    print("skip: EOB3_DATA not set")
    sys.exit(0)

import pygame
pygame.init()
from aesop import hires, icons3
from aesop.res import ResFile
from aesop.bench import find_res

expect("the dagger (EOB3 1) is EOB1's icon 1", icons3.key(1), "eob1/items/icons/icon001")
expect("the blue sword (EOB3 9, a recolour): none", icons3.key(9), None)
expect("an EOB2-only look (EOB3 10: EOB2's 70)", icons3.key(10), "eob2/items/icons/icon070")
expect("nothing past the sheet", icons3.key(400), None)

d = Path(OUT) / "eob3_icons"
shutil.rmtree(d, ignore_errors=True)
for rel in ("eob1/items/icons/icon001.png", "eob2/items/icons/icon070.png", "eob1/items/icons/icon067.png"):
    f = d / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(pygame.Surface((96, 96)), str(f))
(d / "eob3").mkdir()
(d / "common").mkdir()
res = ResFile(find_res(DATA3))
icons = res.find("Icons")
reps = hires.Replacements(res, [d / "eob3", d / "common"])
expect("EOB3's dagger: EOB1's hi-res icon", reps.path(icons, 1), d / "eob1/items/icons/icon001.png")
expect("EOB3's icon 10: EOB2's hi-res icon 70", reps.path(icons, 10), d / "eob2/items/icons/icon070.png")
expect("the gold-bladed sword (EOB3 8): its own look, not EOB1's 67", reps.path(icons, 8), None)
own = d / "eob3" / (reps.key(icons, 1) + ".png")
own.parent.mkdir(parents=True, exist_ok=True)
pygame.image.save(pygame.Surface((17, 17)), str(own))
expect("an EOB3 redraw of the dagger wins", hires.Replacements(res, [d / "eob3", d / "common"]).path(icons, 1), own)

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
