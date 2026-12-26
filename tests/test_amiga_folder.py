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


"""(trilogy build) Step 79: the Amiga sound found wherever the game is (Linux, the Steam Deck):
the amiga folder's name in any case, the files' names in any case, and the launcher asking of
the folder the game is actually played from (found next to the program as well as remembered).
Skips without EOB2_DATA."""
from _env import SRC, DATA2  # (paths: see _env.py)
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


if not DATA2:
    print("skip: EOB2_DATA not set")
    sys.exit(0)

import games
import amiga
import assets
import launcher
import settings
import paths

games.select("eob2")
src = Path(DATA2) / "amiga"


def game_copy(root: Path, folder: str, lower_files: bool) -> Path:
    """A game folder: the PC files linked, the Amiga files under `folder`."""
    game = root / "darkmoon"
    game.mkdir(parents=True)
    for p in Path(DATA2).iterdir():
        if p.is_file():
            (game / p.name).symlink_to(p)
    if folder is None:
        return game
    (game / folder).mkdir()
    for p in src.iterdir():
        (game / folder / (p.name.lower() if lower_files else p.name)).symlink_to(p)
    return game


def amiga_ok(folder) -> bool:
    return amiga.AmigaSound.available(lambda n: assets.read_amiga_file(folder, n))


for folder, lower in (("amiga", True), ("Amiga", False), ("AMIGA", True)):
    root = Path(tempfile.mkdtemp())
    game = game_copy(root, folder, lower)
    expect(f"a '{folder}' folder, files {'lower' if lower else 'upper'} case: the Amiga sound's there",
           amiga_ok(game), True)
    shutil.rmtree(root)

# The launcher: EOB2's folder not in the settings, but found next to the program
root = Path(tempfile.mkdtemp())
game = game_copy(root / "games", "amiga", True)
real_load, real_app = settings.load, paths.app_dir
settings.load = lambda: {}
paths.app_dir = lambda: root
try:
    expect("the launcher finds the game folder near the program", launcher.find_data_dir(None, "eob2"), str(game))
    amiga_there, _latest, _orig = launcher.game_status("eob2", {"game": "eob2"})
    expect("... and offers the Amiga sound from it", amiga_there, True)
    bare = game_copy(root / "bare", None, True)
    expect("a game folder with no amiga folder: not offered",
           launcher.game_status("eob2", {"data_dirs": {"eob2": str(bare)}})[0], False)
finally:
    settings.load, paths.app_dir = real_load, real_app
    shutil.rmtree(root)

# What's missing, for the console
expect("the files missing from a folder without them are named",
       len(amiga.AmigaSound.missing(lambda n: None)) > 0, True)

print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
