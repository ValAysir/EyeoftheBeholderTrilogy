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

"""(EOB3 step E3-8d) EOB1/2's gambit rules for EOB3 (aesop.gambits3): every condition and
action on a World built by hand (a recorder for what's done), then in play: a "Single enemy ->
Left hand attack" gambit attacks; nothing acts while something holds the game."""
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


import gambits
from aesop import gambits3, party3
from aesop.gambits3 import World, Spell3, Running

# --- a world by hand -----------------------------------------------------------------------
SWORD, BOW, DART, BOOK, SYMBOL, HEAL, XHEAL, CURE, RATION, IRON = range(101, 111)
KINDS = {SWORD: ("long sword", "weapons", "arms", "items"), BOW: ("long bow", "bows", "arms", "items"),
         DART: ("dart", "weapons", "arms", "items"), BOOK: ("spellbook", "items"),
         SYMBOL: ("holy symbol", "items"), HEAL: ("potion/healing", "potions", "items"),
         XHEAL: ("potion/extra healing", "potions", "items"), CURE: ("potion/cure poison", "potions", "items"),
         RATION: ("rations", "items"), IRON: ("iron rations", "items")}
SPELLS = [Spell3(13, "Magic Missile", False, 1), Spell3(10, "Armor", False, 1), Spell3(35, "Fireball", False, 3),
          Spell3(110, "Bless", True, 1), Spell3(112, "Cure Light Wounds", True, 1),
          Spell3(115, "Turn Undead", True, 1), Spell3(149, "Raise Dead", True, 5)]


def pc(box, cls=0, hp=50, hp_max=50, hands=(SWORD, 0), carried=(), food=100, status=0, busy=(False, False), level=10):
    return party3.PC3(obj=30 + box, box=box, name=f"P{box}", cls=cls, levels=(level, 0, 0), hp=hp, hp_max=hp_max,
                      food=food, status=status, effects=0, hands=tuple(hands),
                      carried=list(carried) + [h for h in hands if h], busy_hands=tuple(busy))


def mon(x, y, undead=False, tried=False):
    return party3.Mon3(obj=900 + x * 32 + y, cls="m", x=x, y=y, level=1, hp=10, undead=undead, turn_tried=tried)


def world(party, monsters=(), walls=(), running=(), mem=None):
    return World(party=list(party), monsters=list(monsters), place=(1, 10, 10, 0),   # (facing north)
                 open_square=lambda x, y: (x, y) not in walls, running=list(running),
                 kind=lambda i: KINDS.get(i, ("",))[0], family=lambda i: KINDS.get(i, ()),
                 memorised=lambda p, s: (mem or {}).get((p.box, s), 0), arrows=lambda p: 5, spells=SPELLS)


class Rec:
    def __init__(self):
        self.done = []

    def attack(self, p, h):
        self.done.append(("attack", p.box, h)); return True

    def drink(self, p, item):
        self.done.append(("drink", p.box, item)); return True

    def eat(self, p, item):
        self.done.append(("eat", p.box, item)); return True

    def cast(self, p, spell, target):
        self.done.append(("cast", p.box, spell, target)); return True

    def face(self, turns):
        self.done.append(("face", turns)); return True


AHEAD, AHEAD2, LEFT, BEHIND = (10, 9), (10, 8), (9, 10), (10, 11)
p0, p1, p2 = pc(0), pc(1), pc(2, cls=3, hands=(BOOK, 0))
ct = gambits3.condition_target

# the enemy conditions
w = world([p0, p1, p2], [mon(*AHEAD)])
expect("any / single: a foe ahead", (ct(w, p0, "any"), ct(w, p0, "single"), ct(w, p0, "multiple"), ct(w, p0, "distant")),
       ("foe", "foe", None, None))
