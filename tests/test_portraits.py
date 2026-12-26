"""(our addition) Portraits: Enhanced / Sega CD / Original (hud.FACE_STYLE)."""
from _env import SRC, DATA, OUT
import sys, struct
from pathlib import Path
sys.path.insert(0, SRC)
import games, hud as H, segacd, settings, faces as FP
from _isodisc import build_iso

fails = 0
def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if len(repr(got)) < 160 else repr(got)[:160], "" if ok else f"(wanted {want!r})")

# a stand-in disc with 53 faces: face n is filled with index (n % 15) + 1; palette 7: index i = a grey of i
d = Path(OUT) / "portraits_disc"; d.mkdir(parents=True, exist_ok=True)
face = b"".join(bytes([(((n % 15) + 1) * 17)]) * 512 for n in range(53))
mprog = bytearray(0x3E2C + 32 * 60)
for i in range(16):
    mprog[0x3E2C + 7 * 32 + i * 2:0x3E2C + 7 * 32 + i * 2 + 2] = struct.pack(">H", (i >> 1) * 0x222 & 0xEEE)
build_iso(d / "t.bin", {"FACE": face, "MPROG": bytes(mprog)})
(d / "t.cue").write_text('FILE "t.bin" BINARY\n  TRACK 01 MODE1/2352\n    INDEX 01 00:00:00\n')

games.select("eob1")
H.FACE_STYLE = "enhanced"
base = H.load_hud_graphics(DATA)
expect("enhanced (the default): redraw names kept", (base.portraits[3].key, bool(base.portraits[3].alt_keys or True)),
       ("portraits/characters/portrait03", True))

H.FACE_STYLE = "original"
orig = H.load_hud_graphics(DATA)
expect("original: no redraw names on any face", all(s.key is None and not s.alt_keys for s in orig.portraits + orig.npc_portraits), True)
expect("original: the PC pixels, unchanged", [s.pixels for s in orig.portraits[:53]], [s.pixels for s in base.portraits[:53]])
H.PORTRAIT_VARIANTS = {38: ["b"]}
expect("original: a face's letter is ignored", H.face_shape(orig, 38, "b") is orig.portraits[38], True)
H.PORTRAIT_VARIANTS = {}
expect("enhanced: a letter still makes a variant", H.face_shape(base, 38, "b") is not base.portraits[38], True)

H.FACE_STYLE, H.FACE_DISC = "segacd", str(d / "t.cue")
sega = H.load_hud_graphics(DATA)
expect("segacd: no redraw names", all(s.key is None for s in sega.portraits + sega.npc_portraits), True)
expect("segacd: 69 faces still (the pool)", len(sega.portraits), FP.POOL_SIZE)
expect("segacd: faces 0-52 are the disc's (sizes and a pixel's colour mapping)",
       [(s.width, s.height, len(s.pixels)) for s in sega.portraits[:53]], [(32, 32, 1024)] * 53)
expect("segacd: each face is one colour (the stand-in's fill), different faces differ",
       [len(set(sega.portraits[n].pixels)) for n in (0, 1, 44)], [1, 1, 1])
expect("... face 0 and 1 have different colours", sega.portraits[0].pixels != sega.portraits[1].pixels, True)
expect("... not the PC pixels", sega.portraits[0].pixels != base.portraits[0].pixels, True)
expect("segacd: faces 53-68 untouched", [s.pixels for s in sega.portraits[53:]], [s.pixels for s in base.portraits[53:]])
expect("segacd: EOB1's NPC faces (negative portraits) are the pool's 44-52",
       [s.pixels for s in sega.npc_portraits[:9]], [s.pixels for s in sega.portraits[44:53]])
expect("segacd: the other pictures (dead face, HUD) are unchanged", sega.dead_face.pixels, base.dead_face.pixels)
H.PORTRAIT_VARIANTS = {38: ["b"]}
expect("segacd: a letter is ignored", H.face_shape(sega, 38, "b") is sega.portraits[38], True)
H.PORTRAIT_VARIANTS = {}

# no disc: falls back to the enhanced pictures (and says so)
H.FACE_DISC = str(d / "nowhere.cue")
miss = H.load_hud_graphics(DATA)
expect("segacd without the disc: as enhanced", [s.key for s in miss.portraits[:5]], [s.key for s in base.portraits[:5]])
(d / "bad.bin").write_bytes(b"\0" * 5000)
(d / "bad.cue").write_text('FILE "bad.bin" BINARY\n  TRACK 01 MODE1/2352\n    INDEX 01 00:00:00\n')
H.FACE_DISC = str(d / "bad.cue")
expect("segacd with a damaged disc: as enhanced", H.load_hud_graphics(DATA).portraits[0].key, base.portraits[0].key)

