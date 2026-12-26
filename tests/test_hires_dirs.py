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

"""(our addition: the trilogy build) Where the enhanced graphics look for
redrawn pictures: the game's own folder (hires/eob1), then hires/common, then
(EOB1 only) the old flat hires folder - so the user's art keeps working."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import shutil
import sys
from pathlib import Path
sys.path.insert(0, SRC)
import paths
from hires import Pack

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


def png(path: Path, size: int) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG" + bytes(size))
    return path


base = Path(OUT) / "hires_dirs"
shutil.rmtree(base, ignore_errors=True)
chosen = base / "chosen"
app = paths.app_dir() / "hires"

expect("EOB1's order", paths.hires_dirs(chosen, "eob1"),
       [chosen / "eob1", chosen / "common", chosen, app / "eob1", app / "common", app])
expect("EOB2's order (no flat folder)", paths.hires_dirs(chosen, "eob2"),
       [chosen / "eob2", chosen / "common", app / "eob2", app / "common"])
expect("nothing chosen", paths.hires_dirs(None, "eob1"), [app / "eob1", app / "common", app])

flat = png(chosen / "ui" / "hud" / "box.png", 1)
common = png(chosen / "common" / "ui" / "hud" / "box.png", 2)
own = png(chosen / "eob1" / "ui" / "hud" / "box.png", 3)
eob2_only = png(chosen / "eob2" / "walls" / "dung.png", 4)


def pack(game_id):
    return Pack([d for d in paths.hires_dirs(chosen, game_id) if d.is_relative_to(chosen)])


expect("the game's own picture first", pack("eob1").find("ui/hud/box"), own)
own.unlink()
expect("then common", pack("eob1").find("ui/hud/box"), common)
common.unlink()
expect("then the old flat folder (review focus 1)", pack("eob1").find("ui/hud/box"), flat)
expect("EOB2 never uses the flat folder", pack("eob2").find("ui/hud/box"), None)
expect("EOB2's own picture", pack("eob2").find("walls/dung"), eob2_only)
expect("EOB1 doesn't see EOB2's", pack("eob1").find("walls/dung"), None)
expect("no prefixed keys", [k for k in pack("eob1").files if k.split("/")[0] in ("eob1", "eob2", "common")], [])

# the chosen folder still beats the one next to the program, level for level
other = base / "other"
in_chosen = png(chosen / "eob1" / "items" / "x.png", 5)
in_other = png(other / "eob1" / "items" / "x.png", 6)
expect("chosen beats the program's folder", Pack([chosen / "eob1", other / "eob1"]).find("items/x"), in_chosen)

# --- Task 5b: tools/sort_hires.py sorts an older flat hires folder (only when asked)
sys.path.insert(0, str(Path(SRC) / "tools"))
import sort_hires
tree = base / "sort"
box = png(tree / "ui" / "hud" / "box.png", 1)
face = png(tree / "portraits" / "characters" / "portrait38b.png", 2)
wall = png(tree / "walls" / "brick" / "x.png", 3)
done = png(tree / "common" / "ui" / "old.png", 4)
planned = sorted((a.relative_to(tree).as_posix(), b.relative_to(tree).as_posix()) for a, b in sort_hires.plan(tree))
expect("the plan", planned, [("portraits/characters/portrait38b.png", "common/portraits/characters/portrait38b.png"),
                             ("ui/hud/box.png", "common/ui/hud/box.png"),
                             ("walls/brick/x.png", "eob1/walls/brick/x.png")])
sort_hires.main([str(tree)])
expect("without --apply nothing moves", (box.exists(), face.exists(), wall.exists()), (True, True, True))
png(tree / "eob1" / "walls" / "brick" / "x.png", 9)          # a clash: skipped, reported
sort_hires.main([str(tree), "--apply"])
expect("applied", ((tree / "common/ui/hud/box.png").exists(), box.exists(),
                   (tree / "common/portraits/characters/portrait38b.png").exists()), (True, False, True))
expect("a clash is left where it is", (wall.exists(), (tree / "eob1/walls/brick/x.png").stat().st_size), (True, 13))

print("FAILS:", fails)
sys.exit(1 if fails else 0)
