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
"""(EOB3, our additions as EOB1/2's) Thrown items come back when walked over; the inventory over
its character's own side, in the common stone art. Needs EOB3_DATA (with SAVEGAME)."""
from _env import DATA3, OUT  # (paths: see _env.py)
import os
import shutil
import sys
import time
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

left, right = (W.pieces3(W.State3(inventory=True, side=s)) for s in ("left", "right"))
expect("the inventory on the left: its place, the right column's boxes",
       ([p.dst for p in left if p.name == "inventory"], [p.name for p in left if p.name.startswith("box")]),
       ([W.inventory_rect("left")], ["box1", "box3"]))
expect("... on the right: the left column's", [p.name for p in right if p.name.startswith("box")], ["box0", "box2"])

if not DATA3 or not (Path(DATA3) / "SAVEGAME").is_dir():
    print("skip: EOB3_DATA (with SAVEGAME) needed for the rest")
    sys.exit(1 if fails else 0)

import eob3_pad
from aesop import acts3, hires, host, party3

HOOKS, SEEN = {}, {}
tick = host.Host._pad_tick


def watch(self, ms):
    tick(self, ms)
    fn = HOOKS.pop(self.frames, None)
    if fn is not None:
        fn(self)


host.Host._pad_tick = watch
DAGGER, BOW, ARROWS = 100, 151, (153, 154, 155)          # (lying about the graveyard in a new game)
A, B = 32, 33                                            # (the first two characters)


def word(S, at, v=None):
    if v is None:
        return int.from_bytes(S[at:at + 2], "little", signed=True)
    S[at:at + 2] = (v & 0xFFFF).to_bytes(2, "little")


def arm(h):
    """A dagger in A's first hand, a bow in B's and three arrows in B's quiver."""
    ob = h.runtime.objects
    inv = ob.cls("PC").base + party3.INVENTORY
    for who, item in ((A, DAGGER), (B, BOW)):
        S = ob.statics(who)
        word(S, inv + 26, word(S, inv + 32))               # (what was there: the pack's last place)
        word(S, inv + 32, item)
        word(ob.statics(item), 0, who)
    for a in ARROWS:
        word(ob.statics(0), 241, a)
        ob.send(0, acts3.msg(h.runtime, "add arrow to quiver"), [B, a])


def attack(who):
    return lambda h: acts3.attack(h, party3.party(h.runtime)[who], 0)


def state(name):
    def f(h):
        ob = h.runtime.objects
        SEEN[name] = {"hand": h.thrown._inventory(A)[16], "arrows": word(ob.statics(B), ob.cls("PC").base + party3.ARROWS),
                      "marks": dict(h.thrown.marks), "said": h.messages.done[-2:] + [h.messages.current.strip()],
                      "dagger": word(ob.statics(DAGGER), 0)}
    return f


def run(script, hooks, start="quick", fresh=False, **kw):
    b = Path(OUT) / "eob3_thrown"
    if fresh:
        shutil.rmtree(b, ignore_errors=True)
    HOOKS.clear()
    HOOKS.update(hooks)
    kw.setdefault("layout", "original")
    kw.setdefault("window", (640, 400))
    return host.run(DATA3, input_script=script, save_base=b, start=start, **kw)


WALK = [(210, ("key", "up")), (225, ("key", "up")), (240, ("key", "up"))]
run([(202, ("key", "f5"))] + WALK + [(280, ("close",))],
    {100: arm, 106: attack(0), 160: attack(1), 200: state("thrown"), 235: state("before"), 262: state("after")}, fresh=True)
expect("thrown and shot: gone from hand and quiver, marked",
       (SEEN["thrown"]["hand"] != DAGGER, SEEN["thrown"]["arrows"], sorted(SEEN["thrown"]["marks"])), (True, 2, [DAGGER, ARROWS[2]]))
expect("a square short of them: still there", sorted(SEEN["before"]["marks"]), [DAGGER, ARROWS[2]])
expect("walked over: the dagger in the hand, the arrow in the quiver, the marks gone",
       (SEEN["after"]["hand"], SEEN["after"]["arrows"], SEEN["after"]["marks"], SEEN["after"]["dagger"]), (DAGGER, 3, {}, A))
expect("... said", [any(w in s for s in SEEN["after"]["said"]) for w in ("gets the dagger back.", "gets the arrow back.")],
       [True, True])

run([(110, ("key", "up")), (125, ("key", "up")), (140, ("key", "up")), (190, ("close",))],
    {90: state("loaded"), 170: state("then")}, start="last")
