"""(EOB3 step 109) EOB1/2's automap for EOB3 (aesop.automap3): EOB3's own map and things read,
the squares walked kept (and saved beside the slot), drawn in the wide map box and the original
layout's map panel."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
import os
import shutil
import sys
from pathlib import Path
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL") + " " + label, got if len(repr(got)) < 160 else repr(got)[:160],
          "" if ok else f"(wanted {want!r})"[:200])


from _env import DATA3
import pygame
pygame.init()
import renderer as R
from aesop import automap3 as A

# --- Walked
w = A.Walked()
expect("a square walked: new, then not", (w.mark(5, 3, 4), w.mark(5, 3, 4)), (True, False))
expect("... known on its level only", (w.has(5, 4 * 32 + 3), w.has(6, 4 * 32 + 3), w.has(5, 0)), (True, False, False))
expect("... off the map: not kept", w.mark(5, 40, 1), False)
w2 = A.Walked.from_json(w.to_json())
expect("... saved and read back", (w2.has(5, 4 * 32 + 3), w2.has(5, 0), list(w2.levels)), (True, False, [5]))
expect("... a bad file: nothing walked", A.Walked.from_json("not json").levels, {})

# --- the drawing, on a made-up level: a corridor north-south, a door in it, an item
m = bytearray([0] * 1024)
for y in range(2, 10):
    m[y * 32 + 5] = A.OPEN
marks = {5 * 32 + 5: A.DOOR, 3 * 32 + 5: A.ITEM}
pose = (1, 5, 6, 0)
cell = 10
surf = pygame.Surface((210, 210))
rect = (0, 0, 210, 210)


def colour_at(sx, sy):
    return tuple(surf.get_at((sx, sy)))[:3]


def centre(bx, by):
    cx, cy = 105 - cell // 2, 105 - cell // 2
    return cx + (bx - pose[1]) * cell + cell // 2, cy + (by - pose[2]) * cell + cell // 2


surf.fill((0, 0, 0))
A.draw(pygame, surf, rect, bytes(m), marks, None, pose, cell)
expect("the whole level: an open square open-coloured", colour_at(*centre(5, 8)), R.MAP_OPEN)
expect("... a wall square solid", colour_at(*centre(4, 8)), R.MAP_SOLID)
expect("... an item's square light blue", colour_at(*centre(5, 3)), R.MAP_MARK_COLOURS[1])
expect("... a door: a bar across the corridor (left of the middle too)",
       (colour_at(*centre(5, 5)), colour_at(centre(5, 5)[0] - 3, centre(5, 5)[1])), (R.DOOR, R.DOOR))
expect("... the party's triangle in the middle", colour_at(*centre(5, 6)), R.PLAYER)
expect("... a wall's edge drawn on the open square beside it", colour_at(centre(5, 8)[0] - cell // 2, centre(5, 8)[1]),
       R.MAP_LINE)
walked = A.Walked()
walked.mark(1, 5, 6)
walked.mark(1, 5, 7)
surf.fill((0, 0, 0))
A.draw(pygame, surf, rect, bytes(m), marks, (walked, 1), pose, cell)
expect("walked only: a square walked shown, one not walked left empty",
       (colour_at(*centre(5, 7)), colour_at(*centre(5, 8)), colour_at(*centre(5, 3))), (R.MAP_OPEN, (0, 0, 0), (0, 0, 0)))
expect("no map yet: nothing drawn", (surf.fill((0, 0, 0)), A.draw(pygame, surf, rect, b"", {}, None, pose, cell),
                                     colour_at(105, 105))[2], (0, 0, 0))

# --- (review) a blocking thing on an open square (a statue, a tree, a "solid wall") drawn solid
surf.fill((0, 0, 0))
A.draw(pygame, surf, rect, bytes(m), {7 * 32 + 5: A.SOLID}, None, pose, cell)
expect("(review) a blocking thing's square drawn solid", colour_at(*centre(5, 7)), R.MAP_SOLID)

# --- (review) the facing letter from the hi-res FONT8 glyph sheet (EOB1/2's letter), white
import tempfile
with tempfile.TemporaryDirectory() as d:
    sheet = pygame.Surface((160, 80), pygame.SRCALPHA)
    c = ord("E")
    sheet.fill((200, 30, 30, 255), ((c % 16) * 10 + 1, (c // 16) * 10 + 1, 8, 8))
    (Path(d) / "ui" / "fonts").mkdir(parents=True)
    pygame.image.save(sheet, str(Path(d) / "ui" / "fonts" / "FONT8_glyphs_16_per_row.png"))
    import hires as HR
    pack = HR.Pack([Path(d)], reserved=set())
    pic = A.letter(pygame, pack, "E", 56)
    expect("the letter cut from the sheet, its size, white", (pic is not None and pic.get_size(),
                                                             pic is not None and tuple(pic.get_at((28, 28)))[:3]),
           ((56, 56), (255, 255, 255)))
    expect("... no sheet: None (a plain font instead)", A.letter(pygame, HR.Pack([], reserved=set()), "E", 56), None)

# --- in play (level 5, the wide layout): EOB3's map and things; walking marks squares; the map box
#     drawn; the walked squares saved beside the slot and back on restore; none for a new game
if DATA3:
    from aesop import host, party3, savefiles
    G = {}

    def at_250(self):
        rt = self.runtime
        G["pose0"] = party3.party_place(rt)
        m = A.read(rt)
        G["map"] = (len(m), m[G["pose0"][2] * 32 + G["pose0"][1]])
        G["things"] = A.things(rt, G["pose0"][0])
        carried = [i for p in party3.party(rt) for i in p.carried]
        G["carried_squares"] = [rt.objects.statics(i)[2:4] for i in carried][:3]
        self._key("page up")

    def at_260(self):
        self._key("up")

    def at_285(self):
        rt = self.runtime
        G["pose1"] = party3.party_place(rt)
        G["walked"] = sorted(b for b in range(1024) if self.walked.has(G["pose1"][0], b))
        import widescreen as W
        x, y, w, h = self.wide._dst(W.MAP_BOX)
        G["player_px"] = sum(1 for yy in range(y, y + h, 3) for xx in range(x, x + w, 3)
                             if tuple(self.canvas.get_at((xx, yy)))[:3] == R.PLAYER)
        self._saved(3)
        G["file"] = savefiles.automap_path(self.save_dir, 3).exists()
        before = G["walked"]
        self.walked = A.Walked()
        self._restored(3)
        G["restored"] = sorted(b for b in range(1024) if self.walked.has(G["pose1"][0], b)) == before
        self._restored(0)
        G["new game"] = {k: bytes(v) for k, v in self.walked.levels.items()}

    def at_288(self):                               # (review) the spell panel up: no map over it
        rt = self.runtime
        sal = next(p for p in party3.party(rt) if p.box == 2)
        ob = rt.objects
        base = ob.cls("PC").base + party3.INVENTORY
        S = ob.statics(sal.obj)
        inv = [int.from_bytes(S[base + 2 * j:base + 2 * j + 2], "little", signed=True) for j in range(party3.INVENTORY_SLOTS)]
        k = next(j for j, v in enumerate(inv) if v > 0 and party3.item_kind(rt, v) == "spellbook")
        a, hh = base + 2 * k, base + 2 * 16
        S[a:a + 2], S[hh:hh + 2] = bytes(S[hh:hh + 2]), bytes(S[a:a + 2])
        from aesop import acts3
        ob.send(sal.obj, acts3.msg(rt, "use/attack request"), [acts3.HAND_SLOT[0], 0])

    def at_300(self):
        import widescreen as W
        x, y, w, h = self.wide._dst(W.MAP_BOX)
        G["spells"] = (self.wide_state.spells, sum(1 for yy in range(y, y + h, 3) for xx in range(x, x + w, 3)
                                                 if tuple(self.canvas.get_at((xx, yy)))[:3] == R.PLAYER))
        G["L7"] = None

    HOOKS = {250: at_250, 260: at_260, 285: at_285, 288: at_288, 300: at_300}
    orig = host.Host._pad_tick

    def tick(self, ms):
        orig(self, ms)
        hook = HOOKS.pop(self.frames, None)
        if hook:
            hook(self)

    host.Host._pad_tick = tick
    b = Path(OUT) / "eob3_automap"
    shutil.rmtree(b, ignore_errors=True)
    host.run(DATA3, input_script=[(305, ("close",))], window=(1280, 800), save_base=b, layout="wide", start="quick",
             start_level=5)
    host.Host._pad_tick = orig
    p0, p1 = G["pose0"], G["pose1"]
    expect("EOB3's map read: 1024 squares, the party's open", G["map"], (1024, A.OPEN))
    kinds = set(G["things"].values())
    expect("... level 5's doors and floor items found", {A.DOOR, A.ITEM} <= kinds, True)
    expect("... carried items are off the map (255): not marked", all(tuple(sq) == (255, 255) for sq in G["carried_squares"]),
           True)
    b0, b1 = p0[2] * 32 + p0[1], p1[2] * 32 + p1[1]
    expect("the party moved a square", b0 != b1, True)
    expect("both squares walked", (b0 in G["walked"], b1 in G["walked"]), (True, True))
    expect("the wide map box: the party's triangle drawn", G["player_px"] > 3, True)
    expect("saved beside the slot (AUTOMAP_03.json)", G["file"], True)
    expect("... back on restoring the slot", G["restored"], True)
    expect("... a new game: nothing walked", G["new game"], {})
    expect("(review) the spell panel up: the map not drawn over it", G["spells"], (True, 0))

    def things_on(level):
        T = {}

        def grab(self):
            rt = self.runtime
            lv = party3.party_place(rt)[0]
            T["things"] = A.things(rt, lv)
            ob = rt.objects
            T["named"] = {}
            for i in range(len(ob.list)):
                if ob.lookup(i) < 0:
                    continue
                c = ob.class_of(i)
                if c and ob.is_a(c, "entities") and ob.statics(i)[4] == lv:
                    S = ob.statics(i)
                    T["named"].setdefault(c, set()).add(S[3] * 32 + S[2])
        HOOKS.clear()
        HOOKS[250] = grab
        host.Host._pad_tick = tick
        shutil.rmtree(b, ignore_errors=True)
        host.run(DATA3, input_script=[(255, ("close",))], window=(640, 400), save_base=b, layout="original",
                 start="quick", start_level=level, map_panel=False)
        host.Host._pad_tick = orig
        return T

    t3, t7 = things_on(3), things_on(7)
    graves = t3["named"].get("grave", set())
    trees = t3["named"].get("tree", set()) | t3["named"].get("movable trees", set())
    expect("level 3's graves: walked over, so not solid", bool(graves) and not any(
        t3["things"].get(g) == A.SOLID for g in graves - trees), True)
    expect("... its trees solid", bool(trees) and all(t3["things"].get(g) == A.SOLID for g in trees), True)
    gates = t7["named"].get("marble gate", set())
    expect("(review) level 7's marble gates: doors", bool(gates) and all(t7["things"].get(g) == A.DOOR for g in gates), True)

# --- the original layout's map panel (the launcher's Map panel: on = the whole level, auto = walked)
if DATA3:
    def panel_run(map_panel):
        P = {}

        def at_250(self):
            P["sizes"] = (self.canvas.get_size(), self.scale)
            P["logical"] = (self._logical((10, 10)), self._logical((320 * self.scale + 5, 10)))
            gw = 320 * self.scale
            w, h = self.canvas.get_size()
            P["panel_px"] = sum(1 for yy in range(0, h, 3) for xx in range(gw, w, 3)
                                if tuple(self.canvas.get_at((xx, yy)))[:3] in (R.PLAYER, R.MAP_SOLID))
            P["game_px"] = tuple(self.canvas.get_at((gw - 2, 5)))[:3]

        HOOKS.clear()
        HOOKS[250] = at_250
        host.Host._pad_tick = tick
        shutil.rmtree(b, ignore_errors=True)
        host.run(DATA3, input_script=[(255, ("close",))], window=(1280, 800), save_base=b, layout="original",
                 start="quick", start_level=5, map_panel=map_panel)
        host.Host._pad_tick = orig
        return P

    off, on, auto = panel_run(False), panel_run(True), panel_run("auto")
    (w0, h0), s0 = off["sizes"]
    (w1, h1), s1 = on["sizes"]
    expect("Map panel off: the game alone, as before", (w0, h0), (320 * s0, 200 * s0))
    expect("Map panel on: the canvas wider by EOB1/2's panel", (w1, h1), (320 * s1 + (R.PANEL_W + 24) * s1 // 3, 200 * s1))
    expect("... clicks in the game as before; in the panel: none", on["logical"], ((10 // s1, 10 // s1), None))
    expect("... the map drawn in the panel (on and auto)", (on["panel_px"] > 10, auto["panel_px"] > 0), (True, True))
    expect("... auto shows less than on (only where walked)", auto["panel_px"] < on["panel_px"], True)

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
