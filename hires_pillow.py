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
hires_pillow.py - The enhanced graphics' drawing done with Pillow, for
tools and tests (the game uses hires_pygame.py). (our addition)

    pip install pillow
"""

from __future__ import annotations


def _rgb(c):
    return tuple(int(v) for v in c[:3])


class PillowBackend:
    def __init__(self):
        from PIL import Image
        self.Image = Image

    def new(self, w, h):
        return self.Image.new("RGB", (w, h), (0, 0, 0))

    def new_clear(self, w, h):
        return self.Image.new("RGBA", (w, h), (0, 0, 0, 0))

    def from_indexed(self, pixels, w, h, palette, alpha):
        """Palette indices -> RGBA. alpha None: colour 0 see-through; True:
        all shows; bytes: a mask (0 = see-through)."""
        cols = [bytes(_rgb(c) + (255,)) for c in palette] + [b"\0\0\0\xff"] * (256 - len(palette))
        clear = bytes(4)
        if alpha is None:
            data = b"".join(cols[p] if p else clear for p in pixels)
        elif alpha is True:
            data = b"".join(cols[p] for p in pixels)
        else:
            data = b"".join(cols[p] if a else clear for p, a in zip(pixels, alpha))
        return self.Image.frombytes("RGBA", (w, h), data)

    def enlarge(self, pic, k, smooth):
        if k == 1:
            return pic
        w, h = pic.size
        if not smooth:
            return pic.resize((w * k, h * k), self.Image.NEAREST)
        from hires import scale2x, smooth_steps
        data = pic.tobytes()
        px = [data[i:i + 4] for i in range(0, len(data), 4)]
        cw, ch = w, h
        for _ in range(smooth_steps(k)):
            px, cw, ch = scale2x(px, cw, ch), cw * 2, ch * 2
        out = self.Image.frombytes("RGBA", (cw, ch), b"".join(px))
        return out if (cw, ch) == (w * k, h * k) else out.resize((w * k, h * k), self.Image.LANCZOS)

    def load(self, path):
        return self.Image.open(path).convert("RGBA")

    def size(self, pic):
        return pic.size

    def scale(self, pic, w, h, smooth):
        if pic.size == (w, h):
            return pic
        return pic.resize((w, h), self.Image.LANCZOS if smooth else self.Image.NEAREST)

    def crop(self, pic, rect):
        x, y, w, h = rect
        return pic.crop((x, y, x + w, y + h))

    def flip(self, pic):
        return pic.transpose(self.Image.FLIP_LEFT_RIGHT)

    def blit(self, dst, pic, x, y, clip):
        cx1, cy1, cx2, cy2 = clip
        w, h = pic.size
        x1, y1 = max(x, cx1), max(y, cy1)
        x2, y2 = min(x + w, cx2), min(y + h, cy2)
        if x2 <= x1 or y2 <= y1:
            return
        part = pic.crop((x1 - x, y1 - y, x2 - x, y2 - y))
        if part.mode == "RGBA":
            dst.paste(part, (x1, y1), part)
        else:
            dst.paste(part, (x1, y1))

    def fill(self, dst, rect, rgb, clip):
        x, y, w, h = rect
        cx1, cy1, cx2, cy2 = clip
        x1, y1, x2, y2 = max(x, cx1), max(y, cy1), min(x + w, cx2), min(y + h, cy2)
        if x2 > x1 and y2 > y1:
            dst.paste(_rgb(rgb), (x1, y1, x2, y2))

    def shade_polygon(self, dst, points, rgb, alpha):
        """Darken (or tint) a polygon with rgb at alpha (0-255)."""
        from PIL import ImageDraw
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        x1, y1 = max(0, int(min(xs))), max(0, int(min(ys)))
        x2, y2 = min(dst.size[0], int(max(xs)) + 1), min(dst.size[1], int(max(ys)) + 1)
        if x2 <= x1 or y2 <= y1:
            return
        region = dst.crop((x1, y1, x2, y2)).convert("RGBA")
        over = self.Image.new("RGBA", region.size, (0, 0, 0, 0))
        ImageDraw.Draw(over).polygon([(x - x1, y - y1) for x, y in points], fill=_rgb(rgb) + (alpha,))
        dst.paste(self.Image.alpha_composite(region, over).convert(dst.mode), (x1, y1))

    def mix(self, a, b, t):
        """(our addition) Two whole pictures, b this much (0..1) over a."""
        return self.Image.blend(a.convert("RGB"), b.convert("RGB"), t)

    def blend_towards(self, pic, rgb, t):
        solid = self.Image.new("RGBA", pic.size, _rgb(rgb) + (255,))
        out = self.Image.blend(pic, solid, t)
        out.putalpha(pic.getchannel("A"))
        return out

    def colorize(self, pic, rgb):
        """Keep the shape (alpha), multiply its colours by rgb (white -> rgb)."""
        from PIL import ImageChops
        solid = self.Image.new("RGBA", pic.size, _rgb(rgb) + (255,))
        out = ImageChops.multiply(pic, solid)
        out.putalpha(pic.getchannel("A"))
        return out

    def silhouette(self, pic, rgb):
        """The picture's shape in one flat colour."""
        out = self.Image.new("RGBA", pic.size, _rgb(rgb) + (255,))
        out.putalpha(pic.getchannel("A"))
        return out

    def text(self, path, size, text, rgb):
        """A line of text in a TrueType font: (picture, its height above the
        capitals' top, the capitals' height)."""
        from PIL import ImageDraw, ImageFont
        f = self._fonts.get((str(path), size)) if hasattr(self, "_fonts") else None
        if f is None:
            self._fonts = getattr(self, "_fonts", {})
            f = self._fonts[(str(path), size)] = ImageFont.truetype(str(path), size)
        ascent, descent = f.getmetrics()
        cap_h = -f.getbbox("H", anchor="ls")[1]
        cap_top = ascent - cap_h
        w = max(1, int(round(f.getlength(text))) + 2)
        pic = self.Image.new("RGBA", (w, ascent + descent), (0, 0, 0, 0))
        ImageDraw.Draw(pic).text((0, ascent), text, font=f, fill=_rgb(rgb) + (255,), anchor="ls")
        return pic, cap_top, cap_h

    def text_length(self, path, size, text):
        """How wide a line comes out (pixels) in a TrueType font."""
        from PIL import ImageFont
        self._fonts = getattr(self, "_fonts", {})
        f = self._fonts.get((str(path), size))
        if f is None:
            f = self._fonts[(str(path), size)] = ImageFont.truetype(str(path), size)
        return f.getlength(text)

    def rgb_bytes(self, pic):
        return pic.convert("RGB").tobytes()

    def save(self, pic, path):
        pic.save(path)
