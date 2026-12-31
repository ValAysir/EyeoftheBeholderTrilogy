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
"""(our addition) EOB3's music files (aesop.tracks3): which track goes with which place, the level's track
waiting for EOB3's own scenes, the two fights, the rest, the sounds' switch. The second part needs
EOB3_DATA (SAVEGAME)."""
from _env import DATA3, OUT  # (paths: see _env.py)
import os
import shutil
import sys
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


import wave

from aesop import tracks3 as T

LIST = ("01. Burial Glen", "02. Warriors Tomb 1", "03. Warriors Tomb 2", "04. Forest Trail", "05. Guildhall Quarter",
        "06. Mages Guild 1", "07. Mages Guild 2", "08. Mages Guild 3", "09. Mages Guild 4", "10. Lich",
        "11. Temple Quarter Ruins", "12. Temple of Lathander 1", "13. Temple of Lathander 2",
        "14. Temple of Lathander 3", "15. Temple of Lathander 4", "16. Bhaalspawn", "17. Camp", "18. Character Creation")
files = {n.lower(): Path(n) for n in LIST}
got = [str(T.find(files, T.NAMES[n]))[:2] for n in range(1, 15)]
expect("each level its own track", got, ["02", "03", "01", "04", "05", "06", "07", "08", "09", "11", "12", "13", "14", "15"])
expect("the fights, the camp, character creation", [str(T.find(files, T.CUES[c]))[:2] for c in (T.LICH, T.BOSS, T.CAMP, T.CHARGEN)],
       ["10", "16", "17", "18"])
expect("a number in front is only that", (T.plain("05. Guildhall Quarter"), T.plain("Mage's Guild 1"), T.plain("level07")),
       ("guildhallquarter", "magesguild1", "level07"))

if not DATA3 or not (Path(DATA3) / "SAVEGAME").is_dir():
    print("skip the rest: EOB3_DATA (with SAVEGAME) needed")
    print("FAILS:", fails)
    sys.exit(1 if fails else 0)

import paths
from aesop import acts3, host, savefiles

base = Path(OUT) / "eob3_tracks"
shutil.rmtree(base, ignore_errors=True)
music = base / "hires" / "eob3" / "music"
music.mkdir(parents=True)
for n in LIST:                                         # (short silences by the same names)
    with wave.open(str(music / f"{n}.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(22050)
        w.writeframes(bytes(2 * 22050 * 20))
real = paths.hires_dirs
paths.hires_dirs = lambda own, game: [str(base / "hires" / "eob3")] + list(real(own, game)) if game == "eob3" else real(own, game)

HOOKS, SEEN = {}, {}
tick = host.Host._pad_tick


def watch(self, ms):
    tick(self, ms)
    for at in sorted(k for k in HOOKS if k <= self.frames):
        HOOKS.pop(at)(self)


host.Host._pad_tick = watch


def play(script, hooks, **k):
    HOOKS.clear()
    HOOKS.update(hooks)
    SEEN.clear()
    host.run(DATA3, input_script=script, window=(640, 400), save_base=base / "saves", start="quick",
             **{"layout": "original", "graphics": "enhanced_smooth", **k})
    return SEEN


def look(name):
    def fn(h):
        t = h.tracks
        SEEN[name] = (t.box.playing.name[:2] if t.box.playing else None, t.held)
    return fn


def level(n, **what):
    """The party on level n, its bytes set, its creature there."""
    def fn(h):
        ob = h.runtime.objects
        ob.around[acts3.msg(h.runtime, "party pursued?")] = lambda i, a, p: 0
        ob.statics(0)[246] = n
        for cls, name in what.items():
            k = ob.cls(cls)
            ob.statics(n)[k.base + k.public[name]] = 1
    return fn


def creature(name):
    def fn(h):
        ob = h.runtime.objects
        SEEN["slot"] = next(i for i in range(1999, 1500, -1) if ob.list[i] is None)
        ob.list[SEEN["slot"]] = h.runtime.res.find(name)
        ob._statics[SEEN["slot"]] = bytearray(64) if hasattr(ob, "_statics") else None
    return fn


def gone(h):
    h.runtime.objects.list[SEEN["slot"]] = None


def sound(on):
    return lambda h: h.runtime.rt_set_sound_status([on])


s = play([(300, ("close",))], {
    110: look("graveyard"), 120: lambda h: h.play_music(h._resource("CHGEA"), 542), 130: look("scene"),
    140: lambda h: h.stop_music(), 150: look("after"), 160: level(4), 175: look("forest"),
    180: lambda h: h.rest_begin(), 195: look("rest"), 200: lambda h: h.rest_end(), 215: look("up"),
    220: sound(0), 230: look("off"), 235: sound(1), 250: look("on")})
expect("in the graveyard: Burial Glen", s["graveyard"], ("01", False))
expect("a scene of EOB3's with its own music: ours waits, then goes on", (s["scene"], s["after"]), (("01", True), ("01", False)))
expect("another level", s["forest"], ("04", False))
expect("resting: the camp's; then the level's again", (s["rest"], s["up"]), (("17", False), ("04", False)))
expect("sounds off, and on", (s["off"], s["on"]), ((None, False), ("04", False)))
s = play([(330, ("close",))], {
    110: level(8), 125: look("guild"), 130: level(8, magelvl3="B:lich_encountered"), 145: look("met"),
    150: creature("lich"), 165: look("lich"), 170: gone, 185: look("dead"),
    190: level(14, templvl4="B:god_encountered"), 205: look("top"), 210: creature("big evil bad guy"), 225: look("boss")})
expect("the Mages' Guild's third level; the lich's fight only with him there", (s["guild"], s["met"], s["lich"], s["dead"]),
       (("08", False), ("08", False), ("10", False), ("08", False)))
expect("the temple's top; the Bhaalspawn's fight", (s["top"], s["boss"]), (("15", False), ("16", False)))
s = play([(150, ("close",))], {130: look("own")}, graphics="original")
expect("the original graphics: no music files", s["own"], (None, False))


def chargen_track(h):
    SEEN["asked"] = h.tracks.play(T.CHARGEN), h.tracks.box.playing.name[:2]


play([(150, ("close",))], {130: chargen_track})
expect("character creation's", SEEN["asked"], (True, "18"))
print("FAILS:", fails)
sys.exit(1 if fails else 0)
