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


"""(trilogy build) Step 78 (1 Dec): Insal's letter reads its own text, the log lists what he
took, Khelben's coin shown to Darkmoon's clerics, encounter melodies pause the music.
Skips without EOB2_DATA."""
from _env import SRC, DATA2  # (paths: see _env.py)
import sys

sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if ok or len(repr(got)) < 300 else repr(got)[:300],
          "" if ok else f"(wanted {want!r})"[:400])


if not DATA2:
    print("skip: EOB2_DATA not set")
    sys.exit(0)

import games
games.select("eob2")
import assets
import actions
import npc
from game import Game, Player


def make(n, block, facing, sub=0):
    g = Game(assets.load_level(DATA2, n, sub), Player(block % 32, block // 32, facing), data_dir=DATA2)
    g.rng.seed(5)
    return g


def mk(g, type_, value):
    tmpl = next(i for i, it in enumerate(g.items.items) if i and it.type == type_)
    item = g.items.duplicate(tmpl)
    g.items.items[item].value = value
    return item


# 1. Insal's letter (value 26) shows TEXT.DAT's letter, not the woman at Darkmoon's door
#    (displayParchment: EOB2 adds one to the id)
g = make(4, 171, 2)
actions.read_parchment(g, 26)
expect("the letter (26) is Insal's", "insal" in (g.parchment or "").lower(), True)
expect("... and not the sister's words", "sister" in (g.parchment or "").lower(), False)

# 2. When Insal leaves, the log lists what he took
g = make(4, 171, 2)
for c in g.party[4:]:
    c.flags = 0
for c in g.party[:6]:
    c.inventory[2:16] = [0] * 14
    c.inventory[17:] = [0] * 10
ci = npc.init_npc(g, 0)
g.flags[17] |= 0x46
loot = [mk(g, 1, 2), mk(g, 31, 0), mk(g, 39, 1)]
names = [g.item_name(i) for i in loot]
for k, item in enumerate(loot):
    g.party[0].inventory[5 + k] = item
g.messages.clear()
games.current().rest_npc(g)
log = " ".join(g.messages)
expect("the log names every stolen item", [n for n in names if n not in log], [])
expect("... under a heading", log.startswith("Stolen:"), True)

# 3. Khelben's coin shown to the clerics at Darkmoon's door (level 5, TEXT.DAT 22) and the
#    priest up the first steps (level 6, 28): a button only while the coin is carried; it
#    answers as "attack" does
import scriptdialog as SD


def click(g, label):
    for name, (x, y, w, h) in g.camp.ctx.buttons:
        if name == label:
            g.camp_event("move", (x + 3, y + 3))
            g.camp_event("click", (x + 3, y + 3))
            return
    raise AssertionError(f"no button {label!r}; have {[n for n, _ in g.camp.ctx.buttons]}")


def ask(level, text_id, labels, coin=None, pick=None):
    """The buttons the choice shows, and the answer the script gets for `pick`."""
    g = make(level, 171 if level == 4 else 100, 0)
    for c in g.party[:6]:
        c.inventory[:] = [0] * len(c.inventory)
    if coin == "pack":
        g.party[1].inventory[7] = g.items.duplicate(93)
    elif coin == "hand":
        g.hand = g.items.duplicate(93)
    got = []
    g._script_dialogue("begin", (), resume=None)
    g._script_dialogue("choice", (text_id, list(labels)), resume=got.append)
    seen = None
    for _ in range(300):
        if not isinstance(g.camp, SD.ScriptDialog):
            break
        g.update(55)
        names = [b for b, _ in g.camp.ctx.buttons] if isinstance(g.camp, SD.ScriptDialog) else []
        if names in (["MORE"], ["OK"]):
            click(g, names[0])
        elif names:
            seen = names
            click(g, pick or names[-1])
    return seen, got


CLERICS = ["inquire", "attack", "leave"]
PRIEST = ["leave", "attack"]
expect("clerics, no coin: their three buttons", ask(5, 22, CLERICS)[0], CLERICS)
expect("clerics, the coin in a pack: 'show coin' too", ask(5, 22, CLERICS, "pack")[0], CLERICS + ["show coin"])
expect("... showing it answers as attack (2)", ask(5, 22, CLERICS, "pack", "show coin")[1], [2])
expect("... the other buttons unchanged", ask(5, 22, CLERICS, "pack", "leave")[1], [3])
expect("priest, the coin in hand: 'show coin'", ask(6, 28, PRIEST, "hand")[0], PRIEST + ["show coin"])
expect("... showing it answers as attack (2)", ask(6, 28, PRIEST, "hand", "show coin")[1], [2])
expect("priest, no coin: two buttons", ask(6, 28, PRIEST)[0], PRIEST)
expect("the woman at the door (level 5, 25): no coin button",
       ask(5, 25, ["inquire", "ignore her"], "pack")[0], ["inquire", "ignore her"])

# 5. The map letters (values -1, -2, -3: levels 1, 8 and 12): MAP.CPS's part over the view
#    (displayParchment's bitmap branch: drawSequenceBitmap("MAP", 0, x, y) with x 0, 20, 0 and
#    y 0, 0, 96), until a click
import hud as H
from formats import decode_image
from assets import read_game_file

mapcps = decode_image(read_game_file(DATA2, "MAP.CPS"))
hudg = H.load_hud_graphics(DATA2)
for value, (mx, my) in ((-1, (0, 0)), (-2, (160, 0)), (-3, (0, 96))):
    g = Game(assets.load_level(DATA2, 1, 0), Player(5, 5, 0), data_dir=DATA2, load_graphics=True)
    actions.read_parchment(g, value)
    expect(f"map {value}: shown as a picture, not a text letter", (g.parchment, g.camp is not None), (None, True))
    if g.camp is None:
        continue
    buf = bytearray(64000)
    g.camp.draw(buf, hudg)
    shown = [bytes(buf[(8 + r) * 320 + 8:(8 + r) * 320 + 168]) for r in range(96)]
    want = [bytes(mapcps[(my + r) * 320 + mx:(my + r) * 320 + mx + 160]) for r in range(96)]
    expect(f"... the map's part {mx, my} in the frame", shown == want, True)
    for _ in range(3):
        g.update(55)
    expect("... still there until a click", g.camp is not None, True)
    g.camp_event("click", (100, 60))
    for _ in range(3):
        g.update(55)
    expect("... a click closes it", g.camp, None)

print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
