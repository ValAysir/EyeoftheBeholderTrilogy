from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys, time; sys.path.insert(0, (STUBS + '/mockpg')); sys.path.insert(0, SRC)
import pygame.mixer as MX
import audio
from game import Game, Player
from assets import load_level
D = DATA
assert audio.init(D)
print("backend", audio.backend(), "available", audio.amiga_available())
P = audio._player
# intro: credits starts the song, title / waterdeep change nothing
audio.select_set("intro")
audio.song("credits"); m1 = P.music
audio.song("title"); assert P.music is m1
audio.song("waterdeep"); assert P.music is m1
time.sleep(1.5)
for _ in range(10): audio.update(); time.sleep(0.1)
print("intro song chunks queued", [l for l in MX.LOG if l[1] == 10][:3])
audio.play(6)                               # (intro: no Amiga sound effects)
assert not [l for l in MX.LOG if l[0] == 'play' and l[1] < 4]
audio.song("chargen"); print("chargen set", P.sound_set, type(P.music).__name__)
audio.stop()
# in game
g = Game(load_level(D, 1), Player(10, 15, 0), data_dir=D)
audio.select_set("ingame")
print("level", P.level, "amiga level", P.amiga.level)
MX.LOG.clear()
audio.play(3)                               # door, full volume
audio.env_sound(g, 3, g.player.y * 32 + g.player.x + 2); audio.flush(g)   # 2 squares away
audio.env_sound(g, 75, g.player.y * 32 + g.player.x + 1); audio.flush(g)  # a kobold walking (L1M1M)
audio.play(2)                               # a kobold's attack (L1M1A)
audio.play(119)
print("plays", MX.LOG)
# change level -> level sounds swap
g.change_level(8, 400, 0)
print("level", P.level, "amiga level", P.amiga.level, "L8 attack", len(P.amiga.effect(41, 1) or []))
time.sleep(3)
print("prerendered", len(P.amiga.cache))
# switch to AdLib and back
audio.set_backend("adlib"); MX.LOG.clear(); audio.play(3); print("adlib play", MX.LOG)
audio.set_backend("amiga"); MX.LOG.clear(); audio.play(3); print("amiga play", MX.LOG)
# finale
audio.song("finale"); print("finale set", P.sound_set, type(P.music).__name__)
print("ok")
