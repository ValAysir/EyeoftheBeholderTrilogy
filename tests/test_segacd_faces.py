"""(our addition) The Sega CD disc's faces: reading files from the disc's ISO9660 data track,
decoding FACE (32x32, 4 bits, 8x8 tiles column by column) and the palette in MPROG."""
from _env import SRC, DATA, OUT
import sys, struct
from pathlib import Path
sys.path.insert(0, SRC)
import segacd

fails = 0
def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if len(repr(got)) < 160 else repr(got)[:160], "" if ok else f"(wanted {want!r})")

# --- a stand-in disc: MODE1/2352, ISO9660 with FACE and MPROG in the root ----------------------------
from _isodisc import build_iso

d = Path(OUT) / "segacd_faces_disc"
d.mkdir(parents=True, exist_ok=True)
face0 = b"".join(bytes([t * 17]) * 32 for t in range(16))             # tile t is filled with byte t (both nibbles t)
face1 = bytes(512)
mprog = bytearray(0x3E2C + 32 * 10)
for n in range(10):                                              # palette n: colour i = word 0x0000 | (i<<1) | ...
    for i in range(16):
        mprog[0x3E2C + n * 32 + i * 2: 0x3E2C + n * 32 + i * 2 + 2] = struct.pack(">H", ((i & 7) << 9) | (((n + i) & 7) << 5) | ((i ^ 7) & 7) << 1)
build_iso(d / "t.bin", {"FACE": face0 + face1, "MPROG": bytes(mprog)})
(d / "t.cue").write_text('FILE "t.bin" BINARY\n  TRACK 01 MODE1/2352\n    INDEX 01 00:00:00\n')
disc = segacd.Disc(d / "t.cue")
expect("the data track is found", disc.data_path is not None and disc.data_path.name, "t.bin")
expect("a file is read from the ISO", segacd.read_file(disc, "FACE"), face0 + face1)
expect("... another, bigger than a sector", segacd.read_file(disc, "MPROG"), bytes(mprog))
expect("... case doesn't matter", segacd.read_file(disc, "face") is not None, True)
expect("... a missing one is None", segacd.read_file(disc, "NOPE"), None)

fc = segacd.faces(disc)
expect("faces: the two on the stand-in", len(fc.pictures), 2)
p0 = fc.pictures[0]
expect("a picture is 32x32 indices", len(p0), 1024)
# tile t is column t//4, row t%4: pixel (x, y) is in tile (x//8)*4 + y//8
expect("tiles are column by column", [p0[0], p0[8], p0[16], p0[24], p0[8 * 32], p0[8 * 32 + 8]],
       [0, 4, 8, 12, 1, 5])
expect("... top-left and bottom-right", (p0[0], p0[31 * 32 + 31]), (0, 15))
expect("the palette: 16 colours", len(fc.palette), 16)
w = struct.unpack(">H", bytes(mprog[0x3E2C + 7 * 32 + 3 * 2:0x3E2C + 7 * 32 + 3 * 2 + 2]))[0]
want = (((w >> 1) & 7) * 255 // 7, ((w >> 5) & 7) * 255 // 7, ((w >> 9) & 7) * 255 // 7)
expect("palette 7's third colour (R bits 1-3, G 5-7, B 9-11)", fc.palette[3], want)

# 2048-byte sectors too (a plain .iso)
build_iso(d / "p.iso", {"FACE": face0}, sector=2048)
(d / "p.cue").write_text('FILE "p.iso" BINARY\n  TRACK 01 MODE1/2048\n    INDEX 01 00:00:00\n')
expect("a MODE1/2048 image", segacd.read_file(segacd.Disc(d / "p.cue"), "FACE"), face0)

# --- the real disc -------------------------------------------------------------------------------------
real = segacd.find_disc(DATA) if DATA else None
if real:
    rd = segacd.Disc(real)
    ext = real.parent / "Extracted"
    face = segacd.read_file(rd, "FACE")
    expect("real disc: FACE is 37856 bytes", len(face or b""), 37856)
    if (ext / "FACE").exists():
        expect("... the same as the extracted file", face, (ext / "FACE").read_bytes())
        expect("... MPROG too", segacd.read_file(rd, "MPROG"), (ext / "MPROG").read_bytes())
    rf = segacd.faces(rd)
    expect("real disc: 53 faces (44 players + 9 NPCs)", len(rf.pictures), 53)
    expect("... face 0's first pixels are the data's 'dc cc' nibbles", rf.pictures[0][:2], bytes([13, 12]))
    expect("... a real palette: skin colour present", any(r > 150 and 80 < g < 190 and b < 150 for r, g, b in rf.palette), True)
    expect("... every pixel is a palette index", max(max(p) for p in rf.pictures) < 16, True)
    bad = segacd.faces(rd, palette=99)
    expect("... a palette out of the table is refused", bad, None)
else:
    print("skip: no Sega CD disc in the EOB1 folder")
print(f"{fails} failed")
sys.exit(1 if fails else 0)
