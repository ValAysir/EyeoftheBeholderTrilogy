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

"""(EOB3 step E3-8d) EOB3's party, monsters and items read from the VM (aesop.party3), on the
Quick Start Party. Needs EOB3_DATA."""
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
    print("skip: needs EOB3_DATA")
    print("all ok")
    sys.exit(0)

from aesop import host, party3

TAKE_DAMAGE = 82
GOT = {}


def _look(self):
    rt = self.runtime
    p = party3.party(rt)
    GOT["party"] = [(c.box, c.name, c.cls, c.levels[0], c.hp, c.hp_max, c.food) for c in p]
    GOT["hands"] = [tuple(party3.item_kind(rt, h) for h in c.hands) for c in p]
    GOT["busy"] = [c.busy_hands for c in p]
    GOT["carried"] = sorted({party3.item_kind(rt, i) for c in p for i in c.carried})
    GOT["place"] = party3.party_place(rt)
    GOT["monsters"] = [(m.cls, m.level, m.undead) for m in party3.monsters(rt, level=None)]
    GOT["all_levels"] = sorted({(m.cls, m.undead) for lv in range(1, 15) for m in party3.monsters(rt, lv)})
    c = p[0]
    rt.objects.send(c.obj, TAKE_DAMAGE, [5, 0])
    GOT["hurt"] = (c.hp, party3.party(rt)[0].hp)
    S = rt.objects.statics(c.obj)
    S[rt.objects.cls("PC").base + party3.PCSTAT] |= party3.POISONED
    GOT["poisoned"] = party3.party(rt)[0].poisoned
    GOT["mem"] = [party3.memorised(rt, c, s) for c in p for s in range(200)]


orig = host.Host._pad_tick


def tick(self, ms):
    orig(self, ms)
    if self.frames == 150:
        _look(self)


host.Host._pad_tick = tick
b = Path(OUT) / "eob3_party_state"
shutil.rmtree(b, ignore_errors=True)
host.run(DATA3, input_script=[(160, ("close",))], window=(640, 400), save_base=b, layout="original", start="quick")
host.Host._pad_tick = orig

expect("the Quick Start Party, in its boxes", [r[:4] for r in GOT["party"]],
       [(0, "Sir Mikeal", 2, 10), (1, "Stonebeard", 7, 10), (2, "Salina", 3, 11), (3, "Lady Reeya", 4, 11)])
expect("... hit points and food", [r[4:] for r in GOT["party"]], [(97, 97, 100), (90, 90, 100), (35, 35, 100), (83, 83, 100)])
expect("the hands (inventory slots 16, 20: 17 is a ring's)", GOT["hands"],
       [("short sword", "shield"), ("axe", "shield"), ("staff", "spellbook"), ("mace", "shield")])
expect("... none recovering", GOT["busy"], [(False, False)] * 4)
print("   carried:", GOT["carried"])
expect("the party carries rations or potions", any("ration" in k or "potion" in k for k in GOT["carried"]), True)
expect("the party's place: level 3 (the graveyard)", GOT["place"][0], 3)
expect("a hit of 5", GOT["hurt"][1], GOT["hurt"][0] - 5)
expect("poisoned read", GOT["poisoned"], True)
print("   monsters here:", GOT["monsters"][:8])
print("   kinds on every level:", GOT["all_levels"][:40])
# (only the party's level is alive in the VM: the graveyard's grave mists, undead - their
# "report" flags carry 0x80 as the wight's do, the troll's don't)
expect("the graveyard's monsters: grave mists, undead", sorted(set(GOT["monsters"])), [("grave mist", 3, True)])
expect("memorised spells read (the casters have some)", sum(GOT["mem"]) > 0, True)

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
