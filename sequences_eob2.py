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
sequences_eob2.py - (trilogy build) Eye of the Beholder 2's sequences, DOS
VGA version: the intro, the finale with the credits, and the short scenes
in the dialogue box.

Ported from ScummVM's DarkmoonSequenceHelper and DarkMoonEngine's
seq_playIntro / seq_playFinale / seq_playCredits / seq_nightmare /
seq_kheldran / seq_dranDragonTransformation
(engines/kyra/sequence/sequences_darkmoon.cpp). The EGA, PC-98, FM Towns,
Amiga and Chinese branches are left out.

As in sequences.py, a sequence is a generator on a sequences.SeqScreen: it
yields the milliseconds to wait whenever page 0 should be shown, so
play_fullscreen and CutsceneDialog run it unchanged. The helper keeps its
own clock (`now`, advanced by every wait it yields) for what the original
timed with getMillis: the street's scroll, the delayed palette fades and
the song's markers.

No Pygame here.
"""

from __future__ import annotations

import audio
from assets import read_game_file
from formats import decode_cps, decode_image, load_palette
from games.eob2 import sequence_data as SD
from sequences import TICK

DIM17 = (8, 150, 304, 50)        # the screen dims the sequences use (_screenDimTableIntl): text,
DIM18 = (8, 8, 304, 128)         # and the picture
TEXT_LINE_H = 9                  # getFontHeight() + 1 (FONT8)
SCROLL_STEP_MS = 18              # hScroll: one column every 18 ms
SCROLL_LAST = 279
MARKER_FALLBACK_MS = 2000        # (our addition) a song marker's wait when the song's file isn't there


def _vga(pal6) -> list:
    """6-bit DAC values -> the 0..255 colours SeqScreen shows (as formats.load_palette)."""
    return [(((r & 63) << 2) | ((r & 63) >> 4), ((g & 63) << 2) | ((g & 63) >> 4), ((b & 63) << 2) | ((b & 63) >> 4))
            for r, g, b in pal6]


def _pal6(data: bytes) -> list:
    """A 768-byte palette as 256 (r, g, b) 6-bit tuples."""
    raw = bytes(v & 0x3F for v in data[:768])
    return [tuple(raw[i:i + 3]) for i in range(0, 768, 3)]


class _Config:
    """DarkmoonSequenceHelper::Config, DOS VGA."""

    def __init__(self, mode: str):
        intro = mode == "intro"
        self.strings = SD.INTRO_STRINGS if intro else SD.FINALE_STRINGS
        self.cps = SD.INTRO_CPS if intro else SD.FINALE_CPS
        self.palettes = SD.INTRO_PALETTES if intro else SD.FINALE_PALETTES
        self.anim = SD.INTRO_ANIM if intro else SD.FINALE_ANIM
        self.shapes = SD.INTRO_SHAPES if intro else SD.FINALE_SHAPES
        self.load_scene_pal = not intro
        self.pal_fading = not intro
        self.anim_restore_pal = intro
        self.shape_bg_fading = intro
        self.anim_pal_offs = 0 if intro else 1
        self.cmd1_frame = 0 if intro else 18
        self.cmd5_set_pal = not intro
        self.cmd5_alt_page = 2 if intro else 6


class Helper:
    """DarkmoonSequenceHelper (DOS VGA). `skip()` says the player has asked
    to skip: then every method returns at once, as the original's skipFlag
    checks."""

    def __init__(self, seq, mode: str, skip=lambda: False):
        import hud
        self.s = seq
        while len(seq.pages) < 8:                    # (the finale loads onto page 7: loadScene(6, 6) -> 6 | 1)
            page = bytearray(64000)
            if seq.record:
                import drawlist
                drawlist.attach(page)
            seq.pages.append(page)
            seq.live.append(False)
        self.mode = mode
        self.skip = skip
        self.cfg = _Config(mode)
        self.now = 0                                 # (our clock, ms: what every wait has added up to)
        # (trilogy build, E10b) the Amiga option: the Amiga's branches of the sequences
        self.amiga = audio.is_amiga()
        self.snd_next_track, self.snd_next_marker, self.amiga_song_start = 1, 0, 0
        data_dir = seq.data_dir
        self.pal = [[(0, 0, 0)] * 256 for _ in range(13)]
        for i, name in enumerate(self.cfg.palettes):
            data = read_game_file(data_dir, name)
            if data:
                self.pal[i] = _pal6(data)
        self.pal[10] = [(63, 63, 63)] * 256
        col = read_game_file(data_dir, "PALETTE.COL")
        if col:
            self.pal[12] = _pal6(col)
        fading = read_game_file(data_dir, "FADING.DAT")
        self.fading = [bytes(fading[i * 256:(i + 1) * 256]) for i in range(7)] if fading else [bytes(range(256))] * 7
        self.shapes = [None] * 54
        font = read_game_file(data_dir, "FONT8.FNT")
        self.font = hud.Font.parse(bytes(font), "FONT8") if font else None
        self.fade_rate = 0
        self.fade_index = 0
        self.fade_timer = 0
        self.scroll_start = None                     # (hScroll's start, on our clock; None: not scrolling)
        self.scroll_state = -1
        self.song = None                             # (file, track, our clock when it started)
        self.printed = []                            # (the strings shown, in order: for the tests)
        self.credits_drawn = []                      # (the credits' lines drawn, frame by frame: for the tests)
        self.credit_shapes = []
        self.heroes_shown = self.credits_started = False
        self.s.cur = 0
        self.set_palette(0)

    # --- time --------------------------------------------------------------------------------

    def advance(self, ms: int) -> int:
        self.now += ms
        return ms

    def delay(self, ticks: int):
        """delay: wait `ticks` ticks - running the finale's delayed palette
        fade, or the intro's street scroll, meanwhile."""
        if self.skip():
            return
        left = ticks * TICK
        while left > 0:
            if self.skip():
                return
            if self.cfg.pal_fading:
                step = min(TICK, left)
            else:
                step = min(SCROLL_STEP_MS if self.scroll_start is not None else TICK, left)
            yield self.advance(step)
            left -= step
            if self.cfg.pal_fading:
                self.process_delayed_fade()
            elif self.scroll_start is not None:
                self.h_scroll()

    def wait(self, ms: int):
        """A plain wait (delayUntil / delayMillis)."""
        if ms > 0 and not self.skip():
            yield self.advance(ms)

    # --- the song --------------------------------------------------------------------------

    # --- the Amiga option (E10b): its own songs, fades and pace ------------------------------

    AMIGA_INTERVAL = (0, 1015, 4461, 1770)          # updateAmigaSound: driver ticks per tune
    AMIGA_TICK_MS = 20                              # (the driver's 50 a second)

    def amiga_song(self, track: int) -> None:
        """snd_playSong on the Amiga: playTrack; the driver's counter restarts."""
        if self.amiga and not self.skip():
            self.amiga_song_start = self.now
            if not getattr(self, "replaced", False):
                audio.amiga_track(track)

    def amiga_fade(self, delay: int = 160):
        """beginFadeOut(delay) (snd_fadeOut: 160): it waits for the fade."""
        if self.amiga and not self.skip():
            audio.fade_out(delay)
            yield self.advance(audio.fade_ms(delay))

    def update_amiga_sound(self) -> None:
        """DarkmoonSequenceHelper::updateAmigaSound: the finale's tunes in
        turn, each when the one before has played its time."""
        if not self.amiga or not audio.music_on() or getattr(self, "replaced", False):
            return
        if (self.now - self.amiga_song_start) // self.AMIGA_TICK_MS < self.snd_next_marker:
            return
        audio.amiga_track(self.snd_next_track)
        self.amiga_song_start = self.now
        self.snd_next_track += 1
        if self.snd_next_track == 4:
            self.snd_next_track = 1
        self.snd_next_marker = self.AMIGA_INTERVAL[self.snd_next_track]

    def start_song(self, track: int, file: str | None = None, cue: str | None = None) -> None:
        """snd_playSong: the song starts now (its markers count from here).
        (E11a, our addition) `cue`: a music file for it plays instead, if
        there's one - the markers still pace the scenes."""
        if self.amiga:                               # (E10b) the Amiga's own songs: amiga_song
            self.song = None
            if cue and not self.skip() and audio.replacement(cue):
                self.replaced = True                 # (E11a) a music file plays instead of the Amiga's tunes
            return
        file = file or audio.current_sound_file()
        self.song = (file, track, self.now)
        if not self.skip() and not (cue and audio.replacement(cue)):
            audio.music(file, track)

    def _marker_time(self, n: int) -> int:
        if self.song is None:
            return self.now
        file, track, start = self.song
        times = audio.trigger_times(file, track, data_dir=self.s.data_dir)
        if not times:                                # (our addition: no song file, 2 s a marker)
            return max(self.now, self.now + MARKER_FALLBACK_MS) if n else self.now
        if n <= len(times):
            return start + times[n - 1]
        return start + times[-1] + MARKER_FALLBACK_MS * (n - len(times))

    def wait_marker(self, n: int, intro_anim: bool = False):
        """waitForSongNotifier: until the song's trigger reaches n. (Our change:
        the time is computed from the song - audio.trigger_times - so the pace
        is kept with the music off; the original didn't wait then.)"""
        if self.skip() or self.amiga:                # (the Amiga: waitForSongNotifier returns at once)
            return
        end = self._marker_time(n)
        seq = 0
        while self.now < end and not self.skip():
            if intro_anim:
                yield from self.anim(30 | seq)
                seq ^= 1
                if self.now >= end:
                    break
            if self.cfg.pal_fading:
                self.process_delayed_fade()
            yield self.advance(min(TICK, end - self.now))

    # --- scenes ----------------------------------------------------------------------------

    def load_scene(self, index: int, page: int, ignore_palette: bool = False) -> None:
        """loadScene: the scene's CPS onto page | 1 (its palette, if it has
        one, into palette 0 unless ignored), its shapes cut, then copied to
        `page`."""
        name = self.cfg.cps[index]
        data = read_game_file(self.s.data_dir, name)
        src = page | 1
        if data:
            _payload, embedded = decode_cps(bytes(data))
            self.s.load_bitmap(name, src)
            if embedded and len(embedded) >= 768 and not ignore_palette:
                self.pal[0] = _pal6(embedded)
        else:
            self.s.clear(src)
        for idx, x8, y, w8, h in self.cfg.shapes.get(index, ()):
            self.shapes[abs(idx)] = self.s.shape_of(src, x8, y, w8, h)
        if src != page:
            self.s.copy_page(src, page)

    def update(self, src_page: int) -> None:
        """update: the scene (304 x 128) onto the screen at (8, 8)."""
        if self.skip():
            return
        self.s.copy(0, 0, 8, 8, 304, 128, src_page, 0)
        self.set_palette_without_text(0)

    # --- palettes --------------------------------------------------------------------------

    def set_palette(self, index: int) -> None:
        self.screen_pal = list(self.pal[index])
        self.s.palette = _vga(self.screen_pal)

    def copy_palette(self, src: int, dst: int) -> None:
        self.pal[dst] = list(self.pal[src])

    def set_palette_without_text(self, index: int) -> None:
        """setPaletteWithoutTextColor: palette `index`, keeping palette 0's
        colour 255 (the text's)."""
        if self.skip():
            return
        if self.pal[11][:255] == self.pal[index][:255]:
            return
        self.pal[11] = list(self.pal[index][:255]) + [self.pal[0][255]]
        self.set_palette(11)

    def fade_palette(self, index: int, ticks: int):
        """fadePalette: from the shown palette to palette `index` over `ticks`
        ticks, in steps of about 30 ms (Screen::fadePalette)."""
        if self.skip():
            return
        total = ticks * TICK
        steps = max(1, round(total / 30))
        start = list(self.screen_pal)
        target = self.pal[index]
        done = 0
        for i in range(1, steps + 1):
            if self.skip():
                return
            t = i / steps
            self.screen_pal = [tuple(round(a + (b - a) * t) for a, b in zip(c0, c1)) for c0, c1 in zip(start, target)]
            self.s.palette = _vga(self.screen_pal)
            ms = round(total * i / steps) - done
            done += ms
            yield self.advance(ms)
        self.set_palette(index)

    def init_delayed_fade(self, pal_index: int, rate: int) -> None:
        """initDelayedPaletteFade."""
        self.pal[11] = list(self.pal[0])
        self.fade_index = pal_index
        self.fade_rate = rate
        self.fade_timer = self.now + 2 * TICK

    def process_delayed_fade(self) -> bool:
        """processDelayedPaletteFade: palette 0 one step (rate) nearer the
        target, every 3 ticks (delayedFadePalStep: all but the last colour)."""
        if self.skip():
            return True
        if not self.fade_rate or self.now <= self.fade_timer:
            return False
        target, cur = self.pal[self.fade_index], self.pal[0]
        changed = False
        new = []
        for i in range(256):
            if i == 255:
                new.append(cur[i])
                continue
            c = []
            for a, b in zip(cur[i], target[i]):
                d = min(abs(b - a), self.fade_rate)
                if d:
                    changed = True
                c.append(a + d if a < b else a - d)
            new.append(tuple(c))
        if changed:
            self.pal[0] = new
            self.set_palette_without_text(0)
            self.fade_timer = self.now + 3 * TICK
        else:
            self.fade_rate = 0
        return False

    # --- text ----------------------------------------------------------------------------------

    def _clear_text(self) -> None:
        x, y, w, h = DIM17
        self.s.fill(x, y, x + w - 1, y + h - 1, 0, page=0)

    def print_text(self, index: int, colour: int) -> None:
        """printText: palette 0's colour 255 becomes `colour`'s, and the
        string is drawn centred in screen dim 17, line by line (\\r), in 255."""
        if self.skip():
            return
        self._clear_text()
        self.pal[0][255] = self.pal[0][colour]
        self.set_palette(0)
        self.printed.append(index)
        text = self.cfg.strings[index] or ""
        if self.font is None:
            return
        y = DIM17[1]
        cols = DIM17[2] // 8
        for line in text.split("\r"):
            x = (1 + ((cols - len(line)) >> 1)) << 3
            self.font.draw(self.s.pages[0], line, x, y, 255)
            y += TEXT_LINE_H

    def fade_text(self):
        """fadeText: colour 255 fades to black, 8 a tick (fadeTextColor), and
        the text strip is cleared."""
        if self.skip():
            self._clear_text()
            self.pal[0][255] = (0, 0, 0)
            return
        while True:
            c = self.pal[0][255]
            if c == (0, 0, 0):
                break
            self.pal[0][255] = tuple(v - 8 if v > 8 else 0 for v in c)
            self.set_palette(0)
            yield self.advance(TICK)
            if self.skip():
                break
        self.pal[0][255] = (0, 0, 0)
        self.set_palette(0)
        self._clear_text()

    # --- the street's scroll ---------------------------------------------------------------------

    def h_scroll(self, restart: bool = False) -> int:
        """hScroll: the street moves a column left every 18 ms, the next
        column coming in from page 2; 279 is the end."""
        if restart:
            self.scroll_start = self.now
            self.scroll_state = -1
        elif self.scroll_start is None:
            return 0
        state = min(SCROLL_LAST, max(0, (self.now - self.scroll_start) // SCROLL_STEP_MS))
        if state != self.scroll_state:
            self.s.copy(9, 8, 8, 8, 303, 128, 0, 0)
            self.s.copy(state, 0, 311, 8, 1, 128, 2, 0)
        self.scroll_state = state
        if state == SCROLL_LAST:
            self.scroll_start = None
            self.scroll_state = -1
        return state

    # --- animation commands ------------------------------------------------------------------

    def anim(self, index: int, delay: int = -1):
        """animCommand: run the scene's command list `index`."""
        if self.skip():
            return
        yield from self.commands(self.cfg.anim[index], delay)

    def _draw(self, page: int, shape, x: int, y: int, clip=None) -> None:
        if shape is not None:
            self.s.draw(page, shape, x, y, clip=clip or (0, 0, 320, 200))

    def commands(self, cmds, delay: int = -1):
        """The commands (DarkMoonAnimCommand tuples) of animCommand, VGA."""
        cfg = self.cfg
        for cmd, obj, x1, y1, ticks, pal, x2, y2, w, h in cmds:
            if cmd == 0xFF or self.skip():
                break
            self.update_amiga_sound()
            pal_index = pal + cfg.anim_pal_offs
            x = x1 >> 1 if x1 >= 320 else x1
            y = y1
            if cmd == 0:                                           # flash the palette
                if pal:
                    self.set_palette_without_text(pal_index)
                yield from self.delay(ticks)
                if cfg.anim_restore_pal and pal:
                    self.set_palette_without_text(0)
            elif cmd == 1:                                         # a shape, then the background back
                shape = self.shapes[obj]
                if shape is None:
                    continue
                w8, sh = shape.w // 8, shape.h
                if cfg.cmd1_frame == 18:
                    self._draw(0, shape, x, y, clip=DIM18)
                    rx = x - 8
                    if rx < 0:
                        w8 -= (-rx >> 3) + 1
                        rx = 0
                    if pal:
                        self.set_palette_without_text(pal_index)
                    yield from self.delay(ticks)
                    self.s.copy(rx, y - 8, rx + 8, y, (w8 + 1) << 3, sh, 2, 0)
                else:
                    self._draw(0, shape, x, y)
                    if pal:
                        self.set_palette_without_text(pal_index)
                    yield from self.delay(ticks)
                    if pal:
                        self.set_palette_without_text(0)
                    self.s.copy(x - 8, y - 8, x, y, (w8 + 1) << 3, sh, 2, 0)
            elif cmd == 2:                                         # a shape
                self._draw(self.s.cur, self.shapes[obj], x, y)
                if pal:
                    self.set_palette_without_text(pal_index)
                yield from self.delay(ticks)
                if cfg.anim_restore_pal and pal:
                    self.set_palette_without_text(0)
            elif cmd in (3, 4):                                    # a shape faded over the background
                if not cfg.shape_bg_fading:
                    continue
                shape = self.shapes[obj]
                if shape is None:
                    continue
                sw, shh = shape.w + 8, shape.h
                if pal_index:
                    self.s.copy(x1 - 8, y1 - 8, 0, 0, sw, shh, 2, 4)
                    self._fade_shape(4, shape, x1 & 7, 0, self.fading[pal_index - 1])
                    self.s.copy(0, 0, x1, y1, sw, shh, 4, 0)
                else:
                    self.s.copy(x1 - 8, y1 - 8, x1, y1, sw, shh, 2, 0)
                yield from self.wait(ticks * TICK)
            elif cmd == 5:                                         # copy a region
                if cfg.cmd5_set_pal and pal:
                    self.set_palette_without_text(pal_index)
                self.s.copy(x2 << 3, y2, x1, y1, w << 3, h, cfg.cmd5_alt_page if obj else 2, 0)
                yield from self.delay(ticks)
            elif cmd == 6:                                         # a sound
                if obj != 0xFF:
                    audio.play(obj)
            elif cmd == 7:                                         # the background back (EGA)
                yield from self.delay(ticks)
                shape = self.shapes[obj]
                if shape is not None:
                    self.s.copy(x1 - 8, y1 - 8, x1, y1, shape.w + 8, shape.h, 2, 0)
        if delay > 0:
            yield from self.delay(delay)

    def _fade_shape(self, page: int, shape, x: int, y: int, table: bytes) -> None:
        """drawShape with background fading (enableShapeBackgroundFading,
        setShapeFadingLevel(1)): where the shape has a pixel, the background
        is darkened through the fading table."""
        d = self.s.pages[page]
        for r in range(shape.h):
            yy = y + r
            if not 0 <= yy < 200:
                continue
            for c in range(shape.w):
                if shape.pixels[r * shape.w + c]:
                    xx = x + c
                    if 0 <= xx < 320:
                        o = yy * 320 + xx
                        d[o] = table[d[o]]


# --- The intro (seq_playIntro, DOS VGA) --------------------------------------------------------

INTRO_SONG = 12
INTRO_TEXT1, INTRO_TEXT2 = 16, 15         # the narrator's colour and the speakers'


def _clear_dim(h: Helper, dim, colour: int, page: int = 0) -> None:
    """setClearScreenDim / clearCurDim: the dim's rectangle in its col2."""
    x, y, w, hh = dim
    h.s.fill(x, y, x + w - 1, y + hh - 1, colour, page=page)


def intro(s, skip=lambda: False, helper: Helper | None = None):
    """DarkMoonEngine::seq_playIntro, the DOS VGA path: the street, the
    note, Khelben's tower and study, the coin; paced by the song's markers
    (Helper.wait_marker). `helper`: one made by the caller (the tests)."""
    h = helper or Helper(s, "intro", skip)
    intro_file = SD.SOUND_FILES_INTRO[0] + ".ADL"
    audio.load_sound_file(intro_file, s.data_dir)
    s.clear(0)
    if not skip():
        audio.stop()
    a = h.anim
    h.load_scene(4, 2)
    h.load_scene(0, 2)
    yield from h.delay(1)
    if not skip():
        h.start_song(INTRO_SONG, intro_file, "intro")      # (named: a missing file mustn't time it by another song)
        h.amiga_song(INTRO_SONG)                   # (E10b: the Amiga's INTRO1A)
    s.copy(0, 0, 8, 8, 304, 128, 2, 0)
    h.set_palette(9)
    yield from h.fade_palette(0, 3)
    _clear_dim(h, DIM17, 0, page=2)
    _clear_dim(h, DIM17, 0)
    yield from h.delay(18)
    yield from a(3)
    yield from h.delay(18)
    yield from a(6, 18)
    yield from a(0)
    yield from h.wait_marker(1)
    yield from a(11)
    yield from a(7, 6)
    yield from a(2, 6)
    yield from h.wait_marker(2)
    for i in (38, 3, 8):
        yield from a(i)
    yield from a(1, 10)
    yield from a(0, 6)
    yield from a(2)
    yield from h.wait_marker(3)
    _clear_dim(h, DIM17, 0)
    _clear_dim(h, DIM17, 0, page=2)
    yield from a(40)
    yield from a(7, 18)

    c1, c2 = INTRO_TEXT1, INTRO_TEXT2
    h.print_text(0, c1)
    yield from a(7, 90)
    yield from h.fade_text()
    h.print_text(1, c1)
    yield from a(8)
    yield from a(2, 72)
    yield from h.fade_text()
    h.print_text(2, c1)
    yield from a(2)
    yield from a(6, 36)
    yield from a(3)
    yield from h.fade_text()
    h.print_text(3, c1)
    h.load_scene(1, 2)
    yield from h.wait_marker(4)

    if not skip():                                     # the street scrolls by
        end = h.now
        i = h.h_scroll(restart=True)
        while i != 279 and not skip():
            end += 18
            if i == 96:
                yield from a(42)                   # (the Amiga's 39 at 4, 24, 36: the PC's picture kept)
            elif i == 200 and not h.amiga:         # (the Amiga's scroll has no sound)
                audio.play(11)
            if h.now < end:
                yield h.advance(end - h.now)
            i = h.h_scroll()
    s.copy(8, 8, 0, 0, 304, 128, 0, 2)
    yield from a(4)
    yield from h.fade_text()
    yield from h.delay(10)

    h.load_scene(2, 2)
    h.update(2)
    yield from h.delay(10)
    h.print_text(4, c1)
    yield from h.delay(25)
    h.load_scene(3, 2)
    yield from h.delay(54)
    yield from a(13)
    s.copy(104, 16, 96, 8, 120, 100, 0, 2)
    yield from h.fade_text()

    h.print_text(5, c2)
    for i in (10, 10, 9, 9):
        yield from a(i)
    yield from h.fade_text()
    h.print_text(6, c2)
    for i in (10, 10, 10, 9):
        yield from a(i)
    yield from a(14)
    yield from h.amiga_fade()                          # (E10b, the Amiga: beginFadeOut())
    h.load_scene(5, 2)
    if not skip():
        yield from h.wait_marker(5)
        yield from h.fade_text()
        s.clear(0)
        h.amiga_song(14)                               # (the Amiga: song 14 instead of the marker)
    for _ in range(6):
        yield from a(15)

    h.load_scene(6, 2)                                 # Khelben's study
    h.load_scene(7, 2)
    s.clear(0)
    h.update(2)
    if not skip():
        h.amiga_song(15)                               # (E10b, the Amiga)
    yield from a(16)
    h.print_text(7, c2)
    for i in (16, 17, 16, 16, 16):
        yield from a(i)
    yield from h.fade_text()
    yield from a(16)

    h.load_scene(8, 2, True)
    h.update(2)
    yield from a(32)
    h.print_text(8, c2)
    for i in (33, 33, 32, 32, 32, 32):
        yield from a(i)
    yield from h.fade_text()
    h.print_text(9, c2)
    for i in (33, 43, 33, 32, 32, 32):
        yield from a(i)
    yield from h.fade_text()
    h.print_text(10, c2)
    for i in (33, 33, 33, 33, 32, 32):
        yield from a(i)
    yield from h.fade_text()

    h.load_scene(9, 2)
    yield from h.wait_marker(6)
    h.update(2)
    yield from a(34)
    h.print_text(11, c2)
    for i in (34, 34, 34, 35, 34, 34, 34, 34):
        yield from a(i)
    yield from h.fade_text()

    h.load_scene(12, 2)
    h.update(2)
    h.load_scene(6, 2, True)
    yield from a(18)
    for text, anims in ((12, (19, 20, 22, 19, 20, 18)), (13, (20, 19, 23, 24, 20, 19, 17, 18)),
                        (14, (19, 20, 20, 18, 25, 18, 18))):
        h.print_text(text, c2)
        for i in anims:
            yield from a(i)
        yield from h.fade_text()
    yield from a(18)
    yield from a(18)
    h.print_text(15, c2)
    for i in (28, 19, 20, 18, 18):
        yield from a(i)
    yield from h.fade_text()

    h.load_scene(10, 2)                                # the coin
    s.clear(0)
    yield from a(37, 18)
    yield from a(36, 36)
    h.load_scene(12, 2)
    s.clear(0)
    h.update(2)
    h.load_scene(11, 2, True)
    h.print_text(16, c2)
    for i in (19, 20, 20, 18, 18):
        yield from a(i)
    yield from h.fade_text()
    h.print_text(17, c2)
    for i in (19, 20, 19, 18, 18):
        yield from a(i)
    yield from h.fade_text()
    yield from a(18)
    h.print_text(18, c2)
    for i in (20, 27, 20, 19, 18, 18):
        yield from a(i)
    yield from h.fade_text()
    yield from a(18)
    h.print_text(19, c2)
    for i in (19, 19, 20, 18):
        yield from a(i)
    yield from h.fade_text()
    yield from a(29)
    yield from h.wait_marker(7)
    yield from a(30)
    yield from a(31)
    yield from h.wait_marker(8, True)
    if not skip():
        yield from h.amiga_fade()                      # (E10b, the Amiga: the magic hands' fade)

    if skip():
        audio.stop()
    else:                                              # the flash as they're sent off
        _clear_dim(h, DIM17, 0)
        audio.play(14)
        yield from h.fade_palette(10, 1)
        _clear_dim(h, DIM18, 15)
        yield from h.delay(6)
        yield from h.fade_palette(9, 1)
        s.clear(0)
    yield from h.fade_palette(9, 10)
    _finish(h)


def _finish(h: Helper) -> None:
    """~DarkmoonSequenceHelper: the page cleared; (our addition) and the
    palette left black, so a skipped sequence leaves nothing stale behind."""
    h.s.clear(0)
    h.set_palette(9)


# --- The finale (seq_playFinale, seq_playCredits; DOS VGA) --------------------------------------

FINALE_SONG = 1
CREDITS_CUE = "endcredits"      # (E11a, our addition) the music files' name for the end credits
FINALE_TEXT1, FINALE_TEXT2 = 10, 15
FIN_PORTRAIT_POS = (0x50, 0x50, 0xD0, 0x50, 0x50, 0x90, 0xD0, 0x90, 0x90, 0x50, 0x90, 0x90)
CREDITS_COL1, CREDITS_COL2 = 12, 240      # the shadow and the letters
CREDITS_MAX_ITEMS = 35


def _blit_text(page: bytearray, font, text: str, x: int, y: int, colour: int) -> None:
    """printText, clipped to the page (the credits' lines go above the top)."""
    for ch in text:
        c = ord(ch)
        if c < len(font.offsets):
            src = font.offsets[c]
            for row in range(font.height):
                yy = y + row
                if not 0 <= yy < 200:
                    continue
                bits = font.data[src + row]
                for col in range(font.width):
                    xx = x + col
                    if bits & (0x80 >> col) and 0 <= xx < 320:
                        page[yy * 320 + xx] = colour
        x += font.width


def credits(h: Helper, data: bytes, backup: int = 2, temp: int = 6, speed: int = 2):
    """seq_playCredits: CREDITS.TXT rolls up through screen dim 18 - lines
    end at a NUL (or CR); "\\x01" starts a line in the small font, "\\x02 n"
    is a picture (shape n - 1); a line every half tick... until the last has
    come in and been seen. A key ends it (skip)."""
    import hud
    s = h.s
    dx, dy, dw, dh = DIM18
    font8 = h.font
    f6 = read_game_file(s.data_dir, "FONT6.FNT")
    font6 = hud.Font.parse(bytes(f6), "FONT6") if f6 else font8
    if not data or font8 is None:
        return
    s.copy(dx, dy, dx, dy, dw, dh, 0, backup)
    items = [None] * (CREDITS_MAX_ITEMS + 2)
    items[0] = {"y": 0, "size": 0}
    pos, i = 0, 0
    end = h.now
    while True:
        while h.now < end and not h.skip():
            h.process_delayed_fade()
            yield h.advance(min(TICK, end - h.now))
        end = h.now + ((speed * TICK) >> 1)
        h.update_amiga_sound()
        while i < CREDITS_MAX_ITEMS and pos < len(data) and data[pos]:
            next_y = items[i]["y"] + items[i]["size"] + (items[i]["size"] >> 2) if i else dh
            q = data.find(b"\r", pos)
            if q < 0:
                q = data.find(b"\0", pos)
            if q < 0:
                q = len(data)
            line = data[pos:q]
            pos = q + 1
            item = {"y": next_y}
            if line[:1] == b"\x02":
                n = line[1] - 1 if len(line) > 1 else 0
                shape = h.shapes[n] if 0 <= n < len(h.shapes) else None
                item.update(kind="shape", shape=shape, index=n, size=shape.h if shape else 0,
                            x=(dw - (shape.w if shape else 0)) >> 1)
            else:
                small = line[:1] == b"\x01"
                text = (line[1:] if small else line).decode("latin-1")
                size = 6 if small else font8.width
                item.update(kind="text", text=text, font=font6 if small else font8, size=size,
                            x=((dw - len(text) * size) >> 1) + 1)
            items[i + 1] = item
            i += 1
        s.copy(dx, dy, dx, dy, dw, dh, backup, temp)
        for k in range(1, i + 1):
            it = items[k]
            if it["y"] < dh:
                if it["kind"] == "shape":
                    if it["shape"] is not None:
                        s.draw(temp, it["shape"], dx + it["x"], dy + it["y"], clip=DIM18)
                        h.credit_shapes.append(it["index"])
                else:
                    page = s.pages[temp]
                    _blit_text(page, it["font"], it["text"], dx + it["x"] - 1, dy + it["y"] + 1, CREDITS_COL1)
                    _blit_text(page, it["font"], it["text"], dx + it["x"], dy + it["y"], CREDITS_COL2)
                    h.credits_drawn.append(it["text"])
            it["y"] -= max(1, speed >> 1)
        s.copy(dx, dy, dx, dy, dw, dh, temp, 0)
        if i and -items[1]["size"] > items[1]["y"]:
            items[1:i + 1] = items[2:i + 1] + [None]
            i -= 1
        if i < CREDITS_MAX_ITEMS and i and items[i]["y"] + items[i]["size"] < dy + dh and not (
                pos < len(data) and data[pos]):
            break
        h.process_delayed_fade()
        if h.skip() or not i:
            break
        yield h.advance(0) or 1                    # (a frame shown; the half-tick is waited above)


def credits_data(data_dir) -> tuple:
    """The credits to roll, and where they came from: CREDITS.TXT from the
    game's folder, as seq_playFinale reads it - or ScummVM's built-in copy
    (kEoB2CreditsData) if there's none, or (our fix) if the file's line
    breaks have been stripped (a copy with no CR: it would roll as one line;
    the built-in copy is the same text with its 280 line ends)."""
    data = read_game_file(data_dir, "CREDITS.TXT")
    if data and (b"\r" in data or data.count(b"\0") > 1):
        return bytes(data), "file"
    return SD.CREDITS_DATA, "built-in"


def finale(s, party, face, skip=lambda: False, reset_skip=lambda: None, helper: Helper | None = None):
    """DarkMoonEngine::seq_playFinale, the DOS VGA path: Dran's end, Khelben,
    the temple destroyed, the farewell; the credits (CREDITS.TXT); then the
    heroes - the party's faces at finPortraitPos, places 5 and 6 in a frame -
    until a key. `face(c)` gives a character's face picture (hud.Shape). A key
    ends each part (skip); `reset_skip` is the original's resetSkipFlag: the
    next part then plays. (Decision 3: the final save is E9's.)"""
    from sequences import Shape, crossfade
    audio.select_set("finale")              # (E10b) selectAudioResourceSet(kMusicFinale) (eobcommon.cpp:698)
    h = helper or Helper(s, "finale", skip)
    h.heroes_shown = h.credits_started = False
    a = h.anim
    s.clear(0)
    s.clear(2)
    h.set_palette(9)
    finale_file, credits_file = (name + ".ADL" for name in SD.SOUND_FILES_FINALE)
    audio.load_sound_file(finale_file, s.data_dir)
    if not skip():
        audio.stop()
    yield from h.delay(3)
    c1, c2 = FINALE_TEXT1, FINALE_TEXT2

    h.load_scene(0, 2)                                   # the dragon
    yield from h.delay(18)
    if not skip():
        h.start_song(FINALE_SONG, finale_file, "finale")        # (the Amiga: none - updateAmigaSound starts its tunes)
    h.update(2)
    h.load_scene(1, 2)
    for i in (0, 0, 2, 2, 2, 1, 2, 2):
        yield from a(i)
    h.print_text(0, c1)
    for _ in range(7):
        yield from a(2)
    yield from h.fade_text()
    yield from a(2)
    yield from h.wait_marker(1)

    h.print_text(1, c1)                                  # Khelben comes
    for i in (4, 2, 2, 2):
        yield from a(i)
    yield from h.fade_text()
    h.print_text(2, c2)
    for i in (5, 5, 5, 5, 2, 2):
        yield from a(i)
    yield from h.fade_text()
    yield from a(6)
    for text, n in ((3, 5), (4, 4), (5, 4), (6, 3), (7, 4), (8, 4)):
        h.print_text(text, c2)
        for _ in range(n):
            yield from a(5)
        yield from a(2)
        yield from a(2)
        yield from h.fade_text()

    h.load_scene(2, 2)
    h.update(2)
    h.load_scene(3, 2)
    s.copy(8, 8, 0, 0, 304, 128, 0, 2)
    h.print_text(9, c2)
    for i in (7, 8, 7):
        yield from a(i)
    yield from a(7, 36)
    yield from h.fade_text()
    h.print_text(10, c2)
    for i in (7, 7, 7, 8, 7):
        yield from a(i)
    yield from a(7, 36)
    yield from a(8, 18)
    yield from h.fade_text()
    h.print_text(11, c2)
    yield from a(7, 18)
    yield from a(9, 18)
    yield from a(8, 18)
    yield from h.fade_text()

    h.load_scene(7, 2)
    h.copy_palette(3, 0)
    h.load_scene(4, 2)
    yield from h.wait_marker(2)
    s.clear(0)
    h.update(2)
    h.load_scene(8, 2)
    h.load_scene(6, 6)
    yield from h.delay(10)
    h.print_text(12, c1)
    yield from h.delay(90)
    yield from h.fade_text()
    yield from h.wait_marker(3)

    if not skip():                                       # the mages' assault
        audio.play(7)
    yield from h.delay(8)
    yield from a(10)
    yield from a(13)
    h.init_delayed_fade(4, 1)
    for i in (14, 13, 14, 14, 13):
        yield from a(i)
    h.init_delayed_fade(2, 1)
    for i in (15, 14, 13, 15, 15, 11):
        yield from a(i)
    for text in (13, 14):
        h.print_text(text, c1)
        yield from h.delay(72)
        yield from h.fade_text()
    yield from h.wait_marker(4)
    if not skip():
        audio.play(7)
    yield from h.delay(8)
    yield from a(10)
    h.init_delayed_fade(5, 1)
    for i in (13, 14, 13, 14, 13, 13, 14, 14, 13, 12, 16, 16, 16, 16, 17, 18):
        yield from a(i)
    h.print_text(15, c1)                                 # the temple is gone
    h.init_delayed_fade(6, 1)
    yield from h.delay(36)
    if not skip():
        audio.play(11)
    yield from h.delay(54)
    yield from h.fade_text()
    h.load_scene(12, 2)
    yield from h.wait_marker(5)

    if not skip():
        audio.play(6)
        h.set_palette_without_text(0)
        yield from crossfade(s, 0, 0, 8, 8, 304, 128, 2, 0)
        h.advance(0)
    yield from h.delay(18)
    h.print_text(16, c2)
    yield from a(20)
    yield from a(19)
    yield from a(19, 36)
    if not skip():
        audio.play(12)
    yield from h.fade_text()
    h.print_text(17, c2)
    yield from a(19)
    yield from a(20, 36)
    yield from h.fade_text()
    h.print_text(18, c2)
    if not skip():
        audio.play(11)
    for i in (20, 19, 19):
        yield from a(i)
    if not skip():
        audio.play(11)
    yield from h.delay(36)
    yield from h.fade_text()
    h.print_text(19, c2)
    yield from a(19)
    yield from a(19, 18)
    if not skip():
        audio.play(11)
    yield from a(20, 18)
    yield from h.fade_text()
    yield from h.delay(28)
    if not skip():
        audio.play(12)
    yield from h.delay(3)

    h.load_scene(5, 2)
    if skip():
        s.copy(0, 0, 8, 8, 304, 128, 2, 0)
    else:
        h.update_amiga_sound()
        audio.play(6)
        h.set_palette_without_text(0)
        yield from crossfade(s, 0, 0, 8, 8, 304, 128, 2, 0)
    for snd, ticks in ((12, 5), (11, 11), (12, 7), (11, 12)):
        if not skip():
            audio.play(snd)
        yield from h.delay(ticks)
    if not skip():
        audio.play(12)
    h.update_amiga_sound()
    reset_skip()

    h.credits_started = True                             # the credits
    h.load_scene(10, 2)
    h.load_scene(9, 2)
    if not h.amiga:                                      # (the Amiga's tunes play on)
        audio.stop()
    yield from h.delay(3)
    if not h.amiga:
        audio.load_sound_file(credits_file, s.data_dir)
    yield from h.delay(18)
    if not skip():
        h.start_song(FINALE_SONG, credits_file, CREDITS_CUE)
    data, source = credits_data(s.data_dir)
    if source != "file" and read_game_file(s.data_dir, "CREDITS.TXT"):
        print("[sequences] CREDITS.TXT has no line breaks (damaged?): rolling ScummVM's built-in credits")
    yield from credits(h, data)
    yield from h.delay(90)
    reset_skip()

    h.set_palette(11)                                    # the heroes
    yield from h.fade_palette(9, 10)
    s.clear(0)
    h.load_scene(11, 2)
    for i, c in enumerate(list(party)[:6]):
        if c is None or not getattr(c, "present", False):
            continue
        x, y = FIN_PORTRAIT_POS[i * 2], FIN_PORTRAIT_POS[i * 2 + 1]
        if i > 3:
            h._draw(2, h.shapes[6 + i], x - 16, y - 16)
        f = face(c)
        if f is not None:
            h._draw(2, Shape(f.width, f.height, f.pixels), x, y)
    s.copy(0, 0, 0, 0, 320, 200, 2, 0)
    h.set_palette(9)
    yield from h.fade_palette(0, 18)
    h.heroes_shown = True
    while not skip():
        h.update_amiga_sound()
        yield h.advance(TICK)
    audio.stop()
    reset_skip()
    yield from h.fade_palette(9, 10)
    _finish(h)


# --- The scenes in the dialogue box (seq_nightmare, seq_kheldran, seq_dranDragonTransformation) -----

DREAM_X, DREAM_Y, DREAM_DELAY = (0, 20, 0, 20), (0, 0, 96, 96), (12, 7, 7, 12)
S_OK, S_MORE = "OK", "MORE"


def nightmare(d):
    """seq_nightmare - resting on level 3: TEXT.DAT 99, the dream's frames
    (DREAM.CPS, in DREAM_STEPS' order), then TEXT.DAT 20 and OK. `d` is a
    scriptdialog.ScriptDialogue (picture, text, say, delay)."""
    yield from d.text(99, None)
    audio.play(54)
    for step in SD.DREAM_STEPS:
        if step == -1:
            break
        d.picture("DREAM", 0, DREAM_X[step], DREAM_Y[step], 0)
        yield from d.delay(DREAM_DELAY[step])
    yield from d.text(20, S_OK)


def kheldran(d):
    """seq_kheldran - the party has fallen, with script flag 0x100000:
    Kheldran's line, his frames (KHELDRAN.CPS), then TEXT.DAT 76 and OK."""
    yield from d.say(SD.KHELDRAN_STRINGS[0], None)
    d.picture("KHELDRAN", 0, 0, 0, 0)
    yield from d.text(20, S_MORE)
    audio.play(56)
    for x, y, ticks in ((20, 0, 10), (0, 96, 10), (20, 96, 7)):
        d.picture("KHELDRAN", 0, x, y, 0)
        yield from d.delay(ticks)
    yield from d.text(76, S_OK)


def dran_transformation(d):
    """seq_dranDragonTransformation - Dran dies on level 16 and becomes the
    dragon: the DRANX.CPS frames and TEXT.DAT 120."""
    d.picture("DRANX", 0, 0, 0, 0)
    yield from d.text(120, S_MORE)
    audio.play(56)
    for x, y, ticks in ((20, 0, 7), (0, 96, 7), (20, 96, 18)):
        d.picture("DRANX", 0, x, y, 0)
        yield from d.delay(ticks)
