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

"""(EOB3 step E3-8d) What a gambit does, by EOB3's own commands (aesop.acts3), on the Quick
Start Party. Traced from the clicks (messages the scripts send):
- a hand's right-click: kernel "right-click adventure inventory" -> PC "use/attack request"
  [16 or 17, 0] -> the item's "use" (a weapon: "hand-to-hand attack"; a book / holy symbol:
  magic "activate" [caster, 0 mage / 1 cleric]; a potion: "consume", the user's "drop item",
  "heal"); rations: nothing.
- a spell line: magic "menu clicked" -> "spell selected" -> "cast spell" [type, number in list,
  caster] (magic missile: [0, 3]; turn undead [1, 5]); the memorised one used up (not Turn
  Undead); the caster's "magic recovery" [type]. Cure Light Wounds asks "on which character?"
  (camp "select character": a click on a portrait).
- eating: kernel "food icon clicked" in the inventory with the ration on the pointer.
Needs EOB3_DATA."""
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

from aesop import host, party3, acts3

TAKE_DAMAGE = 82
GOT = {}


def pcs(rt):
    return {c.box: c for c in party3.party(rt)}


def slot_of(rt, pc, item):
    S = rt.objects.statics(pc.obj)
    b = rt.objects.cls("PC").base + party3.INVENTORY
    return [int.from_bytes(S[b + 2 * k:b + 2 * k + 2], "little", signed=True) for k in range(26)].index(item)


def put(rt, kind, box, slot):
    """(test setup) An item of `kind` from anyone into box's inventory slot (swapped)."""
    ob = rt.objects
    b = ob.cls("PC").base + party3.INVENTORY
    for c in party3.party(rt):
        for item in c.carried:
            if party3.item_kind(rt, item) == kind:
                k = slot_of(rt, c, item)
                S, T = ob.statics(c.obj), ob.statics(pcs(rt)[box].obj)
                a, t = bytes(S[b + 2 * k:b + 2 * k + 2]), bytes(T[b + 2 * slot:b + 2 * slot + 2])
                T[b + 2 * slot:b + 2 * slot + 2], S[b + 2 * k:b + 2 * k + 2] = a, t
                return item
    return None


def statics(rt, box):
    return rt.objects.statics(pcs(rt)[box].obj), rt.objects.cls("PC").base


def at_150(self):
    rt = self.runtime
    p = pcs(rt)
    # a hand
    GOT["attack"] = acts3.attack(self, p[0], 0)
    GOT["recovering"] = party3.party(rt)[0].busy_hands[0]
    GOT["again"] = acts3.attack(self, p[0], 0)
    S1 = rt.objects.statics(p[1].obj)
    at = rt.objects.cls("PC").base + party3.INVENTORY + 2 * party3.HAND_SLOTS[1]
    was, S1[at:at + 2] = bytes(S1[at:at + 2]), b"\xff\xff"          # (his shield put aside)
    GOT["empty hand"] = acts3.attack(self, p[1], 1)
    S1[at:at + 2] = was
    # a mage spell: Salina's book in her hand, Magic Missile memorised once
    put(rt, "spellbook", 2, 16)
    S, b = statics(rt, 2)
    S[b + party3.SPELL_CNT + 13] = 1
    GOT["missile"] = acts3.cast(self, pcs(rt)[2], 13)
    GOT["used up"] = party3.memorised(rt, pcs(rt)[2], 13)
    GOT["missile again"] = acts3.cast(self, pcs(rt)[2], 13)
    # a potion: Sir Mikeal hurt, the extra healing potion in his own pack
    rt.objects.send(pcs(rt)[0].obj, TAKE_DAMAGE, [40, 0])
    potion = put(rt, "potion/extra healing", 0, 3)
    hp = pcs(rt)[0].hp
    GOT["drink"] = (acts3.drink(self, pcs(rt)[0], potion), pcs(rt)[0].hp > hp,
                    potion in pcs(rt)[0].carried)
    # a potion in another's pack: not this way (EOB3 would leave it there)
    GOT["drink others"] = acts3.drink(self, pcs(rt)[1], potion)


