"""(EOB3 step E3-8b, task 1) EOB3's pieces in widescreen.py's layout: where they go, clicks
through them, the whole-frame fallback (never a hole), 16:9, EOB1/2 unchanged."""
from _env import SRC  # (paths: see _env.py)
import sys
sys.path.insert(0, SRC)
import widescreen as W

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL") + " " + label, got, "" if ok else f"(wanted {want!r})")


def centre(r):
    return r[0] + r[2] // 2, r[1] + r[3] // 2


def inside(pt, r):
    return r[0] <= pt[0] < r[0] + r[2] and r[1] <= pt[1] < r[1] + r[3]


st = W.State3()
p = W.pieces3(st)
expect("(step 109) EOB3's compass dial not shown: the facing is the automap's letter, as EOB1/2's",
       "compass" in [q.name for q in p], False)
p = W.pieces3(W.State3(spells=True))
expect("... its place shown while the spell panel is up there", "compass" in [q.name for q in p], True)
expect("the view's centre maps to (88, 60)", W.to_game_in(centre(W.VIEW), p), (88, 60))
expect("box 1's centre maps into its box", inside(W.to_game_in(centre(W.BOXES[1]), p), W.SRC3_BOX[1]), True)
comp = [q for q in p if q.name == "compass"][0]
bx, by, bw, bh = W.BOOK
cx, cy, cw, ch = comp.dst
expect("compass bottom right, inside BOOK, 116:55 kept",
       (bx <= cx and by <= cy and cx + cw <= bx + bw and cy + ch <= by + bh, abs(cw / ch - 116 / 55) < 0.02), (True, True))
inv = W.pieces3(W.State3(inventory=True, spells=True))
expect("inventory: right column gone, left cached",
       ([q.name for q in inv], [q.picture for q in inv if q.name == "box0"]),
       (["view", "box0", "box2", "arrows", "camp", "compass", "inventory"], ["cached"]))
expect("third row only with the NPC row",
       ("box4" in [q.name for q in p], "box4" in [q.name for q in W.pieces3(W.State3(rows=(True, True, True)))]),
       (False, True))
expect("outside: fallback",
       (W.whole_frame([(10, 10, 20, 20)], True), W.whole_frame([(0, 176, 287, 199)], True),
        W.whole_frame([], False), W.whole_frame([(180, 39, 197, 56), (289, 178, 319, 198), (0, 120, 116, 175)], True)),
       (False, True, True, False))
expect("whole: one fitted piece", W.pieces3(W.State3(whole=True)),
       [W.Piece("whole", (0, 0, 320, 200), (0, 0, 1920, 1200))])
s0 = W.to_screen_in((88, 60), p)
s1 = W.to_screen_in((88, 60), p, 60)
expect("16:9 mapping: drawn 60 higher, and back", (s1, W.to_game_in(s1, p, 60)), ((s0[0], s0[1] - 60), (88, 60)))
expect("EOB1/2 unchanged", (W.to_game((960, 400), W.State()), W.to_screen((88, 60), W.State())), ((88, 56), (960, 424)))
# (final review) 16:9: the whole frame fitted inside what's shown (none of its rows cut)
w9 = W.pieces3(W.State3(whole=True), 60)
expect("16:9 whole: the top and bottom rows reachable", (W.to_game_in((960, 0), w9, 60), W.to_game_in((960, 1079), w9, 60)),
       ((160, 0), (160, 199)))
# (final review) a game rect over two pieces (the pad's row frame): one screen rect per piece
parts = W.to_screen_parts((185, 2, 318, 42), p)
bx0, bx1 = W.BOXES[0], W.BOXES[1]
expect("a row's frame: two rects, one round each box",
       [(abs(r[0] - b[0]) <= 8 and abs(r[1] - b[1]) <= 8 and abs(r[0] + r[2] - b[0] - b[2]) <= 8) for r, b in zip(parts, (bx0, bx1))],
       [True, True])
# (step 111) the arrows: the pad only (its frame included), filling the arrows' place as EOB1's
arrows = next(p for p in W.pieces3(W.State3()) if p.name == "arrows")
expect("the arrow piece: the pad, (117, 125)-(177, 160)", arrows.src, (117, 125, 61, 36))
expect("... filling the arrows' height (no strip under it)", (arrows.dst[1], arrows.dst[3]), (W.ARROWS[1], W.ARROWS[3]))
print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
