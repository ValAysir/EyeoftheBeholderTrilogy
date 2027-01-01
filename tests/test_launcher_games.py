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

"""(our addition: the trilogy build) The launcher's run(): it opens on the
chosen game's folder, or on another game's while the chosen one has none;
switching game asks for that game's saves and folder state."""
from _env import SRC, DATA, OUT, STUBS, DATA2  # (paths: see _env.py)
import sys
sys.path.insert(0, SRC)
import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame
from _pgquit import quit_after
import games
import launcher
import settings

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


# choose_game asks status() for the new game, with the launcher's own settings
asked = []
launcher.find_data_dir = lambda hint=None, game_id=None: hint             # (only the folders given)
ui = launcher.Launcher(dict(settings.DEFAULTS, data_dir=DATA, data_dirs={"eob2": "X"}, sound="amiga"), status=lambda g, c: (
    asked.append((g, settings.data_dir_for(c, g))) or (False, (3, "SAVED"), False)))
ui.choose_game("eob2")
expect("status asked for EOB2, with its folder", asked, [("eob2", "X")])
expect("... and used", (ui.amiga_ok, ui.latest, ui.original_ok), (False, (3, "SAVED"), False))
expect("no Amiga files there: AdLib", (ui.cfg["sound"], ui.value_label("sound")), ("adlib", "AdLib"))
ui.choose_game("eob1")
expect("... and for EOB1", asked[-1], ("eob1", DATA))
# the Amiga wish survives a game without it (it stayed AdLib for good: found on the Steam Deck)
has = {"eob1": True, "eob2": True, "eob3": False}
ui = launcher.Launcher(dict(settings.DEFAULTS, data_dir=DATA, sound="amiga"), status=lambda g, c: (has[g], None, False))
for g, want in (("eob3", "adlib"), ("eob2", "amiga"), ("eob3", "adlib"), ("eob1", "amiga")):
    ui.choose_game(g)
    expect(f"Amiga wished, switched to {g}: {want}", ui.cfg["sound"], want)
ui.choose_game("eob3")
ui.set_value("sound", "adlib")
ui.choose_game("eob2")
expect("AdLib chosen on purpose stays AdLib", ui.cfg["sound"], "adlib")
ui.set_value("sound", "off")
ui.choose_game("eob3")
ui.choose_game("eob2")
expect("Off stays off", ui.cfg["sound"], "off")


# run(): the chosen game (EOB2) has no folder, EOB1 has: it opens on EOB1
settings.FILE = settings.FILE.parent / "settings_launcher_games.json"
if settings.FILE.exists():
    settings.FILE.unlink()
pygame.init()
undo = quit_after(pygame, 3)
# (no game folder lies near the program for run() to stumble on: only the ones given)
import os
real_walk = os.walk
os.walk = lambda *a, **k: iter(())
games.select("eob1")
result = launcher.run(dict(settings.DEFAULTS, game="eob2", data_dir=DATA, data_dirs={"eob1": DATA}))
undo()
os.walk = real_walk
expect("closed by the window", result, None)
expect("opened on EOB1, which has a folder", games.current().id, "eob1")
if DATA2:
    undo = quit_after(pygame, 3)
    launcher.run(dict(settings.DEFAULTS, game="eob2", data_dir=DATA, data_dirs={"eob1": DATA, "eob2": DATA2}))
    undo()
    expect("opened on EOB2, which has one", games.current().id, "eob2")
else:
    print("skip: EOB2_DATA not set")
games.select("eob1")
settings.FILE.unlink(missing_ok=True)

print("FAILS:", fails)
sys.exit(1 if fails else 0)
