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

"""(EOB3, ahead of E3-8) EOB3 in the launcher: a game to choose, drawn with
another game's fonts, only the options it uses, and PLAY starts the AESOP
engine. Parts need EOB3_DATA."""
from _env import SRC, DATA, OUT, STUBS, DATA3  # (paths: see _env.py)
import sys
from pathlib import Path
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


g3 = games.REGISTRY.get("eob3")
expect("EOB3 registered, run by the AESOP engine", (g3 is not None, g3 and g3.engine), (True, "aesop"))
expect("EOB1/EOB2 keep their own engine", (games.REGISTRY["eob1"].engine, games.REGISTRY["eob2"].engine),
       ("eob", "eob"))
expect("not EOB1's folder", g3.recognise(Path(DATA)), False)
if DATA3:
    expect("EOB3's folder recognised", g3.recognise(Path(DATA3)), True)
# (E3-8c) EOB3's status: the last save made in our program, the DOS EOB3's own saves
import tempfile
from aesop import savefiles
tmpb = Path(tempfile.mkdtemp())
expect("no save noted yet", savefiles.last_saved(tmpb), None)
savefiles.note_saved(tmpb, 3, "Camp")
expect("a save noted", savefiles.last_saved(tmpb), (3, "Camp"))
if DATA3:
    expect("the shipped install: no DOS saves of the player's", savefiles.install_saves(DATA3), [])

games.select("eob1")
ui = launcher.Launcher(dict(settings.DEFAULTS, data_dir=DATA, sound="amiga"),
                       status=lambda g, c: (True, (2, "X"), True) if g != "eob3" else (False, None, False))
expect("EOB3 among the games", ("eob3", "EOB 3") in ui.choices("game"), True)
ui.choose_game("eob3")
expect("chosen", games.current().id, "eob3")
import launcher_ui, launcher_layout
expect("draws without any other game's fonts", launcher_ui.LauncherUI().draw(ui, pygame.Surface(launcher_layout.LOGICAL)), None)
expect("sound: AdLib or off only", [v for v, _ in ui.choices("sound")], ["adlib", "off"])
expect("(E3-8c) every option applies to EOB3", sorted(k for k in ("game", "sound", "fullscreen", "scaling", "show_launcher",
                                                "movies", "god", "start_level", "size", "aspect",
                                                "map_panel", "graphics", "smooth_moves", "layout")
                                    if not ui.applies(k)), [])
expect("View for EOB3: no Wireframe", [v for v, _ in ui.choices("graphics")], ["original", "enhanced", "enhanced_smooth", "enhanced_ui"])
ui.cfg["graphics"], ui.cfg["wireframe"] = "original", True
expect("a stored wireframe reads as Original for EOB3", ui.value("graphics"), "original")
ui.page = "advanced"
i_god = [i for i, it in enumerate(ui.items()) if it.key == "god"][0]
ui.focus = i_god
was = bool(ui.cfg.get("god"))
ui._activate(i_god)
expect("god mode can be changed for EOB3", bool(ui.cfg.get("god")), not was)
ui.page = "display"
i_map = [i for i, it in enumerate(ui.items()) if it.key == "map_panel"][0]
ui.message = ""
ui._activate(i_map)
ui.dropdown = None
expect("(step 109) Map panel for EOB3: no later-update note", ui.message, "")
i_move = [i for i, it in enumerate(ui.items()) if it.key == "smooth_moves"][0]
ui.message = ""
was = bool(ui.cfg.get("smooth_moves"))
ui._activate(i_move)
expect("(step 107) Movement for EOB3: changed, no later-update note", (bool(ui.cfg.get("smooth_moves")), ui.message),
       (not was, ""))
expect("start choices for EOB3: intro, title, menu, quick (no saves yet)",
       [v for v, _ in launcher.START_CHOICES if ui._start_ok(v) and v != "scenes"], ["intro", "title", "menu", "quick"])
ui.latest, ui.original_ok = (3, "Camp"), True
expect("... Continue and Original save once there are saves",
       [v for v, _ in launcher.START_CHOICES if ui._start_ok(v) and v != "scenes"], ["intro", "title", "menu", "last", "original", "quick"])
