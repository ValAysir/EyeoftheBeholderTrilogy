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
aesop.story3 - (our addition) EOB3's words changed: the user's own story.

aesop/story3_text.py (written by import_dialogue_eob3.py from an edited dialogue_eob3.txt) holds
the lines that differ from the game's: EYE.RES's strings by number, the films' captions by film and
place. Each is kept with a checksum of the original it stands for, so a different EYE.RES or film
(another language or version) keeps its own words. No file, or empty tables: EOB3 as it was.

A film's caption is a part of its pictures: rows 122-199, colour 11 on colour 10. caption() finds
one of ours by the strip's checksum and draws it there in EOB3's own "Ornate font" (EYE.RES 185),
the captions' lettering; the film's wipes, fades and timing work on it as before.
"""
from __future__ import annotations

import zlib
from pathlib import Path

W, TOP, BOTTOM = 320, 122, 200                 # the strip a caption is on
PAPER, INK = 10, 11
FONT = 185
FIRST_LINE, PITCH, WIDEST = 140, 15, 316       # as the original captions
MOST_LINES = 4
_fonts: dict = {}


def tables() -> tuple[dict, dict]:
    """({string number: (checksum, words)}, {film: {the strip's checksum: (words, hold)}})"""
    try:
        from aesop import story3_text as t
    except ImportError:
        return {}, {}
    return t.STRINGS, t.CAPTIONS


def checksum(data: bytes) -> int:
    return zlib.crc32(bytes(data))


def string(num: int, original: str) -> str:
    """The words of string `num`: ours, when `original` is what ours was written for."""
    new = tables()[0].get(num)
    if new is None or new[0] != checksum(original.encode("latin-1", "replace")):
        return original
    return new[1]


def font(folder):
    """The captions' font from the EYE.RES in `folder`, or None."""
    key = str(folder)
    if key not in _fonts:
        _fonts[key] = None
        try:
            from aesop.font import Font
            from aesop.res import ResFile
            path = next(p for p in Path(folder).iterdir() if p.name.upper() == "EYE.RES")
            _fonts[key] = Font(ResFile(path).entry(FONT).data)
        except Exception as exc:               # noqa: BLE001 (no EYE.RES by the film: its own captions)
            print(f"[eob3] no font for our captions: {exc!r}")
    return _fonts[key]


def lines(f, text: str) -> list[str]:
    """`text` broken to the strip's width, on as few lines as it takes and those much of a length."""
    out = _lines(f, text, WIDEST)
    for width in range(WIDEST - 4, WIDEST // 2, -4):
        less = _lines(f, text, width)
        if len(less) > len(out) or any(f.text_width(s) > width for s in less):
            break
        out = less
    return out


def _lines(f, text: str, widest: int) -> list[str]:
    out: list[str] = []
    for part in text.split("\n"):
        line = ""
        for word in part.split():
            longer = f"{line} {word}".strip()
            if line and f.text_width(longer) > widest:
                out.append(line)
                longer = word
            line = longer
        out.append(line)
    return out


def strip(pic) -> bytes | None:
    """A picture's caption strip, or None if it has none (or is another shape)."""
    if pic.width != W or pic.height != BOTTOM or not pic.mask[TOP * W]:
        return None
    return bytes(pic.pixels[TOP * W:BOTTOM * W])


def draw(f, text: str) -> bytes:
    """The strip with `text` on it."""
    out = bytearray([PAPER]) * ((BOTTOM - TOP) * W)
    for n, line in enumerate(lines(f, text)[:MOST_LINES]):
        x, y = (W - f.text_width(line)) // 2, FIRST_LINE - TOP + n * PITCH
        for c in line:
            g = f.glyph(ord(c))
            if g is None:
                continue
            w, h, pix = g
            for i, v in enumerate(pix):
                px, py = x + i % w, y + i // w
                if v and 0 <= px < W and 0 <= py < BOTTOM - TOP:
                    out[py * W + px] = INK
            x += w
    return bytes(out)


def caption(gff, pics, holds: dict) -> None:
    """Our captions put on the film's pictures `pics` (cine's, just decoded); into `holds`, by our
    strip's checksum, how long (ms) the film stands still when it comes up: time to read it."""
    path = Path(str(getattr(gff, "path", "")))
    ours = tables()[1].get(path.stem.upper())
    if not ours:
        return
    for pic in pics:
        old = strip(pic)
        new = ours.get(checksum(old)) if old is not None else None
        if new is None:
            continue
        text, hold = new
        f = font(path.parent)
        if f is None:
            return
        pixels = bytearray(pic.pixels)
        pixels[TOP * W:BOTTOM * W] = mine = draw(f, text)
        if hold:
            holds.setdefault(checksum(mine), hold)   # (cine makes it 0 once held: more pictures may carry it)
        pic.pixels = bytes(pixels)
