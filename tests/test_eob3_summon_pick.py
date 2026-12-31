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

"""(EOB3, 30 Dec play test) Summon with six in the EOB2 save: everyone shown and picked,
deselect to four, and those four (with their gambits) go to EOB3. Needs EOB2_DATA."""
from _env import DATA2, OUT  # (paths: see _env.py)
import random
import sys
from pathlib import Path

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


if not DATA2:
    print("skipped: EOB2_DATA isn't set")
    sys.exit(0)

import chargen
import eob3_faces
import eob3_party
import games
import hud as H
import transfer
from aesop.transfer import TransferFile
from camp import Event
from party import parse_save

eob3_faces._no_search = True
games.select("eob2")
hud = H.load_hud_graphics(DATA2)
gen = chargen.CharGen(DATA2, hud, random.Random(3))
names = ["ANNA", "BRAM", "CORA", "DIRK", "ELLA", "FINN"]
four = []
for i, name in enumerate(names[:4]):
    c = gen.chars[i]
    c.name, c.race_sex, c.cls = name, 0, 0
    gen.generate_stats(i)
    four.append(c)
six = four + [type(four[0])(id=4), type(four[0])(id=5)]
for i in (4, 5):
    src = gen.chars[i - 4]
    six[i].__dict__.update({k: v for k, v in src.__dict__.items() if k != "id"})
    six[i].name = names[i]
for c in six:
    c.flags = 1                             # (present)
data = eob3_party.party_file(six, None, "SIX")
expect("six in the save", eob3_party.present_count(data), 6)


def who(save):
    t = TransferFile(save)
    return [bytes(t.player_attrib(p, 2 + i, 1) for i in range(11)).split(b"\0")[0].decode() for p in range(4)]


def choose(chars, events):
    dialog = transfer.Dialog(transfer._pick_four(transfer.TransferView(), chars))
    for e in events:
        if dialog.done:
            break
        dialog.send(e)
    return dialog


def click(place):
    x1, y1, x2, y2 = games.T.TRANSFER_FRAMES[place]
    return Event("click", (x1 + x2) // 2, (y1 + y2) // 2)


OK = Event("key", key="enter")              # (the message's OK)
chars = eob3_party.summon_party(data)
d = choose(chars, [])
expect("everyone picked to begin with", d.view.selection, 0x3F)
d = choose(chars, [click(7), OK])
expect("six picked: OK refused", d.done, False)
d = choose(chars, [click(0), click(3), click(7), OK])
expect("two deselected, OK: the other four", (d.done, d.result), (True, 0x36))
expect("CANCEL", (lambda d: (d.done, d.result))(choose(chars, [click(6)])), (True, 0))

extras = {"gambits": [{"on": True, "list": [[str(i), ""]]} for i in range(6)]}
got, gambits = eob3_party.keep_only(data, 0x36, extras)
expect("EOB3's transfer takes the chosen four", who(got), ["BRAM", "CORA", "ELLA", "FINN"])
expect("their gambits, in the same order", [g["list"][0][0] for g in gambits], ["1", "2", "4", "5"])
expect("four or fewer: untouched", eob3_party.keep_only(got, 0x3F, {})[0] == got, True)

six[1].portrait, six[2].portrait = -2, 45        # Calandra (EOB2's), Beohram (EOB1's)
faces, _ = eob3_party.keep_only(eob3_party.party_file(six, None, "SIX"), 0x0F)
got = [c.portrait for c in parse_save(faces, games.T.SAVE_LAYOUT).characters[:4]]
expect("EOB2's joined character: EOB3's portrait 45; EOB1's Beohram another face", got[1:3], [45, 19])
expect("the choose-four screen draws them as EOB2 does", eob3_party.summon_party(
    eob3_party.party_file(six, None, "SIX"))[1].portrait, -2)

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
