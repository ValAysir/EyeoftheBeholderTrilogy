"""(EOB3 step 111) The system's pointer, as EOB1/2's, in every view: EOB3's own arrow (Icons 0)
not drawn; anything else as the pointer (an item held) drawn - its hi-res icon in the enhanced
views - with the system's pointer hidden."""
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
    print(("ok  " if ok else "FAIL") + " " + label, got, "" if ok else f"(wanted {want!r})")


if not DATA3:
    print("skip: EOB3_DATA not set")
    sys.exit(0)

import pygame
from aesop import host

G = {}
drawn = []
for name in ("_draw_wide_pointer", "_draw_pointer", "_draw_scaled_pointer"):
    real = getattr(host.Host, name)

    def wrap(self, *a, _real=real, _name=name):
        drawn.append(_name)
        return _real(self, *a)
    setattr(host.Host, name, wrap)

orig = host.Host._pad_tick


def tick(self, ms):
    orig(self, ms)
    scr = self.runtime.screen
    icons = self.runtime.screen.res.find("Icons")
    if self.frames == 110:
        G["pointer"] = scr.pointer == (icons, 0)
        drawn.clear()
        scr.dirty = True
    elif self.frames == 112:
        G["arrow"] = (list(drawn), pygame.mouse.get_visible())
        G["keep"] = scr.pointer
        scr.pointer = (icons, 5)               # (a sword held)
        drawn.clear()
        scr.dirty = True
    elif self.frames == 114:
        G["item"] = (bool(drawn), pygame.mouse.get_visible())
        scr.pointer = G["keep"]
        scr.dirty = True
    elif self.frames == 118:                    # (review) a film: the system's pointer hidden in it
        real = self._play_film
        self._play_film = lambda name: G.__setitem__("film", (G.get("arrow", ([], None))[1], pygame.mouse.get_visible()))
        self.play_film("NOSUCH")
        self._play_film = real


host.Host._pad_tick = tick
b = Path(OUT) / "eob3_pointer"
for layout, graphics in (("original", "original"), ("original", "enhanced"), ("wide", "enhanced")):
    shutil.rmtree(b, ignore_errors=True)
    G.clear()
    host.run(DATA3, input_script=[(125, ("close",))], window=(1280, 800), save_base=b, layout=layout, start="quick",
             graphics=graphics, map_panel=False)
    tag = f"{layout} / {graphics}"
    expect(f"{tag}: the play screen's pointer is EOB3's arrow (Icons 0)", G.get("pointer"), True)
    expect(f"{tag}: the arrow: not drawn, the system's pointer shown", G.get("arrow"), ([], True))
    expect(f"{tag}: an item held: drawn, the system's pointer hidden", G.get("item"), (True, False))
    expect(f"{tag}: (review) a film from play: the system's pointer hidden in it", G.get("film"), (True, False))
host.Host._pad_tick = orig

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
