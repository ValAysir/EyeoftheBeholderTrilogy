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

"""(trilogy build) Step E10b: EOB2's Amiga sound - the per-game tables, the
level sounds, monster sounds, menu / character creation, and EOB1's Amiga
sound unchanged. The EOB2 parts skip without EOB2_DATA (and its amiga folder)."""
from _env import SRC, DATA, OUT, DATA2  # (paths: see _env.py)
import os
import sys

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if ok or len(repr(got)) < 300 else repr(got)[:300], "" if ok else f"(wanted {want!r})"[:400])


import games
import amiga

AMIGA2 = os.path.join(DATA2, "amiga") if DATA2 else None
HAVE_AMIGA2 = bool(AMIGA2 and os.path.isfile(os.path.join(AMIGA2, "SFX1.CPS")))

# --- Task 1: per-game Amiga tables ---------------------------------------------------------------

# EOB1's tables as they were in amiga.py before E10b (pinned: they must not change).
EOB1_PIN = {'sound_map': ('', 'button', 'L1M1A', 'door', 'door', 'slam', 'button', 'button', 'transmute', 'eat', 'magica', 'throw', 'plate', 'passage', 'unlock', 'teleport', 'undead', 'pit', 'itemland', '', '', 'playhit', 'death', 'text', 'electric', 'dart', 'dart', 'unlock', 'bonus', 'bump', '', 'electric', 'playswing', 'hum', 'panel', 'explode', 'L10M2M', 'L10M2A', 'L4M1M', 'beastatk', 'L9M2M', 'L8M1A', 'L8M1M', 'L7M1A', 'L7M1M', 'L5M1A', 'L5M1M', 'flindatk', 'L3M2M', 'L4M1A', 'L8M2M', 'houndatk', 'scream', 'L6M1M', 'L3M1A', 'L3M1M', 'sloshsuck', 'L1M2M', 'flayeratk', '', 'rustatk', 'L9M1M', 'L10M1A', 'L10M1M', 'blade', 'L7M2M', 'blade', 'L2M2M', 'L12M2A', 'L12M2M', '', 'L11M1M', 'L11M1A', 'L2M1A', 'L2M1M', 'L1M1M', 'button', '', 'drop', 'text', 'magicb', 'lock', '', '', '', 'Missile', '', 'burnhands', 'electric', 'fireball', '', 'magica', 'magica', 'magica', 'magicb', 'magicb', 'acid', 'magicb', 'fireball', 'acid', 'magica', 'magicb', 'magicb', 'undead', 'magica', 'magica', 'magica', 'magicb', 'cause', 'magicb', 'magicb', 'magica', 'magicb', 'magica', 'magica', 'magica', 'magica', 'cause', '', 'door'), 'level_sounds_1': ('', '', 'sloshsuck1', '', 'blade1', '', 'beastatk1', '', 'rustatk1', '', 'rustatk1', 'blade1', 'scream1', '', 'blade1', '', 'houndatk1', '', 'rustatk1', 'beastatk1', 'blade1', '', 'beastatk1', 'flayeratk1', '', ''), 'level_sounds_2': ('', '', 'move1', 'leechmov1', 'move21', '', 'move21', 'kuotoamov1', 'spidermov1', '', 'spidermov1', 'move21', 'move21', '', 'move1', 'move21', 'move1', 'spidermov1', 'move1', 'move21', 'mantismov1', 'move21', 'move21', '', 'move21', ''), 'sets': {'intro': ('INTRO1.CPS', 'INTRO2.CPS', 'INTRO4.CPS', 'INTRO5.CPS', 'NEWINTRO1.CPS', 'CHARGEN1.CPS'), 'ingame': ('SFX1.CPS', 'SFX2.CPS', 'SFX3.CPS', 'SFX4.CPS', 'HUM1.CPS'), 'finale': ('FINALE2.CPS', 'FINALE1.CPS', 'FINALE.CPS')}, 'songs': {('intro', 1): 'NEWINTRO1.SMUS', ('intro', 20): 'CHARGEN1.SMUS', ('finale', 0): 'FINALE.SMUS'}}
EOB1_FILES = ('BEASTATK1.CPS', 'BLADE1.CPS', 'CHARGEN1.CPS', 'FINALE.CPS', 'FINALE1.CPS', 'FINALE2.CPS', 'FLAYERATK1.CPS', 'HOUNDATK1.CPS', 'HUM1.CPS', 'INTRO1.CPS', 'INTRO2.CPS', 'INTRO4.CPS', 'INTRO5.CPS', 'KUOTOAMOV1.CPS', 'LEECHMOV1.CPS', 'LEVELSAM1.CPS', 'LEVELSAM10.CPS', 'LEVELSAM11.CPS', 'LEVELSAM12.CPS', 'LEVELSAM2.CPS', 'LEVELSAM3.CPS', 'LEVELSAM4.CPS', 'LEVELSAM5.CPS', 'LEVELSAM6.CPS', 'LEVELSAM7.CPS', 'LEVELSAM8.CPS', 'LEVELSAM9.CPS', 'MANTISMOV1.CPS', 'MOVE1.CPS', 'MOVE21.CPS', 'NEWINTRO1.CPS', 'RUSTATK1.CPS', 'SCREAM1.CPS', 'SFX1.CPS', 'SFX2.CPS', 'SFX3.CPS', 'SFX4.CPS', 'SLOSHSUCK1.CPS', 'SPIDERMOV1.CPS')

