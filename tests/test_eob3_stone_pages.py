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
"""(our addition) EOB3's camp pages, conversations, journeys and scrolls in the common stone, as EOB1/2's:
a button for every line, the chosen one red, a click on a reply answering with it, the party still beside a
journey's picture; the original graphics left as they were. And EOB1/2's spell book in stone, EOB2's whole.
The EOB3 part needs EOB3_DATA (SAVEGAME)."""
from _env import DATA, DATA2, DATA3, OUT  # (paths: see _env.py)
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


import widescreen as W

expect("the wide layout's book: EOB1's place", [p.src for p in W.pieces(W.State(book=True)) if p.name == "book"], [W.SRC_BOOK])
area = (68, 121, 108, 56)
got = next(p for p in W.pieces(W.State(book=True, book_src=area)) if p.name == "book")
expect("... EOB2's: all of it, inside the same room", (got.src, got.dst[2] <= W.BOOK[2], got.dst[3] <= W.BOOK[3]),
       (area, True, True))
import games
import hud
import renderer


class Wide:
    W = W


for name, want in (("eob1", {}), ("eob2", {"book_src": area})):
    games.select(name)
    expect(f"... {name}'s book asks for", renderer.WideRenderer._book_src(Wide()), want)
games.select("eob1")

if not DATA3 or not (Path(DATA3) / "SAVEGAME").is_dir():
    print("skip the rest: EOB3_DATA (with SAVEGAME) needed")
    print("FAILS:", fails)
    sys.exit(1 if fails else 0)

from aesop import acts3, hires, host, party3

HOOKS, SEEN = {}, {}
tick = host.Host._pad_tick


def watch(self, ms):
    tick(self, ms)
    for at in sorted(k for k in HOOKS if k <= self.frames):
        HOOKS.pop(at)(self)


host.Host._pad_tick = watch


def calm(h):
    ob = h.runtime.objects
    ob.around[acts3.msg(h.runtime, "party pursued?")] = lambda i, a, p: 0


def play(script, hooks, **k):
    HOOKS.clear()
    HOOKS.update(hooks)
    SEEN.clear()
    base = Path(OUT) / "eob3_stone_pages"
    shutil.rmtree(base, ignore_errors=True)
    host.run(DATA3, input_script=script, window=(1280, 800), save_base=base, start="quick",
             **{"layout": "wide", "graphics": "enhanced_smooth", **k})
    return SEEN


def look(name):
    def fn(h):
        c = h.hires
        if c is None or not c.showing():
            SEEN[name] = None
            return
        SEEN[name] = {"words": [w[0] for w in c._words], "red": [w[0] for w in c._words if tuple(w[5]) == hires.CHOSEN],
                      "panels": len(c._panels), "spots": len(c.spots), "talk": c.ui.get("talk"),
                      "rows": getattr(h.wide_state, "rows", None), "typed": c.ui.get("typed"),
                      "menus": c.ui.get("menus"), "shades": len(c._shades), "out": c.ui.get("out")}
    return fn


def knights(h):
    """The Knights of Myth Drannor's meeting in the graveyard."""
    calm(h)
    ob = h.runtime.objects
    m = acts3.msg(h.runtime, "check for knights")
    for i in range(len(ob.list)):
        if ob.list[i] is not None and ob.class_of(i) == "graveyrd":
            ob.send(i, m, [])
            return


def road(h):
    calm(h)
    ob = h.runtime.objects
    h.runtime._table["rnd"] = lambda a: a[0]
    ob.send(ob.create("graveyard to mausoleum"), acts3.msg(h.runtime, "trigger"), [1, 0])


def scroll(h):
    calm(h)
    h.runtime.objects.send(465, acts3.msg(h.runtime, "use"), [])


CAMP = (110, ("key", "c"))
s = play([CAMP, (180, ("close",))], {160: look("camp")})["camp"]
expect("the camp: its lines, one of them red, on a panel with a button each", (
    [w for w in s["words"] if w in ("Rest", "Rest Until Healed", "Game Options", "Break Camp")], len(s["red"]), s["panels"] >= 10,
    s["talk"]), (["Rest", "Rest Until Healed", "Game Options", "Break Camp"], 1, True, None))
s = play([CAMP, (180, ("close",))], {160: look("camp")}, graphics="original")
expect("the original graphics: nothing of it", s["camp"], None)
s = play([CAMP, (180, ("close",))], {160: look("camp")}, layout="original")["camp"]
expect("the original layout, enhanced: the same buttons", (len(s["red"]), s["panels"] >= 10), (1, True))

s = play([CAMP, (140, ("text", "s")), (170, ("key", "return")), (300, ("close",))], {t: look(t) for t in range(190, 290, 4)})
seen = [v for v in s.values() if isinstance(v, dict) and v.get("typed")]
expect("naming a save: the name kept in its row, the cursor blinking", (
    all("Quick Start Party" in v["words"] for v in seen), {"_" in v["words"] for v in seen} == {True, False}), (True, True))

REPLY = "We are heroes from Waterdeep"


