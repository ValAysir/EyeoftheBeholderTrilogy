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

"""(trilogy build) Step E10a: EOB2's AdLib sound in play - each level's own
.ADL, the main menu's INTRO.ADL, character creation's song, the background
sounds - with EOB1's sound unchanged. The EOB2 part skips without EOB2_DATA."""
from _env import SRC, DATA, OUT, DATA2  # (paths: see _env.py)
import os
import sys

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


import audio
import games
import saveload
import assets as A
from game import Game, find_start

_real_load = audio.load_sound_file
loads = []


def counting_load(name, data_dir=None):
    loads.append(name)
    return _real_load(name, data_dir)


audio.load_sound_file = counting_load


def start(data_dir, number, sub=0):
    level = A.load_level(data_dir, number, sub)
    return Game(level, find_start(level, number), data_dir=data_dir)


def block_of(p):
    return p.y * 32 + p.x


def go(g, data_dir, number, sub=0):
    g.change_level(number, block_of(find_start(A.load_level(data_dir, number, sub), number)), None, sub=sub)


# --- Task 1: each level loads its own sound file -----------------------------------------------

if DATA2:
    games.select("eob2")
    _real_load("INTRO.ADL", DATA2)
    g = start(DATA2, 4)
    expect("after the intro, a game on level 4 has FOREST.ADL loaded", audio.current_sound_file(), "FOREST.ADL")
    go(g, DATA2, 1)
    expect("the stairs to level 1: CATACOMB.ADL", audio.current_sound_file(), "CATACOMB.ADL")
    go(g, DATA2, 16, 1)
    expect("level 16's sub-level: CRIMSON2.ADL", audio.current_sound_file(), "CRIMSON2.ADL")

    every = []
    for n in range(1, 17):
        for sub, info in enumerate(A.load_level_infos(DATA2, n)):
            go(g, DATA2, n, sub)
            every.append(audio.current_sound_file() == info.sound_file + ".ADL")
    expect("every level and sub-level loads its own file (22 of them)", (len(every), all(every)), (22, True))

    go(g, DATA2, 1)
    loads.clear()
    go(g, DATA2, 2)
    expect("level 1 -> 2 (both CATACOMB): nothing reloads", loads, [])

    _real_load("FINALE1.ADL", DATA2)
    orig = open(os.path.join(DATA2, "EOBDATA0.SAV"), "rb").read()
    gl = saveload.load_save(DATA2, orig)
    expect("loading the user's save (level 4) after the finale: FOREST.ADL", audio.current_sound_file(), "FOREST.ADL")

    lvl = A.load_level(DATA2, 5)
    lvl.info.sound_file = "NOSUCH"
    try:
        gn = Game(lvl, find_start(lvl, 5), data_dir=DATA2)
        for _ in range(50):
            gn.update(55)
        ran = ""
    except Exception as exc:
        ran = f"{type(exc).__name__}: {exc}"
    expect("a level whose sound file is missing: the file before stays, and it plays (Review Focus 1)",
           (audio.current_sound_file(), ran), ("FOREST.ADL", ""))

    order = []
    real_use, real_music = audio.use_sound_file, Game.update_music
    audio.use_sound_file = lambda *a, **k: (order.append("sound"), real_use(*a, **k))[1]
    Game.update_music = lambda self, *a, **k: (order.append("music"), real_music(self, *a, **k))[1]
    try:
        go(g, DATA2, 10)
    finally:
        audio.use_sound_file, Game.update_music = real_use, real_music
    expect("the level's file loads before the level's music starts (Review Focus 2)",
           order[:2], ["sound", "music"])
else:
    print("skip: EOB2's part (no EOB2_DATA)")

games.select("eob1")
_real_load("ADLIB.DAT", DATA)
loads.clear()
g1 = start(DATA, 1)
go(g1, DATA, 2)
expect("EOB1: ADLIB.DAT stays, with no load call", (audio.current_sound_file(), loads), ("ADLIB.DAT", []))

# --- Task 2: the main menu's file, character creation's song, the background sounds --------------

import random
import rules
import menus

T1, T2 = games.REGISTRY["eob1"].tables, games.REGISTRY["eob2"].tables
expect("the tables: menu file, character creation's song, background sounds and levels",
       [(T.MENU_SOUND_FILE, T.CHARGEN_SONG, T.AMBIENT_SOUNDS, T.AMBIENT_LEVELS) for T in (T1, T2)],
       [("", ("ADLIB.DAT", 20), (30,), (1, 2, 3)), ("INTRO.ADL", ("", 13), (27, 28), None)])

