# Eye of the Beholder clone in Python
# Copyright (C) 2026 The EOB Python clone authors
#
# Portions of this file are based on ScummVM's kyra engine
# (https://www.scummvm.org), Copyright (C) the ScummVM Team, licensed
# under the GNU General Public License version 3 or later.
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
hud.py - The play screen around the view: character boxes and messages.

Pure Python like scene.py: everything is drawn into the 320x200 buffer of
palette indices that becomes the screen, using the original's art:

    INVENT.CPS    the character box background (bottom right of the sheet)
    CHARGENA.CPS  portraits, 32x32, 10 per row (OUTTAKE.CPS for NPCs)
    DECORATE.CPS  "dead" face, greyed-out face and hand-slot grids
    ITEMICN.CPS   item icons for the hand slots
    FONT6.FNT     the 6x6 font used for names and messages

Box layout (EOB1 PC): six 64x50 boxes, two columns at x 184 / 256 and
three rows at y 2 / 54 / 106. Inside a box: name at (2, 2), portrait at
(0, 9), the two hand slots (31x16) at (32, 9) and (32, 25), and the
hit-point bar under the portrait at (15, 44), 38 wide.
"""

from __future__ import annotations

from types import SimpleNamespace

import dataclasses
import re
import struct
from dataclasses import dataclass

import drawlist
from assets import Shape, cut_shape, read_game_file
from drawlist import tag

# Colours (palette indices) of the PC VGA version.
FRAME_LIGHT, FRAME_DARK, FILL = 135, 130, 132
WARN_LIGHT, WARN_DARK, WARN_FILL = 17, 23, 20     # "CAN'T REACH" / "NO AMMO" box
BAR_BACK = 133
WHITE, LIGHT_RED, DARK_RED, YELLOW, DARK_GREEN, BLACK = 15, 6, 8, 5, 3, 12
DARK_BLUE = 11


def apply_colours() -> None:
    """(trilogy build, E12) The current game's GUI colours (frames, fills, the HP bar's
    back, the spellbook's inactive tab) into the names above."""
    from games import T
    globals().update(getattr(T, "GUI_COLOURS", {}))
TAB_LIGHT, TAB_DARK, TAB_FILL = 184, 177, 180      # inactive spellbook tab
# Set by the renderer while "detect magic" is active: magic items' icons
# are drawn in blue.
detect_magic = False
party_effects = 0                       # (the party's effect bits: bless, prayer... - the status icons)

# Small changes to the boxes' layout that the enhanced graphics make (our
# addition; the renderer sets this while drawing, the original's otherwise).
ORIGINAL_LAYOUT = {"centre_names": False, "hp_label": True, "name_back": True, "hp_centre": False,
                   "name_nudge": 0.0, "cooldown_sweep": False, "portrait_trim": 0}
layout = dict(ORIGINAL_LAYOUT)


def item_icon(item_gfx, items, item: int):
    """An item's 16x16 icon (blue for magic items under detect magic)."""
    it = items.items[item]
    if detect_magic and it.flags & 0x80 and item_gfx.blue:
        return item_gfx.blue[it.icon]
    return item_gfx.icons[it.icon]

# The box background's two pieces (INVENT.CPS) as the enhanced graphics name them.
# ("ui/hud/box" is the whole 64x50 box in one picture.)
BOX_TOP_KEYS = ("ui/hud/box_top", ("ui/hud/box", (0, 0, 64, 24), (64, 50)),
                ("ui/sheets/INVENT_CPS", (176, 168, 64, 24)))
BOX_BOTTOM_KEYS = ("ui/hud/box_bottom", ("ui/hud/box", (0, 24, 64, 26), (64, 50)),
                   ("ui/sheets/INVENT_CPS", (240, 168, 64, 26)))

BOX_X = (184, 256)
BOX_Y = (2, 54, 106)
BOX_W, BOX_H = 64, 50
FACE_DX, FACE_DY = 0, 9
SLOT_DX, SLOT_DY = 32, (9, 25)
HP_DX, HP_DY, HP_W, HP_H = 15, 44, 38, 3
NAME_DX, NAME_DY = 2, 2
SPLAT_DX, SPLAT_DY = 13, 30         # red damage splat

MESSAGE_X, MESSAGE_Y, MESSAGE_W, MESSAGE_LINES = 8, 180, 272, 3

EMPTY_HAND_ICONS = (85, 86)   # bare hand / off hand
SFILL = 180                   # the stats page's background

# Inventory page (EOB1 PC): where each of the 27 slots' icons go.
INV_SLOT_X = (230, 278, 181, 199, 181, 199, 181, 199, 181, 199, 181, 199, 181, 199,
              181, 199, 225, 224, 225, 298, 287, 277, 300, 300, 300, 228, 240)
INV_SLOT_Y = (116, 116, 40, 40, 58, 58, 76, 76, 94, 94, 112, 112, 130, 130, 148, 148,
              56, 76, 96, 55, 75, 137, 94, 112, 130, 136, 136)
INV_FACE = (181, 3)
INV_NAME = (219, 6)
INV_HP_BAR = (250, 16, 51, 5)
INV_FOOD_BAR = (250, 25, 51, 5)

# Click areas of the inventory page (original 320x200 coordinates).
INV_BUTTON_EAT = (236, 37, 31, 16)
INV_BUTTON_PAGE = (291, 149, 25, 17)
INV_BUTTON_CLOSE = (181, 3, 32, 32)
INV_BUTTON_PREV = (274, 35, 20, 15)
INV_BUTTON_NEXT = (297, 35, 20, 15)

STATUS_DEAD, STATUS_UNCONSCIOUS, STATUS_POISONED, STATUS_PARALYZED = (
    ("DEAD", 247), ("UNCONSCIOUS", 226), ("POISONED", 235), ("PARALYZED", 232))

_CLASS_TYPE_NAMES = ("FIGHTER", "MAGE", "CLERIC", "THIEF", "PALADIN", "RANGER")
_STAT_NAMES = ("STRENGTH", "INTELLIGENCE", "WISDOM", "DEXTERITY", "CONSTITUTION", "CHARISMA")


# --- The original's bitmap fonts --------------------------------------------------------

@dataclass
class Font:
    """A Westwood DOS font (FONT6.FNT / FONT8.FNT).

    Layout: u16 size, then a u16 offset per glyph (from the file start),
    width at byte 259 and height at byte 258; each glyph is `height` rows
    of one byte, the high bit being the leftmost pixel.
    """
    data: bytes
    width: int
    height: int
    offsets: tuple[int, ...]
    name: str = ""            # FONT6 / FONT8 (for the enhanced graphics)
    em: float = 1.0           # (our addition) its TrueType replacement this much bigger (hires.TTF_EM)

    @classmethod
    def parse(cls, data: bytes, name: str = "") -> "Font":
        width, height = data[259], data[258]
        count = struct.unpack_from("<H", data, 2)[0] // 2 - 2
        offsets = struct.unpack_from(f"<{count}H", data, 2)
        return cls(data, width, height, offsets, name)

    def glyph(self, c: int) -> list[int]:
        """A character's rows as bit masks (high bit = leftmost pixel)."""
        if c >= len(self.offsets):
            return []
        src = self.offsets[c]
        return list(self.data[src:src + self.height])

    def draw(self, buf: bytearray, text: str, x: int, y: int, colour: int, back: int | None = None,
             max_width: int | None = None, back_key: str | None = None, centre=None,
             nudge: float = 0.0, shadow=None) -> None:
        """Draw text into a 320-wide buffer. `back` fills the glyph cell
        behind the letters (None = transparent). `back_key`: a name under
        which the enhanced graphics can redraw that background."""
        limit = x + max_width if max_width is not None else 320
        rec = drawlist.recorder(buf)
        if rec is not None:
            n = 0
            while n < len(text) and x + (n + 1) * self.width <= limit:
                n += 1
            if back is not None and back_key and n:
                w = n * self.width
                rec.image(back_key, w, self.height, bytes([back]) * (w * self.height), x, y, alpha=True)
                back_drawn = None
            else:
                back_drawn = back
            rec.text(self, text[:n], x, y, colour, back_drawn, centre=centre, nudge=nudge, shadow=shadow)
        for ch in text:
            if x + self.width > limit:
                break
            c = ord(ch)
            if c < len(self.offsets):
                src = self.offsets[c]
                for row in range(self.height):
                    bits = self.data[src + row]
                    o = (y + row) * 320 + x
                    for col in range(self.width):
                        if bits & (0x80 >> col):
                            buf[o + col] = colour
                        elif back is not None:
                            buf[o + col] = back
            x += self.width

    def text_width(self, text: str) -> int:
        return len(text) * self.width


def _recording(buf):
    """The draw list recording this buffer, if any (enhanced graphics)."""
    return drawlist.recorder(buf)


def _blit(buf: bytearray, shape: Shape, x: int, y: int) -> None:
    rec = _recording(buf)
    if rec:
        rec.shape(shape, x, y)
    w = shape.width
    for row in range(shape.height):
        o = (y + row) * 320 + x
        line = shape.pixels[row * w:(row + 1) * w]
        for col, c in enumerate(line):
            if c:
                buf[o + col] = c


