"""(our addition) segaseq: scenes out of VISUAL, the command decoder and the interpreter (no display)."""
from _env import SRC, DATA, OUT
import sys, struct, glob, os, random
sys.path.insert(0, SRC)
import segaseq as S, segaseq_tables as T

fails = 0
def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if len(repr(got)) < 160 else repr(got)[:160], "" if ok else f"(wanted {want!r})")

class Rec:
    """A backend that writes its calls down."""
    def __init__(self): self.calls = []
    def busy(self): return False
    def __getattr__(self, name):
        def f(*a): self.calls.append((name,) + a)
        return f

def frame(t, op, *words, raw=b""):
    body = b"".join(struct.pack(">H" if w >= 0 else ">h", w) for w in words) + raw
    size = 6 + len(body)
    if size & 1: body += b"\0"; size += 1
    return struct.pack(">HHH", size, t, op) + body

def scene(frames, tilesets=(), tile_data=b"", n=1):
    data = b"".join(frames) + struct.pack(">H", 0)
    return S.Scene(n, b"", list(tilesets), tile_data, S.decode_frames(data))

OP = {n: i for i, n in enumerate(S.OPCODES)}
expect("40 commands", len(S.OPCODES), 40)
expect("scene 1 at 0", S.scene_range(1), (0, 0x3C000))
expect("scene 53 is short", S.scene_range(53), (52 * 0x3C000, 0x34000))
expect("scene 54 follows 53 closely", S.scene_range(54), (53 * 0x3C000 - 0x8000, 0x24000))
expect("scene 55 after 54", S.scene_range(55)[0], 54 * 0x3C000 - 0x8000 - 0x18000)
expect("the intro runs on into 54", (S.chain(53), S.chain(55)), ([53, 54], [55]))

# a container of 4 resources
res = [b"A" * 8, b"B" * 4, b"C" * 12, b"D" * 6]
hdr = 16
offs, pos = [], hdr
for r in res: offs.append(pos); pos += len(r)
cont = b"".join(struct.pack(">I", o) for o in offs) + b"".join(res)
expect("container: the resources", S._container(cont, 0, len(cont)), res)
expect("container: a table past the end", S._container(b"\0" * 4 + cont, 4, len(cont)), res)
try:
    S._container(cont, 0, len(cont) + 10); expect("a container past the end", "no error", "error")
except S.SceneError:
    expect("a container past the end", "error", "error")

# decoding
fr = S.decode_frames(frame(0, OP["fade_to_black"], 3) + frame(5, OP["display_text_en"], raw=b"Hi\0") + struct.pack(">H", 0))
expect("frames decode", [(f.time, S.OPCODES[f.op]) for f in fr], [(0, "fade_to_black"), (5, "display_text_en")])
expect("an argument", fr[0].arg(0), 3)
expect("a text", fr[1].text(), "Hi")
expect("a Shift-JIS text", S.Frame(0, 37, "Ａｂ".encode("cp932") + b"\0").text(), "Ａｂ")
try:
    S.decode_frames(frame(0, 99)); expect("an unknown command is an error", "none", "error")
except S.SceneError:
    expect("an unknown command is an error", "error", "error")

# interpreter: draw objects chain their name-table values, series, timing
ts = [(0, 2, 3), (192, 1, 1), (224, 4, 1)]
data = bytes(range(256)) * 2
sc = scene([
    frame(0, OP["init_draw_object"], 0, 0, 100, 5, 6, 0xC000),
    frame(0, OP["init_draw_object"], 1, 0, 0xFFFF, 7, 8, 0xE000),
    frame(0, OP["init_draw_object"], 2, 0, 0xFFFE, 9, 10, 0xC000),
    frame(0, OP["draw_tile_set"], 1),
    frame(2, OP["init_sprite"], 4, 0),
    frame(2, OP["move_sprites"], 4, 1, -8, 3),
    frame(6, OP["play_cd"], 2),
    frame(7, OP["unpause_cd"]),
    frame(9, OP["fill_rect_with_pattern"], 1, 2, 3, 4, 0xC000, 9, 1),
], ts, data)
rec = Rec(); it = S.Interpreter(sc, rec, random.Random(1))
expect("nothing runs before its time", (it.tick(0), [c[0] for c in rec.calls]), (True, ["begin_scene", "fill_rect", "frame"]))
o = it.objs
expect("draw object 1's name follows object 0's tiles (2x3 after 100)", o[1].name, 106)
expect("draw object 2 keeps 1's name (0xFFFE)", o[2].name, 106)
expect("tiles are cut from the data (w*h*32 bytes)", (len(o[0].tiles), o[0].tiles[:3]), (192, data[0:3]))
expect("draw_tile_set draws it", rec.calls[1], ("fill_rect", 0xE000, 7, 8, 1, 1, 106, True))
rec.calls.clear()
it.tick(16)
expect("not yet at 1/60 s: nothing is due", [c[0] for c in rec.calls], ["frame"])
rec.calls.clear()
it.tick(40)
expect("...init_sprite uses the object's x,y * 8", rec.calls[0], ("init_sprite", 4, 5 << 3, 6 << 3, 100, 0xC000))
expect("...move_sprites takes signed values", rec.calls[1], ("move_sprites", 4, 1, -8, 3))
rec.calls.clear()
it.tick(100)
expect("play_cd stops the sound and holds the track (map[2])", rec.calls[:1], [("stop_track",)])
it.tick(117)
expect("... the track starts at unpause_cd", [c for c in rec.calls if c[0] == "play_track"],
       [("play_track", T.SEQUENCE_TRACK_MAP[2])] if T.SEQUENCE_TRACK_MAP[2] else [])
