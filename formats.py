# Eye of the Beholder clone in Python
# Copyright (C) 2026 The EOB Python clone authors
#
# File format details were worked out with reference to ScummVM's kyra
# engine (https://www.scummvm.org), Copyright (C) the ScummVM Team.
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
formats.py - Decoders for Westwood's data formats used by Eye of the Beholder.

Pure Python, no Pygame: everything returns bytes / lists so it can be tested
and reused by tools. Covered so far:

  * Format80 (a.k.a. LCW) decompression
  * The Westwood "CPS" container used by .CPS, .CMP, .EGA and .INF files
  * VGA palettes (.COL / .PAL)

------------------------------------------------------------------------------
CPS container (little-endian)
------------------------------------------------------------------------------
    u16  size of the rest of the file (file size - 2)
    u16  compression: 0 = none, 4 = Format80 (all EOB1 files use 4)
    u32  uncompressed size (64000 for a 320x200 image)
    u16  embedded palette size (0 in EOB1; palettes live in .COL/.PAL)
    ...  palette (if any), then the compressed data

A decoded 64000-byte image is 320x200, one byte per pixel (a palette index),
row by row. LEVELn.INF uses the same container but holds level data, not
pixels.

------------------------------------------------------------------------------
Format80 / LCW commands (read one command byte, then act on it)
------------------------------------------------------------------------------
    0CCCPPPP PPPPPPPP   copy (C+3) bytes from (current output - P)
    10CCCCCC            copy C literal bytes from the input (C = 0: end)
    11CCCCCC PPPP(u16)  copy (C+3) bytes from absolute output position P
    11111110 CCCC VV    fill C bytes with value V          (0xFE, u16 count)
    11111111 CCCC PPPP  copy C bytes from absolute position P (0xFF)
