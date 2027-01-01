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

"""EOB3's character creation, and choosing who comes from EOB2, in the redrawn pictures, the extra portraits
(portrait38b) too; a character keeps the one chosen in the game (aesop.faces3): two with the same number each their own,
saved and read back; the original graphics as they were. Needs EOB2_DATA and EOB3_DATA; pictures of its own making."""
from _env import DATA2, DATA3, OUT  # (paths: see _env.py)
import os
import random
import shutil
import sys
from pathlib import Path
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


if not DATA2 or not DATA3 or not (Path(DATA3) / "SAVEGAME").is_dir():
    print("skip: EOB2_DATA and EOB3_DATA (with SAVEGAME) needed")
    sys.exit(0)

import pygame
import chargen
import eob3_faces
import eob3_party
import games
import hud as H
import paths
import renderer as R
import transfer
from aesop import faces3, host, party3, savefiles
from camp import Event

# --- pictures: one colour each, so each is known on the screen
ROOT = Path(OUT) / "eob3_chargen_hires"
shutil.rmtree(ROOT, ignore_errors=True)
COLOURS = {"common/portraits/characters/portrait38": (200, 0, 0), "common/portraits/characters/portrait38b": (0, 200, 0),
           "common/portraits/characters/portrait12": (0, 0, 200), "common/portraits/characters/portrait00": (200, 200, 0),
           "common/portraits/characters/portrait00c": (0, 200, 200),
           "eob2/ui/sheets/CHARGEN_CPS": (90, 0, 90), "eob3/screens/CHARGEN_CPS": (200, 0, 200)}
for name, colour in COLOURS.items():
    f = ROOT / (name + ".png")
    f.parent.mkdir(parents=True, exist_ok=True)
    s = pygame.Surface((192, 192) if "portraits" in name else (960, 600))
    s.fill(colour)
    pygame.image.save(s, str(f))
paths.hires_dirs = lambda chosen=None, game_id="eob1": [ROOT / game_id, ROOT / "common"]
SEEN, HOOKS, BUSY = {}, {}, [False]
_tick = host.Host._pad_tick


def tick(self, ms):
    _tick(self, ms)
    if BUSY[0]:
        return
    for at in sorted(k for k in HOOKS if k <= self.frames):
        BUSY[0] = True
        HOOKS.pop(at)(self)
        BUSY[0] = False


host.Host._pad_tick = tick
host.Host.eob2_folder = lambda self: DATA2


