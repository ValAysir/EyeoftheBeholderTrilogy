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
launcher_options.py - Every launcher option, declared once.

To add an option: add one Option to OPTIONS (its settings key, its label,
the page it sits on, the choices it offers), and give the game a use for
settings["<key>"].  The launcher lays it out, steps it with the pad or
keys, and saves it; nothing else needs touching.

An Option's functions take the Launcher (ui):
    choices(ui)         [(value, label), ...]
    applies(ui)         False hides it (e.g. only some games have it)
    hint(ui)            a line for the hint bar while it's focused
    unavailable(ui, v)  why a choice can't be picked right now, or ""
                        (it is shown greyed with that reason)
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Callable

import games

START_CHOICES = (("intro", "Intro, then menu"), ("title", "Title, then menu"),
                 ("menu", "Main menu"), ("last", "Continue"), ("original", "Original save"),
                 ("quick", "Straight in"), ("scenes", "Sega CD scenes"))


def _always(ui):
    return True


def _none(ui):
    return ""


def _never(ui, value):
    return ""


@dataclass(frozen=True)
class Option:
    key: str
    label: str
    page: str                                   # "front" | "display" | "advanced"
    choices: Callable
    applies: Callable = _always
    hint: Callable = _none
    unavailable: Callable = _never
    testing: bool = False                       # (a testing aid: drawn dimmer)


PAGES = (("front", "Options"), ("display", "Display"), ("advanced", "Advanced"))


def _yes_no(on="On", off="Off"):
    return [(False, off), (True, on)]


# --- the choices ---------------------------------------------------------------------------------

def _start(ui):
    out = []
    for val, label in START_CHOICES:
        if val == "scenes" and games.current().id != "eob1":
            continue                       # (the viewer is EOB1's disc)
        if val == "last" and ui.latest:
            label = f"Continue: {ui.latest[1]}"
        out.append((val, label))
    return out


def _start_unavailable(ui, value):
    if value == "last" and getattr(ui, "latest", None) is None:
        return "No saved game yet"
    if value == "original" and not getattr(ui, "original_ok", False):
        return "No original save in the game's folder"
    if value == "scenes" and not getattr(ui, "_face_disc_ok", lambda: False)():
        return "Needs the Sega CD disc in <EOB1 folder>/segacd"
    return ""


def _sound(ui):
    out = [("amiga", "Amiga")] if ui.amiga_ok and games.current().engine != "aesop" else []
    return out + [("adlib", "AdLib"), ("off", "Off")]


def _music(ui):
    sega = games.current().id == "eob1"
    return [("enhanced", "Enhanced")] + ([("segacd", "Sega CD")] if sega else [])


def _music_unavailable(ui, value):
    if value == "segacd" and not ui._segacd_ok():
        return "Needs the Sega CD disc in <EOB1 folder>/segacd"
    return ""


def _music_hint(ui):
    return "" if ui._segacd_ok() or games.current().id != "eob1" else \
        "Sega CD music: put the disc (.cue and .bin) in the segacd folder beside EOB1's files"


def _portraits(ui):
    return [("original", "Original"), ("segacd", "Sega CD"), ("enhanced", "Enhanced")]


def _portraits_unavailable(ui, value):
    if value == "segacd" and not ui._face_disc_ok():
        return "Needs the Sega CD disc in <EOB1 folder>/segacd"
    return ""


def _portraits_hint(ui):
    return "" if ui._face_disc_ok() else \
        "Sega CD faces: put the disc (.cue and .bin) in the segacd folder beside EOB1's files"


def _movies(ui):
    out = [("original", "Original"), ("enhanced", "Enhanced")]
    return out + ([("segacd", "Sega CD"), ("enhanced_segacd", "Enh. Sega CD")] if games.current().id == "eob1" else [])


def _movies_unavailable(ui, value):
    if value in ("segacd", "enhanced_segacd") and not ui._face_disc_ok():
        return "Needs the Sega CD disc in <EOB1 folder>/segacd"
    return ""


def _movies_hint(ui):
    return "" if ui._face_disc_ok() or games.current().id != "eob1" else \
        "Sega CD cutscenes: put the disc (.cue and .bin) in the segacd folder beside EOB1's files"


def _start_level(ui):
    return [("start", "Start")] + [(i, str(i)) for i in range(1, games.current().num_levels + 1)]


def _size(ui):
    import display
    if ui.cfg.get("fullscreen"):
        return [(None, "Desktop")] + [(list(m), f"{m[0]}x{m[1]}") for m in ui.fullscreen_modes]
    return [(None, "Auto")] + [(list(s), f"{s[0]}x{s[1]}") for s in display.window_sizes(ui.desktop)]


def _graphics(ui):
    out = [("original", "Original"), ("enhanced", "Enhanced"), ("enhanced_smooth", "Enh. smooth"),
           ("enhanced_ui", "Enhanced UI")]
    return out + ([] if games.current().engine == "aesop" else [("wireframe", "Wireframe")])


OPTIONS: tuple[Option, ...] = (
    Option("start", "Start", "front", _start, unavailable=_start_unavailable),
    Option("sound", "Sound", "front", _sound),
    Option("music", "Music", "front", _music, unavailable=_music_unavailable, hint=_music_hint),
    Option("portraits", "Portraits", "front", _portraits, unavailable=_portraits_unavailable,
           hint=_portraits_hint),
    Option("movies", "Movies", "front", _movies, unavailable=_movies_unavailable, hint=_movies_hint),
    Option("fullscreen", "Screen", "display", lambda ui: [(False, "Window"), (True, "Full screen")]),
    Option("size", "Size", "display", _size),
    Option("scaling", "Scaling", "display", lambda ui: [("sharp", "Sharp"), ("smooth", "Smooth")]),
    Option("layout", "Layout", "display",
           lambda ui: [("wide", "Wide 16:10"), ("wide_16_9", "Wide 16:9"), ("original", "Classic")]),
    Option("aspect", "4:3 shape", "display", lambda ui: _yes_no()),
    Option("map_panel", "Map panel", "display", lambda ui: [(True, "On"), ("auto", "Auto"), (False, "Off")]),
    Option("graphics", "View", "display", _graphics),
    Option("smooth_moves", "Movement", "display", lambda ui: [(False, "Instant"), (True, "Smooth")]),
    Option("god", "God mode", "advanced", lambda ui: _yes_no(), testing=True),
    Option("start_level", "Start level", "advanced", _start_level, testing=True),
    Option("show_launcher", "Launcher", "advanced", lambda ui: [(True, "Show"), (False, "Skip")]),
)


def option(key: str) -> Option | None:
    for o in OPTIONS:
        if o.key == key:
            return o
    return None


def options_for(ui, page: str) -> list[Option]:
    """The options on a page that this game uses, in order."""
    return [o for o in OPTIONS if o.page == page and o.applies(ui)]
