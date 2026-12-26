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

"""(our addition: the trilogy build) Each game saves in its own folder
(saves/eob1, saves/eob2); the saves of an older version (in saves/) move
into saves/eob1 once, and nothing is ever overwritten."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import shutil
import sys
from pathlib import Path
sys.path.insert(0, SRC)
import games
import paths
import saveload
from assets import load_level
from game import Game, Player

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


root = Path(OUT) / "save_dirs"
shutil.rmtree(root, ignore_errors=True)
root.mkdir(parents=True)

# An older version's saves folder
(root / "SLOT1.SAV").write_bytes(b"one")
(root / "QUICK.SAV").write_bytes(b"quick")
(root / "slots.json").write_text('{"0": {"name": "OLD"}}')
(root / "settings.json").write_text("{}")
(root / "eob.log").write_text("log")
moved = saveload.migrate_legacy_saves(root)
expect("moved the saves", sorted(moved), ["QUICK.SAV", "SLOT1.SAV", "slots.json"])
expect("same bytes", ((root / "eob1" / "SLOT1.SAV").read_bytes(), (root / "eob1" / "QUICK.SAV").read_bytes()),
       (b"one", b"quick"))
expect("settings and log stay", ((root / "settings.json").exists(), (root / "eob.log").exists()), (True, True))
expect("second run moves nothing", saveload.migrate_legacy_saves(root), [])

# Review focus 2: both layouts hold a SLOT2.SAV - neither is touched
(root / "SLOT2.SAV").write_bytes(b"old two")
(root / "eob1" / "SLOT2.SAV").write_bytes(b"new two")
logged = []
moved = saveload.migrate_legacy_saves(root, log=logged.append)
expect("clash: nothing moved", moved, [])
expect("clash: both kept", ((root / "SLOT2.SAV").read_bytes(), (root / "eob1" / "SLOT2.SAV").read_bytes()),
       (b"old two", b"new two"))
expect("clash: logged", logged, ["[saves] kept SLOT2.SAV: eob1/SLOT2.SAV already exists"])

# The save folder follows the game
expect("a game's folder", paths.game_save_dir("eob2"), paths.save_dir() / "eob2")
expect("EOB1 to start with", saveload.SAVE_DIR, paths.save_dir() / "eob1")
games.select("eob2")
expect("EOB2 saves apart", saveload.SAVE_DIR.name, "eob2")
games.select("eob1")
expect("EOB1 again", saveload.SAVE_DIR.name, "eob1")

# A save made in EOB1 is EOB1's only
shutil.rmtree(paths.save_dir() / "eob1", ignore_errors=True)
shutil.rmtree(paths.save_dir() / "eob2", ignore_errors=True)
g = Game(load_level(DATA, 1), Player(10, 15, 0), data_dir=DATA)
expect("saved", saveload.save_slot(g, 2, "IN EOB1"), True)
expect("in eob1's folder", (paths.save_dir() / "eob1" / "SLOT3.SAV").exists(), True)
expect("EOB1 sees it", saveload.slot_names()[2], "IN EOB1")
games.select("eob2")
expect("EOB2 doesn't", saveload.slot_names()[2], None)
games.select("eob1")

print("FAILS:", fails)
sys.exit(1 if fails else 0)
