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

"""EOB3's camp in pages (aesop.camp3): Preferences and Game Options as EOB1/2's, each line doing its
thing; Esc and B a page back; hands stand still behind the menu; no gambit acts behind it, the
inventory under it or not; the load list's three buttons; a thrown item that's come back isn't on
the map; the title's painted lines gone under ours."""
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


import eob3_pad
import settings
from aesop import acts3, automap3, camp3, gambits3, host, party3, saves3

KEPT = {}
settings.save = lambda **v: KEPT.update(v)           # (nothing written)
HOOKS, SEEN = {}, {}
_tick = host.Host._pad_tick


def tick(self, ms):
    _tick(self, ms)
    for at in sorted(k for k in HOOKS if k <= self.frames):
        HOOKS.pop(at)(self)


host.Host._pad_tick = tick


def run(name, script, hooks, layout="wide", graphics="enhanced_smooth", start="quick"):
    HOOKS.clear()
    HOOKS.update(hooks)
    SEEN.clear()
    base = Path(OUT) / f"eob3_camp_pages_{name}"
    shutil.rmtree(base, ignore_errors=True)
    host.run(DATA3, input_script=script + [(max([t for t, _a in script] + list(hooks)) + 10, ("close",))],
             window=(1280, 800), save_base=base, layout=layout, graphics=graphics, start=start)
    return SEEN


def keys(at, *names):
    return [(at + 5 * i, ("key", n)) for i, n in enumerate(names)]


def press(at, name):
    return [(at, ("pad", "button", name)), (at + 4, ("pad", "button_up", name))]


def calm(h):
    h.runtime.objects.around[acts3.msg(h.runtime, "party pursued?")] = lambda i, a, p: 0


def look(name):
    def fn(h):
        _m, S = h.camp.menu()
        SEEN[name] = {"page": h.camp.page if h.camp.ours(S) else None, "line": None if S is None else S[0],
                      "words": [h.camp.words(w) for w, _d in camp3.PAGES[h.camp.page]], "screen": h._pad_screen(),
                      "god": h.god, "percent": h.music_percent, "effects": h.effects_on, "smooth": h.smooth_moves,
                      "list": [(w, lit) for w, _b, lit in h.saves3.buttons()]}
    return fn


CAMP = [(110, ("key", "c"))]
D = "down"
for layout, graphics in (("wide", "enhanced_smooth"), ("original", "original")):
    s = run("prefs", CAMP + keys(124, D, D, D, D, D, D, D, "return") + keys(180, "return", D, "return", D, "left", D)
            + keys(210, "return", D, "return", D, "return", D, "return", D, "return", D, "return", D, "return") + keys(282, "escape")
            + keys(300, "escape"),
            {100: calm, 172: look("prefs"), 276: look("changed"), 292: look("back"), 320: look("out")}, layout, graphics)
    expect(layout + ": Preferences, EOB1/2's lines", (s["prefs"]["page"], s["prefs"]["line"], s["prefs"]["words"]),
           ("prefs", 0, ["Show Numbers: OFF", "Tunes are ON", "Music volume: 100%", "Sounds are ON", "Combat log is ON", "Hit effects are OFF", "Rumble is ON",
                         "Buttons: Xbox", "Movement: Instant", "God mode is OFF", "Back"]))
    expect("... each changed, on its line still", (s["changed"]["line"], s["changed"]["words"][:-1]),
           (9, ["Show Numbers: ON", "Tunes are OFF", "Music volume: 90%", "Sounds are OFF", "Combat log is OFF", "Hit effects are ON", "Rumble is OFF",
                "Buttons: PlayStation", "Movement: Smooth", "God mode is ON"]))
    expect("... and in force", [s["changed"][k] for k in ("percent", "effects", "smooth", "god")], [0, False, True, True])
    expect("... kept in the settings, but god mode", KEPT, {"tunes": False, "effects": False, "music_volume": 90, "combat_log": False, "hit_effects": True,
                                                              "rumble": False, "buttons": "playstation", "smooth_moves": True})
    expect("Esc: back on the camp's own page, its line", (s["back"]["page"], s["back"]["line"]), ("camp", 7))
    expect("Esc again: the camp broken", s["out"]["screen"], "dungeon")
    KEPT.clear()

s = run("options", CAMP + [e for i in range(8) for e in press(112 + 6 * i, "dpad_down")] + press(160, "a") + press(180, "a")
        + press(210, "dpad_left") + press(230, "b") + press(260, "b") + press(290, "b"),
        {100: calm, 102: lambda h: (h.saves3.save(saves3.QUICK), h.saves3.save(saves3.AUTO)), 170: look("options"),
         200: look("list"), 222: look("quick"), 250: look("again"), 280: look("camp"), 310: look("out")})
expect("the controller: Game Options", (s["options"]["page"], s["options"]["words"]),
       ("options", ["Load Game", "Save Game", "Drop Character", "Quit Game", "Back"]))
