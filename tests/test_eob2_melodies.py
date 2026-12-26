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


"""(trilogy build) Step 78: EOB2's encounter melodies (sounds 52-67, each level group's
own) pause the music while they play, and a music file "encounter_<name>" plays in place
of one. Skips without EOB2_DATA."""
from _env import SRC, DATA2, STUBS  # (paths: see _env.py)
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, STUBS + "/mockpg")
sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


if not DATA2:
    print("skip: EOB2_DATA not set")
    sys.exit(0)


def main():
    global fails

    import pygame.mixer as MX
    import games
    import amiga

    # 1. Which melody is in which slot: snd_loadAmigaSounds' walk through the extra map
    expect("EOB1: no encounter melodies", amiga.encounter_melodies(games.REGISTRY["eob1"].tables.AMIGA, 1), {})
    T2 = games.REGISTRY["eob2"].tables.AMIGA
    expect("EOB2 levels 1-3: the city's (the 'x' slot left out)", amiga.encounter_melodies(T2, 1),
           {52: "2Guards", 53: "Calandra", 54: "Dream", 55: "Dwarf", 56: "GrdInsal", 57: "Insal", 59: "Kheban"})
    expect("... level 3 the same group", amiga.encounter_melodies(T2, 3), amiga.encounter_melodies(T2, 1))
    expect("level 16: the last group's", amiga.encounter_melodies(T2, 16)[58], "DyingMan")

    # 1b. The Amiga's themes render whole: as the song player plays them, not their first note
    #     (render_effect starting a song as bank.link does: prepare, the driver at its tempo)
    from assets import read_amiga_file
    games.select("eob2")
    snd = amiga.AmigaSound(lambda n: read_amiga_file(DATA2, n))
    snd.select_set("ingame")
    snd.load_level(1, 0)
    for name in ("2guards", "insal"):
        res = next(r for r in snd.bank.storage if r.kind == amiga.TYPE_SMUS and r.name.lower().startswith(name))
        mono = amiga.render_effect(res, 60.0)
        player = amiga.SongPlayer([d for d in snd.files.values() if d], res.name)
        frames = 0
        while (chunk := player.next_chunk(0.5)) is not None and frames < 60 * 44100:
            frames += len(chunk) // 2
        expect(f"theme {name}: as long as the song player's (within its trimmed tail)",
               abs(len(mono) - frames) < 44100, True)
        expect(f"... and more than a note (over 3 s)", len(mono) > 3 * 44100, True)

    # 2. In play: the music pauses while a melody sounds, then goes on
    games.select("eob2")
    import audio
    import music
    import assets
    from game import Game, find_start


    class Clock:
        t = 1000.0

        def monotonic(self):
            return self.t

        def sleep(self, s):
            self.t += s


    clock = Clock()
    audio.time = clock
    assert audio.init(DATA2)
    P = audio._player
    level = assets.load_level(DATA2, 1, 0)
    g = Game(level, find_start(level, 1), data_dir=DATA2)
    audio.select_set("ingame")

    folder = Path(tempfile.mkdtemp()) / "music"
    folder.mkdir()
    (folder / "level01.ogg").write_bytes(b"")
    P.use_music_files([folder.parent])
    P.level_music(1)
    expect("the level's music plays", MX.music.get_busy(), True)


    def melody(track, backend):
        audio.set_backend(backend)
        P.level_music(1)                            # (changing the sound stops the music)
        MX.LOG.clear()
        audio.play(track)
        return [e for e in MX.LOG if e[0] in ("music.pause", "music.unpause", "pause", "unpause")]


    for backend in ("adlib", "amiga") if audio.amiga_available() else ("adlib",):
        expect(f"{backend}: Insal's melody (57) pauses the music", melody(57, backend), [("music.pause",), ("pause", 10)])
        expect("... still paused a moment later", (clock.sleep(0.5), audio.update(), MX.music.get_busy())[2], False)
        clock.sleep(60)                             # (the Amiga's Insal theme runs 38 s)
        MX.LOG.clear()
        audio.update()
        expect("... and goes on when it's over", (MX.LOG[:2], MX.music.get_busy()),
               ([("music.unpause",), ("unpause", 10)], True))
        expect(f"{backend}: a door (3) leaves the music alone", melody(3, backend), [])

    # 2b. While the encounter is on screen the music waits, however short the melody
    P.level_music(1)
    audio.play(57)
    audio.hold_music(True)                      # (the game: a conversation is open)
    clock.sleep(120)
    MX.LOG.clear()
    audio.update()
    expect("the melody over, the conversation still open: the music still waits", ("music.unpause",) in MX.LOG, False)
    audio.hold_music(False)
    audio.update()
    expect("... the conversation closed: it goes on", ("music.unpause",) in MX.LOG, True)
    audio.hold_music(True)
    MX.LOG.clear()
    audio.update()
    expect("a conversation without a melody leaves the music playing", ("music.pause",) in MX.LOG, False)
    audio.hold_music(False)

    # 3. A music file "encounter_insal" plays in its place (on the free channel, 11)
    audio.set_backend("adlib")
    (folder / "encounter_Insal.ogg").write_bytes(b"")
    P.use_music_files([folder.parent])
    P.level_music(1)
    MX.LOG.clear()
    audio.play(57)
    plays = [e for e in MX.LOG if e[0] == "play"]
    expect("the file plays, not the original", [(e[1], e[2]) for e in plays], [(11, 2.0)])
    expect("... the music paused", ("music.pause",) in MX.LOG, True)
    clock.sleep(1.0)
    MX.LOG.clear()
    audio.update()
    expect("... for the file's length (2 s)", ("music.unpause",) in MX.LOG, False)
    clock.sleep(1.5)
    audio.update()
    expect("... then on again", ("music.unpause",) in MX.LOG, True)

    # 4. Sounds stopped (a new game, the menu): the melody's file stops and the music waits no more
    P.level_music(1)
    audio.play(57)
    MX.LOG.clear()
    P.stop_sfx()
    expect("stopping the sounds ends the pause", (("music.unpause",) in MX.LOG, P.music_paused_until), (True, 0.0))

    print("FAILED:", fails) if fails else print("all ok")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":                     # (the sound renderer's processes import this file)
    main()