T1 = games.REGISTRY["eob1"].tables
A1 = getattr(T1, "AMIGA", None)
expect("EOB1's Amiga tables, moved unchanged",
       None if A1 is None else dict(sound_map=A1.sound_map, level_sounds_1=A1.level_sounds_1,
                                    level_sounds_2=A1.level_sounds_2, sets=A1.sets, songs=A1.songs),
       EOB1_PIN)
games.select("eob1")
expect("EOB1's Amiga files, unchanged", amiga.all_files(), EOB1_FILES)

A2 = getattr(games.REGISTRY["eob2"].tables, "AMIGA", None)
if A2 is None:
    expect("EOB2 has Amiga tables", None, "AmigaTables")
else:
    expect("EOB2's sound map: 120, slay living's magicb, no background sound",
           (len(A2.sound_map), A2.sound_map[72], A2.sound_map[27], A2.sound_map[28]), (120, "magicb", "", ""))
    expect("EOB2's sets (kEoB2SoundFiles*Amiga)", sorted(A2.sets), ["finale", "ingame", "intro"])
    expect("EOB2's in-game set (kEoB2SoundFilesIngameAmiga's order)", A2.sets["ingame"],
           ("OUTTAKES1.CPS", "OUTTAKES2.CPS", "SFX1.CPS", "SFX2.CPS", "SFX3.CPS", "SFX4.CPS", "OUTTAKES3.CPS"))
    expect("EOB2's songs (playTrack)", A2.songs,
           {("intro", 12): "INTRO1A.SMUS", ("intro", 13): "CHARGEN3.SMUS", ("intro", 14): "INTRO1B.SMUS",
            ("intro", 15): "INTRO1C.SMUS", ("finale", 1): "FINALE1B.SMUS", ("finale", 2): "FINALE1C.SMUS",
            ("finale", 3): "FINALE1D.SMUS"})
    expect("EOB2's monster patch: triples", (len(A2.monster_patch), len(A2.monster_patch) % 3), (60, 0))
    expect("EOB2's suffix, loader, horns", (A2.effect_suffix, A2.level_loader, A2.horn_sounds),
           (".SAM", "eob2", (0x40, 0x41, 0x42, 0x43)))
    games.select("eob2")
    files = amiga.all_files()
    expect("EOB2's Amiga files", ("SFX1.CPS" in files, "DUNG.OUT" in files, "LEVEL16A.SAM" in files,
                                  "LEVELSAM1.CPS" in files), (True, True, True, False))
    games.select("eob1")

# --- Task 2: EOB2's Amiga sound in play -----------------------------------------------------------

