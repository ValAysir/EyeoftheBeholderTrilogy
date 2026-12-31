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
aesop.cine - (EOB3 step E3-7) EOB3's films as CINE.EXE plays them (docs/eob3/cine_acf.md).

A Film runs its ACF scripts (ACF n animates BMA n) on two pages - page 0 the screen, page 1
the page being composed - and keeps time by its song: a tick per XMIDI callback (controller
119, value 127) once the script has started the song (PlaySong). The caller advances it
by real time (advance(ms)) and shows `screen` in `palette`; `music` is the song as an E3-5
Stream to render when there are AdLib timbres. Past the song's last callback, ticks go on
at its average rate, so a film never waits forever.
"""
from __future__ import annotations

from pathlib import Path

from aesop import story3
from aesop.acf import decode, AcfError
from aesop.gff import GffFile, GffError, palette as gff_palette, decode_bmp, decode_bma
from aesop.xmidi import parse, TICKS_PER_SECOND

W, H = 320, 200
FALLBACK_TICK_MS = 157          # no song: INTRO's average (1001 ticks in 157 s)
REFRESH_MS = 1000 / 70          # VGA's refresh: a palette fade's step
CB, CB_TICK = 119, 127
CC_FOR, CC_NEXT = 116, 117
MAX_SONG_MS = 10 * 60 * 1000    # a song looping forever: its callbacks this far
ORDER = {"INTRO.GFF": [1, 2, 3, 4, 5, 7, 6]}   # CINE.EXE's per-film order (0x3cc6); others: 1, 2, ...


def open_film(folder, name: str):
    """The film `name` (e.g. "LICH.GFF", any case) in the EOB3 folder, or None (logged)."""
    try:
        want = Path(name).name.upper()
        path = next((p for p in Path(folder).iterdir() if p.name.upper() == want and p.is_file()), None)
    except OSError:
        path = None
    if path is None:
        print(f"[eob3] the film {name} isn't in {folder}")
        return None
    try:
        return GffFile(path)
    except (GffError, OSError) as exc:
        print(f"[eob3] the film {name} can't be read: {exc}")
        return None


def callback_times(data: bytes) -> list[float]:
    """The song's tick callbacks as milliseconds from its start, its FOR/NEXT loops played
    out as aesop.music.Stream plays them (a loop forever: to MAX_SONG_MS)."""
    try:
        events = parse(data)[0].events
    except Exception:                          # noqa: BLE001 (no song: no callbacks)
        return []
    out, loops, i, tick = [], [], 0, 0
    limit = MAX_SONG_MS * TICKS_PER_SECOND // 1000
    while i < len(events) and tick <= limit:
        e = events[i]
        i += 1
        tick += e.delta
        if e.meta == 0x2F:
            break
        if e.status & 0xF0 != 0xB0:
            continue
        if e.d1 == CB and e.d2 == CB_TICK:
            out.append(tick * 1000 / TICKS_PER_SECOND)
        elif e.d1 == CC_FOR:
            loops.append([i, e.d2])
        elif e.d1 == CC_NEXT and loops:
            top = loops[-1]
            if e.d2 < 64:
                loops.pop()
            elif top[1] == 0:
                i = top[0]
            else:
                top[1] -= 1
                if top[1] == 0:
                    loops.pop()
                else:
                    i = top[0]
    return out


def _runs(pic):
    """A picture's drawn spans as (row, x0, x1), from its mask (cached on it)."""
    runs = getattr(pic, "_runs", None)
    if runs is None:
        runs, m, w = [], pic.mask, pic.width
        for y in range(pic.height):
            row = m[y * w:(y + 1) * w]
            x = row.find(1)
            while x >= 0:
                end = row.find(0, x)
                end = w if end < 0 else end
                runs.append((y, x, end))
                x = row.find(1, end)
        pic._runs = runs
    return runs


def _nearest_divisor(n: int, step: int) -> int:
    """CINE.EXE's 0x4f99: the divisor of n nearest to step (at least 1)."""
    if step <= 0 or n <= 0:
        return 1
    divs = [d for d in range(1, n + 1) if n % d == 0]
    return min(divs, key=lambda d: (abs(d - step), d))