uses = []
real_use = audio.use_sound_file
audio.use_sound_file = lambda name, data_dir=None: (uses.append(name), real_use(name, data_dir))[1]


def ambient(g, ticks=20):
    heard = []
    real_env = audio.env_sound
    audio.env_sound = lambda game, track, block: heard.append(track)
    try:
        for _ in range(ticks):
            g.ambient_clock = 0
            g._ambient_sound(1)
    finally:
        audio.env_sound = real_env
    return heard


games.select("eob1")
expect("EOB1: character creation's song is ADLIB.DAT's 20", audio.chargen_song(), ("ADLIB.DAT", 20))
uses.clear()
menus.load_menu_sound(DATA)
expect("EOB1: the main menu loads no sound file", uses, [])
g1 = start(DATA, 1)
g1.rng.seed(7)
twin = random.Random()
twin.seed(7)
heard = ambient(g1)
for _ in range(20):
    rules.roll_dice(twin, 1, 10, 3)
    rules.roll_dice(twin, 1, 12, -1)
expect("EOB1 level 1: the background sound is 30, two dice a time (Review Focus 4)",
       (set(heard), len(heard), g1.rng.random() == twin.random()), ({30}, 20, True))
go(g1, DATA, 4)
expect("EOB1 level 4: no background sound", ambient(g1), [])

if DATA2:
    games.select("eob2")
    _real_load("FOREST.ADL", DATA2)
    expect("EOB2: character creation's song is track 13 of the file loaded", audio.chargen_song(), ("FOREST.ADL", 13))
    uses.clear()
    menus.load_menu_sound(DATA2)
    expect("EOB2: the main menu loads INTRO.ADL, and character creation's song is its 13 (Review Focus 3)",
           (uses, audio.current_sound_file(), audio.chargen_song()), (["INTRO.ADL"], "INTRO.ADL", ("INTRO.ADL", 13)))
    g2 = start(DATA2, 10)
    heard = ambient(g2)
    expect("EOB2 level 10: background sounds 27 and 28", (sorted(set(heard)), len(heard)), ([27, 28], 20))
audio.use_sound_file = real_use

# --- Task 3: every effect EOB2's play asks for, against each level's file ----------------------

# The fixed numbers in the play code (audio.play / here / env_sound; EOB1's finale's 20 aside).
FIXED = {2, 3, 4, 5, 6, 9, 10, 11, 18, 21, 22, 23, 26, 29, 31, 32, 35, 53, 55, 57, 79, 83, 85, 91,
         95, 98, 100, 103, 108}
# What each level's file lacks - every one a number ScummVM's EOB2 asks for there too (the
# background 27/28, Kheldran's 53/55/57, spell 56's 72, the monsters' own sounds), so the
# original plays nothing for them either (Review Focus 5).
LACKS = {4: [57, 72], 5: [72], 6: [72], 7: [27, 28], 8: [27, 28, 42, 43], 9: [27, 28, 46, 47],
         10: [27, 28], 11: [27, 28], 12: [27, 28], 13: [27, 28, 44], 14: [27, 28],
         15: [27, 28, 39, 53, 55, 57], 16: [27, 28, 42, 45, 57]}
if DATA2:
    from assets import read_game_file
    games.select("eob2")
    T = games.T
    asked = FIXED | {x for x in T.SPELL_SOUNDS if x > 0} | set(T.HORN_SOUNDS) | set(T.AMBIENT_SOUNDS)
    found = {}
    for n in range(1, 17):
        for info in A.load_level_infos(DATA2, n):
            data = read_game_file(DATA2, info.sound_file + ".ADL")
            mons = {x for p in info.monster_props.values() for x in (p.sound1, p.sound2) if x > 0}
            missing = {x for x in asked | mons if data[x] == 0xFF}
            if missing:
                found[n] = sorted(set(found.get(n, [])) | missing)
    expect("the effects each level's file lacks are only the original's own gaps", found, LACKS)
    intro = read_game_file(DATA2, "INTRO.ADL")
    expect("INTRO.ADL: song 13 is there; character creation's click (76) isn't, as in the original",
           (intro[13] != 0xFF, intro[76]), (True, 0xFF))

# --- Final review: a sound-file change doesn't stop the replacement music -----------------------

class _Jukebox:
    stops = 0

    def stop(self):
        self.stops += 1


class _Channel:
    def stop(self):
        pass