expect("Load Game: three buttons under the list", s["list"]["list"], [("QUICK", False), ("AUTO", False), ("CANCEL", None)])
expect("... left: QUICK", s["quick"]["list"], [("QUICK", True), ("AUTO", False), ("CANCEL", False)])
expect("B: off the list, off the page, out of the camp",
       [(s[k]["page"], s[k]["screen"]) for k in ("again", "camp", "out")],
       [("options", "menu"), ("camp", "menu"), (None, "dungeon")])


# --- hands and gambits behind the menu
def rests(h):
    ob = h.runtime.objects
    b = ob.cls("PC").base
    S = ob.statics(party3.party(h.runtime)[0].obj)
    return bytes(S[b + party3.HAND_TIMERS:b + party3.HAND_TIMERS + 8]), bytes(S[b + party3.H_STAT:b + party3.H_STAT + 2])


def hand(name):
    def fn(h):
        SEEN[name] = rests(h)
        SEEN[name + " busy"] = gambits3.busy(h)
        SEEN[name + " free"] = not any(party3.party(h.runtime)[0].busy_hands)
    return fn


def swing(h):
    gambits3.Doer(h).attack(party3.party(h.runtime)[0], 0)


for off in (1, 8, 20, 35):
    s = run("hands", [(118 + off, ("key", "c")), (270, ("text", "b"))],
            {100: calm, 118: swing, 130 + off: hand("in"), 180: hand("on"), 260: hand("late"), 360: hand("out")})
    expect(f"a hand resting {off} frames before the camp stands still in it, and is free after",
           (s["in"] == s["on"] == s["late"], s["late busy"], s["out busy"], s["out free"]), (True, True, False, True))
x, y = eob3_pad.centre(eob3_pad.PORTRAITS[1])
s = run("under", [(105, ("click", x, y)), (120, ("key", "c")), (170, ("text", "b"))],
        {100: calm, 118: look("inv"), 119: hand("inv"), 160: hand("camp"), 161: look("camp"), 210: hand("out")})
expect("the inventory open: gambits act; the camp over it: they wait, and the pad has the menu",
       (s["inv"]["screen"] if isinstance(s["inv"], dict) else "inventory", s["inv busy"], s["camp"]["screen"], s["camp busy"],
        s["out busy"]), ("inventory", False, "menu", True, False))


# --- a thrown item that's come back
def thrown(h):
    rt = h.runtime
    ob = rt.objects
    lv, x, y, _f = h._party()
    pc = party3.party(rt)[0]
    item = pc.carried[0]
    S = ob.statics(item)
    was = bytes(S[:10])
    S[party3.EX], S[party3.EY], S[party3.ELVL] = x, y, lv
    held = automap3.things(rt, lv).get(y * 32 + x)
    S[0:2] = b"\xff\xff"
    SEEN["map"] = (held, automap3.things(rt, lv).get(y * 32 + x))
    S[:10] = was


s = run("map", [], {100: calm, 110: thrown})
expect("an item back in the pack isn't on the map, one on the floor is", s["map"], (None, automap3.ITEM))


# --- the title's menu
def title(h):
    scr = h.runtime.screen
    reps = h.hires.reps
    reps._has[reps.res.find("Menu shapes"), 0] = None       # (as without hires/eob3/ui/menu_shapes)
    h.hires.ui["title"] = h._party() is None and h._title_up()
    out = h.hires.base(scr.pixels)
    SEEN["title"] = (h.hires.ui["title"], len(h.hires._runs), sum(a != b for a, b in zip(out, scr.pixels)) > 400,
                     all(a == b for a, b in zip(out[:100 * 320], scr.pixels[:100 * 320])))


s = run("title", [], {200: title}, start="menu")
expect("the title: its painted lines taken out under ours, the rest untouched", s["title"], (True, 5, True, True))


def redrawn(h):
    """With a title picture of the player's (any picture will do): the lines moved, a click moved back."""
    hi = h.hires
    hi.reps._has[hi.reps.res.find("Menu shapes"), 0] = hi.reps.pack.find("ui/layout/window")
    hi.reps.overlays(hi.reps.res.find("Menu shapes"), 0)
    hi.ui["title"] = True
    hi.begin(h.runtime.screen)
    rows = sorted(r.y for r in hi._runs)
    theirs = sorted(r.y for r in h.runtime.screen.text_runs if r.text.strip())
    SEEN["redrawn"] = (rows, theirs, [(hi.to_theirs((160, y + 3))[1] - 107) // 8 for y in rows])


def point(h):
    redrawn(h)
    w, t = h.canvas.get_size()
    h._window_mouse("move", (w // 2, round(147 * t / 200)))       # (on the last line, as shown)


def lit(h):
    pal = h.runtime.screen.palette
    SEEN["lit"] = max((r for r in h.runtime.screen.text_runs if r.text.strip()), key=lambda r: sum(tuple(pal[r.fg])[:3])).text


s = run("redrawn", [], {200: point, 215: lit}, start="menu")
expect("a redrawn title: its lines centred, each answering where it shows", s["redrawn"],
       ([108, 117, 126, 135, 144], [103, 111, 119, 127, 135], [0, 1, 2, 3, 4]))
expect("... the mouse on the last: lit", s["lit"].strip(), "Abandon the Quest")
print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