def at_200(self):
    rt = self.runtime
    # a cleric spell with a target: Lady Reeya's holy symbol, Cure Light Wounds on Sir Mikeal
    put(rt, "holy symbol", 3, 16)
    S, b = statics(rt, 3)
    S[b + party3.SPELL_CNT + 112] = 1
    rt.objects.send(pcs(rt)[0].obj, TAKE_DAMAGE, [30, 0])
    hp = pcs(rt)[0].hp
    GOT["cure"] = acts3.cast(self, pcs(rt)[3], 112, target_box=0)
    GOT["cured"] = pcs(rt)[0].hp > hp
    GOT["cure used"] = party3.memorised(rt, pcs(rt)[3], 112)


def at_260(self):
    rt = self.runtime
    GOT["turn resting"] = acts3.cast(self, pcs(rt)[3], acts3.TURN_UNDEAD)      # (still tired from the cure)
    S, b = statics(rt, 3)
    S[b + party3.M_STAT + acts3.CLERIC] = 0
    GOT["turn"] = acts3.cast(self, pcs(rt)[3], acts3.TURN_UNDEAD)
    GOT["turn stays"] = party3.memorised(rt, pcs(rt)[3], acts3.TURN_UNDEAD)
    # eating: Sir Mikeal hungry, a ration in his pack
    S, b = statics(rt, 0)
    S[b + party3.FOOD:b + party3.FOOD + 2] = (40).to_bytes(2, "little")
    GOT["ration"] = put(rt, "rations", 0, 5)
    GOT["eat"] = acts3.eat(self, pcs(rt)[0], GOT["ration"])
    GOT["facing"] = party3.party_place(rt)[3]
    acts3.face(self, 1)


def at_300(self):
    # (review) a gambit's clicks stop if the inventory isn't what they expect: queued for box 1,
    # another's inventory opened under them - the rest dropped, nothing clicked blind
    rt = self.runtime
    ration = put(rt, "rations", 1, 4)
    acts3.eat(self, pcs(rt)[1], ration)
    # (step 2 swapped for a click on Sir Mikeal's portrait: his inventory now, not box 1's)
    due = self.gambit_queue[1][0]
    self.gambit_queue[1] = (due, [("click", 200, 25, "left")], self.gambit_queue[1][2])
    GOT["after"] = []
    real = self._pad_do

    def spy(inputs):
        if self.frames > due:
            GOT["after"] += [i[:3] for i in inputs]
        return real(inputs)
    self._pad_do = spy


def at_330(self):
    rt = self.runtime
    GOT["ate"] = (pcs(rt)[0].food > 40, GOT["ration"] in pcs(rt)[0].carried)
    GOT["faced"] = party3.party_place(rt)[3]
    GOT["queue"] = list(self.gambit_queue)


HOOKS = {150: at_150, 200: at_200, 260: at_260, 300: at_300, 330: at_330}
orig = host.Host._pad_tick


def tick(self, ms):
    orig(self, ms)
    hook = HOOKS.pop(self.frames, None)
    if hook:
        hook(self)


host.Host._pad_tick = tick
b = Path(OUT) / "eob3_acts"
shutil.rmtree(b, ignore_errors=True)
host.run(DATA3, input_script=[(340, ("close",))], window=(640, 400), save_base=b, layout="original", start="quick")
host.Host._pad_tick = orig

expect("a hand: attacks", GOT.get("attack"), True)
expect("... then recovering", GOT.get("recovering"), True)
expect("... so not again at once", GOT.get("again"), False)
expect("an empty hand: nothing", GOT.get("empty hand"), False)
expect("Magic Missile cast", GOT.get("missile"), True)
expect("... used up (one fewer memorised)", GOT.get("used up"), 0)
expect("... not cast again (none left)", GOT.get("missile again"), False)
expect("a potion: drunk, healed, gone", GOT.get("drink"), (True, True, False))
expect("a potion in another's pack: not this way", GOT.get("drink others"), False)
expect("Cure Light Wounds on Sir Mikeal: cast, healed, used up", (GOT.get("cure"), GOT.get("cured"), GOT.get("cure used")),
       (True, True, 0))
expect("Turn Undead, resting from the cure: no", GOT.get("turn resting"), False)
expect("Turn Undead cast, still there", (GOT.get("turn"), GOT.get("turn stays")), (True, 1))
expect("eating queued", GOT.get("eat"), True)
expect("... fed, the ration gone", GOT.get("ate"), (True, False))
expect("clicks stopped when another's inventory opened under them: none after it, none left",
       (GOT.get("after"), GOT.get("queue")), ([], []))
expect("facing turned right", GOT.get("faced"), (GOT.get("facing", 0) + 1) % 4)

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
