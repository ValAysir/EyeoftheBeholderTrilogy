"""(our addition) Play a Sega CD cutscene in the window: the disc's own scene script (segaseq) run on a
Mega Drive display (segavdp) with the disc's music (CD tracks), in real time. Like movies.play: True when
it ended or was skipped, False when the window was closed, None when it can't be played (the caller then
shows the original). A key, click or pad button skips it, but not in the first SKIP_LOCKOUT seconds."""
from __future__ import annotations

import random
import struct
import time

import segacd
import segaseq
import segatext
import segavdp

SKIP_LOCKOUT = 3.0          # as movies.py: the ending comes right after the last fight
SIZE = (640, 448)           # the picture is 320 x 224; shown at twice the size, the display scales it on
_loaded: dict = {}
last_frame = None          # the last picture shown at full colour (not faded out): the view behind a conversation's buttons


def load(source):
    """(disc, VISUAL bytes, palettes, font) from a Disc, a .cue path or the EYE folder; cached. None if no disc."""
    if isinstance(source, segacd.Disc):
        disc = source
    else:
        from pathlib import Path
        p = Path(str(source))
        cue = p if p.suffix.lower() == ".cue" else segacd.find_disc(p)
        if cue is None:
            return None
        disc = segacd.Disc(cue)
    key = str(disc.cue)
    if key not in _loaded:
        visual = segacd.read_file(disc, "VISUAL")
        mprog = segacd.read_file(disc, "MPROG")
        font = segacd.read_file(disc, "FONTK12")
        if not (visual and mprog and font):
            return None
        words = list(struct.unpack_from(">960H", mprog, segacd.PALETTE_TABLE))
        _loaded[key] = (disc, visual, words, segatext.SegaFont(font))
    return _loaded[key]


class Music:
    """The backend's audio: CD tracks through pygame's music channel."""

    def __init__(self, pygame, disc, muted):
        self.pg, self.disc, self.on = pygame, disc, not muted
        self.playing = None

    def play_track(self, track: int) -> None:
        if not self.on or track not in self.disc.tracks or track == self.playing:
            return
        try:
            self.pg.mixer.music.load(segacd.CDTrack(self.disc, track).open_stream(), "wav")
            self.pg.mixer.music.play(0)
            self.playing = track
        except Exception as e:
            print(f"[segaplayer] can't play track {track}: {e}")

    def stop_track(self) -> None:
        self.playing = None
        try:
            self.pg.mixer.music.stop()
        except Exception:
            pass


def _skip_event(ev, pygame) -> bool:
    return ev.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN, getattr(pygame, "JOYBUTTONDOWN", -1),
                       getattr(pygame, "CONTROLLERBUTTONDOWN", -2))


def _label(pygame, text):
    """A small number tag for the corner of the picture (the scene viewer)."""
    try:
        pygame.font.init()
        font = pygame.font.Font(None, 26)
        a = font.render(text, True, (255, 255, 255))
        b = font.render(text, True, (0, 0, 0))
        out = pygame.Surface((a.get_width() + 2, a.get_height() + 2), pygame.SRCALPHA)
        out.blit(b, (2, 2))
        out.blit(a, (0, 0))
        return out
    except Exception:
        return None


def play(clock, source, scene: int, muted: bool = False, now=time.perf_counter, events=None, show=True,
         screen=None, lockout=SKIP_LOCKOUT, label=None):
    import pygame
    try:
        data = load(source)
    except Exception as e:
        print(f"[segaplayer] can't read the disc: {e}")
        return None
    if data is None:
        return None
    disc, visual, words, font = data
    global last_frame
    events = events or pygame.event.get
    disp = saved = None
    try:
        vdp = segavdp.VDP(words)
        vdp.font = font
        if show and screen is None:
            # (in the game the display stands in for set_mode: a canvas of this size is scaled into the window;
            # the game's own canvas is put back afterwards)
            disp = getattr(pygame.display.set_mode, "__self__", None)
            saved = getattr(disp, "canvas", None)
            screen = pygame.display.set_mode(SIZE)
        tag = _label(pygame, label) if (label and screen is not None) else None
        mixer = pygame.mixer.get_init() is not None
        vdp.audio = Music(pygame, disc, muted or not mixer)
        start = now()
        last_frame = None
        ids = segaseq.chain(scene)
        for n, sid in enumerate(ids):
            it = segaseq.Interpreter(segaseq.load_scene(visual, sid), vdp, random.Random(), chained=n > 0)
            it.begin((now() - start) * 1000.0)
            while True:
                t = now() - start
                for ev in events():
                    if ev.type == pygame.QUIT:
                        return False
                    if _skip_event(ev, pygame) and t >= lockout:
                        return True
                more = it.tick(t * 1000.0)
                if all(f.cur == 0 for f in vdp.faders) and vdp.surface is not None:
                    last_frame = vdp.surface
                if screen is not None:
                    pic = vdp.surface.convert(screen)
                    pygame.transform.scale(pic, SIZE, screen)
                    if tag is not None:
                        screen.blit(tag, (8, 6))
                    pygame.display.flip()
                if not more:
                    break
                if hasattr(clock, "tick") and show:
                    clock.tick(60)
                else:
                    time.sleep(1 / 60) if show else None
        return True
    except Exception as e:
        print(f"[segaplayer] scene {scene} stopped: {e}")
        return None
    finally:
        try:
            pygame.mixer.music.fadeout(300)
        except Exception:
            pass
        if saved is not None and disp is not None:
            try:
                disp.canvas = saved
                disp._place()
            except Exception:
                pass
