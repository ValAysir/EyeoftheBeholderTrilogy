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
aesop.tracks3 - (our addition, as EOB1/2's) music files for EOB3: a track for each level, the
lich's fight, the Bhaalspawn's, a rest in camp and character creation.

The files are in hires/eob3/music (music.EXTENSIONS), named as the places are; a number in
front ("05. Guildhall Quarter.ogg") is only for their order. music.py's own names work too:
level01 ... level14 (EOB3's numbers: 3 is the graveyard), dungeon, boss, camp, chargen.

EOB3 itself has no music in the dungeon, only cues for its scenes: the level's track waits
while one is on, and goes on from there. A track asked for again while it plays goes on. They
go with the enhanced graphics, and keep to the music volume and the camp's "Turn Sounds Off".
"""
from __future__ import annotations

import re
from pathlib import Path

NAMES = {                                          # level -> its track's names
    1: ("Warriors Tomb 1", "Mausoleum 1"), 2: ("Warriors Tomb 2", "Mausoleum 2"),
    3: ("Burial Glen", "Graveyard"), 4: ("Forest Trail", "Forest"),
    5: ("Guildhall Quarter", "Guild Quarter", "Ruins"),
    6: ("Mages Guild 1",), 7: ("Mages Guild 2",), 8: ("Mages Guild 3",), 9: ("Mages Guild 4",),
    10: ("Temple Quarter Ruins", "Temple Quarter"),
    11: ("Temple of Lathander 1", "Temple 1"), 12: ("Temple of Lathander 2", "Temple 2"),
    13: ("Temple of Lathander 3", "Temple 3"), 14: ("Temple of Lathander 4", "Temple 4"),
}
LICH, BOSS, CAMP, CHARGEN = "lich", "boss", "camp", "chargen"
CUES = {LICH: ("Lich", "Acwellen"), BOSS: ("Bhaalspawn", "Dark God", "boss", "bossbattle"),
        CAMP: ("Camp",), CHARGEN: ("Character Creation", "chargen")}
# (a fight: its level, the level's object and byte that say it's begun, who it's with)
FIGHTS = ((LICH, 8, "magelvl3", "B:lich_encountered", "lich"),
          (BOSS, 14, "templvl4", "B:god_encountered", "big evil bad guy"))
AWAY = 20                                          # frames without a party (a game loading) before it stops


def plain(name: str) -> str:
    """A name to compare: "05. Guildhall Quarter" -> "guildhallquarter"."""
    return re.sub(r"[^a-z0-9]", "", re.sub(r"^\s*\d+\s*[.\-_)]+\s*", "", name.lower()))


def find(files: dict, names) -> Path | None:
    """The first of the names there's a file for (files: music.MusicFiles.files)."""
    by = {}
    for stem, path in files.items():
        by.setdefault(plain(stem), path)
    return next((by[plain(n)] for n in names if plain(n) in by), None)


class Tracks:
    def __init__(self, host, dirs) -> None:
        """`dirs`: the hi-res folders, EOB3's own first (none: no music files)."""
        import music
        self.host = host
        own = music.MusicFiles(dirs)
        self.box = music.Jukebox(own, host.pg)
        self.box.set_volume(host.music_percent / 100)
        self.levels = {n: find(own.files, names + music.level_names(n)) for n, names in NAMES.items()}
        self.cues = {cue: find(own.files, names) for cue, names in CUES.items()}
        if self.cues[CAMP] is None:                # (as before: EOB1's or EOB2's camp track)
            others = [Path(d).parent / g for g in ("eob1", "eob2") for d in dirs if Path(d).name.lower() == "eob3"]
            self.cues[CAMP] = find(music.MusicFiles(others).files, CUES[CAMP])
        self.held = False                          # one of EOB3's own cues is on
        self._away = 0

    def __bool__(self) -> bool:
        return any(self.levels.values()) or any(self.cues.values())

    def _ready(self) -> bool:
        return bool(self.host.mixer_ok and self.host.music_percent > 0)

    # ---- what's due ----
    def fight(self, level: int):
        """LICH / BOSS while that fight is on, else None."""
        ob = self.host.runtime.objects
        for cue, at, cls, what, who in FIGHTS:
            if level != at or ob.lookup(level) < 0 or ob.class_of(level) != cls:
                continue
            k = ob.cls(cls)
            if ob.statics(level)[k.base + k.public[what]] and any(
                    ob.list[i] is not None and ob.class_of(i) == who for i in range(1000, min(2000, len(ob.list)))):
                return cue
        return None

    def due(self):
        """The file for where the party is, or None."""
        level = self.host._party()[0]
        cue = self.fight(level)
        return (self.cues[cue] if cue else None) or self.levels.get(level)

    def tick(self) -> None:
        """Each frame: the right track on."""
        h = self.host
        if not self._ready() or h.resting:
            return
        if h._party() is None:
            self._away += 1
            if self._away == AWAY:
                self.stop()
            return
        self._away = 0
        if not getattr(h.runtime, "sound_on", True):
            self.stop()
            return
        if h.music_cue is not None:                # (a scene of EOB3's with its own music: ours waits)
            self.hold(True)
            return
        if h.frames % 5 and self.box.playing is not None and not self.held:
            return
        path = self.due()
        if path is None or path in self.box.bad:
            self.stop()
            return
        if self.held and path == self.box.playing:
            self.hold(False)
            return
        self.held = False
        if path != self.box.playing or not h.pg.mixer.music.get_busy():
            self.box.play((path, -1))

    # ---- play, wait, stop ----
    def play(self, cue: str) -> bool:
        """A cue's own track (the camp, character creation). False: there's no file, or it can't play."""
        path = self.cues.get(cue)
        if path is None or not self._ready():
            return False
        self.held = False
        return self.box.play((path, -1))

    def hold(self, on: bool) -> None:
        if on == self.held or self.box.playing is None:
            return
        self.held = on
        music = self.host.pg.mixer.music
        music.pause() if on else music.unpause()

    def stop(self) -> None:
        if self.box.playing is not None:
            self.box.stop()
        self.held = False
