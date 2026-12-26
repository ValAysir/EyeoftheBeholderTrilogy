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

"""(EOB3 step E3-8d) Gambits kept with EOB3's saves (SAVEGAME/GAMBITS_nn.json beside the slot,
by PC object), none for a new game or an old save, and the summoned heroes' EOB2 gambits
(spells by name). Needs EOB3_DATA for the play part."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
import json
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


from aesop import savefiles, gambits3
from aesop.gambits3 import Spell3

tmp = Path(OUT) / "eob3_gambits_save"
shutil.rmtree(tmp, ignore_errors=True)
tmp.mkdir(parents=True)
data = {32: {"on": True, "list": [["single", "hand0"]]}, 40: {"on": False, "list": [["hp50", "potion"]]}}
savefiles.save_gambits(tmp, 3, data)
expect("the sidecar beside the slot", (tmp / "GAMBITS_03.json").is_file(), True)
expect("read back (by PC object)", savefiles.load_gambits(tmp, 3), data)
expect("no sidecar (an old save): none", savefiles.load_gambits(tmp, 4), {})
(tmp / "GAMBITS_05.json").write_text("not json")
expect("a broken sidecar: none", savefiles.load_gambits(tmp, 5), {})
savefiles.drop_gambits(tmp, 3)
expect("dropped (a slot copied over)", savefiles.load_gambits(tmp, 3), {})

# Summon: EOB2's gambits, spells by name (EOB2's short names -> EOB3's)
SPELLS = [Spell3(13, "Magic Missile", False, 1), Spell3(118 - 6, "Cure Light Wounds", True, 1),
          Spell3(12, "Detect Magic", False, 1), Spell3(113, "Detect Magic", True, 1)]
import games
T2 = games.REGISTRY["eob2"].tables
import gambits
names2 = {v.lower(): k for k, v in gambits._spell_names(T2).items()}
eob2 = {"on": True, "list": [["single", names2["magic missile"]], ["ally50", names2["cure light wnds"]],
                              ["any", names2["identify"]], ["hp80", "potion"]]}
got = gambits3.from_eob2(eob2, SPELLS)
expect("EOB2 -> EOB3: Magic Missile, Cure Light Wnds -> Cure Light Wounds, Identify dropped, the rest kept",
       got["list"], [["single", "spell3:13"], ["ally50", "spell3:112"], ["any", ""], ["hp80", "potion"]])

# eob2_sources: our EOB2 slots bring their extras
import eob3_party
d2 = tmp / "eob2saves"
d2.mkdir()
(d2 / "SLOT1.SAV").write_bytes(bytes(eob3_party.SAVE_SIZE))
(d2 / "slots.json").write_text(json.dumps({"0": {"name": "Heroes", "extras": {"gambits": [eob2]}}}))
src = eob3_party.eob2_sources(d2, None)
got = src[0][1]()
expect("our EOB2 slot: the save and its extras", (len(got), getattr(got, "extras", {}).get("gambits")),
       (eob3_party.SAVE_SIZE, [eob2]))

# --- in play --------------------------------------------------------------------------------
if DATA3:
    from aesop import host, party3
    from aesop.eye import SLOT_NAME_LEN
    SEEN = {}
    HOOKS = {}

    def tick(self, ms):
        orig(self, ms)
        hook = HOOKS.pop(self.frames, None)
        if hook:
            hook(self)

    def set_and_save(self):
        rt = self.runtime
        p = party3.party(rt)
        self.set_gambits(p[0].obj, [["single", "hand0"]], True)
        self.set_gambits(40, [["hp50", "potion"]], False)          # (an NPC companion, by object)
        rt.slot_names[2 * SLOT_NAME_LEN:3 * SLOT_NAME_LEN] = b"Camp".ljust(SLOT_NAME_LEN, b"\0")
        rt._write_dir()
        rt.rt_save_game([3, party3.party_place(rt)[0]])

    def look(self):
        SEEN["state"] = {k: (v["on"], [list(g) for g in v["list"] if g[0] or g[1]]) for k, v in self.gambit_state.items()}
        SEEN["p0"] = party3.party(self.runtime)[0].obj

    orig = host.Host._pad_tick
    host.Host._pad_tick = tick
    b = Path(OUT) / "eob3_gambits_save_play"
    shutil.rmtree(b, ignore_errors=True)
    HOOKS.update({120: set_and_save})
    host.run(DATA3, input_script=[(140, ("close",))], window=(640, 400), save_base=b, layout="original", start="quick")
    HOOKS.update({150: look})
    host.run(DATA3, input_script=[(160, ("close",))], window=(640, 400), save_base=b, layout="original", start="last")
    expect("Continue: the gambits back, the companion's too", SEEN["state"],
           {SEEN["p0"]: (True, [["single", "hand0"]]), 40: (False, [["hp50", "potion"]])})
    HOOKS.update({150: look})
    host.run(DATA3, input_script=[(160, ("close",))], window=(640, 400), save_base=b, layout="original", start="quick")
    expect("Straight in (a fresh Quick Start Party): none", {k: v for k, v in SEEN["state"].items() if v[1]}, {})
    host.Host._pad_tick = orig

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
