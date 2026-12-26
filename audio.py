# Eye of the Beholder clone in Python
# Copyright (C) 2026 The EOB Python clone authors
#
# Portions of this file are based on ScummVM's kyra engine
# (https://www.scummvm.org), Copyright (C) the ScummVM Team, licensed
# under the GNU General Public License version 3 or later.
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
audio.py - Music and sound effects, played through Pygame's mixer.

The sounds come from the original AdLib data (adlib.py runs the programs,
opl.py is the sound chip):

  * music is rendered as it plays, a second at a time, by a background
    thread, and queued on its own mixer channel: SOUND.DAT track 2 on the
    title screen, ADLIB.DAT track 20 in character creation (restarted when
    it ends, as the original does);
  * sound effects (ADLIB.DAT) are rendered once each by another background
    thread as the game starts, and played on the mixer channel of the
    AdLib voice they use. As in the driver, a new sound on a voice cuts off
    the one there unless that one has a higher priority.

Volume works as the original's: a quieter sound effect (one further away)
gets its level raised by the amount the driver would add, and its priority
lowered.

"Environmental" sounds (monsters, doors, explosions) go through
env_sound(), which follows snd_processEnvironmentalSoundEffect: each is
held back until the next one or the end of the frame (flush()), and is
only heard within 15 squares.

With the Amiga version's sound files present (amiga.py has the list), the
Amiga music and sampled sound effects can be used instead ("Sound: AMIGA"
in the preferences, or --amiga / --adlib). The game asks for music by cue
(song()) and for its sound set (select_set(), level()), so each backend
can play what its own version played: the Amiga intro has one song from the
credits on, the AdLib intro three; the Amiga plays no dripping water, and a
few sounds of its own (amiga_only()).

Everything here quietly does nothing when there is no sound device, no
Pygame, or no data - tests run without any of them.
"""

from __future__ import annotations

import array
import threading
import time

import adlib
import amiga
import opl

RATE = 44100
MUSIC_CHANNEL = 10            # mixer channels 0-9 are the driver's channels
MELODY_CHANNEL = 11           # (our addition) an encounter melody's music file
ENV_MAX_DISTANCE = 15
SET_EXTRA_LEVEL3 = 0xAB       # the opcode a sound effect's volume byte belongs to

_player = None
_data_dir = None              # (trilogy build) the game's folder (init)
_sound_file = "ADLIB.DAT"     # (trilogy build) the AdLib file sounds come from (load_sound_file)
_trigger_cache: dict = {}


def _block_distance(b1: int, b2: int) -> int:
    dx, dy = abs((b2 & 0x1F) - (b1 & 0x1F)), abs((b2 >> 5) - (b1 >> 5))
    if dx > dy:
        dx, dy = dy, dx
    return (dx >> 1) + dy


def _adlib_version() -> int:
    """(trilogy build) The current game's AdLib driver version (EOB1 1, EOB2 2)."""
    from games import T
    return getattr(T, "ADLIB_VERSION", 1)


class _NullChip:
    """(our addition) An OPL that hears nothing: for running a song's program
    only to see when it signals (trigger_times)."""

    def write(self, reg: int, val: int) -> None:
        pass


