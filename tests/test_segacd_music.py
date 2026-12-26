"""(2026-12-20, the user) EOB1's Music: Enhanced / Sega CD. With Sega CD, the music is the US Sega CD
disc's own CD audio, read from its .cue and .bin files in <EOB1 folder>/segacd/ (nothing converted),
at the moments ScummVM's Sega CD version plays it: the title (through our PC intro too), character
creation, the camp, the levels' tracks and level 5's dwarves. The ending keeps the original's music."""
from _env import SRC, DATA, OUT  # (paths: see _env.py)
import os
import shutil
import struct
import sys
from pathlib import Path
sys.path.insert(0, SRC)
import segacd
import music

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


# --- a small stand-in disc: a data track, then two audio tracks with a 2 s pregap each ---------
d = Path(OUT) / "segacd_disc"
shutil.rmtree(d, ignore_errors=True)
(d / "segacd" / "Eye of the Beholder (USA)").mkdir(parents=True, exist_ok=True)
disc = d / "segacd" / "Eye of the Beholder (USA)"
(disc / "t01.bin").write_bytes(b"\0" * 2352 * 4)
PRE = 150 * 2352                                    # 2 s: INDEX 01 at 00:02:00
(disc / "t02.bin").write_bytes(b"\x11" * PRE + bytes(range(256)) * 100)
(disc / "t03.bin").write_bytes(b"\x22" * PRE + b"\x33\x44" * 1000)
(disc / "Eye of the Beholder (USA).cue").write_text(
    'FILE "t01.bin" BINARY\n  TRACK 01 MODE1/2352\n    INDEX 01 00:00:00\n'
    'FILE "t02.bin" BINARY\n  TRACK 02 AUDIO\n    INDEX 00 00:00:00\n    INDEX 01 00:02:00\n'
    'FILE "t03.bin" BINARY\n  TRACK 03 AUDIO\n    INDEX 00 00:00:00\n    INDEX 01 00:02:00\n')
big = Path(OUT) / "segacd_disc_full"                 # (tracks 2-12, for which track plays when)
shutil.rmtree(big, ignore_errors=True)
big.mkdir(parents=True, exist_ok=True)
lines = []
for n in range(2, 13):
    (big / f"t{n:02d}.bin").write_bytes(b"\0" * (PRE + 4))
    lines.append(f'FILE "t{n:02d}.bin" BINARY\n  TRACK {n:02d} AUDIO\n    INDEX 01 00:02:00\n')
(big / "full.cue").write_text("".join(lines))

found = segacd.find_disc(d)
expect("the disc found in <EOB1 folder>/segacd (a subfolder too)", found and found.name, "Eye of the Beholder (USA).cue")
expect("no segacd folder: none", segacd.find_disc(d / "nowhere"), None)
dsc = segacd.Disc(found)
expect("its audio tracks", sorted(dsc.tracks), [2, 3])
expect("... a track starts at INDEX 01 (the pregap left out)", (dsc.tracks[2].offset, dsc.tracks[2].size), (PRE, 25600))

# a track reads as a WAV file: CD audio, 44.1 kHz 16-bit stereo, the samples as on the disc
src = segacd.CDTrack(dsc, 2)
f = src.open_stream()
data = f.read()
expect("a WAV header", (data[:4], data[8:16], struct.unpack("<HHIIHH", data[20:36])),
       (b"RIFF", b"WAVEfmt ", (1, 2, 44100, 176400, 4, 16)))
expect("... its sizes", (struct.unpack("<I", data[4:8])[0], data[36:40], struct.unpack("<I", data[40:44])[0]),
       (36 + 25600, b"data", 25600))
expect("... then the samples from INDEX 01", data[44:], bytes(range(256)) * 100)
f.seek(44 + 300)
expect("seeking (a looping track goes back)", (f.tell(), f.read(4)), (344, bytes(range(44, 48))))
f.seek(0)
expect("... back to the start", f.read(4), b"RIFF")
f.close()
expect("tracks are the same source by number (the jukebox goes on with it)",
       (segacd.CDTrack(dsc, 2) == segacd.CDTrack(dsc, 2), segacd.CDTrack(dsc, 2) == segacd.CDTrack(dsc, 3)),
       (True, False))

# --- which track plays when (ScummVM: snd_playLevelScore, snd_updateLevelScore, the camp, chargen) --
m = segacd.SegaCDMusic(segacd.Disc(big / "full.cue"))
num = lambda what: what[0].number if what else None
loops = lambda what: what[1] if what else None
expect("the title and our PC intro's four cues: the title track, once",
       [(num(m.for_cue(c)), loops(m.for_cue(c))) for c in ("title", "story", "credits", "waterdeep")], [(2, 0)] * 4)
expect("character creation 8, the camp 11 (both loop)",
       [(num(m.for_cue(c)), loops(m.for_cue(c))) for c in ("chargen", "camp")], [(8, -1), (11, -1)])
