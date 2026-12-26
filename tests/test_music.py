"""Replacement music (our addition, music.py): which file each cue and
level gets (case-insensitive names, "intro" for the intro's parts,
"dungeon" for levels without their own, the first folder winning), a
track asked for again goes on, our own "menu" cue changes nothing when
there's no file, music off and on again resumes, an unplayable file is
given up on."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import os
import shutil
import sys
sys.path.insert(0, SRC)
import music as M

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


root = os.path.join(OUT, "music_dirs")
shutil.rmtree(root, ignore_errors=True)
a, b = os.path.join(root, "a"), os.path.join(root, "b")
for d, names in ((a, ("Intro.opus", "Level01.OPUS", "dungeon.ogg", "notes.txt")),
                 (b, ("intro.mp3", "chargen.flac", "level7.opus", "finale.wav"))):
    os.makedirs(os.path.join(d, "music"))
    for n in names:
        open(os.path.join(d, "music", n), "wb").close()

files = M.MusicFiles([a, b, os.path.join(root, "missing")])
name = lambda what: (what[0].name, what[1]) if what else None
expect("found (not the .txt)", sorted(files.files), ["chargen", "dungeon", "finale", "intro", "level01", "level7"])
expect("first folder wins", files.files["intro"].name, "Intro.opus")
expect("title -> intro, once", name(files.for_cue("title")), ("Intro.opus", 0))
expect("waterdeep -> intro", name(files.for_cue("waterdeep")), ("Intro.opus", 0))
expect("chargen loops", name(files.for_cue("chargen")), ("chargen.flac", -1))
expect("finale", name(files.for_cue("finale")), ("finale.wav", 0))
expect("menu: none", files.for_cue("menu"), None)
expect("level 1: its own", name(files.for_level(1)), ("Level01.OPUS", -1))
expect("level 7: 'level7' works", name(files.for_level(7)), ("level7.opus", -1))
expect("level 4: dungeon", name(files.for_level(4)), ("dungeon.ogg", -1))
expect("no folders: nothing", bool(M.MusicFiles([])), False)


class FakeMusic:
    def __init__(self):
        self.log, self.busy, self.fail = [], False, set()

    def load(self, path):
        if os.path.basename(path) in self.fail:
            raise RuntimeError("unsupported")
        self.log.append(("load", os.path.basename(path)))

    def play(self, loops, start, fade):
        self.log.append(("play", loops, fade))
        self.busy = True

    def stop(self):
        self.log.append(("stop",))
        self.busy = False

    def get_busy(self):
        return self.busy

    def set_volume(self, v):
        self.vol = v


class FakePygame:
    class mixer:
        music = FakeMusic()


pg = FakePygame()
jb = M.Jukebox(files, pg)
mus = pg.mixer.music
jb.play(files.for_cue("title"))
jb.play(files.for_cue("story"))
expect("the intro once, then goes on", mus.log, [("load", "Intro.opus"), ("play", 0, M.FADE_MS)])
jb.play(files.for_level(2))
jb.play(files.for_level(3))
expect("levels sharing 'dungeon': loaded once", [e for e in mus.log if e[0] == "load"][-1:],
       [("load", "dungeon.ogg")])
expect("... looping", mus.log[-1], ("play", -1, M.FADE_MS))
jb.set_enabled(False)
expect("music off: stopped", (mus.busy, jb.playing), (False, None))
jb.play(files.for_level(1))
expect("asked for while off: nothing plays", mus.busy, False)
jb.set_enabled(True)
expect("on again: the last asked for", (jb.playing.name, mus.busy), ("Level01.OPUS", True))
mus.fail.add("chargen.flac")
expect("a file that won't play: False", jb.play(files.for_cue("chargen")), False)
n = len(mus.log)
jb.play(files.for_cue("chargen"))
expect("... not tried again", len(mus.log), n)
jb.stop()
expect("stop", (mus.busy, jb.playing, jb.wanted), (False, None, None))
jb.set_volume(0.4)
jb.play(files.for_level(1))
expect("the volume, also after a new track", mus.vol, 0.4)

# The player's cues (audio.Player.song) with a jukebox: a cue with a file
# takes it; our "menu" with none leaves the music be.
import audio


class P(audio.Player):
    def __init__(self):                       # (no mixer: just what song() needs)
        self.backend, self.music, self.music_enabled, self.sound_set = "adlib", None, True, "intro"
        self.jukebox = M.Jukebox(files, pg)
        self.played = []

    def play_music(self, *what):
        self.played.append(what)

    def stop_music(self, replacement=True):
        if replacement:
            self.jukebox.stop()

    def play_sfx(self, *a):
        self.played.append(("sfx",) + a)


p = P()
p.song("title")
expect("title: the file, not the original", (p.jukebox.playing.name, p.played), ("Intro.opus", []))
p.song("menu")
expect("menu with no file: the intro goes on", p.jukebox.playing.name, "Intro.opus")
p.jukebox.files = M.MusicFiles([b])
p.jukebox.bad.clear()
p.song("story")
expect("story: intro.mp3", p.jukebox.playing.name, "intro.mp3")
p.jukebox.files = M.MusicFiles([])
p.song("chargen")
expect("no file for a cue: the original's music", (p.jukebox.playing, p.played), (None, [("ADLIB.DAT", 20, True)]))

# --- Xanathar's fight: level 12's music, then the boss music once he's had his say ----------------
boss_dir = os.path.join(root, "c")
os.makedirs(os.path.join(boss_dir, "music"))
for n in ("level12.opus", "Boss.ogg", "dungeon.opus"):
    open(os.path.join(boss_dir, "music", n), "wb").close()
bf = M.MusicFiles([boss_dir])
expect("level 12", name(bf.for_level(12)), ("level12.opus", -1))
expect("level 12, the fight on", name(bf.for_level(12, True)), ("Boss.ogg", -1))
expect("no boss file: level 12's goes on", name(files.for_level(12, True)), ("dungeon.ogg", -1))
expect("'bossbattle' works too", "bossbattle" in M.BOSS_NAMES, True)

import npc
from game import Game, Player
from assets import load_level
asked = []
audio.level_music = lambda n, boss=False, block=None: asked.append((n, boss))
gx = Game(load_level(DATA, 12), Player(251 % 32, 251 // 32, 0), data_dir=DATA)
gx.monsters.monsters.clear()
expect("reaching level 12: its music", asked[-1], (12, False))
gx.run_script(251, 1)
for _ in range(300):
    if not isinstance(gx.camp, npc.NpcDialog):
        break
    gx.update(55)
    if not isinstance(gx.camp, npc.NpcDialog):
        break
    names_ = [b for b, _ in gx.camp.ctx.buttons]
    label = "MORE" if names_ == ["MORE"] else ("Attack" if "Attack" in names_ else None)
    for nm, (x, y, w, h) in gx.camp.ctx.buttons:
        if nm == label:
            gx.camp_event("click", (x + 3, y + 3))
            break
expect("Xanathar's had his say: the boss music", asked[-1], (12, True))
gx.flags[17] |= 1 << 12                       # (he's dead)
gx.update_music()
expect("he's dead: not the fight any more", asked[-1], (12, False))
gx.ending = True
n = len(asked)
gx.update_music()
expect("the ending: left alone (the finale's music)", len(asked), n)
g13 = Game(load_level(DATA, 11), Player(10, 15, 0), data_dir=DATA)
g13.flags[17] |= npc.F_XANATHAR_MET
g13.update_music()
expect("the flag on another level: no boss music", asked[-1], (11, False))
import importlib
importlib.reload(audio)

# --- Preferences > Music volume ----------------------------------------------------------------
import camp
import gamepad
from game import Game, Player
from assets import load_level


class Vol:                                    # (a player that only keeps the volume)
    music_volume = 1.0
    jukebox = None
    amiga = None
    backend = "adlib"

    def set_music_volume(self, v):
        self.music_volume = v

    def __getattr__(self, name):              # (anything else the game asks of it: nothing)
        return lambda *a, **k: None


saved = []
audio.save_settings = lambda **kw: saved.append(kw)
audio._player = Vol()
g = Game(load_level(DATA, 1), Player(10, 15, 0), data_dir=DATA)
g.monsters.monsters.clear()
g.open_camp()
for _ in range(3):
    g.update(55)
prefs = next(b for b in g.camp.view.buttons if b.label == "Preferences")
g.camp_event("click", (prefs.rect[0] + 5, prefs.rect[1] + 5))
for _ in range(3):
    g.update(55)
labels = [b.label for b in g.camp.view.buttons]
expect("Preferences: the volume under the tunes", labels[:3], ["Tunes are ON", "Music volume: 100%", "Sounds are ON"])
vb = g.camp.view.buttons[1]
g.camp_event("rclick", (vb.rect[0] + 5, vb.rect[1] + 5))
expect("right click: softer", (audio.music_volume(), g.camp.view.buttons[1].label), (90, "Music volume: 90%"))
expect("... kept for next time", saved[-1], {"music_volume": 90})
expect("... the menu stays on it", g.camp.view.highlight, 1)
g.camp_event("key", key="left")
g.camp_event("key", key="left")
expect("left twice: 70%", audio.music_volume(), 70)
g.camp_event("key", key="right")
expect("right: 80%", audio.music_volume(), 80)
gamepad.apply(g, ("dpad", "left"))
expect("pad D-pad left: 70%", audio.music_volume(), 70)
audio._player.music_volume = 1.0
g.camp_event("click", (vb.rect[0] + 5, vb.rect[1] + 5))
expect("click at 100%: round to 0", audio.music_volume(), 0)
g.camp_event("key", key="left")
expect("left at 0%: round to 100", audio.music_volume(), 100)
g.camp_event("key", key="down")
g.camp_event("key", key="enter")
expect("the other entries still work: Sounds off", g.pref_sounds, False)
audio._player = None
sys.exit(1 if fails else 0)
