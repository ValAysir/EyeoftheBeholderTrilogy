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


"""(EOB3 step E3-5) The AdLib music: every cue the scripts can ask for (the AdLib one of each
play_sequence(LA, AD, PC) call site) parses as XMIDI, asks only for timbres STDPATCH.AD has, and
plays through the Miles AdLib driver on our OPL2 chip - not silent, about as long as its notes,
rendered faster than it plays. Saves tests/_out/eob3_FORAD.wav to listen to.
Skips without EOB3_DATA (with STDPATCH.AD)."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
import array
import sys
import time
import wave
from pathlib import Path

sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if ok or len(repr(got)) < 300 else repr(got)[:300],
          "" if ok else f"(wanted {want!r})"[:400])


from aesop.xmidi import parse, XmidiError

try:
    parse(b"RIFF....")
    expect("not XMIDI raises", "no error", "XmidiError")
except XmidiError:
    expect("not XMIDI raises", True, True)

if not DATA3 or not (Path(DATA3) / "STDPATCH.AD").is_file():
    print("skip: EOB3_DATA (with STDPATCH.AD) not set")
    sys.exit(0)

from aesop.res import ResFile
from aesop.code import CodeResource
from aesop.dasm import disassemble
from aesop.miles_adlib import Timbres
from aesop.music import Stream, RATE

res = ResFile(Path(DATA3) / "EYE.RES")
timbres = Timbres((Path(DATA3) / "STDPATCH.AD").read_bytes())
expect("timbre bank", len(timbres), 258)

# every play_sequence call site: the three constants pushed after it (LA, AD, PC)
adlib = set()
for name in res.code_objects():
    cr = CodeResource(res, name)
    handle = [k for k, v in cr.runtime.items() if v == "play_sequence"]
    if not handle:
        continue
    lines = disassemble(cr)
    for i, ln in enumerate(lines):
        if ln.mnemonic == "RCRS" and ln.operands[0] == handle[0]:
            consts = [x.operands[0] for x in lines[i + 1:i + 9] if x.mnemonic in ("INTC", "SHTC", "LNGC")][:3]
            if len(consts) == 3:
                adlib.add(consts[1])
print("   AdLib cues:", sorted((n, res.name(n)) for n in adlib))
expect("cues found", len(adlib) >= 15, True)

ratios = []
for num in sorted(adlib):
    data = res.entry(num).data
    song = parse(data)[0]
    expect(f"{res.name(num):7} timbres in STDPATCH.AD", [t for t in song.timbres if not timbres.find(*t)], [])
    secs = song.length / 120
    t0 = time.perf_counter()
    st = Stream(data, timbres, RATE)
    out = array.array("h")
    while not st.finished and len(out) < RATE * 90:
        out.extend(st.render(RATE // 2))
    took = time.perf_counter() - t0
    ratios.append(took / max(0.1, len(out) / RATE))
    peak = max(abs(min(out)), max(out)) if out else 0
    expect(f"{res.name(num):7} plays ({secs:.1f}s of notes)", (2 <= secs <= 60, peak > 1000,
                                                            secs - 1 <= len(out) / RATE <= secs + 6), (True, True, True))
    if res.name(num) == "FORAD":
        with wave.open(str(Path(OUT) / "eob3_FORAD.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(out.tobytes())
print(f"   render time / play time: max {max(ratios):.2f}, mean {sum(ratios) / len(ratios):.2f}")
expect("renders faster than it plays", max(ratios) < 1.0, True)

# the looping one (character creation, E3-6) keeps going
chge = res.entry(res.find("CHGEA")).data
st = Stream(chge, timbres, RATE)
n = 0
while n < RATE * 40 and not st.finished:
    n += len(st.render(RATE))
expect("a FOR(0) loop keeps playing", (st.finished, n >= RATE * 40), (False, True))

print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
