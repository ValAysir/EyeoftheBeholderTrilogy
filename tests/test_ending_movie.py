"""(step 112) The ending as a movie, as the intro's: with Movies: Enhanced and hires/<game>/video/
Ending.*, EOB1's outro from Xanathar's death (the death scene, the letter, the council) and
EOB2's full-screen finale are the movie; the final save still made; without one, as before."""
from _env import SRC, DATA, OUT  # (paths: see _env.py)
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, SRC)
import game as G
from assets import load_level
from game import Game, Player

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


d = Path(OUT) / "ending_movie"
shutil.rmtree(d, ignore_errors=True)
(d / "video").mkdir(parents=True)
movie = d / "video" / "ending.MP4"
movie.write_bytes(b"x")
import renderer
renderer.EnhancedRenderer.HIRES_DIRS = [d]
enhanced, original = SimpleNamespace(movies="enhanced", mute=True), SimpleNamespace(movies="original", mute=True)
import movies
real_playable = movies.playable
movies.playable = lambda path: True              # (the stand-in file: taken as playable here)
expect("Movies: Enhanced - the Ending movie found (any case, any of the formats)", G.ending_movie_path(enhanced), movie)
movies.playable = real_playable
expect("Movies: Original - none", G.ending_movie_path(original), None)
renderer.EnhancedRenderer.HIRES_DIRS = [d / "nowhere"]
expect("no movie - none", G.ending_movie_path(enhanced), None)
# (review) a movie that can't be played (no PyAV, a damaged file): none - the original ending,
# EOB1's letter included, not skipped for a movie that never shows
renderer.EnhancedRenderer.HIRES_DIRS = [d]
expect("a file that won't open as a movie: none (EOB1 keeps its letter)", G.ending_movie_path(enhanced), None)
movies.playable = lambda path: True
expect("... one that will: the movie", G.ending_movie_path(enhanced), movie)
movies.playable = lambda path: False
expect("... no PyAV (can't be played): none", G.ending_movie_path(enhanced), None)
movies.playable = real_playable

played = []
movies.play = lambda clock, path, muted=False: played.append((path, muted)) or True
g = SimpleNamespace(ending=True, ending_movie=movie)
expect("after play's ending: the movie played (True)", G.play_ending_movie(None, enhanced, g), True)
expect("... that movie, muted as the sound is", played, [(movie, True)])
expect("no ending movie: None (the original ending)", G.play_ending_movie(None, enhanced, SimpleNamespace(ending=True, ending_movie=None)), None)

if DATA:
    saves = []
    import saveload
    saveload.final_save = lambda game: saves.append(1) or Path("x")
    g = Game(load_level(DATA, 12), Player(28, 15, 2), data_dir=DATA, load_graphics=True)
    g.ending_movie = movie
    g.start_sequence("xdeath")
    expect("EOB1 with the movie: Xanathar's death scene skipped", g.camp is None, True)
    expect("... no letter, the game's ending, back to the menu",
           (g.parchment is None, g.ending, g.menu_request), (True, True, True))
    expect("... the final save made", saves, [1])
    g = Game(load_level(DATA, 12), Player(28, 15, 2), data_dir=DATA, load_graphics=False)
    g._finale()
    expect("EOB1 without: the letter as before", g.parchment is not None, True)

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
