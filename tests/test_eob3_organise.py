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

"""Organise Party in EOB3 (aesop.organise3): a seventh who joins brings the choosing up, not to be left without exactly
six; who waits keeps all, gets half of a member's experience out of nobody's share, is kept with the save; the camp's line,
its limits, and out of it unchanged."""
from _env import SRC, DATA2, DATA3, OUT  # (paths: see _env.py)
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


if not DATA3 or not DATA2:
    print("skip: EOB3_DATA and EOB2_DATA not set")
    sys.exit(0)

import pygame as pg

import transfer
from aesop import acts3, camp3, gambits3, host, organise3, party3
from aesop.screen import Screen

SEEN, HOOKS, SAID, BUSY = {}, {}, [], [False]
gambits3.update = lambda *a, **k: None                   # (no gambits: only what's done here)
_tick, _print = host.Host._pad_tick, Screen.print_text


def tick(self, ms):
    _tick(self, ms)
    if BUSY[0]:
        return
    for at in sorted(k for k in HOOKS if k <= self.frames):
        BUSY[0] = True
        HOOKS.pop(at)(self)
        BUSY[0] = False


def say(self, wnd, text):
    SAID.append(text.strip())
    return _print(self, wnd, text)


host.Host._pad_tick, Screen.print_text = tick, say


host.Host.eob2_folder = lambda self: DATA2
KEYS = {"up": pg.K_UP, "down": pg.K_DOWN, "left": pg.K_LEFT, "right": pg.K_RIGHT, "enter": pg.K_RETURN, "esc": pg.K_ESCAPE}
WARNED = []
_message = transfer._message
transfer._message = lambda view, text: (WARNED.append(text), _message(view, text))[1]


def keys(*names):
    for n in names:
        pg.event.post(pg.event.Event(pg.KEYDOWN, key=KEYS[n], unicode="", mod=0))


def run(name, hooks, script=(), fresh=True, start="quick"):
    HOOKS.clear()
    HOOKS.update(hooks)
    base = Path(OUT) / f"eob3_organise_{name}"
    if fresh:
        shutil.rmtree(base, ignore_errors=True)
    host.run(DATA3, input_script=sorted(list(script) + [(max(list(hooks) + [t for t, _a in script]) + 10, ("close",))],
                                        key=lambda a: a[0]),
             window=(1280, 800), save_base=base, layout="wide", graphics="enhanced_smooth", start=start)


def send(h, obj, name, *args):
    return h.runtime.objects.send(obj, acts3.msg(h.runtime, name), list(args))


def who(h):
    return [p.obj for p in party3.party(h.runtime)]


def goods(h, obj):
    """What a character carries (object ids): as EOB3 has it, by the items' place."""
    ob = h.runtime.objects
    c = ob.cls("PC")
    return bytes(ob.statics(obj)[c.base + party3.INVENTORY:c.base + party3.INVENTORY + 2 * party3.INVENTORY_SLOTS])


def xp(h):
    ob = h.runtime.objects
    at = ob.cls("PC").base + 179
    return {o: int.from_bytes(ob.statics(o)[at:at + 4], "little") for o in range(32, 42)}


def heart(h, obj):
    return h.runtime.objects.statics(obj)[h.runtime.objects.cls("PC").base + party3.PC_NUM]


# ---- seven, then the save ----
def seven(h):
    for o in (36, 37):
        send(h, o, "join party")
    SEEN["six"] = (who(h), list(h.bench))
    SEEN["bug"] = goods(h, 36)
    # Escape: nothing; Bug out, OK: one too few? no - seven shown, six marked; Bug off: five - OK refused; Tabitha on; OK
    keys("esc", "down", "down", "enter", "right", "down", "down", "enter", "enter", "up", "left", "enter", "down", "right",
         "enter")
    send(h, 38, "join party")
    SEEN["seven"] = (who(h), list(h.bench), list(WARNED))
    SEEN["bug waits"] = (goods(h, 36) == SEEN["bug"], heart(h, 36))
    was = xp(h)
    send(h, 0, "experience", 12000)
    now = xp(h)
    SEEN["xp"] = {o: now[o] - was[o] for o in now if now[o] != was[o]}