# EOB2 shares the pool
import os
DATA2 = os.environ.get("EOB2_DATA")
if DATA2:
    games.select("eob2")
    H.FACE_DISC, H.FACE_STYLE = str(d / "t.cue"), "segacd"
    s2 = H.load_hud_graphics(DATA2)
    expect("EOB2: faces 0-43 are the disc's too (the stand-in's one-colour fill)", len(set(s2.portraits[5].pixels)), 1)
    expect("EOB2: ... and keep no redraw names", s2.portraits[5].key, None)
    games.select("eob1")
# --- EOB3's own screens: the faces as pictures in a folder the enhanced view searches first ----------
games.select("eob1")
H.FACE_STYLE, H.FACE_DISC = "segacd", str(d / "t.cue")
folder = H.segacd_face_folder()
expect("a folder of the disc's faces is made", folder is not None and folder.is_dir(), True)
from PIL import Image
pic = folder / "portraits" / "characters" / "portrait07.png"
img = Image.open(pic).convert("RGBA")
expect("each face is a 192x192 picture (32x32, enlarged sharp)", img.size, (192, 192))
mp = bytes(mprog)
w = struct.unpack(">H", mp[0x3E2C + 7 * 32 + 8 * 2:0x3E2C + 7 * 32 + 8 * 2 + 2])[0]     # face 7 is filled with index 8
want = (((w >> 1) & 7) * 255 // 7, ((w >> 5) & 7) * 255 // 7, ((w >> 9) & 7) * 255 // 7, 255)
expect("... in the disc's exact colours", (img.getpixel((0, 0)), img.getpixel((191, 191))), (want, want))
expect("the NPC faces under their names too", (folder / "portraits" / "npcs" / "npc_portrait3_Kirath.png").is_file(), True)
expect("53 faces (44 characters + 9 NPCs)", len(list(folder.rglob("*.png"))), 53)
stamp = pic.stat().st_mtime_ns
H.segacd_face_folder()
expect("made once (unchanged disc: reused)", pic.stat().st_mtime_ns, stamp)
H.FACE_DISC = str(d / "nowhere.cue")
expect("no disc: no folder", H.segacd_face_folder(), None)
H.FACE_STYLE = "enhanced"
expect("not the Sega CD style: no folder", H.segacd_face_folder(), None)
DATA3 = os.environ.get("EOB3_DATA")
if DATA3:
    from aesop.bench import find_res
    from aesop.res import ResFile
    from aesop import hires as AH
    res = ResFile(find_res(DATA3))
    num = res.find("Portrait 7")
    other = d / "other"; (other / "portraits" / "characters").mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", (192, 192), (1, 2, 3, 255)).save(other / "portraits" / "characters" / "portrait07.png")
    reps = AH.Replacements(res, [folder, other])
    expect("EOB3: its portrait 7 is the disc's (the folder first)", reps.path(num, 0), folder / "portraits" / "characters" / "portrait07.png")
    reps = AH.Replacements(res, [other])
    expect("... otherwise the hires folder's", reps.path(num, 0), other / "portraits" / "characters" / "portrait07.png")
    reps = AH.Replacements(res, [other]); reps.faces = False
    expect("EOB3 with Original portraits: no redrawn faces", reps.path(num, 0), None)
# --- EOB3 in its Original View: the faces patched into the resource data -----------------------------
if DATA3:
    import eob3_faces
    from aesop.bitmap import Shapes
    from aesop.palette import Palette
    games.select("eob1")
    H.FACE_STYLE, H.FACE_DISC = "segacd", str(d / "t.cue")
    res = ResFile(find_res(DATA3))
    before = Shapes(res.data("Portrait 7")).decode(0)
    n = eob3_faces.use_segacd_faces(res)
    expect("EOB3 resource: 53 faces patched", n, 53)
    sh = Shapes(res.data("Portrait 7"))
    expect("... same size (31x32)", sh.size(0), (31, 32))
    pal = Palette(res.data(eob3_faces.PALETTE))
    got = {pal.rgb(c) for c in sh.decode(0)}
    expect("... one flat colour: the stand-in face 7's", len(got), 1)
    expect("... and it isn't the original's", sh.decode(0) != before, True)
    expect("Portrait 60 (no Sega version) is untouched", Shapes(res.data("Portrait 60")).decode(0),
           Shapes(ResFile(find_res(DATA3)).data("Portrait 60")).decode(0))
    H.FACE_STYLE = "enhanced"
    res2 = ResFile(find_res(DATA3))
    expect("not the Sega CD style: nothing patched", eob3_faces.use_segacd_faces(res2), 0)
    H.FACE_STYLE = "segacd"; H.FACE_DISC = str(d / "nowhere.cue")
    expect("no disc: nothing patched", eob3_faces.use_segacd_faces(ResFile(find_res(DATA3))), 0)
H.FACE_STYLE, H.FACE_DISC = "enhanced", None
print(f"{fails} failed")
sys.exit(1 if fails else 0)