pl = object.__new__(audio.Player)          # (no mixer: only what load_sound_file touches)
pl.adlib_file, pl.files, pl.music, pl.jukebox = "ADLIB.DAT", {}, None, _Jukebox()
pl.channels = [_Channel() for _ in range(audio.MUSIC_CHANNEL + 1)]
pl.sfx, pl.busy_until = {}, [0.0] * 10
import threading
pl.sfx_lock = threading.Lock()
pl.load_sound_file("FOREST.ADL", b"\xff" * 300)
expect("loading another sound file leaves a replacement track playing (stairs 3 -> 4)",
       (pl.adlib_file, pl.jukebox.stops), ("FOREST.ADL", 0))

# --- E10b Task 6: every gap on both options is substituted, or one of the agreed quiet ones ----------

import types
import amiga
import script as S
from assets import read_game_file

# What the game can ask for, and where (the play code's fixed numbers - grep audio.play / here /
# env_sound / amiga_only in the EOB2 paths; the NPCs' on levels 1-2; the nightmare's 54 on
# level 3 (a rest); Kheldran's 56 anywhere (after a defeat)).
PLAY = {2, 3, 4, 5, 6, 9, 10, 11, 18, 21, 22, 23, 26, 29, 31, 32, 35, 56, 79, 83, 85, 95, 98, 100, 103, 108}
NPC = {53, 55, 57, 91}
AMIGA_ONLY = {98, 104}
CHARGEN = {76}


def anim_sounds(anims):
    return {c[1] for lst in anims for c in lst if c[0] == 6 and c[1] != 0xFF}


def script_sounds(info):
    data, out = bytes(info.script), set()
    for _blk, (_f, off) in info.triggers.items():
        ops, _err = S.walk(data, off, len(data))
        out |= {data[pos + 1] for pos, cmd, _d, _j in ops if cmd == -10}
    return out


def all_levels():
    for n in range(1, 17):
        for sub, info in enumerate(A.load_level_infos(DATA2, n)):
            yield n, sub, info


def asked(n, sub, info, option):
    from games import T
    s = PLAY | (NPC if n in (1, 2) else set()) | ({54} if n == 3 else set()) | script_sounds(info)
    s |= {x for x in T.SPELL_SOUNDS if x > 0} | set(T.AMBIENT_SOUNDS)
    s |= set(T.AMIGA.horn_sounds) | AMIGA_ONLY if option == "amiga" else set(T.HORN_SOUNDS)
    host = types.SimpleNamespace(level_number=n, level=types.SimpleNamespace(sub=sub))
    real = audio.is_amiga
    audio.is_amiga = lambda: option == "amiga"
    try:
        for k, p in info.monster_props.items():
            m = types.SimpleNamespace(type=k, kind=types.SimpleNamespace(sound_attack=p.sound1, sound_move=p.sound2))
            s |= {v for v in (audio.monster_sound(host, m, True), audio.monster_sound(host, m, False)) if v > 0}
    finally:
        audio.is_amiga = real
    return s


def amiga_read():
    folder = os.path.join(DATA2, "amiga")
    return lambda n: (open(os.path.join(folder, n), "rb").read() if os.path.exists(os.path.join(folder, n)) else None)


