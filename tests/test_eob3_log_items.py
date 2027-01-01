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

"""EOB3's combat log, item descriptions and damage a turn, as EOB1/2's (aesop.log3, aesop.iteminfo3):
blows, misses, throws, spells and kills told, with the dice fixed; what an item's said to do; the
inventory's words under the mouse, the pad's slot, and none elsewhere; the character page's line."""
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


import eob3_pad
from aesop import acts3, automap3, gambits3, host, iteminfo3, party3

SEEN, HOOKS = {}, {}
_tick = host.Host._pad_tick
gambits3.update = lambda *a, **k: None               # (nobody acts but us)


class Dice:
    def __init__(self, v):
        self.v = v

    def randint(self, a, b):
        return max(a, min(b, self.v))


def tick(self, ms):
    _tick(self, ms)
    for at in sorted(k for k in HOOKS if k <= self.frames):
        HOOKS.pop(at)(self)


host.Host._pad_tick = tick


def run(name, script, hooks, layout="wide", graphics="enhanced_smooth"):
    HOOKS.clear()
    HOOKS.update(hooks)
    base = Path(OUT) / f"eob3_log_items_{name}"
    shutil.rmtree(base, ignore_errors=True)
    host.run(DATA3, input_script=script + [(max([t for t, _a in script] + list(hooks)) + 10, ("close",))],
             window=(1280, 800), save_base=base, layout=layout, graphics=graphics, start="quick")


def msg(h, name):
    return acts3.msg(h.runtime, name)


def pc(h, box):
    return next(p for p in party3.party(h.runtime) if p.box == box)


def said(name, fn):
    """Run `fn`, and keep what the message lines say until the next such step."""
    def go(h):
        SEEN["_now"] = SEEN[name] = []
        fn(h)
    return go


def on_print(h):
    real = h.log3.say

    def say(text):
        if h.combat_log:
            SEEN["_now"].append(text)
        real(text)
    h.log3.say = say


def foe(h, hp):
    """One of the level's monsters in the next square, with that many hit points, standing still."""
    ob = h.runtime.objects
    lv, x, y, f = h._party()
    dx, dy = automap3.DELTAS[f]
    if "foe" not in SEEN:
        SEEN["foe"] = [i for i in range(1000, 2000) if ob.lookup(i) >= 0 and ob.is_a(ob.class_of(i), "NPC")
                       and ob.statics(i)[4] == lv]
        ob.around[msg(h, "my turn")] = lambda *a: 0
        ob.around[msg(h, "party pursued?")] = lambda *a: 0
        on_print(h)
    if "at" in SEEN:
        ob.send(SEEN["at"], msg(h, "remove"), [])
    i = SEEN["foe"].pop(0)
    ob.send(i, msg(h, "remove"), [])
    ob.send(i, msg(h, "place"), [x + dx, y + dy, lv])
    b = ob.cls("NPC").base
    ob.statics(i)[b + 3:b + 5] = hp.to_bytes(2, "little")
    SEEN["at"] = i


def attack(box, die):
    def fn(h):
        h.runtime._dice = Dice(die)
        acts3.attack(h, pc(h, box), 0)
    return fn


def blow(die):
    def fn(h):
        h.runtime._dice = Dice(die)
        h.runtime.objects.send(SEEN["at"], msg(h, "contact"), [])
    return fn


def give_dagger(h):
    rt = h.runtime
    ob = rt.objects
    item = next(i for i in range(len(ob.list)) if iteminfo3.alive(rt, i) and ob.class_of(i) == "dagger")
    me = pc(h, 0)
    b = ob.cls("PC").base + party3.INVENTORY + 2 * acts3.HAND_SLOT[0]
    ob.statics(me.obj)[b:b + 2] = item.to_bytes(2, "little")
    ob.statics(item)[0:2] = me.obj.to_bytes(2, "little")
    SEEN["dagger"] = iteminfo3.name(rt, item)
    SEEN["thrown dpt"] = (iteminfo3.per_turn(rt, me), iteminfo3.bonus(rt, item))


def cast(spell, die):
    def fn(h):
        h.runtime._dice = Dice(die)
        ob = h.runtime.objects
        me = pc(h, 2)
        b = ob.cls("PC").base
        ob.statics(me.obj)[b + party3.SPELL_CNT + spell] = 1
        ob.statics(me.obj)[b + party3.M_STAT] = 0
        acts3.cast(h, me, spell)
    return fn


def off(h):
    h.combat_log = False
    attack(1, 20)(h)
    h.combat_log = True


run("log", [], {
    90: lambda h: foe(h, 300), 100: said("miss", attack(0, 1)), 140: said("hit", attack(1, 20)),
    150: said("blow misses", blow(1)), 155: said("blow", blow(20)), 160: said("missile spell", cast(13, 20)),
    200: said("burning hands", cast(11, 20)), 230: give_dagger, 232: said("throw", attack(0, 20)),
    270: said("off", off), 330: lambda h: foe(h, 2), 340: said("kill", attack(1, 20))})
expect("a miss", SEEN["miss"], ["Sir Mikeal attacks. Misses."])
expect("a hit: axe 1d8, +4 strength, +1", SEEN["hit"], ["Stonebeard hits the Grave Mist for 13 hp."])
expect("the monster misses, then hits", (SEEN["blow misses"][0].startswith("The Grave Mist misses "),
                                         SEEN["blow"][0].startswith("The Grave Mist hits ") and SEEN["blow"][0].endswith(" hp.")),
       (True, True))
