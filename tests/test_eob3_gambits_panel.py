"""(EOB3 step 105, review) The player's spell panel open, then the inventory opened over it:
EOB3 keeps the panel up, and the gambits must still wait (the panel is the player's)."""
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
    print(("ok  " if ok else "FAIL") + " " + label, got, "" if ok else f"(wanted {want!r})")


if not DATA3:
    print("skip: EOB3_DATA not set")
    sys.exit(0)

from aesop import host, party3, acts3, gambits3
from eob3_pad import HEADER, SPELLS

G = {}


def box(rt, n):
    return next(c for c in party3.party(rt) if c.box == n)


def at_150(self):
    # Salina's spellbook into her first hand (from her pack)
    rt = self.runtime
    ob = rt.objects
    b = ob.cls("PC").base + party3.INVENTORY
    S = ob.statics(box(rt, 2).obj)
    inv = [int.from_bytes(S[b + 2 * j:b + 2 * j + 2], "little", signed=True) for j in range(party3.INVENTORY_SLOTS)]
    k = next(j for j, v in enumerate(inv) if v > 0 and party3.item_kind(rt, v) == "spellbook")
    a, h = b + 2 * k, b + 2 * 16
    S[a:a + 2], S[h:h + 2] = bytes(S[h:h + 2]), bytes(S[a:a + 2])


def at_170(self):
    rt = self.runtime
    rt.objects.send(box(rt, 2).obj, acts3.msg(rt, "use/attack request"), [acts3.HAND_SLOT[0], 0])   # (her hand's right-click)


def at_180(self):
    G["panel"] = (SPELLS in set(self.runtime.events.live_regions()), gambits3.busy(self))
    self._pad_do([("click", 200, 25, "left")])      # (the inventory, over it)


def at_200(self):
    live = set(self.runtime.events.live_regions())
    G["both"] = (HEADER in live, SPELLS in live, gambits3.busy(self))


HOOKS = {150: at_150, 170: at_170, 180: at_180, 200: at_200}
orig = host.Host._pad_tick


def tick(self, ms):
    orig(self, ms)
    hook = HOOKS.pop(self.frames, None)
    if hook:
        hook(self)


host.Host._pad_tick = tick
b = Path(OUT) / "eob3_gambits_panel"
shutil.rmtree(b, ignore_errors=True)
host.run(DATA3, input_script=[(210, ("close",))], window=(640, 400), save_base=b, layout="original", start="quick")
host.Host._pad_tick = orig

expect("the player's spell panel open: busy", G.get("panel"), (True, True))
expect("... the inventory opened over it (both up): still busy", G.get("both"), (True, True, True))

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
