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
export_eob3 - (our addition) EOB3's pictures for the export tool (export_assets.py --game
eob3): every EYE.RES shape table, its palettes and fonts, and the four films' pictures, as
PNG with a JSON per folder, sorted for the hi-res folders (common/ for the faces the trilogy
shares, eob3/ for the rest).

Colours: a picture gets the full palette the game has up when it shows it - a base (Fixed;
Title for the title; Reward for the reward scenes) with the smaller palettes laid in where
aesop.screen.set_palette puts them (FIRST_COLOR[region]). Measured from the running game
(set_palette calls at the title and in the dungeon) and from the pictures' own colour
indices:
  - a level's region palette (16 colours: Forest, Mausoleum, Ruins, Marble) at 0xB0;
  - a monster's palette (32) at 0xC0 or 0xE0 - whichever band its pictures use;
  - a scene's palette (80: outtakes, letterboxes / views) at 0xB0 (to 0xFF).
A picture whose colours all lie below 0xB0 is exact in the Fixed palette whatever is
loaded. Anything else no rule places: the Fixed palette, marked "(guessed)".
"""
from __future__ import annotations

import re
import struct
from pathlib import Path

from aesop.bitmap import Shapes
from aesop.palette import Palette
from aesop.res import ResFile

BASE = "Fixed palette"
BAND = 0xB0                                    # colours from here on change with what's loaded
REGION_AT, MONSTER_AT, SCENE_AT = 0xB0, (0xC0, 0xE0), 0xB0
FACES_SHARED = 69                              # pool faces 0-68 (faces.py): common/
REGIONS = {                                    # a wall set's name -> its region palette
    "forest": "Forest palette", "graveyard": "Forest palette",
    "ruins": "Ruins palette", "mausoleum": "Mausoleum palette", "marble": "Marble palette",
}
GUESSED_REGIONS = {                            # (not measured: a level of theirs not reached)
    "temple": "Marble palette", "barren tree": "Ruins palette", "fruitful tree": "Ruins palette",
    "shadow of death": "Ruins palette", "sun mask": "Ruins palette", "wall of force": None,
}
MONSTER_STAND_INS = {                          # (no palette of their own in EYE.RES: guessed)
    "earth elemental": "Grave mist palette", "shadow wizard": "Shadow palette",
    "death knight": "Sword wraith palette",
}
UI = ("compass", "menu shapes", "character display", "auxiliary display", "camp display", "bubbles",
      "backdrop", "outtake frame")
ITEMS = ("icons", "airborne items")


def sanitise(name: str) -> str:
    """A hi-res key part: lower case, spaces to "_", other punctuation dropped."""
    s = name.strip().lower().replace("/", " ").replace(" ", "_")
    s = re.sub(r"[^a-z0-9_\-]", "", s)
    return re.sub(r"_+", "_", s).strip("_") or "unnamed"


def palettes(res: ResFile) -> dict[str, Palette]:
    """EYE.RES's palettes by name (the AESOP layout: count, colours at 26, 11 fade tables)."""
    code = set(res.code_objects())
    out = {}
    for n in res.numbers():
        name = res.name(n)
        if not name or name in code:
            continue
        try:
            d = res.entry(n).data
        except Exception:                      # noqa: BLE001 (an entry without data)
            continue
        if len(d) >= 26:
            cnt, off = struct.unpack_from("<HH", d, 0)
            if off == 26 and 0 < cnt <= 256 and len(d) >= 26 + 14 * cnt:
                try:
                    out[name] = Palette(d)
                except Exception:              # noqa: BLE001
                    pass
    return out


_PALS: dict = {}


def _pals(res):
    key = id(res)
    if key not in _PALS:
        _PALS[key] = palettes(res)
    return _PALS[key]