expect("the ending: none (the original's music)", m.for_cue("finale"), None)
expect("the levels: 1-3 track 7, 4-6 track 6, 7-9 track 4, 10-11 track 5, 12 track 10 (looping)",
       [num(m.for_level(n)) for n in range(1, 13)] + [loops(m.for_level(1))],
       [7, 7, 7, 6, 6, 6, 4, 4, 4, 5, 5, 10, -1])
expect("Xanathar's fight: level 12's track still", num(m.for_level(12, True)), 10)
b = lambda x, y: y * 32 + x
expect("level 5: the dwarves' area (x 14-19, y 7-14) track 12, but its door square (14,14) and elsewhere 6",
       [num(m.for_level(5, False, b(x, y))) for x, y in ((14, 7), (19, 14), (16, 10), (14, 14), (13, 10), (20, 7))],
       [12, 12, 12, 6, 6, 6])
expect("... and (17,6) 12", num(m.for_level(5, False, b(17, 6))), 12)
expect("... the area only on level 5", num(m.for_level(4, False, b(16, 10))), 6)
expect("the encounter melodies (EOB2's) aren't on the disc", m.find(("encounter_x",)), None)
expect("the music source is there", bool(m), True)
expect("the camp is a cue of our own: with music files and none for it, nothing changes", "camp" in music.OWN_CUES, True)

# --- the jukebox plays a disc track through pygame's music player from a stream ----------------
class _Music:
    def __init__(self):
        self.loaded, self.busy = [], False

    def load(self, what, namehint=""):
        self.loaded.append((what if isinstance(what, str) else what.read(4), namehint))

    def play(self, loops, start, fade):
        self.busy = True

    def get_busy(self):
        return self.busy

    def set_volume(self, v):
        pass

    def stop(self):
        self.busy = False


class _Pg:
    class mixer:
        music = _Music()


jb = music.Jukebox(m, _Pg)
import tempfile
plain = Path(OUT) / "segacd_plain.ogg"
plain.write_bytes(b"x")
jb.play((plain, -1))
expect("an ordinary music file still goes by its name (a Path has open() too)", _Pg.mixer.music.loaded[-1], (str(plain), ""))
_Pg.mixer.music.loaded.clear()
jb.play((segacd.CDTrack(dsc, 2), -1))
expect("a disc track goes to the music player as a WAV stream", _Pg.mixer.music.loaded, [(b"RIFF", "wav")])
jb.play((segacd.CDTrack(dsc, 2), -1))
expect("... the same track asked again goes on", len(_Pg.mixer.music.loaded), 1)

# --- the setting and the launcher -------------------------------------------------------------
import settings
expect("settings: Music defaults to Enhanced", settings.DEFAULTS.get("music"), "enhanced")
import games
import launcher
games.select("eob1")
ui = launcher.Launcher.__new__(launcher.Launcher)
ui.cfg = {"game": "eob1", "data_dirs": {"eob1": str(d)}}
expect("the launcher: Music Enhanced / Sega CD (EOB1 with the disc)", ui.choices("music"),
       [("enhanced", "Enhanced"), ("segacd", "Sega CD")])
ui.cfg["data_dirs"]["eob1"] = str(d / "nowhere")
expect("... without the disc: Enhanced only", ui.choices("music"), [("enhanced", "Enhanced")])
import launcher_options
expect("... a Music row", launcher_options.option("music") is not None and "music" in [o.key for o in launcher_options.options_for(ui, "front")], True)
expect("... Sega CD listed but greyed without the disc", ("segacd" in [v for v, _ in ui.all_choices("music")], bool(ui.unavailable("music", "segacd"))), (True, True))
ui.cfg["data_dirs"]["eob1"] = str(d)
games.select("eob2")
ui.cfg["game"] = "eob2"
expect("... EOB2: Enhanced only (no Sega CD version)", ui.choices("music"), [("enhanced", "Enhanced")])
games.select("eob1")

# --- the real disc, if it's in place ---------------------------------------------------------
real = segacd.find_disc(DATA) if DATA else None
if real is not None:
    rd = segacd.Disc(real)
    expect("your disc: 55 audio tracks (2-56)", (len(rd.tracks), min(rd.tracks), max(rd.tracks)), (55, 2, 56))
    secs = rd.tracks[7].size / 176400
    expect("... track 7 (levels 1-3) is about 3:18", 195 < secs < 202, True)
    # little-endian samples are smooth: neighbouring samples are close (byte-swapped they'd be noise)
    with open(rd.tracks[7].path, "rb") as fh:
        fh.seek(rd.tracks[7].offset + 176400 * 30)
        raw = fh.read(40000)
    left = struct.unpack("<%dh" % (len(raw) // 2), raw)[::2]
    step = sum(abs(left[i + 1] - left[i]) for i in range(len(left) - 1)) / len(left)
    spread = sum(abs(v) for v in left) / len(left)
    expect("... its samples little-endian (smooth)", step < spread, True)
else:
    print("skip: no segacd folder beside EOB1's files")

print("ok" if not fails else f"{fails} failed")
sys.exit(1 if fails else 0)
