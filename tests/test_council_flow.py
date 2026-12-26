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

"""(our addition: the trilogy build) After the letter, the council plays -
whenever its files are there - then the main menu."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import shutil
import sys
from pathlib import Path
sys.path.insert(0, STUBS + "/fakepg"); sys.path.insert(0, SRC)
import pygame
import camp
import game
import sequences
import settings

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


if not (Path(DATA) / "amiga" / "COUNCILA.CPS").exists():
    print("skip: no amiga folder in EOB_DATA")
    print("FAILS:", fails)
    sys.exit(0)

settings.FILE = settings.FILE.parent / "settings_council.json"
expect("no setting for it (it's always on)", "council_ending" in settings.DEFAULTS, False)

played = []
real_play = game.play


def ended_play(g, screen, clock, new_game):
    g.ending = True                             # (the letter was read: back to the menu)
    return "menu"


def fake_fullscreen(screen, clock, seq, gen, scale=3, skippable=True):
    played.append(getattr(gen, "__name__", "?"))
    return True


def run(cfg, data_dir=DATA):
    played.clear()
    if settings.FILE.exists():
        settings.FILE.unlink()
    settings.save(**cfg)
    pygame.LOG.clear(); pygame.FLIPS[0] = 0; pygame.QUIT_AFTER[0] = 30; pygame._win = None; pygame.QUEUE.clear()
    sys.argv = ["game.py", "--data-dir", str(data_dir), "--skip-title", "--default-party", "--no-launcher"]
    game.main()
    return [p for p in played if p == "council"]


game.play = ended_play
sequences.play_fullscreen = fake_fullscreen
try:
    expect("the game ends: the council plays", run({"council_ending": True}), ["council"])
    expect("an older settings file saying off: it still plays", run({"council_ending": False}), ["council"])
    bare = Path(OUT) / "council_no_amiga"
    shutil.rmtree(bare, ignore_errors=True)
    shutil.copytree(DATA, bare, ignore=shutil.ignore_patterns("amiga"))
    expect("no amiga folder: not (review focus 1)", run({"council_ending": True}, bare), [])
finally:
    game.play = real_play

# The camp's Preferences: no line for it
from assets import load_level
g = game.Game(load_level(DATA, 1), game.Player(10, 15, 0), data_dir=DATA)
expect("no Preferences line", any(l.startswith("Council") for l, _ in camp.preference_labels(g)), False)
settings.FILE.unlink(missing_ok=True)

print("FAILS:", fails)
sys.exit(1 if fails else 0)
