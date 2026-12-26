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


"""(our addition) Movies: Original / Enhanced - the launcher's choice (in New party's place),
a movie found by name in the hires folders, played with its own sound, skipped by a key,
the original intro when there's none."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if ok or len(repr(got)) < 300 else repr(got)[:300],
          "" if ok else f"(wanted {want!r})"[:400])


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


# --- the launcher and the settings ----------------------------------------------------------------
import settings
expect("settings: movies, original by default; no 'new party'",
       (settings.DEFAULTS.get("movies"), "new_party" in settings.DEFAULTS), ("original", False))
import launcher
ui = launcher.Launcher(dict(settings.DEFAULTS))
expect("the launcher's Movies choice", ui.choices("movies"), [("original", "Original"), ("enhanced", "Enhanced")])
import launcher_options
keys = [o.key for o in launcher_options.OPTIONS]
expect("... on the front page, in New party's place", ([o.key for o in launcher_options.options_for(ui, "front")], "new_party" in keys),
       (["start", "sound", "music", "portraits", "movies"], False))

# --- finding a movie --------------------------------------------------------------------------------
import movies
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root / "eob1" / "video").mkdir(parents=True)
    (root / "eob1" / "video" / "intro.MKV").write_bytes(b"x")
    import paths
    expect("found by name in the game's hires folder (any case)",
           movies.find(paths.hires_dirs(tmp, "eob1"), "Intro"), root / "eob1" / "video" / "intro.MKV")
    expect("... not another game's", movies.find(paths.hires_dirs(tmp, "eob2"), "Intro"), None)
    expect("... nor one not there", movies.find(paths.hires_dirs(tmp, "eob1"), "Finale"), None)

# --- the builds carry the movie player (the Steam Deck played the original with both choices:
#     its build had no PyAV) ------------------------------------------------------------------------
import re
for script in ("build_linux.sh", "build_windows.bat"):
    text = (Path(SRC) / script).read_text()
    expect(f"{script} installs PyAV", bool(re.search(r"pip install[^\n]*\bav\b", text)), True)
spec_text = (Path(SRC) / "EOB.spec").read_text()
expect("EOB.spec takes all of PyAV (its compiled parts and libraries)", "collect_all(\"av\")" in spec_text, True)

# --- playing one ------------------------------------------------------------------------------------
try:
    import av  # noqa: F401
    import numpy  # noqa: F401
except ImportError:
    print("skip: PyAV / numpy not installed (pip install av numpy) - the movie isn't played")
    print("ok" if not fails else f"{fails} failed")
    sys.exit(1 if fails else 0)
import pygame
pygame.init()
try:
    pygame.mixer.init(44100, -16, 2)
except pygame.error:
    pass
clock = pygame.time.Clock()
with tempfile.TemporaryDirectory() as tmp:
    clip = Path(tmp) / "Intro.mkv"
    make_clip(clip)
    shown = []
    real_flip = pygame.display.flip
    pygame.display.flip = lambda: (shown.append(pygame.display.get_surface().get_at((0, 0))), real_flip())[1]
    t = time.perf_counter()
    got = movies.play(clock, clip)
    took = time.perf_counter() - t
    expect("plays to the end", got, True)
    expect("... in its own time (1 s)", 0.8 < took < 2.0, True)
    expect("... its frames shown", len(shown) >= 15, True)
    expect("... the window its size (the display scales it)", pygame.display.get_surface().get_size(), (64, 36))
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
    t = time.perf_counter()
    expect("a key in the first 3 s doesn't skip it (the ending follows the last fight)",
           (movies.SKIP_LOCKOUT, movies.play(clock, clip), time.perf_counter() - t > 0.8), (3.0, True, True))
    movies.SKIP_LOCKOUT = 0.5
    pygame.event.clear()
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
    t = time.perf_counter()
    expect("... a key before the lockout's end is dropped, not saved up",
           (movies.play(clock, clip), time.perf_counter() - t > 0.8), (True, True))
    movies.SKIP_LOCKOUT = 0.0
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
    t = time.perf_counter()
    expect("a key skips it (no lockout)", (movies.play(clock, clip), time.perf_counter() - t < 0.5), (True, True))
    movies.SKIP_LOCKOUT = 3.0
    pygame.event.post(pygame.event.Event(pygame.QUIT))
    expect("closing the window: False", movies.play(clock, clip), False)
    bad = Path(tmp) / "bad.mkv"
    bad.write_bytes(b"not a movie")
    expect("a file that won't play: None (the original intro then)", movies.play(clock, bad), None)
    expect("muted (Sound: Off) still plays", movies.play(clock, clip, muted=True), True)
    # without numpy (the build leaves it out): a picture whose rows are padded is still read
    expect("rows padded to 64 bytes, read without numpy",
           movies._rows(bytes(range(6)) + b"\0" * 58 + bytes(range(6, 12)) + b"\0" * 58, 64, 6, 2),
           bytes(range(12)))
    pygame.display.flip = real_flip

# --- the game: Movies Enhanced plays the movie as the intro, else the original --------------------
RUNNER = r"""
import sys, movies, sequences
movies.play = lambda clock, path, muted=False: (print("MOVIE", path.name, muted), True)[1]
real = sequences.play_fullscreen
sequences.play_fullscreen = lambda *a, **k: (print("ORIGINAL INTRO"), True)[1]
import game
sys.argv = ["game.py"] + sys.argv[1:]
try:
    game.main()
except SystemExit:
    pass
"""
if DATA:
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "eob1" / "video").mkdir(parents=True)
        make_clip(Path(tmp) / "eob1" / "video" / "Intro.mkv")
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(Path(STUBS) / "fakepg"), SRC]),
                   EOB_SAVE_DIR=tmp)
        for opt, want in ((["--movies", "enhanced"], "MOVIE Intro.mkv False"), ([], "ORIGINAL INTRO"),
                          (["--movies", "enhanced", "--mute"], "MOVIE Intro.mkv True")):
            r = subprocess.run([sys.executable, "-c", RUNNER, "--data-dir", DATA, "--no-launcher",
                                "--hires-dir", tmp, *opt], cwd=OUT, env=env, capture_output=True, text=True,
                               timeout=600)
            lines = [l for l in r.stdout.splitlines() if l.startswith(("MOVIE", "ORIGINAL"))]
            expect(f"the intro with {opt or 'Movies: Original'}", (lines[:1], r.stderr[-200:] if r.returncode else ""),
                   ([want], ""))
        r = subprocess.run([sys.executable, "-c", RUNNER, "--data-dir", DATA, "--no-launcher", "--hires-dir",
                            str(Path(tmp) / "none"), "--movies", "enhanced"], cwd=OUT, env=env,
                           capture_output=True, text=True, timeout=600)
        expect("Movies Enhanced with no movie: the original intro",
               [l for l in r.stdout.splitlines() if l.startswith(("MOVIE", "ORIGINAL"))][:1], ["ORIGINAL INTRO"])

print("ok" if not fails else f"{fails} failed")
sys.exit(1 if fails else 0)
