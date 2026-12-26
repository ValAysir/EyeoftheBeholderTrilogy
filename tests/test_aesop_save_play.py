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


"""(EOB3 step E3-4) A save's round trip: at the graveyard's trail, save "Graveyard Two!" in slot 2
(a Backspace typed on the way); follow the trail to the forest; camp -> Restore Game -> slot 2:
back at the trail on level 3. Then a fresh start: title menu -> Continue -> slot 2 -> the same
place. And the window: Shift+A then b is typed as "Ab". Skips without EOB3_DATA (with SAVEGAME)."""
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


if not DATA3 or not (Path(DATA3) / "SAVEGAME").is_dir():
    print("skip: EOB3_DATA (with SAVEGAME) not set")
    sys.exit(0)

from aesop.res import ResFile
from aesop.boot import boot, MODE_CINE, MODE_INTR
from aesop.eye import EyeRuntime
from aesop.savefiles import working_dir, read_dir
from aesop.headless import HeadlessHost

res = ResFile(Path(DATA3) / "EYE.RES")
CAMP_SAVE, CAMP_RESTORE, BREAK_CAMP, SLOT2 = (85, 73), (85, 82), (85, 54), (60, 29)
CONTINUE = (160, 118)
base = Path(OUT) / "saveplay"
shutil.rmtree(base, ignore_errors=True)
wd = working_dir(Path(DATA3), base)
d = bytearray((wd / "ITEMS.TMP").read_bytes())
d[9 + 243], d[9 + 244], d[9 + 245], d[9 + 246] = 30, 3, 1, 3        # beside the trail, facing it
(wd / "ITEMS.TMP").write_bytes(bytes(d))


def run(mode, script, frames):
    h = HeadlessHost(input_script=script, max_frames=frames)
    made = {}

    def factory(objects, vm):
        rt = EyeRuntime(res, wd, host=h, record=True)
        rt.attach(objects, vm)
        h.bind(rt, vm)
        made["rt"] = rt
        return rt

    boot(res, mode=mode, max_ops=None, runtime_factory=factory)
    rt = made["rt"]
    k = rt.objects.statics(0)
    return rt, (k[246], k[243], k[244], k[245])


script = [(60, ("key", 0x63)), (100, ("click", *CAMP_SAVE)), (160, ("click", *SLOT2)),
          (200, ("text", "Graveyard TwX")), (240, ("key", 8)), (250, ("text", "o!")), (270, ("key", 13)),
          (320, ("click", *BREAK_CAMP)),
          (370, ("key", 0x4800)), (410, ("key", 0x4800)), (460, ("click", 160, 175)),   # the trail, "Yes"
          (560, ("key", 0x63)), (600, ("click", *CAMP_RESTORE)), (660, ("click", *SLOT2))]
rt, where = run(MODE_CINE, script, 800)
names = read_dir(wd / "SAVEGAME.DIR")
expect("typed name, Backspace and all", names[1], "Graveyard Two!")
expect("went to the forest", 4 in rt.level_loads, True)
expect("restored: back at the trail on level 3", where, (3, 30, 3, 1))
expect("nothing unknown", sorted(rt.unknown), [])

# a fresh start: the title menu's Continue -> slot 2
rt, where = run(MODE_INTR, [(10, ("click", *CONTINUE)), (70, ("click", *SLOT2))], 200)
expect("continue from slot 2", where, (3, 30, 3, 1))

# the window: Shift+A, b -> "Ab" (typed characters keep their case in menus)
import pygame
from aesop import host as hostmod
h = hostmod.Host(window=(640, 400))


class Ev:
    def __init__(self):
        self.keys = []

    def key_down(self, code):
        self.keys.append(code)


class RT:
    events = Ev()
    objects = None


h.runtime = RT()
for key, uni, mod in ((pygame.K_a, "A", pygame.KMOD_SHIFT), (pygame.K_b, "b", 0)):
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key, unicode=uni, mod=mod, scancode=0))
h._window_input()
expect("Shift+A, b", RT.events.keys, [65, 98])
h.close()

print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