# The slots snd_loadAmigaSounds leaves, walking the levels in order (36-39: the monster sounds;
# 52-67: the NPC themes) - transcribed from darkmoon.cpp:621-700 over eob2_amiga.h.
EXPECTED_WALK = [
    ((1, 0), ('Walk2m', 'Walk2m', 'Blade', 'Blade'), ('2Guards', 'Calandra', 'Dream', 'Dwarf', 'GrdInsal', 'Insal', 'x', 'Kheban', '', '', '', '', '', '', '', '')),
    ((1, 1), ('Spiderm', '', 'Slosh', ''), ('2Guards', 'Calandra', 'Dream', 'Dwarf', 'GrdInsal', 'Insal', 'x', 'Kheban', '', '', '', '', '', '', '', '')),
    ((2, 0), ('Walk2m', 'Walk2m', 'Blade', 'Flind'), ('2Guards', 'Calandra', 'Dream', 'Dwarf', 'GrdInsal', 'Insal', 'x', 'Kheban', '', '', '', '', '', '', '', '')),
    ((3, 0), ('Leechm', 'Flapm', 'Rust', 'Claw'), ('2Guards', 'Calandra', 'Dream', 'Dwarf', 'GrdInsal', 'Insal', 'x', 'Kheban', '', '', '', '', '', '', '', '')),
    ((3, 1), ('Spiderm', '', 'Slosh', ''), ('2Guards', 'Calandra', 'Dream', 'Dwarf', 'GrdInsal', 'Insal', 'x', 'Kheban', '', '', '', '', '', '', '', '')),
    ((4, 0), ('Walk1m', 'Walk1m', 'Beast', 'Beast'), ('OldLady', 'MagicMth', 'Castle1', 'BdrTrick', '', '', '', '', '', '', '', '', '', '', '', '')),
    ((5, 0), ('Walk2m', 'Walk2m', 'Magick', 'Magick'), ('2Cleric', 'Calandra', '1Cleric', 'MagicMth', 'MagicMth', '2Clerics', '4WindDr', 'x', 'BloodDr', '', '', '', '', '', '', '')),
    ((6, 0), ('Walk2m', 'Walk2m', 'Flind', 'Flind'), ('2Cleric', 'Calandra', '1Cleric', 'MagicMth', 'MagicMth', '2Clerics', '4WindDr', 'x', 'BloodDr', '', '', '', '', '', '', '')),
    ((7, 0), ('Mantism', '', 'Blade', ''), ('Beholder', 'BdrTrick', 'MagicMth', 'DranSilv', 'MagicMth', '1Cleric', 'Mantis2', 'Priest', 'Kheban', 'Tanglor1', 'Tanglor2', '', '', '', '', '')),
    ((7, 1), ('Flapm', '', 'Spear', ''), ('Beholder', 'BdrTrick', 'MagicMth', 'DranSilv', 'MagicMth', '1Cleric', 'Mantis2', 'Priest', 'Kheban', 'Tanglor1', 'Tanglor2', '', '', '', '', '')),
    ((8, 0), ('Flapm', '', 'Growl', ''), ('Beholder', 'BdrTrick', 'MagicMth', 'DranSilv', 'MagicMth', '1Cleric', 'Mantis2', 'Priest', 'Kheban', 'Tanglor1', 'Tanglor2', '', '', '', '', '')),
    ((8, 1), ('Flapm', '', 'Growl', ''), ('Beholder', 'BdrTrick', 'MagicMth', 'DranSilv', 'MagicMth', '1Cleric', 'Mantis2', 'Priest', 'Kheban', 'Tanglor1', 'Tanglor2', '', '', '', '', '')),
    ((9, 0), ('', '', 'Magick', ''), ('Beholder', 'BdrTrick', 'MagicMth', 'DranSilv', 'MagicMth', '1Cleric', 'Mantis2', 'Priest', 'Kheban', 'Tanglor1', 'Tanglor2', '', '', '', '', '')),
    ((10, 0), ('', '', 'Magick', ''), ('MagicMth', 'MagicMth', 'Dran1Azr', 'x', 'x', 'FrostGt', 'FrostDed', 'Dran2Azr', 'Dran3Azr', 'BdrTrick', 'x', 'MagicMth', '', '', '', '')),
    ((11, 0), ('Walk1m', 'Walk1m', 'Magick', 'Beast'), ('MagicMth', 'MagicMth', 'Dran1Azr', 'x', 'x', 'FrostGt', 'FrostDed', 'Dran2Azr', 'Dran3Azr', 'BdrTrick', 'x', 'MagicMth', '', '', '', '')),
    ((11, 1), ('Walk1m', '', 'Claw', ''), ('MagicMth', 'MagicMth', 'Dran1Azr', 'x', 'x', 'FrostGt', 'FrostDed', 'Dran2Azr', 'Dran3Azr', 'BdrTrick', 'x', 'MagicMth', '', '', '', '')),
    ((12, 0), ('Walk1m', '', 'Claw', ''), ('MagicMth', 'MagicMth', 'Dran1Azr', 'x', 'x', 'FrostGt', 'FrostDed', 'Dran2Azr', 'Dran3Azr', 'BdrTrick', 'x', 'MagicMth', '', '', '', '')),
    ((13, 0), ('', 'Walk2m', 'Claw', 'Magick'), ('MagicMth', 'MagicMth', 'Dran1Azr', 'x', 'x', 'FrostGt', 'FrostDed', 'Dran2Azr', 'Dran3Azr', 'BdrTrick', 'x', 'MagicMth', '', '', '', '')),
    ((14, 0), ('Walk3m', 'Walk3m', 'Punch', 'Punch'), ('MagicMth', 'MagicMth', 'Dran1Azr', 'x', 'x', 'FrostGt', 'FrostDed', 'Dran2Azr', 'Dran3Azr', 'BdrTrick', 'x', 'MagicMth', '', '', '', '')),
    ((15, 0), ('Walk1m', 'Walk2m', 'Hound', ''), ('Dran1Crm', 'Dran2Crm', 'Dran3Crm', 'Dran4Crm', 'DranDrag', 'EndTheme', 'DyingMan', 'Insal', 'Ojel', 'StoneGt', 'Implode', 'x', '', '', '', '')),
    ((16, 0), ('Walk1m', 'Walk2m', 'Spear', 'Flayer'), ('Dran1Crm', 'Dran2Crm', 'Dran3Crm', 'Dran4Crm', 'DranDrag', 'EndTheme', 'DyingMan', 'Insal', 'Ojel', 'StoneGt', 'Implode', 'x', '', '', '', '')),
    ((16, 1), ('Walk3m', 'Walk2m', 'Hound', ''), ('Dran1Crm', 'Dran2Crm', 'Dran3Crm', 'Dran4Crm', 'DranDrag', 'EndTheme', 'DyingMan', 'Insal', 'Ojel', 'StoneGt', 'Implode', 'x', '', '', '', '')),
]
EXPECTED_FRESH = {
    (10, 0): ((10, 0), ('', '', '', ''), ('MagicMth', 'MagicMth', 'Dran1Azr', 'x', 'x', 'FrostGt', 'FrostDed', 'Dran2Azr', 'Dran3Azr', 'BdrTrick', 'x', 'MagicMth', '', '', '', '')),
    (8, 1): ((8, 1), ('', '', '', ''), ('Beholder', 'BdrTrick', 'MagicMth', 'DranSilv', 'MagicMth', '1Cleric', 'Mantis2', 'Priest', 'Kheban', 'Tanglor1', 'Tanglor2', '', '', '', '', '')),
    (16, 1): ((16, 1), ('Walk3m', 'Walk2m', 'Hound', ''), ('Dran1Crm', 'Dran2Crm', 'Dran3Crm', 'Dran4Crm', 'DranDrag', 'EndTheme', 'DyingMan', 'Insal', 'Ojel', 'StoneGt', 'Implode', 'x', '', '', '', '')),
}


