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
export_assets.py - The original game's graphics as separate PNG files, as
a base for redrawing them.

    python export_assets.py --data-dir path/to/EYE --out eob_assets [--zip]
    python export_assets.py --game eob2 --data-dir path/to/DARKMOON --out eob2_assets [--eob1-data path/to/EYE]

(trilogy build, E13) EOB2's export is sorted for the hires folder: pictures the same as
EOB1's (same name, same picture) in common/, the rest in eob2/.

Everything is cut out exactly as the game uses it, with the palette it's
shown in. Sprites (anything drawn over something else) are RGBA with colour
0 transparent; whole screens and sheets are opaque. Each folder has a JSON
file saying where its pieces go, so redrawn art can be put back in the
same places. See the README written alongside.

No extra packages needed (it writes PNGs itself).
"""

from __future__ import annotations

import argparse
import json
import struct
import zipfile
import zlib
from pathlib import Path

from games import T
from assets import (cut_shape, load_level_info, load_level_graphics, parse_decoration_dat,
                    read_game_file)
from formats import decode_image, load_palette

# --- PNG -----------------------------------------------------------------------------------------

def _chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def write_png(path: Path, w: int, h: int, pixels, palette, transparent: bool = True,
              alpha=None) -> None:
    """Indexed pixels -> an RGBA PNG (colour 0 clear if `transparent`, or
    clear wherever `alpha` says 0)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = bytearray()
    for y in range(h):
        rows.append(0)
        for x in range(w):
            i = y * w + x
            c = pixels[i]
            r, g, b = palette[c] if c < len(palette) else (0, 0, 0)
            a = 255
            if alpha is not None:
                a = 255 if alpha[i] else 0
            elif transparent and c == 0:
                a = 0
            rows += bytes((r, g, b, a))
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) +
                     _chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + _chunk(b"IEND", b""))


def write_shape(path, shape, palette):
    write_png(path, shape.width, shape.height, shape.pixels, palette)


def write_screen(path, pixels, palette, w=320, h=200):
    write_png(path, w, h, pixels, palette, transparent=False)


# --- Helpers -------------------------------------------------------------------------------------

class Exporter:
    def __init__(self, data_dir, out: Path):
        self.d = data_dir
        self.out = out
        self.count = 0

    def need(self, name):
        data = read_game_file(self.d, name)
        if data is None:
            raise FileNotFoundError(name)
        return bytes(data)

    def pal(self, name):
        return load_palette(self.need(name))

    def page(self, name):
        return decode_image(self.need(name))

    def png(self, rel, *args, **kwargs):
        write_png(self.out / rel, *args, **kwargs)
        self.count += 1

    def shape(self, rel, shape, palette):
        write_shape(self.out / rel, shape, palette)
        self.count += 1

    def screen(self, rel, pixels, palette):
        write_screen(self.out / rel, pixels, palette)
        self.count += 1

    def json(self, rel, data):
        p = self.out / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, indent=1))


# --- Palettes ------------------------------------------------------------------------------------

PALETTES = ("BRICK.PAL", "BLUE.PAL", "DROW.PAL", "GREEN.PAL", "XANATHA.PAL", "EOBPAL.COL",
            "PALETTE.COL", "TITLE-V.COL", "TOWRMAGE.COL", "WTRDP2.COL", "ORB.COL", "ZOOMTUNL.COL",
            "WESTWOOD.COL")


