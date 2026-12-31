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

"""
settings.py - Choices kept between runs (saves/settings.json): the
launcher's options, the display and the sound.
"""

from __future__ import annotations

import json

import paths

FILE = paths.save_dir() / "settings.json"

DEFAULTS = {
    "data_dir": None,          # Eye of the Beholder 1's folder (kept for older versions; see data_dirs)
    "game": "eob1",            # (trilogy build) the game last played: eob1 / eob2
    "data_dirs": {},           # (trilogy build) each game's folder: {"eob1": ..., "eob2": ...}
    "start": "intro",          # intro / title / menu / last / original / quick
    "movies": "original",      # original / enhanced (hires/<game>/video/) / segacd / enhanced_segacd (EOB1, the Sega CD disc): our addition
    "sound": "amiga",          # amiga / adlib / off
    "sound_wish": None,        # (our addition) "amiga" while a game without Amiga sound has made it AdLib: restored on the next that has it
    "portraits": "enhanced",   # (our addition) enhanced (redrawn faces) / segacd (the disc's: segacd.py) / original (the PC's)
    "music": "enhanced",       # (our addition, EOB1) enhanced (the music files) / segacd (the disc's: segacd.py)
    "music_volume": 100,       # percent (our addition: Preferences > Music volume)
    "tunes": True,             # (EOB3's camp > Preferences) its music, its sound effects
    "effects": True,
    "start_level": "start",    # (testing) "start": the game's own start; or a level to start on
                               # (was "level", 1 - EOB1's start - which EOB2 read as its barracks)
    "god": False,              # (testing)
    "show_launcher": True,
    "fullscreen": False,
    "window_size": None,       # [w, h]; None: the smallest that fits the game well
    "fullscreen_size": None,   # [w, h]; None: the desktop's
    "scaling": "sharp",        # sharp (whole multiples) / smooth (fill the screen)
    "aspect": False,           # stretch to the 4:3 shape of the original's monitors
    "map_panel": True,         # the map beside the game: True, "auto" (only where you've walked), False
    "wireframe": False,        # the simple test view
    "graphics": "original",    # original / enhanced / enhanced_smooth / enhanced_ui / wireframe (our addition)
    "smooth_moves": False,     # (our addition) the view slides between squares: transitions.py
    "hires_dir": None,         # folder of redrawn pictures; None: "hires" next to the program
    "layout": "wide",          # enhanced graphics: wide (16:10) / wide_16_9 / original (our addition)
}


def load() -> dict:
    data = dict(DEFAULTS)
    try:
        stored = json.loads(FILE.read_text())
        if isinstance(stored, dict):
            data.update(stored)
    except (OSError, ValueError):
        pass
    return data


def data_dir_for(cfg: dict, game_id: str) -> str | None:
    """(trilogy build) A game's data folder from the settings; for EOB1 the
    older single "data_dir" setting counts too, so an existing install keeps it."""
    found = (cfg.get("data_dirs") or {}).get(game_id)
    if not found and game_id == "eob1":
        found = cfg.get("data_dir")
    return found


def remember_data_dir(game_id: str, path: str) -> None:
    """(trilogy build) Save a game's data folder. EOB1's also goes in "data_dir",
    so an older EOB.exe still finds it."""
    dirs = dict(load().get("data_dirs") or {})
    dirs[game_id] = str(path)
    values = {"data_dirs": dirs}
    if game_id == "eob1":
        values["data_dir"] = str(path)
    save(**values)


def save(**values) -> None:
    data = load()
    data.update(values)
    try:
        FILE.parent.mkdir(parents=True, exist_ok=True)
        FILE.write_text(json.dumps(data, indent=1))
    except OSError as exc:
        print(f"[settings] not saved: {exc}")