def amiga_read(folder):
    def read(name):
        p = os.path.join(folder, name)
        return open(p, "rb").read() if os.path.exists(p) else None
    return read


if HAVE_AMIGA2:
    games.select("eob2")
    snd = amiga.AmigaSound(amiga_read(AMIGA2))
    snd.select_set("ingame")
    got = []
    for (level, sub), _m, _t in EXPECTED_WALK:
        snd.load_level(level, sub)
        s = snd.slots()
        got.append(((level, sub), tuple(s[36:40]), tuple(s[52:68])))
    expect("walking the levels: the Amiga's slots, as snd_loadAmigaSounds", got, EXPECTED_WALK)
    for key, want in EXPECTED_FRESH.items():
        fresh = amiga.AmigaSound(amiga_read(AMIGA2))
        fresh.select_set("ingame")
        fresh.load_level(*key)
        s = fresh.slots()
        expect(f"a save loaded straight into {key} (Review Focus 2)", (key, tuple(s[36:40]), tuple(s[52:68])), want)

    snd = amiga.AmigaSound(amiga_read(AMIGA2))
    snd.select_set("ingame")
    snd.load_level(2, 0)
    fx = snd.effect(72)
    expect("slay living's sound (magicb) plays", bool(fx), True)
    expect("the background sound (27) has none", snd.effect(27), None)
    expect("a monster's walk on level 2 (36, Walk2m)", bool(snd.effect(36, 1)), True)
    expect("an NPC theme on level 2 (53, Calandra) is a song", bool(snd.effect(53)), True)
    expect("sound 2 is the fade-out, not an effect", (snd.effect(2), snd.fades(2)), (None, True))

    # Review Focus 1: the option switched to Amiga in the middle of level 7's sub-level
    import audio
    import threading
    pl = object.__new__(audio.Player)
    pl.amiga = amiga.AmigaSound(amiga_read(AMIGA2))
    pl.backend, pl.sound_set, pl.level, pl.sub = "adlib", "ingame", 7, 1
    pl.amiga_sounds, pl.amiga_lock = {}, threading.Lock()
    pl._amiga_prerender = lambda todo: None
    pl.stop_music = lambda *a, **k: None
    pl.stop_sfx = lambda *a, **k: None
    pl.set_backend("amiga")
    s = pl.amiga.slots()
    expect("switching to Amiga on level 7's sub-level loads its sounds (Review Focus 1)",
           tuple(s[36:40]), EXPECTED_WALK[9][1])