w = world([p0], [mon(*AHEAD), mon(*AHEAD)])
expect("multiple", (ct(w, p0, "single"), ct(w, p0, "multiple")), (None, "foe"))
w = world([p0], [mon(*AHEAD2)])
expect("distant (2 ahead, open between)", (ct(w, p0, "distant"), ct(w, p0, "any")), ("foe", "foe"))
w = world([p0], [mon(*AHEAD2)], walls=[AHEAD])
expect("... not past a wall", ct(w, p0, "distant"), None)
w = world([p0], [mon(*AHEAD, undead=True)])
expect("undead ahead", ct(w, p0, "undead"), "foe")
w = world([p0], [mon(*LEFT)])
expect("flank (left: 3 quarters right)", ct(w, p0, "flank"), "flank:3")
w = world([p0], [mon(*BEHIND)])
expect("flank (behind)", ct(w, p0, "flank"), "flank:2")
# hit points, status, allies
hurt = pc(1, hp=20)
w = world([p0, hurt])
expect("hp: self / ally worst off", (ct(w, hurt, "hp50"), ct(w, hurt, "hp30"), ct(w, p0, "ally50"), ct(w, p0, "ally30")),
       (1, None, 1, None))
expect("hp10", ct(world([pc(0, hp=4)]), pc(0, hp=4), "hp10"), 0)
psn = pc(1, status=party3.POISONED)
para = pc(2, status=party3.PARALYSED)
w = world([p0, psn, para])
expect("poisoned / paralysed allies, self poisoned", (ct(w, p0, "poisoned"), ct(w, p0, "paralysed"), ct(w, psn, "selfpoison")),
       (1, 2, 1))
dead = pc(1, hp=-10)
expect("ally dead", ct(world([p0, dead]), p0, "dead"), 1)
expect("anyone hungry (the hungriest)", ct(world([pc(0, food=20), pc(1, food=10)]), p0, "hungry"), 1)
# the buffs: only in a fight, off while EOB3's spell runs
w = world([p0], [mon(*AHEAD)])
expect("not blessed, in a fight", ct(w, p0, "nobless"), 0)
expect("... not out of one", ct(world([p0]), p0, "nobless"), None)
w = world([p0], [mon(*AHEAD)], running=[Running(cleric=True, index=0, recipient=-1)])
expect("... blessed (Bless running for the party)", ct(w, p0, "nobless"), None)
w = world([p0], [mon(*AHEAD)], running=[Running(cleric=False, index=0, recipient=p0.obj)])
expect("no Armor: on him", ct(w, p0, "noarmor"), None)

# the actions
ta = gambits3.try_action
r = Rec()
w = world([p0, p1, pc(2, hands=(SWORD, 0))], [mon(*AHEAD)])
expect("hand: front row melee at a foe ahead", (ta(w, p0, "hand0", "foe", r), r.done[-1]), (True, ("attack", 0, 0)))
expect("... not the back row", ta(w, pc(2, hands=(SWORD, 0)), "hand0", "foe", Rec()), False)
expect("... not an empty hand", ta(w, p0, "hand1", "foe", Rec()), False)
expect("... not a hand recovering", ta(w, pc(0, busy=(True, False)), "hand0", "foe", Rec()), False)
r = Rec()
expect("best: the first hand that can", (ta(w, pc(0, hands=(0, SWORD)), "best", "foe", r), r.done), (True, [("attack", 0, 1)]))
w2 = world([pc(2, hands=(BOW, 0)), pc(3, hands=(DART, 0))], [mon(*AHEAD2)])
expect("a bow / a dart: distant, from the back", (ta(w2, pc(2, hands=(BOW, 0)), "hand0", "foe", Rec()),
                                                 ta(w2, pc(3, hands=(DART, 0)), "hand0", "foe", Rec())), (True, True))
expect("... a sword can't reach", ta(world([p0], [mon(*AHEAD2)]), p0, "hand0", "foe", Rec()), False)
# (step 105) the missile lane: facing north, even boxes shoot down the left (regions 0, 2), odd the right
def mon_at(xy, region):
    m = mon(*xy)
    m.region = region
    return m


bow2, dart3 = pc(2, hands=(BOW, 0)), pc(3, hands=(DART, 0))
lane = lambda region, who: ta(world([p0, p1, bow2, dart3], [mon_at(AHEAD2, region)]), who, "hand0", "foe", Rec())
expect("lane: a foe on the shooter's side fires (left: 0, 2; right: 1, 3)",
       (lane(0, bow2), lane(2, bow2), lane(1, dart3), lane(3, dart3)), (True, True, True, True))
expect("... on the far side: holds fire", (lane(1, bow2), lane(3, bow2), lane(0, dart3), lane(2, dart3)),
       (False, False, False, False))
