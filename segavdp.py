"""(our addition) The display of the Sega CD cutscenes: a small Mega Drive video chip (VDP) and the pieces of the
original's screen code around it (palettes and fades, scroll timers, the sprite list).

A port of ScummVM's SegaRenderer (graphics/segagfx.cpp) and Screen_EoB / SegaAnimator / ScrollManager
(engines/kyra/graphics/screen_eob_segacd.cpp), GPLv3 like this project. 320x224, indexed: a pixel is
(palette << 4 | colour), four palettes of 16. Two scrolling planes (A, B), a window plane (the subtitle bar at
the bottom) and sprites, with the chip's priorities: B, A, low sprites, high-priority tiles, high sprites.
Pygame only (no numpy: it isn't in the build).

`VDP` is the backend segaseq.Interpreter drives; `VDP.surface` is the picture (8-bit, palette set each frame).
"""
from __future__ import annotations

import struct

W, H = 320, 224
PITCH = 64                       # planes A and B are 64 x 64 tiles
TEXT_VRAM = 0x51C << 5           # the subtitle box's tiles (0xE51C: 38 x 6, in the window plane)
BLANK_TILE = 0x6C2               # the window's plain background tile (vram 0xD840, filled with colour 14 of palette 3)

PLANE_A, PLANE_B, WINDOW = 0xC000, 0xE000, 0xF000
HSCROLL, SPRITES = 0xD800, 0xDC00


class _Fader:
    __slots__ = ("cur", "dest", "incr", "delay", "timer")

    def __init__(self):
        self.cur = self.dest = self.incr = self.delay = self.timer = 0


class _ScrollTimer:
    __slots__ = ("cur", "dest", "incr", "delay", "timer")

    def __init__(self):
        self.cur = self.dest = self.incr = self.delay = self.timer = 0


def _s16(v: int) -> int:
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


