"""(2026-12-19, the user) EOB1's NPC encounters can show a redrawn picture of the NPC in place of the
sprite: hires/eob1/screens/<Name>.webp (Shindia's first), the whole 3D view's place, as a full-screen
picture is looked for. The original's sprite stays where no picture is made."""
from _env import SRC, DATA, OUT  # (paths: see _env.py)
import sys
from types import SimpleNamespace
sys.path.insert(0, SRC)
import drawlist
import npc

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


expect("Shindia's picture is screens/Shindia", npc.NPC_SCENE_PICTURES[4], "screens/Shindia")
expect("one name for each of the eight encounters", len(npc.NPC_SCENE_PICTURES), 8)


def view_ops(index, picture=True):
    """The ops NpcView.draw notes for the scene of encounter `index` (EOB1's)."""
    ctx = npc.Context.__new__(npc.Context)
    ctx.scene = SimpleNamespace(pages=[bytearray(range(256)) * 250])
    ctx.canvas = bytearray(320 * 200)
    ctx.scene_picture = npc.NPC_SCENE_PICTURES[index] if picture else None
    rec = drawlist.begin(bytearray(320 * 200), None)
    try:
        npc.NpcView(ctx).draw(bytearray(320 * 200), None)
    finally:
        drawlist.end()
    return rec.ops


ops = view_ops(4)
images = [o for o in ops if o[0] == "image" and o[1] == ("screens/Shindia",)]
expect("the scene notes the picture, at the view's place", [(o[3], o[4], o[2][0], o[2][1]) for o in images],
       [(0, 0, 176, 120)])
expect("... after the original's pixels (a picture not made leaves them)",
       [o[0] for o in ops].index("raw") < ops.index(images[0]), True)
expect("a scene with no picture: nothing extra", [o for o in view_ops(4, False) if o[0] == "image"], [])

# the picture itself, from the game's own hires folder (the user's Shindia.webp), covers the view
import os
from pathlib import Path
import hires
from hires_pillow import PillowBackend
picture = Path(SRC) / "hires" / "eob1" / "screens" / "Shindia.webp"
if picture.is_file():
    from PIL import Image
    comp = hires.Compositor(PillowBackend(), hires.Pack([Path(SRC) / "hires" / "eob1"]), 6)
    out = comp.compose(ops, bytes(320 * 200), [(i, i, i) for i in range(256)])
    ref = Image.open(picture).convert("RGB").resize((176 * 6, 120 * 6))
    expect("the redrawn picture covers the scene (centre, corner)",
           [out.getpixel(p) for p in ((528, 360), (10, 10))], [ref.getpixel(p) for p in ((528, 360), (10, 10))])
else:
    print("skip: no hires/eob1/screens/Shindia.webp")

# (2026-12-19, the user) the scenes with more than one picture: the dwarf king beside Armun, each of the
# six raised adventurers beside the cleric, the prince returned to the dwarves
expect("Armun alone, or with the king woken", [npc.scene_picture(1, -1), npc.scene_picture(1, 0)],
       ["screens/Armun", "screens/DwarfKing"])
expect("the cleric alone, then beside each of the six raised",
       [npc.scene_picture(2, s) for s in range(-1, 6)],
       ["screens/DwarfCleric", "screens/Anya", "screens/Beohram", "screens/Kirath", "screens/Ileria",
        "screens/Tyrra", "screens/TodUphill"])
expect("a sub-scene the original doesn't draw: the encounter's own", npc.scene_picture(2, 9), "screens/DwarfCleric")
expect("the other encounters: their own", [npc.scene_picture(i, -1) for i in (0, 3, 4, 7)],
       ["screens/Taghor", "screens/DrowPatrol", "screens/Shindia", "screens/Keirgar"])
expect("Keirgar returned to the dwarves", npc.PRINCE_RETURNED_PICTURE, "screens/KeirgarReturned")
print("ok" if not fails else f"{fails} failed")
sys.exit(1 if fails else 0)
