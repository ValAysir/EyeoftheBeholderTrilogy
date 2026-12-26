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

"""(trilogy build) Step E7: carrying an EOB1 party into EOB2 (the original's
TransferPartyWiz) - the conversions, the screen, EOB2's main menu and the
start. Skips without EOB2's data."""
from _env import SRC, DATA, OUT, DATA2  # (paths: see _env.py)
import copy
import os
import sys
from pathlib import Path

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

import npc
import saveload
import transfer
from assets import load_level
from game import Game, Player
from items import Item, load_items
from party import CLASS_TYPES, SLOT_QUIVER

ORIGINAL = Path(DATA2).parent / "EYE" / "EOBDATA.SAV"
orig = ORIGINAL.read_bytes()

# An EOB1 save with six: the default party, two NPCs (Kirath and Keirgar), our extras
g1 = Game(load_level(DATA, 1), Player(10, 15, 0), data_dir=DATA)
npc.init_npc(g1, 2)
npc.init_npc(g1, 8)
g1.party[0].portrait, g1.party[0].portrait_alt = 47, "b"
g1.party[1].hp = -10
g1.party[2].experience = [2_000_000, 0, 0]
six = saveload.build_save(g1)
six_extras = saveload.extras_of(g1)

# --- Task 3: the conversions
games.select("eob2")
try:
    T = games.T
    chars, old = transfer.read_party(orig, None)
    expect("read: the original save's four", [c.name for c in chars if c.present], ["OPAL", "ARIA", "LEANDRA", "RYNN"])
    leandra_bits = chars[2].mage_spells_known
    transfer.convert_stats(chars)
    want = 0
    for k in range(25):
        if leandra_bits & (1 << k):
            f = T.TRANSFER_CONVERT[k + 1] - 1
            if f != -1:
                want |= 1 << f
    expect("Leandra's spell book through the convert table", hex(chars[2].mage_spells_known), hex(want))
    expect("hp at max, food 100", [(c.hp == c.hp_max, c.food) for c in chars[:4]], [(True, 100)] * 4)
    from party import CLASS_TYPES
    # (the old spells are cleared; a cleric has Cure Light Wounds and a mage Magic Missile memorised: one each)
    expect("spells and effects cleared (but the starting spell)",
           [(sum(1 for s in c.mage_spells if s), sum(1 for s in c.cleric_spells if s and s != 29), c.effect_flags) for c in chars[:4]],
           [(int(1 in CLASS_TYPES[c.cls]), int(2 in CLASS_TYPES[c.cls]), 0) for c in chars[:4]])

    c6, old6 = transfer.read_party(six, six_extras)
    transfer.convert_stats(c6)
    expect("a dead character comes back at full hp", (c6[1].hp, c6[1].hp_max > 0), (c6[1].hp_max, True))
    t = CLASS_TYPES[c6[2].cls][0]
    expect("experience capped per class type", c6[2].experience[0], T.TRANSFER_EXP[t])
    expect("NPCs: Kirath and Keirgar as faces 46 and 52 (Review Focus 2)",
           [(c.name, c.portrait) for c in c6[4:6]], [("Kirath", 46), ("Keirgar", 52)])
    expect("our extras: pool face 47 and the 'b' kept", (c6[0].portrait, c6[0].portrait_alt), (47, "b"))

    items = load_items(DATA2)

    def mk(type_, value, flags=0, icon=None):
        old.append(Item(0, 0, flags, icon if icon is not None else 7, type_, 0, -2, 0, 0, 0xFF, value))
        return len(old) - 1

    scroll = transfer.convert_item(items, old, mk(34, 6))
    expect("a mage scroll of value 6 becomes TRANSFER_CONVERT[6] (5)",
           (items.items[scroll].type, items.items[scroll].value) if scroll else None, (34, T.TRANSFER_CONVERT[6]))
    expect("one whose spell EOB2 lacks (value 5: TRANSFER_CONVERT 0) is dropped",
           transfer.convert_item(items, old, mk(34, 5)), 0)
    cs = transfer.convert_item(items, old, mk(35, 1))
    expect("a cleric scroll: value + 25 through the table", items.items[cs].value if cs else None,
           T.TRANSFER_CONVERT[26] or None)
    dropped = [ty for ty in range(len(T.TRANSFER_ITEMS)) if not T.TRANSFER_ITEMS[ty]]
    expect("a type the table drops", transfer.convert_item(items, old, mk(dropped[0], 0)), 0)
    expect("the wand of value 5 is dropped", transfer.convert_item(items, old, mk(48, 5, flags=4)), 0)
    w = transfer.convert_item(items, old, mk(48, 2, flags=4))
    expect("another wand: three more charges", (items.items[w].flags & 0x3F, bool(items.items[w].flags & 0x40)) if w
           else None, (7, True))
    t39 = transfer.convert_item(items, old, mk(39, 3, icon=41))
    expect("type 39: value - 1", items.items[t39].value if t39 else None, 2)
    names_ok = []
    for c in chars[:4]:
        for it in c.inventory:
            if it:
                new = transfer.convert_item(items, old, it)
                if new:
                    n = items.items[new]
                    names_ok.append(any(i not in (0, new) and items.items[i].type == n.type
                                        and items.items[i].name_unid == n.name_unid
                                        and items.items[i].name_id == n.name_id for i in range(1, len(items.items))))
    expect("each kept item is named as an EOB2 item of its type", all(names_ok) and len(names_ok) > 10, True)

    # the party made: four chosen, their packs, the quiver, Khelben's coin
    items = load_items(DATA2)
    chars, old = transfer.read_party(orig, None)
    transfer.convert_stats(chars)
    def ring_len(get, head):
        n, cur = 0, head
        while cur:
            n += 1
            cur = get(cur).prev
            if cur == head:
                break
        return n
    quivers = [ring_len(lambda i: old[i], c.inventory[SLOT_QUIVER]) for c in chars[:4]]
    p = transfer.make_party(items, chars, old, 0b001111)
    expect("selection 0b001111: places 0-3 in order, 4 and 5 empty",
           ([c.name for c in p[:4]], [c.present for c in p[4:]]), (["OPAL", "ARIA", "LEANDRA", "RYNN"], [False, False]))
    coin = [(ci, s) for ci, c in enumerate(p[:4]) for s in range(2, 16)
            if c.inventory[s] and items.items[c.inventory[s]].type == items.items[93].type
            and items.items[c.inventory[s]].value == items.items[93].value]
    expect("Khelben's coin in a pack", len(coin) >= 1, True)
    expect("the quivers keep their arrows (a dropped kind aside)",
           [ring_len(lambda i: items.items[i], c.inventory[SLOT_QUIVER]) for c in p[:4]], quivers)

    c6, old6 = transfer.read_party(six, six_extras)
    transfer.convert_stats(c6)
    items = load_items(DATA2)
    p = transfer.make_party(items, c6, old6, 0b110101)
    expect("selection 0b110101: 0, 2, 4 and 5 move up", [c.name for c in p[:4]],
           [c6[0].name, c6[2].name, "Kirath", "Keirgar"])

    # a full pack: the coin replaces character 0's slot 2 (Review Focus 3)
    items = load_items(DATA2)
    chars, old = transfer.read_party(orig, None)
    transfer.convert_stats(chars)
    filler = next(i for i in range(1, len(old)) if old[i].type == 31)
    for c in chars[:4]:
        for s in range(2, 16):
            c.inventory[s] = filler
    p = transfer.make_party(items, chars, old, 0b001111)
    s2 = items.items[p[0].inventory[2]]
    expect("full packs: the coin replaces character 0's slot 2", (s2.type, s2.value),
           (items.items[93].type, items.items[93].value))
