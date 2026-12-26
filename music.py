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

"""
music.py - Replacement music for the enhanced version (our addition).

Music files in a "music" folder inside the hi-res folders take the place
of the original's music, and give the dungeon music (EOB1 has none
there). Opus, Ogg Vorbis, MP3, FLAC or WAV; names are case-insensitive:

    music/title      the title screen (and the start of the intro)
    music/story      the intro's story (Waterdeep, the Lords' message)
    music/credits    the intro's credits
    music/waterdeep  the intro's flight over the city
    music/intro      any of those four that has no file of its own - one
                     track for the whole intro keeps playing through it
    music/menu       the main menu (else whatever's playing goes on)
    music/chargen    character creation (loops)
    music/level01 ... music/level12   each dungeon level (loops; "level1"
                     works too)
    music/dungeon    any level without its own file (loops)
    music/boss       the fight with Xanathar, from when he's had his say
                     until he dies (loops; "bossbattle" and "xanathar" work
                     too) - without
                     it, level 12's music goes on
    music/finale     the ending (also "ending")
    music/encounter_<name>   (EOB2) an encounter's melody, by its name in the
                     Amiga's .OUT files ("encounter_insal", "encounter_2guards"),
                     played in its place; the music pauses while it plays,
                     as it does for the original's melodies (audio.py)

A cue with no file plays the original's music for it, as before (and a
level with none is silent, as in the original). A track that's asked for
again while it plays just goes on - moving between levels that share
"dungeon", or through the intro on one "intro" file. Tracks fade in.

Files: the first hi-res folder that has a name wins (as for pictures).
Choosing (MusicFiles) is pure Python; playing (Jukebox) uses Pygame's
streaming music player.
"""

from __future__ import annotations

from pathlib import Path

EXTENSIONS = (".opus", ".ogg", ".mp3", ".flac", ".wav")
FOLDER = "music"
FADE_MS = 600

# cue -> the names to look for, in order
CUE_NAMES = {
    "title": ("title", "intro"), "story": ("story", "intro"), "credits": ("credits", "intro"),
    "waterdeep": ("waterdeep", "intro"), "menu": ("menu",), "chargen": ("chargen",),
    "finale": ("finale", "ending"),
    "endcredits": ("endcredits", "finale", "ending"),     # (trilogy build) EOB2's credits after its finale
}
OWN_CUES = ("menu", "camp")         # our own cues: no file, nothing changes (the camp: Sega CD's music)
LOOPING = ("menu", "chargen")        # (and the levels)


BOSS_NAMES = ("boss", "bossbattle", "xanathar")


def level_names(number: int) -> tuple:
    return (f"level{number:02d}", f"level{number}", "dungeon")


class MusicFiles:
    """The music files found in some folders (each folder's "music" folder)."""

    def __init__(self, dirs=()):
        self.files: dict[str, Path] = {}
        for d in dirs:
            folder = Path(d) / FOLDER
            if not folder.is_dir():
                continue
            for p in sorted(folder.iterdir()):
                if p.is_file() and p.suffix.lower() in EXTENSIONS:
                    self.files.setdefault(p.stem.lower(), p)

    def __bool__(self):
        return bool(self.files)

    def find(self, names) -> Path | None:
        for n in names:
            p = self.files.get(n.lower())
            if p is not None:
                return p
        return None

    def for_cue(self, cue: str):
        """(file, loops) for a cue, or None."""
        p = self.find(CUE_NAMES.get(cue, (cue,)))
        return (p, -1 if cue in LOOPING else 0) if p is not None else None

    def for_level(self, number: int, boss: bool = False, block: int | None = None):
        """(file, loops) for a level - the boss fight's music while it's on
        (if there's a file for it) - or None. (`block`: where the party is - Sega CD's music, segacd.py)"""
        p = self.find(BOSS_NAMES) if boss else None
        if p is None:
            p = self.find(level_names(number))
        return (p, -1) if p is not None else None


class Jukebox:
    """Plays the files through pygame.mixer.music (streamed)."""

    def __init__(self, files: MusicFiles, pygame=None):
        if pygame is None:
            import pygame
        self.pg = pygame
        self.files = files
        self.playing: Path | None = None
        self.wanted = None             # (file, loops) last asked for (to resume when music's turned back on)
        self.enabled = True
        self.bad: set = set()
        self.volume = 1.0              # 0..1 (the preferences' music volume)

    def set_volume(self, volume: float) -> None:
        self.volume = volume
        try:
            self.pg.mixer.music.set_volume(volume)
        except Exception:
            pass

    def play(self, what) -> bool:
        """Play (file, loops) - or go on if it's what's playing. False if it can't."""
        self.wanted = what
        path, loops = what
        if not self.enabled:
            return True
        if path in self.bad:
            return False
        music = self.pg.mixer.music
        if path == self.playing and music.get_busy():
            return True
        try:
            if hasattr(path, "open_stream"):          # (a Sega CD track, segacd.py: a WAV stream)
                music.load(path.open_stream(), "wav")
            else:
                music.load(str(path))
            music.play(loops, 0.0, FADE_MS)
        except Exception as exc:
            print(f"[music] can't play {path}: {exc}")
            self.bad.add(path)
            self.stop()
            self.wanted = what
            return False
        self.playing = path
        self.set_volume(self.volume)
        return True

    def stop(self) -> None:
        self.wanted = None
        try:
            self.pg.mixer.music.stop()
        except Exception:
            pass
        self.playing = None

    def set_enabled(self, on: bool) -> None:
        self.enabled = on
        if not on:
            wanted = self.wanted
            self.stop()
            self.wanted = wanted
        elif self.wanted is not None:
            self.play(self.wanted)