def save(h):
    from aesop.eye import SLOT_NAME_LEN
    rt = h.runtime
    rt.slot_names[2 * SLOT_NAME_LEN:3 * SLOT_NAME_LEN] = b"Camp".ljust(SLOT_NAME_LEN, b"\0")
    rt._write_dir()
    rt.rt_save_game([3, party3.party_place(rt)[0]])


run("play", {110: seven, 130: save})
expect("six join as ever, nobody waits", SEEN["six"], ([32, 33, 34, 35, 36, 37], []))
expect("the seventh: Escape does nothing, five refused; Bug's place is Tabitha's now, he waits", SEEN["seven"],
       ([32, 33, 34, 35, 38, 37], [36], [organise3.S_FEW.format("Six", 1)]))
expect("he keeps all he has, and is in nobody's box", SEEN["bug waits"], (True, 255))
expect("experience: 2000 each of six (half to each of two classes), Bug 1000 on top", SEEN["xp"],
       {32: 2000, 33: 1000, 34: 2000, 35: 2000, 36: 1000, 37: 1000, 38: 2000})


# ---- loaded; the camp's line ----
def loaded(h):
    SEEN["loaded"] = (who(h), list(h.bench), goods(h, 36) == SEEN["bug"])


NEXT = []
_dialog = transfer._run_dialog


def dialog(*a, **k):
    SEEN["opened"] = SEEN.get("opened", 0) + 1
    keys(*(NEXT.pop(0) if NEXT else ()))
    return _dialog(*a, **k)


transfer._run_dialog = dialog


def look(name):
    def f(h):
        m, S = h.camp.menu()
        SEEN[name] = (who(h), list(h.bench), list(WARNED), S[camp3.SELECT] if h.camp.ours(S) else None)
        WARNED.clear()
    return f


def drop(h):
    send(h, who(h)[5], "leave party")
    SEEN["dropped"] = (who(h), list(h.bench))
    send(h, 39, "join party")                              # (five: a place is free, nothing asked)
    SEEN["joined"] = (who(h), list(h.bench), SEEN["opened"])


OFF3 = ("enter", "down", "enter", "down", "enter")
NEXT[:] = [("enter", "esc"),                               # left again: as it was
           ("enter", "down", "down", "down", "enter", "down", "right", "enter"),        # Sir Mikeal off, Bug on
           OFF3 + ("down", "down", "right", "enter", "enter", "esc"),                   # three of them: refused
           ("down", "down", "down", "enter", "down", "right", "enter", "enter", "esc")]   # seven: refused
WARNED.clear()
run("play", {105: loaded, 170: look("left"), 190: look("swapped"), 210: look("few"), 230: look("many"), 240: drop},
    [(110, ("key", "c"))] + [(120 + 5 * i, ("key", "down")) for i in range(4)]      # (it opens on the second line: the pointer's there)
    + [(t, ("key", "return")) for t in (160, 180, 200, 220)], fresh=False, start="last")
NOW = [32, 33, 34, 35, 38, 37]
AFTER = [36, 33, 34, 35, 38, 37]
expect("loaded: the same six, Bug waiting with all he has", SEEN["loaded"], (NOW, [36], True))
expect("the camp's line, left by Escape: as it was, the menu on its line", SEEN["left"], (NOW, [36], [], 5))
expect("Sir Mikeal waits, Bug has his place", SEEN["swapped"], (AFTER, [32], [], 5))
expect("three: too few", SEEN["few"], (AFTER, [32], [organise3.S_FEW.format("Four", 1)], 5))
expect("seven: too many", SEEN["many"], (AFTER, [32], [organise3.S_MANY.format(1)], 5))
expect("dropped: gone, not waiting", SEEN["dropped"], (AFTER[:5], [32]))
expect("then one more joins as ever", SEEN["joined"], (AFTER[:5] + [39], [32], 4))

# ---- a new game ----
run("fresh", {100: lambda h: SEEN.update(new=list(h.bench))})
expect("a new game: nobody waits", SEEN["new"], [])
print("test_eob3_organise:", "OK" if not fails else f"{fails} failed")
sys.exit(1 if fails else 0)