expect("a spell's missile", (len(SEEN["missile spell"]), SEEN["missile spell"][0][:20]), (1, "Hits the Grave Mist "))
expect("a spell saved against", SEEN["burning hands"][0].endswith("hp (it resists, half)."), True)
expect("a thrown dagger, by its name", SEEN["throw"][0].startswith(f"Sir Mikeal's {SEEN['dagger'].lower()} hits the Grave Mist for "), True)
low, high = SEEN["thrown dpt"][0]
expect("... its damage a turn: 1d4 and its magic, no strength", (low, high), (1 + SEEN["thrown dpt"][1], 4 + SEEN["thrown dpt"][1]))
expect("the log off: nothing", SEEN["off"], [])
expect("a kill: the blow, then the experience each gets",
       (SEEN["kill"][0][:31], SEEN["kill"][1].startswith("Stonebeard kills the Grave Mist. ") and SEEN["kill"][1].endswith(" xp")),
       ("Stonebeard hits the Grave Mist ", True))


# --- what's said of items -----------------------------------------------------------------------
def items(h):
    rt = h.runtime
    ob = rt.objects
    me, mage = pc(h, 0), pc(h, 2)
    kinds = {}
    for i in range(len(ob.list)):
        if iteminfo3.alive(rt, i):
            kinds.setdefault(ob.class_of(i), i)
    SEEN["items"] = {k: iteminfo3.describe(rt, me, kinds[k]) for k in ("two-handed sword", "spellbook", "rations", "bow")}
    SEEN["mage"] = iteminfo3.describe(rt, mage, kinds["two-handed sword"])[-1]
    SEEN["dpt"] = [iteminfo3.per_turn(rt, p) for p in party3.party(rt)]
    sword = kinds["two-handed sword"]
    S, b = ob.statics(sword), ob.cls("items").base
    was = bytes(S[b:b + 2])
    S[b:b + 2] = (int.from_bytes(was, "little") & ~iteminfo3.UNKNOWN).to_bytes(2, "little")
    SEEN["known"] = (iteminfo3.describe(rt, me, sword)[0][:20], iteminfo3.describe(rt, me, sword)[-1], iteminfo3.bonus(rt, sword))
    S[b:b + 2] = was


def look(name):
    def fn(h):
        SEEN[name] = h.look[1] if h.look else None
    return fn


SLOTS = eob3_pad.PACK + eob3_pad.BODY
at = lambda k: eob3_pad.centre(SLOTS[k])


def press(t, name):
    return [(t, ("pad", "button", name)), (t + 4, ("pad", "button_up", name))]


for layout, graphics in (("wide", "enhanced_smooth"), ("original", "original"), ("original", "enhanced_smooth")):
    run(layout + graphics, [(120, ("click",) + tuple(eob3_pad.centre(eob3_pad.PORTRAITS[0]))), (135, ("move",) + tuple(at(16))),
                            (150, ("move",) + tuple(at(7))), (160, ("move", 60, 60))] + press(180, "dpad_right")
        + [(200, ("move",) + tuple(at(16))), (210, ("click",) + tuple(eob3_pad.centre(eob3_pad.CORNER)))],
        {110: items, 145: look("sword"), 157: look("empty"), 170: look("away"), 195: look("pad"), 230: look("page 2"),
         231: lambda h: SEEN.update(runs="".join(r.text for r in h.runtime.screen.text_runs or []))})
    where = f"{layout}, {graphics}: "
    expect(where + "the sword under the mouse", SEEN["sword"],
           ["Short sword +1. For fighters and thieves.", "Damage 1d6 (large: 1d8)."])
    expect(where + "an empty slot, and off the slots: nothing", (SEEN["empty"], SEEN["away"]), (None, None))
    expect(where + "the pad's slot", bool(SEEN["pad"]) and SEEN["pad"][0], "Rations.")
    expect(where + "nothing on the character page", SEEN["page 2"], None)
    if graphics != "original":
        expect(where + "the character page's line", "DMG PER TURN7-12" in SEEN["runs"], True)

expect("a two-handed sword, for a paladin", SEEN["items"]["two-handed sword"],
       ["Two-handed sword. For fighters and thieves.", "Damage 1d10 (large: 3d6), two-handed.",
        "Damage per turn in hand: 6-15 (now 7-12)"])
expect("... its magic known: it counts", (SEEN["known"][0], SEEN["known"][1]),
       ("Two-handed sword +%d." % SEEN["known"][2], "Damage per turn in hand: %d-%d (now 7-12)" % (6 + SEEN["known"][2], 15 + SEEN["known"][2])))
expect("... for the mage", SEEN["mage"], "Salina can't use it.")
expect("a spell book, food, a bow", (SEEN["items"]["spellbook"][1], SEEN["items"]["rations"], SEEN["items"]["bow"][1]),
       ("Sir Mikeal can't use it.", ["Rations.", "Food."], "Fires arrows, two-handed."))
expect("the damage a turn of the four", SEEN["dpt"], [(7, 12), (6, 13), (1, 4), (4, 9)])
print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