expect("PLAY", ui._play(), "play")
ui.choose_game("eob1")
expect("back to EOB1: its options again", ui.applies("god"), True)
expect("switching games keeps EOB1's rows (Wireframe offered)", "wireframe" in [v for v, _ in ui.choices("graphics")], True)

# game.py: what PLAY on EOB3 starts
import game
launcher.find_data_dir = lambda remembered, key: None      # (no EOB3 folder beside the project to be found instead)
expect("EOB3's folder for the AESOP engine", game.eob3_folder({"data_dirs": {"eob3": "F"}}, None), "F")
expect("--data-dir wins", game.eob3_folder({"data_dirs": {"eob3": "F"}}, "G"), "G")
expect("the launcher's rows to EOB3", game.eob3_launch({"start": "quick", "start_level": 5, "god": True,
                                                         "graphics": "enhanced", "smooth_moves": True}),
       {"start": "quick", "start_level": 5, "god": True, "graphics": "enhanced", "smooth": True,
        "map_panel": True})
expect("... the defaults: the intro, the game's own start, Instant", game.eob3_launch({}),
       {"start": "intro", "start_level": None, "god": False, "graphics": None, "smooth": False,
        "map_panel": True})

# the AESOP host takes the launcher's screen choices
from aesop import host as aesop_host
expect("screen prefs from the settings", aesop_host.display_prefs({"fullscreen": True, "scaling": "smooth"}),
       (True, "smooth"))
expect("... defaults", aesop_host.display_prefs({}), (False, "sharp"))

# run(): only EOB3 has a folder - the launcher still opens (it needs no other game's fonts)
if DATA3:
    settings.FILE = settings.FILE.parent / "settings_launcher_eob3.json"
    if settings.FILE.exists():
        settings.FILE.unlink()
    pygame.init()
    undo = quit_after(pygame, 3)
    real_find = launcher.find_data_dir
    launcher.find_data_dir = lambda hint=None, game_id=None: DATA3 if game_id == "eob3" else None
    try:
        result = launcher.run(dict(settings.DEFAULTS, game="eob3", data_dirs={"eob3": DATA3}))
    finally:
        launcher.find_data_dir = real_find
        undo()
    expect("no other game's files: the launcher opens on EOB3", (result, games.current().id), (None, "eob3"))
    undo = quit_after(pygame, 3)
    games.select("eob1")
    result = launcher.run(dict(settings.DEFAULTS, game="eob3", data_dir=DATA,
                               data_dirs={"eob1": DATA, "eob3": DATA3}))
    undo()
    expect("with EOB1's files too: the launcher, on EOB3", (result, games.current().id), (None, "eob3"))
    settings.FILE.unlink(missing_ok=True)

games.select("eob1")
# (review) Start level never leaves the new game's file patched: a killed run is repaired next start
if DATA3:
    import shutil as _sh
    nd = Path(tmpb) / "newgame"
    _sh.rmtree(nd, ignore_errors=True)
    nd.mkdir(parents=True)
    _sh.copy(Path(DATA3) / "SAVEGAME" / "ITEMS_00.BIN", nd / "ITEMS_00.BIN")
    orig = (nd / "ITEMS_00.BIN").read_bytes()
    expect("start level: the new game's file patched", savefiles.patch_new_game(nd, 5, 7, 9), True)
    expect("... differs while running", (nd / "ITEMS_00.BIN").read_bytes() != orig, True)
    # (the run killed here: no finally) - the next start repairs it
    savefiles.repair_new_game(nd)
    expect("a killed run's patch undone at the next start", (nd / "ITEMS_00.BIN").read_bytes(), orig)
    savefiles.patch_new_game(nd, 5, 7, 9)
    savefiles.patch_new_game(nd, 6, 7, 9)            # (twice: the backup stays the original)
    savefiles.repair_new_game(nd)
    expect("... patched twice, still the original", (nd / "ITEMS_00.BIN").read_bytes(), orig)
    expect("... no backup left", list(p.name for p in nd.iterdir()), ["ITEMS_00.BIN"])
print("all ok" if not fails else f"{fails} failed")
sys.exit(1 if fails else 0)
