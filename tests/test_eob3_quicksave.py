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

"""(EOB3, our addition) F5 / F8, the autosave on a new level, QUICK and AUTO in the Restore
Game list (mouse, keys, pad), Continue. Needs EOB3_DATA (with SAVEGAME)."""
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


if not DATA3 or not (Path(DATA3) / "SAVEGAME").is_dir():
    print("skip: EOB3_DATA (with SAVEGAME) needed")
    sys.exit(0)

from aesop import host, party3, savefiles, saves3

HOOKS, SEEN = {}, {}
tick = host.Host._pad_tick


def watch(self, ms):
    tick(self, ms)
    for name in HOOKS.pop(self.frames, ()):
        SEEN[name] = look(self) if isinstance(name, str) else name(self)


def look(h):
    rt = h.runtime
    if h._party() is None:
        return None
    p = party3.party(rt)
    return {"place": h._party(), "hp": [c.hp for c in p], "names": [c.name for c in p], "screen": h._pad_screen(),
            "said": h.messages.current.strip(), "gambits": {k: v["list"] for k, v in h.gambit_state.items() if v["list"]},
            "depth": (rt.objects.depth, h.dungeon_depth), "items": things(h), "pointer": h.pad_map.look.holding()}


def things(h):
    ob = h.runtime.objects
    return sorted((i, ob.class_of(i)) for i in range(100, 1000)
                  if ob.lookup(i) >= 0 and ob.is_a(ob.class_of(i), "items"))


host.Host._pad_tick = watch


def run(script, hooks, base="saves", fresh=False, start="quick", **kw):
    b = Path(OUT) / f"eob3_{base}"
    if fresh:
        shutil.rmtree(b, ignore_errors=True)
    HOOKS.clear()
    for at, *names in hooks:
        HOOKS[at] = names
    kw.setdefault("layout", "original")
    code, h = host.run(DATA3, input_script=script, window=(640, 400), save_base=b, start=start, **kw)
    return code, h, b / "eob3" / "SAVEGAME"


def hurt(h):
    p = party3.party(h.runtime)[0]
    S, b = h.runtime.objects.statics(p.obj), h.runtime.objects.cls("PC").base
    S[b + party3.HPTS] = 41


def gambit(h):
    h.set_gambits(party3.party(h.runtime)[0].obj, [["hp50", "potion"]], True)


# --- F8 with nothing saved; F5; changes; F8 -------------------------------------------------
code, h, d = run([(110, ("key", "f8")), (140, ("key", "f5")), (200, ("key", "right")), (240, ("key", "f8")),
                  (400, ("key", "f8")), (520, ("close",))],
                 [(90, "start"), (120, "none"), (135, gambit), (160, "saved"), (195, hurt), (230, "after"),
                  (350, "loaded"), (500, "again")], fresh=True)
expect("ends well", code, 0)
expect("F8 with no quick save says so", SEEN["none"]["said"], saves3.MSG_NONE)
expect("F5 says it saved", SEEN["saved"]["said"], saves3.MSG_SAVED)
expect("the slot is whole", savefiles.has_slot(d, saves3.QUICK), True)
expect("EOB3's own slots untouched", [n for n in savefiles.read_dir(d / "SAVEGAME.DIR") if n], [savefiles.QUICK_START])
expect("hurt since (the gambit may have drunk a potion)", SEEN["after"]["hp"][0] != SEEN["saved"]["hp"][0], True)
for when in ("loaded", "again"):
    expect(f"F8 ({when}): the place, hit points, names, items as saved",
           [SEEN[when][k] for k in ("place", "hp", "names", "items")],
           [SEEN["saved"][k] for k in ("place", "hp", "names", "items")])
expect("... the gambits too", SEEN["loaded"]["gambits"], SEEN["saved"]["gambits"])
expect("... said, in the dungeon", (SEEN["loaded"]["said"], SEEN["loaded"]["screen"]), (saves3.MSG_LOADED[saves3.QUICK], "dungeon"))
expect("... the scripts at the depth they wait at", SEEN["again"]["depth"][0], SEEN["again"]["depth"][1])
expect("no autosave made by loading", savefiles.has_slot(d, saves3.AUTO), False)

# --- another level: the autosave; F5 in a menu; a dead party ----------------------------------
moved = {}


def go(h):
    k = h.runtime.objects.statics(0)
    moved["from"] = h._party()
    h.saves3.level = h._party()[0] + 1          # (as if it had been on another level a moment ago)