def compose(res: ResFile, base: str, bands, at=None) -> list[tuple[int, int, int]]:
    """256 colours: `base` with each band palette laid in at its place (`at`: one start per
    band, default 0xB0)."""
    pals = _pals(res)
    out = [pals[base].rgb(i) if i < pals[base].count else (0, 0, 0) for i in range(256)]
    for k, name in enumerate(bands):
        first = (at[k] if at else BAND)
        p = pals[name]
        for i in range(p.count):
            if first + i < 256:
                out[first + i] = p.rgb(i)
    return out


def _scene_palette(name: str, pals) -> str | None:
    stem = name.lower()
    for tail in (" outtake", " letterbox"):
        if stem.endswith(tail):
            stem = stem[: -len(tail)]
    wanted = [f"{stem} palette", f"{stem} pal", f"{stem} outtake palette", f"{stem} view palette"]
    if stem == "forest trail":
        wanted.append("forest view palette")
    low = {p.lower(): p for p in pals if pals[p].count == 80}   # (scenes: the 80-colour ones only)
    for w in wanted:
        if w in low:
            return low[w]
    for p in pals:                             # ("Half-elf cleric/mage pal": a cut name)
        if p.lower().startswith(stem) and p.lower() != stem and pals[p].count == 80:
            return p
    return None


def _monster_palette(name: str, pals) -> str | None:
    low = {p.lower(): p for p in pals}
    n = name.lower()
    if f"{n} palette" in low:
        return low[f"{n} palette"]
    for p in pals:                             # ("Wight/Flar palette")
        if pals[p].count == 32 and n in p.lower().replace(" palette", "").split("/"):
            return p
    return None


def classify(name: str, count: int, pals) -> tuple[str, str, list, str, bool]:
    """A shape table -> (folder under eob3/, stem, band palettes [(name, at)], base, rule-known)."""
    low = name.lower()
    if low.startswith("floor shape"):
        return "walls/floor_shapes", sanitise(name.split()[-1].zfill(2)), [], BASE, True
    if low.startswith("spell shape"):
        return "spells", sanitise(name), [], BASE, True
    if low in ITEMS:
        return "items", sanitise(name), [], BASE, True
    if low in UI:
        return "ui", sanitise(name), [], BASE, True
    if low == "reward":
        return "scenes", sanitise(name), [], "Reward palette", True
    if low == "reward letterbox":                  # (the Shadow's Bane sword: its view palette)
        return "scenes", sanitise(name), [("Shadow's Bane view palette", SCENE_AT)], BASE, True
    if low.endswith(" outtake") or low.endswith(" letterbox"):
        p = _scene_palette(name, pals)
        return "scenes", sanitise(name), ([(p, SCENE_AT)] if p else []), BASE, p is not None
    mp = _monster_palette(name, pals)
    stand_in = MONSTER_STAND_INS.get(low)
    if count == 6 and mp is None and stand_in in pals:
        return "monsters", sanitise(name), [(stand_in, None)], BASE, False
    if count == 6 and (mp or not any(low.startswith(k) for k in list(REGIONS) + list(GUESSED_REGIONS))):
        return "monsters", sanitise(name), ([(mp, None)] if mp else []), BASE, mp is not None
    for key, pal in REGIONS.items():
        if low.startswith(key):
            folder = "walls" if low.endswith(("walls", "maze")) else "decorations"
            return folder, sanitise(name), [(pal, REGION_AT)], BASE, True
    for key, pal in GUESSED_REGIONS.items():
        if low.startswith(key):
            folder = "walls" if low.endswith(("walls", "maze")) else "decorations"
            return folder, sanitise(name), ([(pal, REGION_AT)] if pal else []), BASE, False
    return "other", sanitise(name), [], BASE, False


def key_for(name: str, count: int, index: int, pals) -> str:
    """(E3-8c) A picture's name in the export, without ".png" (shape `index` of the shape
    table `name` holding `count`): what the enhanced view looks for, under the hi-res folder."""
    face = re.fullmatch(r"Portrait (\d+)", name or "")
    if face:
        fn = int(face.group(1))
        return "common/" + _face_shared_key(fn) if fn < FACES_SHARED else f"eob3/portraits/npcs/portrait_{fn:02d}"
    folder, stem, _bands, _base, _known = classify(name, count, pals)
    return f"eob3/{folder}/{stem}" if count == 1 else f"eob3/{folder}/{stem}/{index:02d}"