expect("... filling the square: fires", (lane(4, bow2), lane(4, dart3)), (True, True))
w = World(party=[p0], monsters=[mon_at(AHEAD2, 0)], place=(1, 10, 10, 1), kind=lambda i: KINDS.get(i, ("",))[0],
          family=lambda i: KINDS.get(i, ()), arrows=lambda p: 5, spells=SPELLS)
east = lambda region, who: ta(World(party=[who], monsters=[mon_at((12, 10), region)], place=(1, 10, 10, 1),
                                    kind=lambda i: KINDS.get(i, ("",))[0], family=lambda i: KINDS.get(i, ()),
                                    arrows=lambda p: 5, spells=SPELLS), who, "hand0", "foe", Rec())
expect("... facing east: left is north (0, 1), right south (2, 3)",
       (east(1, bow2), east(2, bow2), east(2, dart3), east(1, dart3)), (True, False, True, False))
# (step 105) the ranks behind reach beside / behind (as EOB1/2's): "Any enemy" holds for them, the hand strikes
back = pc(4, hands=(SWORD, 0))
six = [pc(b) for b in range(4)] + [back, pc(5)]
w = world(six, [mon(*LEFT)])
expect("rows behind: a foe beside in reach -> 'Any enemy' (flank:0, no turn)", ct(w, back, "any"), "flank:0")
expect("... the front row: not for it", ct(w, p0, "any"), None)
r = Rec()
expect("... the back row's sword strikes beside", (ta(w, back, "hand0", ct(w, back, "any"), r), r.done),
       (True, [("attack", 4, 0)]))
w = world(six, [mon(*BEHIND)])
expect("... the back row strikes behind ('Enemy at side or back' too)", (ta(w, back, "hand0", ct(w, back, "flank"), Rec()),
                                                                        ta(w, back, "face", ct(w, back, "flank"), Rec())),
       (True, True))
expect("... the middle row doesn't reach behind", ta(w, six[2], "hand0", ct(w, six[2], "flank"), Rec()), False)
expect("... nor the front row", ta(w, p0, "hand0", ct(w, p0, "flank"), Rec()), False)
expect("... a dart doesn't strike beside", ta(world([pc(b) for b in range(4)] + [pc(4, hands=(DART, 0))], [mon(*LEFT)]),
                                             pc(4, hands=(DART, 0)), "hand0", "flank:3", Rec()), False)
r = Rec()
me = pc(1, hp=20, carried=(XHEAL, HEAL))
expect("healing potion: the one who needs it, healing first", (ta(world([p0, me]), p0, "potion", 1, r), r.done),
       (True, [("drink", 1, HEAL)]))
expect("... none at full", ta(world([p0, pc(1, carried=(HEAL,))]), p0, "potion", 1, Rec()), False)
expect("... none in another's pack (EOB3)", ta(world([pc(0, carried=(HEAL,)), pc(1, hp=20)]), p0, "potion", 1, Rec()), False)
r = Rec()
expect("antidote", (ta(world([p0, pc(1, status=2, carried=(CURE,))]), p0, "curepotion", 1, r), r.done),
       (True, [("drink", 1, CURE)]))
r = Rec()
expect("eat: iron rations first", (ta(world([pc(0, food=20, carried=(RATION, IRON))]), pc(0, food=20, carried=(RATION, IRON)), "eat", 0, r), r.done),
       (True, [("eat", 0, IRON)]))
expect("... not when full", ta(world([pc(0, carried=(RATION,))]), pc(0, carried=(RATION,)), "eat", 0, Rec()), False)
r = Rec()
expect("face the enemy (flank)", (ta(world([p0], [mon(*LEFT)]), p0, "face", "flank:3", r), r.done), (True, [("face", 3)]))
expect("... nothing else at a flank", ta(world([p0], [mon(*LEFT)]), p0, "hand0", "flank:3", Rec()), False)
cleric = pc(3, cls=4, hands=(SYMBOL, 0))
r = Rec()
w = world([cleric], [mon(*AHEAD, undead=True)])
expect("turn undead (cleric, holy symbol)", (ta(w, cleric, "turn", "foe", r), r.done), (True, [("cast", 3, 115, None)]))
expect("... once per monster", ta(world([cleric], [mon(*AHEAD, undead=True, tried=True)]), cleric, "turn", "foe", Rec()), False)
expect("... not a fighter", ta(w, p0, "turn", "foe", Rec()), False)
mage = pc(2, cls=3, hands=(BOOK, 0))
r = Rec()
w = world([p0, mage], [mon(*AHEAD)], mem={(2, 13): 1})
expect("a spell memorised, the book in hand: cast (the caster's box, used only if EOB3 asks)",
       (ta(w, mage, "spell3:13", "foe", r), r.done), (True, [("cast", 2, 13, 2)]))
