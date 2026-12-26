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

"""(trilogy build) Step E6: EOB2's NPCs - the presets and faces, Insal,
Calandra and Shorn, the resurrection and Tanglor, "Others" at the
resurrection (our addition), Insal's theft at rest, the horn and used-up
hand items. Skips without EOB2's data."""
from _env import SRC, DATA, OUT, DATA2  # (paths: see _env.py)
import sys

import games

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


if not DATA2:
    print("skipped: EOB2_DATA isn't set")
    print("FAILS:", fails)
    sys.exit(0)

import assets
import npc
import hud as H
from assets import read_game_file
from formats import decode_image
from game import Game, Player

games.select("eob2")


def make(n, block, facing, sub=0, graphics=False):
    lvl = assets.load_level(DATA2, n, sub)
    g = Game(lvl, Player(block % 32, block // 32, facing), data_dir=DATA2, load_graphics=graphics)
    g.rng.seed(5)
    return g


# --- Task 1: the presets and the faces
try:
    g = make(4, 171, 2)
    for c in g.party[4:]:
        c.flags = 0
    ci = npc.init_npc(g, 0)
    c = g.party[ci]
    expect("Insal: name, hp, class, portrait, levels", (c.name, c.hp, c.hp_max, c.cls, c.portrait, list(c.levels)),
           ("Insal", 3, 39, 5, -1, [6, 0, 0]))
    ci = npc.init_npc(g, 4)
    c = g.party[ci]
    its = g.items.items
    expect("Tanglor: name, levels, experience", (c.name, list(c.levels), list(c.experience)),
           ("Tanglor", [7, 7, 0], [0x10FC2, 0x10FC2, 0]))
    expect("... slots 0, 1 and 17 hold copies of templates 4, 8 and 36",
           [(its[c.inventory[s]].type, its[c.inventory[s]].value) for s in (0, 1, 17)],
           [(its[t].type, its[t].value) for t in (4, 8, 36)])
    expect("... copies, not the templates", [c.inventory[s] not in (4, 8, 36) and c.inventory[s] > 0
                                             for s in (0, 1, 17)], [True] * 3)
    hudg = H.load_hud_graphics(DATA2)
    expect("six NPC faces, 32 x 32", [(f.width, f.height) for f in hudg.npc_portraits], [(32, 32)] * 6)
    op = decode_image(read_game_file(DATA2, "OUTPORTS.CPS"))
    corner = bytes(b for r in range(32) for b in op[r * 320:r * 320 + 32])
    expect("face 0 is OUTPORTS.CPS's top-left 32 x 32", bytes(hudg.npc_portraits[0].pixels) == corner, True)
finally:
    games.select("eob1")


# --- Task 2: Insal, Calandra and Shorn, played from their squares
import audio
from camp import Event
from script import ON_ENTER

sounds = []
audio.play = lambda track, volume=0xFF: sounds.append(track)
audio.stop = lambda: sounds.append("stop")


def click(g, label):
    for name, (x, y, w, h) in g.camp.ctx.buttons:
        if name == label:
            g.camp_event("move", (x + 3, y + 3))
            g.camp_event("click", (x + 3, y + 3))
            return
    raise AssertionError(f"no button {label!r}; have {[n for n, _ in g.camp.ctx.buttons]}")


def drive(g, choices, cls=None):
    """Click MORE / OK through, and the choices in turn; returns the button sets seen."""
    cls = cls or npc.NpcDialog
    choices = list(choices)
    seen = []
    n = 0
    while isinstance(g.camp, cls):
        g.update(55)
        if not isinstance(g.camp, cls):
            break
        labels = [b for b, _ in g.camp.ctx.buttons]
        n += 1
        assert n < 300
        if not labels:
            continue
        seen.append(labels)
        if labels in (["MORE"], ["OK"]):
            click(g, labels[0])
        else:
            assert choices, f"out of choices at {labels}"
            click(g, choices.pop(0))
    assert not choices, f"unused choices {choices}"
    return seen


def enter(g, block, ev=ON_ENTER):
    g.run_script(block, ev)
    assert isinstance(g.camp, npc.NpcDialog), f"no NPC; notes {sorted(map(str, getattr(g, '_notes', ())))}"
    return g.camp.ctx


def names(g):
    return [c.name for c in g.party[:6] if c.present]


def notes(g):
    return [n for n in getattr(g, "_notes", []) if "step E6" in str(n)]


def fill_party(g):
    for i in (3, 5):
        npc.init_npc(g, i)


games.select("eob2")
try:
    # Insal: yes
    g = make(1, 367, 0)
    sounds.clear()
    ctx = enter(g, 367)
    seen = drive(g, ["yes"])
    expect("Insal: sound 57, then yes / no", (sounds[:1], seen[0]), ([57], ["yes", "no"]))
    expect("... he joins; flag 0x40", ("Insal" in names(g), bool(g.flags[17] & 0x40)), (True, True))
    expect("... TEXT.DAT 1 asked, 3 confirmed", ctx.transcript[:2], [npc.text_dat(g, 1), npc.text_dat(g, 3)])
    expect("... no E6 notes", notes(g), [])
    # Insal: no
    g = make(1, 367, 0)
    ctx = enter(g, 367)
    drive(g, ["no"])
    expect("Insal refused: TEXT.DAT 2 shown, not in the party, no 0x40",
           (npc.text_dat(g, 2) in ctx.transcript, "Insal" in names(g), bool(g.flags[17] & 0x40)), (True, False, False))
    # A full party: yes, the drop list, CANCEL
    g = make(1, 367, 0)
    fill_party(g)
    before = names(g)
    enter(g, 367)
    seen = drive(g, ["yes", "CANCEL"])
    expect("full party: the drop list (six names and CANCEL)", seen[-1], before + ["CANCEL"])
    expect("... CANCEL: the party unchanged, flag 0x40 still set (Review Focus 1)",
           (names(g), bool(g.flags[17] & 0x40)), (before, True))
    # Inventory open when he's met (Review Focus 6)
    g = make(1, 367, 0)
    g.open_inventory(0)
    enter(g, 367)
    expect("inventory open: closed, the conversation shown (Review Focus 6)",
           (g.inventory_char, isinstance(g.camp, npc.NpcDialog)), (None, True))
    drive(g, ["no"])

    # Calandra: talk, yes
    g = make(2, 845, 0)
    sounds.clear()
    ctx = enter(g, 845)
    seen = drive(g, ["talk", "yes"])
    expect("Calandra: sound 53, talk / leave, then stop, sound 91",
           (sounds[:3], seen[0]), ([53, "stop", 91], ["talk", "leave"]))
    expect("... TEXT.DAT 4 first", ctx.transcript[0], npc.text_dat(g, 4))
    expect("... she joins", "Calandra" in names(g), True)
    # Calandra: leave
    g = make(2, 845, 0)
    enter(g, 845)
    drive(g, ["leave"])
    expect("Calandra left: flag 0x20, not in the party", (bool(g.flags[17] & 0x20), "Calandra" in names(g)),
           (True, False))

    # Shorn: release him, both rolls
    outcomes = {}
    for seed in range(40):
        g = make(2, 746, 0)
        g.rng.seed(seed)
        sounds.clear()
        ctx = enter(g, 746)
        g.update(55)
        click(g, "release him")
        labels = []
        for _ in range(20):
            g.update(55)
            labels = [b for b, _ in g.camp.ctx.buttons] if isinstance(g.camp, npc.NpcDialog) else []
            if labels == ["MORE"]:
                click(g, "MORE")
            elif labels:
                break
        kind = "ok" if labels == ["OK"] else "join" if labels == ["yes", "no"] else repr(labels)
        drive(g, ["yes"] if kind == "join" else [])
        if kind in outcomes:
            continue
        outcomes[kind] = (sounds[:1], npc.text_dat(g, 9) in ctx.transcript, "Shorn" in names(g),
                          bool(g.flags[17] & 8))
        if len(outcomes) == 2:
            break
    expect("Shorn released, 1d2 = 1: TEXT.DAT 9 with OK, not joined, flag 8",
           outcomes.get("ok"), ([55], True, False, True))
    expect("... 1d2 = 0: the join offer, he joins, flag 8", outcomes.get("join"), ([55], False, True, True))
    # Shorn: leave (Review Focus 4)
    g = make(2, 746, 1)
    ran = []
    real_run = g.runner.run
    g.runner.run = lambda block, event: (ran.append((block, event)), real_run(block, event))[1]
    enter(g, 746)
    drive(g, ["leave"])
    expect("Shorn left: the party faces north; the encounter's script carries on and walks it back 3 squares"
           " (its own -24 moves, each with the squares' scripts)",
           (g.player.facing, g.player.y * 32 + g.player.x, ran[:2], g.camp is None, notes(g)),
           (0, 650, [(746, ON_ENTER), (746, 2)], True, []))
finally:
    games.select("eob1")

# The scene, with graphics
games.select("eob2")
try:
    from scene import SceneBuilder, VIEW_W, VIEW_H
    g = make(1, 367, 0, graphics=True)
    plain = SceneBuilder(g.level, g.gfx, g.item_gfx, g).render(g.player.x, g.player.y, g.player.facing)
    enter(g, 367)
    buf = bytearray(64000)
    hudg = H.load_hud_graphics(DATA2)
    g.camp.draw(buf, hudg)
    area = bytes(b for r in range(VIEW_H) for b in buf[r * 320:r * 320 + VIEW_W])
    expect("the scene: Insal drawn over the view", area != plain and any(area), True)
    drive(g, ["no"])
finally:
    games.select("eob1")


# --- Task 3: the resurrection (level 5, square 65) and Tanglor (level 7, square 116)
import scriptdialog as SD
from script import ON_CLICK


def bones(g, value, ci=0, slot=5):
    item = g.items.duplicate(19)                 # (an item of type 33: remains)
    g.items.items[item].value = value
    g.party[ci].inventory[slot] = item
    return item


def at_altar(g):
    g.run_script(65, ON_CLICK)
    for _ in range(20):
        if isinstance(g.camp, SD.ScriptDialog) and g.camp.ctx.buttons:
            break
        g.update(55)
    return [b for b, _ in g.camp.ctx.buttons] if isinstance(g.camp, SD.ScriptDialog) else []


def spent(g):
    return [bool(g.flags[5] & (1 << b)) for b in (9, 10, 11)]


games.select("eob2")
try:
    # a dead character
    g = make(5, 65, 0)
    g.party[1].hp = -10
    labels = at_altar(g)
    expect("resurrection: the dead, then ABORT", labels, [g.party[1].name, "ABORT"])
    drive(g, [g.party[1].name], cls=SD.ScriptDialog)
    expect("... raised with 1 hp; the first of its three powers spent", (g.party[1].hp, spent(g)),
           (1, [True, False, False]))
    expect("... no E6 notes", notes(g), [])
    # Calandra's bones in a pack
    g = make(5, 65, 0)
    item = bones(g, 2)
    labels = at_altar(g)
    expect("bones of Calandra offered", labels, ["Calandra", "ABORT"])
    drive(g, ["Calandra"], cls=SD.ScriptDialog)
    expect("... she joins, the bones gone", ("Calandra" in names(g), item in g.party[0].inventory, spent(g)),
           (True, False, [True, False, False]))
    # nobody (Review Focus 2); bones of value 9 left out
    g = make(5, 65, 0)
    bones(g, 9)
    labels = at_altar(g)
    expect("nobody to raise: only ABORT (bones of value 9 not offered)", labels, ["ABORT"])
    drive(g, ["ABORT"], cls=SD.ScriptDialog)
    expect("... result 0: nothing spent", spent(g), [False, False, False])
    # bones in the hand count too
    g = make(5, 65, 0)
    item = g.items.duplicate(19)
    g.items.items[item].value = 3
    g.set_hand(item, announce=False)
    expect("bones in the hand offered", at_altar(g), ["Shorn", "ABORT"])
    drive(g, ["ABORT"], cls=SD.ScriptDialog)

    # Tanglor (special event 4)
    g = make(7, 116, 0)
    g.run_script(116, ON_ENTER)
    seen = []
    n = 0
    while g.camp is not None and n < 200:
        n += 1
        g.update(55)
        labels = [b for b, _ in g.camp.ctx.buttons] if g.camp is not None and hasattr(g.camp, "ctx") else []
        if labels:
            seen.append(labels)
            click(g, labels[0])
    expect("Tanglor joins (first answers chosen)", ("Tanglor" in names(g), notes(g)), (True, []))
    g = make(7, 116, 0)
    fill_party(g)
    before = names(g)
    g.run_script(116, ON_ENTER)
    seen = []
    n = 0
    while g.camp is not None and n < 200:
        n += 1
        g.update(55)
        labels = [b for b, _ in g.camp.ctx.buttons] if g.camp is not None and hasattr(g.camp, "ctx") else []
        if labels:
            seen.append(labels)
            click(g, "CANCEL" if "CANCEL" in labels else labels[0])
    expect("Tanglor with a full party: the drop list, CANCEL keeps the party",
           (before + ["CANCEL"] in seen, names(g)), (True, before))
finally:
    games.select("eob1")


# --- Task 3b: (our addition) "Others" at EOB2's resurrection
games.select("eob2")
try:
    expect("the reserve's place", games.T.RESERVE_PLACE, (5, 65))
    # Insal refused waits there; at the altar "Others" calls him back, free
    g = make(1, 367, 0)
    enter(g, 367)
    drive(g, ["no"])
    expect("Insal refused: waiting", [npc.reserve_name(w) for w in npc.reserve_of(g)], ["Insal"])
    g.change_level(5, 65, 0)
    labels = at_altar(g)
    expect("... the altar offers Others before ABORT", labels, ["Others", "ABORT"])
    drive(g, ["Others", "Insal"], cls=SD.ScriptDialog)
    expect("... Insal rejoins, no power spent, nobody waiting", ("Insal" in names(g), spent(g), npc.reserve_of(g)),
           (True, [False, False, False], []))
    # powers spent: the original's text, then Others / Leave
    g = make(5, 65, 0)
    npc.send_to_cleric(g, 0)
    g.flags[5] |= (1 << 9) | (1 << 10) | (1 << 11)
    g.run_script(65, ON_CLICK)
    for _ in range(5):
        g.update(55)
    expect("powers spent, someone waiting: Others / Leave",
           (isinstance(g.camp, npc.NpcDialog), [b for b, _ in g.camp.ctx.buttons] if g.camp else None),
           (True, ["Others", "Leave"]))
    drive(g, ["Others", "Insal"])
    expect("... Insal rejoins", "Insal" in names(g), True)
    # powers spent, nobody waiting: no dialog
    g = make(5, 65, 0)
    g.flags[5] |= (1 << 9) | (1 << 10) | (1 << 11)
    g.run_script(65, ON_CLICK)
    g.update(55)
    expect("powers spent, nobody waiting: no dialog", isinstance(g.camp, npc.NpcDialog), False)
    # someone dropped (the full party's drop list) waits there; a full party calling back drops another
    g = make(5, 65, 0)
    fill_party(g)
    npc.send_to_cleric(g, 0)
    labels = at_altar(g)
    drive(g, ["Others", "Insal", "Amber"], cls=SD.ScriptDialog)
    expect("full party: Amber dropped for Insal, and she waits there (Review Focus 5)",
           ("Insal" in names(g), "Amber" in names(g), [npc.reserve_name(w) for w in npc.reserve_of(g)]),
           (True, False, ["Amber"]))
    # Tanglor's drop list cancelled: he waits there
    g = make(7, 116, 0)
    fill_party(g)
    g.run_script(116, ON_ENTER)
    n = 0
    while g.camp is not None and n < 200:
        n += 1
        g.update(55)
        labels = [b for b, _ in g.camp.ctx.buttons] if g.camp is not None and hasattr(g.camp, "ctx") else []
        if labels:
            click(g, "CANCEL" if "CANCEL" in labels else labels[0])
    expect("Tanglor cancelled: he waits there", [npc.reserve_name(w) for w in npc.reserve_of(g)], ["Tanglor"])
finally:
    games.select("eob1")


# --- Task 4: Insal at rest, the horn, used-up hand items
import actions
import spells
import camp as C


def mk(g, type_, value):
    tmpl = next(i for i, it in enumerate(g.items.items) if i and it.type == type_)
    item = g.items.duplicate(tmpl)
    g.items.items[item].value = value
    return item


def thief_party(n_others=4, insal_hp=None):
    g = make(4, 171, 2)
    for c in g.party[n_others:]:
        c.flags = 0
    for c in g.party[:6]:
        c.inventory[2:16] = [0] * 14
        c.inventory[17:] = [0] * 10
    ci = npc.init_npc(g, 0)
    if insal_hp is not None:
        g.party[ci].hp = insal_hp
    g.flags[17] |= 0x46
    return g, ci


def carry(g, ci, items):
    for k, item in enumerate(items):
        g.party[ci].inventory[5 + k] = item


games.select("eob2")
try:
    g, ci = thief_party()
    loot = [mk(g, 1, 2), mk(g, 31, 0), mk(g, 31, 1), mk(g, 31, 2), mk(g, 39, 1), mk(g, 47, 0), mk(g, 47, 3)]
    fourth = mk(g, 31, 4)
    carry(g, 0, loot + [fourth])
    expect("rest_npc is EOB2's hook (EOB1 none)",
           (games.REGISTRY["eob1"].rest_npc, games.REGISTRY["eob2"].rest_npc is not None), (None, True))
    msgs = games.current().rest_npc(g)
    block = g.player.y * 32 + g.player.x
    left = [g.items.items[i].type for i in g.items.ring(block)]
    note = [i for i in g.items.ring(block) if g.items.items[i].value == 26
            and g.items.items[i].type == g.items.items[28].type]
    expect("theft: Insal gone", "Insal" in names(g), False)
    expect("... the items taken (block -1 / free), a fourth type-31 kept",
           ([g.party[0].inventory[5 + k] for k in range(8)], g.items.items[fourth].type),
           ([0] * 7 + [fourth], 31))
    expect("... template 28's item with value 26 on the party's square", len(note), 1)
    expect("... script flags 2 and 4 cleared", g.flags[17] & 0x46, 0x40)
    expect("... the two messages", msgs, ["As you awaken, you\rdiscover that Insal\rthe thief is gone!",
                                          "A quick inventory\rreveals equipment\rhas been stolen!"])
    # Review Focus 3
    for label, (others, hp) in (("4 characters", (3, None)), ("Insal at -10", (4, -10))):
        g, ci = thief_party(others, hp)
        item = mk(g, 31, 0)
        carry(g, 0, [item])
        msgs = games.current().rest_npc(g)
        expect(f"{label}: nothing happens", (msgs, g.party[ci].name, g.party[0].inventory[5]), ([], "Insal", item))
    g = make(4, 171, 2)
    expect("no Insal: nothing happens", games.current().rest_npc(g), [])

    # The camp calls it after more than 4 hours' rest
    g, ci = thief_party()
    g.party[ci].hp = 38
    for c in g.party[:6]:
        c.food = 100
    for m in g.monsters.monsters:               # (no monsters to cut the rest short)
        m.block = 0
    g.open_camp()
    gen = g.camp.rest_party(until_healed=True)
    seen = []
    view = next(gen)
    try:
        for _ in range(5000):
            if isinstance(view, C.ConfirmView):
                b = view.buttons[0]
                x, y, w, h = b.rect
                view = gen.send(C.Event("click", x + 1, y + 1))
                continue
            if isinstance(view, C.TextBoxView):
                seen.append(view.message)
            view = gen.send(C.Event("tick", dt=600000))
    except StopIteration:
        pass
    expect("camp: a long rest - Insal's messages shown, he's gone",
           (any("Insal" in str(m) for m in seen), "Insal" in names(g)), (True, False))

    # an interrupted rest (monsters near, as at level 4's start): Insal stays (Review Focus 3)
    g, ci = thief_party()
    g.open_camp()
    gen = g.camp.rest_party(until_healed=True)
    res = None
    try:
        view = next(gen)
        for _ in range(50):
            view = gen.send(C.Event("tick", dt=600000))
    except StopIteration as stop:
        res = stop.value
    expect("camp: rest cut short by monsters - Insal stays", (res, "Insal" in names(g)), (True, True))

    # The horn
    g = make(4, 171, 2)
    horn_type = next(t for t, ty in enumerate(g.items.types) if (ty.extra & 0x7F) == 19)
    horn = mk(g, horn_type, 3)
    g.party[0].inventory[0] = horn
    sounds.clear()
    shown = []
    g.show = lambda text, *a, **k: shown.append(text)
    actions.use_hand(g, 0, 0)
    expect("the horn, value 3", (shown[-1:], sounds[-1:]), (["A melodious sound comes from the horn."], [0x42]))

    # Used-up hand items
    g = make(4, 171, 2)
    wand = mk(g, 48, 5)
    g.items.items[wand].flags = (g.items.items[wand].flags & ~0x3F) | 1
    g.party[0].inventory[0] = wand
    spells._use_up_hand_item(g, 0, 0)
    expect("a wand of value 5 (mystic defense) keeps its charge", (g.party[0].inventory[0], g.items.items[wand].flags & 0x3F),
           (wand, 1))
    w62 = mk(g, 62, 7)
    g.items.items[w62].flags = (g.items.items[w62].flags & ~0x3F) | 1
    g.party[0].inventory[0] = w62
    spells._use_up_hand_item(g, 0, 0)
    expect("a type-62 wand with its last charge is gone", g.party[0].inventory[0], 0)
    t26 = mk(g, 26, 28)
    g.party[0].inventory[1] = t26
    spells._use_up_hand_item(g, 0, 1)
    expect("a type-26 item is used up", g.party[0].inventory[1], 0)
finally:
    games.select("eob1")

print("FAILS:", fails)
sys.exit(1 if fails else 0)
