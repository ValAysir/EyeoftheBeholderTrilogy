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

"""(EOB3 step E3-6, task 4) The title menu's two party options in our window (SDL's dummy
driver): "Gather a New Party" (the chgen relaunch -> our creation's party -> the new-party
boot: the party in the graveyard, the world's items there too), cancelling it again and
again, "Summon the Heroes of Darkmoon" (an EOB2 save -> its first four), cancelled, and no
EOB2 folder. Our creation's window itself is stood in for; its party file isn't.
Needs EOB3_DATA (with SAVEGAME) and EOB2_DATA."""
from _env import SRC, DATA3, DATA2, OUT  # (paths: see _env.py)
import os
import random
import shutil
import sys
import types
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if ok or len(repr(got)) < 300 else repr(got)[:300],
          "" if ok else f"(wanted {want!r})"[:400])


if not DATA3 or not (Path(DATA3) / "SAVEGAME").is_dir() or not DATA2:
    print("skip: EOB3_DATA (with SAVEGAME) and EOB2_DATA needed")
    sys.exit(0)

import games
import chargen
import eob3_faces
import eob3_party
import hud as H
from aesop import host
from aesop.res import ResFile
from _aesop_png import save_indexed

NEW_PARTY = (160, 126)        # window 4
SUMMON = (160, 134)           # window 5
ABANDON = (160, 142)          # window 6
YES_TRANSFER = (160, 161)     # the scripts' own "Yes, transfer the party" (after the picker)

# four characters as our creation makes them
eob3_faces._no_search = True
games.select("eob2")
gen = chargen.CharGen(DATA2, H.load_hud_graphics(DATA2), random.Random(7), start_level=11,
                      experience=eob3_party.eob3_experience)
for i, (name, rs, cls) in enumerate([("BRUNO", 0, 0), ("ELLA", 2, 6), ("MAX", 0, 3), ("RIA", 1, 4)]):
    c = gen.chars[i]
    c.name, c.race_sex, c.cls, c.portrait = name, rs, cls, (0, 60, 7, 33)[i]
    gen.generate_stats(i)
four = [gen.chars[i] for i in range(4)]
party_bytes = eob3_party.party_file(four, eob3_party.new_party_items(four, DATA2, random.Random(8)), "NEW PARTY")
eob2_bytes = (Path(DATA2) / "EOBDATA0.SAV").read_bytes()
games.select("eob1")

res = ResFile(Path(DATA3) / "EYE.RES")
calls = []


def pcs(h):
    o = h.runtime.objects
    out = []
    for i in range(32, 36):
        s = bytes(o.statics(i)) if o.lookup(i) >= 0 else b""
        out.append(next((n for n in ("BRUNO", "ELLA", "MAX", "RIA", "PERICLES", '"STUMPY"', "WOLFSPIRIT", "LAURANN")
                         if n.encode() in s), None))
    return out


def world_items(h):
    o = h.runtime.objects
    return sum(1 for i in range(100, 1000) if o.lookup(i) >= 0 and o.is_a(o.class_of(i), "items"))


def run(tag, script, created=None, summon=None):
    base = Path(OUT) / "partyplay" / tag
    shutil.rmtree(base, ignore_errors=True)
    host.Host.create_party = lambda self: (calls.append("create"), created)[1]
    host.Host.pick_eob2_save = lambda self: (calls.append("summon"), summon)[1]
    return host.run(DATA3, input_script=script, window=(640, 400), save_base=base)


real_create, real_pick = host.Host.create_party, host.Host.pick_eob2_save
try:
    calls.clear()
    code, h = run("new", [(20, ("click", *NEW_PARTY)), (260, ("close",))], created=party_bytes)
    expect("relaunched for chgen once, creation asked", (h.relaunches, calls), (["chgen"], ["create"]))
    expect("the made party in the game", pcs(h), ["BRUNO", "ELLA", "MAX", "RIA"])
    k = h.runtime.objects.statics(0)
    expect("the kernel: the new game's start (the graveyard, level 3)", k[246], 3)
    expect("the world's floor items there too (Review Focus 1)", world_items(h) > 400, True)
    expect("frames shown in the dungeon", h.frames > 150, True)
    expect("nothing unknown", sorted(u for u in h.runtime.unknown if "transfer" in u or "initial" in u
                                     or "restore_range" in u), [])
    save_indexed(Path(OUT) / "eob3_new_party.png", h.last_frame, h.last_palette)

    calls.clear()                     # Review Focus 2: Esc in creation 25 times in a row
    trips = [(15 + 12 * i, ("click", *NEW_PARTY)) for i in range(25)]
    code, h = run("cancel", trips + [(15 + 12 * 25 + 15, ("click", *ABANDON))], created=None)
    expect("cancelled 25 times: still running, then abandoned", (code, h.relaunches.count("chgen"), len(calls)),
           (0, 25, 25))

    calls.clear()
    code, h = run("summon", [(20, ("click", *SUMMON)), (80, ("click", *YES_TRANSFER)), (320, ("close",))],
                  summon=eob2_bytes)
    expect("Summon: the save's first four", pcs(h), ["PERICLES", '"STUMPY"', "WOLFSPIRIT", "LAURANN"])
    expect("... no relaunch, the picker asked once", (h.relaunches, calls), ([], ["summon"]))
    expect("... in the dungeon", h.frames > 150, True)

    calls.clear()
    code, h = run("summon-cancel", [(20, ("click", *SUMMON)), (140, ("click", *ABANDON)), (200, ("close",))])
    expect("Summon cancelled: the picker asked, the game carries on", (code, calls[:1]), (0, ["summon"]))
finally:
    host.Host.create_party, host.Host.pick_eob2_save = real_create, real_pick

# --- the creation itself, its window stood in for
hh = host.Host(window=(640, 400))
hh.runtime = types.SimpleNamespace(res=res)
hh.load_timbres(Path(DATA3))
hh.eye_res = Path(DATA3) / "EYE.RES"
seen = {}
real_run = chargen.run


def fake_run(screen, clock, data_dir, hud, scale=3, song=True, start_level=None, experience=None):
    seen.update(song=song, start_level=start_level, cue=hh.music_cue, faces=len(hud.portraits),
                eob2=games.current().id, folder=data_dir)
    return seen.get("made")


chargen.run = fake_run
try:
    hh.eob2_folder = lambda: DATA2
    seen["made"] = four
    made = hh.create_party()
    expect("creation: four made -> the party file", len(made or b""), 46891)
    expect("... EOB2's screens, level 11, our theme playing (CHGEA)",
           (seen["eob2"], seen["start_level"], seen["song"], seen["cue"], seen["faces"]), ("eob2", 11, False, -1, 69))
    expect("... the theme stopped after", hh.music_cue, None)
    seen["made"] = None
    expect("Esc: None", hh.create_party(), None)
    seen["made"] = False
    try:
        hh.create_party()
        expect("window closed: Quit", "no Quit", "Quit")
    except Exception as exc:
        expect("window closed: Quit", type(exc).__name__, "Quit")
    hh.eob2_folder = lambda: None
    expect("no EOB2 folder: None for both", (hh.create_party(), hh.pick_eob2_save()), (None, None))
    hh.created_party = b"made"
    expect("transfer_file: CREATE.SAV is the made party", hh.transfer_file("CREATE.SAV"), b"made")
finally:
    chargen.run = real_run
    hh.close()
    eob3_faces.EYE_RES = None
    games.select("eob1")

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