Copies run byte by byte, so a source overlapping the destination repeats
data (that's how short patterns are expanded).
------------------------------------------------------------------------------
"""

from __future__ import annotations

import struct

SCREEN_W, SCREEN_H = 320, 200
CPS_HEADER = struct.Struct("<HHIH")


def lcw_decompress(src: bytes, out_size: int, start: int = 0) -> bytes:
    """Decompress Format80/LCW data from src[start:] into out_size bytes."""
    dst = bytearray(out_size)
    sp, dp = start, 0
    n = len(src)

    def copy_from(pos: int, count: int) -> None:
        nonlocal dp
        count = min(count, out_size - dp)
        if pos < 0:
            raise ValueError("Format80: back-reference before start of output")
        if pos + count <= dp:                      # no overlap: fast slice copy
            dst[dp:dp + count] = dst[pos:pos + count]
            dp += count
        else:                                      # overlap: byte by byte
            for i in range(count):
                dst[dp] = dst[pos + i]
                dp += 1

    while sp < n and dp < out_size:
        cmd = src[sp]
        sp += 1
        if cmd & 0x80 == 0:                        # 0CCCPPPP PPPPPPPP: relative copy
            count = (cmd >> 4) + 3
            rel = ((cmd & 0x0F) << 8) | src[sp]
            sp += 1
            copy_from(dp - rel, count)
        elif cmd & 0x40 == 0:                      # 10CCCCCC: literal run
            count = cmd & 0x3F
            if count == 0:
                break                              # end marker
            count = min(count, out_size - dp)
            dst[dp:dp + count] = src[sp:sp + count]
            sp += count
            dp += count
        elif cmd == 0xFE:                          # fill
            count, value = struct.unpack_from("<HB", src, sp)
            sp += 3
            count = min(count, out_size - dp)
            dst[dp:dp + count] = bytes([value]) * count
            dp += count
        elif cmd == 0xFF:                          # long absolute copy
            count, pos = struct.unpack_from("<HH", src, sp)
            sp += 4
            copy_from(pos, count)
        else:                                      # 11CCCCCC: short absolute copy
            count = (cmd & 0x3F) + 3
            (pos,) = struct.unpack_from("<H", src, sp)
            sp += 2
            copy_from(pos, count)

    return bytes(dst)


def rle_decompress(data: bytes, out_size: int, start: int = 0) -> bytes:
    """CPS compression method 3 (Screen::decodeFrame3, PC: big-endian runs; EOB2's
    monster sheets use it; trilogy build). A signed code byte: 0 = u16 count (big
    endian) and a byte to repeat; negative = repeat the next byte -code times;
    positive = copy that many bytes."""
    dst = bytearray()
    sp = start
    while len(dst) < out_size and sp < len(data):
        code = data[sp]
        sp += 1
        if code == 0:
            count = (data[sp] << 8) | data[sp + 1]
            dst += bytes([data[sp + 2]]) * count
            sp += 3
        elif code > 127:
            dst += bytes([data[sp]]) * (256 - code)
            sp += 1
        else:
            dst += data[sp:sp + code]
            sp += code
    return bytes(dst[:out_size]).ljust(out_size, b"\0")


def decode_cps(data: bytes) -> tuple[bytes, bytes | None]:
    """Unpack a Westwood CPS container. Returns (payload, embedded_palette)."""
    if len(data) < CPS_HEADER.size:
        raise ValueError("CPS: file too small")
    _size, method, out_size, pal_size = CPS_HEADER.unpack_from(data, 0)
    pos = CPS_HEADER.size
    palette = data[pos:pos + pal_size] if pal_size else None
    pos += pal_size

    if method == 0:
        return data[pos:pos + out_size], palette
    if method == 4:
        return lcw_decompress(data, out_size, start=pos), palette
    if method == 3:
        return rle_decompress(data, out_size, start=pos), palette
    raise ValueError(f"CPS: unsupported compression method {method}")


def decode_image(data: bytes) -> bytes:
    """Decode a full-screen CPS/CMP image to 64000 palette indices (320x200)."""
    pixels, _pal = decode_cps(data)
    if len(pixels) != SCREEN_W * SCREEN_H:
        raise ValueError(f"not a 320x200 image ({len(pixels)} bytes)")
    return pixels


def load_palette(data: bytes) -> list[tuple[int, int, int]]:
    """Read a 768-byte VGA palette into 256 (r, g, b) tuples in 0..255.

    The VGA DAC uses 6-bit components (0..63). Only the low 6 bits count, as
    in the original engine: the level palettes (BRICK.PAL etc.) have stray
    high bits set, which is why they looked wrong before masking. The result
    is scaled up so 63 becomes 255.
    """
    if len(data) < 768:
        raise ValueError("palette must be 768 bytes")
    raw = bytes(((v & 0x3F) << 2) | ((v & 0x3F) >> 4) for v in data[:768])
    return [tuple(raw[i:i + 3]) for i in range(0, 768, 3)]


# ---------------------------------------------------------------------------
# Wall graphics: .VCN tiles and .VMP layouts
# ---------------------------------------------------------------------------

def parse_vcn(data: bytes) -> tuple[bytes, bytes]:
    """Decode a .VCN file into (colour_table, tiles).

    After CPS decompression the layout is:
        u16       number of tiles
        32 bytes  colour table: palette indices for nibble values. Entries
                  0-15 colour floor/ceiling tiles, 16-31 colour wall tiles.
        ...       tiles, 32 bytes each: 8x8 pixels at 4 bits per pixel,
                  4 bytes per row, high nibble = left pixel
    """
    raw, _pal = decode_cps(data)
    (count,) = struct.unpack_from("<H", raw, 0)
    colours = raw[2:34]
    tiles = raw[34:34 + count * 32]
    return colours, tiles


def parse_vmp(data: bytes) -> list[int]:
    """Decode a .VMP file (uncompressed) into its list of u16 tile references.

    Layout: u16 count, then `count` little-endian u16 entries. Each entry is
    a tile number in bits 0-13, bit 14 = draw mirrored, bit 15 = draw the tile
    with transparency on top of the floor/ceiling (0 = nothing here).
    The first 330 entries (22x15) are the floor-and-ceiling backdrop; then
    each wall set has 431 entries covering every view position.
    """
    (count,) = struct.unpack_from("<H", data, 0)
    return list(struct.unpack_from(f"<{count}H", data, 2))


# ---------------------------------------------------------------------------
# The Amiga versions' pictures (our addition: the trilogy build)
# ---------------------------------------------------------------------------

AMIGA_PICTURE = 40000          # 5 bit-planes of 320x200 (40 bytes a row each)
AMIGA_PICTURE_PAL = 40064      # EOB1: the same, then its 32-colour palette


def amiga_planar_to_chunky(data: bytes, w: int = 320, h: int = 200, depth: int = 5) -> bytes:
    """Bit-planes (one after the other, each w/8 bytes a row) to one colour
    index a pixel (Screen::convertAmigaGfx, the bitmap layout)."""
    pw = (w + 7) // 8
    plane = pw * h
    out = bytearray(w * h)
    for y in range(h):
        row = y * pw
        for xb in range(pw):
            bits = [data[row + xb + plane * i] for i in range(depth)]
            for bit in range(8):
                x = xb * 8 + bit
                if x >= w:
                    break
                shift = 7 - bit
                col = 0
                for i in range(depth):
                    col |= ((bits[i] >> shift) & 1) << i
                out[y * w + x] = col
    return bytes(out)


def amiga_palette(data: bytes, colours: int = 32) -> list[tuple[int, int, int]]:
    """An Amiga palette: big-endian 0x0RGB words (Palette::loadAmigaPalette:
    4 bits a component, made 6-bit by v * 63 // 15), scaled to 0..255 as
    load_palette scales the VGA's 6 bits."""
    out = []
    for i in range(colours):
        word = (data[2 * i] << 8) | data[2 * i + 1]
        comps = []
        for shift in (8, 4, 0):
            v6 = ((word >> shift) & 0xF) * 0x3F // 0xF
            comps.append((v6 << 2) | (v6 >> 4))
        out.append(tuple(comps))
    return out


def decode_amiga_cps(data: bytes) -> tuple[bytes, list[list[tuple[int, int, int]]]]:
    """An Amiga CPS picture: (320x200 colour indices 0-31, its palettes).
    Screen_EoB::loadBitmap / loadEoBBitmap: the header is the PC's; EOB1 hides
    its palette in the 64 bytes after the picture (colour 0 then black), EOB2
    keeps palettes in the header (64 bytes each). A file that isn't a picture -
    not a CPS (the size field disagrees, beyond ScummVM's 2-byte tolerance), or
    a CPS holding something else (the sound files) - raises ValueError."""
    if len(data) < CPS_HEADER.size:
        raise ValueError("Amiga CPS: file too small")
    size_field, method, out_size, pal_size = CPS_HEADER.unpack_from(data, 0)
    if ((size_field + 5) & ~3) != ((len(data) + 3) & ~3) or method not in (0, 4):
        raise ValueError("not a CPS file")
    if out_size not in (AMIGA_PICTURE, AMIGA_PICTURE_PAL):
        raise ValueError(f"not a 320x200 Amiga picture ({out_size} bytes)")
    payload, header_pal = decode_cps(data)
    if len(payload) < out_size:
        raise ValueError("Amiga CPS: picture cut short")
    palettes = []
    if out_size == AMIGA_PICTURE_PAL:
        pal = amiga_palette(payload[AMIGA_PICTURE:AMIGA_PICTURE_PAL])
        palettes.append([(0, 0, 0)] + pal[1:])          # (_palettes[0]->fill(0, 1, 0))
    elif header_pal:
        palettes += [amiga_palette(header_pal[i:i + 64]) for i in range(0, len(header_pal) - 63, 64)]
    return amiga_planar_to_chunky(payload[:AMIGA_PICTURE]), palettes
