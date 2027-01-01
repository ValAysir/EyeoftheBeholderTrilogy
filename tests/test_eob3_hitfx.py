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

"""(our addition) hitfx in EOB3 (aesop.hits3): a blow's slash and its damage on the monster struck, where EOB3 draws it;
an arrow's number alone; each monster of a square its own place; nothing when switched off."""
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


if not DATA3:
    print("skip: EOB3_DATA not set")
    sys.exit(0)

import hitfx
import pygame
from aesop import acts3, gambits3, host, party3
from aesop.gambits3 import DELTAS

SEEN, HOOKS, BUSY = {}, {}, [False]
gambits3.update = lambda *a, **k: None
_tick = host.Host._pad_tick


def tick(self, ms):
    _tick(self, ms)
    if BUSY[0]:
        return
    for at in sorted(k for k in HOOKS if k <= self.frames):
        BUSY[0] = True
        HOOKS.pop(at)(self)
        BUSY[0] = False


host.Host._pad_tick = tick


def send(h, obj, name, *args):
    return h.runtime.objects.send(obj, acts3.msg(h.runtime, name), list(args))


def put(h, cls, region):
    """A monster of ours in front of the party, strong enough for all of this."""
    ob = h.runtime.objects
    lv, x, y, f = party3.party_place(h.runtime)
    i = ob.create_program(next(n for n in range(1750, len(ob.list)) if ob.list[n] is None), cls)
    send(h, i, "place", x + DELTAS[f][0], y + DELTAS[f][1], lv, region)
    ob.statics(i)[party3.EREGION] = region
    at = ob.cls("NPC").base + party3.HITPTS
    ob.statics(i)[at:at + 2] = (900).to_bytes(2, "little")
    return i


def two(h):
    """Two side by side: each seen at its own place."""
    f = h._party()[3]
    send(h, 0, "draw view", 0)
    mine = [put(h, "wight", r) for r in (0, 1, 2, 3)]
    send(h, 0, "draw view", 0)
    w = h.hits.fx.where
    SEEN["four"] = sorted({round(w[i][0] + w[i][2] / 2) for i in mine if i in w}), len([i for i in mine if i in w]), f
    for i in mine:
        send(h, i, "remove")
        h.runtime.rt_destroy_object([i])


def set_up(h):
    hitfx.ENABLED = True
    SEEN["foe"] = put(h, "troll", 4)
    send(h, 0, "draw view", 0)
    x, y, w, hh = h.hits.fx.where[SEEN["foe"]]
    SEEN["place"] = 40 < x + w / 2 < 136 and hh > 60 and y >= 0
    rt = h.runtime
    rt._dice.randint = lambda lo, hi: hi                 # (every blow lands)


def strike(hand=0, box=0):
    def go(h):
        p = next(p for p in party3.party(h.runtime) if p.box == box)
        fx = h.hits.fx
        fx.clear()
        acts3.attack(h, p, hand)
        SEEN["blow"] = [(s["size"], s["key"], s["flip"]) for s in fx.swings], [s["key"] for s in fx.splats], \
            [s["damage"] > 0 for s in fx.splats]
    return go


def see(name):
    def go(h):
        h.runtime.screen.dirty = True
        h.present()
        pygame.image.save(h.canvas, str(Path(OUT) / f"eob3_hitfx_{name}.png"))
        with_ = pygame.surfarray.array3d(h.canvas).astype(int)
        keep, h.hits.fx.swings, h.hits.fx.splats = (h.hits.fx.swings, h.hits.fx.splats), [], []
        h.runtime.screen.dirty = True
        h.present()
        without = pygame.surfarray.array3d(h.canvas).astype(int)
        h.hits.fx.swings, h.hits.fx.splats = keep
        d = abs(with_ - without).max(axis=2) > 8
        if h.wide is not None:
            import widescreen
            x, y, w, hh = h.wide._dst(widescreen.VIEW)
        else:
            x, y, w, hh = 0, 0, h.game_size[0] * 176 // 320, h.game_size[1] * 120 // 200
        inside = int(d[x:x + w, y:y + hh].sum())
        SEEN["seen"] = inside > w * hh // 100, int(d.sum()) - inside
    return go


def arrow(h):
    """log3's word of an arrow that did 6: the number at once, no slash."""
    h.hits.fx.clear()
    h.log3._acts.append({"kind": "missile", "pc": party3.party(h.runtime)[0].obj, "foe": SEEN["foe"], "name": "Troll",
                         "hit": True, "told": False, "item": "arrow"})
    send(h, SEEN["foe"], "take damage", 6, 2048)
    h.log3._acts.pop()
    fx = h.hits.fx
    SEEN["arrow"] = fx.swings, [(s["damage"], s["t"]) for s in fx.splats]


def sizes(h):
    ob = h.runtime.objects
    got = {}
    pc = party3.party(h.runtime)[0].obj
    for i in range(len(ob.list)):
        if ob.lookup(i) >= 0 and ob.class_of(i) in ("dagger", "long sword", "halberd", "two-handed sword", "bare hands"):
            h.hits.fx.clear()
            h.hits.swing(i, pc, None)
            got[ob.class_of(i)] = h.hits.fx.swings[0]["size"]
    SEEN["sizes"] = got
    h.hits.fx.clear()
    hitfx.ENABLED = False
    h.hits.swing(i, pc, None)
    h.hits.fx.hit(SEEN["foe"], 4)
    SEEN["off"] = bool(h.hits.fx)
    hitfx.ENABLED = True
    h.hits.fx.hit(SEEN["foe"], 4)
    send(h, 0, "move", -1, -1, -1, (h._party()[3] + 1) & 3)


def turned(h):
    SEEN["turned"] = bool(h.hits.fx)


for layout, graphics in (("wide", "enhanced_smooth"), ("original", "original")):
    SEEN.clear()
    HOOKS.clear()
    HOOKS.update({110: two, 120: set_up, 130: strike(), 134: see(layout), 165: arrow, 170: sizes, 174: turned})
    base = Path(OUT) / f"eob3_hitfx_{layout}"
    shutil.rmtree(base, ignore_errors=True)
    host.run(DATA3, input_script=[(190, ("close",))], window=(1280, 800), save_base=base, layout=layout, graphics=graphics,
             start="quick")
    expect(f"{layout}: four on a square, each at its own place", (len(SEEN["four"][0]) >= 2, SEEN["four"][1]), (True, 4))
    expect("... a troll in the middle of the view", SEEN["place"], True)
    swings, splats, hurt = SEEN["blow"]
    expect("a blow: a slash on it", swings, [("medium", SEEN["foe"], False)])
    expect("... and the damage", (splats, hurt), ([SEEN["foe"]], [True]))
    expect("... over the view alone", SEEN["seen"], (True, 0))
    expect("an arrow: the number at once, no slash", SEEN["arrow"], ([], [(6, 0)]))
    expect("the slashes by the weapon", SEEN["sizes"], {"bare hands": "small", "dagger": "small", "long sword": "medium",
                                                         "halberd": "large", "two-handed sword": "large"})
    expect("switched off: nothing; the party turned: gone", (SEEN["off"], SEEN["turned"]), (False, False))
print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
