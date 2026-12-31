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
widescreen.py - The enhanced version's wide layout (our addition).

The game still draws its 320x200 screen (and the enhanced graphics draw
it six times bigger, 1920x1200); this module says where its pieces go on
a 1920x1200 (16:10) screen laid out after the "New UI" design:

    the 3D view in the middle, framed     the party's boxes down the sides
    (slots 0, 2, 4 left; 1, 3, 5 right - the third row only when there's
    a fifth or sixth member); the arrows and CAMP under the view; a
    darkened message box bottom left with a longer history of messages;
    the automap bottom right, with the facing as a letter.

Things that open: the inventory (its own art) over the side of the
screen its character's box is on (left: slots 0, 2, 4; right: 1, 3, 5); the camp's menus over the view; an NPC's conversation box centred
at the bottom; the spellbook bottom right, beside the arrows; letters
over the view.

16:9 is the same screen with CROP_16_9 rows cut off the top and bottom
(nothing moves).

Pictures (in the hi-res folders; all optional - plain colours without):
    ui/layout/background    the whole screen behind everything (1920x1200)
    ui/layout/view_frame    over the view (its size: VIEW_FRAME)
    ui/layout/message_box   over the message box (MESSAGE_BOX)
    ui/layout/map_box       over the automap (MAP_BOX)
    ui/layout/inventory     the inventory page (INVENTORY)
    ui/layout/stats         the stats and gambits pages (INVENTORY)
    ui/layout/npc_box       an NPC conversation's box (stretched to fit)

Pure Python: rectangles and the mapping between screen and game.
"""

from __future__ import annotations

from dataclasses import dataclass

SCREEN_W, SCREEN_H = 1920, 1200
SCALE = 6                             # the enhanced graphics' (the pieces come at this size)
CROP_16_9 = 60                        # rows cut at the top and bottom for 16:9 (1920x1080)
ASPECTS = ("16:10", "16:9")

# --- Where things are (x, y, w, h) on the 1920x1200 screen ---------------------------------
VIEW_FRAME = (430, 60, 1060, 729)
VIEW = (432, 64, 1056, 720)            # the 3D view at 6x (the frame's edges overlap it a little)
BOXES = {0: (118, 60, 312, 246), 2: (118, 304, 312, 246), 4: (118, 547, 312, 246),
         1: (1489, 58, 313, 246), 3: (1489, 301, 313, 246), 5: (1489, 544, 313, 246)}
ARROWS = (754, 789, 412, 222)
CAMP = (866, 1009, 182, 130)
MESSAGE_BOX = (8, 793, 531, 351)
MAP_BOX = (1379, 791, 531, 351)
INVENTORY = (1303, 60, 614, 728)       # (on the right; on the left: inventory_rect)
BOOK = (1172, 806, 630, 330)          # the spellbook at 6x: beside the arrows, a little over the map
NPC_BOX_W = 1060                       # an NPC's box: centred at the bottom, as wide as the view
NPC_BOX_BOTTOM = 1144

# --- The same pieces in the game's 320x200 screen -------------------------------------------
SRC_VIEW = (0, 0, 176, 120)
SRC_BOX = {i: (184 + 72 * (i & 1), 2 + 52 * (i >> 1), 64, 50) for i in range(6)}
SRC_ARROWS = (2, 127, 65, 35)
SRC_CAMP = (288, 176, 32, 24)
SRC_INVENTORY = (176, 0, 144, 168)
SRC_BOOK = (71, 121, 105, 55)
SRC_MENU = (0, 0, 176, 144)            # camp.MENU_AREA: the camp's menus, message boxes
SRC_NPC_BOX = (0, 121, 320, 79)        # npc.BOX: an NPC's (and the defeat message's) box
SRC_WIDE_PICTURE = (0, 0, 320, 121)    # (trilogy build) EOB2: a script's picture across the top
SRC_PARCHMENT = (0, 0, 176, 175)       # hud.PARCHMENT_BOX


def inventory_rect(side: str = "right") -> tuple:
    """The inventory's place: over the right column, or mirrored over the left."""
    x, y, w, h = INVENTORY
    return (x, y, w, h) if side == "right" else (SCREEN_W - x - w, y, w, h)