finally:
    games.select("eob1")


# --- Task 4: the screen, EOB2's main menu, the start
import json
import shutil
import tempfile
from camp import Event
import hud as H
import menus

games.select("eob2")
try:
    T = games.T
    hud2 = H.load_hud_graphics(DATA2)
    tmp = Path(tempfile.mkdtemp())
    (tmp / "EOBDATA.SAV").write_bytes(orig)
    (tmp / "SLOT1.SAV").write_bytes(six)
    (tmp / "slots.json").write_text(json.dumps({"0": {"name": "Hall", "extras": six_extras}}))
    srcs = transfer.sources(tmp, None)
    expect("sources: the finished game, then the named slot", [label for label, _ in srcs],
           ["EOB I: finished game", "Hall"])
    expect("... each loads (bytes, extras)", [(len(d), bool(e)) for d, e in (load() for _, load in srcs)],
           [(len(orig), False), (len(six), True)])

    def run(dialog, events):
        for ev in events:
            if dialog.done:
                break
            dialog.send(ev)
            for _ in range(4):
                dialog.tick(55)
        return dialog

    def click_rect(r):
        x, y = r[0] + 2, r[1] + 2
        return [Event("move", x, y), Event("click", x, y)]

    d = transfer.TransferDialog(hud2, sources=[])
    expect("no EOB I saves: the message", d.view.message, transfer.S_NO_SAVES)
    run(d, click_rect(d.view.ok_rect))
    expect("... OK: nothing (Review Focus 4)", (d.done, d.result), (True, None))

    d = transfer.TransferDialog(hud2, sources=srcs)
    expect("the source list", d.view.lines, ["EOB I: finished game", "Hall", "CANCEL"])
    buf = bytearray(64000)
    d.view.draw(buf, hud2)
    from PIL import Image
    os.makedirs(OUT + "/e7", exist_ok=True)

    def png(name):
        img = Image.frombytes("P", (320, 200), bytes(buf))
        img.putpalette([v for rgb in hud2.palette for v in rgb] if getattr(hud2, "palette", None) else
                       [v for rgb in __import__("assets").load_image(DATA2, "PLAYFLD.CPS", "PALETTE.COL").palette
                        for v in rgb])
        img.convert("RGB").resize((960, 600), Image.NEAREST).save(OUT + f"/e7/{name}.png")

    png("transfer_sources")
    run(d, click_rect(d.view.line_rects[1]))           # "Hall": the six
    expect("the choose-four screen", d.view.mode, "choose")
    buf = bytearray(64000)
    d.view.draw(buf, hud2)
    png("transfer_choose")
    F = T.TRANSFER_FRAMES
    run(d, click_rect(F[0]) + click_rect(F[2]) + click_rect(F[4]) + click_rect(F[7]))
    expect("three picked, OK: 'You must transfer four'", d.view.message, T.TRANSFER_STRINGS[0])
    run(d, click_rect(d.view.ok_rect))
    run(d, click_rect(F[5]) + click_rect(F[1]) + click_rect(F[7]))
    expect("five picked, OK: 'You may only transfer four'", d.view.message, T.TRANSFER_STRINGS[1])
    run(d, click_rect(d.view.ok_rect))
    run(d, click_rect(F[1]) + click_rect(F[7]))
    expect("four: 'Items ... will be deleted'", d.view.message, T.TRANSFER_STRINGS[2])
    run(d, click_rect(d.view.ok_rect))
    expect("... the result: the save's six, its items, the four chosen",
           (d.done, d.result[2] if d.result else None), (True, 0b110101))

    # keys (Review Focus 5)
    d = transfer.TransferDialog(hud2, sources=srcs[:1])
    run(d, [Event("key", key="enter")])                # the only source
    seen = []
    for k in ("right", "down", "down", "down", "down", "left", "up"):
        run(d, [Event("key", key=k)])
        seen.append(d.view.highlight)
    expect("arrows: column toggle, two rows a step, wrapping over the 8 places", seen, [1, 3, 5, 7, 1, 0, 6])
    run(d, [Event("key", key="esc")])
    expect("Esc: CANCEL", (d.done, d.result), (True, None))
    d = transfer.TransferDialog(hud2, sources=srcs[:1])
    run(d, [Event("key", key="enter"), Event("key", key=" ")])
    expect("Space picks the highlighted", d.view.selection, 0b1)

    # EOB2's main menu
    view = menus.MainMenuView(bytearray(64000))
    expect("EOB2's main menu", view.items, list(T.MAIN_MENU))
    dlg = menus.Dialog(menus._main_menu(view))
    for k in ("down", "down", "enter"):
        dlg.send(Event("key", key=k))
    for _ in range(20):
        dlg.tick(55)
    expect("... its third line: transfer", dlg.result, ("transfer", None))
    bg, pal = menus.main_menu_background(DATA2)
    img = Image.frombytes("P", (320, 200), bytes(bg))
    img.putpalette([v for rgb in pal for v in rgb])
    img.convert("RGB").resize((960, 600), Image.NEAREST).save(OUT + "/e7/eob2_main_menu.png")

    # the start
    import game as G
    chars, old = transfer.read_party(orig, None)
    transfer.convert_stats(chars)
    g = G.new_game_from(DATA2, make_party=lambda items: transfer.make_party(items, chars, old, 0b1111))
    coin_t = (g.items.items[93].type, g.items.items[93].value)
    expect("the transferred party starts at EOB2's start, with the coin",
           (g.level_number, g.player.y * 32 + g.player.x, g.player.facing, [c.name for c in g.party[:4]],
            any((g.items.items[i].type, g.items.items[i].value) == coin_t for c in g.party[:4] for i in c.inventory if i)),
           (4, 171, 2, ["OPAL", "ARIA", "LEANDRA", "RYNN"], True))
    shutil.rmtree(tmp, ignore_errors=True)
finally:
    games.select("eob1")

view = menus.MainMenuView(bytearray(64000))
expect("EOB1's main menu unchanged", view.items, ["LOAD GAME IN PROGRESS", "START A NEW PARTY", "EXIT TO DOS"])

print("FAILS:", fails)
sys.exit(1 if fails else 0)
