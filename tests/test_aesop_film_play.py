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

"""(EOB3 step E3-7, task 4) The films in the game, in our window (SDL's dummy driver): the
title menu's Introduction plays INTRO.GFF; the click that chose it doesn't skip it; a key
does; closing the window during it ends the game; a missing film is logged and the menu
comes back; game music stops for the film; Movies on Enhanced with no video plays the
original. Needs EOB3_DATA (with SAVEGAME) and its films."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
import os
import shutil
import sys
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


if not DATA3 or not (Path(DATA3) / "SAVEGAME").is_dir() or not (Path(DATA3) / "INTRO.GFF").is_file():
    print("skip: EOB3_DATA (with SAVEGAME and the films) needed")
    sys.exit(0)

import settings
from aesop import host

INTRODUCTION = (160, 110)     # the title menu's first window
expect("the films by CINE.EXE's numbers", [host.film_name(["cine.exe", str(n), "1"]) for n in (1, 2, 3, 4)],
       ["INTRO.GFF", "LICH.GFF", "DARK.GFF", "FINALE.GFF"])
expect("a name, nothing", (host.film_name(["dark.gff"]), host.film_name([])), ("DARK.GFF", "INTRO.GFF"))
ABANDON = (160, 142)


def run(tag, script):
    base = Path(OUT) / "filmplay" / tag
    shutil.rmtree(base, ignore_errors=True)
    return host.run(DATA3, input_script=script, window=(640, 400), save_base=base)


cfg0 = settings.load()
settings.save(**dict(cfg0, movies="original"))
try:
    code, h = run("close", [(20, ("click", *INTRODUCTION)), (600, ("close",))])
    expect("Introduction plays INTRO", (h.relaunches[:1], h.films[:1]), (["cine"], ["INTRO.GFF"]))
    expect("the click that chose it didn't skip it", h.film_frames[0] > 100, True)          # Review Focus 1
    expect("closed during the film: the game ends", code, 0)                                # Review Focus 3
    expect("a picture shown (not one colour)", len(set(h.last_frame)) > 16, True)

    code, h = run("skip", [(20, ("click", *INTRODUCTION)), (200, ("key", "escape")),
                           (280, ("click", *ABANDON))])
    expect("a key skips: soon after, the menu", (h.film_frames[0] < 200, code, h.relaunches), (True, 0, ["cine"]))

    real_folder = host.Host.film_folder
    empty = Path(OUT) / "filmplay" / "nofilms"
    empty.mkdir(parents=True, exist_ok=True)
    host.Host.film_folder = lambda self: empty
    try:
        code, h = run("missing", [(20, ("click", *INTRODUCTION)), (120, ("click", *ABANDON))])
    finally:
        host.Host.film_folder = real_folder
    expect("a missing film: asked for, the menu again, the game goes on",
           (h.films, h.film_frames, code), (["INTRO.GFF"], [0], 0))                         # Review Focus 2

    settings.save(**dict(cfg0, movies="enhanced"))
    code, h = run("enhanced", [(20, ("click", *INTRODUCTION)), (400, ("close",))])
    expect("Movies on Enhanced, no video: the original film", h.film_frames[0] > 100, True)  # Review Focus 5
finally:
    settings.save(**cfg0)

# (final review) Enhanced with a video there: after it, the game's own window again; muted with
# Sound off; no left button left "held" by the click that chose the film
import movies
import paths


def make_clip(path: Path, seconds=1.0, fps=30, size=(64, 36)):
    """A tiny movie: a moving bar and a tone (mpeg4 + opus in .mkv)."""
    import av
    import math
    out = av.open(str(path), "w")
    v = out.add_stream("mpeg4", rate=fps)
    v.width, v.height, v.pix_fmt = size[0], size[1], "yuv420p"
    a = out.add_stream("libopus", rate=48000)
    a.layout = "stereo"
    import numpy as np
    for i in range(int(seconds * fps)):
        img = np.zeros((size[1], size[0], 3), np.uint8)
        img[:, (i * 2) % size[0]] = (255, 200, 0)
        for p in v.encode(av.VideoFrame.from_ndarray(img, format="rgb24")):
            out.mux(p)
    for p in v.encode():
        out.mux(p)
    n, done = 960, 0
    while done < seconds * 48000:
        t = (np.arange(n) + done) / 48000
        s = (np.sin(2 * math.pi * 440 * t) * 8000).astype(np.int16)
        frame = av.AudioFrame.from_ndarray(np.vstack([s, s]).reshape(1, -1), format="s16", layout="stereo")
        frame.rate = 48000
        frame.pts = done
        for p in a.encode(frame):
            out.mux(p)
        done += n
    for p in a.encode():
        out.mux(p)
    out.close()


vids = Path(OUT) / "filmplay" / "hires"
(vids / "video").mkdir(parents=True, exist_ok=True)
make_clip(vids / "video" / "Intro.mkv")
real_dirs, real_play = paths.hires_dirs, movies.play
played = []
paths.hires_dirs = lambda chosen=None, game_id="eob1": [vids]
movies.play = lambda clock, path, muted=False: (played.append((Path(path).name, muted)), real_play(clock, path, muted))[1]
try:
    settings.save(**dict(cfg0, movies="enhanced", sound="off"))
    code, h = run("enhanced-video", [(20, ("click", *INTRODUCTION)), (200, ("close",))])
    expect("Enhanced, a video: it played, muted with Sound off", played, [("Intro.mkv", True)])
    expect("... then the game's own window again", h.display.canvas is h.canvas, True)
finally:
    paths.hires_dirs, movies.play = real_dirs, real_play
    settings.save(**cfg0)

hh = host.Host(window=(640, 400))
hh._left = True
hh.film_folder = lambda: Path(OUT) / "filmplay" / "nofilms"
hh.play_film("INTRO.GFF")
expect("no button left held after a film", (hh._left, hh._right), (False, False))
hh.close()

# Review Focus 4: a cue playing when a film starts is stopped (the title menu plays none this
# early, so here a host with one "playing")
hh = host.Host(window=(640, 400))
hh.music_cue = 7
hh.film_folder = lambda: Path(OUT) / "filmplay" / "nofilms"
hh.play_film("INTRO.GFF")
expect("game music stopped for the film", (hh.film_music_stopped, hh.music_cue), ([True], None))
hh.close()

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
