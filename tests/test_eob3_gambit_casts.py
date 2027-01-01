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

"""A gambit's spell in EOB3: cast without the spell panel seen, "on which character?" never asked,
nothing tried while the caster rests, no spell wasted on one already under it; the chat box stays
up through moves and blows, its words one size."""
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


from aesop import acts3, chat3, gambits3, host, party3

AID = 120
hooks, seen = {}, {}
_tick, _draw = host.Host._pad_tick, host.Host._chat_draw


def tick(self, ms):
    _tick(self, ms)
    if acts3.camp_selecting(self.runtime):
        seen["asked"] = True
    for at in sorted(k for k in hooks if k <= self.frames):
        hooks.pop(at)(self)


def chat_draw(self, *a):
    """Every frame shown while a line is up: was the box on it?"""
    if self.chat is not None and seen.get("watch"):
        shown = []
        box = self._chat_box
        if box is not None:
            real = box.draw
            box.draw = lambda *b, **k: shown.append(1) or real(*b, **k)
        try:
            _draw(self, *a)
        finally:
            if box is not None:
                del box.draw
        if box is not None:
            seen["chat"].append(bool(shown))
        return
    _draw(self, *a)


host.Host._pad_tick, host.Host._chat_draw = tick, chat_draw


def caster(h):
    return next(p for p in party3.party(h.runtime) if acts3.casting_hand(h.runtime, p, True) is not None)


def cast(h):
    rt = h.runtime
    ob = rt.objects
    c = ob.cls("PC").base + party3.INVENTORY
    for p in party3.party(rt):                          # (a holy symbol from a pack into its owner's hand)
        S = ob.statics(p.obj)
        for k in range(16):
            item = int.from_bytes(S[c + 2 * k:c + 2 * k + 2], "little")
            if 0 < item < 0x8000 and "holy symbol" in party3.item_kind(rt, item):
                hand = c + 2 * acts3.HAND_SLOT[0]
                S[c + 2 * k:c + 2 * k + 2], S[hand:hand + 2] = bytes(S[hand:hand + 2]), bytes(S[c + 2 * k:c + 2 * k + 2])
                break
    ob.around[acts3.msg(rt, "party pursued?")] = lambda i, a, p: 0
    me = caster(h)
    ally = next(p for p in party3.party(rt) if p.obj != me.obj)
    b = ob.cls("PC").base
    ob.statics(me.obj)[b + party3.SPELL_CNT + AID] = 3
    opened, shown = [], []
    ob.wrap(acts3.msg(rt, "activate"), lambda i, a, p: (opened.append(ob.class_of(i)), p())[1])
    canvas = h.canvas.copy
    before = bytes(h.pg.image.tobytes(canvas(), "RGB"))
    real = h.present

    def present():
        real()
        shown.append(bytes(h.pg.image.tobytes(canvas(), "RGB")) != before)
    h.present = present
    at = b + party3.M_STAT + acts3.CLERIC
    acts3.cast(h, me, AID, ally.box)
    seen["cast"] = (opened.count("magic"), any(shown), bool(ob.statics(me.obj)[at]))
    seen["on"] = [(r.index, r.recipient == ally.obj) for r in gambits3.running(rt) if r.cleric and r.index == AID - 110]
    w = gambits3.World.of(h)
    who = next(p for p in w.party if p.obj == ally.obj)
    w.memorised = lambda p, s: 2
    w.spells = [s for s in w.spells if s.number == AID]
    seen["again"] = [gambits3._spell(w, me, AID, p, False, None) for p in (who, me)]
    opened.clear()
    seen["resting"] = (acts3.cast(h, me, AID, me.box), list(opened))
    del h.present


def say(h):
    name = party3.party(h.runtime)[0].name
    h._log(f'{name} says, "Some of these trees don\'t look all that sturdy to me.  I wonder ... "')
    seen["chat"] = []


def fight(h):
    seen["watch"] = True
    rt = h.runtime
    ob = rt.objects
    for p in [p for p in party3.party(rt)[:2] if acts3.casting_hand(rt, p, True) is None]:
        gambits3.Doer(h).attack(p, 0)
    ob.send(0, acts3.msg(rt, "draw view"), [0])


def stop(h):
    seen["watch"] = False


hooks.update({100: cast, 130: say, 135: fight, 175: fight, 230: stop})
base = Path(OUT) / "eob3_gambit_casts"
shutil.rmtree(base, ignore_errors=True)
host.run(DATA3, input_script=[(145 + 8 * n, ("key", k)) for n, k in enumerate(["home", "page up"] * 5)] + [(250, ("close",))],
         window=(1280, 800), save_base=base, layout="wide", graphics="enhanced_smooth", start="quick")
expect("a gambit's Aid: through the panel, not shown, the caster rests after", seen["cast"], (1, False, True))
expect("... on the ally it was for, without asking", (seen["on"], "asked" in seen), ([(10, True)], False))
expect("... not again on them while it lasts; on another, yes", seen["again"], [False, True])
expect("resting: the panel isn't even opened", seen["resting"], (False, []))
expect("the chat box on every frame shown, turning and fighting", (len(seen["chat"]) > 60, all(seen["chat"])), (True, True))
expect("its words: one size, a step down only to fit", chat3.TEXT_ROWS, (3, 2))
print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
