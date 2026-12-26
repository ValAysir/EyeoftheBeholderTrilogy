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
hires_pygame.py - The enhanced graphics' drawing done with Pygame (what
the game uses; hires_pillow.py does the same with Pillow). (our addition)
"""

from __future__ import annotations

import pygame


def _rgb(c):
    return tuple(int(v) for v in c[:3])


class PygameBackend:
    def new(self, w, h):
        surf = pygame.Surface((w, h))
        surf.fill((0, 0, 0))
        return surf

    def new_clear(self, w, h):
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        surf.fill((0, 0, 0, 0))
        return surf

    def from_indexed(self, pixels, w, h, palette, alpha):
        """Palette indices -> an RGBA surface. alpha None: colour 0
        see-through; True: all shows; bytes: a mask (0 = see-through)."""
        out = pygame.Surface((w, h), pygame.SRCALPHA)
        if isinstance(alpha, (bytes, bytearray)):
            cols = [bytes(_rgb(c) + (255,)) for c in palette] + [b"\0\0\0\xff"] * (256 - len(palette))
            clear = bytes(4)
            data = b"".join(cols[p] if a else clear for p, a in zip(pixels, alpha))
            return pygame.image.frombuffer(data, (w, h), "RGBA").copy()
        to_surface = getattr(pygame.image, "frombytes", None) or pygame.image.fromstring
        p8 = to_surface(bytes(pixels), (w, h), "P")
        p8.set_palette([_rgb(c) for c in palette] + [(0, 0, 0)] * (256 - len(palette)))
        if alpha is None:
            p8.set_colorkey(0)
        else:
            out.fill((0, 0, 0, 255))
        out.blit(p8, (0, 0))
        return out

    def enlarge(self, pic, k, smooth):
        if k == 1:
            return pic
        w, h = pic.get_size()
        if not smooth:
            return pygame.transform.scale(pic, (w * k, h * k))
        from hires import smooth_steps
        for _ in range(smooth_steps(k)):
            pic = pygame.transform.scale2x(pic)
        if pic.get_size() != (w * k, h * k):
            pic = pygame.transform.smoothscale(pic, (w * k, h * k))
        return pic

    def load(self, path):
        surf = pygame.image.load(str(path))
        rgba = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
        rgba.blit(surf, (0, 0))
        return rgba

    def size(self, pic):
        return pic.get_size()

    def scale(self, pic, w, h, smooth):
        if pic.get_size() == (w, h):
            return pic
        if smooth:
            return pygame.transform.smoothscale(pic, (w, h))
        return pygame.transform.scale(pic, (w, h))

    def crop(self, pic, rect):
        return pic.subsurface(pygame.Rect(rect).clip(pic.get_rect())).copy()

    def view(self, pic, rect):
        """(performance) A part of a picture to draw from at once: no copy."""
        return pic.subsurface(pygame.Rect(rect).clip(pic.get_rect()))

    def flatten(self, pic):
        """(performance) A picture kept for drawing again and again: opaque all
        over -> without its alpha; in the screen's pixel format."""
        if not hasattr(pic, "get_flags") or not hasattr(pygame, "mask"):
            return pic                         # (a stand-in pygame: as it is)
        if pic.get_flags() & pygame.SRCALPHA:
            w, h = pic.get_size()
            if pygame.mask.from_surface(pic, 254).count() == w * h:
                plain = pygame.Surface((w, h))
                plain.blit(pic, (0, 0))
                pic = plain
        if pygame.display.get_surface() is not None:
            pic = pic.convert_alpha() if pic.get_flags() & pygame.SRCALPHA else pic.convert()
        return pic

    def flip(self, pic):
        return pygame.transform.flip(pic, True, False)

    def prepare(self, pic):
        """(performance) A picture made quick to draw, once: cut to the part
        that shows, and one that's opaque all over without its alpha (a plain
        copy then, not a blend). (picture or None for nothing showing, dx, dy)."""
        try:
            if not pic.get_flags() & pygame.SRCALPHA:
                return pic, 0, 0
            r = pic.get_bounding_rect(1)
        except AttributeError:                 # (a stand-in pygame: as it is)
            return pic, 0, 0
        if not r.w or not r.h:
            return None, 0, 0
        if r.size != pic.get_size():
            pic = pic.subsurface(r).copy()
        return self.flatten(pic), r.x, r.y

    def blit(self, dst, pic, x, y, clip):
        x1, y1, x2, y2 = clip
        old = dst.get_clip()
        dst.set_clip(pygame.Rect(x1, y1, max(0, x2 - x1), max(0, y2 - y1)))
        dst.blit(pic, (x, y))
        dst.set_clip(old)

    def fill(self, dst, rect, rgb, clip):
        x1, y1, x2, y2 = clip
        r = pygame.Rect(rect).clip(pygame.Rect(x1, y1, max(0, x2 - x1), max(0, y2 - y1)))
        if r.w and r.h:
            dst.fill(_rgb(rgb), r)

    def shade_polygon(self, dst, points, rgb, alpha):
        """Darken (or tint) a polygon with rgb at alpha (0-255)."""
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        x1, y1 = int(min(xs)), int(min(ys))
        w, h = int(max(xs)) - x1 + 1, int(max(ys)) - y1 + 1
        if w <= 0 or h <= 0:
            return
        over = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.polygon(over, _rgb(rgb) + (alpha,), [(x - x1, y - y1) for x, y in points])
        dst.blit(over, (x1, y1))

    def mix(self, a, b, t):
        """(our addition) Two whole pictures, b this much (0..1) over a."""
        out = a.copy()
        top = b.convert()
        top.set_alpha(int(round(max(0.0, min(1.0, t)) * 255)))
        out.blit(top, (0, 0))
        return out

    def blend_towards(self, pic, rgb, t):
        """Move the colours part of the way (t) towards rgb; alpha kept."""
        out = pic.copy()
        k = int(round((1 - t) * 255))
        out.fill((k, k, k, 255), special_flags=pygame.BLEND_RGBA_MULT)
        r, g, b = _rgb(rgb)
        out.fill((int(r * t), int(g * t), int(b * t), 0), special_flags=pygame.BLEND_RGBA_ADD)
        return out

    def colorize(self, pic, rgb):
        out = pic.copy()
        out.fill(_rgb(rgb) + (255,), special_flags=pygame.BLEND_RGBA_MULT)
        return out

    def silhouette(self, pic, rgb):
        """The picture's shape in one flat colour."""
        out = pic.copy()
        out.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MULT)
        out.fill(_rgb(rgb) + (0,), special_flags=pygame.BLEND_RGBA_ADD)
        return out

    def text(self, path, size, text, rgb):
        """A line of text in a TrueType font: (picture, its height above the
        capitals' top, the capitals' height)."""
        if not pygame.font.get_init():
            pygame.font.init()
        fonts = self.__dict__.setdefault("_fonts", {})
        f = fonts.get((str(path), size))
        if f is None:
            f = fonts[(str(path), size)] = pygame.font.Font(str(path), size)
        metrics = f.metrics("H")
        cap_h = metrics[0][3] if metrics and metrics[0] else int(size * 0.7)
        cap_top = f.get_ascent() - cap_h
        pic = f.render(text, True, _rgb(rgb))
        out = pygame.Surface(pic.get_size(), pygame.SRCALPHA)
        out.blit(pic, (0, 0))
        return out, cap_top, cap_h

    def text_length(self, path, size, text):
        """How wide a line comes out (pixels) in a TrueType font."""
        if not pygame.font.get_init():
            pygame.font.init()
        fonts = self.__dict__.setdefault("_fonts", {})
        f = fonts.get((str(path), size))
        if f is None:
            f = fonts[(str(path), size)] = pygame.font.Font(str(path), size)
        return f.size(text)[0]

    def rgb_bytes(self, pic):
        return pygame.image.tobytes(pic, "RGB") if hasattr(pygame.image, "tobytes") \
            else pygame.image.tostring(pic, "RGB")

    def save(self, pic, path):
        pygame.image.save(pic, str(path))

