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
"""(our fixes) EOB3's off hand recovering, the spell panel's tabs with a controller, a gambit's spell on
another level's tab, and the panel, splats and skull in the common stone. Needs EOB3_DATA (SAVEGAME)."""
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

from aesop import acts3, hires, host, party3

FIGHTER, MAGE, CLERIC = 32, 34, 35
AXE = 986                                           # (the quick party's: Stonebeard's)
HOOKS, SEEN = {}, {}
tick = host.Host._pad_tick


def watch(self, ms):
    tick(self, ms)
    for at in sorted(k for k in HOOKS if k <= self.frames):
        HOOKS.pop(at)(self)


host.Host._pad_tick = watch


def PC(h, obj):
    ob = h.runtime.objects
    return ob.statics(obj), ob.cls("PC").base


def hand(h, obj, k):
    S, b = PC(h, obj)
    return S[b + party3.H_STAT + k] & 5, int.from_bytes(S[b + 1 + 4 * k:b + 5 + 4 * k], "little", signed=True)


def play(script, hooks, **k):
    HOOKS.clear()
    HOOKS.update(hooks)
    base = Path(OUT) / "eob3_hands"
    shutil.rmtree(base, ignore_errors=True)
    host.run(DATA3, input_script=script, window=(1280, 800), save_base=base, start="quick",
             **{"layout": "wide", "graphics": "enhanced_smooth", **k})


def who(h, obj):
    return next(p for p in party3.party(h.runtime) if p.obj == obj)


# --- the off hand ---
def arm(h):
    S, b = PC(h, FIGHTER)
    S[b + party3.INVENTORY + 40:b + party3.INVENTORY + 42] = AXE.to_bytes(2, "little")
    h.runtime.objects.statics(AXE)[0:2] = FIGHTER.to_bytes(2, "little")
    acts3.attack(h, who(h, FIGHTER), 1)
    SEEN["off hand used"] = hand(h, FIGHTER, 1), hand(h, FIGHTER, 0)


def stick(h):                                       # (as a save from before the fix holds it)
    SEEN["recovered"] = hand(h, FIGHTER, 1)
    S, b = PC(h, FIGHTER)
    S[b + party3.H_STAT + 1] |= 5
    SEEN["stuck"] = hand(h, FIGHTER, 1)


play([(300, ("close",))], {100: arm, 200: stick, 290: lambda h: SEEN.update(freed=hand(h, FIGHTER, 1))})
expect("the off hand's own countdown, not the main hand's", SEEN["off hand used"], ((5, 5), (0, -1)))
expect("... run out: usable again", SEEN["recovered"], (0, -1))
expect("one stuck in an old save", SEEN["stuck"], (5, -1))
expect("... freed", SEEN["freed"], (0, -1))


# --- the spell panel ---
def study(h):
    S, b = PC(h, MAGE)
    for k, n in ((11, 3), (12, 2), (13, 2), (21, 1), (31, 1)):
        S[b + party3.SPELL_CNT + k] = n
    S, b = PC(h, CLERIC)
    S[b + party3.SPELL_CNT + 112] = 1


def tab(name):
    return lambda h: SEEN.__setitem__(name, (h.pad_map.look.spells(), h._pad_screen()))


def shown(name):
    def fn(h):
        h.present()
        c = h.composer if hasattr(h, "composer") else None
        SEEN[name] = [st[1] for _s, st in getattr(c, "_shown", [])]
        h.pg.image.save(h.canvas, str(Path(OUT) / f"eob3_{name}.png"))
    return fn


def button(at, name):
    return [(at, ("pad", "button", name)), (at + 4, ("pad", "button_up", name))]


def deep(h):
    acts3.cast(h, who(h, MAGE), 31)
    S, b = PC(h, MAGE)
    SEEN["gambit"] = S[b + party3.SPELL_CNT + 31], S[b + acts3.SP_LVL]


play(button(120, "dpad_right") + button(140, "dpad_right") + button(160, "dpad_right") + button(180, "dpad_left")
     + button(200, "dpad_left") + button(220, "dpad_left") + button(240, "dpad_left") + button(260, "dpad_right")
     + button(280, "dpad_up") + button(320, "a") + button(350, "dpad_up")
     + button(390, "a") + button(420, "b") + [(520, ("close",))],
     {100: study, 105: lambda h: acts3.attack(h, who(h, MAGE), 1), 115: tab("open"), 135: tab("r1"), 155: tab("r2"),
      175: tab("r3"), 195: tab("l1"), 235: tab("l3"), 255: tab("round"), 275: tab("back"), 345: tab("page 2"),
      346: shown("book"), 415: tab("page 1"), 440: tab("shut"), 450: deep,
      460: lambda h: h.runtime.objects.send(acts3.magic_object(h.runtime), acts3.msg(h.runtime, "activate"), [CLERIC, 1]),
      470: tab("cleric")})
expect("the panel opens on the first level", SEEN["open"], ((0, 7, 9, 0), "spells"))
expect("right, right, right, left: one level each", [SEEN[k][0][0] for k in ("r1", "r2", "r3", "l1")], [1, 2, 3, 2])
expect("... round the end to the ninth and back", [SEEN[k][0][0] for k in ("l3", "round", "back")], [0, 8, 0])
expect("the second page, and back", (SEEN["page 2"][0], SEEN["page 1"][0]), ((0, 1, 9, 1), (0, 7, 9, 0)))
expect("B shuts it", SEEN["shut"][1], "dungeon")
expect("a gambit's third-level spell with the panel on the first: cast, the tab as it was", SEEN["gambit"], (0, 1))
expect("a cleric's panel: seven tabs", SEEN["cleric"][0][2], 7)
print(f"{fails} failure(s)")
sys.exit(1 if fails else 0)
