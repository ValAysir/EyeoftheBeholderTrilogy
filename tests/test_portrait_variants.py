"""(our addition) Extra portraits: portraits/characters/portrait38b (any
letter after the original's number) in the hi-res folder is another face
to choose in character creation. The character keeps portrait 38 - the
original game, and our original graphics, show that - and the letter "b",
kept in the save's extras."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import pathlib
import random
import shutil
import sys
sys.path.insert(0, SRC)
from PIL import Image
import chargen as CG
import drawlist
import hud as H
import eob3_faces
eob3_faces._no_search = True        # (E3-6: this test is about the games without an EOB3 folder)
import saveload
from camp import Event
from game import Game, Player
from assets import load_level
from hires import Pack

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


# --- finding them in the hi-res folder ----------------------------------------------------
folder = pathlib.Path(OUT) / "portrait_pack"
shutil.rmtree(folder, ignore_errors=True)
(folder / "portraits" / "characters").mkdir(parents=True)
for name in ("portrait38.png", "portrait38B.webp", "portrait38c.png", "portrait05b.png", "portrait99b.png",
             "portrait12_old.png"):
    Image.new("RGB", (192, 192), (200, 50, 50)).save(folder / "portraits" / "characters" / name.replace(".webp", ".png"))
pack = Pack([folder])
expect("found: 38b, 38c and 05b (not 99, not portrait12_old)", H.find_portrait_variants(pack.files),
       {5: ["b"], 38: ["b", "c"]})

hud = H.load_hud_graphics(DATA)
H.PORTRAIT_VARIANTS = {5: ["b"], 38: ["b", "c"]}

# --- the picture --------------------------------------------------------------------------
base = H.face_shape(hud, 38)
alt = H.face_shape(hud, 38, "b")
expect("an extra portrait: its own name", alt.key, "portraits/characters/portrait38b")
expect("... the original's hi-res picture as the fallback", alt.alt_keys[0], "portraits/characters/portrait38")
expect("... the original's pixels (what the original graphics show)", alt.pixels, base.pixels)
expect("... made once", H.face_shape(hud, 38, "b") is alt, True)
expect("no letter: the original's", H.face_shape(hud, 38) is hud.portraits[38], True)
expect("an NPC's", H.face_shape(hud, -1) is hud.npc_portraits[0], True)

# --- character creation -------------------------------------------------------------------
g = CG.CharGen(DATA, hud, random.Random(5))
faces = g.face_list()
expect("the faces: 0-43 on offer (no EOB3 folder here; E3-6) and the 3 extras", len(faces), 47)
expect("... each extra after its original", faces[5:7] + faces[39:42], [(5, ""), (5, "b"), (38, ""), (38, "b"), (38, "c")])
i38 = faces.index((38, ""))
expect("next free for a woman from 38: 38b", faces[g.next_free_face(i38 + 1, 1, 1)], (38, "b"))
expect("(E3-6) no sex filter: a man's next face after 28 is 29",
       faces[g.next_free_face(faces.index((28, "")) + 1, 0, 1)], (29, ""))
g.chars[1].name, g.chars[1].portrait, g.chars[1].portrait_alt = "Kira", 38, "b"
expect("someone has 38b: the next is 38c", faces[g.next_free_face(i38 + 1, 1, 1)], (38, "c"))
expect("... but 38 itself is still free", faces[g.next_free_face(i38, 1, 1)], (38, ""))
expect("backwards from 38c: 38", faces[g.next_free_face(faces.index((38, "c")) - 1, 1, -1)], (38, ""))
g.chars[1].name = ""


def tick(n=1, dt=33):
    for _ in range(n):
        g.tick(dt)


def key(k):
    g.send(Event("key", key=k))
    tick(5)


def click(x, y):
    g.send(Event("move", x, y))
    g.send(Event("click", x, y))
    tick(10)


tick(10)
key("enter"); tick(10)
key("down"); key("enter"); tick(5)              # human female
key("enter"); tick(5)                            # fighter
key("down"); key("enter"); tick(10)              # neutral good
steps = faces.index((36, ""))                    # (E3-6: everyone starts at the first face)
for _ in range(steps):
    key("right")                                  # ... 36: on offer 36 37 38 38b
offered = []
s = g.next_free_face(0, 1, 1)
for _ in range(steps):
    s = g.next_free_face(s + 1, 1, 1)
for _ in range(4):
    offered.append(faces[s])
    s = g.next_free_face(s + 1, 1, 1)
print("   on offer:", offered)
box = offered.index((38, "b")) if (38, "b") in offered else None
expect("38b on offer after the steps right", box is not None, True)
click(176 + 32 * box + 5, 70); tick(5)
c = g.chars[0]
expect("chosen: portrait 38, letter b", (c.portrait, c.portrait_alt), (38, "b"))

# --- drawing and saving -------------------------------------------------------------------
G = Game(load_level(DATA, 1), Player(10, 15, 0), data_dir=DATA)
G.party[0].portrait, G.party[0].portrait_alt = 38, "c"
buf = bytearray(320 * 200)
hist = drawlist.attach(buf)
H._face(buf, hud, G.party[0], 10, 10)
keys = [o[1] for o in hist.ops if o[0] == "image" and any("portrait" in k for k in o[1])]
expect("drawn under its own name, the original's after it", keys[:1],
       [("portraits/characters/portrait38c", "portraits/characters/portrait38")])
expect("the original's pixels in the frame", bytes(buf[10 * 320 + 10:10 * 320 + 42]),
       hud.portraits[38].pixels[:32])

saveload.SAVE_DIR = pathlib.Path(OUT) / "saves_portraits"
shutil.rmtree(saveload.SAVE_DIR, ignore_errors=True)
saveload.save_slot(G, 0, "faces")
back = saveload.load_slot(DATA, 0)
expect("saved and loaded: 38c", (back.party[0].portrait, back.party[0].portrait_alt), (38, "c"))
expect("the original's record holds 38", saveload._char_record(G.party[0])[saveload._char_record(G.party[0]).index(bytes([38]))], 38)

H.PORTRAIT_VARIANTS = {}
expect("no extras (original graphics): 0-43 on offer (no EOB3 folder)", len(CG.CharGen.face_list()), 44)

print("FAILS:", fails)
sys.exit(1 if fails else 0)