code, h, d = run([(130, ("key", "c")), (160, ("key", "f5")), (200, ("close",))], [(100, go), (120, "auto"), (180, "camp")])
expect("arriving at another level: the autosave", savefiles.has_slot(d, saves3.AUTO), True)
base = d.parent.parent
expect("... and Continue has it, by name", savefiles.last_saved(base),
       (saves3.AUTO, f"Autosave (level {moved['from'][0]})"))
expect("F5 in the camp: nothing said", SEEN["camp"]["said"] in (saves3.MSG_SAVED, saves3.MSG_CANT), False)

code, h, _ = run([(200, ("close",))], [(150, "cont")], start="last")
expect("Continue goes straight in to it", (SEEN["cont"]["place"], SEEN["cont"]["screen"]), (moved["from"], "dungeon"))

# a real one: the graveyard's trail (31,3) east to the forest, on foot, then "Yes"
shutil.rmtree(Path(OUT) / "eob3_trip", ignore_errors=True)
run([(130, ("key", "f5")), (180, ("close",))], [], base="trip")
tripdir = Path(OUT) / "eob3_trip" / "eob3" / "SAVEGAME"
savefiles.patch_place(tripdir / f"ITEMS_{saves3.QUICK}.BIN", 3, 30, 3, 1)
code, h, _ = run([(60, ("key", "up")), (100, ("key", "up")), (150, ("click", 160, 175)), (320, ("close",))],
                 [(310, "forest")], base="trip", start="last")
expect("walked into the forest: the autosave", (SEEN["forest"]["place"][0], savefiles.last_saved(tripdir.parent.parent)),
       (4, (saves3.AUTO, "Autosave (level 4)")))
code, h, _ = run([(150, ("close",))], [(130, "back")], base="trip", start="last")
expect("... Continue: in the forest again, everything there", [SEEN["back"][k] for k in ("place", "hp", "items")],
       [SEEN["forest"][k] for k in ("place", "hp", "items")])

# --- the Restore Game list ------------------------------------------------------------------------
TITLE_LIST = [(20, ("click", 160, 118))]


def focus(h):
    return h.saves3.list_up(), h.saves3.focus


def press(at, name):
    return [(at, ("pad", "button", name)), (at + 4, ("pad", "button_up", name))]


def texts(h):
    h.present()
    h.pg.image.save(h.canvas, str(Path(OUT) / "eob3_saves_list.png"))
    return True


code, h, _ = run(TITLE_LIST + press(70, "dpad_right") + press(90, "dpad_left") + press(120, "a") + [(300, ("close",))],
                 [(80, focus), (100, focus, texts), (270, "pad")], start="title")
expect("the pad: left picks out QUICK", SEEN[focus], (True, saves3.QUICK))
expect("... A loads it, from the title", SEEN["pad"]["said"], saves3.MSG_LOADED[saves3.QUICK])

x0, y0, x1, y1 = saves3.CHOICES[saves3.AUTO][1]
at = ((x0 + x1) // 2 * 2, (y0 + y1) // 2 * 2)
code, h, _ = run(TITLE_LIST + [(80, ("wclick", *at)), (300, ("close",))], [(270, "mouse")], start="title")
expect("the mouse on AUTO", SEEN["mouse"]["said"], saves3.MSG_LOADED[saves3.AUTO])

code, h, _ = run([(110, ("key", "c")), (130, ("text", "s")), (170, ("key", "left")), (190, ("key", "escape")),
                  (260, ("close",))], [(180, focus)])
expect("the Save Game list has none of it", SEEN[focus], (False, None))

# --- a damaged save ----------------------------------------------------------------------------------
f = d / f"ITEMS_{saves3.QUICK}.BIN"
f.write_bytes(f.read_bytes()[:5000])
code, h, _ = run([(110, ("key", "f8")), (200, ("close",))], [(150, "broken")])
expect("a damaged quick save isn't loaded; the game goes on", (code, SEEN["broken"]["screen"], SEEN["broken"]["said"]),
       (0, "dungeon", saves3.MSG_NONE))
savefiles.note_saved(base, saves3.QUICK, "Quick Save")
code, h, _ = run([(80, ("close",))], [(60, lambda h: SEEN.__setitem__("title", h._in_menu()))], start="last")
expect("Continue with a damaged one: the title", (code, SEEN["title"]), (0, True))

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
