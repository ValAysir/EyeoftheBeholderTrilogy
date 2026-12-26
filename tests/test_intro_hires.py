"""(our addition) The intro with the enhanced graphics' replacement
pictures (screens/<NAME>_CMP): while a replaced picture is on a page the
pages keep histories, so page 0 redraws with it (its ops give exactly the
picture: drawlist.verify finds nothing); a crossfade between replaced
pictures fades; without replacements nothing's recorded; the same pixels
either way."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import os
import shutil
import sys
sys.path.insert(0, SRC)
from PIL import Image
import drawlist
import hires
import sequences as S

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


root = os.path.join(OUT, "intro_hires")
shutil.rmtree(root, ignore_errors=True)
os.makedirs(os.path.join(root, "screens"))
for n in ("WESTWOOD_CMP", "AND_CMP", "ssi_cmp"):                    # (any case)
    Image.new("RGB", (64, 40), (200, 50, 50)).save(os.path.join(root, "screens", n + ".png"))
pack = hires.Pack([root])
expect("keys", S.screen_keys("AND.CMP"), ("screens/AND_CMP", "screens/AND_CPS"))

import random
plain, rec = S.SeqScreen(DATA, random.Random(1)), S.SeqScreen(DATA, random.Random(1), record=pack)
g1, g2 = S.intro(plain), S.intro(rec)
held, faded, after, same = [], 0, None, True
for n in range(120):
    w1, w2 = next(g1), next(g2)
    same &= plain.pages[0] == rec.pages[0]
    if rec.blend is not None:
        faded += 1
    if w2 >= 1000 and rec.recording:
        ops = rec.ops(0)
        held.append(([k for o in ops if o[0] == "image" for k in o[1][:1]],
                     drawlist.verify(ops, bytes(rec.pages[0]))))
    if n > 60 and after is None:
        after = rec.recording
expect("the same pixels with and without", same, True)
expect("Westwood alone, then the AND", [h[0] for h in held[:2]],
       [["screens/WESTWOOD_CMP"], ["screens/WESTWOOD_CMP", "screens/AND_CMP"]])
expect("... the ops give exactly the picture", all(h[1] == [] for h in held), True)
expect("the crossfades fade", faded > 0, True)
expect("no replacement for the title on: not recording any more", after, False)
expect("without a pack: nothing kept", (plain.recording, plain.ops(0)), (False, []))
rec.close()
expect("closed: no histories left", drawlist.history(rec.pages[0]), None)
sys.exit(1 if fails else 0)