def click_second(h):
    look("asked")(h)
    (x, y, w, _h), _to = h.hires.spots[1]
    at = h.wide.to_screen((int(x + w / 2), int(y + 3)), h.wide_state)
    h.script[:0] = [(h.frames + 5, ("wclick", int(at[0]), int(at[1])))]


s = play([(330, ("close",))], {100: knights, 190: click_second, 280: look("after")})
expect("a conversation: a button for each reply", (s["asked"]["talk"], s["asked"]["spots"],
                                                   any(REPLY in w for w in s["asked"]["words"])), ("view", 2, True))
expect("... a click on the second answers with it", any("Waterdeep, eh?" in w for w in s["after"]["words"]), True)
pad = [(200, ("pad", "button", "dpad_down")), (204, ("pad", "button_up", "dpad_down")), (230, ("pad", "button", "a")),
       (234, ("pad", "button_up", "a")), (330, ("close",))]
s = play(pad, {100: knights, 190: look("asked"), 220: look("down"), 280: look("after")})
expect("... and the controller", (any(REPLY in w for w in s["asked"]["red"]), any(REPLY in w for w in s["down"]["red"]),
                                 any("Waterdeep, eh?" in w for w in s["after"]["words"])), (False, True, True))

s = play([(260, ("close",))], {90: look("before"), 100: road, 200: look("road")})
expect("a journey: its picture and words, Yes and No, all the party beside it", (
    s["road"]["talk"], s["road"]["spots"], s["road"]["rows"] == s["before"]["rows"],
    any("great tomb" in w for w in s["road"]["words"])), ("wide", 2, True, True))
s = play([(260, ("close",))], {100: scroll, 200: look("scroll")})["scroll"]
expect("a scroll read: words with no picture, the view kept", (s["talk"], any("journal" in w for w in s["words"])), ("none", True))


def hurt(h):
    calm(h)
    ob = h.runtime.objects
    b = ob.cls("PC").base
    ob.statics(32)[b + 171:b + 173] = (-4 & 0xffff).to_bytes(2, "little")
    acts3.attack(h, next(p for p in party3.party(h.runtime) if p.box == 1), 0)


s = play([(200, ("close",))], {100: hurt, **{t: look(t) for t in range(112, 190, 6)}})
expect("someone unconscious, a hand that just struck: darkened, and the hand light again after", (
    all(v["out"] == [0] for v in s.values()), max(v["shades"] for v in s.values()) >= 2, s[184]["shades"]), (True, True, 1))


# --- the rests after a cast and an attack: swept away, as EOB1/2's ---
MAGE = 34


def study(h):
    calm(h)
    ob = h.runtime.objects
    ob.statics(MAGE)[ob.cls("PC").base + party3.SPELL_CNT + 11] = 5
    acts3.attack(h, next(p for p in party3.party(h.runtime) if p.obj == MAGE), 1)


def cast(h):
    rt = h.runtime
    rt.objects.send(acts3.magic_object(rt), acts3.msg(rt, "spell selected"), [])
    acts3.attack(h, party3.party(rt)[0], 0)


def rest(name):
    def fn(h):
        c = h.hires
        SEEN[name] = {"rests": h._resting(), "over": list(c._over) if c is not None else None,
                      "shades": [r for r, _left in c._shades] if c is not None else None}
    return fn


def falling(v):
    return len(v) > 8 and all(a >= b for a, b in zip(v, v[1:])) and v[0] > 0.9 and v[-1] < 0.1


times = list(range(121, 300))
s = play([(310, ("close",))], {100: study, 120: cast, **{t: rest(t) for t in times}})
panel = [s[t]["rests"]["panel"] for t in times if s[t]["rests"]["panel"] is not None]
hand = [s[t]["rests"]["hands"][0, 0] for t in times if (0, 0) in s[t]["rests"]["hands"]]
expect("a cast: the spell panel's rest runs out smoothly", (falling(panel), len(set(panel)) > 30), (True, True))
expect("... an attack: the hand's too, in more than EOB3's own five steps", (falling(hand), len(set(hand)) > 10), (True, True))
mid = s[150]
expect("... the darkness over the whole panel, and on the book in the hand", (
    [r for r, _left in mid["over"]], 0 < mid["over"][0][1] < 1, len(mid["shades"])), ([hires.BOOK_AT + hires.BOOK_SIZE], True, 1))
expect("... all of it gone at the end", (s[299]["rests"], s[299]["over"], s[299]["shades"]),
       ({"hands": {}, "books": {}, "panel": None}, [], []))
s = play([(310, ("close",))], {100: study, 120: cast, 122: lambda h: h.runtime.objects.send(
    acts3.magic_object(h.runtime), acts3.msg(h.runtime, "deactivate"), []), 150: rest("shut")})["shut"]
expect("the panel shut: only the book in the hand", (s["over"], len(s["shades"]), s["rests"]["panel"]), ([], 1, None))
s = play([(200, ("close",))], {100: study, 120: cast, 150: rest("own")}, graphics="original")["own"]
expect("the original graphics: EOB3's own hatching", (s["over"], s["shades"]), (None, None))
print("FAILS:", fails)
sys.exit(1 if fails else 0)