def trigger_times(name: str, track: int, limit_s: int = 600, data_dir=None) -> list:
    """(our addition: the trilogy build) When a song's sound trigger first
    reaches 1, 2, ... - element n - 1, in ms after the song starts. The
    original waits for these markers (waitForSongNotifier, checkTrigger);
    we compute them by running the song's program without sound, so a
    sequence keeps the same pace with the music off, in tests, and when
    the mixer runs ahead. [] if the file or track isn't there. Cached per
    (folder, file, track, driver version)."""
    from assets import read_game_file
    folder = data_dir or _data_dir
    version = _adlib_version()
    key = (str(folder), name.upper(), track, version)
    if key in _trigger_cache:
        return _trigger_cache[key]
    data = read_game_file(folder, name) if folder else None
    times: list = []
    if data:
        drv = adlib.AdLibDriver(_NullChip(), bytes(data), version)
        if drv.play_track(track):
            ticks = 0
            while ticks < limit_s * adlib.CALLBACKS_PER_SECOND:
                drv.callback()
                ticks += 1
                while drv.soundTrigger > len(times):
                    times.append(ticks * 1000 // adlib.CALLBACKS_PER_SECOND)
                if ticks > 3 and not drv.busy():
                    break
    _trigger_cache[key] = times
    return times


def render_track(data: bytes, track: int, rate: int = RATE, max_seconds: float = 20.0, version: int = 1):
    """Render one track on its own, from a fresh chip, until it has ended
    and faded out. Returns (samples, ticks the program ran)."""
    chip = opl.OPL(rate)
    drv = adlib.AdLibDriver(chip, data, version)
    if not drv.play_track(track):
        return [], 0
    out = []
    acc = ticks = active = 0
    while ticks < max_seconds * adlib.CALLBACKS_PER_SECOND:
        drv.callback()
        ticks += 1
        acc += rate
        n = acc // adlib.CALLBACKS_PER_SECOND
        acc -= n * adlib.CALLBACKS_PER_SECOND
        block = chip.render(n)
        out += block
        if ticks > 3 and not drv.busy():
            if not active:
                active = ticks
            if max(block, default=0) < 8 and -min(block, default=0) < 8:
                break
    while out and -4 < out[-1] < 4:
        out.pop()
    return out, active or ticks


# -- (performance) rendering sounds ahead, in another process (no waiting on the game's) --
_pool = None
_pool_failed = False


def _render_pool():
    """A process to render AdLib sounds in (spawned: safe beside SDL's threads,
    and as the packaged game's eob.py allows with freeze_support), or None."""
    global _pool, _pool_failed
    if _pool is None and not _pool_failed:
        try:
            import multiprocessing as mp
            from concurrent.futures import ProcessPoolExecutor
            _pool = ProcessPoolExecutor(max_workers=2, mp_context=mp.get_context("spawn"))
        except Exception as exc:
            print(f"[audio] rendering on the game's own thread ({exc})")
            _pool_failed = True
    return _pool


def _render_job(data: bytes, track: int, version: int):
    """(in the renderer process) render_track, its samples packed."""
    samples, ticks = render_track(data, track, version=version)
    return array.array("h", samples), ticks


def _amiga_theme_job(res):
    """(in the renderer process) an Amiga encounter theme, its samples packed."""
    return array.array("h", amiga.render_effect(res, 60.0))


def _render_order(data: bytes) -> list:
    """A file's sounds in the order to make them ready: the encounter melodies
    (52-67, the longest to render) first, then the rest."""
    tracks = [t for t in range(1, 120) if data[t] != 0xFF]
    return [t for t in tracks if 52 <= t < 68] + [t for t in tracks if not 52 <= t < 68]


class _MusicStream:
    """A song being rendered a second ahead of the mixer, on a thread."""

    def __init__(self, data: bytes, track: int, restart: bool, version: int = 1):
        self.chip = opl.OPL(RATE)
        self.driver = adlib.AdLibDriver(self.chip, data, version)
        self.trigger = 0                       # (the song's sound trigger, as the driver last set it)
        self.track = track
        self.restart = restart
        self.driver.play_track(track)
        self.chunks: list[list[int]] = []
        self.finished = False
        self.stopped = False
        self.lock = threading.Lock()
        self.acc = 0
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        ticks = 0
        while not self.stopped and not self.finished:
            with self.lock:
                queued = len(self.chunks)
            if queued >= 3:
                time.sleep(0.05)
                continue
            out = []
            for _ in range(adlib.CALLBACKS_PER_SECOND // 2):
                d = self.driver
                d.callback()
                ticks += 1
                self.acc += RATE
                n = self.acc // adlib.CALLBACKS_PER_SECOND
                self.acc -= n * adlib.CALLBACKS_PER_SECOND
                out += self.chip.render(n)
                self.trigger = d.soundTrigger
                if d.soundTrigger and self.restart:
                    # The song asks to be started again (as the original
                    # checks in character creation).
                    d.soundTrigger = 0
                    d.play_track(self.track)
                elif ticks > 3 and not d.busy():
                    self.finished = True
                    break
            with self.lock:
                self.chunks.append(out)

    def take(self):
        with self.lock:
            return self.chunks.pop(0) if self.chunks else None


class _AmigaStream:
    """An Amiga song being rendered a second ahead of the mixer, on a thread."""

    def __init__(self, files, song):
        self.chunks: list[list[int]] = []
        self.finished = False
        self.stopped = False
        self.lock = threading.Lock()
        self.player = amiga.SongPlayer(files, song)
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        while not self.stopped and not self.finished:
            with self.lock:
                queued = len(self.chunks)
            if queued >= 3:
                time.sleep(0.05)
                continue
            chunk = self.player.next_chunk(0.5)
            if chunk is None:
                self.finished = True
                break
            with self.lock:
                self.chunks.append(chunk)

    def take(self):
        with self.lock:
            return self.chunks.pop(0) if self.chunks else None


# Music cues -> (file, track, restart) for the AdLib version, (set, track)
# for the Amiga's (None: nothing changes).
ADLIB_CUES = {"credits": ("SOUND.DAT", 1, False), "title": ("SOUND.DAT", 2, False),
              "story": ("SOUND.DAT", 1, False), "waterdeep": ("SOUND.DAT", 3, False)}
AMIGA_CUES = {"credits": ("intro", 1), "story": ("intro", 1), "title": None, "waterdeep": None,
              "chargen": ("intro", 20), "finale": ("finale", 0)}     # ("chargen": T.AMIGA.chargen_track)


def fade_ms(delay: int) -> int:
    """(trilogy build) beginFadeOut(delay): the driver fades over delay >> 3
    of its ticks (50 a second)."""
    return (delay >> 3) * 20


class Player:
    rest_quiet = False                     # (our addition) the party is resting: no sound effects (rest_begin)
    rest_music = False

    def __init__(self, data_dir):
        import pygame
        from assets import read_game_file
        self.pygame = pygame
        pygame.mixer.pre_init(RATE, -16, 2, 1024)
        pygame.mixer.init(RATE, -16, 2, 1024)
        freq, fmt, self.out_channels = pygame.mixer.get_init()
        if freq != RATE:
            print(f"[audio] mixer runs at {freq} Hz; sounds will play at the wrong pitch")
        pygame.mixer.set_num_channels(12)
        pygame.mixer.set_reserved(11)
        self.channels = [pygame.mixer.Channel(i) for i in range(11)]
        self.data_dir = data_dir
        self.adlib_file = "ADLIB.DAT"          # (trilogy build) where sound effects come from (load_sound_file)
        self.files = {}
        for name in ("SOUND.DAT", "ADLIB.DAT"):
            d = read_game_file(data_dir, name)
            if d is not None:
                self.files[name] = bytes(d)
        self.music_enabled = True
        self.sounds_enabled = True
        # sound effects: track -> (pcm bytes or Sound, ticks the program runs)
        self.sfx = {}
        self.sfx_lock = threading.Lock()
        self._prefetch = None                  # (performance) the thread making a file's sounds ready
        self._inflight = {}                    # (file, track) -> the render under way
        self.busy_until = [0.0] * 10           # when each driver channel's program ends
        self.busy_priority = [0] * 10
        self.music = None
        self.pending = 0                       # environmental sound waiting (0 = none)
        self.pending_volume = 0
        self.pending_amiga_volume = 1
        if "ADLIB.DAT" in self.files:
            threading.Thread(target=self._render_all, daemon=True).start()
        # The Amiga sounds, if their files are here.
        from assets import read_amiga_file
        reader = lambda name: read_amiga_file(data_dir, name)      # (trilogy build: amiga\ first)
        self.amiga = amiga.AmigaSound(reader) if amiga.AmigaSound.available(reader) else None
        self.amiga_lock = threading.Lock()
        self.amiga_sounds = {}                 # id(samples) -> Sound
        self.voice_end = [0.0] * 4             # when each Amiga voice's sound ends
        self.backend = "amiga" if self.amiga is not None else "adlib"
        self.sound_set = "ingame"
        self.level = 0
        self.sub = 0                           # (trilogy build) EOB2's sub-level (the Amiga's sounds)
        self._amiga_select()
        self.jukebox = None                    # (our addition) replacement music: music.py
        self.music_volume = 1.0                # (our addition) 0..1, the preferences' "Music volume"
        self.music_paused_until = 0.0          # (our addition) an encounter melody is playing
        self.music_held = False                # (our addition) an encounter is on screen: still paused
        self.rest_quiet = False                # (our addition) the party is resting: no sound effects (rest_begin)

    def use_music_files(self, dirs) -> int:
        """(our addition) Replacement music from these folders' music
        folders; how many files were found."""
        import music
        files = music.MusicFiles(dirs)
        self.jukebox = music.Jukebox(files, self.pygame) if files else None
        if self.jukebox is not None:
            self.jukebox.volume = self.music_volume
            self.jukebox.set_enabled(self.music_enabled)
        return len(files.files)

    def use_segacd(self, cue) -> int:
        """(our addition) EOB1's Sega CD music, from the disc whose .cue this is (segacd.py);
        how many audio tracks it has."""
        import music
        import segacd
        source = segacd.SegaCDMusic(segacd.Disc(cue))
        self.jukebox = music.Jukebox(source, self.pygame) if source else None
        if self.jukebox is not None:
            self.jukebox.volume = self.music_volume
            self.jukebox.set_enabled(self.music_enabled)
        return len(source.disc.tracks)

    def party_moved(self, number: int, block: int) -> None:
        """(our addition) Sega CD's music changes within a level (level 5's dwarves)."""
        jb = self.jukebox
        if jb is None or not getattr(jb.files, "follows_block", False):
            return
        import segacut
        if segacut.voice_active():              # (a Sega CD voice is on)
            return
        what = jb.files.for_level(number, False, block)
        if what is not None and what[0] != jb.playing:
            self.stop_music(replacement=False)
            jb.play(what)

    def set_music_volume(self, volume: float) -> None:
        """(our addition) The music's loudness, 0..1 (the original's songs and
        the music files alike; sound effects keep theirs)."""
        self.music_volume = max(0.0, min(1.0, volume))
        if self.jukebox is not None:
            self.jukebox.set_volume(self.music_volume)
        ch = self.channels[MUSIC_CHANNEL]
        for get in ("get_sound", "get_queue"):         # (what's playing and what's queued)
            snd = getattr(ch, get, lambda: None)()
            if snd is not None and hasattr(snd, "set_volume"):
                snd.set_volume(self.music_volume)

    def level_music(self, number: int, boss: bool = False, block: int | None = None) -> None:
        """(our addition) The dungeon level's replacement music, if any (or
        the boss fight's; `block`: where the party is, for Sega CD's music)."""
        jb = self.jukebox
        if jb is None:
            return
        what = jb.files.for_level(number, boss, block)
        if what is not None:
            self.stop_music(replacement=False)
            if jb.play(what):
                return
        jb.stop()

    # -- samples to mixer sounds --
    def _to_sound(self, samples, stereo=False):
        a = array.array("h", samples)
        if stereo and self.out_channels != 2:
            a = array.array("h", [(l + r) // 2 for l, r in zip(a[0::2], a[1::2])])
        elif self.out_channels == 2 and not stereo:
            s = array.array("h", bytes(len(a) * 4))
            s[0::2] = a
            s[1::2] = a
            a = s
        return self.pygame.mixer.Sound(buffer=a.tobytes())

    # -- sound effects --
    def _render_all(self):
        data = self.files["ADLIB.DAT"]
        for track in range(1, 120):
            if track == 20 or data[track] == 0xFF:
                continue
            with self.sfx_lock:
                if track in self.sfx:
                    continue
            samples, ticks = render_track(data, track)
            with self.sfx_lock:
                self.sfx.setdefault(track, (samples, ticks))

    def load_sound_file(self, name: str, data: bytes) -> None:
        """(trilogy build) loadSoundFile: effects and songs now come from this
        file (EOB2's per-part .ADL files); rendered as they're asked for."""
        if name == self.adlib_file:
            return
        self.stop_music(replacement=False)     # (only the AdLib song is in the file: haltTrack)
        self.files[name] = bytes(data)
        self.adlib_file = name
        with self.sfx_lock:
            self.sfx = {}
        self.busy_until = [0.0] * 10
        self._start_prefetch()

    # -- (performance) the loaded AdLib file's sounds made ready before they're asked for --
    def _start_prefetch(self) -> None:
        name = getattr(self, "adlib_file", None)
        if getattr(self, "backend", None) != "adlib" or not name or not name.upper().endswith(".ADL"):
            return
        data = self.files.get(name)
        if data is None:
            return
        t = threading.Thread(target=self._prefetch_run, args=(name, data, _adlib_version()), daemon=True)
        self._prefetch = t
        t.start()

    def _prefetch_run(self, name: str, data: bytes, version: int) -> None:
        pool = _render_pool()
        order = _render_order(data)
        while order:
            if self.adlib_file != name or self.backend != "adlib":
                return                             # (another file now: its own thread does it)
            batch = []
            while order and len(batch) < 2:
                t = order.pop(0)
                with self.sfx_lock:
                    if t in self.sfx:
                        continue
                batch.append(t)
            for t in batch:
                fut = None
                if pool is not None:
                    try:
                        fut = pool.submit(_render_job, data, t, version)
                    except Exception:
                        pool = None
                if fut is None:
                    from concurrent.futures import Future
                    fut = Future()
                    try:
                        fut.set_result(_render_job(data, t, version))
                    except Exception as exc:
                        fut.set_exception(exc)
                    time.sleep(0.005)              # (let the game have the processor)
                self._inflight[(name, t)] = fut
            for t in batch:
                fut = self._inflight.get((name, t))
                try:
                    res = fut.result()
                except Exception:
                    res = _render_job(data, t, version)
                with self.sfx_lock:
                    if self.adlib_file == name:
                        self.sfx.setdefault(t, res)
                self._inflight.pop((name, t), None)

    def prefetch_wait(self, timeout: float = 60.0) -> None:
        """Wait for the sounds being made ready (tests)."""
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            t = self._prefetch
            if t is not None and t.is_alive():
                t.join(0.1)
                continue
            if self.amiga is not None and getattr(self, "_amiga_thread", None) is not None \
                    and self._amiga_thread.is_alive():
                self._amiga_thread.join(0.1)
                continue
            return

    def _program_header(self, track, data=None):
        """(driver channel, priority, volume byte, has volume byte)."""
        if data is None:
            data = self.files[self.adlib_file]
        sid = data[track]
        body = data[120:]
        off = body[2 * sid] | (body[2 * sid + 1] << 8)
        if off == 0 or off + 4 > len(body):
            return None
        return body[off], body[off + 1], body[off + 3], body[off + 2] == SET_EXTRA_LEVEL3

    def _adlib_data(self, name: str):
        """(trilogy build) An AdLib file's data, read on the side if needed -
        the loaded file (adlib_file) doesn't change."""
        data = self.files.get(name)
        if data is None and name.upper().endswith(".ADL"):
            from assets import read_game_file
            raw = read_game_file(self.data_dir, name)
            if raw is not None:
                data = self.files[name] = bytes(raw)
        return data

    def play_sfx(self, track: int, volume: int = 0xFF, amiga_volume: int | None = None) -> None:
        if self.rest_quiet:
            return
        melody = self._melody(track)
        if melody is not None and self._melody_file(melody):
            return                              # (our addition) a music file in its place
        if self.backend == "amiga":
            secs = self._amiga_sfx(track, 0xFF if amiga_volume is None else amiga_volume)
        else:
            secs = self._adlib_sfx(track, volume)
        if melody is not None and secs:
            self.pause_music(secs)

    # -- (trilogy build, our addition) EOB2's encounter melodies: the music waits for them --
    def _melody(self, track: int):
        """The name of the encounter melody in slot `track` on this level, or None."""
        if not 52 <= track < 68:
            return None
        from games import T
        return amiga.encounter_melodies(T.AMIGA, self.level).get(track)

    def _melody_file(self, name: str) -> bool:
        """Play the music folder's "encounter_<name>" instead, if there's one."""
        jb = self.jukebox
        if jb is None or not self.sounds_enabled:
            return False
        path = jb.files.find((f"encounter_{name}",))
        if path is None or path in jb.bad:
            return False
        try:
            sound = self.pygame.mixer.Sound(str(path))
        except Exception as exc:
            print(f"[music] can't play {path}: {exc}")
            jb.bad.add(path)
            return False
        sound.set_volume(self.music_volume) if hasattr(sound, "set_volume") else None
        self.pygame.mixer.Channel(MELODY_CHANNEL).play(sound)
        self.pause_music(sound.get_length())
        return True

    def pause_music(self, secs: float) -> None:
        """The music (the original's songs and the music files) waits `secs` seconds."""
        until = time.monotonic() + secs
        if self.music_paused_until:
            self.music_paused_until = max(self.music_paused_until, until)
            return
        self.music_paused_until = until
        try:
            self.pygame.mixer.music.pause()
        except Exception:
            pass
        self.channels[MUSIC_CHANNEL].pause()

    def _resume_music(self) -> None:
        self.music_paused_until = 0.0
        try:
            self.pygame.mixer.music.unpause()
        except Exception:
            pass
        self.channels[MUSIC_CHANNEL].unpause()

    def _adlib_sfx(self, track: int, volume: int) -> float:
        """The AdLib sound effect; how many seconds it runs (0: none played)."""
        data = self.files.get(self.adlib_file)
        if not self.sounds_enabled or data is None or not 1 <= track < 120:
            return 0
        key = track
        if data[track] == 0xFF:                # (our addition) the original is silent here: a substitute?
            sub = substitute("adlib", self.adlib_file, track)
            if sub is None:
                return 0
            data = self._adlib_data(sub[0])
            if data is None or data[sub[1]] == 0xFF:
                return 0
            track, key = sub[1], ("sub",) + tuple(sub)
        head = self._program_header(track, data)
        if head is None:
            return 0
        chan, priority, velocity, has_velocity = head
        gain = 1.0
        if volume != 0xFF and has_velocity:
            new_val = ((velocity << 2) ^ 0xFF) * volume
            level = ((new_val >> 10) ^ 0x3F) & 0xFF
            priority = (new_val >> 11) & 0xFF
            gain = 10 ** (-0.75 * max(0, level - velocity) / 20)
        chan = min(chan, 9)
        now = time.monotonic()
        if now < self.busy_until[chan] and priority < self.busy_priority[chan]:
            return 0                                # something more important is playing there
        with self.sfx_lock:
            entry = self.sfx.get(key)
        if entry is None:
            fut = self._inflight.get((self.adlib_file, track)) if key == track else None
            try:
                entry = fut.result() if fut is not None else None
            except Exception:
                entry = None
            if entry is None:
                entry = render_track(data, track, version=_adlib_version())
        sound, ticks = entry
        if not isinstance(sound, self.pygame.mixer.Sound):
            if not sound:
                return 0
            sound = self._to_sound(sound)
            with self.sfx_lock:
                self.sfx[key] = (sound, ticks)
        self.busy_until[chan] = now + ticks / adlib.CALLBACKS_PER_SECOND
        self.busy_priority[chan] = priority
        ch = self.channels[chan]
        ch.set_volume(gain)
        ch.play(sound)
        return ticks / adlib.CALLBACKS_PER_SECOND

    def env_sound(self, track: int, block: int, party_block: int) -> bool:
        """snd_processEnvironmentalSoundEffect."""
        if self.rest_quiet:
            self.pending = 0
            return False
        if self.pending:
            self.play_sfx(self.pending, self.pending_volume, self.pending_amiga_volume)
        dist = 0
        if block:
            dist = _block_distance(party_block, block)
            if dist > ENV_MAX_DISTANCE:
                self.pending = 0
                return False
        self.pending = track
        self.pending_volume = (15 - (dist if block else 0)) << 4
        self.pending_amiga_volume = amiga.amiga_volume(track, dist)
        return True

    def flush(self, party_block: int) -> None:
        """snd_updateEnvironmentalSfx(0), done once a frame."""
        self.env_sound(0, party_block, party_block)

    def _sega_music(self) -> bool:
        jb = self.jukebox
        return jb is not None and bool(getattr(jb.files, "follows_block", False))

    def rest_begin(self) -> None:
        """(our addition) The party starts to rest: every sound effect goes quiet (the monsters of the level are heard
        at high speed otherwise) and the music is camp.ogg from the music folders, else character creation's music (its
        file, or the game's own song). Sega CD's music stays as it is."""
        self.stop_sfx()
        self.rest_quiet = True
        self.rest_music = False
        if self._sega_music() or not self.music_enabled:
            return
        jb = self.jukebox
        what = jb.files.for_cue("camp") if jb is not None else None
        self.rest_music = True
        if what is not None:
            if not jb.play((what[0], -1)):
                self._rest_song()
            return
        self._rest_song()

    def _rest_song(self) -> None:
        """Character creation's music for the rest. The Amiga's is read from its own set without switching to it:
        selecting a set throws the rendered effects away and renders them all again (EOB2's encounter themes take
        seconds each), and that slowed the game - the smooth movement - for a while after every rest."""
        jb = self.jukebox
        if (self.backend == "amiga" and self.amiga is not None and not (jb is not None and jb.files.for_cue("chargen"))
                and AMIGA_CUES.get("chargen")):
            from games import T
            set_, track = AMIGA_CUES["chargen"]
            self.stop_music()
            with self.amiga_lock:
                keep = self.amiga.set
                self.amiga.set = set_
                try:
                    found = self.amiga.song_files(T.AMIGA.chargen_track)
                finally:
                    self.amiga.set = keep
            if found:
                self.music = _AmigaStream(*found)
            return
        self.song("chargen")

    def rest_end(self) -> bool:
        """(our addition) The rest is over: the sound effects are back, and the rest's music ends. True if the level's
        music is the game's to bring back (False: camp.ogg goes on, as it did when the camp opened)."""
        self.rest_quiet = False
        if not getattr(self, "rest_music", False):
            return True
        self.rest_music = False
        camp_file = self.jukebox.files.for_cue("camp") if self.jukebox is not None else None
        if camp_file is not None and self.jukebox.playing == camp_file[0]:
            return False
        self.stop_music()
        return True

    def stop_sfx(self) -> None:
        for ch in self.channels:
            ch.stop()
        self.busy_until = [0.0] * 10
        self.voice_end = [0.0] * 4
        self.pending = 0
        self.pygame.mixer.Channel(MELODY_CHANNEL).stop()
        if self.music_paused_until:
            self._resume_music()

    # -- the Amiga's sound effects --
    def _amiga_select(self):
        """Load the Amiga sound set (and level) the game is in, and render
        its effects in the background."""
        if self.amiga is None or self.backend != "amiga":
            return
        self.amiga_sounds.clear()
        with self.amiga_lock:
            self.amiga.select_set(self.sound_set)
            if self.sound_set == "ingame" and self.level:
                self.amiga.load_level(self.level, getattr(self, "sub", 0))
            todo = list(self.amiga.bank.storage)
        self._amiga_thread = threading.Thread(target=self._amiga_prerender, args=(todo,), daemon=True)
        self._amiga_thread.start()

    def _amiga_prerender(self, resources):
        # (performance) the effects, then the in-game songs - EOB2's encounter themes (the
        # intro's and the title's are songs played as music, not here)
        # (the themes are long: rendered in the renderer process, on copies taken now, before any plays)
        eob2 = amiga._t().level_loader == "eob2"
        themes = [r for r in resources if r.kind == amiga.TYPE_SMUS] if eob2 and self.sound_set == "ingame" else []
        pool = _render_pool() if themes else None
        jobs = {}
        for res in themes if pool is not None else ():
            with self.amiga_lock:
                entry = self.amiga.cache.get(id(res))
                if entry is not None and entry[0] is res:
                    continue
                try:
                    jobs[id(res)] = pool.submit(_amiga_theme_job, res)
                except Exception:
                    break
        for res in [r for r in resources if r.kind != amiga.TYPE_SMUS] + themes:
            with self.amiga_lock:
                entry = self.amiga.cache.get(id(res))
                if entry is not None and entry[0] is res:
                    continue
            pcm = None
            if id(res) in jobs:
                try:
                    pcm = jobs[id(res)].result()
                except Exception:
                    pcm = None
            if pcm is None:
                pcm = amiga.render_effect(res, 60.0) if res.kind == amiga.TYPE_SMUS else amiga.render_effect(res)
            time.sleep(0.005)                  # (let the game have the processor between sounds)
            with self.amiga_lock:
                entry = self.amiga.cache.get(id(res))
                if entry is None or entry[0] is not res:
                    self.amiga.cache[id(res)] = (res, pcm)

    def _amiga_sfx(self, track: int, volume: int) -> float:
        if self.amiga is not None and self.amiga.fades(track):   # (trilogy build) EOB2's sound 2
            self.fade_out(60)
            return 0
        if not self.sounds_enabled or self.amiga is None:
            return 0
        with self.amiga_lock:
            pcm = self.amiga.effect(track, volume)
            if not pcm and not (51 < track < 68 and _theme_slot(self.amiga, track)):
                # (our addition) the original is silent here: a substitute? (not for the NPC themes)
                sub = substitute("amiga", self.amiga.context(), track)
                if sub is not None:
                    pcm = self.amiga.named_effect(sub, volume)
        if not pcm:
            return 0
        entry = self.amiga_sounds.get(id(pcm))
        if entry is None or entry[0] is not pcm:
            entry = self.amiga_sounds[id(pcm)] = (pcm, self._to_sound(pcm))
        sound = entry[1]
        # the voice the driver would use: a free one (from the last), or
        # the one that finishes first
        now = time.monotonic()
        voice = next((i for i in (3, 2, 1, 0) if self.voice_end[i] <= now), None)
        if voice is None:
            voice = min((3, 2, 1, 0), key=lambda i: self.voice_end[i])
        self.voice_end[voice] = now + len(pcm) / RATE
        pan = amiga.PANNING[voice]
        loud = max(pan, 255 - pan)
        ch = self.channels[voice]
        ch.set_volume((255 - pan) / loud, pan / loud)
        ch.play(sound)
        return len(pcm) / RATE

    def set_backend(self, name: str) -> None:
        if name == "amiga" and self.amiga is None:
            name = "adlib"
        if name == self.backend:
            return
        self.stop_music()
        self.stop_sfx()
        self.backend = name
        self._amiga_select()
        self._start_prefetch()

    def select_set(self, name: str) -> None:
        self.sound_set = name
        self._amiga_select()

    def set_level(self, level: int, sub: int = 0) -> None:
        self.level, self.sub = level, sub
        if self.amiga is not None and self.backend == "amiga" and self.sound_set == "ingame":
            with self.amiga_lock:
                self.amiga.load_level(level, sub)
                todo = list(self.amiga.bank.storage)
            self._amiga_thread = threading.Thread(target=self._amiga_prerender, args=(todo,), daemon=True)
            self._amiga_thread.start()

    def song(self, cue: str) -> None:
        """Music for a moment of the game, as each version had it (or a
        replacement file for it, our addition: music.py)."""
        jb = self.jukebox
        if jb is not None:
            import music
            what = jb.files.for_cue(cue)
            if what is not None:
                self.stop_music(replacement=False)
                if jb.play(what):
                    return
            if cue in music.OWN_CUES:
                return
            jb.stop()
        if self.backend == "amiga":
            what = AMIGA_CUES.get(cue)
            if what is None:
                return
            set_, track = what
            if cue == "chargen":               # (trilogy build) the game's song
                from games import T
                track = T.AMIGA.chargen_track
            if set_ != self.sound_set:
                self.select_set(set_)
            self.stop_music()
            if not self.music_enabled:
                return
            with self.amiga_lock:
                found = self.amiga.song_files(track)
            if found:
                self.music = _AmigaStream(*found)
            return
        if cue == "finale":
            self.play_sfx(20)
            return
        what = ADLIB_CUES.get(cue)
        if cue == "chargen":                   # (trilogy build) the game's table (chargen_song)
            what = (*chargen_song(), True)
        if what is not None:
            self.play_music(*what)

    # -- music --
    def play_music(self, file: str, track: int, restart: bool = False) -> None:
        self.stop_music()
        data = self.files.get(file)
        if data is None and file.upper().endswith(".ADL"):        # (trilogy build: EOB2's files)
            from assets import read_game_file
            data = read_game_file(self.data_dir, file)
            if data is not None:
                self.files[file] = data = bytes(data)
        if data is None or not self.music_enabled:
            return
        self.music = _MusicStream(data, track, restart, _adlib_version())

    def amiga_track(self, track: int) -> None:
        """(trilogy build) SoundAmiga_EoB::playTrack in the current set."""
        if self.backend != "amiga" or self.amiga is None or not self.music_enabled:
            return
        with self.amiga_lock:
            found = self.amiga.song_files(track)
        if found:                              # (no such song in the set: nothing changes)
            self.stop_music()
            self.music = _AmigaStream(*found)

    def fade_out(self, delay: int) -> None:
        """(trilogy build) beginFadeOut(delay): the music fades, then stops."""
        ms = fade_ms(delay)
        self.fade_until = time.monotonic() + ms / 1000
        ch = self.channels[MUSIC_CHANNEL]
        if ch.get_busy():
            queued = ch.get_queue()            # (the next chunk would start at full volume after the fade)
            if queued is not None:
                queued.set_volume(0)
            ch.fadeout(max(1, ms))
        for voice in range(4):                 # (every driver unit fades: the NPC themes play on the voices)
            if self.channels[voice].get_busy():
                self.channels[voice].fadeout(max(1, ms))
        self.voice_end = [0.0] * 4
        m = self.music
        if m is not None:
            m.stopped = True
            self.music = None

    def fading(self) -> bool:
        return time.monotonic() < getattr(self, "fade_until", 0.0)

    def stop_music(self, replacement: bool = True) -> None:
        if getattr(self, "music", None) is not None:
            self.music.stopped = True
            self.music = None
        self.channels[MUSIC_CHANNEL].stop()
        if replacement and getattr(self, "jukebox", None) is not None:
            self.jukebox.stop()

    def update(self) -> None:
        """Keep the music channel fed (call every frame)."""
        if self.music_paused_until and time.monotonic() >= self.music_paused_until and not self.music_held:
            self._resume_music()
        m = self.music
        if m is None:
            return
        ch = self.channels[MUSIC_CHANNEL]
        if ch.get_queue() is not None and ch.get_busy():
            return
        chunk = m.take()
        if chunk is None:
            if m.finished and not ch.get_busy():
                self.music = None
            return
        sound = self._to_sound(chunk, isinstance(m, _AmigaStream)) if chunk else None
        if sound is None:
            return
        if hasattr(sound, "set_volume"):
            sound.set_volume(self.music_volume)        # (our addition: the music volume)
        if ch.get_busy():
            ch.queue(sound)
        else:
            ch.play(sound)


# --- The interface the rest of the game uses (all safe without a player) ----------

def init(data_dir) -> bool:
    """Start the mixer and the renderers. False if there's no sound."""
    global _player, _data_dir
    if data_dir:
        _data_dir = data_dir
    if _player is not None:
        return True
    if not data_dir:
        return False
    try:
        _player = Player(data_dir)
    except Exception as exc:                  # no Pygame, no sound device, ...
        print(f"[audio] no sound: {exc}")
        _player = None
        return False
    try:                                      # (our addition) the music volume kept from last time
        _player.set_music_volume(int(load_settings().get("music_volume", 100)) / 100)
    except (TypeError, ValueError):
        pass
    return True


def load_sound_file(name: str, data_dir=None) -> bool:
    """(trilogy build) loadSoundFile: sound effects (play) and songs
    (music(current_sound_file(), track)) now come from this AdLib file -
    EOB2's INTRO.ADL, FINALE1.ADL, ... EOB1 keeps ADLIB.DAT / SOUND.DAT.
    False (nothing changes) if the file isn't there."""
    global _sound_file, _data_dir
    from assets import read_game_file
    if data_dir:
        _data_dir = data_dir
    data = read_game_file(_data_dir, name) if _data_dir else None
    if not data:
        return False
    _sound_file = name
    if _player is not None:
        _player.load_sound_file(name, data)
    return True


def use_sound_file(name: str, data_dir=None) -> bool:
    """(trilogy build) loadSoundFile as SoundPC_v1 has it: the file already
    loaded isn't loaded again. True if `name` is now the current file."""
    if name.upper() == _sound_file.upper():
        return True
    return load_sound_file(name, data_dir)


def chargen_song() -> tuple:
    """(trilogy build) Character creation's song: (AdLib file, track), the
    file now loaded where the game's table names none (EOB2)."""
    from games import T
    file, track = T.CHARGEN_SONG
    return (file or _sound_file, track)


def current_sound_file() -> str:
    """(trilogy build) The AdLib file sounds come from now."""
    return _sound_file


def play(track: int, volume: int = 0xFF) -> None:
    """snd_playSoundEffect."""
    if _player is not None:
        _player.play_sfx(track, volume)


def env_sound(game, track: int, block: int) -> bool:
    """snd_processEnvironmentalSoundEffect: a sound coming from `block`."""
    if _player is None:
        return False
    return _player.env_sound(track, block, game.player.y * 32 + game.player.x)


def here(game, track: int) -> None:
    """snd_updateEnvironmentalSfx: an environmental sound at the party."""
    env_sound(game, track, game.player.y * 32 + game.player.x)


def flush(game) -> None:
    if _player is not None:
        _player.flush(game.player.y * 32 + game.player.x)


def song(cue: str) -> None:
    """Music for a moment of the game: "credits", "title", "story",
    "waterdeep", "chargen", "finale"."""
    if _player is not None:
        _player.song(cue)


def select_set(name: str) -> None:
    """The sound set in use: "intro" (intro and character creation),
    "ingame", "finale" (selectAudioResourceSet)."""
    if _player is not None:
        _player.select_set(name)


def level(number: int, sub: int = 0) -> None:
    """The party is on this level (the Amiga loads its monsters' sounds;
    EOB2's sub-levels have their own)."""
    if _player is not None:
        _player.set_level(number, sub)


def is_amiga() -> bool:
    return _player is not None and _player.backend == "amiga"


def monster_sound(game, monster, attack: bool) -> int:
    """(trilogy build) A monster's attack or walking sound number. On the
    Amiga option, EOB2 uses the English Amiga's numbers: its level files give
    monsters other sounds than the DOS files we load. ScummVM's patch table
    (kEoB2MonsterSoundPatchDataAmiga, made from the English version): attack
    38 / walk 36, else the entry for (level - 1) | sub << 4 | type << 5."""
    kind = monster.kind
    number = kind.sound_attack if attack else kind.sound_move
    if not is_amiga():
        return number
    from games import T
    patch = T.AMIGA.monster_patch
    if not patch:
        return number
    if number <= 0:                            # (a monster without that sound stays silent)
        return number
    level = getattr(game, "level_number", 0)
    sub = getattr(getattr(game, "level", None), "sub", 0) or 0
    key = ((level - 1) | (sub << 4) | (monster.type << 5)) & 0xFF
    sound1, sound2 = 38, 36
    for i in range(0, len(patch) - 2, 3):
        if patch[i] == key:
            sound1, sound2 = patch[i + 1], patch[i + 2]
            break
    return sound1 if attack else sound2


def _theme_slot(snd, track: int) -> bool:
    """(trilogy build) Is `track` one of the NPC themes (52-67), deliberately
    left out or not? The horns (64-67) are effects when no theme holds them."""
    from games import T
    return track not in T.AMIGA.horn_sounds


def replacement(cue: str) -> bool:
    """(E11a, our addition) Play the music files' track for `cue` (music.py),
    if there's one: True if it plays (the original's song then isn't started)."""
    if _player is None:
        return False
    jb = getattr(_player, "jukebox", None)
    if jb is None or not getattr(_player, "music_enabled", True):
        return False
    what = jb.files.for_cue(cue)
    if what is None:
        return False
    _player.stop_music(replacement=False)
    return bool(jb.play(what))


def substitute(option: str, context: str, track: int):
    """(trilogy build, our addition) The game's substitute for a sound its
    files leave silent: AdLib (file, number), Amiga a sample name; None if
    there's none. The exact context first, then any level ("*")."""
    from games import T
    table = getattr(T, "SOUND_SUBSTITUTES", {}).get(option, {})
    got = table.get((context, track))
    if got is None and (option == "adlib" or context.startswith("L")):
        got = table.get(("*", track))
    return got


def amiga_track(track: int) -> None:
    """(trilogy build) The Amiga's song `track` in the current set (playTrack)."""
    if _player is not None:
        _player.amiga_track(track)


def fade_out(delay: int = 60) -> None:
    """(trilogy build) beginFadeOut: the music fades (ScummVM's delay units)."""
    if _player is not None:
        _player.fade_out(delay)


def music_on() -> bool:
    """(trilogy build) Is music enabled (musicEnabled)? No player: off."""
    return _player is not None and getattr(_player, "music_enabled", False)


def fading() -> bool:
    return _player is not None and _player.fading()


def amiga_only(track: int) -> None:
    """A sound only the Amiga version plays."""
    if is_amiga():
        _player.play_sfx(track)


def backend() -> str:
    return _player.backend if _player is not None else "adlib"


def amiga_available() -> bool:
    return _player is not None and _player.amiga is not None


def set_backend(name: str) -> None:
    """"adlib" or "amiga" (if its files are here)."""
    if _player is not None:
        _player.set_backend(name)


# --- Settings kept between runs (the sound choice): see settings.py ---------------------------

def load_settings() -> dict:
    import settings
    return settings.load()


def save_settings(**values) -> None:
    import settings
    settings.save(**values)


def music(file: str, track: int, restart: bool = False) -> None:
    if _player is not None:
        _player.play_music(file, track, restart)


def hold_music(held: bool) -> None:
    """(our addition) While an encounter is on screen, music paused by its melody
    stays paused after the melody ends (the game sets this every frame)."""
    if _player is not None:
        _player.music_held = held


def stop_music() -> None:
    if _player is not None:
        _player.stop_music()


def rest_begin() -> None:
    if _player is not None:
        _player.rest_begin()


def rest_end() -> bool:
    return _player.rest_end() if _player is not None else True


MUSIC_VOLUME_STEP = 10                 # (our addition) the preferences change it 10% at a time


def music_volume() -> int:
    """(our addition) The music volume, in percent."""
    if _player is not None:
        return round(_player.music_volume * 100)
    return int(load_settings().get("music_volume", 100))


def set_music_volume(percent: int, save: bool = True) -> None:
    """(our addition) Set the music volume (0-100%) - and keep it for next time."""
    percent = max(0, min(100, int(percent)))
    if _player is not None:
        _player.set_music_volume(percent / 100)
    if save:
        save_settings(music_volume=percent)


def use_music_files(dirs) -> int:
    """(our addition) Replacement music from the hi-res folders (music.py)."""
    return _player.use_music_files(dirs) if _player is not None else 0


def level_music(number: int, boss: bool = False, block: int | None = None) -> None:
    """(our addition) The dungeon level's replacement music, if there's any
    (boss: Xanathar's fight is on - its music, if there's a file for it)."""
    if _player is not None:
        _player.level_music(number, boss, block)


def use_segacd(cue) -> int:
    """(our addition) EOB1's Sega CD music from the disc (segacd.py)."""
    return _player.use_segacd(cue) if _player is not None else 0


def party_moved(number: int, block: int) -> None:
    """(our addition) The party is on another square (Sega CD's music: level 5's dwarves)."""
    if _player is not None:
        _player.party_moved(number, block)


def stop() -> None:
    """snd_stopSound."""
    if _player is not None:
        _player.stop_music()
        _player.stop_sfx()


def update() -> None:
    if _player is not None:
        _player.update()


def set_enabled(music_on: bool | None = None, sounds_on: bool | None = None) -> None:
    if _player is None:
        return
    if music_on is not None:
        _player.music_enabled = music_on
        if not music_on:
            _player.stop_music(replacement=False)
        if _player.jukebox is not None:
            _player.jukebox.set_enabled(music_on)
    if sounds_on is not None:
        _player.sounds_enabled = sounds_on
        if not sounds_on:
            _player.stop_sfx()