def _rgba_png(x, rel, w, h, px, mask, colours):
    x.png(rel, w, h, px, colours, alpha=mask)


def _face_shared_key(n: int) -> str:
    import faces
    return faces.hires_key(n) or f"portraits/characters/portrait{n:02d}"


def export_res(x, eye_res: Path) -> dict:
    """Every EYE.RES picture (and its palettes and fonts) through exporter `x`."""
    res = ResFile(Path(eye_res))
    pals = _pals(res)
    count, guessed, listing = 0, [], {}

    def note(folder: Path, entry):
        listing.setdefault(folder, []).append(entry)

    # palettes: a swatch each (16 x 16 cells of 8 px) and their colours
    pj = {}
    for name, p in pals.items():
        cols = [p.rgb(i) for i in range(p.count)]
        cells = bytearray()
        rows = (p.count + 15) // 16
        for y in range(rows * 8):
            for cx in range(16 * 8):
                cells.append(min(p.count - 1, (y // 8) * 16 + cx // 8))
        x.png(f"palettes/{sanitise(name)}.png", 128, rows * 8, bytes(cells), cols, transparent=False)
        pj[name] = {"file": f"{sanitise(name)}.png", "colours": [list(c) for c in cols]}
    x.json("palettes/palettes.json", pj)
    x.count -= len(pals)                       # (swatches aren't pictures to redraw)

    seen_paths: set = set()
    for n in res.numbers():
        name = res.name(n)
        try:
            d = res.entry(n).data
        except Exception:                      # noqa: BLE001
            continue
        if d[:2] == b"2." and "font" in (name or "").lower():
            _font_sheet(x, name, d)
            continue
        if d[:4] != b"1.10":
            continue
        shapes = Shapes(d)
        face = re.fullmatch(r"Portrait (\d+)", name or "")
        if face:
            fn = int(face.group(1))
            w, h = shapes.size(0)
            px, mask = shapes.decode_masked(0)
            colours = compose(res, BASE, [])
            if fn < FACES_SHARED:
                # 32x32, padded on the right as eob3_faces.to_indexed (the colour nearest black)
                black = min(range(256), key=lambda i: sum(colours[i]))
                full, fm = bytearray([black]) * (32 * 32), bytearray([1]) * (32 * 32)
                for y in range(min(h, 32)):
                    for xx in range(min(w, 32)):
                        full[y * 32 + xx] = px[y * w + xx]
                rel = key_for(name, shapes.count, 0, pals) + ".png"
                x.png(rel, 32, 32, bytes(full), colours, transparent=False)
                size = [32, 32]
            else:
                rel = key_for(name, shapes.count, 0, pals) + ".png"
                x.png(rel, w, h, px, colours, alpha=mask)
                size = [w, h]
            note(Path(rel).parent, {"file": Path(rel).name, "resource": name, "number": n, "shape": 0,
                                    "size": size, "offset": list(_offset(d, 0)), "palette": BASE})
            count += 1
            continue
        folder, stem, bands, base, known = classify(name or f"resource {n}", shapes.count, pals)
        idx_all = set()
        decoded = []
        for i in range(shapes.count):
            w, h = shapes.size(i)
            px, mask = shapes.decode_masked(i)
            decoded.append((w, h, px, mask))
            idx_all |= {p for p, k in zip(px, mask) if k}
        at = []
        for bname, where in bands:
            if where is None:                  # (a monster: the band its pictures use)
                where = MONSTER_AT[1] if any(p >= MONSTER_AT[1] for p in idx_all) else MONSTER_AT[0]
            at.append(where)
        colours = compose(res, base, [b for b, _ in bands], at)
        covered = set()
        for (bname, _), where in zip(bands, at):
            covered |= set(range(where, where + pals[bname].count))
        full_base = pals[base].count == 256 and base != BASE
        exact = all(p < BAND or p in covered or full_base for p in idx_all) and (known or not bands)
        label = " + ".join([base] + [b for b, _ in bands]) + ("" if exact else " (guessed)")
        for i, (w, h, px, mask) in enumerate(decoded):
            rel = key_for(name or f"resource {n}", shapes.count, i, pals) + ".png"
            k = 2
            while rel in seen_paths:           # (two names cleaned to one)
                rel = rel[:-4] + f"_{k}.png"
                k += 1
            seen_paths.add(rel)
            x.png(rel, w, h, px, colours, alpha=mask)
            note(Path(rel).parent, {"file": Path(rel).name, "resource": name, "number": n, "shape": i,
                                    "size": [w, h], "offset": list(_offset(d, i)), "palette": label})
            if not exact:
                guessed.append(rel)
            count += 1
    for folder, entries in listing.items():
        x.json((folder / "pictures.json").as_posix(), {"pictures": entries})
    return {"pictures": count, "guessed": guessed}


def _offset(data: bytes, i: int) -> tuple[int, int]:
    """A shape's hot spot (x, y) from its header (the 24 bytes after its offset: height-1,
    width-1, then the x and y offsets as signed words), or (0, 0)."""
    try:
        off = struct.unpack_from("<I", data, 8 + 8 * i)[0]
        return struct.unpack_from("<hh", data, off + 4)
    except struct.error:
        return 0, 0


def _font_sheet(x, name: str, data: bytes) -> None:
    """A font as one sheet (16 characters a row, 32-255), for reference: ink white, the
    shades grey, nothing transparent."""
    from aesop.font import Font
    try:
        f = Font(data)
    except Exception:                          # noqa: BLE001
        return
    cw = max((f.width(c) for c in range(256)), default=1) or 1
    ch = f.height
    w, h = 16 * cw, 14 * ch
    px, mask = bytearray(w * h), bytearray(w * h)
    for c in range(32, 256):
        g = f.glyph(c)
        if not g:
            continue
        gw, gh, gp = g
        ox, oy = ((c - 32) % 16) * cw, ((c - 32) // 16) * ch
        for y in range(gh):
            for xx in range(min(gw, cw)):
                v = gp[y * gw + xx]
                if v:
                    px[(oy + y) * w + ox + xx] = min(v, 15)
                    mask[(oy + y) * w + ox + xx] = 1
    grey = [(255 - 16 * i, 255 - 16 * i, 255 - 16 * i) for i in range(16)]
    x.png(f"eob3/fonts/{sanitise(name)}.png", w, h, bytes(px), grey, alpha=bytes(mask))
    x.count -= 1                               # (a reference sheet, not a picture to redraw)


FILMS = ("INTRO", "LICH", "DARK", "FINALE")
FILM_LIMIT_MS = 20 * 60 * 1000                 # (a film runs to its end well within this)
SETTLE_MS = 5000                               # a picture's colours: its brightest in this long


def export_films(x, folder: Path) -> dict:
    """Every picture of the four films (their BMP / BMA chunks) as PNG in the film's colours:
    each in the palette its own colours are brightest in within SETTLE_MS of its first draw
    (films fade in); a picture the film never draws gets the film's last palette, marked
    "(guessed)". eob3/films/<film>/<tag><number>_<n>.png and film.json."""
    from aesop import cine
    from aesop.gff import decode_bmp
    count, guessed = 0, []
    for film in FILMS:
        gff = cine.open_film(folder, film + ".GFF")
        if gff is None:
            continue
        pics = []                              # (rel, tag, number, index, picture)
        for tag in ("BMP", "BMA"):
            for num in gff.numbers(tag):
                for k, pic in enumerate(decode_bmp(gff.chunk(tag, num))):
                    pics.append((f"{tag.lower()}{num:03d}_{k:02d}.png", tag, num, k, pic))
        best = _film_colours(gff)
        out = []
        for rel, tag, num, k, pic in pics:
            key = (pic.width, pic.height, bytes(pic.pixels))
            found = best.get(key)
            palette = found[1] if found else best.get("last", [(0, 0, 0)] * 256)
            path = f"eob3/films/{film.lower()}/{rel}"
            x.png(path, pic.width, pic.height, pic.pixels, palette, alpha=pic.mask)
            entry = {"file": rel, "chunk": f"{tag} {num}", "picture": k, "size": [pic.width, pic.height],
                     "palette": "the film's, when it shows" + ("" if found else " (guessed: never drawn)")}
            if found and found[2] is not None:
                entry["drawn_at"] = list(found[2])
            out.append(entry)
            if not found:
                guessed.append(path)
            count += 1
        # an animation's frames after its first are the pixels that change: each also built up
        # in full (each frame over the ones before), in composed/ - a base to redraw from
        for num in gff.numbers("BMA"):
            frames = [p for p in pics if p[1] == "BMA" and p[2] == num]
            if not frames or frames[0][4].width * frames[0][4].height == 0:
                continue
            w, h = frames[0][4].width, frames[0][4].height
            acc, accm = bytearray(w * h), bytearray(w * h)
            for rel, tag, n2, k, pic in frames:
                if (pic.width, pic.height) == (w, h):
                    for i, m in enumerate(pic.mask):
                        if m:
                            acc[i], accm[i] = pic.pixels[i], 1
                found = best.get((pic.width, pic.height, bytes(pic.pixels)))
                palette = found[1] if found else best.get("last", [(0, 0, 0)] * 256)
                x.png(f"eob3/films/{film.lower()}/composed/{rel}", w, h, bytes(acc), palette, alpha=bytes(accm))
            out.append({"composed": f"composed/bma{num:03d}_NN.png", "chunk": f"BMA {num}",
                        "note": "each frame drawn over the ones before (reference; the film draws the changes)"})
        x.json(f"eob3/films/{film.lower()}/film.json", {"pictures": out})
    return {"pictures": count, "guessed": guessed}


def _film_colours(gff) -> dict:
    """Run the film (silent, no host) and keep, for each picture it draws (by its pixels),
    (brightness, palette, where drawn) at its brightest within SETTLE_MS of the first draw."""
    from aesop import cine
    film = cine.Film(gff)
    best: dict = {}
    first_at: dict = {}
    live: list = []
    orig_draw, orig_show = film._draw, film._show

    def draw(pic, x=0, y=0, page=None, clip=None):
        key = (pic.width, pic.height, bytes(pic.pixels))
        if key not in first_at:
            first_at[key] = (film.now, (x, y), pic)
            live.append(key)
        return orig_draw(pic, x, y, page, clip)

    orig_set = film._set_palette

    def set_palette(pal6):                     # (a fade changes colours without a new show)
        orig_set(pal6)
        sample()

    def show():
        orig_show()
        sample()

    def sample():
        pal = list(film.palette)
        for key in list(live):
            t0, at, pic = first_at[key]
            if film.now - t0 > SETTLE_MS:
                live.remove(key)
                continue
            used = {p for p, m in zip(pic.pixels, pic.mask) if m}
            light = sum(sum(pal[i]) for i in used)
            if key not in best or light > best[key][0]:
                best[key] = (light, pal, at)
        best["last"] = pal

    film._draw, film._show, film._set_palette = draw, show, set_palette
    while not film.finished and film.now < FILM_LIMIT_MS:
        try:
            film.advance(250)
        except Exception as exc:               # noqa: BLE001 (keep what was seen)
            print(f"[export] {getattr(gff, 'path', 'film')}: {exc}")
            break
    for key, (t0, at, pic) in first_at.items():     # (drawn but never shown: its draw's palette)
        best.setdefault(key, (0, list(film.palette), at))
    return best
