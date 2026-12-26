"""(our addition) segavdp / segatext: the Mega Drive display of the Sega CD cutscenes."""
from _env import SRC, DATA, OUT
import os, sys, struct, glob, random
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, SRC)
import pygame
pygame.init()
import segavdp as V, segaseq as S, segatext as X

fails = 0
def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if len(repr(got)) < 160 else repr(got)[:160], "" if ok else f"(wanted {want!r})")

def word(r, g, b):          # a palette word: R bits 1-3, G 5-7, B 9-11
    return (b << 9) | (g << 5) | (r << 1)

words = [0] * 960
for p in range(60):
    for i in range(16):
        words[p * 16 + i] = word(i & 7, (i >> 1) & 7, p & 7)

def pix(v, x, y):
    return v._canvas.get_buffer().raw[y * 320 + x]

def tile_bytes(rows):                  # rows: 8 lists of 8 colours
    out = bytearray()
    for r in rows:
        for i in range(0, 8, 2):
            out.append(r[i] << 4 | r[i + 1])
    return bytes(out)

def fresh():
    v = V.VDP(words)
    for f in v.faders: f.cur = f.dest = 0
    return v

# a tile and a name table cell
v = fresh()
t1 = tile_bytes([[0, 1, 2, 3, 4, 5, 6, 7]] + [[1] * 8] * 7)
v.load_vram(t1, 32, 1 << 5)
v.fill_rect(0, 3, 2, 1, 1, 1 | (2 << 13))                     # plane A cell (3, 2): tile 1, palette 2
v.render()
expect("a tile's pixels: colour 0 is clear, others carry the palette", [pix(v, 24 + i, 16) for i in range(8)], [0] + [0x20 | i for i in range(1, 8)])
expect("... and the next row", pix(v, 24, 17), 0x21)
v.fill_rect(0, 3, 2, 1, 1, 1 | (2 << 13) | 0x800)              # h-flip
v.render()
expect("h-flip", [pix(v, 24 + i, 16) for i in range(8)], [0x27 - i if 7 - i else 0 for i in range(8)])
v.fill_rect(0, 3, 2, 1, 1, 1 | 0x1000)                         # v-flip: its first row is now the last
v.render()
expect("v-flip puts the patterned row at the bottom", [pix(v, 24 + i, 23) for i in range(8)], [0] + [i for i in range(1, 8)])

# a tile changed after it was drawn shows the new picture (the plane cache is redrawn)
v.fill_rect(0, 3, 2, 1, 1, 1)
v.render()
v.load_vram(tile_bytes([[9] * 8] * 8), 32, 1 << 5)
v.render()
expect("a changed tile is redrawn", pix(v, 24, 16), 9)

# priority: a low plane-B tile is under a plane-A tile; high-priority B is over A
v = fresh()
v.load_vram(tile_bytes([[1] * 8] * 8), 32, 1 << 5)
v.load_vram(tile_bytes([[2] * 8] * 8), 32, 2 << 5)
v.fill_rect(0, 0, 0, 1, 1, 1)                                  # A: tile 1
v.fill_rect(1, 0, 0, 1, 1, 2)                                  # B: tile 2
v.render()
expect("plane A is over plane B", pix(v, 0, 0), 1)
v.fill_rect(1, 0, 0, 1, 1, 2 | 0x8000)
v.render()
expect("a high-priority B tile is over A", pix(v, 0, 0), 2)