if DATA2:
    from games.eob2 import sequence_data as SD
    games.select("eob2")
    T2 = games.T
    INTRO = {11, 14} | anim_sounds(SD.INTRO_ANIM) | CHARGEN
    FINALE = {6, 7, 11, 12} | anim_sounds(SD.FINALE_ANIM)
    subs = T2.SOUND_SUBSTITUTES

    # AdLib: (loaded file, number) with no program -> substituted, or quiet
    open_gaps, bad_sources, played_anyway = [], [], []
    contexts = [(info.sound_file + ".ADL", asked(n, sub, info, "adlib")) for n, sub, info in all_levels()]
    contexts += [("INTRO.ADL", INTRO), ("FINALE1.ADL", FINALE)]
    for file, nums in contexts:
        data = read_game_file(DATA2, file)
        for x in sorted(nums):
            if not 0 < x < 120 or data[x] != 0xFF:
                continue
            got = audio.substitute("adlib", file, x)
            if x in T2.QUIET_GAPS:
                if got is not None:
                    open_gaps.append((file, x, "quiet, but substituted"))
            elif got is None:
                open_gaps.append((file, x))
    for (file, x), (sfile, sx) in subs["adlib"].items():
        if read_game_file(DATA2, sfile)[sx] == 0xFF:
            bad_sources.append((file, x, sfile, sx))
        if read_game_file(DATA2, file)[x] != 0xFF:
            played_anyway.append((file, x))
    expect("AdLib: every gap substituted, but the background sound (quiet)", sorted(set(open_gaps)), [])
    expect("AdLib: every substitute's source plays", bad_sources, [])
    expect("AdLib: no substitute stands in for a sound the original plays", played_anyway, [])

    if HAVE_AMIGA := os.path.isfile(os.path.join(DATA2, "amiga", "SFX1.CPS")):
        open_gaps, played_anyway = [], []
        snd = amiga.AmigaSound(amiga_read())
        snd.select_set("ingame")
        level_ctx = []
        for n, sub, info in all_levels():
            snd.load_level(n, sub)
            ctx = snd.context()
            slots = snd.slots()
            for x in sorted(asked(n, sub, info, "amiga")):
                if x == 0 or snd.fades(x) or 51 < x < 68 and x not in T2.AMIGA.horn_sounds:
                    continue                           # (the NPC themes: music, not gaps)
                if snd.effect(x):
                    if audio.substitute("amiga", ctx, x) is not None and (ctx, x) in subs["amiga"]:
                        played_anyway.append((ctx, x))
                    continue
                got = audio.substitute("amiga", ctx, x)
                if x in T2.QUIET_GAPS:
                    if got is not None:
                        open_gaps.append((ctx, x, "quiet, but substituted"))
                elif got == "":                        # (deliberately quiet: a floater with no sample)
                    continue
                elif got is None or not snd.named_effect(got):
                    open_gaps.append((ctx, x, got))
        for ctx, nums in (("intro", INTRO), ("finale", FINALE)):
            s2 = amiga.AmigaSound(amiga_read())
            s2.select_set(ctx)
            for x in sorted(nums):
                if s2.effect(x):
                    continue
                got = audio.substitute("amiga", ctx, x)
                if got is None or not s2.named_effect(got):
                    open_gaps.append((ctx, x, got))
        expect("Amiga: every gap substituted (and plays), but the background sound (quiet)", open_gaps, [])
        expect("Amiga: no substitute stands in for a sound the original plays", played_anyway, [])
        # the user, 2026-12-17: level 9's wisps, beholders and gas spores have no walk sample on the
        # Amiga (slots 36/37 are empty): silent, not the teleporter's bounce
        expect("Amiga: level 9's floaters (walk 36/37) stay silent",
               [(audio.substitute("amiga", "L9", n), snd.named_effect(audio.substitute("amiga", "L9", n) or "x"))
                for n in (36, 37)], [("", None)] * 2)

    # Review Focus 5: an AdLib substitute from another file
    import threading
    pl = object.__new__(audio.Player)
    pl.backend, pl.sounds_enabled, pl.data_dir = "adlib", True, DATA2
    pl.files, pl.sfx, pl.sfx_lock = {}, {}, threading.Lock()
    pl.busy_until, pl.busy_priority = [0.0] * 10, [0] * 10
    pl.music = "untouched"
    played = []

    class _Ch:
        def set_volume(self, v): pass
        def play(self, s): played.append(s)
    pl.channels = [_Ch() for _ in range(10)]
    pl._to_sound = lambda pcm, *a: ("sound", len(pcm))
    pl.pygame = types.SimpleNamespace(mixer=types.SimpleNamespace(Sound=tuple))
    pl.adlib_file = "FOREST.ADL"
    pl.files["FOREST.ADL"] = read_game_file(DATA2, "FOREST.ADL")
    pl.play_sfx(72)
    pl.play_sfx(72)
    expect("an AdLib substitute from CATACOMB.ADL: FOREST.ADL stays loaded, the music untouched, played twice "
           "from one render (Review Focus 5)",
           (pl.adlib_file, pl.music, len(played), len([k for k in pl.sfx if k != 72])), ("FOREST.ADL", "untouched", 2, 1))
    games.select("eob1")

# (after E12) The Amiga intro's substitutes follow what the PC intro's own sounds are (INTRO.ADL's
# numbers aren't the game's): 3-6 the storm's thunder (long low rumbles), 9 a drip (a short ping),
# 11 the crackle after a thunderclap (noise) - the user: "thunder, then the drip, then thunder".
games.select("eob2")
expect("Amiga intro: thunder, the drip, the crackle",
       [audio.substitute("amiga", "intro", n) for n in (3, 4, 5, 6, 9, 11)],
       ["explode", "explode", "explode", "explode", "text", "electric"])
games.select("eob1")

print(f"\n{fails} failed")
sys.exit(1 if fails else 0)
