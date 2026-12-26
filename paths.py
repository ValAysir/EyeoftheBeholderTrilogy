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
paths.py - Where the program is, and where it keeps its own files.

Run from the source, that's the source folder. Packaged as EOB.exe
(PyInstaller, see EOB.spec), the program's files are unpacked to a
temporary folder each time, so saves and settings go next to EOB.exe
instead ("portable"), or - if that folder can't be written to, e.g. under
Program Files - to %APPDATA%\\EOB Clone (~/.eob_clone elsewhere).

The original game's files are never copied anywhere: the launcher asks
where they are and remembers it.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))
APP_NAME = "EOB Clone"

_save_dir: Path | None = None


def app_dir() -> Path:
    """The folder holding EOB.exe (packaged) or the .py files (source)."""
    if FROZEN:
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def hires_dirs(chosen=None, game_id: str = "eob1") -> list[Path]:
    """Where the enhanced graphics look for redrawn pictures (our addition):
    the chosen folder, then "hires" next to the program. In each (trilogy
    build): the game's own folder (hires/eob1), then hires/common (what the
    games share: the interface, fonts, faces), then - for EOB1 only - the
    folder itself, where an older version kept EOB1's pictures."""
    out = []
    for root in ([Path(chosen)] if chosen else []) + [app_dir() / "hires"]:
        out += [root / game_id, root / "common"]
        if game_id == "eob1":
            out.append(root)
    return out


def resource(name: str) -> Path:
    """A file shipped with the program (inside EOB.exe when packaged)."""
    base = Path(getattr(sys, "_MEIPASS", app_dir()))
    return base / name


def launcher_art_dir() -> Path:
    """The launcher's covers, logos, backdrops and font."""
    return resource("launcher_art")


def set_window_icon(pygame) -> None:
    try:
        icon = resource("eob_icon.png")
        if icon.exists():
            pygame.display.set_icon(pygame.image.load(str(icon)))
    except Exception:
        pass


def _writable(folder: Path) -> bool:
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe = folder / ".write_test"
        probe.write_text("ok")
        probe.unlink()
        return True
    except OSError:
        return False


def save_dir() -> Path:
    """Saved games, settings and the log."""
    global _save_dir
    if _save_dir is None and os.environ.get("EOB_SAVE_DIR"):     # (tests: somewhere harmless)
        _save_dir = Path(os.environ["EOB_SAVE_DIR"])
        _save_dir.mkdir(parents=True, exist_ok=True)
    if _save_dir is None:
        here = app_dir() / "saves"
        if _writable(here):
            _save_dir = here
        else:
            base = os.environ.get("APPDATA")
            _save_dir = (Path(base) / APP_NAME if base else Path.home() / ".eob_clone") / "saves"
            _save_dir.mkdir(parents=True, exist_ok=True)
    return _save_dir


def game_save_dir(game_id: str) -> Path:
    """(trilogy build) One game's saved games: saves/<game>. The settings and
    the log stay in save_dir() itself."""
    return save_dir() / game_id


def setup_logging() -> Path | None:
    """Packaged without a console: print() and errors go to saves/eob.log."""
    if not FROZEN and sys.stdout is not None:
        return None
    try:
        log = save_dir() / "eob.log"
        f = open(log, "w", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = f
        return log
    except OSError:
        return None


def show_error(text: str) -> None:
    """A message box (Windows), or just the log/console elsewhere."""
    print(text, file=sys.stderr)
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, text, "Eye of the Beholder", 0x10)
        except Exception:
            pass
