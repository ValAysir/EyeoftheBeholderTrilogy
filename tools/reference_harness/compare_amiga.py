"""Check amiga.py against ScummVM's AudioMaster2 driver and Paula (compiled from amiga/).

    g++ -O2 -w -std=c++11 -Iinc amiga/main.cpp -o amiga/harness   (run inside amiga/, once)
    EOB_DATA=path/to/EYE python compare_amiga.py [seconds]

Needs the Amiga sound files in the game folder."""
import sys, array, os, subprocess
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))
import amiga
import games
from assets import read_game_file
D = os.environ['EOB_DATA']
H = str(HERE / 'amiga') + '/'
def unpacked(names):
    paths = []
    for n in names:
        p = H + n + '.iff'; open(p, 'wb').write(amiga.unpack_container(bytes(read_game_file(D, n)))); paths.append(p)
    return paths
def ref(sound, files, secs):
    subprocess.run([H + 'harness', H + 'o.raw', str(secs), sound] + files, check=True)
    return array.array('h', open(H + 'o.raw', 'rb').read())
def compare(label, a, b):
    n = min(len(a), len(b)); a = a[:n]; b = b[:n]
    diff = [abs(x - y) for x, y in zip(a, b)]
    peak = max(max(map(abs, b)), 1)
    big = sum(1 for d in diff if d > peak * 0.02)
    print(f"{label}: {n//2} frames, ref peak {peak}, max diff {max(diff)}, mean diff {sum(diff)/n:.2f}, >2% of peak: {big}")
secs = float(sys.argv[1]) if len(sys.argv) > 1 else 20
for set_, song in (("intro", "NEWINTRO1.SMUS"), ("intro", "CHARGEN1.SMUS"), ("finale", "FINALE.SMUS")):
    names = games.T.AMIGA.sets[set_]
    files = unpacked(names)
    r = ref(song, files, secs)
    p = amiga.SongPlayer([open(f, 'rb').read() for f in files], song)
    out = []
    while len(out) < len(r):
        c = p.next_chunk(1.0)
        if c is None: break
        out += c
    compare(song, out, r)
# sound effects, as the harness plays them (on their own, ingame set + level 8)
names = list(games.T.AMIGA.sets["ingame"]) + ["SPIDERMOV1.CPS", "MOVE1.CPS", "HOUNDATK1.CPS", "LEVELSAM8.CPS"]
files = unpacked(names)
for nm in ("door1.SAM", "door3", "L8M1M2", "plate2", "L8M1A1", "teleport1", "Fireball2"):
    r = ref(nm, files, 2)
    bank = amiga.Bank(); [bank.load_file(open(f, 'rb').read()) for f in files]
    res = bank.get(nm, restart=False)
    drv = amiga.Driver(); res.playing = True; drv.bank.playing.append(res)
    out = drv.render(100, stereo=True)
    compare(nm, out, r)