def creation(h):
    """To the face picker, 00c and 38b in it; then the four-of-six screen."""
    hud = h._eob2_side(DATA2)
    before = R.GRAPHICS, R.EnhancedRenderer.HIRES_DIRS, h.canvas.get_size()
    with h._eob2_screens():
        pr = R.ScreenPresenter(h.canvas, h.scale)
        k = pr.scale
        g = chargen.CharGen(DATA2, hud, random.Random(3), record=pr.enhanced, start_level=11,
                            experience=eob3_party.eob3_experience)

        def at(x, y):
            pr.show(g.screen, g.palette, g.ops())
            return tuple(pr.screen.get_at((x * k + k // 2, y * k + k // 2)))[:3]
        SEEN["backdrop"] = at(4, 190)
        SEEN["offered"] = [f for f in g.face_list() if f[0] in (0, 38)]
        g._gen = g.face_select_menu()                   # (straight to the picker)
        next(g._gen)
        SEEN["row"] = [at(176 + 32 * i + 16, 66 + 16) for i in range(4)][:2]
        pygame.image.save(pr.screen, str(Path(OUT) / "eob3_chargen.png"))
        g.close()
        pr.close()
        SEEN["size"] = h.canvas.get_size()
        chars = party()
        six = chars + [type(chars[0])(id=4), type(chars[0])(id=5)]
        for a in (4, 5):
            six[a].__dict__.update({n: v for n, v in six[0].__dict__.items() if n != "id"})
            six[a].portrait, six[a].portrait_alt = 12, ""
        pr = R.ScreenPresenter(h.canvas, h.scale)
        view, buf = transfer.TransferView(), bytearray(64000)
        d = transfer.Dialog(transfer._pick_four(view, six))
        from menus import main_menu_background
        ops = transfer.draw_frame(d.view, buf, hud, pr.enhanced)
        pr.show(buf, main_menu_background(DATA2)[1], ops)
        got = []
        for x1, y1, x2, y2 in games.T.TRANSFER_FRAMES[:6]:
            got.append(tuple(pr.screen.get_at(((x1 + 16) * k, (y1 + 16) * k)))[:3])
        SEEN["six"] = got
        pygame.image.save(pr.screen, str(Path(OUT) / "eob3_choose_four.png"))
        pr.close()
    SEEN["put back"] = (R.GRAPHICS, R.EnhancedRenderer.HIRES_DIRS, h.canvas.get_size()) == before and not H.PORTRAIT_VARIANTS


def party():
    """Four of EOB2's: 38 with its other face, 38 itself, 12, 38b again - which no one's graphics but ours know."""
    was = games.current().id
    games.select("eob2")
    gen = chargen.CharGen(DATA2, H.load_hud_graphics(DATA2), random.Random(7), start_level=11,
                          experience=eob3_party.eob3_experience)
    for i, (name, face, alt) in enumerate((("BRUNO", 38, "b"), ("ELLA", 38, ""), ("MAX", 12, ""), ("RIA", 38, "b"))):
        c = gen.chars[i]
        c.name, c.race_sex, c.cls, c.portrait, c.portrait_alt = name, 0, 0, face, alt
        gen.generate_stats(i)
        c.flags = 1
    four = [gen.chars[i] for i in range(4)]
    games.select(was)
    return four


def summon(self):
    games.select("eob2")
    four = party()
    items = eob3_party.new_party_items(four, DATA2, random.Random(8))
    got = eob3_party.SavedParty(eob3_party.party_file(four, items, "FOUR"))
    got.extras = {"portrait_alt": [c.portrait_alt for c in four]}
    out = self.summon_from(got, None, None)
    games.select("eob1")
    return out


host.Host.pick_eob2_save = summon


def shown(name):
    def go(h):
        h.runtime.screen.dirty = True
        h.present()
        got = {}
        for sid, st in h.runtime.screen.stamps.items():
            n = h.runtime.res.name(st[0]) or ""
            if n.startswith("Portrait"):
                got[(st[3], st[2])] = (n, st[1])
        SEEN[name] = [got[k] for k in sorted(got)]
        seen = {tuple(h.canvas.get_at((x, y)))[:3] for x in range(0, h.canvas.get_width(), 8)
                for y in range(0, h.canvas.get_height(), 8)}
        SEEN[name + " colours"] = [any(max(abs(a - b) for a, b in zip(c, s)) < 12 for s in seen)
                                   for c in ((200, 0, 0), (0, 200, 0), (0, 0, 200))]
        pygame.image.save(h.canvas, str(Path(OUT) / f"eob3_faces_{name}.png"))
    return go


def saved(h):
    savefiles.save_returning(h.save_dir, 3, {"freed": [], "faces": h.face_alts})
    was, h.face_alts = h.face_alts, {}
    before = h.gambit_state, h.walked, h.thrown.marks, h.freed3
    h._restored(3)
    SEEN["saved"] = h.face_alts == was and len(was) == 2
    h.gambit_state, h.walked, h.thrown.marks, h.freed3 = before
    pc = party3.party(h.runtime)[0]
    SEEN["letter"] = faces3.letter(h, pc.obj)
    ob = h.runtime.objects
    c = ob.cls("PC")
    at = c.base + c.public["W:portrait"]
    ob.statics(pc.obj)[at] = 12
    SEEN["another in the object"] = faces3.letter(h, pc.obj)
    ob.statics(pc.obj)[at] = 38


def run(name, hooks, graphics, layout="wide", script=()):
    HOOKS.clear()
    HOOKS.update(hooks)
    base = Path(OUT) / f"eob3_chargen_{name}"
    shutil.rmtree(base, ignore_errors=True)
    host.run(DATA3, input_script=list(script) + [(max(hooks) + 20, ("close",))], window=(1280, 800), save_base=base,
             layout=layout, graphics=graphics, start="title" if script else "quick")


C = COLOURS
P = "common/portraits/characters/portrait"
for layout in ("wide", "original"):
    SEEN.clear()
    run("made", {110: creation}, "enhanced_smooth", layout)
    expect(f"{layout}: the backdrop from hires/eob3/screens", SEEN["backdrop"], C["eob3/screens/CHARGEN_CPS"])
    expect("... the extra portraits on offer", SEEN["offered"], [(0, ""), (0, "c"), (38, ""), (38, "b")])
    expect("... the faces redrawn, the extra one beside its own", SEEN["row"], [C[P + "00"], C[P + "00c"]])
    expect("... the four to choose", SEEN["six"], [C[P + n] for n in ("38b", "38", "12", "38b", "12", "12")])
    expect("... all put back after", SEEN["put back"], True)
CLICKS = [(20, ("click", 160, 134)), (80, ("click", 160, 161))]
SEEN.clear()
run("play", {395: shown("play"), 405: saved}, "enhanced_smooth", script=CLICKS)
expect("in the game: each their own face", SEEN["play"],
       [("Portrait 38", "b"), ("Portrait 38", 0), ("Portrait 12", 0), ("Portrait 38", "b")])
expect("... seen", SEEN["play colours"], [True] * 3)
expect("... saved and read back", (SEEN["saved"], SEEN["letter"]), (True, "b"))
expect("... not another character's, come to the same place", SEEN["another in the object"], "")
SEEN.clear()
run("plain", {110: creation}, "original")
expect("original graphics: EOB2's own screen, no extras", (SEEN["backdrop"] in C.values(), SEEN["offered"]), (False, [(0, ""), (38, "")]))
print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