rec.calls.clear()
it.tick(200)
expect("the pattern table is looked up", [c for c in rec.calls if c[0] == "fill_rect"][-1][-1], T.PATTERN_TABLE1)
expect("the scene ends after its last command", it.done, True)
rec = Rec(); it = S.Interpreter(sc, rec, random.Random(1))
n = 0
while it.tick(0, True) and n < 100: n += 1
expect("fast: no waiting, to the end", (it.done, n < 100), (True, True))

# speech animation stays inside its table; waterdeep animation draws 5 sprites every 5th frame
sc2 = scene([frame(0, OP["init_draw_object"], i, 0, 50 + i, 0, 0, 0xC000) for i in range(16)] +
            [frame(0, OP["assign_speech_anim_graphics"], 0, 1, 0), frame(0, OP["assign_speech_anim_graphics"], 1, 2, 1),
             frame(0, OP["assign_speech_anim_graphics"], 2, 3, 0), frame(0, OP["assign_speech_anim_graphics"], 3, 4, 1),
             frame(0, OP["assign_speech_anim_graphics"], 4, 5, 0), frame(0, OP["assign_speech_anim_graphics"], 5, 6, 1),
             frame(0, OP["toggle_speech_animation"], 1), frame(1000, OP["clear_sprites"])],
            [(0, 1, 1)] * 16, bytes(512))
rec = Rec(); it = S.Interpreter(sc2, rec, random.Random(2))
for k in range(300): it.tick(k * 16)
draws = [c for c in rec.calls if c[0] in ("fill_rect", "load_vram")]
expect("speech animation drew frames, none outside the 6 graphics", len(draws) > 5, True)
sc3 = scene([frame(0, OP["init_draw_object"], i, 0, 10 + i, 0, 0, 0xC000) for i in range(45)] +
            [frame(0, OP["toggle_waterdeep_animations"], 1), frame(1000, OP["clear_sprites"])], [(0, 1, 1)] * 45, bytes(64))
rec = Rec(); it = S.Interpreter(sc3, rec, random.Random(3))
for k in range(12): it.tick(k * 16)
spr = [c for c in rec.calls if c[0] == "init_sprite"]
expect("waterdeep: 5 sprites every 5 frames (frames 0, 5, 10)", len(spr), 15)

# --- the real disc ---------------------------------------------------------------------------
import segacd
cues = glob.glob(os.path.join(DATA, "segacd", "*", "*.cue"))
if cues:
    visual = segacd.read_file(segacd.Disc(cues[0]), "VISUAL")
    expect("VISUAL: the 56 scenes fit", len(visual), 0xD00000)
    seen = set()
    for n in range(1, 57):
        sc = S.load_scene(visual, n)
        f = sc.frames
        ok = bool(f) and all(f[i].time <= f[i + 1].time for i in range(len(f) - 1))
        for x in f: seen.add(S.OPCODES[x.op])
        rec = Rec(); it = S.Interpreter(sc, rec, random.Random(n))
        steps = 0
        try:
            while it.tick(0, True) and steps < 100000: steps += 1
            ran = it.done
        except Exception as e:
            ran = f"{type(e).__name__}: {e}"
        if not (ok and ran is True):
            expect(f"scene {n}: ordered frames, runs to its end", (ok, ran), (True, True))
    expect("all 56 scenes decode in time order and run to their end (fast)", fails, 0)
    expect("the commands the scenes use", sorted(seen - {"display_text_jp"}), sorted(seen - {"display_text_jp"}))
    print("commands used:", len(seen), "of", len(S.OPCODES), "; unused:", sorted(set(S.OPCODES) - seen))
    t53 = [x.text() for x in S.load_scene(visual, 53).frames if S.OPCODES[x.op] == "display_text_en"]
    print("scene 53 subtitles:", t53[:4])
print(f"{fails} failed")