# sprites: size, position, order, priority
v = fresh()
v.load_vram(tile_bytes([[5] * 8] * 8) * 4, 128, 3 << 5)        # tiles 3..6
v.init_sprite(0, 10, 20, 3, (1 << 2) | 1)                       # 2 x 2 tiles, tile order is down then right
v.render()
expect("a 16 x 16 sprite", (pix(v, 10, 20), pix(v, 25, 35), pix(v, 26, 36), pix(v, 9, 20)), (5, 5, 0, 0))
v.init_sprite(1, 10, 20, 3 | 0x8000, 0)                         # a high-priority single tile: over the first one
v.load_vram(tile_bytes([[6] * 8] * 8), 32, 3 << 5)
v.render()
expect("a high-priority sprite is on top", pix(v, 10, 20), 6)
v.clear_sprites(); v.render()
expect("cleared sprites vanish", pix(v, 10, 20), 0)
v.init_sprite(0, 4, 4, 3, 0); v.init_sprite(1, 4, 4, 4, 0)
v.load_vram(tile_bytes([[7] * 8] * 8) + tile_bytes([[8] * 8] * 8), 64, 3 << 5)
v.render()
expect("of two sprites the first is on top", pix(v, 4, 4), 7)
v.move_sprites(0, 2, 100, 50); v.render()
expect("move_sprites", (pix(v, 104, 54), pix(v, 4, 4)), (7, 0))

# scrolling: plane A shifts left by its horizontal value, and wraps
v = fresh()
v.load_vram(tile_bytes([[1] * 8] * 8), 32, 1 << 5)
v.fill_rect(0, 0, 0, 1, 1, 1)
v.h_scroll(5, 1, 0, 0, 1, 0); v.frame()
v.render()
expect("h-scroll 5 moves the plane 5 pixels to the right", [x for x in range(40) if pix(v, x, 0) == 1][:1], [5])
v.h_scroll(0, 1, 0, 0, 1, 0); v.frame(); v.render()
expect("scrolled back", [x for x in range(40) if pix(v, x, 0) == 1][:1], [0])
v.v_scroll(0xFFF8, 1, 0, 0, 1, 0); v.frame(); v.render()                 # -8: the plane goes down by 8
expect("v-scroll", (pix(v, 0, 0), pix(v, 0, 8)), (0, 1))
v.v_scroll(0, 2, 3, 0, 1, 0)
for i in range(3): v._update_scroll()
expect("a scroll timer moves by its step every `delay` frames", v.vs[0].cur, -6)
for i in range(9): v._update_scroll()
expect("... and stops at its target", v.vs[0].cur, 0)

# the window plane: rows from win_y, over plane A
v = fresh()
v.load_vram(tile_bytes([[1] * 8] * 8), 32, 1 << 5)
v.load_vram(tile_bytes([[2] * 8] * 8), 32, 2 << 5)
v.fill_rect(0, 0, 0, 40, 28, 1)
v.win_y, v.win_h = 10, 4
v.fill_rect(2, 0, 0, 40, 28, 2)
v.render()
expect("window rows cover plane A, which is cut off from the window down", (pix(v, 5, 79), pix(v, 5, 80), pix(v, 5, 111), pix(v, 5, 112)), (1, 2, 2, 0))

