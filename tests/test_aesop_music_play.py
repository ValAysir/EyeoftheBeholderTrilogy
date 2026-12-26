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


"""(EOB3 step E3-5) Music in the game: the graveyard trail asks for FORAD through play_sequence;
the window's host renders a cue on its own thread and starts it at once, a new cue replaces the
playing one, no STDPATCH.AD or music volume 0 means no music (effects still play).
Skips without EOB3_DATA (with SAVEGAME and STDPATCH.AD)."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
import os
import shutil
import sys
import time
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if ok or len(repr(got)) < 300 else repr(got)[:300],
          "" if ok else f"(wanted {want!r})"[:400])


if not DATA3 or not (Path(DATA3) / "SAVEGAME").is_dir() or not (Path(DATA3) / "STDPATCH.AD").is_file():
    print("skip: EOB3_DATA (with SAVEGAME and STDPATCH.AD) not set")
    sys.exit(0)

from aesop.res import ResFile
from aesop.boot import boot, MODE_CINE
from aesop.eye import EyeRuntime
from aesop.savefiles import working_dir
from aesop.headless import HeadlessHost

res = ResFile(Path(DATA3) / "EYE.RES")
base = Path(OUT) / "musicplay"
shutil.rmtree(base, ignore_errors=True)
wd = working_dir(Path(DATA3), base)
d = bytearray((wd / "ITEMS.TMP").read_bytes())
d[9 + 243], d[9 + 244], d[9 + 245], d[9 + 246] = 30, 3, 1, 3
(wd / "ITEMS.TMP").write_bytes(bytes(d))
h = HeadlessHost(input_script=[(60, ("key", 0x4800)), (100, ("key", 0x4800)), (150, ("click", 160, 175))],
                 max_frames=300)
made = {}


def factory(objects, vm):
    rt = EyeRuntime(res, wd, host=h, record=True)
    rt.attach(objects, vm)
    h.bind(rt, vm)
    made["rt"] = rt
    return rt


boot(res, mode=MODE_CINE, max_ops=None, runtime_factory=factory)
rt = made["rt"]
expect("the trail's cue: FORAD", [c for _f, c in h.cues], [542])
expect("nothing unknown", sorted(rt.unknown), [])

# review fixes: the game's sound switch stops a playing cue; init_sound turns sound back on
h.music_stops = 0
rt.music_resident = True
rt.call("play_sequence", [544, 542, 543], None)
rt.call("set_sound_status", [0], None)
expect("sound off stops the cue", h.music_stops >= 1, True)
rt.call("shutdown_sound", [], None)
rt.call("init_sound", [0], None)
h.effects.clear()
rt.call("sound_effect", [1], None)
expect("init_sound: sound on again", len(h.effects), 1)

# the window's host
from aesop import host as hostmod
import array
mono = array.array("h", [1, 2, 3])
expect("widen to 1/2/4 channels", [list(hostmod.widen(mono, c)) for c in (1, 2, 4)],
       [[1, 2, 3], [1, 1, 2, 2, 3, 3], [1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3]])
from aesop.miles_adlib import Timbres

hh = hostmod.Host(window=(640, 400))
hh.music_percent = 100
hh.load_timbres(Path(DATA3))
expect("timbres loaded", hh.timbres is not None, True)
t0 = time.perf_counter()
hh.play_music(res.entry(542).data, 542)
expect("starting a cue doesn't wait for it", time.perf_counter() - t0 < 0.05, True)   # Review Focus 5
deadline = time.time() + 2
while time.time() < deadline and not hh.music_playing():
    time.sleep(0.05)
expect("playing within 2 s", hh.music_playing(), True)
first = hh._music_thread
hh.play_music(res.entry(545).data, 545)                                              # Review Focus 2
time.sleep(0.3)
expect("the new cue replaced it", (hh.music_cue, first.is_alive()), (545, False))
hh.stop_music()
time.sleep(0.2)
expect("stopped", hh.music_playing(), False)

# music volume 0: no music
hh.music_percent = 0
hh.play_music(res.entry(542).data, 542)
time.sleep(0.3)
expect("volume 0: none", hh.music_playing(), False)
hh.music_percent = 100

# no STDPATCH.AD: no music, one log line; effects still play                        # Review Focus 1
hh.load_timbres(Path(OUT))
expect("no timbres", hh.timbres, None)
hh.play_music(res.entry(542).data, 542)
hh.play_music(res.entry(545).data, 545)
time.sleep(0.3)
expect("no music without the timbres", hh.music_playing(), False)
hh.play_effect(res.entry(res.find("SWING1")).data, 1)
expect("effects still play", hh.voices_busy() >= 1, True)
hh.close()

print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