expect("... not memorised", ta(world([mage], [mon(*AHEAD)]), mage, "spell3:13", "foe", Rec()), False)
expect("... not without the book", ta(world([pc(2, cls=3)], [mon(*AHEAD)], mem={(2, 13): 1}), pc(2, cls=3), "spell3:13", "foe", Rec()), False)
r = Rec()
w = world([p0, mage], [mon(*AHEAD)], mem={(2, 13): 1, (2, 35): 1})
expect("offense, high-low: Fireball first", (ta(w, mage, "offense_down", "foe", r), r.done[-1][2]), (True, 35))
r = Rec()
expect("offense, low-high: Magic Missile first", (ta(w, mage, "offense_up", "foe", r), r.done[-1][2]), (True, 13))
r = Rec()
w = world([p0, cleric], [mon(*AHEAD)], mem={(3, 110): 1}, running=[Running(True, 0, -1)])
expect("protect: Bless running - not again", ta(w, cleric, "protect_up", "foe", r), False)
w = world([dead, cleric], mem={(3, 149): 1, (3, 112): 1})
r = Rec()
expect("Raise Dead only on the dead, Cure not", (ta(w, cleric, "spell3:149", 1, r), ta(w, cleric, "spell3:112", 1, Rec())),
       (True, False))

# lists, slots, order, rest
keys = [k for k, _ in gambits3.actions_for3(mage, SPELLS)]
expect("a mage's actions: EOB1/2's basics, the magic actions, mage spells only",
       (keys[:len(gambits.BASIC_ACTIONS)] == [k for k, _ in gambits.BASIC_ACTIONS], "turn" in keys, "offense_up" in keys,
        "spell3:13" in keys, "spell3:110" in keys), (True, False, True, True, False))
keys = [k for k, _ in gambits3.actions_for3(pc(0, cls=2), SPELLS)]
expect("a paladin's: turn undead and cleric spells (no Turn Undead spell twice)",
       ("turn" in keys, "spell3:110" in keys, "spell3:115" in keys, "spell3:13" in keys), (True, True, False, False))
expect("slots as EOB1/2's", (gambits.slots(pc(0, cls=0, level=10)), gambits.slots(pc(0, cls=3, level=11))), (5, 11))
a = pc(0)
a.gambits = [["multiple", "hand1"], ["single", "hand0"], ["single", "hand1"]]
r = Rec()
w = world([a], [mon(*AHEAD)])
done = gambits3.update(w, 100, r)
expect("the first that holds and can be done", (done, r.done), ([(0, "hand0")], [("attack", 0, 0)]))
expect("... then a rest of 1 s", a.gambit_rest, gambits.GAMBIT_REST_MS)
expect("... nothing during it", gambits3.update(w, 500, Rec()), [])
expect("... again after it", gambits3.update(w, 500, Rec()), [(0, "hand0")])
for label, who in (("unconscious", pc(0, hp=0)), ("paralysed", pc(0, status=party3.PARALYSED)),
                   ("petrified", pc(0, status=party3.PETRIFIED)), ("dead", pc(0, hp=-10))):
    who.gambits = [["single", "hand0"]]
    expect(f"can't act: {label}", gambits3.update(world([who], [mon(*AHEAD)]), 100, Rec()), [])
off = pc(0)
off.gambits, off.gambits_on = [["single", "hand0"]], False
expect("switched off", gambits3.update(world([off], [mon(*AHEAD)]), 100, Rec()), [])
b = pc(0)
b.gambits = [["single", "hand0"]]
expect("busy: nothing", gambits3.update(world([b], [mon(*AHEAD)]), 100, Rec(), busy=lambda: True), [])

