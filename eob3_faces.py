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
eob3_faces - (our addition, EOB3 step E3-6) EOB3's character portraits for EOB1/2.

EYE.RES holds 82 portraits ("Portrait 0".."Portrait 81", 31x32, drawn in its
"Fixed palette"). 0-52 are the faces of our shared pool (faces.py) redrawn; 53-81 are
new. With an EOB3 folder known, EOB1/2 draw these instead of their own (hud.py),
each pixel turned into the nearest of the colours the game's own faces use - so a
level's palette change, which leaves those alone, leaves these alone too.
"""
from __future__ import annotations

from pathlib import Path

COUNT = 82                      # portraits in EYE.RES
FIRST_RESOURCE = "Portrait 0"
PALETTE = "Fixed palette"

EYE_RES: Path | None = None     # an override: the EOB3 host sets its own EYE.RES here
_no_search = False              # (test hook) don't look for the EOB3 folder on the disk
_found: dict = {}               # the search's answer, once per process
_loaded: dict = {}              # EYE.RES path -> load_rgb's answer


def find_eye_res_in(folder) -> Path | None:
    """`folder`'s EYE.RES (any letter case), or None."""
    try:
        for p in Path(folder).iterdir():
            if p.name.upper() == "EYE.RES" and p.is_file():
                return p
    except (OSError, TypeError):
        pass
    return None


def find_eye_res() -> Path | None:
    """EYE_RES, else the EOB3 folder the launcher knows (remembered, or found near the program)."""
    if EYE_RES is not None:
        return Path(EYE_RES)
    if _no_search:
        return None
    if "eye" not in _found:
        try:
            import launcher
            import settings
            folder = launcher.find_data_dir(settings.data_dir_for(settings.load(), "eob3"), "eob3")
        except Exception:                      # noqa: BLE001 (no settings, no search: no EOB3 faces)
            folder = None
        _found["eye"] = find_eye_res_in(folder) if folder else None
    return _found["eye"]


def load_rgb(eye_res) -> list[tuple[int, int, list[tuple[int, int, int]]]]:
    """The 82 portraits as (width, height, an RGB colour per pixel)."""
    key = str(eye_res)
    if key in _loaded:
        return _loaded[key]
    from aesop.bitmap import Shapes
    from aesop.palette import Palette
    from aesop.res import ResFile
    res = ResFile(Path(eye_res))
    pal = Palette(res.data(PALETTE))
    first = res.find(FIRST_RESOURCE)
    out = []
    for i in range(COUNT):
        num = res.find(f"Portrait {i}")
        shapes = Shapes(res.entry(num if num is not None else first + i).data)
        w, h = shapes.size(0)
        out.append((w, h, [pal.rgb(c) for c in shapes.decode(0)]))
    _loaded[key] = out
    return out


def to_indexed(face, palette, allowed, cache: dict | None = None) -> bytes:
    """A portrait as 32x32 indices of `palette`: each pixel the nearest colour among
    `allowed`; columns past the face's width the allowed colour nearest black. `cache`
    (colour -> index) can be shared between faces converted for the same palette."""
    w, h, rgb = face
    cache = {} if cache is None else cache

    def near(c):
        got = cache.get(c)
        if got is None:
            got = min(allowed, key=lambda i: sum((a - b) ** 2 for a, b in zip(palette[i][:3], c)))
            cache[c] = got
        return got

    black = near((0, 0, 0))
    out = bytearray([black]) * (32 * 32)
    for y in range(min(h, 32)):
        for x in range(min(w, 32)):
            out[y * 32 + x] = near(tuple(rgb[y * w + x]))
    return bytes(out)


def _shape_with_rows(table: bytes, pixels: bytes, w: int, h: int) -> bytes:
    """A one-shape "1.10" table `table` with its rows replaced by `pixels` (w x h palette indices, all painted)."""
    import struct
    off = struct.unpack_from("<I", table, 8)[0]
    rows = bytearray()
    for y in range(h):
        row = pixels[y * w:(y + 1) * w]
        for x in range(0, w, 127):
            part = row[x:x + 127]
            rows += bytes(((len(part) << 1) | 1,)) + part
        rows.append(0)
    return table[:off + 24] + bytes(rows)


def use_segacd_faces(res) -> int:
    """(Portraits: Sega CD) EOB3's own screens, original view: its portrait pictures 0-52 replaced in `res`
    (in memory) by the US disc's faces, each pixel the nearest colour the original faces use. Returns how many
    were replaced (0: not the Sega CD style, no disc, or a damaged one)."""
    import hud
    if hud.FACE_STYLE != "segacd":
        return 0
    got = hud._segacd_faces()
    if got is None:
        return 0
    from aesop.bitmap import Shapes
    from aesop.palette import Palette
    pal = Palette(res.data(PALETTE))
    pal8 = [pal.rgb(i) for i in range(256)]
    nums = [res.find(f"Portrait {i}") for i in range(len(got.pictures))]
    if any(n is None for n in nums):
        return 0
    allowed = sorted({c for n in nums for c in Shapes(res.entry(n).data).decode(0)})
    cache: dict = {}
    done = 0
    for n, pic in zip(nums, got.pictures):
        table = res.entry(n).data
        w, h = Shapes(table).size(0)
        idx = to_indexed((32, 32, [got.palette[i] for i in pic]), pal8, allowed, cache)
        px = b"".join(idx[y * 32:y * 32 + w] for y in range(min(h, 32)))
        res.patch(n, _shape_with_rows(table, px, w, min(h, 32)))
        done += 1
    return done


# (our fix) EOB2's joined characters, summoned into EOB3 as its portraits 44-49 (in EYE.RES those
# are EOB1's, Anya to Tod Uphill, whom nobody can choose): portrait -> EOB2's picture's name
EOB2_NPCS = {44: "npc_portrait1_Insal", 45: "npc_portrait2_Calandra", 46: "npc_portrait3_Shorn",
             47: "npc_portrait4_San-raal", 48: "npc_portrait5_Tanglor", 49: "npc_portrait6_Amber"}


def use_eob2_npcs(res, eob2_dir) -> int:
    """EOB3's portraits 44-49 replaced in `res` (in memory) by EOB2's joined characters' faces,
    each pixel the nearest colour the original faces use. Returns how many (0: no EOB2 folder)."""
    if not eob2_dir:
        return 0
    import games
    import hud
    from aesop.bitmap import Shapes
    from aesop.palette import Palette
    before = games.current().id
    try:
        games.select("eob2")
        from menus import main_menu_background
        faces = hud.load_hud_graphics(eob2_dir).npc_portraits
        eob2_pal = main_menu_background(eob2_dir)[1]
    finally:
        games.select(before)
    pal = Palette(res.data(PALETTE))
    pal8 = [pal.rgb(i) for i in range(256)]
    allowed = sorted({c for i in range(44) for c in Shapes(res.entry(res.find(f"Portrait {i}")).data).decode(0)})
    cache: dict = {}
    done = 0
    for (num, _name), face in zip(EOB2_NPCS.items(), faces):
        n = res.find(f"Portrait {num}")
        table = res.entry(n).data
        w, h = Shapes(table).size(0)
        idx = to_indexed((face.width, face.height, [tuple(eob2_pal[c][:3]) for c in face.pixels]), pal8, allowed, cache)
        res.patch(n, _shape_with_rows(table, b"".join(idx[y * 32:y * 32 + w] for y in range(min(h, 32))), w, min(h, 32)))
        done += 1
    return done
