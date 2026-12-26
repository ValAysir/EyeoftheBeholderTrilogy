# Eye of the Beholder trilogy port - movies (our addition)
# Copyright (C) 2026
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

"""(our addition) Movies: an enhanced version of a sequence, made by the player as a video
file, played instead of the original when the launcher's Movies is "Enhanced".

A movie is found by name in the hires folders' "video" folder (hires/eob1/video/Intro.mkv);
it plays with its own soundtrack, timed by that sound (frames dropped if the PC falls
behind), at its own size - the display scales it into the window keeping its shape. A
key, click or pad button skips it - but not in the first SKIP_LOCKOUT seconds (the ending
plays right after the last fight, where a stray press would skip it). Decoded with PyAV (FFmpeg's libraries; AV1, VP9,
H.264..., Opus, AAC...). If PyAV is missing or the file won't play, play() says so (None)
and the caller shows the original."""
from __future__ import annotations

import time
from pathlib import Path

EXTENSIONS = (".mkv", ".mp4", ".webm")
SKIP_LOCKOUT = 3.0          # seconds from the start in which a key, click or button doesn't skip (the user, 2026-12-18)


def find(folders, name: str) -> Path | None:
    """The movie `name` (e.g. "Intro") in the first of `folders` (paths.hires_dirs) that
    has it, as <folder>/video/<name>.mkv / .mp4 / .webm, any case."""
    want = {name.lower() + ext for ext in EXTENSIONS}
    for folder in folders or ():
        video = Path(folder) / "video"
        if not video.is_dir():
            continue
        for p in sorted(video.iterdir()):
            if p.name.lower() in want and p.is_file():
                return p
    return None


def _soundtrack(container, mixer):
    """The whole soundtrack decoded to the mixer's format: a pygame Sound, or None."""
    import av
    import pygame
    if not container.streams.audio or not mixer:
        return None
    freq, size, channels = mixer
    layout = "stereo" if channels >= 2 else "mono"
    resampler = av.AudioResampler(format="s16", layout=layout, rate=freq)
    chunks = []
    for frame in container.decode(container.streams.audio[0]):
        for out in resampler.resample(frame):
            chunks.append(bytes(out.planes[0])[:out.samples * 2 * (2 if layout == "stereo" else 1)])
    for out in resampler.resample(None):
        chunks.append(bytes(out.planes[0])[:out.samples * 2 * (2 if layout == "stereo" else 1)])
    data = b"".join(chunks)
    return pygame.mixer.Sound(buffer=data) if data else None


def _rows(data: bytes, stride: int, row: int, height: int) -> bytes:
    """A picture's rows without their padding (a plane's lines are `stride` bytes, `row` used)."""
    if stride == row:
        return bytes(data[:row * height])
    return b"".join(data[y * stride:y * stride + row] for y in range(height))


def _skip_event(ev, pygame) -> bool:
    return ev.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN, getattr(pygame, "JOYBUTTONDOWN", -1),
                       getattr(pygame, "CONTROLLERBUTTONDOWN", -2))


def playable(path) -> bool:
    """(step 112 review) Whether the movie at `path` can be played: PyAV there and the file opening
    as a movie with a picture (decided before the original's own ending is given up for it)."""
    try:
        import av
        with av.open(str(path)) as container:
            return bool(container.streams.video)
    except Exception:                                       # (no PyAV, not a movie)
        return False


def play(clock, path, muted: bool = False):
    """Play the movie at `path` in the window. True: it ended or was skipped; False: the
    window was closed; None: it couldn't be played (no PyAV, a file it can't read)."""
    import pygame
    try:
        import av
        container = av.open(str(path))
        stream = container.streams.video[0]
    except Exception as e:                                  # (no PyAV, not a movie)
        print(f"[movies] can't play {Path(path).name}: {e}")
        return None
    try:
        mixer = pygame.mixer.get_init() if not muted else None
        sound = None
        if mixer:
            try:
                sound = _soundtrack(av.open(str(path)), mixer)
            except Exception as e:
                print(f"[movies] {Path(path).name}: no sound ({e})")
        stream.thread_type = "AUTO"
        size = (stream.codec_context.width, stream.codec_context.height)
        screen = pygame.display.set_mode(size)
        screen.fill((0, 0, 0))
        pygame.display.flip()
        channel = sound.play() if sound is not None else None
        start = time.perf_counter()
        step = float(1 / stream.average_rate) if stream.average_rate else 1 / 30
        for frame in container.decode(stream):
            at = float(frame.pts * stream.time_base) if frame.pts is not None else 0.0
            while True:                                     # (wait for the sound to get there)
                for ev in pygame.event.get():
                    if ev.type == pygame.QUIT:
                        return False
                    if _skip_event(ev, pygame) and time.perf_counter() - start >= SKIP_LOCKOUT:
                        return True
                now = time.perf_counter() - start
                if now >= at:
                    break
                time.sleep(min(0.005, at - now))
            if time.perf_counter() - start > at + step:      # (behind: drop this frame)
                continue
            rgb = frame.reformat(format="rgb24")
            plane = rgb.planes[0]                           # (no numpy: the build leaves it out)
            pic = pygame.image.frombuffer(_rows(bytes(plane), plane.line_size, size[0] * 3, size[1]), size, "RGB")
            screen.blit(pic, (0, 0))
            pygame.display.flip()
        # the sound's tail, if it's longer than the pictures
        while channel is not None and channel.get_busy():
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    return False
                if _skip_event(ev, pygame) and time.perf_counter() - start >= SKIP_LOCKOUT:
                    return True
            time.sleep(0.01)
        return True
    except Exception as e:
        print(f"[movies] {Path(path).name} stopped: {e}")
        return None
    finally:
        try:
            if 'sound' in locals() and sound is not None:
                sound.stop()
        except Exception:
            pass
        container.close()