# (review) one action a check: the next character looks at the game as it is after it
h1, h2 = pc(1, carried=(HEAL,)), pc(2, carried=(HEAL,))
hurt = pc(3, hp=10, carried=(HEAL, XHEAL))
h1.gambits = [["ally50", "potion"]]
h2.gambits = [["ally50", "potion"]]
r = Rec()
done = gambits3.update(world([h1, h2, hurt]), 100, r)
expect("two 'Ally HP < 50% -> potion': one drink a check", (len(done), len(r.done)), (1, 1))
expect("... the other's rest still counts down", h2.gambit_rest, 0)
# (review) a spell under an enemy condition is aimed at the caster (as EOB1/2's), not at nobody
r = Rec()
w = world([p0, cleric], [mon(*AHEAD)], mem={(3, 112): 1})
expect("'Any enemy -> Cure Light Wounds': on the caster", (ta(w, cleric, "spell3:112", "foe", r), r.done),
       (True, [("cast", 3, 112, 3)]))
# (review) no eating in a fight (its clicks would take the player's inventory mid-fight)
r = Rec()
hungry = pc(0, food=20, carried=(RATION,))
expect("hungry, in a fight: not now", ta(world([hungry], [mon(*AHEAD)]), hungry, "eat", 0, r), False)
# (step 105) the inventory open: everything acts but eating (its clicks are the inventory's)
w = world([hungry])
w.inventory_open = True
expect("hungry, the inventory open: not now", ta(w, hungry, "eat", 0, Rec()), False)
w = world([p0], [mon(*AHEAD)])
w.inventory_open = True
expect("... an attack still goes", ta(w, p0, "hand0", "foe", Rec()), True)

# --- in play ---------------------------------------------------------------------------------
if DATA3:
    from aesop import host
    GOT = {"hits": []}
    orig_send = None

    def at_120(self):
        # Sir Mikeal: "Single enemy -> Left hand attack"; a grave mist moved to the square ahead
        rt = self.runtime
        self.set_gambits(party3.party(rt)[0].obj, [["single", "hand0"]], True)
        lv, x, y, f = party3.party_place(rt)
        dx, dy = gambits3.DELTAS[f]
        m = party3.monsters(rt)[0]
        S = rt.objects.statics(m.obj)
        S[party3.EX], S[party3.EY] = x + dx, y + dy
        GOT["mon"] = m.obj

    def at_200(self):
        GOT["busy"] = gambits3.busy(self)
        self._pad_do([("click", 200, 25, "left")])        # (the inventory opened)

    def at_215(self):
        GOT["busy inv"] = gambits3.busy(self)
        GOT["hits at 215"] = GOT["hits"].count(("PC", [16, 0]))

    def at_280(self):
        GOT["hits at 280"] = GOT["hits"].count(("PC", [16, 0]))
        GOT["still open"] = self._pad_screen()

    import aesop.objects as O
    real_send = O.ObjectSystem.send

    def spy(self, index, message, args):
        if self.res.message_names.get(message) == "use/attack request":
            GOT["hits"].append((self.class_of(index), list(args)[:2]))
        return real_send(self, index, message, args)

    O.ObjectSystem.send = spy
    HOOKS = {120: at_120, 200: at_200, 215: at_215, 280: at_280}
    orig = host.Host._pad_tick

    def tick(self, ms):
        orig(self, ms)
        hook = HOOKS.pop(self.frames, None)
        if hook:
            hook(self)

    host.Host._pad_tick = tick
    b = Path(OUT) / "eob3_gambits"
    shutil.rmtree(b, ignore_errors=True)
    host.run(DATA3, input_script=[(290, ("close",))], window=(640, 400), save_base=b, layout="original", start="quick")
    host.Host._pad_tick = orig
    O.ObjectSystem.send = real_send
    expect("in play: the gambit attacks the monster ahead", ("PC", [16, 0]) in GOT["hits"], True)
    expect("... at most once a second (2 s: 2 or 3)", 1 <= GOT["hits"].count(("PC", [16, 0])) <= 3, True)
    expect("... not busy in the dungeon", GOT.get("busy"), False)
    expect("(step 105) not busy with the inventory open", GOT.get("busy inv"), False)
    expect("... the gambit attacks while it's open", GOT["hits at 280"] > GOT["hits at 215"], True)
    expect("... and the inventory stays open", GOT.get("still open"), "inventory")

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