# palettes, custom palettes and fades
v = V.VDP(words)
v.load_palettes(struct.pack(">16H", *[0xEEE] * 16) + struct.pack(">16H", *range(16)) + bytes(32 * 6))
expect("custom palette 0: colour 0 is forced to 0, the rest as given", (v.custom[0], v.custom[1], v.custom[15]), (0, 0xEEE, 0xEEE))
expect("custom palette 1 skips its first word", (v.custom[16], v.custom[17], v.custom[31]), (0, 1, 15))
v.select_palette(31, 2, True)
expect("a palette's colours: 3 bits a channel, 255/7", v.shown[0x20 + 1], (255, 255, 255))
v.select_palette(5, 1, True)
expect("a palette of MPROG", v.shown[0x10 + 3], tuple(((words[5 * 16 + 3] >> s) & 7) * 255 // 7 for s in (1, 5, 9)))
v.select_palette(5, 1, False); v.select_palette(6, 1, False)
expect("set=False changes the colours but not what is shown", (v.rgb[0x10 + 3] != v.shown[0x10 + 3]), True)
v = fresh()
v.select_palette(31, 0)
v.fade_palette(2, -3, -1, False)
for i in range(20): v._update_faders()
expect("a fade steps one level every `delay` frames and stops at its end", [f.cur for f in v.faders], [-3] * 4)
v.fade_palette(0, 5, 2, False); v._update_faders()
expect("delay 0 jumps", [f.cur for f in v.faders], [-3, -3, 5, -3])
v = fresh()
v.fade_to_black(1)
expect("a fade command blocks (the commands wait) until it is done", v.busy(), True)
n = 0
while v.busy() and n < 100: v.frame(); n += 1
expect("... for 7 steps of 1 frame", (n, [f.cur for f in v.faders]), (7, [-7] * 4))
v.fast = True; v.fade_to_neutral(5)
expect("fast: no waiting", (v.busy(), [f.cur for f in v.faders]), (False, [0] * 4))

# subtitles (the real font, when the disc is here)
import segacd
cues = glob.glob(os.path.join(DATA, "segacd", "*", "*.cue"))
if cues:
    disc = segacd.Disc(cues[0])
    font = X.SegaFont(segacd.read_file(disc, "FONTK12"))
    full = "Ｗｅ，　ｔｈｅ".encode("cp932")
    ws = []; i = 0
    while i < len(full):
        c, i = font.fetch(full, i); ws.append(font.glyph(c)[0])
    expect("a full-width line's width is its letters' table widths", (font.width(full), len(ws)), (sum(ws), 7))
    box = X.render_box(font, full, 53)
    expect("the box is 38 x 6 tiles", len(box), 38 * 6 * 32)
    nib = [b >> 4 for b in box] + [b & 15 for b in box]
    expect("it holds text (colour 15) on the bar's black (14)", (15 in nib, 14 in nib, set(nib) <= {14, 15}), (True, True, True))
    expect("an empty line is all background", set(X.render_box(font, b"", 53)), {0xEE})
    ascii_box = X.render_box(font, b"Hello there", 55)
    expect("the endings' plain ASCII is shown full width", 15 in [b >> 4 for b in ascii_box], True)
    long = X.render_box(font, ("あ".encode("cp932") * 2 + b" ") * 0 + b"The quick brown fox jumps over the lazy dog and keeps going until the line must wrap here", 55)
    rows = [any(((long[(ty * 38 + tx) * 32 + r * 4 + c]) >> 4) == 15 or (long[(ty * 38 + tx) * 32 + r * 4 + c] & 15) == 15 for tx in range(38) for r in range(8) for c in range(4)) for ty in range(6)]
    expect("a long line wraps onto a second row of tiles", rows[:4].count(True) >= 3, True)

    # a whole scene on the display
    visual = segacd.read_file(disc, "VISUAL")
    mprog = segacd.read_file(disc, "MPROG")
    w = list(struct.unpack_from(">960H", mprog, segacd.PALETTE_TABLE))
    v = V.VDP(w); v.font = font
    clock = 0
    colours = set()
    sc = S.load_scene(visual, 53)
    it = S.Interpreter(sc, v, random.Random(1))
    seen_text = False
    for k in range(60 * 36):
        it.tick(clock); clock += 1000 / 60
        if k % 20 == 0 and 0x3F in v._canvas.get_buffer().raw[176 * 320:]:
            seen_text = True
    colours = {c[:3] for c in (v.surface.get_at((x, y)) for x in range(0, 320, 4) for y in range(0, 224, 4))}
    expect("scene 53 shows a subtitle in the bar (palette 3, colour 15)", seen_text, True)
    expect("scene 53 after 36 s shows a picture in colour", len(colours) > 8, True)

    # run a scene on the display, fast, to its end: no errors, fades leave the screen as the script says
    for n in (1, 28, 55):
        v = V.VDP(w); v.font = font
        it = S.Interpreter(S.load_scene(visual, n), v, random.Random(n))
        k = 0
        while it.tick(0, True) and k < 100000: k += 1
        expect(f"scene {n} runs on the display to its end (fast)", it.done, True)
print(f"{fails} failed")
