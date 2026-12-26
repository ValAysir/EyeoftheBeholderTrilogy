"""Check adlib.py + opl.py against ScummVM's own AdLib driver and MAME's OPL
(compiled from adlib/): register writes and samples, track by track.

    g++ -O2 -w -std=c++11 adlib/main.cpp -o adlib/harness      (once)
    EOB_DATA=path/to/EYE python compare_adlib.py ADLIB.DAT 1,2,3 400
"""
import array, os, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
SRC = HERE.parent.parent
sys.path.insert(0, str(SRC))
import adlib, opl
from assets import read_game_file
H = HERE / "adlib"


def run_py(data, track, vol, cbs, rate):
    chip = opl.OPL(rate)
    regs, tick = [], [0]

    class Rec:
        def write(self, r, v):
            regs.append((tick[0], r, v)); chip.write(r, v)
    drv = adlib.AdLibDriver(Rec(), data)
    drv.play_track(track, vol)
    out, acc = [], 0
    for t in range(cbs):
        tick[0] = t
        drv.callback()
        acc += rate; c = acc // 72; acc -= c * 72
        out += chip.render(c)
    return regs, out


def run_c(path, track, vol, cbs, rate):
    subprocess.run([str(H / "harness"), str(path), str(track), str(vol), str(cbs), str(rate),
                    str(H / "o.raw"), str(H / "o.txt")], check=True)
    regs = [tuple(int(x, 16) if i else int(x) for i, x in enumerate(l.split())) for l in open(H / "o.txt")]
    a = array.array("h"); a.frombytes((H / "o.raw").read_bytes())
    return regs, list(a)


if __name__ == "__main__":
    dat = sys.argv[1]; tracks = [int(x) for x in sys.argv[2].split(",")]
    cbs = int(sys.argv[3]) if len(sys.argv) > 3 else 400
    data = bytes(read_game_file(os.environ["EOB_DATA"], dat))
    (H / dat).write_bytes(data)
    for tr in tracks:
        pr, po = run_py(data, tr, 255, cbs, 22050)
        cr, co = run_c(H / dat, tr, 255, cbs, 22050)
        diff = sum(1 for a, b in zip(po, co) if a != b)
        print(f"{dat} track {tr}: registers {'same' if pr == cr else 'DIFFER'}, samples differing: {diff} of {len(co)}")