def export_palettes(x: Exporter, folder="palettes"):
    for name in PALETTES:
        if read_game_file(x.d, name) is None:
            continue
        pal = x.pal(name)
        stem = name.replace(".", "_")
        x.png(f"{folder}/{stem}.png", 16 * 16, 16 * 16,
              [((yy // 16) * 16 + xx // 16) for yy in range(256) for xx in range(256)], pal, transparent=False)
        gpl = [f"GIMP Palette\nName: {name}\nColumns: 16\n#"]
        gpl += [f"{r:3d} {g:3d} {b:3d}\tindex {i}" for i, (r, g, b) in enumerate(pal)]
        (x.out / folder / f"{stem}.gpl").write_text("\n".join(gpl) + "\n")
        x.json(f"{folder}/{stem}.json", [list(c) for c in pal])


# --- Walls ---------------------------------------------------------------------------------------

GRID_W, GRID_H, BACKDROP, WALL_SET_SIZE = 22, 15, 330, 431
FLIP, OVERLAY, TILE_MASK = 0x4000, 0x8000, 0x3FFF

# The pieces of a wall set: name -> (offset into the set, width, height in 8x8 tiles).
WALL_PIECES = {
    "d3_side_outer": (102, 3, 5), "d3_side_inner": (97, 1, 5), "d3_front": (129, 6, 5),
    "d2_side_outer": (117, 2, 6), "d2_side_inner": (81, 2, 8), "d2_front": (159, 10, 8),
    "d1_side": (45, 3, 12), "d1_front": (239, 16, 12), "d0_side": (0, 3, 15),
}

# Where scene.py puts each piece in the 22x15-tile view (slots as in scene.py's
# docstring; mirrored pieces are the right-hand sides).
WALL_PLACES = [
    ("d3_side_outer", 0, -2, 3, False), ("d3_side_outer", 6, 21, 3, True),
    ("d3_side_outer", 1, 2, 3, False), ("d3_side_outer", 5, 17, 3, True),
    ("d3_side_inner", 2, 8, 3, False), ("d3_side_inner", 4, 13, 3, True),
    ("d3_front", 1, -4, 3, False), ("d3_front", 5, 20, 3, False), ("d3_front", 2, 2, 3, False),
    ("d3_front", 4, 14, 3, False), ("d3_front", 3, 8, 3, False),
    ("d2_side_outer", 7, 0, 3, False), ("d2_side_outer", 11, 20, 3, True),
    ("d2_side_inner", 8, 6, 2, False), ("d2_side_inner", 10, 14, 2, True),
    ("d2_front", 8, -4, 2, False), ("d2_front", 10, 16, 2, False), ("d2_front", 9, 6, 2, False),
    ("d1_side", 12, 3, 1, False), ("d1_side", 14, 16, 1, True),
    ("d1_front", 12, -13, 1, False), ("d1_front", 14, 19, 1, False), ("d1_front", 13, 3, 1, False),
    ("d0_side", 15, 0, 0, False), ("d0_side", 17, 19, 0, True),
]


def _tiles_image(gfx, entries, w, h, colour_offset, wall_layer=True):
    """A rectangle of .VMP entries as (pixels, alpha)."""
    pix = bytearray(w * 8 * h * 8)
    alpha = bytearray(w * 8 * h * 8)
    for ty in range(h):
        for tx in range(w):
            e = entries[ty * w + tx]
            if not e:
                continue
            overlay = bool(e & OVERLAY) and wall_layer
            tile = e & TILE_MASK
            mirrored = bool(e & FLIP)
            src = tile * 32
            for row in range(8):
                line = gfx.tiles[src + row * 4:src + row * 4 + 4]
                px = []
                for b in line:
                    px.append(gfx.colours[(b >> 4) + colour_offset])
                    px.append(gfx.colours[(b & 0x0F) + colour_offset])
                if mirrored:
                    px.reverse()
                for col, c in enumerate(px):
                    i = (ty * 8 + row) * w * 8 + tx * 8 + col
                    if overlay and not c:
                        continue
                    pix[i] = c
                    alpha[i] = 1
    return pix, alpha


def _export_wall_pieces(x: Exporter, gfx, pal):
    """A look's floor and ceiling, its tiles, and each wall set's pieces (walls/<look>/)."""
    name = gfx.name
    folder = f"walls/{name}"
    # the floor and ceiling behind everything
    pix, alpha = _tiles_image(gfx, gfx.vmp[:BACKDROP], GRID_W, GRID_H, 0, wall_layer=False)
    x.png(f"{folder}/backdrop.png", 176, 120, pix, pal, transparent=False)
    # every 8x8 tile, as the wall layer (colours 16-31) and the backdrop (0-15)
    n_tiles = len(gfx.tiles) // 32
    cols = 32
    rows = (n_tiles + cols - 1) // cols
    for label, offs in (("tiles_wall_colours", 16), ("tiles_backdrop_colours", 0)):
        pix = bytearray(cols * 8 * rows * 8)
        for t in range(n_tiles):
            tx, ty = (t % cols) * 8, (t // cols) * 8
            for row in range(8):
                o = (ty + row) * cols * 8 + tx
                for k, b in enumerate(gfx.tiles[t * 32 + row * 4:t * 32 + row * 4 + 4]):
                    pix[o + k * 2] = gfx.colours[(b >> 4) + offs]
                    pix[o + k * 2 + 1] = gfx.colours[(b & 0x0F) + offs]
        x.png(f"{folder}/{label}.png", cols * 8, rows * 8, pix, pal, transparent=False)
    # the pieces of each wall set
    n_sets = (len(gfx.vmp) - BACKDROP) // WALL_SET_SIZE
    for k in range(1, n_sets + 1):
        base = (k - 1) * WALL_SET_SIZE + BACKDROP
        for piece, (offset, w, h) in WALL_PIECES.items():
            entries = gfx.vmp[base + offset:base + offset + w * h]
            if not any(entries):
                continue
            pix, alpha = _tiles_image(gfx, entries, w, h, 16)
            x.png(f"{folder}/set{k:02d}_{piece}.png", w * 8, h * 8, pix, pal, alpha=alpha)


def export_walls(x: Exporter):
    sets = {}
    for lv in range(1, 13):
        info = load_level_info(x.d, lv)
        if info is not None:
            sets.setdefault(info.gfx_name, []).append(lv)
    manifest = {"pieces": {k: {"offset": v[0], "tiles_w": v[1], "tiles_h": v[2]} for k, v in WALL_PIECES.items()},
                "places": [{"piece": p, "slot": s, "tile_x": tx, "tile_y": ty, "mirrored": m}
                           for p, s, tx, ty, m in WALL_PLACES],
                "view": {"width": 176, "height": 120, "tile": 8},
                "levels": {}}
    for name, levels in sets.items():
        gfx = load_level_graphics(x.d, name)
        pal = gfx.palette
        _export_wall_pieces(x, gfx, pal)
        for lv in levels:
            info = load_level_info(x.d, lv)
            from assets import load_level
            level = load_level(x.d, lv)
            manifest["levels"][str(lv)] = {
                "graphics": name,
                "wall_sets": {str(w): level.vmp_map[w] for w in range(256) if level.vmp_map[w]},
                "wall_flags": {str(w): level.wall_flags[w] for w in range(256) if level.vmp_map[w]},
            }
        export_doors_and_decorations(x, name, levels, pal)
    x.json("walls/walls.json", manifest)


def export_doors_and_decorations(x: Exporter, gfx_name, levels, pal):
    folder = f"walls/{gfx_name}"
    door_page = x.page("DOOR.CPS")
    deco_page = x.page("DECORATE.CPS")
    done_doors, done_decos = set(), set()
    meta = {"doors": [], "decorations": {}}
    for lv in levels:
        info = load_level_info(x.d, lv)
        for door_type, first_slot in info.door_sets:
            if door_type == 0xFF or door_type in done_doors:
                continue
            done_doors.add(door_type)
            for size in range(3):
                k = (door_type * 3 + size) * 4
                d = T.DOOR_SHAPE_DEFS[k:k + 4]
                s = T.DOOR_SWITCH_SHAPE_DEFS[k:k + 4]
                x.shape(f"{folder}/doors/door{door_type}_size{size}.png", cut_shape(door_page, *d), pal)
                x.shape(f"{folder}/doors/door{door_type}_button_size{size}.png", cut_shape(door_page, *s), pal)
                c = door_type * 6 + size * 2
                meta["doors"].append({"type": door_type, "size": size, "door_rect": list(d), "button_rect": list(s),
                                      "button_x": T.DOOR_SWITCH_COORDS[c], "button_y": T.DOOR_SWITCH_COORDS[c + 1]})
        for entry in info.entries:
            if not isinstance(entry, tuple):
                continue
            cps, dat = entry
            if cps in done_decos:
                continue
            done_decos.add(cps)
            page = x.page(f"{cps}.CPS")
            defs, rects = parse_decoration_dat(x.need(dat))
            x.screen(f"{folder}/decorations/{cps}_sheet.png", page, pal)
            for sid, rect in enumerate(rects):
                if rect[2] and rect[3]:
                    x.shape(f"{folder}/decorations/{cps}/sprite{sid:03d}.png", cut_shape(page, *rect), pal)
            meta["decorations"][cps] = {
                "sprite_rects": [list(r) for r in rects],
                "decorations": [{"sprites": list(dd.shapes), "next": dd.next, "flags": dd.flags,
                                 "x": list(dd.xs), "y": list(dd.ys)} for dd in defs]}
    for i in range(6):
        x.shape(f"{folder}/teleporter/sparkle{i}.png",
                cut_shape(deco_page, *T.TELEPORTER_SHAPE_DEFS[i * 4:i * 4 + 4]), pal)
    x.json(f"{folder}/doors_decorations.json", meta)


# --- Monsters ------------------------------------------------------------------------------------

def export_monsters(x: Exporter):
    seen = {}
    for lv in range(1, 13):
        info = load_level_info(x.d, lv)
        if info is None:
            continue
        for entry in info.monster_sets:
            if entry is None:
                continue
            layout, name = entry
            if name in seen:
                seen[name]["levels"].append(lv)
                continue
            data = read_game_file(x.d, f"{name}.CPS") or read_game_file(x.d, f"{name}1.CPS")
            if data is None:
                continue
            page = decode_image(bytes(data))
            pal = x.pal(f"{info.gfx_name}.PAL")
            x.screen(f"monsters/{name}/sheet.png", page, pal)
            rects = []
            for k in range(6):
                r = T.MONSTER_SHAPE_DEFS[(layout * 18 + k) * 4:(layout * 18 + k) * 4 + 4]
                rects.append(list(r))
                x.shape(f"monsters/{name}/frame{k + 1}.png", cut_shape(page, *r), pal)
            seen[name] = {"layout": layout, "frame_rects": rects, "palette": f"{info.gfx_name}.PAL", "levels": [lv]}
    x.json("monsters/monsters.json", seen)


# --- Items ---------------------------------------------------------------------------------------

def export_items(x: Exporter):
    from assets import load_item_graphics
    pal = _ITEMS_PALETTE or x.pal("BRICK.PAL")
    ig = load_item_graphics(x.d)
    for i, s in enumerate(ig.icons):
        x.shape(f"items/icons/icon{i:03d}.png", s, pal)
    for i, s in enumerate(ig.blue):
        x.shape(f"items/icons_detect_magic/icon{i:03d}.png", s, pal)
    for label, sets in (("floor_large", ig.large), ("floor_small", ig.small), ("thrown", ig.thrown)):
        for size, shapes in enumerate(sets):
            for i, s in enumerate(shapes):
                if s is not None and any(s.pixels):     # (named as the game looks it up: EOB2's
                    key = getattr(s, "key", None) or f"items/{label}/size{size}/sprite{i:02d}"
                    x.shape(f"{key}.png", s, pal)           # thrown sprites take EOB1's numbers)
    for name in ("ITEMICN.CPS", "ITEML1.CPS", "ITEMS1.CPS", "THROWN.CPS"):
        x.screen(f"items/sheets/{name.replace('.', '_')}.png", x.page(name), pal)


# --- The UI ---------------------------------------------------------------------------------------

def export_ui(x: Exporter):
    import hud as H
    pal = _UI_PALETTE or x.pal("BRICK.PAL")
    hud = H.load_hud_graphics(x.d)
    for name in ("PLAYFLD.CPS", "INVENT.CPS", "DECORATE.CPS"):
        x.screen(f"ui/sheets/{name.replace('.', '_')}.png", x.page(name), pal)
    # The main menu and character creation (their own palette).
    eob = x.pal(T.CHARGEN_PALETTE)                     # (E13: EOB1's EOBPAL.COL, EOB2's PALETTE.COL)
    for name in ("CHARGEN.CPS", "CHARGENB.CPS") + (() if T.MAIN_MENU_PICTURE else ("INTRO.CPS",)):
        x.screen(f"ui/sheets/{name.replace('.', '_')}.png", x.page(name), eob)
    import menus
    back, menu_pal = menus.main_menu_background(x.d)
    x.screen("ui/menus/main_menu_background.png", bytes(back), menu_pal if T.MAIN_MENU_PICTURE else eob)
    x.png("ui/hud/box_top.png", 64, 24, hud.box_top, pal, transparent=False)
    x.png("ui/hud/box_bottom.png", 64, 26, hud.box_bottom, pal, transparent=False)
    # (for the enhanced graphics) the whole box, the boxes drawn on it, and
    # the parts of the play screen that can be redrawn on their own
    x.png("ui/hud/box.png", 64, 50, hud.box_top + hud.box_bottom, pal, transparent=False)
    for nm, (w, h, light, dark, fill) in {"hand_slot": (31, 16, H.FRAME_LIGHT, H.FRAME_DARK, H.FILL),
                                          "hp_frame": (41, 5, H.FRAME_DARK, H.FRAME_LIGHT, None)}.items():
        pix, mask = H._box_pixels(w, h, light, dark, fill)
        x.png(f"ui/hud/{nm}.png", w, h, pix, pal, alpha=mask)
    x.png("ui/hud/name_back.png", 60, 6, bytes([H.FILL]) * 360, pal, transparent=False)
    for nm, (rw, rh), colour in (("row_select", H.ROW_SELECT[2:], H.ROW_SELECT_COLOUR),   # the controller's
                                 ("slot_select", (18, 18), H.SLOT_SELECT_COLOUR)):      # frames
        x.png(f"ui/hud/{nm}.png", rw, rh, bytes([colour]) * (rw * rh), pal,
              alpha=bytes(1 if xx in (0, rw - 1) or yy in (0, rh - 1) else 0 for yy in range(rh) for xx in range(rw)))
    from hires import PLAYFIELD_PARTS, VIEW_FRAME
    playfld = x.page("PLAYFLD.CPS")
    x.screen("ui/playfield/background.png", playfld, pal)
    for key, places in PLAYFIELD_PARTS.items():
        px, py, pw, ph = places[0]
        x.png(f"{key}.png", pw, ph, b"".join(playfld[(py + r) * 320 + px:(py + r) * 320 + px + pw]
                                              for r in range(ph)), pal, transparent=False)
    x.png(f"{VIEW_FRAME}.png", 176, 120, bytes(176 * 120), pal)        # (an empty frame to draw on)
    for nm in ("dead_face", "disabled_face", "slot_grid", "red_splat", "green_splat"):
        x.shape(f"ui/hud/{nm}.png", getattr(hud, nm), pal)
    for i, s in enumerate(hud.compass):
        x.shape(f"ui/compass/piece{i // 4}_facing{'NESW'[i % 4]}.png", s, pal)
    for fname, font in (("FONT6", hud.font6), ("FONT8", hud.font8)):
        cols, n = 16, len(font.offsets)
        rows = (n + cols - 1) // cols
        cw, ch = font.width + 2, font.height + 2
        buf = bytearray(cols * cw * rows * ch)
        for c in range(n):
            gx, gy = (c % cols) * cw + 1, (c // cols) * ch + 1
            tmp = bytearray(320 * 16)
            font.draw(tmp, chr(c), 0, 0, 15)
            for yy in range(font.height):
                for xx in range(font.width):
                    if tmp[yy * 320 + xx]:
                        buf[(gy + yy) * cols * cw + gx + xx] = 15
        x.png(f"ui/fonts/{fname}_glyphs_16_per_row.png", cols * cw, rows * ch, buf, pal)
    x.json("ui/fonts/fonts.json", {"FONT6": {"cell": [hud.font6.width, hud.font6.height]},
                                   "FONT8": {"cell": [hud.font8.width, hud.font8.height]},
                                   "layout": "16 glyphs per row, character codes 0 upward, 1px gap around each"})


# --- Portraits ------------------------------------------------------------------------------------

def export_portraits(x: Exporter):
    import hud as H
    import npc
    pal = x.pal("BRICK.PAL")
    hud = H.load_hud_graphics(x.d)
    for p, s in enumerate(hud.portraits):
        if any(s.pixels):
            x.shape(f"portraits/characters/portrait{p:02d}.png", s, pal)
    for i, s in enumerate(hud.npc_portraits):
        if any(s.pixels):
            x.shape(f"portraits/npcs/npc_portrait{i + 1}_{(npc.NPC_NAMES + ('',))[i] or 'extra'}.png", s, pal)
    out = x.page("OUTTAKE.CPS")
    x.screen("portraits/sheets/CHARGENA_CPS.png", x.page("CHARGENA.CPS"), pal)
    x.screen("portraits/sheets/OUTTAKE_CPS.png", out, pal)
    for i in range(len(npc.NPC_SHP_DATA) // 4):
        x8, y, w8, h = npc.NPC_SHP_DATA[i * 4:i * 4 + 4]
        x.shape(f"portraits/npc_scenes/figure{i:02d}.png", cut_shape(out, x8, y, w8, h), pal)
    x.json("portraits/portraits.json", {
        "characters": "CHARGENA.CPS: portrait p at x=(p%10)*32, y=(p//10)*32, 32x32",
        "npcs": "OUTTAKE.CPS: NPC portrait n (portrait number -n) at x=(n-1)*32, y=160, 32x32",
        "npc_scene_rects": [list(npc.NPC_SHP_DATA[i * 4:i * 4 + 4]) for i in range(len(npc.NPC_SHP_DATA) // 4)]})


# --- Whole screens -------------------------------------------------------------------------------

# Which palette each full-screen picture is shown with.
SCREEN_PALETTES = {
    "AND.CMP": "WESTWOOD.COL", "SSI.CMP": "WESTWOOD.COL", "PRESENT.CMP": "WESTWOOD.COL",
    "DAND.CMP": "WESTWOOD.COL", "WESTWOOD.CMP": "WESTWOOD.COL",
    "TITLE-V.CMP": "TITLE-V.COL", "EOBTITLE.CMP": "TITLE-V.COL", "TEXT.CMP": "EOBPAL.COL",
    "TOWRMAGE.CMP": "TOWRMAGE.COL", "ORB.CMP": "ORB.COL", "WTRDP1.CMP": "WTRDP2.COL",
    "WTRDP2.CMP": "WTRDP2.COL", "WTRDP3.CMP": "WTRDP2.COL", "KING.CMP": "TOWRMAGE.COL",
    "ADVENTUR.CMP": "TOWRMAGE.COL", "HANDS.CMP": "TOWRMAGE.COL", "TUNNEL.CMP": "ORB.COL",
    "AVALANCH.CMP": "ZOOMTUNL.COL", "ZOOMTUNL.CMP": "ZOOMTUNL.COL", "INTRO.CPS": "EOBPAL.COL",
    "XDEATH1.CPS": "XANATHA.PAL", "XDEATH2.CPS": "XANATHA.PAL", "XDEATH3.CPS": "XANATHA.PAL",
    "PORTALA.CPS": "BLUE.PAL", "PORTALB.CPS": "BLUE.PAL",
}


def export_screens(x: Exporter):
    from assets import _library
    lib = _library(str(Path(x.d).resolve()))
    names = sorted({n for a in lib.archives for n in a.names() if n.endswith((".CPS", ".CMP"))})
    for name in names:
        try:
            pix = x.page(name)
        except Exception:
            continue
        pal_name = SCREEN_PALETTES.get(name, "BRICK.PAL")
        try:
            pal = x.pal(pal_name)
        except FileNotFoundError:
            pal = x.pal("BRICK.PAL")
        x.screen(f"screens/{name.replace('.', '_')}.png", pix, pal)
    x.json("screens/palettes_used.json", {n: SCREEN_PALETTES.get(n, "BRICK.PAL") for n in names})


def export_council(x: Exporter):
    """(our addition: the trilogy build) The Amiga version's ending (the
    council) - from the game folder's amiga folder, if it's there - in its own
    32-colour palette (COUNCILA's), named as the game looks for them."""
    import sequences
    from assets import read_amiga_file
    from formats import decode_amiga_cps
    if not sequences.council_available(x.d):
        return
    pictures = {n: decode_amiga_cps(read_amiga_file(x.d, n)) for n in sequences.COUNCIL_FILES}
    palette = pictures["COUNCILA.CPS"][1][0]
    palette = [(0, 0, 0)] + list(palette[1:]) + [(0, 0, 0)] * (256 - len(palette))
    for name, (pixels, _pals) in pictures.items():
        x.screen(f"screens/{name.replace('.', '_')}.png", pixels, palette)


# --- (trilogy build, E13) EOB2: what the game loads, under the names it asks for -----------------
# EOB2's levels, doors, monsters and screens aren't EOB1's (16 levels and sub-levels, doors per
# wall in the .INF, monster pictures per level, the intro's and finale's palettes), so its export
# runs the game's own loaders and writes every picture under the name it carries (drawlist.tag).

def _sub_label(lv: int, sub: int) -> str:
    return f"{lv}{'abcdefgh'[sub - 1]}" if sub else str(lv)


def _ui_palette(x: Exporter):
    """The palette the play screen is shown with on the game's first level."""
    import games
    from assets import load_level_infos
    lv, sub = games.current().start[:2]
    info = load_level_infos(x.d, lv)[sub]
    return x.pal(f"{getattr(info, 'palette_file', '') or info.gfx_name}.PAL")


def _keyed(x: Exporter, shape, pal, done: set) -> None:
    key = getattr(shape, "key", None)
    if shape is None or not key or key in done or not any(shape.pixels):
        return
    done.add(key)
    x.shape(f"{key}.png", shape, pal)


def export_palettes_v2(x: Exporter, folder="palettes"):
    import os
    names = sorted(n for n in os.listdir(x.d) if n.upper().endswith((".PAL", ".COL")))
    global PALETTES
    saved, PALETTES = PALETTES, tuple(n.upper() for n in names)
    try:
        export_palettes(x, folder)
    finally:
        PALETTES = saved


def export_levels_v2(x: Exporter):
    """Walls and floors per look, doors, decorations, the teleporter, monsters - level by
    level and sub-level, as the game loads them."""
    import games
    from assets import load_level_infos, load_level_graphics, load_level
    from monsters import load_monster_graphics
    done, looks = set(), {}
    manifest = {"pieces": {k: {"offset": v[0], "tiles_w": v[1], "tiles_h": v[2]} for k, v in WALL_PIECES.items()},
                "places": [{"piece": p, "slot": s, "tile_x": tx, "tile_y": ty, "mirrored": m}
                           for p, s, tx, ty, m in WALL_PLACES],
                "view": {"width": 176, "height": 120, "tile": 8}, "levels": {}}
    meta = {"doors": {}, "decorations": {}}
    monsters_meta = {}
    for lv in range(1, games.current().num_levels + 1):
        infos = load_level_infos(x.d, lv)
        for sub, info in enumerate(infos):
            label = _sub_label(lv, sub)
            gfx = load_level_graphics(x.d, info, infos[:sub])
            pal = gfx.palette
            if gfx.name not in looks:
                looks[gfx.name] = label
                _export_wall_pieces(x, gfx, pal)
            level = load_level(x.d, lv, sub)
            manifest["levels"][label] = {
                "graphics": gfx.name, "palette": f"{getattr(info, 'palette_file', '') or info.gfx_name}.PAL",
                "wall_sets": {str(w): level.vmp_map[w] for w in range(256) if level.vmp_map[w]},
                "wall_flags": {str(w): level.wall_flags[w] for w in range(256) if level.vmp_map[w]}}
            for shape in list(gfx.door_shapes.values() if isinstance(gfx.door_shapes, dict) else gfx.door_shapes) + \
                    [sw[0] for sw in (gfx.door_switches.values() if isinstance(gfx.door_switches, dict)
                                      else gfx.door_switches) if sw] + \
                    list(gfx.deco_shapes.values()) + list(gfx.teleporter or []) + \
                    [gfx.lightning] + list(gfx.wall_of_force or []):
                _keyed(x, shape, pal, done)
            for door in getattr(info, "doors", ()):
                meta["doors"].setdefault(f"{gfx.name}/{door.file}", {"rects": [list(r) for r in door.shapes],
                                                                      "switches": [list(sw) for sw in door.switches]})
            for entry in info.entries:
                if isinstance(entry, tuple) and entry[0] not in meta["decorations"]:
                    cps, dat = entry
                    defs, rects = parse_decoration_dat(x.need(dat))
                    meta["decorations"][cps] = {
                        "sprite_rects": [list(r) for r in rects],
                        "decorations": [{"sprites": list(dd.shapes), "next": dd.next, "flags": dd.flags,
                                         "x": list(dd.xs), "y": list(dd.ys)} for dd in defs]}
            mg = load_monster_graphics(x.d, info)
            for shape in mg.shapes:
                _keyed(x, shape, pal, done)
            for d in mg.decorations:
                if d:
                    _keyed(x, d[0], pal, done)
            for entry in info.monster_sets:
                if entry is not None:
                    m = monsters_meta.setdefault(entry[1], {"layout": entry[0], "levels": []})
                    if label not in m["levels"]:
                        m["levels"].append(label)
    x.json("walls/walls.json", manifest)
    x.json("walls/doors_decorations.json", meta)
    x.json("monsters/monsters.json", monsters_meta)


def export_items_v2(x: Exporter):
    global _ITEMS_PALETTE
    _ITEMS_PALETTE = _ui_palette(x)
    try:
        export_items(x)
    finally:
        _ITEMS_PALETTE = None


def export_ui_v2(x: Exporter):
    global _UI_PALETTE
    _UI_PALETTE = _ui_palette(x)
    try:
        export_ui(x)
    finally:
        _UI_PALETTE = None


def export_portraits_v2(x: Exporter):
    import hud as H
    pal = _ui_palette(x)
    hud = H.load_hud_graphics(x.d)
    done = set()
    for s in list(hud.portraits) + list(hud.npc_portraits):
        _keyed(x, s, pal, done)
    x.screen("portraits/sheets/CHARGENA_CPS.png", x.page("CHARGENA.CPS"), pal)
    x.screen("portraits/sheets/OUTTAKE_CPS.png", x.page("OUTTAKE.CPS"), pal)


def _sequence_palettes(x: Exporter) -> dict:
    """Each picture the intro and the finale show, with the palette it's first shown in
    (the intro and finale run here, unseen)."""
    import games
    import audio
    import sequences
    import sequences_eob2 as S2
    found: dict = {}
    saved = {n: getattr(audio, n) for n in ("play", "stop", "music", "amiga_track", "fade_out", "load_sound_file")}
    for n in saved:
        setattr(audio, n, lambda *a, **k: None)
    try:
        for mode in ("intro", "finale"):
            h = S2.Helper(sequences.SeqScreen(x.d), mode)
            pending = []
            real = h.s.load_bitmap

            def load(name, *a, _real=real, _p=pending, **k):
                _p.append(name.upper())
                return _real(name, *a, **k)
            h.s.load_bitmap = load
            if mode == "intro":
                gen = S2.intro(h.s, helper=h)
            else:
                import types
                party = [types.SimpleNamespace(name="Hero", present=True, portrait=0, portrait_alt="")
                         for _ in range(4)]
                gen = S2.finale(h.s, party, lambda c: None, helper=h)
            try:
                spent = 0
                for dt in gen:
                    spent += dt if isinstance(dt, (int, float)) else 0
                    if spent > 20 * 60 * 1000:           # (the finale waits on a key at the end)
                        break
                    pal = list(h.s.palette)
                    if sum(sum(c[:3]) for c in pal) > 3000:
                        for name in pending:
                            found.setdefault(name, pal)
                        pending.clear()
            except Exception as e:                       # (an unseen run: what it showed is kept)
                print(f"     ({mode} stopped early: {e})")
    finally:
        for n, f in saved.items():
            setattr(audio, n, f)
    return found


def _script_pictures(x: Exporter) -> dict:
    """The pictures a level shows - its decorations, doors, monsters, its scripts' dialogue
    pictures - -> the palette of the first level showing it."""
    import games
    from assets import load_level_infos
    out = {}
    for lv in range(1, games.current().num_levels + 1):
        for info in load_level_infos(x.d, lv):
            data = bytes(getattr(info, "script", b"") or b"")
            pal = f"{getattr(info, 'palette_file', '') or info.gfx_name}.PAL"
            for entry in info.entries:                   # the level's decoration sheets
                if isinstance(entry, tuple):
                    out.setdefault(f"{entry[0].upper()}.CPS", pal)
            for door in getattr(info, "doors", ()):      # its doors
                out.setdefault(f"{door.file.upper()}.CPS", pal)
            for entry in info.monster_sets:              # its monsters
                if entry is not None:
                    out.setdefault(f"{entry[1].upper()}.CPS", pal)
            i = data.find(bytes([0xE3, 0xD3]))           # -29 (dialogue), -45 (drawSequenceBitmap)
            while i >= 0:
                name = data[i + 2:i + 15].split(b"\0")[0].decode("ascii", "replace").upper()
                if name and name.isprintable():
                    out.setdefault(f"{name}.CPS", pal)
                i = data.find(bytes([0xE3, 0xD3]), i + 1)
    return out


def export_screens_v2(x: Exporter):
    """Every full-screen picture, in the palette it's shown with: its own (MENU, HEROES), the
    intro's or the finale's, a level's (the scripts' dialogue pictures), character creation's,
    else the play screen's."""
    import os
    import games
    from formats import decode_cps
    seq = _sequence_palettes(x)
    script = _script_pictures(x)
    ui = _ui_palette(x)
    used = {}
    for name in sorted(n.upper() for n in os.listdir(x.d) if n.upper().endswith(".CPS")):
        raw = x.need(name)
        try:
            pix, embedded = decode_cps(raw)
        except Exception:
            continue
        if embedded and len(embedded) >= 768:
            from formats import load_palette
            pal, how = load_palette(bytes(embedded[:768])), "its own"
        elif name in seq:
            pal, how = seq[name], "the intro's or the finale's"
        elif name in script:
            pal, how = x.pal(script[name]), script[name]
        elif name.startswith("CHARGEN"):
            pal, how = x.pal(T.CHARGEN_PALETTE), T.CHARGEN_PALETTE
        else:
            pal, how = ui, "the play screen's"
        x.screen(f"screens/{name.replace('.', '_')}.png", x.page(name), pal)
        used[name] = how
    x.json("screens/palettes_used.json", used)


EOB2_STEPS = (export_palettes_v2, export_levels_v2, export_items_v2, export_ui_v2, export_portraits_v2,
              export_screens_v2)
_ITEMS_PALETTE = None
_UI_PALETTE = None


def sort_shared(out: Path, eob1_data, game_id: str) -> str:
    """(E13) Into out/common the pictures EOB1's export has the same (same name, same file),
    the rest into out/<game>. Returns a line for the README."""
    import shutil
    import subprocess
    import sys
    import tempfile
    own = out / game_id
    common = out / "common"
    staged = [p for p in out.iterdir() if p.name not in ("README.txt", "hires_names.csv")]
    own.mkdir(parents=True, exist_ok=True)
    for p in staged:
        shutil.move(str(p), str(own / p.name))
    if not eob1_data:
        return ("EOB1's pictures weren't found to compare with (--eob1-data), so everything is in "
                f"{game_id}/.")
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--data-dir", str(eob1_data),
                            "--out", tmp], capture_output=True, text=True)
        if r.returncode:
            return f"EOB1's export failed ({r.stderr.strip()[-200:]}), so everything is in {game_id}/."
        moved = 0
        for p in sorted(own.rglob("*.png")):
            rel = p.relative_to(own)
            q = Path(tmp) / rel
            if q.is_file() and q.read_bytes() == p.read_bytes():
                (common / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(p), str(common / rel))
                moved += 1
    return (f"{moved} pictures are the same as EOB1's (same name, same picture): they're in common/, "
            f"where both games find them; the rest are in {game_id}/.")


README = """Eye of the Beholder - original graphics, exported for redrawing
================================================================

Exported from your copy of the game's files by export_assets.py. The art is
(c) Westwood / SSI; these exports are only for your own redraw.

All PNGs are at the original size (the game's screen is 320x200). Sprites
(walls pieces, doors, decorations, monsters, items, portraits) are RGBA with
the see-through colour (palette index 0) transparent; whole screens and
sprite sheets are opaque. Each picture uses the palette the game shows it
with; the palettes themselves are in palettes/ (PNG swatch, GIMP .gpl, JSON),
16 colours per row, index 0 top left.

walls/<SET>/                 one folder per dungeon style (BRICK = levels 1-3,
                             BLUE 4-6, DROW 7-9, GREEN 10-11, XANATHA 12)
  backdrop.png               floor and ceiling, 176x120 (the view window)
  setNN_<piece>.png          wall set NN cut into its pieces:
                               d0_side         the walls beside the party
                               d1_front/side   one square ahead
                               d2_front/side_inner/side_outer   two ahead
                               d3_front/side_inner/side_outer   three ahead
                             Side pieces are the left-hand ones; the game mirrors
                             them for the right. walls/walls.json says where each
                             piece goes in the 22x15-tile (8x8 px) view, which wall
                             set each wall number of each level uses, and its flags.
  tiles_*.png                every 8x8 tile, 32 per row, in wall and floor colours
  doors/                     door frames and their buttons, 3 sizes each
  decorations/<FILE>/        wall decorations (levers, niches, carvings...), with the
                             whole sheet; doors_decorations.json has the rectangles
                             and per-view-position offsets
  teleporter/                the 6 sparkle sprites
monsters/<NAME>/             frame1-6 as the game cuts them (frames 5 and 6 are
                             the attack frames; the others are the front, side and
                             back views and walking steps) and the whole sheet; the
                             game shrinks and darkens them for distance
items/                       inventory icons (and their "detect magic" colours),
                             floor sprites (size0 = nearest, 1-3 smaller), thrown
                             sprites, and the sheets
ui/                          the play screen, inventory, character creation sheets,
                             character box pieces, compass, and the fonts' glyphs
portraits/                   the 50 character portraits, the NPCs' portraits, the
                             NPC scene figures, and the sheets. Extra portraits:
                             name a picture as an original one with a letter after
                             it (portraits/characters/portrait38b, portrait38c...) -
                             character creation offers it after portrait38, and the
                             original graphics (and game) show portrait38 for it
screens/                     every full-screen picture (intro, title, ending...)

For a high-resolution redraw, keep each piece's proportions (e.g. draw at 4x or
8x) so it can be put back at the same places.

Using redrawn pictures in the game (the enhanced graphics)
----------------------------------------------------------
Choose View: Enhanced (or Enh. smooth) in the launcher, or start the game
with --enhanced. It draws the play screen 6 times the original size
(1920x1200) and takes each picture from the "hires" folder next to the
program (or the folder given with --hires-dir) if it's there, under the
same name as here: e.g. a redrawn monsters/KOBOLD/frame1.png goes in
hires/monsters/KOBOLD/frame1.png. PNG (with see-through parts), WEBP or
JPG. Any size works - it is stretched to the original's place - but 6x
the original's size (see hires_names.csv) fits exactly. Put only redrawn
pictures in the hires folder, not these exports. Everything not redrawn
is the original, enlarged.

Some names exist only for the redraw:
  ui/playfield/background    the whole play screen (= ui/sheets/PLAYFLD_CPS)
  ui/playfield/arrows, compass, message_bar, camp_button, info_bar (message
                             bar and CAMP together), empty_box (the frame of a
                             missing character) - parts of it, drawn over it
  ui/playfield/view_frame    drawn over the 3D view, 176x120: leave the
                             middle see-through
  ui/hud/box                 a character's whole box (64x50), instead of
                             box_top and box_bottom
  ui/hud/hand_slot, hp_frame, name_back   the boxes drawn on a character's
                             box (a see-through picture hides them)
  ui/hud/row_select          the frame round the controller's row of
                             characters (137x52, over both boxes)
  ui/hud/slot_select         the frame round the controller's inventory slot
                             (18x18; the rings' smaller boxes use it at 11x11)
  ui/menus/main_menu_background  the main menu's whole picture (the title
                             picture with the menu's box), else ui/sheets/INTRO_CPS
                             or screens/INTRO_CPS
  screens/<NAME>_CMP         the intro's pictures, as exported (AND_CMP,
                             WESTWOOD_CMP, TITLE-V_CMP, TOWRMAGE_CMP...; _CPS
                             works too). Pieces cut out and moved about are
                             cut from your picture; sprites drawn see-through
                             and pictures built of many little pieces show
                             the original's pixels, enlarged
  ui/sheets/CHARGEN_CPS, CHARGENB_CPS   character creation's screen and its
                             sheet of buttons (pieces of them are cut out as
                             they're drawn)
Fonts: a TrueType/OpenType font saved as ui/fonts/FONT6.ttf (or .otf) is used
instead of the small font (FONT8.ttf for the big one); text is squeezed if
it would come out wider than the original's - everywhere: the game, the
camp, the NPCs' conversations, the main menu and character creation.
The enhanced boxes centre the names (with no strip behind them) and leave
out "HP" by the bar.
The wide layout (our addition, the enhanced graphics' default; widescreen.py
has the positions on the 1920x1200 screen): ui/layout/background (the whole
screen), view_frame (1060x729 at 430,60), message_box and map_box (531x351),
inventory and stats (the inventory pages, 614x728, the original's page
layout), npc_box (an NPC's conversation box, stretched). The character
boxes, arrows and CAMP are the game's own pieces, resized.
Music (our addition): files in a "music" folder of the hires folder
(Opus, Ogg, MP3, FLAC or WAV) replace the original's music and give the
dungeon some: title, story, credits, waterdeep (or one "intro" for all
four), menu, chargen, level01 ... level12 (or "dungeon" for the rest),
finale. A part with no file plays the original's music, as before.
Smaller sizes of floor items, thrown items and doors fall back on the
biggest one when only that is redrawn. Distant monsters are shaded and hit
monsters flash on redrawn pictures too.
"""


README_SORTED = """
This export ({game})
--------------------
Sorted for the hires folder: copy common/ and {game}/ into hires/ as they are.
{sorting}
Names are as the game asks for them; walls/walls.json says which look and
palette each level and sub-level (7a ...) uses, walls/doors_decorations.json the
doors' and decorations' rectangles, screens/palettes_used.json each screen's palette.
"""


def write_hires_names(out: Path, scale: int = 6) -> None:
    """hires_names.csv: every picture's name for the enhanced graphics, its
    size, and its size at `scale` times (what a redraw should be)."""
    rows = ["name,width,height,width_x6,height_x6"]
    for p in sorted(out.rglob("*.png")):
        rel = p.relative_to(out).as_posix()
        if rel.startswith("palettes/") or "/palettes/" in rel:
            continue
        if "/composed/" in rel or rel.startswith("eob3/fonts/"):      # (EOB3's reference pictures)
            continue
        w, h = struct.unpack(">II", p.read_bytes()[16:24])
        rows.append(f"{rel[:-4]},{w},{h},{w * scale},{h * scale}")
    (out / "hires_names.csv").write_text("\n".join(rows) + "\n")


README_EOB3 = """Eye of the Beholder III - original graphics, exported for redrawing
(export_assets.py --game eob3: EYE.RES's pictures and the four films')

Each picture as a PNG in the colours the game shows it in (transparent where the game
draws nothing), with a pictures.json (films: film.json) in each folder saying which
resource and shape it is, its size, its hot spot and the palette it was coloured with.
Redraw at 6x (hires_names.csv lists every name and its 6x size) and keep the names: they
are the names the enhanced graphics will read.

common/portraits/        the character faces the three games share (pool faces 0-68), under
                         the names EOB1/2 already read (NPC faces 44-52 under EOB1's NPC
                         names), 32x32 as EOB1/2 draw them. These are the MASTER copies:
                         EOB3's own art in its own colours. EOB1/2's exports write the same
                         faces recoloured to their palettes; when merging folders, keep these.
eob3/portraits/npcs/     EOB3's own NPC portraits (69-81)
eob3/walls/              wall sets and the floor shapes (one folder per set)
eob3/decorations/        doors, levers, niches, plaques... (one folder per set: its 18-90 views)
eob3/monsters/           each monster's 6 pictures
eob3/items/              the item icons and the thrown/airborne items
eob3/spells/             spell pictures
eob3/ui/                 the compass, the character and camp displays, menus
eob3/scenes/             the outtakes (the cast pictures), the letterboxes / views, the reward
eob3/films/<film>/       every picture of INTRO, LICH, DARK and FINALE (bmaNNN: an animation's
                         frames - after the first, only the pixels that change, as the film
                         draws them; composed/ has each built up in full, for reference)
eob3/fonts/              the fonts, one sheet each (reference)
eob3/other/              anything not sorted above
palettes/                every palette: a swatch and its colours (palettes.json)

Colours: EOB3 lays smaller palettes (a level's region, a monster's, a scene's) over its
full one; each picture uses the combination the game shows it with. Where that couldn't be
confirmed the JSON says "(guessed)" - check these:
{guessed}
"""

GROUPS_EOB3 = {
    "eob3_walls": ("eob3/walls", "eob3/decorations", "palettes"),
    "eob3_monsters": ("eob3/monsters", "palettes"),
    "eob3_ui_items": ("eob3/ui", "eob3/items", "eob3/spells", "eob3/fonts", "palettes"),
    "eob3_portraits": ("common", "eob3/portraits", "palettes"),
    "eob3_scenes": ("eob3/scenes", "palettes"),
    "eob3_films": ("eob3/films",),
}


def export_eob3(args) -> None:
    """(our addition) --game eob3: EYE.RES and the films (export_eob3.py)."""
    import export_eob3
    out = Path(args.out)
    x = Exporter(args.data_dir, out)
    eye = next((p for p in Path(args.data_dir).iterdir() if p.name.upper() == "EYE.RES"), None)
    if eye is None:
        raise SystemExit(f"no EYE.RES in {args.data_dir}")
    a = export_eob3.export_res(x, eye)
    print(f"EYE.RES: {a['pictures']} pictures")
    b = export_eob3.export_films(x, Path(args.data_dir))
    print(f"films: {b['pictures']} pictures")
    guessed = sorted({str(Path(g).parent.as_posix()) for g in a["guessed"] + b["guessed"]})
    (out / "README.txt").write_text(README_EOB3.format(guessed="\n".join("  " + g for g in guessed) or "  (none)"))
    write_hires_names(out)
    if args.zip:
        _zips(out, GROUPS_EOB3)


def _zips(out: Path, groups: dict) -> None:
    for zname, folders in groups.items():
        zpath = out.parent / f"{zname}.zip"
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(out / "README.txt", "README.txt")
            z.write(out / "hires_names.csv", "hires_names.csv")
            for f in folders:
                for p in sorted((out / f).rglob("*")):
                    if p.is_file():
                        z.write(p, str(p.relative_to(out)))
        print(f"{zpath}: {zpath.stat().st_size // 1024} KB")


GROUPS = {
    "eob_walls": ("walls", "palettes"),
    "eob_monsters": ("monsters", "palettes"),
    "eob_ui_items": ("ui", "items", "palettes"),
    "eob_portraits": ("portraits", "palettes"),
    "eob_screens": ("screens", "palettes"),
}


def main():
    ap = argparse.ArgumentParser(description="Export the original graphics as PNG files.")
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--out", default="eob_assets")
    ap.add_argument("--zip", action="store_true", help="also make one zip per group next to the folder")
    import games
    ap.add_argument("--game", choices=sorted(games.REGISTRY), default="eob1",
                    help="(trilogy build) which game's pictures (default eob1)")
    ap.add_argument("--eob1-data", help="(EOB2) EOB1's folder: pictures the same as EOB1's go in common/ "
                                        "(default: EOB1's folder from the settings)")
    args = ap.parse_args()
    if args.game == "eob3":                                # (our addition) EYE.RES and the films
        export_eob3(args)
        return
    games.select(args.game)
    out = Path(args.out)
    x = Exporter(args.data_dir, out)
    steps = (export_palettes, export_walls, export_monsters, export_items, export_ui,
             export_portraits, export_screens, export_council)
    if getattr(T, "EXPORT_BY_KEYS", False):                # (E13) EOB2: by the game's own loaders
        steps = EOB2_STEPS
    for step in steps:
        step(x)
        print(f"{step.__name__}: {x.count} files so far")
    sorting = None
    if getattr(T, "EXPORT_BY_KEYS", False):                # (E13) sorted into common/ and <game>/
        eob1 = args.eob1_data
        if not eob1:
            try:
                import settings
                eob1 = settings.data_dir_for(settings.load(), "eob1")
            except Exception:
                eob1 = None
        sorting = sort_shared(out, eob1, args.game)
        print(sorting)
    (out / "README.txt").write_text(README + (README_SORTED.format(game=args.game, sorting=sorting)
                                              if sorting else ""))
    write_hires_names(out)
    if args.zip:
        for zname, folders in GROUPS.items():
            zpath = out.parent / f"{zname}.zip"
            with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
                z.write(out / "README.txt", "README.txt")
                z.write(out / "hires_names.csv", "hires_names.csv")
                for f in folders:
                    for p in sorted((out / f).rglob("*")):
                        if p.is_file():
                            z.write(p, str(p.relative_to(out)))
            print(f"{zpath}: {zpath.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