expect("saved between: the marks kept, and it still comes back",
       (sorted(SEEN["loaded"]["marks"]), SEEN["then"]["hand"], SEEN["then"]["arrows"]), ([DAGGER, ARROWS[2]], DAGGER, 3))


def blocked(h):
    """The hand and the belt taken since: into the pack; nothing free: it stays on the floor."""
    ob = h.runtime.objects
    S, inv = ob.statics(A), ob.cls("PC").base + party3.INVENTORY
    before = bytes(S[inv:inv + 52])
    for k in (16, 21, 22, 23):
        word(S, inv + 2 * k, 992)
    SEEN["pack"] = h.thrown._slot_for(A, 16, DAGGER)
    for k in range(14):
        word(S, inv + 2 * k, 992)
    SEEN["full"] = h.thrown._slot_for(A, 16, DAGGER)
    S[inv:inv + 52] = before


run([(130, ("close",))], {110: blocked})
expect("the hand and belt full: the pack", SEEN["pack"] in range(14), True)
expect("no room at all: left lying", SEEN["full"], None)

# --- the inventory: its side, the stone -------------------------------------------------------------
art = [d for d in __import__("paths").hires_dirs(None, "eob3") if (Path(d) / "ui/layout/inventory.png").is_file()]


def press(at, name):
    return [(at, ("pad", "button", name)), (at + 4, ("pad", "button_up", name))]


def look(name):
    def f(h):
        t = time.perf_counter()
        h.present()
        ms = (time.perf_counter() - t) * 1000
        h.pg.image.save(h.canvas, str(Path(OUT) / f"eob3_stone_{name}.png"))
        SEEN[name] = {"side": h.wide_state.side, "stone": h.hires._stone if h.hires else None, "ms": round(ms),
                      "words": [r.text for r in h.hires._runs] if h.hires else [], "frame": h.pad_frame_shown}
    return f


def slot_click(h):
    """The window's mouse on A's first pack slot, the inventory on the left."""
    x0, y0, x1, y1 = eob3_pad.PACK[0]
    qx, qy = hires._stone_to_game(*hires.STONE_QUIVER)
    SEEN["quiver"] = h._logical(h.wide.to_screen((qx - 6, qy), h.wide_state))
    SEEN["at"] = h.wide.to_game(h.wide.to_screen(((x0 + x1) // 2, (y0 + y1) // 2), h.wide_state), h.wide_state)


code, h = run(press(110, "start") + press(170, "rb") + press(220, "rb") + press(270, "lb") + press(290, "lb")
              + [(330, ("click", *((a + b) // 2 for a, b in zip(eob3_pad.NEXT[:2], eob3_pad.NEXT[2:])))), (390, ("close",))],
              {150: look("first"), 155: slot_click, 205: look("info"), 255: look("gambits"), 375: look("second")},
              layout="wide", graphics="enhanced_smooth", window=(1280, 800))
expect("the first character's: on the left", SEEN["first"]["side"], "left")
expect("the second's: on the right", SEEN["second"]["side"], "right")
x0, y0, x1, y1 = eob3_pad.PACK[0]
expect("a click there reaches the slot", x0 <= SEEN["at"][0] <= x1 and y0 <= SEEN["at"][1] <= y1, True)
if art:
    expect("the pages in stone", [SEEN[n]["stone"] for n in ("first", "info", "gambits")], ["equipment", "plain", "plain"])
    expect("HP and FOOD: the art's own", [w for w in SEEN["first"]["words"] if w.strip() in ("HP", "FOOD")], [])
    expect("the character page's words", "STRENGTH" in SEEN["info"]["words"], True)
    expect("the gambits page's words, not the ones under them",
           (any("GAMBITS" in w.upper() for w in SEEN["gambits"]["words"]), "STRENGTH" in SEEN["gambits"]["words"]), (True, False))
    expect("no slot frame on the character page", (SEEN["first"]["frame"], SEEN["info"]["frame"]), (True, False))
    off = max(max(abs(a - (r[0] + r[2] + 1) / 2), abs(b - (r[1] + r[3] + 1) / 2)) for r in (eob3_pad.PACK + eob3_pad.BODY)[:-1]
              for a, b in [hires.stone_slot((r[0] + r[2] + 1) / 2, (r[1] + r[3] + 1) / 2) or (99, 99)])
    expect("every slot of EOB3's has the art's beside it", off <= 3, True)
    q = eob3_pad.BODY[-1]
    expect("the art's quiver is EOB3's (which lies further right)",
           q[0] <= SEEN["quiver"][0] <= q[2] and q[1] <= SEEN["quiver"][1] <= q[3], True)
print("   (drawing:", {n: SEEN[n]["ms"] for n in ("first", "info", "gambits", "second")}, "ms)")

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