class Film:
    def __init__(self, gff, timbres=None, rate: int = 44100) -> None:
        self.gff = gff
        self.timbres = timbres
        self.rate = rate
        self.screen = bytearray(W * H)            # page 0
        self.page = bytearray(W * H)              # page 1
        self.palette = [(0, 0, 0)] * 256
        self._pal6 = [[0, 0, 0] for _ in range(256)]
        self._built = [[0, 0, 0] for _ in range(256)]
        self.slots: dict = {}
        self.music = None
        self.song: bytes | None = None             # the song PlaySong started (FSEQ), for a host to play
        self.songs_started = 0
        self.skippable = True
        self.log: list[str] = []
        self.finished = False
        self.now = 0.0
        self._song_at = None                      # when PlaySong started it (ms)
        self._cbs: list[float] = []
        self._tick_offset = 0                     # (Repeat)
        self._base = 0
        self._wait = None
        name = Path(str(getattr(gff, "path", ""))).name.upper()
        nums = gff.numbers("ACF")
        self.order = [n for n in ORDER.get(name, nums) if n in nums]
        self._holds: dict = {}                    # (our addition: changed captions that need longer)
        self._still = 0.0
        self._run = self._play()

    # ---- time ----
    def ticks(self) -> int:
        if self._song_at is None:
            return int(self.now // FALLBACK_TICK_MS) - self._tick_offset if not self._cbs_known() else 0
        t = self.now - self._song_at
        cbs = self._cbs
        if cbs and t <= cbs[-1]:
            lo, hi = 0, len(cbs)
            while lo < hi:
                mid = (lo + hi) // 2
                if cbs[mid] <= t:
                    lo = mid + 1
                else:
                    hi = mid
            n = lo
        else:
            last = cbs[-1] if cbs else 0.0
            rate = (last / len(cbs)) if cbs else FALLBACK_TICK_MS
            n = len(cbs) + int((t - last) // max(rate, 1.0))
        return n - self._tick_offset

    def _cbs_known(self) -> bool:
        """A film whose scripts start a song keeps no time before it (as CINE.EXE)."""
        return self._has_song

    def advance(self, ms: float) -> None:
        if self.finished:
            return
        if self._still > 0:                       # (the picture stands; the song plays on)
            self._still -= ms
            return
        self.now += ms
        self._step()
        if self._holds:
            now = story3.checksum(self.screen[story3.TOP * W:])
            if self._holds.get(now):
                self._still, self._holds[now] = self._holds[now], 0

    def _step(self) -> None:
        while not self.finished:
            w = self._wait
            if w is not None:
                kind, value = w
                if kind == "ticks" and self.ticks() < value:
                    return
                if kind == "ms" and self.now < value:
                    return
            try:
                self._wait = next(self._run)
            except StopIteration:
                self.finished = True
            except Exception as exc:               # noqa: BLE001 (damaged film data: the film ends, logged)
                self.log.append(f"{type(exc).__name__}: {exc}")
                print(f"[eob3] the film stopped: {exc}")
                self.finished = True

    def skip(self) -> None:
        self.finished = True
        if self.music is not None:
            self.music.stop()

    # ---- pages ----
    def _draw(self, pic, x: int = 0, y: int = 0, page=None, clip=None) -> None:
        page = self.page if page is None else page
        cx0, cy0, cx1, cy1 = clip or (0, 0, W - 1, H - 1)
        px, pw = pic.pixels, pic.width
        for ry, x0, x1 in _runs(pic):
            sy = ry + y
            if sy < cy0 or sy > cy1:
                continue
            a, b = max(x0 + x, cx0), min(x1 + x, cx1 + 1)
            if a >= b:
                continue
            src = ry * pw + (a - x)
            page[sy * W + a:sy * W + b] = px[src:src + (b - a)]

    def _show(self) -> None:
        self.screen[:] = self.page

    def _set_palette(self, pal6) -> None:
        self._pal6 = [list(c) for c in pal6]
        self.palette = [tuple(min(63, v) * 255 // 63 for v in c) for c in pal6]

    # ---- waits (CINE.EXE's: each counts one new tick, late ticks aren't caught up) ----
    def _next_tick(self):
        if self.ticks() <= self._base:
            yield ("ticks", self._base + 1)
        self._base = self.ticks()

    def _until(self, start: int, n: int):
        if self.ticks() < start + n:
            yield ("ticks", start + n)

    # ---- the script ----
    def _play(self):
        nums = self.order
        self._has_song = any(i.op == 100 for n in nums for i in decode(self.gff.chunk("ACF", n) or b"\0\0"))
        for n in nums:
            prog = decode(self.gff.chunk("ACF", n))
            bma = self.gff.chunk("BMA", n)
            frames = decode_bma(bma) if bma else []
            story3.caption(self.gff, frames, self._holds)           # (our addition: changed captions)
            frame = 0
            for ins in prog:
                op, a = ins.op, ins.args
                if op in (0, 1, 2):
                    continue
                if op in (3, 4):
                    self.skippable = op == 3
                elif op == 5:                                      # NextFrame
                    yield from self._next_tick()
                    if frame < len(frames):
                        self._draw(frames[frame])
                        self._show()
                    frame += 1
                elif op == 6:                                      # WaitFrame
                    for _ in range(a[0]):
                        yield from self._next_tick()
                elif op == 7:                                      # Repeat
                    self._tick_offset += self.ticks()
                    self._base, frame = 0, 0
                elif op == 8:                                      # FloodFillPageOneAndWait
                    self.page[:] = bytes([a[0] & 0xFF]) * (W * H)
                    self._show()
                    for _ in range(a[1]):
                        yield from self._next_tick()
                elif op == 20:                                     # a palette entry
                    i = (a[0] >> 8) & 0xFF
                    self._built[i] = [a[0] & 0xFF, (a[1] >> 8) & 0xFF, a[1] & 0xFF]
                elif op == 21:                                     # SetPalette
                    self._set_palette(self._built)
                elif op == 40:                                     # LoadBitmap
                    start = self._base = self.ticks()
                    data = self.gff.chunk("BMP", a[1])
                    if data is None:
                        raise GffError(f"no BMP {a[1]}")
                    pics = decode_bmp(data)
                    if not pics:
                        raise GffError(f"BMP {a[1]} holds no picture")
                    story3.caption(self.gff, pics[:1], self._holds)
                    self.slots[a[0]] = pics[0]
                    yield from self._until(start, 2)
                elif op == 41:                                     # FreeBitmap
                    self.slots.pop(a[0], None)
                elif op == 42:                                     # DrawBitmap
                    if a[0] in self.slots:
                        self._draw(self.slots[a[0]], _s16(a[1]), _s16(a[2]))
                elif op == 43:                                     # ShowBitmaps
                    self._show()
                elif op == 60:                                     # Pixelate
                    yield from self._dissolve(a[0])
                elif op == 63:                                     # FadeSlotsToVal
                    first, last = a[0] & 0xFF, min(a[1], 255)
                    target = [list(c) for c in self._pal6]
                    for k in range(first, last + 1):
                        target[k] = [a[2], a[3], a[4]]
                    yield from self._fade(target, a[5])
                elif op == 64:                                     # FadeToPaletteChunk
                    data = self.gff.chunk("PAL", a[0])
                    if data is None:
                        raise GffError(f"no PAL {a[0]}")
                    data = bytes(data[:768]).ljust(768, b"\0")
                    yield from self._fade([[min(63, v) for v in data[k * 3:k * 3 + 3]] for k in range(256)], a[1])
                elif op in (88, 90, 91):                           # the wipes
                    yield from self._wipe(op, a[0], a[1])
                elif op == 100:                                    # PlaySong
                    self._start_song(a[0])
                elif op == 127:                                    # ParalaxBitmapsRight
                    yield from self._parallax(a)
                else:
                    raise AcfError(f"opcode {op} isn't one EOB3's films use")

    # ---- effects ----
    def _start_song(self, n: int) -> None:
        data = self.gff.chunk("FSEQ", n)
        self._song_at = self.now
        self._tick_offset = 0
        self._base = 0
        self._cbs = callback_times(data) if data else []
        self.song = data
        self.songs_started += 1
        if data and self.timbres is not None:
            from aesop.music import Stream
            try:
                self.music = Stream(data, self.timbres, self.rate)
            except Exception as exc:               # noqa: BLE001 (a song that won't play: silence)
                self.log.append(f"the song: {exc}")

    def _dissolve(self, n: int):
        """CINE.EXE's Pixelate: page 1 onto the screen pixel by pixel in its 17-bit LFSR
        order - here spread over the n ticks it waits."""
        start = self._base = self.ticks()
        order, v = [], 1
        while True:
            y, x = v >> 9, v & 0x1FF
            if y < H and x < W:
                order.append(y * W + x)
            v = (v >> 1) ^ 0x12000 if v & 1 else v >> 1
            if v == 1 or len(order) >= W * H:
                break
        done, total = 0, len(order)
        while done < total:
            t = self.ticks() - start
            upto = total if n <= 0 else min(total, max(done + 1, total * (t + 1) // max(n, 1)))
            scr, pg = self.screen, self.page
            for p in order[done:upto]:
                scr[p] = pg[p]
            done = upto
            if done < total:
                yield ("ticks", self.ticks() + 1)
        self._show()
        yield from self._until(start, n)

    def _fade(self, target, n: int):
        """Every colour a unit (of 63) toward the target per refresh, then n ticks since."""
        start = self._base = self.ticks()
        cur = [list(c) for c in self._pal6]
        t = self.now
        while cur != target:
            for c, g in zip(cur, target):
                for k in range(3):
                    c[k] += (c[k] < g[k]) - (c[k] > g[k])
            self._set_palette(cur)
            t += REFRESH_MS
            yield ("ms", t)
        yield from self._until(start, n)

    def _wipe(self, op: int, a: int, n: int):
        """Page 1 onto the screen over n ticks: 90 a horizontal wipe (1: from the left,
        2: from the right), 91 a vertical one (1: from the top, 2: from the bottom), 88 in
        `a` vertical venetian bands at once."""
        start = self._base = self.ticks()
        steps = max(n, 1)
        for s in range(1, steps + 1):
            frac = s / steps
            scr, pg = self.screen, self.page
            if op == 90:
                cols = int(W * frac)
                x0, x1 = (0, cols) if a != 2 else (W - cols, W)
                for y in range(H):
                    scr[y * W + x0:y * W + x1] = pg[y * W + x0:y * W + x1]
            elif op == 91:
                rows = int(H * frac)
                y0, y1 = (0, rows) if a != 2 else (H - rows, H)
                scr[y0 * W:y1 * W] = pg[y0 * W:y1 * W]
            else:
                bands = max(a, 1)
                bw = -(-W // bands)
                part = int(bw * frac)
                for b in range(bands):
                    x0 = b * bw
                    x1 = min(W, x0 + part)
                    for y in range(H):
                        scr[y * W + x0:y * W + x1] = pg[y * W + x0:y * W + x1]
            if s < steps:
                yield ("ticks", start + s)
        self._show()
        yield from self._until(start, n)

    def _parallax(self, a):
        """ParalaxBitmapsRight: backgrounds bgA (in view) and bgB (coming in from the left)
        and foregrounds fgA/fgB move right inside (x1, y1)-(x2, y2) - the background
        `distance` in `bg step`s, a step a tick, the foreground fg step / bg step times as
        far - then n ticks since it began."""
        bg_a, bg_b, fg_a, fg_b, x1, y1, x2, y2, dist, bg_step, fg_step, n = (list(a) + [0] * 12)[:12]
        start = self._base = self.ticks()
        pics = []
        for num in (bg_a, bg_b, fg_a, fg_b):
            data = self.gff.chunk("BMP", num) if num else None
            pics.append(decode_bmp(data)[0] if data else None)
        x1, x2, y1, y2 = min(x1, W - 1), min(x2, W - 1), min(y1, H - 1), min(y2, H - 1)
        x1, x2 = min(x1, x2), max(x1, x2)
        y1, y2 = min(y1, y2), max(y1, y2)
        dist = min(dist, W) or W
        bs = _nearest_divisor(dist, min(bg_step, W))
        fs = max(1, min(fg_step, W))
        steps = dist // bs
        clip = (x1, y1, x2, y2)
        for k in range(steps + 1):
            off_bg, off_fg = k * bs, k * fs
            for y in range(y1, y2 + 1):
                self.page[y * W + x1:y * W + x2 + 1] = bytes(x2 - x1 + 1)
            for pic, dx in ((pics[0], off_bg), (pics[1], off_bg - W), (pics[2], off_fg), (pics[3], off_fg - W)):
                if pic is not None:
                    self._draw(pic, dx, 0, clip=clip)
            self._show()
            if k < steps:
                yield ("ticks", start + k + 1)
        yield from self._until(start, n)


def _s16(v: int) -> int:
    return v - 0x10000 if v & 0x8000 else v
