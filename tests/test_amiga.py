from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys, time, wave, array; sys.path.insert(0, SRC)
import amiga
import games
from assets import read_game_file
D = DATA
OUT = (OUT + '/amiga/')
rf = lambda n: read_game_file(D, n)
def wav(name, samples, ch):
    w = wave.open(OUT + name, 'wb'); w.setnchannels(ch); w.setsampwidth(2); w.setframerate(44100)
    w.writeframes(array.array('h', samples).tobytes()); w.close()
snd = amiga.AmigaSound(rf)
print("available", amiga.AmigaSound.available(rf))
for set_, track, name in (("intro", 1, "newintro1"), ("intro", 20, "chargen1"), ("finale", 0, "finale")):
    snd.select_set(set_)
    files, song = snd.song_files(track)
    p = amiga.SongPlayer(files, song)
    t = time.time(); out = []; peak = 0
    while True:
        c = p.next_chunk(1.0)
        if c is None or len(out) > 44100 * 2 * 400: break
        out += c
    dur = len(out) / 88200
    print(f"{name}: {dur:.1f}s rendered in {time.time()-t:.1f}s, peak {max(map(abs, out))}, tempo {p.drv.tempo}")
    wav(name + ".wav", out, 2)
snd.select_set("ingame")
snd.load_level(1)
allfx = []
for tr in range(1, 120):
    for vol in (255, 1, 3):
        fx = snd.effect(tr, vol)
        if vol == 255:
            print(tr, games.T.AMIGA.sound_map[tr], None if fx is None else f"{len(fx)/44100:.2f}s peak {max(map(abs,fx)) if fx else 0}")
        if fx and vol == 255:
            allfx += fx + [0] * 4410
wav("effects_level1.wav", allfx, 1)
for lv in (3, 8, 10):
    snd.load_level(lv)
    print("level", lv, [(tr, games.T.AMIGA.sound_map[tr], round(len(snd.effect(tr, d) or [])/44100, 2)) for tr in range(36, 76) for d in (1,) if games.T.AMIGA.sound_map[tr].startswith(f"L{lv}M")])
