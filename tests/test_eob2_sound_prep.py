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


"""(trilogy build) Step 80: EOB2's sounds made ready before they're needed, so an encounter
doesn't wait for its melody: the AdLib file's sounds rendered in another process when the
file loads (the melodies first), the Amiga's themes with its effects. Skips without EOB2_DATA."""
from _env import SRC, DATA2, STUBS  # (paths: see _env.py)
import sys
import time

sys.path.insert(0, STUBS + "/mockpg")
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

if __name__ == "__main__":
    import games
    games.select("eob2")
    import audio
    import amiga
    from assets import read_game_file

    assert audio.init(DATA2)
    P = audio._player
    audio.select_set("ingame")

    # 1. AdLib: loading a level's file renders its sounds ahead, in another process
    audio.set_backend("adlib")
    audio.load_sound_file("MEZANINE.ADL", DATA2)
    expect("a renderer process is used", audio._render_pool() is not None, True)
    t0 = time.perf_counter()
    P.prefetch_wait(240)
    print(f"     (rendered ahead in {time.perf_counter() - t0:.1f} s)")
    data = bytes(read_game_file(DATA2, "MEZANINE.ADL"))
    tracks = [t for t in range(1, 120) if data[t] != 0xFF]
    expect("every sound in the file is ready", [t for t in tracks if t not in P.sfx], [])
    samples, ticks = audio.render_track(data, 57, version=2)
    got = P.sfx[57]
    expect("... as it would have been rendered", (len(got[0]), got[1]), (len(samples), ticks))
    a = time.perf_counter()
    audio.play(52)
    expect("a melody (52) starts at once", time.perf_counter() - a < 0.2, True)
    P.stop_sfx()

    # 2. A new file while the last is still being rendered: the old one's work is dropped
    audio.load_sound_file("FOREST.ADL", DATA2)
    audio.load_sound_file("SILVER.ADL", DATA2)
    P.prefetch_wait(240)
    silver = bytes(read_game_file(DATA2, "SILVER.ADL"))
    expect("the file now loaded is the one ready", [t for t in range(1, 120) if silver[t] != 0xFF and t not in P.sfx], [])

    # 3. The Amiga: its themes (the encounter melodies) made ready with its effects
    if audio.amiga_available():
        audio.set_backend("amiga")
        P.set_level(5)
        P.prefetch_wait(240)
        themes = [r for r in P.amiga.bank.storage if r.kind == amiga.TYPE_SMUS]
        ready = [r for r in themes if P.amiga.cache.get(id(r), (None,))[0] is r]
        expect("the level's themes are ready", (len(themes) > 0, len(ready)), (True, len(themes)))
        r = themes[0]
        expect("... made in the renderer process, as here", list(P.amiga.cache[id(r)][1]) == amiga.render_effect(r, 60.0), True)
        a = time.perf_counter()
        audio.play(52)
        expect("an Amiga melody starts at once", time.perf_counter() - a < 0.2, True)

    print("FAILED:", fails) if fails else print("all ok")
    sys.exit(1 if fails else 0)