def _hline(buf, x1, x2, y, c):
    rec = _recording(buf)
    if rec:
        rec.fill(x1, y, x2, y, c)
    buf[y * 320 + x1:y * 320 + x2 + 1] = bytes([c]) * (x2 - x1 + 1)


def _vline(buf, x, y1, y2, c):
    rec = _recording(buf)
    if rec:
        rec.fill(x, y1, x, y2, c)
    for y in range(y1, y2 + 1):
        buf[y * 320 + x] = c


def _fill(buf, x1, y1, x2, y2, c):
    rec = _recording(buf)
    if rec:
        rec.fill(x1, y1, x2, y2, c)
    for y in range(y1, y2 + 1):
        buf[y * 320 + x1:y * 320 + x2 + 1] = bytes([c]) * (x2 - x1 + 1)


# (our addition) The enhanced graphics' stone for the original's blue boxes: a picture
# cut in nine (its corners and edges kept, its middle filling the rest - see
# hires.Compositor), the small one for buttons, the large for windows.
STONE_BUTTON = ("ui/layout/button", "9")
STONE_WINDOW = ("ui/layout/window", "9")
STONE_BUTTON_MAX_H = 20                # (taller boxes are windows)


def stone_key(h: int) -> tuple:
    return STONE_BUTTON if h <= STONE_BUTTON_MAX_H else STONE_WINDOW


def stone(buf, x, y, w, h, draw, pressed: bool = False) -> None:
    """(our addition) draw() draws a blue box at (x, y, w, h); the enhanced
    graphics get it as one picture, redrawn in stone (`pressed`: darker)."""
    rec = _recording(buf)
    if rec:
        rec.target = None                      # (the pieces aren't noted separately)
    draw()
    if rec:
        rec.target = buf
        pix = b"".join(bytes(buf[(y + r) * 320 + x:(y + r) * 320 + x + w]) for r in range(h))
        rec.image((stone_key(h),), w, h, pix, x, y, alpha=True, fx=("shade", 2) if pressed else None)


def draw_box(buf, x, y, w, h, light=None, dark=None, fill=-1, key=None) -> None:
    """The original's bevelled box (gui_drawBox). `key`: a name under which
    the enhanced graphics can redraw this box (e.g. "ui/hud/hand_slot");
    "stone": the stone of a button or window (our addition). (E12) Colours not
    given are the game's (FRAME_LIGHT, FRAME_DARK, FILL as apply_colours set them;
    fill None = no fill)."""
    light = FRAME_LIGHT if light is None else light
    dark = FRAME_DARK if dark is None else dark
    fill = FILL if fill == -1 else fill
    if key == "stone":
        stone(buf, x, y, w, h, lambda: draw_box(buf, x, y, w, h, light, dark, fill))
        return
    rec = _recording(buf) if key else None
    if rec:
        pix, mask = _box_pixels(w, h, light, dark, fill)
        rec.image(key, w, h, pix, x, y, alpha=mask)
        rec.target = None                      # (the pieces below aren't noted separately)
    w -= 1
    h -= 1
    if fill is not None:
        _fill(buf, x + 1, y + 1, x + w - 1, y + h - 1, fill)
    _hline(buf, x + 1, x + w, y, dark)
    _vline(buf, x + w, y, y + h - 1, dark)
    _vline(buf, x, y, y + h, light)
    _hline(buf, x, x + w, y + h, light)
    if rec:
        rec.target = buf


def _box_pixels(w, h, light, dark, fill):
    """draw_box's box as a w x h picture: (pixels, alpha mask)."""
    pix, mask = bytearray(w * h), bytearray(w * h)

    def put(x1, y1, x2, y2, c):
        for yy in range(y1, y2 + 1):
            for xx in range(x1, x2 + 1):
                if 0 <= xx < w and 0 <= yy < h:
                    pix[yy * w + xx], mask[yy * w + xx] = c, 1
    w1, h1 = w - 1, h - 1
    if fill is not None:
        put(1, 1, w1 - 1, h1 - 1, fill)
    put(1, 0, w1, 0, dark)
    put(w1, 0, w1, h1 - 1, dark)
    put(0, 0, 0, h1, light)
    put(0, h1, w1, h1, light)
    return bytes(pix), bytes(mask)


# --- Graphics for the HUD ---------------------------------------------------------------

@dataclass
class HudGraphics:
    font6: Font
    font8: Font
    box_top: bytes          # 64x24 piece of the box background
    box_bottom: bytes       # 64x26 piece
    portraits: list[Shape]  # CHARGENA.CPS faces by portrait number
    npc_portraits: list[Shape]  # OUTTAKE.CPS faces for negative portrait numbers
    dead_face: Shape
    disabled_face: Shape
    slot_grid: Shape
    red_splat: Shape        # THROWN.CPS: the splat over a hurt character's face
    green_splat: Shape      # THROWN.CPS: behind a hand's MISS / HACK / damage
    compass: list[Shape]    # [piece * 4 + facing], 3 pieces per facing
    invent: bytes           # the whole INVENT.CPS sheet (inventory page background)


def _use_eob3_faces(data_dir, portraits, npcs) -> None:
    """(E3-6) With an EOB3 folder known (eob3_faces.find_eye_res): EOB3's pictures for
    faces 0-68 (and EOB1's NPCs, its 44-52), in the colours this game's own faces use."""
    import eob3_faces
    from games import current
    eye = eob3_faces.find_eye_res()
    if eye is None:
        return
    try:
        from formats import load_palette
        rgb = eob3_faces.load_rgb(eye)
        pal = load_palette(bytes(read_game_file(data_dir, current().launcher_palette)))
    except Exception as exc:                   # noqa: BLE001 (a damaged EYE.RES: the game's own faces)
        print(f"[faces] EOB3's faces not used: {exc}")
        return
    k = 4 if max(max(c[:3]) for c in pal) <= 63 else 1
    pal8 = [tuple(v * k for v in c[:3]) for c in pal]
    allowed = sorted({v for f in portraits[:44] for v in f.pixels} - {0})
    cache: dict = {}
    for p in range(min(len(portraits), len(rgb))):
        portraits[p] = dataclasses.replace(portraits[p], width=32, height=32,
                                           pixels=eob3_faces.to_indexed(rgb[p], pal8, allowed, cache))
    if current().id == "eob1":                 # EOB1's NPCs Anya..Keirgar are the pool's 44-52
        for i in range(min(9, len(npcs))):
            npcs[i] = dataclasses.replace(npcs[i], pixels=portraits[44 + i].pixels)


# (our addition) Portraits: Enhanced / Sega CD / Original. game.py sets FACE_STYLE from the setting.
#   "enhanced"  the redrawn pictures where there are any (today's), and extra portraits (b, c...)
#   "original"  the PC faces only: no redrawn names, no extra portraits, in any view
#   "segacd"    the Sega CD disc's faces (segacd.faces) for the pool's 0-52 and EOB1's NPCs
FACE_STYLE = "enhanced"
FACE_DISC = None                        # the disc's .cue (None: the one in EOB1's folder, as the launcher finds it)


def find_face_disc():
    """The Sega CD disc's .cue file for the faces, or None."""
    from pathlib import Path
    if FACE_DISC:
        return Path(FACE_DISC) if Path(FACE_DISC).is_file() else None
    try:
        import launcher
        import segacd
        import settings
        folder = launcher.find_data_dir(settings.data_dir_for(settings.load(), "eob1"), "eob1")
        return segacd.find_disc(folder) if folder else None
    except Exception:                          # noqa: BLE001 (no settings, no search: no disc)
        return None


def _segacd_faces():
    import segacd
    cue = find_face_disc()
    if cue is None:
        print("[faces] Sega CD faces: no disc found (a segacd folder beside EOB1's files); using the enhanced ones")
        return None
    try:
        got = segacd.faces(segacd.Disc(cue))
    except Exception as exc:                   # noqa: BLE001 (an unreadable disc: the enhanced faces)
        print(f"[faces] Sega CD faces: {exc}")
        return None
    if got is None:
        print(f"[faces] Sega CD faces: {cue.name} isn't the US disc; using the enhanced ones")
    return got