class VDP:
    def __init__(self, mprog_palettes, pygame_module=None):
        import pygame
        self.pg = pygame_module or pygame
        self.palettes = list(mprog_palettes)             # 60 x 16 words (MPROG)
        self.vram = bytearray(0x10000)
        self.vsram = [0] * 40
        self._ver: dict[int, int] = {}                   # tile -> version (bumped when its bytes change)
        self._tiles: dict[tuple, tuple] = {}             # (tile, pal, flips) -> (version, surface | None)
        self.fast = False
        # window: rows [win_y, win_y + win_h) across the whole width (the only form the scenes use)
        self.win_y, self.win_h = 0, 0
        self.sprites = [[0x4000, 0, 0, 0] for _ in range(80)]       # x, y, name table entry, hw
        self.custom = [0] * 128                          # the scene's 8 custom palettes
        self.cur_words = [0] * 64
        self.rgb = [(0, 0, 0)] * 64                      # what the palette code has made ...
        self.shown = [(0, 0, 0)] * 64                    # ... and what is on screen (set at a refresh)
        self.faders = [_Fader() for _ in range(4)]
        self.special_replace = 0
        self.vs = [_ScrollTimer(), _ScrollTimer()]
        self.hs = [_ScrollTimer(), _ScrollTimer()]
        self.waiting = False                             # a command is waiting for the fades (they block in the original)
        self.zoom_left = 0
        self._zoom = None
        self.audio = None                                # play_track / stop_track go here when set
        self.font = None                                 # a segatext.SegaFont: subtitles show when set
        self._planes = {}                                # base -> [non-priority surface, priority surface, rows, mod]
        for base, rows, mod in ((PLANE_A, 64, 64), (PLANE_B, 64, 64), (WINDOW, 28, 28)):
            pair = [self.pg.Surface((512, rows * 8), 0, 8) for _ in range(2)]
            for s in pair:
                s.set_palette([(i, i, i) for i in range(256)])
                s.set_colorkey(0)
            self._planes[base] = (pair[0], pair[1], rows, mod)
        self._dirty = {b: set(range(64 * p[2])) for b, p in self._planes.items()}
        self._changed: set[int] = set()                  # tiles whose bytes changed since the planes were drawn
        self._vram_count = 0
        self._last_sig = None
        self._grey = [(i, i, i) for i in range(256)]
        self._canvas = self.pg.Surface((W, H), 0, 8)       # drawn on with an identity palette (blits copy the indices) ...
        self._canvas.set_palette(self._grey)
        self.surface = self._canvas.copy()                 # ... and shown with the real one (a copy)

    # ---- video memory ----
    def _touch(self, addr: int, n: int) -> None:
        self._vram_count += 1
        for t in range(addr >> 5, ((addr + n - 1) >> 5) + 1):
            self._ver[t] = self._ver.get(t, 0) + 1
            self._changed.add(t)
        end = addr + n
        for base, (_a, _b, rows, _m) in self._planes.items():          # (name table bytes written: those cells again)
            lo, hi = max(addr, base), min(end, base + rows * 128)
            if lo < hi:
                self._dirty[base].update(range((lo - base) >> 1, ((hi - 1 - base) >> 1) + 1))

    def load_vram(self, data, size: int, addr: int) -> None:
        data = bytes(data[:size])
        if addr + len(data) > 0x10000:
            data = data[:0x10000 - addr]
        self.vram[addr:addr + len(data)] = data
        self._touch(addr, len(data) or 1)

    def memset_vram(self, addr: int, val: int, n: int) -> None:
        self.vram[addr:addr + n] = bytes((val,)) * n
        self._touch(addr, n)

    def _w16(self, addr: int, v: int) -> None:
        struct.pack_into(">H", self.vram, addr, v & 0xFFFF)
        self._vram_count += 1
        for base, (_a, _b, rows, _m) in self._planes.items():
            if base <= addr < base + rows * 128:
                self._dirty[base].add((addr - base) >> 1)

    def fill_rect(self, area, x, y, w, h, name, incr=False, top_to_bottom=False, pattern=None) -> None:
        addr = 0xC000 if area == 0 else (0xE000 if area == 1 else 0xF000)
        if y & 0x8000:
            y &= ~0x8000
            addr = 0xE000
        v = self.vram
        if pattern is not None:
            p = 0
            for r in range(h):
                for c in range(w):
                    self._w16(addr + 2 * ((y + r) * PITCH + x + c), name + pattern[p])
                    p += 1
        elif top_to_bottom:
            for c in range(w):
                for r in range(h):
                    self._w16(addr + 2 * ((y + r) * PITCH + x + c), name)
                    if incr:
                        name += 1
        else:
            for r in range(h):
                for c in range(w):
                    self._w16(addr + 2 * ((y + r) * PITCH + x + c), name)
                    if incr:
                        name += 1

    # ---- sprites ----
    def init_sprite(self, i, x, y, name, hw) -> None:
        self.sprites[i] = [_s16(x), _s16(y), name & 0xFFFF, hw & 0xFFFF]

    def clear_sprites(self) -> None:
        for s in self.sprites:
            s[0] = 0x4000

    def move_morph_sprite(self, i, name, ax, ay) -> None:
        s = self.sprites[i]
        s[0] += ax
        s[1] += ay
        s[2] = name

    def move_sprites(self, i, num, ax, ay) -> None:
        for s in self.sprites[i:i + num]:
            s[0] += ax
            s[1] += ay

    def move_sprites2(self, i, num, ax, ay) -> None:
        base = self.sprites[i]
        bx, by = base[0], base[1]
        for s in self.sprites[i:i + num]:
            s[0] = s[0] - bx + ax
            s[1] = s[1] - by + ay

    # ---- scrolling ----
    @staticmethod
    def _timers(t, a, ia, da, b, ib, db) -> None:
        t[0].dest, t[0].incr, t[0].timer, t[0].delay = _s16(a), ia, da, da
        t[1].dest, t[1].incr, t[1].timer, t[1].delay = _s16(b), ib, db, db

    def v_scroll(self, a, ia, da, b, ib, db) -> None:
        self._timers(self.vs, a, ia, da, b, ib, db)

    def h_scroll(self, a, ia, da, b, ib, db) -> None:
        self._timers(self.hs, a, ia, da, b, ib, db)

    def _update_scroll(self) -> None:
        for t in self.vs + self.hs:
            if t.delay == 0 and t.cur != t.dest:
                t.cur = t.dest
            if t.cur == t.dest:
                continue
            t.timer -= 1
            if t.timer:
                continue
            t.cur = _s16(t.cur + t.incr)
            t.timer = t.delay

    def _scroll_fast_forward(self) -> None:
        for t in self.vs + self.hs:
            t.cur = t.dest

    # ---- palettes (Screen_EoB::sega_*) ----
    def load_palettes(self, data) -> None:
        """sega_loadCustomPaletteData: 8 palettes, each 16 words of which the first is skipped (colour 0 = 0)."""
        data = bytes(data)
        for p in range(8):
            chunk = data[p * 32:p * 32 + 32]
            if len(chunk) < 32:
                if not chunk:
                    break
                chunk = chunk.ljust(32, b"\0")
            words = struct.unpack(">16H", chunk)
            self.custom[p * 16] = 0
            for i in range(1, 16):
                self.custom[p * 16 + i] = words[i]

    def select_palette(self, src: int, dst: int, set_: bool = False) -> None:
        if src < -1 or src > 59 or dst < 0 or dst > 3:
            return
        if 31 <= src <= 38:
            words = self.custom[(src - 31) << 4:((src - 31) << 4) + 16]
        elif src >= 0:
            words = self.palettes[src << 4:(src << 4) + 16]
            if len(words) < 16:
                return
        else:
            words = self.cur_words[dst << 4:(dst << 4) + 16]
        br = self.faders[dst].cur
        for i, w in enumerate(words):
            self.cur_words[dst << 4 | i] = w
            r = max(0, min(7, ((w & 0x00F) >> 1) + br)) * 255 // 7
            g = max(0, min(7, ((w & 0x0F0) >> 5) + br)) * 255 // 7
            b = max(0, min(7, ((w & 0xF00) >> 9) + br)) * 255 // 7
            self.rgb[dst << 4 | i] = (r, g, b)
        if self.special_replace:
            for c in (0x08, 0x09, 0x0C, 0x0D, 0x0E, 0x0F):
                self.rgb[0x10 | c] = self.rgb[c]
        if set_:
            self.shown = list(self.rgb)

    def _update_faders(self) -> None:
        refresh = []
        for i, f in enumerate(self.faders):
            need = False
            if f.delay == 0 and f.cur != f.dest:
                f.cur, need = f.dest, True
            if f.cur != f.dest:
                f.timer -= 1
                if not f.timer:
                    f.cur += f.incr
                    f.timer = f.delay
                    need = True
            if need:
                refresh.append(i)
        for i in refresh:
            self.select_palette(-1, i, True)

    def fade_palette(self, delay, br_end, dst=-1, wait=True, no_update=False) -> None:
        first, last = (0, 3) if dst < 0 else (dst, dst)
        if not no_update:
            for f in self.faders[first:last + 1]:
                if f.cur < br_end:
                    f.incr = 1
                elif f.cur > br_end:
                    f.incr = -1
                else:
                    continue
                f.dest = br_end
                f.delay = f.timer = delay
        if wait:
            self.waiting = True
            if self.fast:
                for f in self.faders[first:last + 1]:
                    f.delay = 0
                self._update_faders()
                self.waiting = False

    def fade_to_black(self, delay): self.fade_palette(delay, -7)
    def fade_to_white(self, delay): self.fade_palette(delay, 7)
    def fade_to_neutral(self, delay): self.fade_palette(delay, 0)
    def wait_for_palette_fade(self): self.fade_palette(0, 0, -1, True, True)

    def palette_ops(self, op, p1, p2) -> None:
        if op in (5, 6):
            return
        if op == 4:
            self.special_replace = p1
            return
        if 0 <= op <= 3:
            self.fade_palette(p2, p1, op, False)

    def busy(self) -> bool:
        """True while a command that blocks in the original (a fade, the orb zoom) is still going."""
        if self.zoom_left:
            return True
        if self.waiting and any(f.cur != f.dest for f in self.faders):
            return True
        self.waiting = False
        return False

    # ---- a scene ----
    def begin_scene(self, scene, chained: bool = False) -> None:
        self.load_palettes(scene.palettes)
        if not chained:
            for f in self.faders:                         # the original fades the old screen out here: black
                f.cur = f.dest = -7
                f.delay = f.timer = 0
            self.clear_sprites()
            self.v_scroll(0, 1, 0, 0, 1, 0)
            self.h_scroll(0, 1, 0, 0, 1, 0)
            for t in self.vs + self.hs:
                t.cur = 0
            seg = scene.number in (53, 54)
            self.win_y, self.win_h = (23, 5) if seg else (18, 10)
            self.memset_vram(0xD840, 0xEE, 512)
            self.fill_rect(2, 0, 0, 40, 28, 0xE6C2)
            self.fill_rect(0, 0, 0, 64, 42, 0)
            self.fill_rect(1, 0, 0, 64, 28, 0)
            self.fill_rect(2, 1, 22 if seg else 20, 38, 6, 0xE51C, True)
            self.memset_vram(TEXT_VRAM, 0xEE, 38 * 6 * 32)      # (an empty box: colour 14, the bar's black)
        self.select_palette(31, 0)
        self.select_palette(32, 1)
        self.select_palette(30, 3)
        if not chained:
            self.select_palette(-1, 0, True)             # (shown black: brightness -7)

    # ---- audio and text are somebody else's ----
    def play_track(self, track: int) -> None:
        if self.audio is not None:
            self.audio.play_track(track)

    def stop_track(self) -> None:
        if self.audio is not None:
            self.audio.stop_track()

    def text(self, raw: bytes, scene: int) -> None:
        if self.font is not None:
            import segatext
            box = segatext.render_box(self.font, raw, scene)
            self.load_vram(box, len(box), TEXT_VRAM)

    # ---- the orb zoom (the original's stamp scaler: a plain zoom of a 256x256 picture, nearest pixel) ----
    ZOOM_STEPS, ZOOM_EVERY = 90, 4                       # (a step each 64 ms; one every 4th 60 Hz frame is as near)

    def orb_zoom(self, obj, fast: bool) -> None:
        self.memset_vram(0x2AA0, 0, 0x5800)
        self.fill_rect(0, 4, 0, 32, 22, 0x2155, True, True)
        world = bytearray(256 * 256)                     # the orb's 10 x 9 stamps of 16 x 16 pixels, at stamp cell (6, 7)
        data = obj.tiles
        for t in range(90):
            sx, sy = (6 + t % 10) * 16, (7 + t // 10) * 16
            base = t * 128
            for half in range(2):
                for r in range(16):
                    row = data[base + half * 64 + r * 4:base + half * 64 + r * 4 + 4]
                    o = (sy + r) * 256 + sx + half * 8
                    for k, b in enumerate(row):
                        world[o + 2 * k] = b >> 4
                        world[o + 2 * k + 1] = b & 15
        img = self.pg.image.frombuffer(bytes(world), (256, 256), "P")
        img.set_palette(self._grey)
        self._zoom = (img, 0)
        if fast:
            self._zoom_frame(self.ZOOM_STEPS - 1)
            self._zoom = None
            self.zoom_left = 0
        else:
            self.zoom_left = self.ZOOM_STEPS * self.ZOOM_EVERY

    def _zoom_frame(self, i: int) -> None:
        step = 512 + 16 * i
        world = self._zoom[0]
        x0 = (0x58000 - step * 128) / 2048
        y0 = (0x59000 - step * 88) / 2048
        ww, wh = 256 * step / 2048, 176 * step / 2048
        out = self.pg.Surface((256, 176), 0, 8)
        out.set_palette(self._grey)
        out.fill(0)
        # the part of the window inside the 256 x 256 picture, enlarged to its place in the output
        sx0, sy0 = max(x0, 0.0), max(y0, 0.0)
        sx1, sy1 = min(x0 + ww, 256.0), min(y0 + wh, 256.0)
        if sx1 - sx0 >= 1 and sy1 - sy0 >= 1:
            k = 256 / ww
            dx0, dy0 = round((sx0 - x0) * k), round((sy0 - y0) * k)
            dx1, dy1 = round((sx1 - x0) * k), round((sy1 - y0) * k)
            src = world.subsurface((int(sx0), int(sy0), max(1, int(sx1) - int(sx0)), max(1, int(sy1) - int(sy0))))
            if dx1 > dx0 and dy1 > dy0:
                out.blit(self.pg.transform.scale(src, (dx1 - dx0, dy1 - dy0)), (dx0, dy0))
        img = bytes(out.get_buffer())
        tiles = bytearray(32 * 22 * 32)
        for col in range(32):
            for row in range(22):
                o = (col * 22 + row) * 32
                for r in range(8):
                    p = (row * 8 + r) * 256 + col * 8
                    q = o + r * 4
                    tiles[q] = img[p] << 4 | img[p + 1]
                    tiles[q + 1] = img[p + 2] << 4 | img[p + 3]
                    tiles[q + 2] = img[p + 4] << 4 | img[p + 5]
                    tiles[q + 3] = img[p + 6] << 4 | img[p + 7]
        self.load_vram(bytes(tiles), len(tiles), 0x2AA0)

    # ---- one 60 Hz frame ----
    def frame(self, fast: bool = False) -> None:
        if fast:
            self._scroll_fast_forward()
        else:
            self._update_scroll()
        if self.zoom_left:
            self.zoom_left -= 1
            done = self.ZOOM_STEPS * self.ZOOM_EVERY - self.zoom_left - 1
            if done % self.ZOOM_EVERY == 0:
                self._zoom_frame(done // self.ZOOM_EVERY)
            if not self.zoom_left:
                self._zoom = None
        self._update_faders()
        if not fast:
            self.render()

    # ---- drawing ----
    def _tile(self, tile: int, pal: int, hflip: bool, vflip: bool):
        key = (tile, pal, hflip, vflip)
        ver = self._ver.get(tile, 0)
        got = self._tiles.get(key)
        if got is not None and got[0] == ver:
            return got[1]
        raw = self.vram[tile << 5:(tile << 5) + 32]
        rows = []
        for r in range(8):
            b = raw[r * 4:r * 4 + 4]
            row = [(b[0] >> 4), b[0] & 15, (b[1] >> 4), b[1] & 15, (b[2] >> 4), b[2] & 15, (b[3] >> 4), b[3] & 15]
            if hflip:
                row.reverse()
            rows.append(row)
        if vflip:
            rows.reverse()
        flat = [c for row in rows for c in row]
        surf = None
        if any(flat):
            surf = self.pg.image.frombuffer(bytes((pal | c) if c else 0 for c in flat), (8, 8), "P")
            surf.set_palette(self._grey)
            surf.set_colorkey(0)
        self._tiles[key] = (ver, surf)
        return surf

    def _sync_planes(self) -> None:
        """Redraw the name-table cells that changed (or that show a tile that changed) into the plane pictures."""
        v = self.vram
        for base, (np_, p_, rows, _mod) in self._planes.items():
            cells = self._dirty[base]
            if self._changed:
                for i in range(rows * 64):
                    if i not in cells:
                        o = base + 2 * i
                        if ((v[o] << 8 | v[o + 1]) & 0x7FF) in self._changed:
                            cells.add(i)
            for i in cells:
                o = base + 2 * i
                nt = v[o] << 8 | v[o + 1]
                x, y = (i & 63) << 3, (i >> 6) << 3
                np_.fill(0, (x, y, 8, 8))
                p_.fill(0, (x, y, 8, 8))
                s = self._tile(nt & 0x7FF, ((nt >> 13) & 3) << 4, bool(nt & 0x800), bool(nt & 0x1000))
                if s is not None:
                    (p_ if nt & 0x8000 else np_).blit(s, (x, y))
            cells.clear()
        self._changed.clear()

    def _plane(self, dst, base: int, hscroll: int, vscroll: int, prio: bool, scrolled: bool) -> None:
        np_, p_, rows, mod = self._planes[base]
        src = p_ if prio else np_
        sx = ((-hscroll) & 0x3FF) % 512 if scrolled else 0
        sy = (vscroll & 0x3FF) % (mod * 8) if scrolled else 0
        ph = mod * 8
        for ox in (-sx, 512 - sx):
            if ox >= W:
                continue
            for oy in (-sy, ph - sy):
                if oy < H:
                    dst.blit(src, (ox, oy))

    def _draw_sprites(self, dst, prio: bool) -> None:
        for s in reversed(self.sprites):                 # (the first sprite is on top)
            x, y, nt, hw = s
            if x == 0x4000 or bool(nt & 0x8000) != prio:
                continue
            bh, bw = (hw & 3) + 1, ((hw >> 2) & 3) + 1
            pal, hflip, vflip = ((nt >> 13) & 3) << 4, bool(nt & 0x800), bool(nt & 0x1000)
            tile = nt & 0x7FF
            for cx in range(bw):
                for cy in range(bh):
                    tc = (bw - 1 - cx) if hflip else cx
                    tr = (bh - 1 - cy) if vflip else cy
                    t = self._tile(tile + tc * bh + tr, pal, hflip, vflip)
                    if t is not None:
                        px, py = x + cx * 8, y + cy * 8
                        if -8 < px < W and -8 < py < H:
                            dst.blit(t, (px, py))

    def render(self) -> None:
        d = self._canvas
        sig = (self._vram_count, tuple((t.cur for t in self.vs + self.hs)), self.win_y, self.win_h,
               tuple(tuple(s) for s in self.sprites if s[0] != 0x4000))
        if sig != self._last_sig:
            self._last_sig = sig
            self._sync_planes()
            d.set_clip(None)
            d.fill(0)
            wy1 = self.win_y << 3
            wy2 = wy1 + (self.win_h << 3)
            for prio in (False, True):
                d.set_clip(None)
                self._plane(d, PLANE_B, self.hs[1].cur, self.vs[1].cur, prio, True)
                if wy2 > wy1:
                    d.set_clip((0, 0, W, wy1))
                self._plane(d, PLANE_A, self.hs[0].cur, self.vs[0].cur, prio, True)
                if wy2 > wy1:
                    d.set_clip((0, wy1, W, wy2 - wy1))
                    self._plane(d, WINDOW, 0, 0, prio, False)
                d.set_clip(None)
                self._draw_sprites(d, prio)
        self.surface = d.copy()
        self.surface.set_palette([self.shown[i] if i < 64 else (0, 0, 0) for i in range(256)])
