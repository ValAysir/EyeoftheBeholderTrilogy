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
hitfx.py - (our addition) blows seen in the 3D view, in all three games: a slash as a character strikes - small, medium
or large, by the weapon - and, on a monster that's hurt, the green splat with the damage on it.

Off unless switched on (ENABLED: "Hit effects" in the camp's Preferences, the setting hit_effects).

The games tell it what happens (HitFx.swing, hit) and where each monster was last drawn (`where`: whatever they know a
monster by -> x, y, w, h in the 176x120 view); their windows draw it over the view. A monster that isn't in the view -
struck beside or behind the party - shows neither. It's drawn in the enhanced graphics as smooth shapes (or from the
pictures ui/effects/slash_small, _medium, _large when there are any: one picture, or slash_small_1, _2 ... in turn;
the splat is ui/hud/green_splat), in the original's as its own pixels.
"""
from __future__ import annotations

import math

ENABLED = False
VIEW_W, VIEW_H = 176, 120
SMALL, MEDIUM, LARGE = "small", "medium", "large"
LENGTH = {SMALL: 44, MEDIUM: 80, LARGE: 128}         # across, in the view's pixels
SWING_MS = {SMALL: 220, MEDIUM: 300, LARGE: 400}
SPLAT_WAIT_MS = 90                                   # the number comes once the blade's on its way
SPLAT_MS, SPLAT_IN_MS, SPLAT_OUT_MS = 800, 70, 250
SPLAT_RISE = 7                                       # ... it goes up this far meanwhile
SPLAT_W = 58                                         # (on a monster as near as it gets)
NEAR_H = 80                                          # a monster this tall in the view is that near
STEPS = 9                                            # pictures a slash is made of
KEY = "ui/effects/slash_{}"
SPLAT_KEY = "ui/hud/green_splat"
FONT_KEY = "ui/fonts/FONT8"
# the digits of the original graphics' numbers, 5 x 7
DIGITS = ("01110100011001110101110011000101110", "00100011000010000100001000010001110",
          "01110100010000100010001000100011111", "11111000100010000010000011000101110",
          "00010001100101010010111110001000010", "11111100001111000001000011000101110",
          "00110010001000011110100011000101110", "11111000010001000100010000100001000",
          "01110100011000101110100011000101110", "01110100011000101111000010001001100")


def size_of(most: int, two_hands: bool) -> str:
    """The slash for a weapon: `most` its dice can do (fists 2, a dagger 4, a sword 6 to 8, a halberd 10)."""
    if two_hands or most >= 10:
        return LARGE
    return SMALL if most <= 4 else MEDIUM


class HitFx:
    def __init__(self) -> None:
        self.where: dict = {}
        self.swings: list = []                       # {"size", "key", "flip", "t"}
        self.splats: list = []                       # {"key", "damage", "t", "at", "slot"}
        self._pose = None
        self._pics: dict = {}

    def __bool__(self) -> bool:
        return bool(self.swings or self.splats)

    # -- what happens --
    def swing(self, size: str, key=None, flip: bool = False) -> None:
        """A blow struck at the monster `key` (None: at nothing, in the middle of the view)."""
        if ENABLED:
            self.swings = self.swings[-5:] + [{"size": size, "key": key, "flip": flip, "t": 0,
                                               "at": self.where.get(key)}]

    def hit(self, key, damage: int, at_once: bool = False) -> None:
        """The monster `key` is hurt (`at_once`: by an arrow or a throw - there's no slash to wait for)."""
        if ENABLED and damage > 0:
            slots = {s["slot"] for s in self.splats if s["key"] == key}
            slot = next(n for n in range(len(slots) + 1) if n not in slots)
            self.splats = self.splats[-11:] + [{"key": key, "damage": damage, "t": 0 if at_once else -SPLAT_WAIT_MS, "at": self.where.get(key), "slot": slot}]

    def clear(self) -> None:
        self.swings, self.splats = [], []

    def pose(self, pose) -> None:
        """Where the party stands and looks: once it's another, nothing of this is there any more."""
        if pose != self._pose:
            self._pose = pose
            self.clear()

    def update(self, ms: int) -> None:
        for s in self.swings:
            s["t"] += ms
        for s in self.splats:
            s["t"] += ms
        self.swings = [s for s in self.swings if s["t"] < SWING_MS[s["size"]]]
        self.splats = [s for s in self.splats if s["t"] < SPLAT_MS]

    # -- drawing --
    def draw(self, pg, out, view, pack=None, plain_splat=None) -> None:
        """Over `view` (x, y, w, h) of `out`. `pack`: the enhanced graphics' pictures (hires.Pack), None for the
        original's, with `plain_splat()` its splat as a surface."""
        if not self:
            return
        vx, vy, vw, vh = view
        k = vw / VIEW_W
        clip = out.get_clip()
        out.set_clip(pg.Rect(view).clip(clip))
        target = out if pack is not None else pg.Surface((VIEW_W, VIEW_H), pg.SRCALPHA)
        ox, oy, z = (vx, vy, k) if pack is not None else (0, 0, 1)
        for s in self.swings:
            at = self._at(s)
            if at is None and s["key"] is not None:
                continue
            x, y = (at[0] + at[2] / 2, at[1] + at[3] * 0.45) if at else (VIEW_W / 2, VIEW_H * 0.52)
            pic = self._slash(pg, s["size"], s["flip"], s["t"] / SWING_MS[s["size"]], z, pack)
            if pic is not None:
                target.blit(pic, (round(ox + x * z - pic.get_width() / 2), round(oy + y * z - pic.get_height() / 2)))
        for s in self.splats:
            at = self._at(s)
            if at is None or s["t"] < 0:
                continue
            near = max(0.5, min(1.0, at[3] / NEAR_H))
            pic = self._splat(pg, s["damage"], z * near, pack, plain_splat)
            t = s["t"]
            grow = 0.5 + 0.5 * min(1.0, t / SPLAT_IN_MS) if pack is not None else 1.0
            if grow < 1:
                pic = pg.transform.smoothscale(pic, (max(1, round(pic.get_width() * grow)), max(1, round(pic.get_height() * grow))))
            left = SPLAT_MS - t
            if left < SPLAT_OUT_MS and pack is not None:
                pic = pic.copy()
                pic.fill((255, 255, 255, round(255 * max(0, left) / SPLAT_OUT_MS)), special_flags=pg.BLEND_RGBA_MULT)
            side = (0, 1, -1, 0, 1, -1)[s["slot"] % 6] * 24 * near       # (more than one on it: side by side)
            down = (s["slot"] % 3 > 0) * 9 * near + (s["slot"] // 3 % 2) * 18 * near
            x = at[0] + at[2] / 2 + side
            y = at[1] + at[3] * 0.38 + down - SPLAT_RISE * near * t / SPLAT_MS
            w, h = pic.get_width() / z, pic.get_height() / z
            x = max(w / 2, min(VIEW_W - w / 2, x))
            y = max(h / 2, min(VIEW_H - h / 2, y))
            target.blit(pic, (round(ox + x * z - w * z / 2), round(oy + y * z - h * z / 2)))
        if target is not out:
            out.blit(pg.transform.scale(target, (vw, vh)), (vx, vy))
        out.set_clip(clip)

    def _at(self, s):
        """Where its monster is drawn now, or was last (it may have died of it)."""
        s["at"] = self.where.get(s["key"], s["at"])
        return s["at"]

    # -- the slashes --
    def _slash(self, pg, size, flip, t, z, pack):
        n = max(1, round(LENGTH[size] * z))
        frames = self._files(pack, size)
        step = min(len(frames) if len(frames) > 1 else STEPS, 99)
        i = min(step - 1, int(t * step))
        ck = (size, flip, i, n, pack is not None)
        if ck not in self._pics:
            if frames:
                pic = self._picture(pg, frames[i] if len(frames) > 1 else frames[0], n, flip)
                if len(frames) == 1 and pic is not None:
                    pic.fill((255, 255, 255, round(255 * min(1.0, 2 - 2 * (i + 1) / STEPS + 0.2))), special_flags=pg.BLEND_RGBA_MULT)
            else:
                pic = slash_picture(pg, size, n, flip, (i + 0.5) / STEPS, pack is not None)
            self._pics[ck] = pic
        return self._pics[ck]

    def _files(self, pack, size) -> list:
        if pack is None:
            return []
        ck = ("files", size)
        if ck not in self._pics:
            out = []
            while (f := pack.find(f"{KEY.format(size)}_{len(out) + 1}")) is not None:
                out.append(f)
            one = pack.find(KEY.format(size))
            self._pics[ck] = out or ([one] if one is not None else [])
        return self._pics[ck]

    def _picture(self, pg, path, n, flip):
        try:
            img = pg.image.load(str(path)).convert_alpha()
        except Exception as exc:                     # noqa: BLE001 (a bad file: no slash)
            print(f"[hitfx] {path}: {exc}")
            return None
        w, h = img.get_size()
        img = pg.transform.smoothscale(img, (n, max(1, round(n * h / w))))
        return pg.transform.flip(img, True, False) if flip else img

    # -- the splat --
    def _splat(self, pg, damage, z, pack, plain):
        ck = ("splat", damage, round(z, 2), pack is not None)
        if ck in self._pics:
            return self._pics[ck]
        if len(self._pics) > 400:
            self._pics.clear()
        text = str(damage)
        if pack is None:
            base = plain() if plain is not None else None
            w, h = base.get_size() if base is not None else (34, 16)
            pic = pg.Surface((max(w, 6 * len(text) + 3), max(h, 11)), pg.SRCALPHA)
            if base is not None:
                pic.blit(base, ((pic.get_width() - w) // 2, (pic.get_height() - h) // 2))
            x0, y0 = (pic.get_width() - 6 * len(text) + 1) // 2, (pic.get_height() - 7) // 2
            for colour, spread in (((0, 0, 0), 1), ((255, 255, 255), 0)):
                for c, ch in enumerate(text):
                    for p, on in enumerate(DIGITS[int(ch)]):
                        if on == "1":
                            pic.fill(colour, (x0 + 6 * c + p % 5 - spread, y0 + p // 5 - spread, 1 + 2 * spread, 1 + 2 * spread))
        else:
            w = max(4, round(SPLAT_W * z))
            path = pack.find(SPLAT_KEY)
            img = None
            if path is not None:
                try:
                    img = pg.image.load(str(path)).convert_alpha()
                    img = img.subsurface(img.get_bounding_rect())
                except Exception as exc:             # noqa: BLE001 (a bad file: the number alone)
                    print(f"[hitfx] {path}: {exc}")
            h = round(w * (img.get_height() / img.get_width() if img is not None else 0.46))
            pic = pg.Surface((w, h), pg.SRCALPHA)
            if img is not None:
                pic.blit(pg.transform.smoothscale(img, (w, h)), (0, 0))
            pg.font.init()
            path = pack.find_font(FONT_KEY)
            size = max(8, round(h * 0.62))
            font = pg.font.Font(str(path) if path is not None else None, size)
            words = [font.render(text, True, c) for c in ((0, 0, 0), (255, 255, 255))]
            x, y = (w - words[0].get_width()) / 2, (h - words[0].get_height()) / 2
            e = max(1, round(size / 14))
            for dx, dy in ((-e, 0), (e, 0), (0, -e), (0, e), (-e, -e), (e, e), (-e, e), (e, -e)):
                pic.blit(words[0], (round(x + dx), round(y + dy)))
            pic.blit(words[1], (round(x), round(y)))
        self._pics[ck] = pic
        return pic


def _ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 2


# how each is cut: (how far round the blade goes, how thick, its echoes: (behind it, nearer the middle, how strong))
CUTS = {SMALL: (62, 0.085, ()), MEDIUM: (80, 0.10, ((0.10, 0.94, 0.5),)),
        LARGE: (95, 0.125, ((0.07, 0.93, 0.6), (0.15, 0.86, 0.4)))}
LEAN = 42                                        # (degrees: from the upper left down to the lower right)


def slash_picture(pg, size: str, n: int, flip: bool, t: float, smooth: bool):
    """A slash `n` pixels across at `t` (0-1) of its way: a blade's path from the upper left round to the lower right,
    sharp at the front, its end following, then gone pale. Not `smooth`: hard-edged, for the original's pixels."""
    m = max(24, min(round(n * 0.75), 360)) if smooth else n      # (drawn twice as big; a big one's enlarged: soft, and quick)
    big = m * 2 if smooth else m
    turn, thick, echoes = CUTS[size]
    head, tail = _ease(t / 0.55), 0.75 * _ease((t - 0.35) / 0.65)
    fade = 1.0 if t < 0.5 else max(0.0, 1 - (t - 0.5) / 0.5) ** 0.8
    first, sweep = math.radians(270 - turn / 2 + LEAN), math.radians(turn)
    path = [(math.cos(first + sweep * i / 24), math.sin(first + sweep * i / 24)) for i in range(25)]
    lo, hi = [min(p[i] for p in path) for i in (0, 1)], [max(p[i] for p in path) for i in (0, 1)]
    r = 0.80 / max(hi[0] - lo[0], hi[1] - lo[1])
    cx, cy = (0.5 - r * (lo[i] + hi[i]) / 2 for i in (0, 1))

    def blade(to, radius, wide, a, b, colour):
        """From `a` to `b` of the way round (0-1): thin at its end, thickest near the front, a point."""
        if b - a < 0.03:
            return
        outer, inner = [], []
        for i in range(33):
            v = i / 32
            ang = first + sweep * (a + (b - a) * v)
            w = wide * v ** 1.1 * (1 - v ** 7) * min(1.0, (b - a) * 2.2)
            c, s = math.cos(ang), math.sin(ang)
            outer.append(((cx + c * (radius + w * 0.3)) * big, (cy + s * (radius + w * 0.3)) * big))
            inner.append(((cx + c * (radius - w * 0.7)) * big, (cy + s * (radius - w * 0.7)) * big))
        pg.draw.polygon(to, colour, outer + inner[::-1])

    alpha = lambda v: max(0, min(255, round(v * fade)))
    new = lambda colour=(150, 195, 255, 0): _filled(pg, big, colour)
    out = new()
    for behind, nearer, strong in echoes:
        blade(out, r * nearer, thick * 0.75, max(0, tail - behind * 0.4), max(0, head - behind), (150, 195, 255, alpha(210 * strong)))
    blade(out, r * 1.006, thick * 1.35, max(0, tail - 0.02), head, (25, 50, 120, alpha(190)))       # (seen on white too)
    blade(out, r, thick, tail, head, (185, 215, 255, alpha(240)))
    blade(out, r * 1.004, thick * 0.6, tail + (head - tail) * 0.12, head, (255, 255, 255, alpha(255)))
    if smooth:
        glow = new((90, 150, 255, 0))
        blade(glow, r, thick * 2.0, tail, head, (90, 150, 255, alpha(190)))
        few = max(6, big // 22)
        glow = pg.transform.smoothscale(pg.transform.smoothscale(glow, (few, few)), (big, big))
        glow.blit(out, (0, 0))
        out = glow
    if flip:
        out = pg.transform.flip(out, True, False)
    return pg.transform.smoothscale(out, (n, n)) if smooth else out


def _filled(pg, n, colour):
    s = pg.Surface((n, n), pg.SRCALPHA)
    s.fill(colour)                                 # (see-through, of the colour its edges blend with)
    return s