def segacd_face_folder():
    """EOB3's own screens draw faces from pictures: with the Sega CD style, a folder of the disc's faces
    (pool faces 0-52, named as the redraws are, enlarged sharp, in the disc's exact colours) for the
    enhanced view to search first. Made once per disc under the saves folder; None: no such style/disc."""
    if FACE_STYLE != "segacd":
        return None
    cue = find_face_disc()
    if cue is None:
        return None
    try:
        import os
        import paths
        import pygame
        import segacd
        import faces as FP
        st = cue.stat()
        folder = paths.save_dir() / "segacd_faces"
        stamp = folder / "stamp.txt"
        want = f"{cue.name} {st.st_size} {int(st.st_mtime)} 2"
        if stamp.is_file() and stamp.read_text() == want:
            return folder
        got = segacd.faces(segacd.Disc(cue))
        if got is None:
            return None
        for n, pic in enumerate(got.pictures):
            key = FP.hires_key(n) or f"portraits/characters/portrait{n:02d}"
            out = folder / (key + ".png")
            out.parent.mkdir(parents=True, exist_ok=True)
            surf = pygame.Surface((32, 32))
            for i, idx in enumerate(pic):
                surf.set_at((i % 32, i // 32), got.palette[idx])
            pygame.image.save(pygame.transform.scale(surf, (192, 192)), str(out))
        stamp.write_text(want)
        return folder
    except Exception as exc:                   # noqa: BLE001 (no folder: EOB3 keeps its faces)
        print(f"[faces] Sega CD faces for EOB3: {exc}")
        return None


def _apply_face_style(data_dir, portraits, npcs) -> None:
    """Portraits: FACE_STYLE above, applied to the lists in place."""
    if FACE_STYLE not in ("original", "segacd"):
        return
    if FACE_STYLE == "segacd":
        got = _segacd_faces()
        if got is None:
            return
        from formats import load_palette
        from games import current
        import eob3_faces
        pal = load_palette(bytes(read_game_file(data_dir, current().launcher_palette)))
        k = 4 if max(max(c[:3]) for c in pal) <= 63 else 1
        pal8 = [tuple(v * k for v in c[:3]) for c in pal]
        allowed = sorted({v for f in portraits[:44] for v in f.pixels} - {0})
        cache: dict = {}
        for p, pic in enumerate(got.pictures[:len(portraits)]):
            rgb = [got.palette[i] for i in pic]
            portraits[p] = dataclasses.replace(portraits[p], width=32, height=32,
                                               pixels=eob3_faces.to_indexed((32, 32, rgb), pal8, allowed, cache))
        if current().id == "eob1":             # EOB1's NPCs Anya..Keirgar are the pool's 44-52
            for i in range(min(9, len(npcs))):
                npcs[i] = dataclasses.replace(npcs[i], pixels=portraits[44 + i].pixels)
    for lst in (portraits, npcs):               # no redrawn pictures for these faces
        for i, shp in enumerate(lst):
            lst[i] = dataclasses.replace(shp, key=None, alt_keys=())


def load_hud_graphics(data_dir) -> HudGraphics:
    from formats import decode_image

    def need(name):
        data = read_game_file(data_dir, name)
        if data is None:
            raise FileNotFoundError(f"{name} not found under {data_dir}")
        return data

    import npc
    invent = decode_image(need("INVENT.CPS"))
    top = b"".join(invent[(168 + r) * 320 + 176:(168 + r) * 320 + 240] for r in range(24))
    bottom = b"".join(invent[(168 + r) * 320 + 240:(168 + r) * 320 + 304] for r in range(26))
    import faces as FP
    from games import T
    face_file, face_y, face_count = T.NPC_FACES      # (trilogy build) each game's NPC portraits
    outtake = decode_image(need(face_file))
    npc_names = tuple(npc.NPC_NAMES) + ("",) * face_count
    npcs = [tag(cut_shape(outtake, i * 4, face_y, 4, 32), f"portraits/npcs/npc_portrait{i + 1}_{npc_names[i] or 'extra'}")
            for i in range(face_count)]
    chargena = decode_image(need("CHARGENA.CPS"))
    portraits = [tag(cut_shape(chargena, (p % 10) * 4, (p // 10) * 32, 4, 32), f"portraits/characters/portrait{p:02d}")
                 for p in range(44)]
    # (trilogy build) the shared face pool: 44-52 are EOB1's NPCs - EOB2's sheet
    # holds them, EOB1 has them as its NPC portraits - named as those (faces.py)
    for p in range(44, 53):
        if T.CHARGEN_FACES > p:
            shp = cut_shape(chargena, (p % 10) * 4, (p // 10) * 32, 4, 32)
        else:
            shp = dataclasses.replace(npcs[p - 44])
        portraits.append(tag(shp, FP.hires_key(p), f"portraits/characters/portrait{p:02d}"))
    # (E3-6) 53-68: EOB3's new faces - stand-ins until EOB3's pictures replace them
    for p in range(53, FP.POOL_SIZE):
        portraits.append(tag(dataclasses.replace(portraits[FP.NEW_STAND_IN], alt_keys=()),
                             f"portraits/characters/portrait{p:02d}"))
    _use_eob3_faces(data_dir, portraits, npcs)
    deco = decode_image(need("DECORATE.CPS"))
    thrown = decode_image(need("THROWN.CPS"))
    import games
    red_y, green_y = (72, 96) if games.current().rules.combat_v2 else (144, 168)     # (our fix: EOB2's are higher up)
    _apply_face_style(data_dir, portraits, npcs)
    return HudGraphics(
        font6=Font.parse(need("FONT6.FNT"), "FONT6"),
        font8=Font.parse(need("FONT8.FNT"), "FONT8"),
        box_top=top, box_bottom=bottom,
        portraits=portraits, npc_portraits=npcs,
        dead_face=tag(cut_shape(deco, 0, 88, 4, 32), "ui/hud/dead_face"),
        disabled_face=tag(cut_shape(deco, 4, 88, 4, 32), "ui/hud/disabled_face"),
        slot_grid=tag(cut_shape(deco, 8, 88, 4, 16), "ui/hud/slot_grid"),
        red_splat=tag(cut_shape(thrown, 16, red_y, 5, 24), "ui/hud/red_splat"),
        green_splat=tag(cut_shape(thrown, 16, green_y, 5, 16), "ui/hud/green_splat"),
        compass=[tag(cut_shape(deco, x * 3, y, 3, h), f"ui/compass/piece{piece}_facing{'NESW'[x]}")
                 for piece, (y, h) in enumerate(((120, 17), (137, 10), (147, 10))) for x in range(4)],
        invent=invent,
    )


# --- Drawing --------------------------------------------------------------------------------

# (our addition) Extra portraits for the enhanced graphics: a picture named as
# an original portrait with a letter after it - portraits/characters/
# portrait38b - is another face to choose in character creation. The
# character keeps portrait 38 (the original game and our original graphics
# show that) and the letter, "b" (the save's extras). Set by game.py from
# the hi-res folders: {38: ["b", "c"], ...}.
PORTRAIT_VARIANTS: dict[int, list[str]] = {}
_PORTRAIT_KEY = re.compile(r"portraits/characters/portrait(\d+)([a-z]+)$")
_variant_shapes: dict = {}


def find_portrait_variants(keys) -> dict:
    """The extra portraits among picture names: {portrait: [letters, sorted]}.
    (trilogy build) The pool's faces 44-52 by their NPC names too
    (npc_portrait3_Kirathb is face 46's "b")."""
    import faces as FP
    npc_keys = {FP.hires_key(p).lower(): p for p in FP.NPC_FACES}
    out: dict[int, list[str]] = {}
    for k in keys:
        low = k.lower()
        m = _PORTRAIT_KEY.match(low)
        if m and int(m.group(1)) < FP.POOL_SIZE:
            out.setdefault(int(m.group(1)), []).append(m.group(2))
            continue
        for base, p in npc_keys.items():
            rest = low[len(base):]
            if low.startswith(base) and rest.isalpha() and rest.isascii():
                out.setdefault(p, []).append(rest)
    return {p: sorted(v) for p, v in out.items()}


def face_shape(hud, portrait: int, alt: str = ""):
    """A portrait's picture - with an extra portrait's name when `alt` is one
    (the same pixels: without its picture it looks as the original; with the
    hi-res folder lacking it, the original's hi-res picture is the fallback)."""
    if portrait < 0:
        i = -(portrait + 1)
        return hud.npc_portraits[i] if i < len(hud.npc_portraits) else None
    if portrait >= len(hud.portraits):
        return getattr(hud, "extra_faces", {}).get(portrait)        # (our addition: EOB3's own, aesop.organise3)
    base = hud.portraits[portrait]
    if not alt or base.key is None:             # (no redrawn names - Original / Sega CD portraits: no extras)
        return base
    got = _variant_shapes.get((id(base), alt))
    if got is None:
        got = dataclasses.replace(base, key=f"{base.key}{alt}",
                                  alt_keys=tuple(f"{k}{alt}" for k in base.alt_keys) + (base.key,)
                                  + tuple(base.alt_keys))
        _variant_shapes[(id(base), alt)] = got
    return got


def character_face(hud, c):
    return face_shape(hud, c.portrait, getattr(c, "portrait_alt", ""))


def _paste(buf, pixels: bytes, x, y, w, h, keys=()):
    """Copy an opaque picture (colour 0 included). `keys`: its names for
    the enhanced graphics."""
    rec = _recording(buf)
    if rec:
        rec.image(keys, w, h, pixels, x, y, alpha=True)
    for r in range(h):
        buf[(y + r) * 320 + x:(y + r) * 320 + x + w] = pixels[r * w:(r + 1) * w]


def _cooldown_sweep(buf, c, hand, sx, sy, items, item, hand_ok) -> bool:
    """(our addition) A hand resting after use - or holding the spellbook
    while it rests after a cast - gets a darkness that sweeps away as it
    gets ready (an MMO's cooldown), instead of the dithered grey. True if
    drawn (then nothing else is)."""
    import rules
    rec = _recording(buf)
    if rec is None:
        return False
    if c.hp <= 0 or c.flags & 0x0C or not hand_ok[hand]:
        rec.cooldown(sx, sy, 31, 16, 1.0)              # (not usable at all: all dark, no sweep)
        return True
    frac = None
    import reflect
    if reflect.is_shield(None if items is None else SimpleNamespace(items=items), item) \
            and getattr(c, "reflect_cd_ms", 0):         # (our change: the Medusa Shield's cooldown)
        frac = min(1.0, c.reflect_cd_ms / reflect.COOLDOWN_MS)
    elif c.disabled_slots & (1 << hand):
        frac = rules.hand_cooldown(c, hand)
    elif c.disabled_slots & 4 and item and items is not None:
        it = items.items[item] if 0 < item < len(items.items) else None
        kind = items.types[it.type].extra & 0x7F if it is not None and 0 <= it.type < len(items.types) else 0
        if kind in (5, 6):                             # spellbook / holy symbol
            frac = rules.book_cooldown(c)
    if frac is None:
        return False
    rec.cooldown(sx, sy, 31, 16, frac)
    return True


def draw_character_box(buf: bytearray, hud: HudGraphics, index: int, c, items, item_gfx,
                       swapping: bool = False, hand_ok=(True, True)) -> None:
    """One character's box: background, name, face, hand slots, hit points
    (original gui_drawCharPortraitWithStats). `swapping`: show "Swapping"
    instead of the name; `hand_ok`: whether each hand's item can be used."""
    if not c.present:
        return
    bx, by = BOX_X[index & 1], BOX_Y[index >> 1]
    _paste(buf, hud.box_top, bx, by, 64, 24, BOX_TOP_KEYS)
    _paste(buf, hud.box_bottom, bx, by + 24, 64, 26, BOX_BOTTOM_KEYS)

    poisoned_or_paralysed = c.flags & 6
    name_col = DARK_RED if poisoned_or_paralysed else BLACK
    name, colour = ("Swapping", DARK_RED) if swapping else (c.name, name_col)
    if layout.get("centre_names"):                     # (enhanced graphics)
        f = hud.font6
        shown = name[:(BOX_W - 2) // f.width]
        nx = bx + (BOX_W - len(shown) * f.width) // 2
        f.draw(buf, shown, nx, by + NAME_DY, colour, FILL if layout.get("name_back", True) else None,
               max_width=bx + BOX_W - nx, back_key="ui/hud/name_back", centre=(bx, BOX_W),
               nudge=layout.get("name_nudge", 0.0))
    else:
        hud.font6.draw(buf, name, bx + NAME_DX, by + NAME_DY, colour, FILL, max_width=62,
                       back_key="ui/hud/name_back")

    # Portrait
    fx, fy = bx + FACE_DX, by + FACE_DY
    if c.hp <= -10:
        _blit(buf, hud.dead_face, fx, fy)
    else:
        face = character_face(hud, c)
        if c.effect_flags & 0x40:
            _fill(buf, fx, fy, fx + 31, fy + 31, BLACK)     # invisible
        else:
            rec = _recording(buf)
            n = len(rec.ops) if rec else 0
            if face:
                _paste(buf, face.pixels, fx, fy, 32, 32, (face.key,) + tuple(face.alt_keys))
            if c.hp < 1:
                _blit(buf, hud.disabled_face, fx, fy)
            trim = layout.get("portrait_trim", 0)
            if rec and trim:                           # (enhanced graphics: the box's frame shows at the left)
                clip = (fx + trim, fy, fx + 32, fy + 32)
                rec.ops[n:] = [o[:6] + (clip,) + o[7:] if o[0] == "image" else o for o in rec.ops[n:]]
        rec = _recording(buf)
        if rec and layout.get("status_icons", True):    # (enhanced graphics: what is affecting them, along the bottom)
            import statusicons
            names = statusicons.icons_for(c, items, party_effects)
            for name, (ix, iy) in zip(names, statusicons.layout(len(names), fx, fy, trim=layout.get("portrait_trim", 0))):
                rec.image(statusicons.KEY.format(name), statusicons.SIZE, statusicons.SIZE,
                          bytes(statusicons.SIZE * statusicons.SIZE), ix, iy)

    # The two hands
    for hand in (0, 1):
        sx, sy = bx + SLOT_DX, by + SLOT_DY[hand]
        draw_box(buf, sx, sy, 31, 16, key="ui/hud/hand_slot")
        if c.slot_status[hand]:
            draw_slot_status(buf, hud, sx, sy, c.slot_status[hand])
            continue
        item = c.inventory[hand]
        if item_gfx is not None:
            icon = item_icon(item_gfx, items, item) if item and items else item_gfx.icons[EMPTY_HAND_ICONS[hand]]
            _blit(buf, icon, sx + 8, sy)
        if layout.get("cooldown_sweep") and _cooldown_sweep(buf, c, hand, sx, sy, items, item, hand_ok):
            continue                                   # (enhanced graphics: the hand's rest as a sweep)
        if c.disabled_slots & (1 << hand) or not hand_ok[hand] or c.hp <= 0 or c.flags & 0x0C:
            _blit(buf, hud.slot_grid, sx, sy)

    # Hit points: "HP" and a bar (yellow below a third, red at 0 or less)
    hx, hy = bx + HP_DX, by + HP_DY
    if layout.get("hp_centre"):                        # (enhanced graphics: no "HP" beside it)
        hx = bx + (BOX_W - (HP_W + 3)) // 2 + 1
    if layout.get("hp_label", True):
        hud.font6.draw(buf, "HP", hx - 13, hy - 1, BLACK)
    cur, top = c.hp + 10, c.hp_max + 10
    colour = YELLOW if top // 3 > cur else DARK_GREEN
    if cur <= 10:
        colour = DARK_RED
    draw_box(buf, hx - 1, hy - 1, HP_W + 3, HP_H + 2, FRAME_DARK, FRAME_LIGHT, None, key="ui/hud/hp_frame")
    w, h = HP_W + 2 - 1, HP_H - 1
    if top > 0:
        e = max(0, min(cur, top))
        t = (e * w) // top
        if not t and e:
            t = 1
        if t:
            _fill(buf, hx, hy, hx + t - 1, hy + h, colour)
        if t < w:
            _fill(buf, hx + t, hy, hx + w - 1, hy + h, BAR_BACK)

    # Damage just taken: the red splat with the number on it, kept inside
    # the box like the original.
    if c.damage_taken > 0:
        _blit_clipped(buf, hud.red_splat, bx + SPLAT_DX, by + SPLAT_DY, bx, by, bx + 64, by + 50)
        text = str(c.damage_taken)
        hud.font6.draw(buf, text, bx + 34 - len(text) * 3, by + 42, WHITE,
                       centre=(bx + SPLAT_DX, hud.red_splat.width))


_SLOT_TEXT = {-1: ("MISS",), -2: ("HACK",), -3: ("CAN'T", "REACH"), -4: ("NO", "AMMO"), -5: ("BASH",)}


def draw_slot_status(buf, hud: HudGraphics, x: int, y: int, status: int) -> None:
    """What a hand just did, shown on its slot while it rests: a green
    splat with MISS, HACK or the damage done, or a warning box saying
    CAN'T REACH or NO AMMO. (gui_drawWeaponSlotStatus)"""
    if status > -3 or status == -5:              # (EOB2's BASH: a green splat, as HACK)
        _blit_clipped(buf, hud.green_splat, x - 1, y, 0, 0, 320, 200)
    else:
        draw_box(buf, x, y, 31, 16, WARN_LIGHT, WARN_DARK, WARN_FILL)
    lines = _SLOT_TEXT.get(status, (str(status),))
    first = lines[0]
    if len(lines) == 2:
        hud.font6.draw(buf, first, x + 16 - len(first) * 3, y + 2, WHITE, centre=(x, 32))
        hud.font6.draw(buf, lines[1], x + 16 - len(first) * 3, y + 9, WHITE, centre=(x, 32))
    else:
        hud.font6.draw(buf, first, x + 16 - len(first) * 3, y + 5, WHITE, centre=(x, 32))


def _blit_clipped(buf, shape: Shape, x, y, x1, y1, x2, y2) -> None:
    """Draw a shape (colour 0 see-through) inside the rectangle x1,y1-x2,y2."""
    rec = _recording(buf)
    if rec:
        rec.shape(shape, x, y, clip=(x1, y1, x2, y2))
    for r in range(shape.height):
        yy = y + r
        if not y1 <= yy < y2:
            continue
        row = shape.pixels[r * shape.width:(r + 1) * shape.width]
        for col, p in enumerate(row):
            if p and x1 <= x + col < x2:
                buf[yy * 320 + x + col] = p


ROW_SELECT_COLOUR = 60        # a dim yellow, the same in every level's palette
ROW_SELECT = (183, -1, 137, 52)   # the frame round a row of boxes (x, y from the row's top, w, h)


# (our addition) The controller's face buttons, as small symbols on the hands
# they use: Xbox letters or PlayStation shapes on a disc, 7x7 pixels
# ("ui/hud/button_xbox_a" ... "ui/hud/button_playstation_y" in the enhanced
# graphics - _y is the top button, the triangle).
_BUTTON_DISC = ("..###..", ".#####.", "#######", "#######", "#######", ".#####.", "..###..")
_BUTTON_MARKS = {
    "xbox": {"a": (".o.", "o.o", "ooo", "o.o", "o.o"), "b": ("oo.", "o.o", "oo.", "o.o", "oo."),
             "x": ("o.o", "o.o", ".o.", "o.o", "o.o"), "y": ("o.o", "o.o", ".o.", ".o.", ".o.")},
    "playstation": {"a": ("o...o", ".o.o.", "..o..", ".o.o.", "o...o"),       # cross
                    "b": (".ooo.", "o...o", "o...o", "o...o", ".ooo."),       # circle
                    "x": ("ooooo", "o...o", "o...o", "o...o", "ooooo"),       # square
                    "y": ("..o..", "..o..", ".o.o.", ".o.o.", "ooooo")},      # triangle
}
# (disc, mark): Xbox - a disc in the button's colour, its letter dark (white on
# the blue); PlayStation - a dark disc, the shape in its colour.
_BUTTON_COLOURS = {"xbox": {"a": (4, BLACK), "b": (6, BLACK), "x": (10, WHITE), "y": (5, BLACK)},
                   "playstation": {"a": (BLACK, 9), "b": (BLACK, 6), "x": (BLACK, 1), "y": (BLACK, 4)}}
BUTTON_AT = (24, 0)                     # in a hand's box: its top right corner


def button_pixels(style: str, button: str):
    """A button symbol's 7x7 picture: (palette indices, mask)."""
    mark = _BUTTON_MARKS[style][button]
    disc, colour = _BUTTON_COLOURS[style][button]
    off = (7 - len(mark[0])) // 2
    pixels, mask = bytearray(), bytearray()
    for y, row in enumerate(_BUTTON_DISC):
        for x, ch in enumerate(row):
            my, mx = y - 1, x - off
            lit = 0 <= my < 5 and 0 <= mx < len(mark[0]) and mark[my][mx] == "o"
            pixels.append(colour if lit else disc)
            mask.append(1 if ch == "#" or lit else 0)
    return bytes(pixels), bytes(mask)


def draw_button(buf: bytearray, style: str, button: str, x: int, y: int) -> None:
    """One face button's symbol with its corner at (x, y)."""
    if style not in _BUTTON_MARKS or button not in _BUTTON_MARKS[style]:
        return
    pixels, mask = button_pixels(style, button)
    rec = _recording(buf)
    if rec:
        rec.image(f"ui/hud/button_{style}_{button}", 7, 7, pixels, x, y, alpha=mask)
    for i, m in enumerate(mask):
        if m:
            px, py = x + i % 7, y + i // 7
            if 0 <= px < 320 and 0 <= py < 200:
                buf[py * 320 + px] = pixels[i]


def draw_hand_buttons(buf: bytearray, style: str, buttons: dict) -> None:
    """The symbols on the hands of the controller's row: {(character, hand): button}."""
    for (ci, hand), button in buttons.items():
        sx, sy = BOX_X[ci & 1] + SLOT_DX, BOX_Y[ci >> 1] + SLOT_DY[hand]
        draw_button(buf, style, button, sx + BUTTON_AT[0], sy + BUTTON_AT[1])


def draw_row_select(buf: bytearray, row: int, colour: int = ROW_SELECT_COLOUR) -> None:
    """The controller's chosen row of characters: a frame round both boxes.
    (our addition; "ui/hud/row_select" in the enhanced graphics). In the
    wide layout, where the two boxes sit on opposite sides of the screen, a
    frame on each box's edge ("ui/hud/box_select")."""
    if layout.get("wide"):
        for bx in BOX_X:
            _frame(buf, (bx, BOX_Y[row], 64, 50), colour, "ui/hud/box_select")
        return
    x, dy, w, h = ROW_SELECT
    y = BOX_Y[row] + dy
    rec = _recording(buf)
    if rec:
        mask = bytes(1 if xx in (0, w - 1) or yy in (0, h - 1) else 0 for yy in range(h) for xx in range(w))
        rec.image("ui/hud/row_select", w, h, bytes([colour]) * (w * h), x, y, alpha=mask)
        rec.target = None
    _hline(buf, x, x + w - 1, y, colour)
    _hline(buf, x, x + w - 1, y + h - 1, colour)
    _vline(buf, x, y, y + h - 1, colour)
    _vline(buf, x + w - 1, y, y + h - 1, colour)
    if rec:
        rec.target = buf


def draw_target_select(buf, ci: int, colour=None) -> None:
    """(our addition) One character chosen (a spell's target, the camp's
    "which mage?"): a double frame on their box - the outer in `colour`
    (yellow), the inner white, to stand out ("ui/hud/box_select",
    "ui/hud/box_select_inner")."""
    x, y = BOX_X[ci & 1], BOX_Y[ci >> 1]
    _frame(buf, (x, y, 64, 50), YELLOW if colour is None else colour, "ui/hud/box_select")
    _frame(buf, (x + 1, y + 1, 62, 48), WHITE, "ui/hud/box_select_inner")


def _frame(buf, rect, colour, key) -> None:
    """A one-pixel frame (x, y, w, h); one picture `key` in the enhanced graphics."""
    x, y, w, h = rect
    rec = _recording(buf)
    if rec:
        mask = bytes(1 if xx in (0, w - 1) or yy in (0, h - 1) else 0 for yy in range(h) for xx in range(w))
        rec.image(key, w, h, bytes([colour]) * (w * h), x, y, alpha=mask)
        rec.target = None
    _hline(buf, x, x + w - 1, y, colour)
    _hline(buf, x, x + w - 1, y + h - 1, colour)
    _vline(buf, x, y, y + h - 1, colour)
    _vline(buf, x + w - 1, y, y + h - 1, colour)
    if rec:
        rec.target = buf


SLOT_SELECT_COLOUR = YELLOW


def draw_slot_select(buf: bytearray, rect, colour: int = SLOT_SELECT_COLOUR) -> None:
    """The controller's chosen inventory slot: a yellow frame round it.
    (our addition; "ui/hud/slot_select" in the enhanced graphics)"""
    x, y, w, h = rect
    rec = _recording(buf)
    if rec:
        mask = bytes(1 if xx in (0, w - 1) or yy in (0, h - 1) else 0 for yy in range(h) for xx in range(w))
        rec.image("ui/hud/slot_select", w, h, bytes([colour]) * (w * h), x, y, alpha=mask)
        rec.target = None
    _hline(buf, x, x + w - 1, y, colour)
    _hline(buf, x, x + w - 1, y + h - 1, colour)
    _vline(buf, x, y, y + h - 1, colour)
    _vline(buf, x + w - 1, y, y + h - 1, colour)
    if rec:
        rec.target = buf


def draw_party(buf: bytearray, hud: HudGraphics, party, items, item_gfx,
               swapping: int | None = None, hand_ok=None) -> None:
    """All the boxes. `swapping`: the character whose name shows
    "Swapping" right now; `hand_ok(i)` -> (bool, bool) for usable hands."""
    for i in range(5, -1, -1):        # same order as the original
        if i < len(party):
            draw_character_box(buf, hud, i, party[i], items, item_gfx, swapping == i,
                               hand_ok(i) if hand_ok else (True, True))


# --- Letters and notes ----------------------------------------------------------------

PARCHMENT_BOX = (0, 0, 176, 175)
PARCHMENT_TEXT = (8, 4, 160, 156)      # screen area 12 of the original
PARCHMENT_OK = (139, 162, 31, 9)


def wrap_text(text: str, width: int) -> list[str]:
    """Like wrap(), but keeps the text's own line breaks and indents."""
    out = []
    for para in text.split("\n"):
        indent = " " * (len(para) - len(para.lstrip(" ")))
        lines = wrap(indent.replace(" ", "\x00") + para.strip(), width) or [""]
        out += [l.replace("\x00", " ") for l in lines]
    return out


PARCHMENT_CHAR_W, PARCHMENT_LINE_H = 6, 6     # FONT6 (its cells include the spacing)


LETTER_FONT = None                     # (the letter's font, kept for parchment_pages: our addition)


def parchment_pages(text: str) -> list[list[str]]:
    """Split a letter into pages that fit the text area. (Our addition: with
    the enhanced graphics' narrower font, lines as long as it fits.)"""
    tx, ty, tw, th = PARCHMENT_TEXT
    if TEXT_WIDTH is not None and LETTER_FONT is not None and TEXT_WIDTH(LETTER_FONT, "M") is not None:
        lines = wrap_text_to(text, tw, lambda t: text_width(LETTER_FONT, t))
    else:
        lines = wrap_text(text, tw // PARCHMENT_CHAR_W)
    per_page = th // PARCHMENT_LINE_H
    return [lines[i:i + per_page] for i in range(0, len(lines), per_page)] or [[]]


def wrap_text_to(text: str, room: int, width) -> list[str]:
    """(our addition) wrap_text by measured widths: width(line) <= room."""
    out = []
    for para in text.split("\n"):
        indent = para[:len(para) - len(para.lstrip(" "))]
        line = indent
        for word in para.split():
            trial = f"{line} {word}" if line.strip() else line + word
            if line.strip() and width(trial) > room:
                out.append(line)
                line = word
            else:
                line = trial
        out.append(line)
    return out


def draw_parchment(buf: bytearray, hud: HudGraphics, text: str, page: int = 0) -> None:
    """A letter or note over the view and the arrows, a page at a time,
    with MORE on the button (displayParchment)."""
    x, y, w, h = PARCHMENT_BOX
    draw_box(buf, x, y, w, h, key="stone")
    tx, ty, tw, th = PARCHMENT_TEXT
    global LETTER_FONT
    LETTER_FONT = hud.font6
    pages = parchment_pages(text)
    page = max(0, min(page, len(pages) - 1))
    for i, line in enumerate(pages[page]):
        _letter_line(buf, hud.font6, line, tx, ty + i * PARCHMENT_LINE_H, tw)
    label = "MORE"            # EOB1's "OK" string is MORE too (_okStrings)
    bx, by, bw, bh = PARCHMENT_OK
    draw_box(buf, bx, by, bw, bh, key="stone")
    hud.font6.draw(buf, label, bx + bw // 2 - hud.font6.text_width(label) // 2, by + 2, WHITE)



def _letter_line(buf, f, line, x, y, room) -> None:
    long_line(buf, f, line, x, y, room, WHITE)


def long_line(buf, f, line, x, y, room, colour=WHITE, shaded=False) -> None:
    """A line of text in `room` pixels. (Our addition: one with more letters
    than the original's font fits - the enhanced graphics' font is narrower:
    wrap_room - is noted whole, cut only at the box's edge; its original-font
    pixels are cut where those letters stop.) `shaded`: _shaded_text's."""
    rec = _recording(buf)
    if rec is None or len(line) * f.width <= room:
        (_shaded_text if shaded else lambda b, ff, t, xx, yy, c: ff.draw(b, t, xx, yy, c))(buf, f, line, x, y, colour)
        return
    passes = [(dx, dy, BLACK, (dx, dy)) for dx, dy in ((-1, 0), (0, 1), (-1, 1))] if shaded else []
    for dx, dy, c, sh in passes + [(0, 0, colour, None)]:
        lx, ly = x + dx, y + dy
        cut = (lx, ly, lx + (room // f.width) * f.width, ly + f.height)
        rec.ops.append(("text", f, line, lx, ly, c, None, None, None, 0.0, sh,
                        (lx, ly, lx + room, ly + f.height), [(line, lx, cut)]))
    saved, rec.target = rec.target, None
    try:
        for dx, dy, c, sh in passes + [(0, 0, colour, None)]:
            f.draw(buf, line, x + dx, y + dy, c, max_width=room, shadow=sh)
    finally:
        rec.target = saved


def wrap_room(text: str, chars: int, font) -> list[str]:
    """(our addition) wrap(text, chars) - or, with the enhanced graphics'
    TrueType font, as many words as fit the same room in pixels."""
    if font is None or TEXT_WIDTH is None or TEXT_WIDTH(font, "M") is None:
        return wrap(text, chars)
    room = chars * font.width
    return [l for l in wrap_text_to(text, room, lambda t: text_width(font, t))] if text.strip() else []


_COMPASS_POS = ((0x70, 0x7F), (0x4D, 0x9A), (0x95, 0x9A))


def draw_compass(buf: bytearray, hud: HudGraphics, facing: int) -> None:
    """The compass below the view: the needle and the two side letters."""
    for piece, (x, y) in enumerate(_COMPASS_POS):
        _blit(buf, hud.compass[piece * 4 + facing], x, y)


def wrap(text: str, width: int) -> list[str]:
    """Break a message into lines of at most `width` characters, at spaces."""
    out, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > width:
            out.append(line)
            line = word
        else:
            line = f"{line} {word}" if line else word
        while len(line) > width:
            out.append(line[:width])
            line = line[width:]
    if line:
        out.append(line)
    return out


def split_colour(message: str) -> tuple[str, int]:
    """Messages may start with the original's colour code (0x06, colour);
    returns the plain text and its colour (white by default)."""
    colour = WHITE
    if len(message) >= 2 and message[0] == "\x06":
        colour = ord(message[1])
    out, i = [], 0
    while i < len(message):
        if message[i] == "\x06":
            i += 2
            continue
        out.append(message[i])
        i += 1
    return "".join(out), colour


def strip_codes(message: str) -> str:
    return split_colour(message)[0]


def draw_messages(buf: bytearray, hud: HudGraphics, messages: list[str]) -> None:
    """The latest messages in the message window (three lines, white text
    on the play screen's black unless the message says otherwise),
    wrapped like the original."""
    per_line = MESSAGE_W // hud.font6.width
    lines = []
    for m in messages[-MESSAGE_LINES:]:
        text, colour = split_colour(m)
        lines += [(l, colour) for l in wrap(text, per_line)]
    for i, (text, colour) in enumerate(lines[-MESSAGE_LINES:]):
        hud.font6.draw(buf, text, MESSAGE_X, MESSAGE_Y + i * 6, colour)


# --- The inventory screen -------------------------------------------------------------

def _shaded_text(buf, font, text, x, y, colour, shadow=BLACK):
    """Text with a shadow down and to the left (printShadedText)."""
    for dx, dy in ((-1, 0), (0, 1), (-1, 1)):
        font.draw(buf, text, x + dx, y + dy, shadow, shadow=(dx, dy))   # (tagged: see hires.SHADOW_PX)
    font.draw(buf, text, x, y, colour)


def _bar(buf, x, y, w, h, cur, top, colour):
    """A framed horizontal bar (gui_drawHorizontalBarGraph)."""
    draw_box(buf, x - 1, y - 1, w + 3, h + 2, FRAME_DARK, FRAME_LIGHT, None)
    w, h = w + 2 - 1, h - 1
    if top < 1:
        return
    e = max(0, min(cur, top))
    t = (e * w) // top
    if not t and e:
        t = 1
    if t:
        _fill(buf, x, y, x + t - 1, y + h, colour)
    if t < w:
        _fill(buf, x + t, y, x + w - 1, y + h, BAR_BACK)


def _face(buf, hud, c, x, y):
    if c.hp <= -10:
        _blit(buf, hud.dead_face, x, y)
        return
    face = character_face(hud, c)
    if face:
        _paste(buf, face.pixels, x, y, 32, 32, (face.key,) + tuple(face.alt_keys))
    if c.hp < 1:
        _blit(buf, hud.disabled_face, x, y)


PLAIN_PAGE = ((179, 36, 271, 165), (272, 51, 300, 165), (301, 51, 318, 147))   # stats / gambits: filled

# (our addition) How wide text comes out, in the original's pixels: set by the
# enhanced graphics to the TrueType font's widths (hires.Compositor.text_width),
# so NPCs' conversations can wrap to them; None = the original's fixed widths.
TEXT_WIDTH = None


def text_width(font, text: str) -> float:
    w = TEXT_WIDTH(font, text) if TEXT_WIDTH is not None and font is not None else None
    return w if w is not None else len(text) * (font.width if font is not None else 6)

# The wide layout's inventory picture puts the backpack's slots a pixel up and left of the
# original's; its quiver box is empty (the original's has the arrows painted in).
WIDE_GRID_NUDGE = (-1, -1)
WIDE_FACE_NUDGE = (-1.5, 0)            # (and its portrait's opening a pixel and a half left)
ICON_ARROWS = 16


def _page_header(buf, hud, c, plain: bool = False):
    """Background, portrait, name and the hit point / food bars. `plain`:
    the stats and gambits pages' background, the item slots filled over.
    (our addition, the wide layout: the page's own pictures,
    ui/layout/inventory and ui/layout/stats, if there are any)"""
    rec = _recording(buf)
    for r in range(168):                       # INVENT.CPS's right part, as is
        buf[r * 320 + 176:r * 320 + 320] = hud.invent[r * 320 + 176:r * 320 + 320]
    wide = layout.get("wide")
    if plain:
        for x1, y1, x2, y2 in PLAIN_PAGE:
            for y in range(y1, y2 + 1):
                buf[y * 320 + x1:y * 320 + x2 + 1] = bytes([SFILL]) * (x2 - x1 + 1)
    if rec:
        page = b"".join(bytes(buf[r * 320 + 176:r * 320 + 320]) for r in range(168))
        if plain and wide:
            keys = ("ui/layout/stats",)
        elif plain:
            keys = None
        else:
            keys = (("ui/layout/inventory",) if wide else ()) + (("ui/sheets/INVENT_CPS", (176, 0, 144, 168)),)
        if keys is None:                       # (the sheet, then its slots filled over, as drawn)
            rec.image((("ui/sheets/INVENT_CPS", (176, 0, 144, 168)),), 144, 168,
                      b"".join(hud.invent[r * 320 + 176:r * 320 + 320] for r in range(168)), 176, 0, alpha=True)
            for x1, y1, x2, y2 in PLAIN_PAGE:
                rec.fill(x1, y1, x2, y2, SFILL)
        else:
            rec.image(keys, 144, 168, page, 176, 0, alpha=True)
    n = len(rec.ops) if rec else 0
    _face(buf, hud, c, *INV_FACE)
    if rec and wide:                           # (the portrait and what's over it, moved together)
        rec.ops[n:] = [op[:7] + (("nudge",) + WIDE_FACE_NUDGE,) if op[0] == "image" and op[7] is None else op
                       for op in rec.ops[n:]]
    _shaded_text(buf, hud.font6, c.name, *INV_NAME, LIGHT_RED if c.flags & 6 else WHITE)
    cur, top = c.hp + 10, c.hp_max + 10
    colour = DARK_RED if cur <= 10 else (YELLOW if top // 3 > cur else DARK_GREEN)
    _bar(buf, *INV_HP_BAR, cur, top, colour)
    food_col = DARK_RED if c.food < 20 else (YELLOW if c.food < 33 else DARK_GREEN)
    _bar(buf, *INV_FOOD_BAR, c.food, 100, food_col)


def draw_inventory_page(buf, hud, c, items, item_gfx, quiver_count: int) -> None:
    """Page 1: everything the character carries."""
    _page_header(buf, hud, c)
    status = None
    if c.hp <= -10:
        status = STATUS_DEAD
    elif c.hp < 1:
        status = STATUS_UNCONSCIOUS
    elif c.flags & 2:
        status = STATUS_POISONED
    elif c.flags & 4:
        status = STATUS_PARALYZED
    if status:
        _shaded_text(buf, hud.font6, status[0], status[1], 158, LIGHT_RED)
    if item_gfx is not None:
        for slot in range(27):
            item = c.inventory[slot]
            if slot == 16 or not item:
                continue
            x, y = INV_SLOT_X[slot], INV_SLOT_Y[slot]
            if slot in (25, 26):               # rings sit in smaller boxes
                x, y = x - 4, y - 4
            if layout.get("wide") and 2 <= slot <= 15:
                x, y = x + WIDE_GRID_NUDGE[0], y + WIDE_GRID_NUDGE[1]
            _blit(buf, item_icon(item_gfx, items, item), x, y)
    # The quiver shows how many missiles it holds.
    x, y = INV_SLOT_X[16], INV_SLOT_Y[16]
    if layout.get("wide") and item_gfx is not None and len(item_gfx.icons) > ICON_ARROWS:
        _blit(buf, item_gfx.icons[ICON_ARROWS], x, y)     # (the wide layout's picture has none)
    draw_box(buf, x - 1, y - 1, 18, 18, FRAME_LIGHT, FRAME_DARK, None)
    _fill(buf, x + 2, y + 9, x + 14, y + 13, BLACK)
    hud.font6.draw(buf, str(quiver_count), x + (8 if quiver_count < 10 else 2), 65, WHITE)


def draw_stats_page(buf, hud, c, dpt=None) -> None:
    """Page 2: class, alignment, race, ability scores, armour class,
    experience and levels (gui_drawCharacterStatsPage). (Our addition: under
    the armour class, `dpt` - the damage a turn, (least, most) or None:
    actions.damage_per_turn.)"""
    from party import ALIGNMENT_NAMES, CLASS_NAMES, CLASS_TYPES, RACE_SEX_NAMES
    _page_header(buf, hud, c, plain=True)
    f = hud.font6

    def text(s, x, y, col):
        f.draw(buf, s, x, y, col, None if layout.get("wide") else SFILL)

    _shaded_text(buf, f, "CHARACTER INFO", 183, 42, WHITE)
    text(CLASS_NAMES[c.cls] if c.cls < len(CLASS_NAMES) else "?", 183, 55, BLACK)
    text(ALIGNMENT_NAMES[c.alignment] if c.alignment < len(ALIGNMENT_NAMES) else "?", 183, 62, BLACK)
    text(RACE_SEX_NAMES[c.race_sex] if c.race_sex < len(RACE_SEX_NAMES) else "?", 183, 69, BLACK)
    strength = c.strength_text() if c.strength_ext else str(c.strength)
    values = (strength, c.intelligence, c.wisdom, c.dexterity, c.constitution, c.charisma)
    for i in range(3):
        text(_STAT_NAMES[i], 183, 82 + i * 7, BLACK)
        text(_STAT_NAMES[3 + i], 183, 103 + i * 7, BLACK)
        text(str(values[i]), 275, 82 + i * 7, WHITE)
        text(str(values[3 + i]), 275, 103 + i * 7, WHITE)
    text("ARMOR CLASS", 183, 124, BLACK)
    text(str(c.armor_class), 275, 124, WHITE)
    text("DMG PER TURN", 183, 131, BLACK)
    text("N/A" if dpt is None else f"{dpt[0]}-{dpt[1]}", 275, 131, WHITE)
    text("EXP", 239, 138, BLACK)
    text("LVL", 278, 138, BLACK)
    for i, t in enumerate(CLASS_TYPES[c.cls]):
        if t < 0:
            continue
        y = 145 + i * 7
        text(_CLASS_TYPE_NAMES[t], 180, y, BLACK)
        exp, lvl = str(c.experience[i]), str(c.levels[i])
        text(exp, 251 - f.text_width(exp) // 2, y, WHITE)
        text(lvl, 286 - f.text_width(lvl) // 2, y, WHITE)


# --- Gambits: the inventory's third page (our addition, see gambits.py) -----------------

GAMBIT_TOGGLE = (236, 41, 30, 9)        # ON / OFF
GAMBIT_ALL = (181, 151, 46, 9)          # the whole party: ALL OFF / ALL ON (under the gambits)
GAMBIT_ROW_Y, GAMBIT_ROW_DY = 54, 16    # first gambit's line, between gambits
GAMBIT_COND_X, GAMBIT_ACTION_X = 189, 195
GAMBIT_RIGHT = 300                      # (the arrows' column is to the right)
GAMBIT_ARROWS = ((306, 54), (306, 141))  # scroll up / down (5x3 arrowheads)
GAMBIT_PICK_Y, GAMBIT_PICK_DY = 54, 7
GAMBIT_BACK = (181, 151, 30, 9)


def _arrowhead(buf, x, y, up, colour=WHITE):
    for i in range(3):
        row = i if up else 2 - i
        _fill(buf, x + 2 - row, y + i, x + 2 + row, y + i, colour)


def gambit_field_rect(sheet, field: int, c=None):
    """Where a field of the gambit page is (x, y, w, h), or None if not shown."""
    if field == 0:
        return GAMBIT_TOGGLE
    if c is not None and field >= sheet.all_field(c):
        return GAMBIT_ALL
    k = (field - 1) // 2
    row = k - sheet.top
    if not 0 <= row < 6:
        return None
    y = GAMBIT_ROW_Y + row * GAMBIT_ROW_DY + (0 if field % 2 else 7)
    x = GAMBIT_COND_X if field % 2 else GAMBIT_ACTION_X
    return x - 1, y - 1, GAMBIT_RIGHT - x + 1, 8


def gambit_hit(sheet, c, x: int, y: int):
    """What a click on the gambit page hits: ("toggle",), ("field", n),
    ("pick", line), ("back",), ("up",), ("down",) - or None."""
    import gambits as G

    def inside(r):
        rx, ry, rw, rh = r
        return rx <= x < rx + rw and ry <= y < ry + rh
    for i, (ax, ay) in enumerate(GAMBIT_ARROWS):
        if inside((ax - 3, ay - 3, 11, 9)):
            return ("up",) if i == 0 else ("down",)
    if sheet.picking is not None:
        if inside(GAMBIT_BACK):
            return ("back",)
        n = len(sheet.options(sheet.picking[1], c))
        for row in range(G.PICK_ROWS):
            line = sheet.pick_top + row
            if line < n and inside((181, GAMBIT_PICK_Y + row * GAMBIT_PICK_DY - 1, GAMBIT_RIGHT - 180, 7)):
                return ("pick", line)
        return None
    if inside(GAMBIT_TOGGLE):
        return ("toggle",)
    if inside(GAMBIT_ALL):
        return ("all",)
    for f in range(1, sheet.fields(c)):
        r = gambit_field_rect(sheet, f)
        if r is not None and inside(r):
            return ("field", f)
    return None


def draw_gambits_page(buf, hud, c, sheet, party_on=True) -> None:
    """Page 3 (our addition): the character's gambits, condition over
    action, the chosen field highlighted; or a list to choose one from."""
    import gambits as G
    _page_header(buf, hud, c, plain=True)               # (as the stats page)
    f = hud.font6
    wide = layout.get("wide")

    def text(s, x, y, col, back=SFILL):
        f.draw(buf, s, x, y, col, None if wide and back == SFILL else back)

    def field(s, x, y, chosen, col=BLACK):
        if chosen:
            _fill(buf, x - 1, y - 1, x + f.text_width(s), y + 5, DARK_BLUE)
            text(s, x, y, WHITE, DARK_BLUE)
        else:
            text(s, x, y, col)

    gs = G.gambits_of(c)
    n = G.slots(c)
    if sheet.picking is not None:
        k, what = sheet.picking
        _shaded_text(buf, f, G.S_CONDITION if what == "cond" else G.S_ACTION, 183, 42, WHITE)
        text(str(k + 1), 251, 42, WHITE)
        opts = sheet.options(what, c)
        for row in range(G.PICK_ROWS):
            line = sheet.pick_top + row
            if line >= len(opts):
                break
            field(opts[line][1], 183, GAMBIT_PICK_Y + row * GAMBIT_PICK_DY, line == sheet.pick)
        if sheet.pick_top > 0:
            _arrowhead(buf, *GAMBIT_ARROWS[0], True)
        if sheet.pick_top + G.PICK_ROWS < len(opts):
            _arrowhead(buf, *GAMBIT_ARROWS[1], False)
        draw_box(buf, *GAMBIT_BACK, key="stone")
        f.draw(buf, G.S_BACK, GAMBIT_BACK[0] + 3, GAMBIT_BACK[1] + 2, WHITE)
        return
    _shaded_text(buf, f, G.S_TITLE, 183, 42, WHITE)
    on = getattr(c, "gambits_on", True)
    tx, ty, tw, th = GAMBIT_TOGGLE
    stone(buf, tx, ty, tw, th, lambda: draw_box(
        buf, tx, ty, tw, th, *((FRAME_LIGHT, FRAME_DARK, DARK_BLUE) if sheet.cursor == 0 else (FRAME_LIGHT, FRAME_DARK, FILL))),
        pressed=sheet.cursor == 0)
    label = G.S_ON if on else G.S_OFF
    f.draw(buf, label, tx + (tw - f.text_width(label)) // 2, ty + 2, WHITE if on else LIGHT_RED)
    # (the whole party's switch: what a press does)
    ax, ay, aw, ah = GAMBIT_ALL
    chosen = sheet.cursor >= sheet.all_field(c)
    stone(buf, ax, ay, aw, ah, lambda: draw_box(
        buf, ax, ay, aw, ah, FRAME_LIGHT, FRAME_DARK, DARK_BLUE if chosen else FILL), pressed=chosen)
    label = G.S_ALL_OFF if party_on else G.S_ALL_ON
    f.draw(buf, label, ax + (aw - f.text_width(label)) // 2, ay + 2, WHITE)
    if n == 0:
        text(G.S_NO_SLOTS, 183, GAMBIT_ROW_Y, BLACK)
        return
    for row in range(G.ROWS_SHOWN):
        k = sheet.top + row
        if k >= n:
            break
        y = GAMBIT_ROW_Y + row * GAMBIT_ROW_DY
        cond, action = gs[k]
        text(str(k + 1), 181 if k < 9 else 179, y, WHITE)
        field(G.CONDITION_NAMES.get(cond, G.S_EMPTY), GAMBIT_COND_X, y, sheet.cursor == 2 * k + 1)
        field(G.ACTION_NAMES.get(action, G.S_EMPTY), GAMBIT_ACTION_X, y + 7, sheet.cursor == 2 * k + 2)
    if sheet.top > 0:
        _arrowhead(buf, *GAMBIT_ARROWS[0], True)
    if sheet.top + G.ROWS_SHOWN < n:
        _arrowhead(buf, *GAMBIT_ARROWS[1], False)


# --- The spellbook -------------------------------------------------------------------

CAST_ABORT_BUTTON = (68, 168, 78, 10)  # "abort" while choosing a target


def book_layout() -> dict:
    """(trilogy build, E5) The spellbook's places - the game's T.BOOK_COORDS:
    tabs, list box, lines, ABORT (EOB2: a box), EOB2's list-scroll button, the
    resting grid, and (our addition) "area", the cooldown's box."""
    from games import T
    return T.BOOK_COORDS


_BOOK_NAMES = {"BOOK_TAB": "tab", "BOOK_LIST": "list", "BOOK_ABORT": "abort_text", "BOOK_TAB_BUTTONS": "tab_buttons",
               "BOOK_LINE_BUTTONS": "line_buttons", "BOOK_ABORT_BUTTON": "abort_button", "BOOK_AREA": "area",
               "BOOK_SCROLL_BUTTON": "scroll_button"}


def __getattr__(name):
    """The old BOOK_* names, for the game selected."""
    if name in _BOOK_NAMES:
        v = book_layout()[_BOOK_NAMES[name]]
        return list(v) if name.endswith("_BUTTONS") else v
    raise AttributeError(f"module 'hud' has no attribute {name!r}")


def draw_spellbook(buf: bytearray, hud: HudGraphics, book, slots: list, disabled: bool,
                   names, caster=None, pad_button=None) -> None:
    """The open spellbook below the view (gui_drawSpellbook): level tabs,
    the memorised spells of the chosen level, ABORT SPELL. `slots` is the
    caster's mage or cleric slot list, `names` the spell names for it."""
    from games import T
    L = book_layout()
    tx, ty, tw, th = L["tab"]
    ox, oy = L["tab_text"]
    # (our addition) the enhanced look: the book in stone as the camp's menus, the chosen line red
    in_stone = _recording(buf) is not None and bool(layout.get("cooldown_sweep"))

    def box(x, y, w, h, *cols, pressed=False):
        if in_stone:
            stone(buf, x, y, w, h, lambda: draw_box(buf, x, y, w, h, *cols), pressed=pressed)
        else:
            draw_box(buf, x, y, w, h, *cols)

    for i in range(T.BOOK_PAGES):
        cols = (FRAME_LIGHT, FRAME_DARK, FILL) if i == book.level else (TAB_LIGHT, TAB_DARK, TAB_FILL)
        box(i * tw + tx, ty, tw, th, *cols, pressed=i != book.level)
        hud.font6.draw(buf, T.BOOK_TAB_NAMES[i], i * tw + tx + ox, ty + oy,
                       (LIGHT_RED if i == book.level else WHITE) if in_stone else BLACK)
    box(*L["list"])
    for b in (L["abort_box"], L["scroll_box"]):      # (EOB2: ABORT and the list's scroll button are boxes)
        if b is not None:
            box(*b, FRAME_LIGHT, FRAME_DARK, FILL)
    line_x, line_y, line_h = L["line"]
    font = hud.font6
    base = book.level * 10 + book.offset
    button_at = None                                 # (our addition) where the controller's symbol goes
    for i in range(7):
        d = slots[base + i] if base + i < len(slots) else -1
        shows_spell = d >= 0 and i < 6 and book.offset + i < 9
        y = line_y + line_h * i
        if shows_spell:
            text = names[d] if 0 <= d < len(names) else ""     # (an entry past the list: empty)
            if in_stone and text:
                font.draw(buf, text, line_x, y, LIGHT_RED if book.selected == i else WHITE)
                if book.selected == i:
                    button_at = (line_x + font.text_width(text) + 3, y - 1)
            elif book.selected == i and text:
                _fill(buf, line_x, y, line_x + font.text_width(text) - 1, y + 5, DARK_BLUE)
                font.draw(buf, text, line_x, y, WHITE, DARK_BLUE)
                button_at = (line_x + font.text_width(text) + 3, y - 1)
            elif text:
                font.draw(buf, text, line_x, y, WHITE, FILL)
    abort_back = DARK_BLUE if book.selected == 6 else FILL
    ax, ay = L["abort_text"]
    if in_stone:
        font.draw(buf, "ABORT SPELL", ax, ay, LIGHT_RED if book.selected == 6 else WHITE)
    else:
        font.draw(buf, "ABORT SPELL", ax, ay, WHITE, abort_back)
    if book.selected == 6:
        button_at = (ax + font.text_width("ABORT SPELL") + 3, ay - 1)
    if pad_button and button_at:                     # (our addition) the controller's button that works
        style, letter = pad_button                   # the book, beside what it will do: cast or abort
        draw_button(buf, style, letter, *button_at)
    rec = _recording(buf)
    if disabled and caster is not None and rec is not None and layout.get("cooldown_sweep"):
        import rules                                 # (our addition) the cooldown's darkness, not the grey
        rec.cooldown(*L["area"], rules.book_cooldown(caster) or 1.0)
    elif disabled:                                   # resting after a cast
        for gy in L["grid_y"]:
            for gx in L["grid_x"]:
                _blit(buf, hud.slot_grid, gx, gy)
