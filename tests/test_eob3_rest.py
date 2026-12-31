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
"""(EOB3, our addition as EOB1/2's) Rest Until Healed in EOB3's camp, and Rest for the spells only.
Needs EOB3_DATA (with SAVEGAME)."""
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

from aesop import acts3, host, party3, rest3

MAGIC, CURE = 13, 112                                    # (places in the spell lists: Magic Missile, Cure Light Wounds)
MAGE, CLERIC = 34, 35
HOOKS, SEEN = {}, {}
tick = host.Host._pad_tick


def watch(self, ms):
    tick(self, ms)
    if self.resting:
        SEEN["rested"] = SEEN.get("rested", 0) + 1
    for at in sorted(k for k in HOOKS if k <= self.frames):      # (a frame can be passed over)
        HOOKS.pop(at)(self)


host.Host._pad_tick = watch


def party(h, *, hurt=True, study=True, ready=0, chased=False, poison=False):
    """Everyone at half their hit points, the mage and the cleric with spells chosen."""
    rt = h.runtime
    ob = rt.objects
    b = ob.cls("PC").base
    for p in party3.party(rt):
        S = ob.statics(p.obj)
        if hurt:
            S[b + 171:b + 173] = (p.hp_max // 2).to_bytes(2, "little")
    if study:
        for who, k, n, have in ((MAGE, MAGIC, 2, 0), (CLERIC, CURE, 3, ready)):
            S = ob.statics(who)
            S[b + rest3.SPELL_STAT + k], S[b + party3.SPELL_CNT + k] = n, have
    ob.around[acts3.msg(rt, "party pursued?")] = lambda i, a, p: int(chased)
    asked = SEEN["asked"] = []
    ours = ob.around[acts3.msg(rt, "decision")]

    def decision(i, a, p):
        def theirs():
            asked.append(a[0])
            return p()
        return ours(i, a, theirs)
    ob.around[acts3.msg(rt, "decision")] = decision


def state(h):
    ob = h.runtime.objects
    b = ob.cls("PC").base
    who = party3.party(h.runtime)
    return {"hurt": sum(p.hp < p.hp_max for p in who),
            "spells": (ob.statics(MAGE)[b + party3.SPELL_CNT + MAGIC], ob.statics(CLERIC)[b + party3.SPELL_CNT + CURE])}


def keep(name):
    def fn(h):
        _m, S = h.rest._menu()
        SEEN[name] = state(h) | {"menu": None if S is None else (S[rest3.NCHOICES], S[rest3.SELECT]),
                                 "resting": h.resting, "screen": h._pad_screen(),
                                 "said": [s for s in h.messages.lines[-2:]]}
    return fn


def play(script, hooks, **k):
    HOOKS.clear()
    HOOKS.update(hooks)
    SEEN.clear()
    base = Path(OUT) / "eob3_rest"
    shutil.rmtree(base, ignore_errors=True)
    host.run(DATA3, input_script=[(110, ("key", "c"))] + script, window=(1280, 800), save_base=base,
             start="quick", **{"layout": "wide", "graphics": "enhanced_smooth", **k})
    return SEEN


UP, GO = ("key", "up"), ("key", "return")                # (the camp opens on its third line)
s = play([(140, UP), (160, GO), (700, ("close",))],
         {100: lambda h: party(h, ready=3), 150: keep("menu"), 690: keep("end")})
expect("the camp's menu: ours the second of thirteen (the journal is the other)", s["menu"]["menu"], (13, 1))
expect("Rest Until Healed: all healed, the spells back, nothing asked, the menu on it again",
       (s["end"]["hurt"], s["end"]["spells"], s["asked"], s["end"]["menu"], s["end"]["resting"]),
       (0, (2, 3), [], (13, 1), False))
expect("... seen to pass", s.get("rested", 0) > 10, True)

s = play([(135, UP), (140, UP), (160, GO), (700, ("close",))], {100: lambda h: party(h, ready=3), 690: keep("end")})
expect("Rest: the spells only", (s["end"]["hurt"], s["end"]["spells"], s["asked"], s["end"]["menu"]),
       (4, (2, 3), [], (13, 0)))

s = play([(135, UP), (140, UP), (160, GO), (300, ("close",))], {100: lambda h: party(h, study=False), 290: keep("end")})
expect("... with none to learn: said so, and no rest", (s["end"]["said"][-1], s.get("rested", 0), s["end"]["screen"]),
       (rest3.S_NO_SPELLS, 0, "menu"))

def pad(at, name):
    return [(at, ("pad", "button", name)), (at + 4, ("pad", "button_up", name))]


s = play(pad(140, "dpad_up") + pad(160, "a") + [(700, ("close",))], {100: lambda h: party(h, ready=3), 690: keep("end")})
expect("the pad: up once, A", (s["end"]["hurt"], s["end"]["spells"], s["end"]["menu"]), (0, (2, 3), (13, 1)))

s = play([(140, UP), (160, GO), (190, ("key", "space")), (400, ("close",))],
         {100: lambda h: party(h), 185: keep("mid"), 390: keep("end")})
expect("a key ends it", (s["mid"]["resting"], s["end"]["resting"], s["end"]["hurt"] > 0, s["end"]["menu"]),
       (True, False, True, (13, 1)))

s = play([(140, UP), (160, GO), (400, ("close",))], {100: lambda h: party(h, chased=True), 390: keep("end")})
expect("monsters about: EOB3's refusal", (s["end"]["hurt"], s["end"]["resting"]), (4, False))

for letter, line in (("p", 2), ("m", 3), ("d", 6), ("b", None)):
    off = [(170, ("key", "escape"))] if letter in "pm" else []           # (the character asked for, cancelled)
    s = play([(140, ("text", letter))] + off + [(200, ("close",))], {100: lambda h: party(h), 195: keep("end")})
    expect(f"the letter {letter}: its own line", s["end"]["menu"] and s["end"]["menu"][1], line)


s = play([(140, UP), (160, GO), (700, ("close",))], {100: lambda h: party(h, ready=3), 690: keep("end")},
         layout="original", graphics="original")
expect("the original layout: the same", (s["end"]["hurt"], s["end"]["spells"]), (0, (2, 3)))
print(f"{fails} failure(s)")
sys.exit(1 if fails else 0)