else:
    print("skip: EOB2's Amiga level sounds (no", AMIGA2, ")")

# Review Focus 3: each game checks its own Amiga folder and its own files
import tempfile
with tempfile.TemporaryDirectory() as tmp:
    games.select("eob2")
    expect("EOB2 without its Amiga files: no Amiga option", amiga.AmigaSound.available(amiga_read(tmp)), False)
    import assets
    eob1_files = lambda n: assets.read_amiga_file(DATA, n)
    games.select("eob1")
    if amiga.AmigaSound.available(eob1_files):
        games.select("eob2")
        expect("EOB2 reading EOB1's Amiga files: no Amiga option (Review Focus 3)",
               amiga.AmigaSound.available(eob1_files), False)
    else:
        print("skip: EOB1's Amiga files aren't there")
games.select("eob1")

# --- Task 3: monster sounds on the Amiga option -----------------------------------------------------

import types
import audio


def monster(mtype, attack, move):
    return types.SimpleNamespace(type=mtype, kind=types.SimpleNamespace(sound_attack=attack, sound_move=move))


def host(level, sub=0):
    return types.SimpleNamespace(level_number=level, level=types.SimpleNamespace(sub=sub))


real_is_amiga = audio.is_amiga
try:
    games.select("eob2")
    audio.is_amiga = lambda: True
    guard = monster(0, 37, 36)                     # level 1's guard: DOS 37 / 36
    expect("Amiga: level 1's guard has the default 38 / 36",
           (audio.monster_sound(host(1), guard, True), audio.monster_sound(host(1), guard, False)), (38, 36))
    skel = monster(3, 43, 42)                      # level 2, type 3: patch 0x61 -> 0x27 / 0x24
    expect("Amiga: level 2's type 3 from the patch (39 / 36)",
           (audio.monster_sound(host(2), skel, True), audio.monster_sound(host(2), skel, False)), (39, 36))
    sub_m = monster(0, 39, 38)                     # level 9 sub 0 type 0: id 0x08 -> 0x27 / 0x25
    expect("Amiga: level 9's type 0 from the patch (39 / 37)",
           (audio.monster_sound(host(9), sub_m, True), audio.monster_sound(host(9), sub_m, False)), (39, 37))
    audio.is_amiga = lambda: False
    expect("AdLib: the DOS numbers", (audio.monster_sound(host(2), skel, True), audio.monster_sound(host(2), skel, False)),
           (43, 42))
    games.select("eob1")
    audio.is_amiga = lambda: True
    expect("EOB1 on the Amiga: its own numbers", audio.monster_sound(host(2), monster(0, 53, 41), True), 53)
