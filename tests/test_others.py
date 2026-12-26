"""The cleric's Others (our addition): characters dropped from the party and
NPCs who didn't join (Taghor, Dohrum, the raised dead) wait with the
dwarven cleric, who gets an Others button to ask them back - a page of
names at a time, with someone dropped first when the party is full. The
original's menus are unchanged while nobody waits (test_npc)."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys
sys.path.insert(0, SRC)
import npc
from game import Game, Player
from assets import load_level

D = DATA
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


def make(lv, block, facing, like=None, flags=0):
    g = Game(load_level(D, lv), Player(block % 32, block // 32, facing), data_dir=D)
    g.monsters.monsters.clear()
    if like is not None:
        g.party, g.items, g.flags, g.reserve = like.party, like.items, like.flags, like.reserve
    g.flags[17] |= flags
    return g


def labels(g):
    return [b for b, _ in g.camp.ctx.buttons]


def click(g, label):
    for name, (x, y, w, h) in g.camp.ctx.buttons:
        if name == label:
            g.camp_event("move", (x + 3, y + 3))
            g.camp_event("click", (x + 3, y + 3))
            return
    raise AssertionError(f"no button {label!r}; have {labels(g)}")


def talk(g, block, choices, seen=None):
    g.run_script(block, 1)
    assert isinstance(g.camp, npc.NpcDialog), "no NPC"
    choices = list(choices)
    for _ in range(300):
        if not isinstance(g.camp, npc.NpcDialog):
            break
        g.update(55)
        if not isinstance(g.camp, npc.NpcDialog):
            break
        now = labels(g)
        if seen is not None and now != ["MORE"]:
            seen.append(now)
        click(g, "MORE" if now == ["MORE"] else choices.pop(0))
    assert not choices, choices


def names(g):
    return [npc.reserve_name(w) for w in g.reserve]


def party(g):
    return [c.name for c in g.party[:6] if c.present]


CLERIC = 243

# Taghor tended but not taken: he waits with the cleric.
g = make(4, 432, 0)
start = party(g)
talk(g, 432, ["Tend his wounds", "no"])
expect("Taghor declined: at the cleric's", names(g), ["Taghor"])

# The cleric before Armun's been helped: his words, then Others / Leave.
g5 = make(5, CLERIC, 0, like=g)
seen = []
talk(g5, CLERIC, ["Others", "Taghor"], seen)
expect("before helping Armun: Others / Leave", seen[0], ["Others", "Leave"])
expect("... the names, and Cancel", seen[1], ["Taghor", "CANCEL"])
expect("Taghor rejoins", (party(g5), names(g5)), (start + ["Taghor"], []))
t = next(c for c in g5.party if c.name == "Taghor")
expect("... with his own things", sum(1 for i in t.inventory if i), 3)

# Nobody waiting: the cleric's menus as in the original.
seen = []
talk(g5, CLERIC, [], seen)
expect("nobody waiting: no Others", seen, [])

# Armun helped, Dohrum declined: he waits too.
a = make(5, 335, 1, like=g5)
talk(a, 335, ["Hear proposal", "Help him", "no"])
expect("Dohrum declined", names(a), ["Dohrum"])

# One of our own dropped (the camp's Drop Character): to the cleric, things on the floor.
c = make(5, CLERIC, 0, like=a)
who = c.party[1]
name, hp, xp = who.name, who.hp, list(who.experience)
floor_before = len(c.items.ring(c.player.y * 32 + c.player.x))
npc.drop_character(c, 1)
expect("dropped: waiting", names(c), ["Dohrum", name])
expect("... their things on the floor", len(c.items.ring(c.player.y * 32 + c.player.x)) > floor_before, True)

# The cleric's menu now: Heal Party, Others, Leave; ask the dropped one back.
seen = []
talk(c, CLERIC, ["Others", name], seen)
expect("menu with Others", seen[0], ["Heal Party", "Others", "Leave"])
back = next(x for x in c.party[:6] if x.name == name)
expect("rejoined as they were", (back.present, back.hp, back.experience, sum(1 for i in back.inventory if i)),
       (True, hp, xp, 0))
expect("still waiting", names(c), ["Dohrum"])

# A full party: someone must be dropped first - and they wait in turn.
c.reserve.append(npc.NPC_NAMES.index("Anya"))
seen = []
talk(c, CLERIC, ["Others", "Dohrum"], seen)              # (5 in the party: Dohrum makes 6)
six = party(c)
seen = []
talk(c, CLERIC, ["Others", "Anya", "Taghor"], seen)
expect("full: asked who to drop", seen[-1], six + ["CANCEL"])
expect("Anya in, Taghor out", ("Anya" in party(c), "Taghor" in party(c), names(c)), (True, False, ["Taghor"]))

# Cancel at the drop question: nothing changes.
talk(c, CLERIC, ["Others", "Taghor", "CANCEL", "CANCEL"])
expect("cancelled", ("Taghor" in party(c), names(c)), (False, ["Taghor"]))

# The cleric once used: his tired words, then Others / Leave.
c.flags[17] |= npc.F_CLERIC_USED
seen = []
talk(c, CLERIC, ["Leave"], seen)
expect("cleric used: Others / Leave", seen, [["Others", "Leave"]])

# Many waiting: a page of ten, Next, Cancel.
c.reserve[:] = [0, 1, 2, 3, 4, 5, 6, 7] + [npc.NPC_NAMES.index("Anya")] * 0
import copy
for k in range(5):
    extra = copy.deepcopy(c.party[0]); extra.name = f"SPARE{k}"
    c.reserve.append(extra)
seen = []
talk(c, CLERIC, ["Others", "Next", "SPARE3", "Anya"], seen)
expect("page 1: ten names, Next, Cancel", (len(seen[1]), seen[1][-2:]), (12, ["Next", "CANCEL"]))
expect("page 2: the rest", seen[2], ["SPARE2", "SPARE3", "SPARE4", "Next", "CANCEL"])
expect("SPARE3 in, Anya waits", ("SPARE3" in party(c), "Anya" in names(c), len(c.reserve)), (True, True, 13))

# Saved and loaded.
import saveload, shutil, pathlib
saveload.SAVE_DIR = pathlib.Path(OUT) / "saves_others"
shutil.rmtree(saveload.SAVE_DIR, ignore_errors=True)
saveload.save_slot(c, 0, "others")
g2 = saveload.load_slot(D, 0)
expect("saved and loaded", names(g2), names(c))
sp = next(w for w in g2.reserve if not isinstance(w, int))
expect("... a character's details", (sp.name, sp.hp, sp.levels), (c.reserve[8].name, c.reserve[8].hp,
                                                                  c.reserve[8].levels))

# A raised adventurer who won't join waits too.
r = make(5, CLERIC, 0, flags=0x10000)
bones = next(i for i, it in enumerate(r.items.items)
             if it.block != -1 and r.items.types[it.type].extra & 0x7F == 8 and it.value == 2)
r.set_hand(r.items.duplicate(bones))
talk(r, CLERIC, ["Resurrect Dead", "Beohram", "no"])
expect("Beohram raised, declined: waiting", names(r), ["Beohram"])

# Keirgar freed but declined: he waits with the cleric; fetched and taken to Armun, the prince is home.
k = make(10, 912, 0)
talk(k, 912, ["Free Him", "no"])
expect("Keirgar declined: waiting", names(k), ["Keirgar"])
k5 = make(5, CLERIC, 0, like=k, flags=0x10000)
talk(k5, CLERIC, ["Others", "Keirgar"])
expect("... fetched", "Keirgar" in party(k5), True)
k5b = make(5, 335, 1, like=k5)
talk(k5b, 335, [])
expect("... and home: the prince returned", bool(k5b.flags[17] & 0x80000), True)

# A full party, Taghor says yes, but nobody's dropped (Cancel): he waits with the cleric.
f = make(4, 432, 0)
for e in (0, 1):
    npc.init_npc(f, e)
talk(f, 432, ["Tend his wounds", "yes", "CANCEL"])
expect("Cancel at 'only six': Taghor waiting", (names(f), "Taghor" in party(f)), (["Taghor"], False))
sys.exit(1 if fails else 0)
