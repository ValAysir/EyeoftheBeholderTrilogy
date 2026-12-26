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


"""(EOB3 step E3-5) Sound effects: the scripts' banks (load_sound_block) and sound_effect, the
game's own sound switch, and the host playing them on at most 4 voices (dummy audio here).
Skips without EOB3_DATA (with SAVEGAME)."""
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
    print(("ok  " if ok else "FAIL"), label, got if ok or len(repr(got)) < 300 else repr(got)[:300],
          "" if ok else f"(wanted {want!r})"[:400])


from aesop.sound import SoundBank, to_pcm16, LEVEL_BASE

expect("8-bit -> 16-bit, 8 kHz -> 16 kHz", to_pcm16(bytes((128, 255, 0)), 8000, 16000),
       (0).to_bytes(2, "little", signed=True) * 2 + (127 << 8).to_bytes(2, "little", signed=True) * 2
       + (-128 << 8).to_bytes(2, "little", signed=True) * 2)
expect("odd-length / empty clip", (to_pcm16(b"", 8000, 44100), len(to_pcm16(b"\x80", 8000, 8000))), (b"", 2))

if not DATA3 or not (Path(DATA3) / "SAVEGAME").is_dir():
    print("skip: EOB3_DATA (with SAVEGAME) not set")
    sys.exit(0)

from aesop.res import ResFile
from aesop.boot import boot, MODE_CINE
from aesop.eye import EyeRuntime
from aesop.savefiles import working_dir
from aesop.headless import HeadlessHost

res = ResFile(Path(DATA3) / "EYE.RES")
base = Path(OUT) / "sound"
shutil.rmtree(base, ignore_errors=True)
wd = working_dir(Path(DATA3), base)
SWORD_HAND = (232, 18)                       # Sir Mikeal's weapon: a right click attacks
h = HeadlessHost(input_script=[(60, ("rclick", *SWORD_HAND))], max_frames=120)
made = {}


def factory(objects, vm):
    rt = EyeRuntime(res, wd, host=h, record=True)
    rt.attach(objects, vm)
    h.bind(rt, vm)
    made["rt"] = rt
    return rt


boot(res, mode=MODE_CINE, max_ops=None, runtime_factory=factory)
rt = made["rt"]
bank = rt.sounds
common = [i for i in range(LEVEL_BASE) if bank.clip(i)]
level = [i for i in range(LEVEL_BASE, LEVEL_BASE + 40) if bank.clip(i)]
expect("COMMON bank", len(common) >= 40, True)
expect("LEVEL bank from 50", len(level), 8)
expect("swing", bank.clip(1) == res.entry(res.find("SWING1")).data, True)
expect("graveyard steps at 50", bank.clip(50) == res.entry(res.find("GRAVSTP2")).data, True)
expect("the attack played SWING1", [e for _f, e in h.effects], [1])
expect("nothing unknown", sorted(rt.unknown), [])

# the game's own switch, and indexes it doesn't have
h.effects.clear()
rt.call("set_sound_status", [0], None)
rt.call("sound_effect", [1], None)
expect("sound off: not played", h.effects, [])
rt.call("set_sound_status", [1], None)
rt.call("sound_effect", [999], None)
rt.call("sound_effect", [-3], None)
expect("unknown index: nothing", h.effects, [])                   # Review Focus 3
rt.call("sound_effect", [1], None)
expect("on again", len(h.effects), 1)

# the window's host: 10 effects at once use at most 4 voices
from aesop import host as hostmod
hh = hostmod.Host(window=(640, 400))
hh.runtime = rt
for _ in range(10):
    hh.play_effect(bank.clip(1))
expect("at most 4 voices", 0 < hh.voices_busy() <= 4, True)          # Review Focus 4
hh.close()

print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