finally:
    audio.is_amiga = real_is_amiga
    games.select("eob1")

# --- Task 4: the Amiga option outside play ------------------------------------------------------------

expect("the menu's Amiga set: EOB1 in-game (as before), EOB2 the intro's (mainMenu after seq_playIntro)",
       (games.REGISTRY["eob1"].tables.MENU_SOUND_SET, games.REGISTRY["eob2"].tables.MENU_SOUND_SET),
       ("ingame", "intro"))
expect("character creation's Amiga song: EOB1 20, EOB2 13",
       (games.REGISTRY["eob1"].tables.AMIGA.chargen_track, games.REGISTRY["eob2"].tables.AMIGA.chargen_track), (20, 13))
if HAVE_AMIGA2:
    games.select("eob2")
    snd = amiga.AmigaSound(amiga_read(AMIGA2))
    snd.select_set("intro")
    expect("EOB2's intro set: song 13 is CHARGEN3.SMUS", (snd.song_files(13) or (None, None))[1], "CHARGEN3.SMUS")
    expect("EOB2's intro set: sound 14 is TELEPORT.SAM", bool(snd.effect(14)), True)
    expect("EOB2's intro set: other sounds have none (in the original)", snd.effect(76), None)
    games.select("eob1")

# the fade (beginFadeOut: delay >> 3 driver ticks, 50 a second)
expect("beginFadeOut(60): 7 ticks, 140 ms", audio.fade_ms(60), 140)

# --- E10b final review: the finale's set, and the fades ----------------------------------------------

import threading
sets_seen = []
_real_select = audio.select_set
audio.select_set = lambda name: sets_seen.append(name)
try:
    if DATA2:
        import sequences
        import sequences_eob2 as S2
        games.select("eob2")
        hf = S2.Helper(sequences.SeqScreen(DATA2), "finale", lambda: True)
        party = [None] * 6
        for _ in S2.finale(hf.s, party, lambda c: None, skip=lambda: True, helper=hf):
            pass
        expect("the finale selects the finale's sound set first (selectAudioResourceSet(kMusicFinale))",
               sets_seen[:1], ["finale"])
        games.select("eob1")
finally:
    audio.select_set = _real_select


class _Snd:
    def __init__(self):
        self.volume = 1.0

    def set_volume(self, v):
        self.volume = v


class _Chan:
    def __init__(self):
        self.faded, self.queued = None, _Snd()

    def get_busy(self):
        return True

    def fadeout(self, ms):
        self.faded = ms

    def get_queue(self):
        return self.queued


pf = object.__new__(audio.Player)
pf.channels = [_Chan() for _ in range(audio.MUSIC_CHANNEL + 1)]
pf.music = None
pf.voice_end = [99.0] * 4
pf.fade_out(60)
expect("a fade reaches the NPC themes on the Amiga's voices too (beginFadeOut: every unit)",
       ([pf.channels[i].faded for i in range(4)], pf.voice_end), ([140] * 4, [0.0] * 4))
expect("... and the music's queued chunk is silenced (no burst after the fade)",
       (pf.channels[audio.MUSIC_CHANNEL].faded, pf.channels[audio.MUSIC_CHANNEL].queued.volume), (140, 0))

print(f"\n{fails} failed")
sys.exit(1 if fails else 0)