def npc_box() -> tuple:
    h = round(NPC_BOX_W * SRC_NPC_BOX[3] / SRC_NPC_BOX[2])
    return ((SCREEN_W - NPC_BOX_W) // 2, NPC_BOX_BOTTOM - h, NPC_BOX_W, h)


def fit(src, area) -> tuple:
    """src's (w, h) as big as fits in area, centred: (x, y, w, h)."""
    ax, ay, aw, ah = area
    k = min(aw / src[2], ah / src[3])
    w, h = round(src[2] * k), round(src[3] * k)
    return ax + (aw - w) // 2, ay + (ah - h) // 2, w, h


@dataclass(frozen=True)
class Piece:
    """A piece of the game's screen and where it goes. `layer`: "under"
    pieces come before the frames, "over" ones after (dialogs)."""
    name: str
    src: tuple
    dst: tuple
    layer: str = "under"
    picture: str = "frame"            # "frame": from the game's screen; "boxes": the party drawn apart
    clicks: bool = True               # (the party's boxes while the inventory's open: just to look at)


@dataclass
class State:
    """What's open (from the game; see renderer.WideRenderer)."""
    present: tuple = (True, True, True, True, False, False)
    inventory: bool = False
    inventory_side: str = "right"     # (our addition) the side of the inventory's character's box
    book: bool = False
    book_src: tuple = SRC_BOOK        # (our fix) where the game has it: EOB2's is a little wider and taller
    dialog: str | None = None         # "menu", "npc", "box" (defeat), "view" (a cutscene), "parchment",
                                      # "script_wide" (EOB2: a picture across the top and the box)


def pieces(st: State) -> list:
    """The pieces in drawing order."""
    out = [Piece("view", SRC_VIEW, VIEW)]
    for i in range(6):
        if not st.present[i]:
            continue
        if st.inventory and (i & 1) == (st.inventory_side == "right"):
            continue                          # (the inventory covers that column)
        out.append(Piece(f"box{i}", SRC_BOX[i], BOXES[i], picture="boxes" if st.inventory else "frame",
                         clicks=not st.inventory))
    out += [Piece("arrows", SRC_ARROWS, ARROWS), Piece("camp", SRC_CAMP, CAMP)]
    if st.inventory:
        out.append(Piece("inventory", SRC_INVENTORY, inventory_rect(st.inventory_side), "over"))
    if st.book:
        out.append(Piece("book", st.book_src, BOOK if st.book_src == SRC_BOOK else fit(st.book_src, BOOK), "over"))
    if st.dialog == "menu":
        out.append(Piece("menu", SRC_MENU, fit(SRC_MENU, VIEW), "over"))
    elif st.dialog == "parchment":
        out.append(Piece("parchment", SRC_PARCHMENT, fit(SRC_PARCHMENT, VIEW), "over"))
    elif st.dialog in ("npc", "box"):
        out.append(Piece("npc", SRC_NPC_BOX, npc_box(), "over"))
    elif st.dialog == "script_wide":          # (trilogy build) EOB2: a picture across the top, then the box
        out.append(Piece("picture", SRC_WIDE_PICTURE, fit(SRC_WIDE_PICTURE, VIEW), "over"))
        out.append(Piece("npc", SRC_NPC_BOX, npc_box(), "over"))
    elif st.dialog == "view":                 # (a sequence playing in the view: a portal, the ending)
        out.append(Piece("cutscene", SRC_VIEW, VIEW, "over"))
    return out


def to_game(pos, st: State, crop: int = 0):
    """A screen position (the window's, with `crop` rows cut at the top) ->
    the game's 320x200 coordinate, through whichever piece is on top
    there; None outside them all."""
    return to_game_in(pos, pieces(st), crop)


def to_game_in(pos, pcs: list, crop: int = 0):
    """to_game's rule over a given list of pieces (EOB3's too)."""
    x, y = pos[0], pos[1] + crop
    for p in reversed(pcs):
        dx, dy, dw, dh = p.dst
        if dx <= x < dx + dw and dy <= y < dy + dh:
            if not p.clicks:
                return None
            sx, sy, sw, sh = p.src
            gx = sx + int((x - dx) * sw / dw)
            gy = sy + int((y - dy) * sh / dh)
            return min(sx + sw - 1, gx), min(sy + sh - 1, gy)
    return None


def to_screen(pos, st: State, crop: int = 0):
    """The game's point -> the screen's, through the topmost piece showing it
    (the view's, for anything not shown)."""
    return to_screen_in(pos, pieces(st), crop)


def to_screen_in(pos, pcs: list, crop: int = 0):
    """to_screen's rule over a given list of pieces."""
    for p in reversed(pcs):
        sx, sy, sw, sh = p.src
        if sx <= pos[0] < sx + sw and sy <= pos[1] < sy + sh:
            dx, dy, dw, dh = p.dst
            return (round(dx + (pos[0] - sx) * dw / sw), round(dy + (pos[1] - sy) * dh / sh) - crop)
    return pos[0] * SCALE, pos[1] * SCALE - crop


# --- EOB3 (E3-8b): its 320x200 screen's pieces on the same layout -----------------------------
# (measured from the running game; the camp's menu draws over the view, the spell panel over
# the compass)
SRC3_VIEW = (0, 0, 176, 120)
SRC3_BOX = SRC_BOX
SRC3_COMPASS = (0, 120, 116, 55)
SRC3_ARROWS = (117, 125, 61, 36)          # (step 111: the pad only - no strip under it)
SRC3_INVENTORY = (176, 0, 144, 168)
SRC3_MESSAGE = (0, 176, 288, 24)
SRC3_CAMP = (288, 176, 32, 24)
SRC3_TALK = (0, 119, 320, 81)             # a conversation's words and replies
SRC3_TALK_PICTURE = (16, 6, 144, 98)      # its picture (inside EOB3's own frame)
SRC3_WIDE_PICTURE = (0, 0, 320, 119)      # (a journey's, a scroll's: right across)
TALK_BOX_W = 1384                         # (wider than EOB1/2's NPC box: EOB3's lines are longer)


def talk_box() -> tuple:
    h = round(TALK_BOX_W * SRC3_TALK[3] / SRC3_TALK[2])
    return ((SCREEN_W - TALK_BOX_W) // 2, NPC_BOX_BOTTOM - h, TALK_BOX_W, h)
# where a live click region may be without the whole frame being needed (x0, y0, x1, y1
# inclusive): the view, the party panel whole (the pack slots are live even with the
# inventory shut), the compass / spell panel, the arrows, CAMP
KNOWN3 = [(0, 0, 175, 119), (176, 0, 319, 167), (0, 120, 116, 175), (117, 120, 176, 175), (288, 176, 319, 199)]


@dataclass
class State3:
    """What EOB3 shows (from the host): which party rows are drawn, the inventory open, or
    the whole frame (not the playfield, or something outside the pieces)."""
    rows: tuple = (True, True, False)
    inventory: bool = False
    whole: bool = False
    side: str = "right"          # (our fix) the side of the inventory's character's box, as State's
    spells: bool = False         # (step 109) EOB3's spell panel up (where its compass dial is)
    talk: str | None = None      # (our addition) a conversation: "view", its picture where the view is;
                                 # "wide", a picture across the top; "none", the dungeon still there
    picture: bool = False        # (a conversation's picture still in the view, its box shut)


def whole_frame(live, playfield: bool) -> bool:
    """Show the whole frame: off the playfield, or a live region outside every known area."""
    if not playfield:
        return True
    for x0, y0, x1, y1 in live:
        if not any(a <= x0 and b <= y0 and x1 <= c and y1 <= d for a, b, c, d in KNOWN3):
            return True
    return False


def pieces3(st: State3, crop: int = 0) -> list:
    """EOB3's pieces in drawing order (`crop`: the rows cut top and bottom for 16:9 - the
    whole frame is fitted inside what's left)."""
    if st.whole:
        return [Piece("whole", (0, 0, 320, 200), fit((0, 0, 320, 200), (0, crop, SCREEN_W, SCREEN_H - 2 * crop)))]
    if st.talk:                  # (as EOB1/2's: the picture, the party beside it, the words in a stone box)
        wide = st.talk == "wide"
        out = [Piece("picture", SRC3_WIDE_PICTURE, fit(SRC3_WIDE_PICTURE, VIEW)) if wide
               else Piece("view", SRC3_VIEW, VIEW) if st.talk == "none"
               else Piece("view", SRC3_TALK_PICTURE, fit(SRC3_TALK_PICTURE, VIEW))]
        out += [Piece(f"box{i}", SRC3_BOX[i], BOXES[i], picture="cached" if wide else "frame", clicks=not wide)
                for i in range(6) if st.rows[i >> 1]]
        out += [Piece("arrows", SRC3_ARROWS, fit(SRC3_ARROWS, ARROWS), picture="cached", clicks=False),
                Piece("camp", SRC3_CAMP, CAMP, picture="cached", clicks=False),
                Piece("talk", SRC3_TALK, talk_box(), "over")]
        return out
    out = [Piece("view", SRC3_TALK_PICTURE, fit(SRC3_TALK_PICTURE, VIEW)) if st.picture
           else Piece("view", SRC3_VIEW, VIEW)]
    for i in range(6):
        if not st.rows[i >> 1] or (st.inventory and (i & 1) == (st.side == "right")):
            continue
        out.append(Piece(f"box{i}", SRC3_BOX[i], BOXES[i], picture="cached" if st.inventory else "frame",
                         clicks=not st.inventory))
    out += [Piece("arrows", SRC3_ARROWS, fit(SRC3_ARROWS, ARROWS)), Piece("camp", SRC3_CAMP, CAMP)]
    if st.spells:                # (step 109: the compass dial not shown - the automap's letter, as EOB1/2's;
        out.append(Piece("compass", SRC3_COMPASS, fit(SRC3_COMPASS, BOOK), "over"))   # the spell panel is)
    if st.inventory:
        out.append(Piece("inventory", SRC3_INVENTORY, inventory_rect(st.side), "over"))
    return out


def to_screen_parts(rect, pcs: list, crop: int = 0) -> list:
    """A game rectangle (x0, y0, x1, y1 inclusive) -> its screen rectangles (x, y, w, h), one
    per piece it shows in (the topmost piece's part first claims it), in piece order."""
    x0, y0, x1, y1 = rect
    out = []
    for p in pcs:
        sx, sy, sw, sh = p.src
        a, b = max(x0, sx), max(y0, sy)
        c, d = min(x1 + 1, sx + sw), min(y1 + 1, sy + sh)
        if a >= c or b >= d:
            continue
        dx, dy, dw, dh = p.dst
        ax, ay = dx + (a - sx) * dw / sw, dy + (b - sy) * dh / sh - crop
        bx, by = dx + (c - sx) * dw / sw, dy + (d - sy) * dh / sh - crop
        out.append((round(ax), round(ay), round(bx) - round(ax), round(by) - round(ay)))
    return out


def screen_size(aspect: str) -> tuple:
    return (SCREEN_W, SCREEN_H - 2 * CROP_16_9) if aspect == "16:9" else (SCREEN_W, SCREEN_H)


def crop_of(aspect: str) -> int:
    return CROP_16_9 if aspect == "16:9" else 0


# --- The message box's history ----------------------------------------------------------------

def message_lines(messages, room, rows: int, wrap) -> list:
    """The last `rows` wrapped lines of the messages: [(text, colour or None)].
    wrap(text, room) -> lines."""
    from hud import split_colour
    lines = []
    for m in messages[-rows * 2:]:
        text, colour = split_colour(m)
        lines += [(ln, colour) for ln in wrap(text, room)]
    return lines[-rows:]


def wrap_to(text: str, room: int, width) -> list:
    """Words into lines no wider than `room` (width(text) measures a line)."""
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}" if line else word
        if line and width(trial) > room:
            lines.append(line)
            line = word
        else:
            line = trial
    if line or not lines:
        lines.append(line)
    return lines


# --- The automap box ----------------------------------------------------------------------

MAP_CELL = 22                          # screen pixels a square
FACING_LETTERS = "NESW"
