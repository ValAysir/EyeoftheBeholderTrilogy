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
renderer.py - Drawing: first-person wireframe view, 2D minimap, ASCII map.

The 3D view mimics EOB's fixed viewport: up to 3 blocks deep and 2 blocks to
each side. Walls are flat-shaded quads drawn far-to-near (painter's
algorithm), so no depth buffer is needed. Replace `_draw_face` with blits of
decoded wall graphics later to get the textured look.
"""

from __future__ import annotations

import pygame

from assets import FaceKind, Level
from game import DELTAS, Game, Player, turn

# --- Layout -----------------------------------------------------------------
VIEW_W, VIEW_H = 528, 360          # 3D viewport (3x EOB's 176x120)
MAP_CELL = 14                      # minimap pixels per block
MAP_BLOCKS = 21                    # minimap shows a 21x21 window
PANEL_W = MAP_CELL * MAP_BLOCKS
WINDOW = (VIEW_W + PANEL_W + 24, VIEW_H + 40)

# --- Colours ----------------------------------------------------------------
BG = (12, 12, 16)
CEILING = (28, 26, 32)
FLOOR = (44, 40, 36)
WALL = (120, 112, 100)
DOOR = (130, 84, 40)
EDGE = (230, 220, 190)
MAP_OPEN = (36, 36, 44)
MAP_SOLID = (90, 86, 80)
MAP_LINE = (200, 190, 160)
# (our addition) The automap's marks (Game.map_marks): items on the floor,
# something left to do, both.
MAP_MARK_COLOURS = {1: (110, 185, 235), 2: (40, 75, 210), 3: (140, 65, 195)}


def _map_marks(game) -> dict:
    f = getattr(game, "map_marks", None)
    try:
        return f() if f else {}
    except Exception:                       # (a map must never stop the game)
        return {}
PLAYER = (240, 70, 60)
TEXT = (220, 220, 220)

MAX_DEPTH = 3       # blocks ahead that are drawn (own block = 0)
MAX_LATERAL = 2     # blocks to each side
NEAR_Z = 0.5        # near clip plane; edges of the own block land on screen edges



def _gambit_key(game, inv):
    """(our addition) What the gambit page shows, for knowing when to redraw."""
    if inv is None or getattr(game, "inventory_page", 1) != 3:
        return None
    c = game.party[inv]
    sheet = game.gambit_sheet
    return (sheet.key(), sheet.changes, tuple(map(tuple, c.gambits)), c.gambits_on, tuple(c.levels))

def _buttons(game) -> tuple:
    """The controller's symbols on the hands: (style, {(character, hand): button})
    (gamepad.hand_buttons), if it's a real game."""
    if not hasattr(game, "pad_row") or not hasattr(game, "camp"):
        return ("off", {})
    import gamepad
    return (getattr(game, "pref_buttons", "xbox"), gamepad.hand_buttons(game))


def _book_button(game):
    """(our addition) The controller's button that works the open book, to
    show beside ABORT SPELL: (style, letter), or None."""
    opener = getattr(game, "pad_book", None)
    style = getattr(game, "pref_buttons", "xbox")
    if opener is None or not opener[2] or style == "off" or not getattr(game, "pad_cursor", False):
        return None
    return (style, opener[2])


def _shown(game) -> list:
    """The message lines' messages (with an item's description: Game.shown_messages)."""
    f = getattr(game, "shown_messages", None)
    return f() if f else game.messages


class Renderer:
    def __init__(self):
        self.size = WINDOW
        self.font = pygame.font.Font(None, 22)
        self.view = pygame.Surface((VIEW_W, VIEW_H))
        # Focal length chosen so x = +-0.5 at z = NEAR_Z hits the screen edges.
        self.focal = (VIEW_W / 2) * NEAR_Z / 0.5

    AUTO_MAP = False               # the map shows only where the party has walked

    def _visited(self, game):
        if not self.AUTO_MAP or not hasattr(game, "visited_here"):
            return None
        return game.visited_here()

    # -- Public ----------------------------------------------------------------

    def draw(self, screen: pygame.Surface, game: Game) -> None:
        screen.fill(BG)
        self._draw_view(game.level, game.player)
        screen.blit(self.view, (8, 8))
        pygame.draw.rect(screen, EDGE, (7, 7, VIEW_W + 2, VIEW_H + 2), 1)
        self._draw_minimap(screen, game.level, game.player, (VIEW_W + 16, 8), self._visited(game),
                           _map_marks(game) if self._visited(game) is not None else None)

        p = game.player
        status = f"{game.level.name}  x={p.x} y={p.y} facing={'NESW'[p.facing]}  {game.message}"
        screen.blit(self.font.render(status, True, TEXT), (8, VIEW_H + 16))

    # -- First-person view ---------------------------------------------------------

    def _project(self, x: float, y: float, z: float) -> tuple[int, int]:
        """Player-relative world point -> viewport pixel. +x right, +y down, +z ahead."""
        return (round(VIEW_W / 2 + x * self.focal / z),
                round(VIEW_H / 2 + y * self.focal / z))

    def _draw_face(self, kind: FaceKind, corners: list[tuple[float, float]], depth: float):
        """Draw one vertical wall quad given its two (x, z) floor-plan endpoints."""
        (x0, z0), (x1, z1) = corners
        poly = [self._project(x0, -0.5, z0), self._project(x1, -0.5, z1),
                self._project(x1, 0.5, z1), self._project(x0, 0.5, z0)]
        base = DOOR if kind == FaceKind.DOOR else WALL
        shade = max(0.25, 1.0 - depth * 0.22)          # simple distance fog
        colour = tuple(int(c * shade) for c in base)
        pygame.draw.polygon(self.view, colour, poly)
        pygame.draw.polygon(self.view, EDGE, poly, 1)
        if kind == FaceKind.DOOR and z0 == z1:          # inset panel on front-facing doors
            inset = [self._project(x0 + 0.2, -0.35, z0), self._project(x1 - 0.2, -0.35, z0),
                     self._project(x1 - 0.2, 0.5, z0), self._project(x0 + 0.2, 0.5, z0)]
            pygame.draw.polygon(self.view, EDGE, inset, 1)

    def _draw_view(self, level: Level, player: Player) -> None:
        self.view.fill(FLOOR)
        self.view.fill(CEILING, (0, 0, VIEW_W, VIEW_H // 2))

        fwd = DELTAS[player.facing]
        right = DELTAS[turn(player.facing, 1)]
        toward_player = turn(player.facing, 2)   # side of a block that faces us
        left_side = turn(player.facing, -1)      # side pointing to our left
        right_side = turn(player.facing, 1)      # side pointing to our right

        # Block (lat, k) spans x in [lat-0.5, lat+0.5] and z in [k, k+1]
        # (the eye sits at the back edge of its own block).
        for k in range(MAX_DEPTH, -1, -1):                       # far to near
            for lat in sorted(range(-MAX_LATERAL, MAX_LATERAL + 1), key=abs, reverse=True):
                bx = player.x + fwd[0] * k + right[0] * lat
                by = player.y + fwd[1] * k + right[1] * lat
                xl, xr = lat - 0.5, lat + 0.5
                z_near, z_far = max(k, NEAR_Z), k + 1

                # Side faces that point toward the centre line.
                if lat < 0:
                    kind = level.face_kind(bx, by, right_side)
                    if kind != FaceKind.OPEN:
                        self._draw_face(kind, [(xr, z_far), (xr, z_near)], k + 0.5)
                elif lat > 0:
                    kind = level.face_kind(bx, by, left_side)
                    if kind != FaceKind.OPEN:
                        self._draw_face(kind, [(xl, z_near), (xl, z_far)], k + 0.5)

                # Front face (the block's side facing us). Own block has none.
                if k >= 1:
                    kind = level.face_kind(bx, by, toward_player)
                    if kind != FaceKind.OPEN:
                        self._draw_face(kind, [(xl, k), (xr, k)], k)

    # -- Minimap ---------------------------------------------------------------

    def _draw_minimap(self, screen, level: Level, player: Player, origin, visited=None, marks=None) -> None:
        """The map around the party. With `visited` (the automap), only the
        squares the party has stood on, and the walls around them. `marks`:
        squares to colour (Game.map_marks)."""
        ox, oy = origin
        marks = marks or {}
        half = MAP_BLOCKS // 2
        for my in range(MAP_BLOCKS):
            for mx in range(MAP_BLOCKS):
                x, y = player.x - half + mx, player.y - half + my
                rect = pygame.Rect(ox + mx * MAP_CELL, oy + my * MAP_CELL, MAP_CELL, MAP_CELL)
                if not level.in_bounds(x, y):
                    continue
                if visited is not None and not visited[y * 32 + x]:
                    continue
                solid = all(level.face_kind(x, y, s) == FaceKind.WALL for s in range(4))
                pygame.draw.rect(screen, MAP_SOLID if solid else
                                 MAP_MARK_COLOURS.get(marks.get(y * 32 + x, 0), MAP_OPEN), rect)
                if solid:
                    continue
                # Outline non-open faces of neighbouring blocks seen from this one.
                for side, (dx, dy) in DELTAS.items():
                    kind = level.face_kind(x + dx, y + dy, turn(side, 2))
                    if kind == FaceKind.OPEN:
                        continue
                    colour = DOOR if kind == FaceKind.DOOR else MAP_LINE
                    a, b = {0: (rect.topleft, rect.topright), 1: (rect.topright, rect.bottomright),
                            2: (rect.bottomleft, rect.bottomright),
                            3: (rect.topleft, rect.bottomleft)}[side]
                    pygame.draw.line(screen, colour, a, b, 2 if kind == FaceKind.DOOR else 1)

        # Player arrow in the centre cell.
        c = pygame.Vector2(ox + half * MAP_CELL + MAP_CELL / 2, oy + half * MAP_CELL + MAP_CELL / 2)
        f = pygame.Vector2(DELTAS[player.facing])
        r = pygame.Vector2(DELTAS[turn(player.facing, 1)])
        s = MAP_CELL * 0.4
        pygame.draw.polygon(screen, PLAYER, [c + f * s, c - f * s + r * s * 0.8, c - f * s - r * s * 0.8])
        pygame.draw.rect(screen, EDGE, (ox - 1, oy - 1, PANEL_W + 2, PANEL_W + 2), 1)


class ClassicRenderer(Renderer):
    """The original look: PLAYFLD.CPS screen with the tile-built view in its
    top-left window, all in the level palette, scaled up; minimap beside it.

    Follows the game's current level: when a level change gives the game
    new graphics, the view switches to them."""

    SCALE = 3
    SHOW_MAP = True                # the map panel beside the game
    TEXT_BOX = (4, 178, 282, 16)   # the play screen's message box, 320x200 coords

    def __init__(self, game: Game):
        super().__init__()
        import hud as H
        H.TEXT_WIDTH = None                         # (the original's fixed widths; see EnhancedRenderer)
        s = self.SCALE
        self.screen_w, self.screen_h = 320 * s, 200 * s
        self.size = self.window_size()
        self.text_font = pygame.font.Font(None, 7 * s)
        self.hud = None
        if getattr(game, "data_dir", None):
            from hud import load_hud_graphics
            try:
                self.hud = load_hud_graphics(game.data_dir)
            except FileNotFoundError as exc:
                print(f"[renderer] no original HUD art ({exc})")
        self.gfx = None
        self._icon_cache = {}
        self._use(game.level, game.gfx, game)


    @classmethod
    def window_size(cls) -> tuple[int, int]:
        """The window: the scaled 320x200 screen with the map panel beside it."""
        return 320 * cls.SCALE + (PANEL_W + 24 if cls.SHOW_MAP else 0), 200 * cls.SCALE

    def _use(self, level: Level, gfx, game=None) -> None:
        from scene import SceneBuilder
        self.gfx = gfx
        self.game = game if game is not None else getattr(self, "game", None)
        g = self.game
        self.scene = SceneBuilder(level, gfx, getattr(g, "item_gfx", None),
                                  g if getattr(g, "items", None) is not None else None)
        self.frame = bytearray(gfx.playfield)
        self._last_key = None
        self._scaled = None

    def to_screen_coords(self, pos):
        """The original 320x200 screen's point -> the window's."""
        return pos[0] * self.SCALE, pos[1] * self.SCALE

    def to_game_coords(self, pos: tuple[int, int]) -> tuple[int, int] | None:
        """Window pixel -> original 320x200 screen coordinate (None if outside)."""
        x, y = pos[0] // self.SCALE, pos[1] // self.SCALE
        return (x, y) if 0 <= x < 320 and 0 <= y < 200 else None

    def draw(self, screen: pygame.Surface, game: Game) -> None:
        from scene import VIEW_H, VIEW_W
        if game.gfx is not self.gfx or game.level is not self.scene.level:
            self._use(game.level, game.gfx, game)
        p = game.player
        # Rebuild only when something visible changed (position, facing, map,
        # items lying or flying about).
        items_key = (game.items.changes, tuple((f.block, f.pos) for f in game.flying),
                     tuple((s.block, s.pos) for s in getattr(game, "ice_storms", ()))) if game.items else None
        mons = getattr(game, "monsters", None)
        monsters_key = None
        if mons:
            seen = set(self.scene._visible_blocks(p.x, p.y, p.facing))
            monsters_key = tuple((m.block, m.pos, m.dir, m.anim_step, m.attack_frame, m.flags & 2, m.idle)
                                 for m in mons.monsters if m.block and m.block in seen)
        pulse = getattr(game, "teleporter_pulse", 0)
        party = getattr(game, "party", [])
        inv = getattr(game, "inventory_char", None)
        swap_label = None
        if getattr(game, "swapping", None) is not None and game.swap_flash < 9 * game.TICK_MS:
            swap_label = game.swapping
        parchment = getattr(game, "parchment", None)
        book = getattr(game, "book", None)
        book_key = None
        if book is not None and book.open and not book.scroll_slot:
            caster = party[book.char]
            book_key = (book.char, book.type, book.level, book.selected, book.offset, book.casting,
                        caster.disabled_slots & 4, tuple(book.slots(game)[book.level * 10:book.level * 10 + 10]))
        detect = bool(getattr(game, "party_effects", 0) & 2)
        hud_key = (tuple((c.flags, c.hp, c.hp_max, c.portrait, getattr(c, "portrait_alt", ""), c.name, tuple(c.inventory), c.disabled_slots,
                          c.food, c.armor_class, c.damage_taken, getattr(c, "reflect_ms", 0) > 0, tuple(c.slot_status[:2]), c.effect_flags,
                          c.strength, tuple(c.effects_remainder[1::2]) if hasattr(c, "effects_remainder") else ()) for c in party),
                   getattr(game, "party_effects", 0) & 0x8400,
                   tuple(_shown(game)[-3:]), inv, getattr(game, "inventory_page", 1), game.hand,
                   swap_label, parchment, getattr(game, "parchment_page", 0), book_key, detect,
                   getattr(game, "pad_row", None), getattr(game, "pad_slot", None),
                   _gambit_key(game, inv), self._cooldown_key(game), getattr(game, "pad_target", None),
                   self._stats_key(game, inv), str(_buttons(game)), _book_button(game))
        explosions = getattr(game, "explosions", [])
        boom_key = tuple(tuple(e.pixels()) for e in explosions) if explosions else None
        items_key = (items_key, tuple((f.block, f.pos, getattr(f, "magic", -1)) for f in game.flying),
                     tuple((s.block, s.pos) for s in getattr(game, "ice_storms", ())))
        camp = getattr(game, "camp", None)
        camp_key = (id(camp.view), camp.frame_clock // 55, vars(camp.view).__repr__()) if camp is not None and camp.view else None
        chat = getattr(game, "chat", None)
        key = (p.x, p.y, p.facing, hash(tuple(map(tuple, game.level.faces))), items_key, pulse, hud_key,
               monsters_key, boom_key, camp_key, chat[:2] if chat else None)
        self._game = game
        if key != self._last_key:
            self.scene.teleporter_pulse = pulse
            frame = bytearray(self.gfx.playfield)
            rec = self._start_frame(frame)
            view = self.scene.render(p.x, p.y, p.facing)
            if explosions:
                from scene import VIEW_W as _VW
                view = bytearray(view)
                points = []
                for e in explosions:
                    for px, py, colour in e.pixels():
                        if 0 <= px < _VW and 0 <= py < VIEW_H:
                            view[py * _VW + px] = colour
                            points.append((px, py, colour))
                if rec is not None:
                    rec.pixels(points)
            if rec is not None:
                self._after_view(rec)
            for row in range(VIEW_H):
                frame[row * 320: row * 320 + VIEW_W] = view[row * VIEW_W:(row + 1) * VIEW_W]
            if self.hud is not None:
                import hud as H
                H.detect_magic = detect
                H.party_effects = getattr(game, "party_effects", 0)
                from hud import (draw_compass, draw_inventory_page, draw_messages, draw_parchment,
                                 draw_party, draw_stats_page)
                if inv is None:
                    hand_ok = None
                    if game.items is not None:
                        from inventory import hand_usable
                        hand_ok = lambda i: (hand_usable(game, i, 0), hand_usable(game, i, 1))
                    draw_party(frame, self.hud, party, game.items, game.item_gfx, swap_label, hand_ok)
                    import gamepad as _gp
                    target = _gp.target_shown(game)
                    if target is not None:
                        H.draw_target_select(frame, target)            # (the controller's target)
                    elif getattr(game, "pad_row", None) is not None and getattr(game, "camp", None) is None:
                        # (the controller's row; not under a camp menu, whose picker frames a box)
                        H.draw_row_select(frame, game.pad_row)
                    H.draw_hand_buttons(frame, *_buttons(game))        # (and its buttons on the hands)
                elif game.inventory_page == 1:
                    from inventory import quiver_count
                    draw_inventory_page(frame, self.hud, party[inv], game.items, game.item_gfx,
                                        quiver_count(game, inv))
                    if getattr(game, "pad_row", None) is not None and getattr(game, "pad_slot", None) is not None:
                        import gamepad
                        H.draw_slot_select(frame, gamepad.slot_rect(game.pad_slot))     # (the controller's slot)
                elif game.inventory_page == 3:
                    import gambits
                    H.draw_gambits_page(frame, self.hud, party[inv], game.gambit_sheet,
                                        party_on=gambits.party_on(party))    # (our addition)
                else:
                    import actions
                    draw_stats_page(frame, self.hud, party[inv],
                                    dpt=actions.damage_per_turn(game, inv) if game.items is not None else None)
                draw_compass(frame, self.hud, p.facing)
                if book_key is not None:
                    import spells
                    H.draw_spellbook(frame, self.hud, book, book.slots(game), bool(book_key[6]),
                                     spells.CLERIC_LIST if book.type == 1 else spells.MAGE_LIST,
                                     caster=party[book.char], pad_button=_book_button(game))
                draw_messages(frame, self.hud, _shown(game))
                dialog = getattr(game, "camp", None)           # (the camp, or another dialog: menus.Dialog)
                boxes = getattr(dialog, "draw_boxes", None)
                if boxes is not None:
                    boxes(frame)                                # (the camp's marks on the boxes: before it)
                self._before_dialogs(frame)
                if parchment is not None:
                    draw_parchment(frame, self.hud, parchment, game.parchment_page)
                if dialog is not None:
                    if boxes is not None:
                        dialog.draw(frame, self.hud, boxes=False)
                    else:
                        dialog.draw(frame, self.hud)
            self._scaled = self._finish_frame(frame)
            self._last_key = key

        screen.fill(BG)
        screen.blit(self._scaled, (0, 0))
        if self.SHOW_MAP:
            self._draw_panel(screen, game)

        if getattr(game, "defeated", False) and self.hud is None:
            self._draw_defeat(screen)          # (with the original art, menus.DefeatDialog shows it)
        if self.hud is not None:
            return
        # Without the original font: the last two messages in the message box.
        s = self.SCALE
        x, y, w, h = self.TEXT_BOX
        lines = game.message_lines(2)
        line_h = h * s // 2
        from hud import strip_codes
        for i, text in enumerate(lines):
            label = self.text_font.render(strip_codes(text), True, (230, 230, 210))
            screen.blit(label, (x * s + 4, y * s + i * line_h + (line_h - label.get_height()) // 2),
                        area=pygame.Rect(0, 0, w * s - 8, line_h))


    # -- Building the frame (the enhanced graphics hook in here) ---------------------

    @staticmethod
    def _stats_key(game, inv):
        """Everything the stats page shows (so it redraws when strength, a
        level or a hand's weapon changes - its damage per turn with it)."""
        if inv is None or getattr(game, "inventory_page", 1) in (1, 3) or game.items is None:
            return None
        import actions
        c = game.party[inv]
        return (c.strength, c.strength_ext, c.intelligence, c.wisdom, c.dexterity, c.constitution,
                c.charisma, tuple(c.levels), tuple(c.experience), c.armor_class,
                tuple((game.items.items[i].type, game.items.items[i].value, game.items.items[i].flags)
                      for i in c.inventory[:2] if i),
                actions.damage_per_turn(game, inv))

    def _cooldown_key(self, game):
        """What changes as hands rest, if it's drawn (the enhanced look's sweep)."""
        return None

    def _start_frame(self, frame):
        """Called with the new 320x200 frame (still just the play screen)
        before anything is drawn into it; returns a drawlist.DrawList to note
        what's drawn, or None."""
        return None

    def _after_view(self, rec) -> None:
        """Called once the 3D view has been noted in `rec`."""

    def _before_dialogs(self, frame) -> None:
        """Called before a letter or the camp / a dialog is drawn over the frame."""

    def view_rect(self):
        """(our addition: transitions.py) Where the 3D view is on the screen."""
        pic = getattr(self, "_scaled", None)
        if pic is None:
            return None
        sx, sy = pic.get_width() / 320, pic.get_height() / 200
        return pygame.Rect(0, 0, round(176 * sx), round(120 * sy))

    def draw_hits(self, screen, game) -> None:
        """(our addition: hitfx) The slashes and the damage over the view, the frame round it back on top; nothing
        over a menu, a letter or (the original layout) the inventory."""
        fx, rect = getattr(game, "hitfx", None), self.view_rect()
        if fx is None or rect is None or self.scene is None:
            return
        p = game.player
        fx.pose((game.level_number, p.x, p.y, p.facing))
        if not fx:
            return
        fx.where = self.scene.drawn
        if (getattr(game, "camp", None) is not None or getattr(game, "parchment", None) is not None
                or getattr(game, "defeated", False)
                or (getattr(game, "inventory_char", None) is not None and not isinstance(self, WideRenderer))):
            return
        compositor = getattr(self, "compositor", None)
        fx.draw(pygame, screen, rect, compositor.pack if compositor is not None else None, self._plain_splat)
        for pic, at in self.view_overlays():
            screen.blit(pic, at)

    def _plain_splat(self):
        """The green splat as the original has it, in this level's colours."""
        s, pal = self.hud.green_splat if self.hud is not None else None, self.gfx.palette
        if s is None:
            return None
        out = pygame.Surface((s.width, s.height), pygame.SRCALPHA)
        for i, c in enumerate(s.pixels):
            if c:
                out.set_at((i % s.width, i // s.width), tuple(pal[c][:3]))
        return out.subsurface(out.get_bounding_rect())

    def view_layers(self, game, pose):
        """(our addition: transitions.py) The view at a pose (x, y, facing) in its
        layers (scene.LAYERS, far to near) as see-through pictures the size of
        view_rect: [(layer, picture)]."""
        from scene import LAYERS
        rect = self.view_rect()
        if rect is None or self.scene is None:
            return None
        x, y, f = pose
        return [(which, pygame.transform.scale(self._layer_picture(*self.scene.render_layer(x, y, f, which)),
                                                rect.size)) for which in LAYERS]

    def _layer_picture(self, pix, mask):
        """Palette pixels and a mask -> a see-through 176x120 picture."""
        from scene import VIEW_W, VIEW_H
        tables = getattr(self, "_rgb_tables", None)
        if tables is None or tables[0] is not self.gfx.palette:
            pal = list(self.gfx.palette)[:256] + [(0, 0, 0)] * max(0, 256 - len(self.gfx.palette))
            tables = self._rgb_tables = (self.gfx.palette,) + tuple(bytes(c[k] for c in pal) for k in range(3))
        n = VIEW_W * VIEW_H
        rgba = bytearray(n * 4)
        pix = bytes(pix)
        for k in range(3):
            rgba[k::4] = pix.translate(tables[k + 1])
        rgba[3::4] = bytes(mask).translate(bytes([0] + [255] * 255))
        return pygame.image.frombuffer(bytes(rgba), (VIEW_W, VIEW_H), "RGBA")

    def view_overlays(self):
        """(our addition: transitions.py) What the screen shows over the view
        (frames round it): [(picture, (x, y))] to put back over a slide."""
        return []

    def _finish_frame(self, frame) -> pygame.Surface:
        """The finished 320x200 frame -> the picture for the window."""
        surf = image_to_surface(_Indexed(bytes(frame), self.gfx.palette))
        return pygame.transform.scale(surf, (self.screen_w, self.screen_h))

    def _draw_panel(self, screen, game, x=None) -> None:
        """The map panel beside the play screen. (our addition)"""
        p = game.player
        x = self.screen_w + 12 if x is None else x
        self._draw_minimap(screen, game.level, p, (x, 8), self._visited(game),
                           _map_marks(game) if self._visited(game) is not None else None)
        label = self.font.render(f"{game.level.name}  x={p.x} y={p.y}  facing {'NESW'[p.facing]}",
                                 True, TEXT)
        screen.blit(label, (x, PANEL_W + 16))
        if game.hand:
            screen.blit(self.font.render(f"Holding: {game.item_name(game.hand)}", True, TEXT),
                        (x, PANEL_W + 40))

    def _draw_defeat(self, screen) -> None:
        """Everyone is down: darken the view and say what can be done.
        (The original offers the load menu here; saving comes later.)"""
        from scene import VIEW_H, VIEW_W
        s = self.SCALE
        shade = pygame.Surface((VIEW_W * s, VIEW_H * s), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 170))
        screen.blit(shade, (0, 0))
        for i, (text, colour) in enumerate((("Your party has been defeated.", (230, 60, 50)),
                                             ("R - start again    Esc - quit", (230, 230, 210)))):
            label = self.text_font.render(text, True, colour)
            screen.blit(label, ((VIEW_W * s - label.get_width()) // 2, VIEW_H * s // 2 - 30 + i * 40))

    # -- Items: icons and the cursor ------------------------------------------------

    def _icon(self, game, item: int, scale: int) -> pygame.Surface:
        icon = game.items.items[item].icon
        blue = bool(getattr(game, "party_effects", 0) & 2) and bool(game.items.items[item].flags & 0x80)
        key = (icon, scale, id(self.gfx), blue)
        surf = self._icon_cache.get(key)
        if surf is None:
            shape = game.item_gfx.icons[icon]
            if blue and game.item_gfx.blue:
                shape = game.item_gfx.blue[icon]
            surf = image_to_surface(_Indexed(shape.pixels, self.gfx.palette, shape.width, shape.height))
            surf.set_colorkey(0)
            surf = pygame.transform.scale(surf, (shape.width * scale, shape.height * scale))
            self._icon_cache[key] = surf
        return surf

    def draw_cursor(self, screen, game, mouse_pos) -> None:
        """While an item is held, it is the mouse pointer (as in the original)."""
        if game.items is None or game.item_gfx is None:
            return
        pygame.mouse.set_visible(not game.hand)
        if game.hand:
            icon = self._icon(game, game.hand, self.SCALE)
            screen.blit(icon, (mouse_pos[0] - icon.get_width() // 2, mouse_pos[1] - icon.get_height() // 2))


class EnhancedRenderer(ClassicRenderer):
    """The enhanced graphics (our addition): the same frame, drawn SCALE
    times bigger by hires.Compositor - redrawn pictures from the hi-res
    folders where there are any, the original's enlarged elsewhere."""

    SCALE = 6
    HIRES_DIRS: tuple = ()         # folders with redrawn pictures (set by main)
    BACKEND = None                 # (tests: a backend for ScreenPresenter; None = Pygame's)
    SMOOTH = False                 # enlarge the originals with Scale2x/3x instead of square pixels
    # Changes to the boxes (see hud.layout): names centred with no strip behind
    # them, no "HP", the bar centred instead.
    # (name_nudge: the names 4 pixels lower at 1920x1200, in original pixels)
    LAYOUT = {"centre_names": True, "hp_label": False, "name_back": False, "hp_centre": True,
              "name_nudge": 4 / 6, "cooldown_sweep": True,
              "portrait_trim": 15 / 6}     # (the faces' left 15 pixels at 1920x1200 hidden: the frame shows)

    def __init__(self, game: Game, backend=None, pack=None, scale: int | None = None,
                 smooth: bool | None = None, layout: dict | None = None):
        if scale:
            self.SCALE = scale
        if layout is not None:
            self.LAYOUT = layout
        super().__init__(game)
        from hires import Compositor, Pack
        if backend is None:
            from hires_pygame import PygameBackend
            backend = PygameBackend()
        self.backend = backend
        self.compositor = Compositor(backend, pack if pack is not None else Pack(self.HIRES_DIRS),
                                     self.SCALE, self.SMOOTH if smooth is None else smooth)
        self.size = (320 * self.SCALE + (self._panel_w() if self.SHOW_MAP else 0), 200 * self.SCALE)
        self.last_frame = None
        self.last_picture = None
        import hud as H                             # (NPCs' text wraps to the TrueType font's widths)
        H.TEXT_WIDTH = self.compositor.text_width

    @classmethod
    def _panel_w(cls) -> int:
        return (PANEL_W + 24) * cls.SCALE // 3

    @classmethod
    def window_size(cls) -> tuple[int, int]:
        return 320 * cls.SCALE + (cls._panel_w() if cls.SHOW_MAP else 0), 200 * cls.SCALE

    def _start_frame(self, frame):
        import drawlist
        import hud as H
        H.layout = dict(H.ORIGINAL_LAYOUT, **self.LAYOUT)
        rec = drawlist.begin(frame, self.scene)
        rec.image(("ui/playfield/background", "ui/sheets/PLAYFLD_CPS"), 320, 200, bytes(frame), 0, 0, alpha=True)
        from hires import PLAYFIELD_PARTS
        pack = self.compositor.pack
        for key, places in PLAYFIELD_PARTS.items():
            if pack.find(key) is None:
                continue
            for x, y, w, h in places:
                rec.image(key, w, h, b"".join(frame[(y + r) * 320 + x:(y + r) * 320 + x + w] for r in range(h)),
                          x, y, alpha=True)
        return rec

    COOLDOWN_STEPS = 48            # the sweep moves on this many times over a rest

    def _cooldown_key(self, game):
        if not self.LAYOUT.get("cooldown_sweep"):
            return None
        import reflect
        import rules
        out = []
        for c in game.party:
            if c.flags & 1 and c.disabled_slots & 7:
                out.append(tuple(round((f or 0) * self.COOLDOWN_STEPS)
                                 for f in (rules.hand_cooldown(c, 0), rules.hand_cooldown(c, 1),
                                           rules.book_cooldown(c))))
            else:
                out.append(None)
            wait = getattr(c, "reflect_cd_ms", 0)      # (our change: the Medusa Shield's sweep)
            if wait:
                out.append(round(wait * self.COOLDOWN_STEPS / reflect.COOLDOWN_MS))
        return tuple(out)

    def _after_view(self, rec) -> None:
        """A redrawn frame around the view (ui/playfield/view_frame, the view's
        size, see-through in the middle) goes over it."""
        from hires import VIEW_FRAME
        if self.compositor.pack.find(VIEW_FRAME) is not None:
            rec.image(VIEW_FRAME, 176, 120, bytes(176 * 120), 0, 0)

    def view_layers(self, game, pose):
        """(transitions.py) The layers in the enhanced graphics: each one's noted
        pieces drawn on a see-through picture."""
        import drawlist
        from scene import LAYERS, VIEW_W, VIEW_H
        rect = self.view_rect()
        if rect is None or self.scene is None:
            return None
        x, y, f = pose
        out = []
        for which in LAYERS:
            rec = drawlist.begin(bytearray(320 * 200), self.scene)
            try:
                pix, _mask = self.scene.render_layer(x, y, f, which)
            finally:
                drawlist.end()
            pic = self.compositor.compose(rec.ops, pix, self.gfx.palette, (VIEW_W, VIEW_H),
                                          clear=which != "back")
            box = _ops_box(rec.ops, rect.w / VIEW_W, rect.h / VIEW_H, rect.size)
            if pic.get_size() != rect.size:
                pic = pygame.transform.smoothscale(pic, rect.size)
            out.append((which, pic, box))       # (the box: where its pieces are - no searching the picture)
        return out

    def _view_frame_picture(self):
        """The redrawn frame round the view (see-through in the middle), or None."""
        from hires import VIEW_FRAME
        from scene import VIEW_W, VIEW_H
        if self.compositor.pack.find(VIEW_FRAME) is None:
            return None
        pic = getattr(self, "_frame_pic", None)
        if pic is None:
            import drawlist
            rec = drawlist.DrawList()
            rec.image(VIEW_FRAME, VIEW_W, VIEW_H, bytes(VIEW_W * VIEW_H), 0, 0)
            pic = self._frame_pic = self.compositor.compose(rec.ops, bytes(VIEW_W * VIEW_H), self.gfx.palette,
                                                             (VIEW_W, VIEW_H), clear=True)
        return pic

    def view_overlays(self):
        pic = self._view_frame_picture()
        rect = self.view_rect()
        if pic is None or rect is None:
            return []
        if pic.get_size() != rect.size:
            pic = pygame.transform.smoothscale(pic, rect.size)
        return [(pic, rect.topleft)]

    def _finish_frame(self, frame):
        import drawlist
        import hud as H
        rec = drawlist.end()
        H.layout = dict(H.ORIGINAL_LAYOUT)
        self.last_frame = bytes(frame)
        self.last_picture = self.compositor.compose(rec.ops if rec else [], self.last_frame, self.gfx.palette)
        s = self.SCALE
        self._chat_box(self.last_picture, getattr(self, "_game", None), (0, 0, 176 * s, 120 * s))
        return self.last_picture

    # -- (our addition) the chat box: a character's line over the bottom of the view --
    CHAT_BOX = "ui/playfield/chat_box"
    CHAT_WIDTH = 0.56                  # of the view's width (the user's picture)
    CHAT_FACE = (18 / 868, 14 / 204, 174 / 204)       # the portrait square: x, y, size (of the box)
    CHAT_TEXT = (226 / 868, 18 / 204, 616 / 868, 168 / 204)   # the text area: x, y, w, h

    def _chat_box(self, out, game, view) -> None:
        """The chat box (hires .../ui/playfield/chat_box) with the speaker's portrait and the
        line, over the bottom of `view` (x, y, w, h on `out`); not while the inventory, a
        letter, the camp or a dialog covers the view, nor without the picture."""
        chat = getattr(game, "chat", None) if game is not None else None
        if (chat is None or self.hud is None or getattr(game, "inventory_char", None) is not None
                or getattr(game, "parchment", None) is not None or getattr(game, "camp", None) is not None
                or getattr(game, "defeated", False) or not 0 <= chat[0] < len(game.party)):
            return
        b, c = self.backend, self.compositor
        vx, vy, vw, vh = view
        w = int(vw * self.CHAT_WIDTH)
        h = w * 204 // 868
        x, y = vx + (vw - w) // 2, vy + vh - h
        cache = self.__dict__.setdefault("_chat_pics", {})
        if (self.CHAT_BOX, w, h) not in cache:
            path = c.pack.find(self.CHAT_BOX)
            pic = c._load(path) if path is not None else None
            cache[(self.CHAT_BOX, w, h)] = b.scale(pic, w, h, True) if pic is not None else None
        box = cache[(self.CHAT_BOX, w, h)]
        if box is None:
            return
        full = (0, 0) + tuple(b.size(out))
        b.blit(out, box, x, y, full)
        import hud as H
        who = game.party[chat[0]]
        shape = H.face_shape(self.hud, who.portrait, getattr(who, "portrait_alt", ""))
        if shape is not None:
            fx, fy, fs = self.CHAT_FACE
            size = int(h * fs)
            keys = tuple(k for k in (shape.key,) + tuple(getattr(shape, "alt_keys", ())) if k)
            pal = self.gfx.palette
            face = c._fit(keys, shape.width, shape.height, False, None, pal) if keys else None
            if face is None:
                face = c._enlarge((shape.width, shape.height, shape.pixels, None), False, pal)
            b.blit(out, b.scale(face, size, size, True), x + int(w * fx), y + int(h * fy), full)
        tx, ty, tw, th = self.CHAT_TEXT
        self._chat_text(out, chat[1], (x + int(w * tx), y + int(h * ty), int(w * tw), int(h * th)))

    def _chat_text(self, out, text, area) -> None:
        """The line in the small font, as big as lets it fit the area."""
        from hires import Compositor
        import hud as H
        import widescreen as W
        font = self.hud.font6
        ax, ay, aw, ah = area
        for k in (5, 4, 3, 2):
            tc = Compositor(self.backend, self.compositor.pack, k, False)
            ttf = tc.pack.find_font(f"ui/fonts/{font.name}") if font.name else None

            def width(t, tc=tc, ttf=ttf, k=k):
                if ttf is not None:
                    got = tc._ttf_text(ttf, font, t, H.WHITE, self.gfx.palette)
                    if got is not None:
                        return self.backend.size(got[0])[0]
                return len(t) * font.width * k
            lines = W.wrap_to(text, aw, width)
            if len(lines) * 7 * k <= ah or k == 2:
                break
        lines = lines[:max(1, ah // (7 * k))]
        top = ay + (ah - len(lines) * 7 * k) // 2
        part = self.backend.crop(out, (ax, top, aw, len(lines) * 7 * k))
        for i, line in enumerate(lines):
            tc._text(part, ("text", font, line, 0, i * 7, H.WHITE, None, None), self.gfx.palette)
        full = (0, 0) + tuple(self.backend.size(out))
        self.backend.blit(out, part, ax, top, full)

    def _draw_panel(self, screen, game, x=None) -> None:
        """The map panel, drawn as in the classic look and enlarged to match."""
        k = self.SCALE / 3
        panel = pygame.Surface((PANEL_W + 24, 600))
        panel.fill(BG)
        super()._draw_panel(panel, game, 12)
        screen.blit(pygame.transform.scale(panel, (int(panel.get_width() * k), int(panel.get_height() * k))),
                    (320 * self.SCALE, 0))

    def draw_cursor(self, screen, game, mouse_pos) -> None:
        """The held item as the mouse pointer, in the enhanced look."""
        if game.items is None or game.item_gfx is None:
            return
        pygame.mouse.set_visible(not game.hand)
        if not game.hand:
            return
        import hud as H
        H.detect_magic = bool(getattr(game, "party_effects", 0) & 2)
        shape = H.item_icon(game.item_gfx, game.items, game.hand)
        c = self.compositor
        keys = tuple(k for k in (shape.key,) + tuple(shape.alt_keys) if k)
        pic = c._fit(keys, shape.width, shape.height, False, None, self.gfx.palette) if keys else None
        if pic is None:
            pic = c._enlarge((shape.width, shape.height, shape.pixels, None), False, self.gfx.palette)
        w, h = self.backend.size(pic)
        screen.blit(pic, (mouse_pos[0] - w // 2, mouse_pos[1] - h // 2))


class WideRenderer(EnhancedRenderer):
    """The enhanced graphics in the wide layout (our addition, widescreen.py):
    the 1920x1200 picture of the game's screen cut into its pieces, put
    where the layout says, with the background, frames, a message history
    and the automap around them."""

    ASPECT = "16:10"               # or "16:9": the same, the top and bottom cut off (set by main)
    LAYOUT = dict(EnhancedRenderer.LAYOUT, wide=True)
    SHOW_MAP = False
    TEXT_SCALE = 4                 # the message box's letters: 4x the original font
    COMPASS_SCALE = 7              # the map's facing letter
    MAP_ALPHA = 170                # how dark the message and map boxes are under their contents

    def __init__(self, game: Game, backend=None, pack=None, aspect: str | None = None, **kw):
        super().__init__(game, backend=backend, pack=pack, scale=6, **kw)
        import widescreen as W
        self.W = W
        self.aspect = aspect or self.ASPECT
        self.crop = W.crop_of(self.aspect)
        self.size = W.screen_size(self.aspect)
        self.state = W.State()
        self._pics = {}
        self._text = None
        self._game = None
        self.last_wide = None

    @classmethod
    def window_size(cls) -> tuple[int, int]:
        import widescreen as W
        return W.screen_size(cls.ASPECT)

    def to_game_coords(self, pos):
        return self.W.to_game(pos, self.state, self.crop)

    def to_screen_coords(self, pos):
        return self.W.to_screen(pos, self.state, self.crop)

    def draw(self, screen, game) -> None:
        self._game = game
        self.state = self._state_of(game)
        super().draw(screen, game)

    def view_rect(self):
        """(our addition: transitions.py) Where the 3D view is on the screen."""
        x, y, w, h = self.W.VIEW
        return pygame.Rect(x, y - self.crop, w, h)

    def view_overlays(self):
        """(transitions.py) The playfield's frame in the view, and the layout's frame round it."""
        out = EnhancedRenderer.view_overlays(self)
        x, y, w, h = self.W.VIEW_FRAME
        pic = self._layout_pic("ui/layout/view_frame", w, h)
        if pic is not None:
            out.append((pic, (x, y - self.crop)))
        return out

    def _book_src(self) -> dict:
        """(our fix) EOB2's spell book lies three pixels further left and one lower than EOB1's."""
        import hud
        x, y, w, h = hud.book_layout()["area"]
        sx, sy, sw, sh = self.W.SRC_BOOK
        return {} if x >= sx and x + w <= sx + sw and y + h <= sy + sh else {"book_src": (x, y, w, h)}

    def _state_of(self, game):
        party = list(getattr(game, "party", []))[:6]
        present = tuple(bool(c.present) for c in party) + (False,) * (6 - len(party))
        book = getattr(game, "book", None)
        dialog = None
        camp = getattr(game, "camp", None)
        if camp is not None and getattr(camp, "view", None) is not None:
            name = type(camp.view).__name__
            dialog = {"NpcView": "npc", "DefeatView": "box", "CutsceneView": "view",
                      "_ViewPicture": "view", "PictureView": "view"}.get(name, "menu")  # (EOB2: the lightning, the maps)
            if name == "ScriptView":             # (EOB2's script dialogues: the box; a picture across the top)
                dialog = "script_wide" if getattr(camp.view.dialogue, "width", 0) > 184 else "npc"
        elif getattr(game, "parchment", None) is not None:
            dialog = "parchment"
        inv = getattr(game, "inventory_char", None)
        return self.W.State(present=present, inventory=inv is not None,
                            inventory_side="left" if inv is not None and inv % 2 == 0 else "right",
                            book=book is not None and book.open and not book.scroll_slot, dialog=dialog,
                            **self._book_src())

    # -- the picture --
    def _layout_pic(self, key, w, h):
        """A layout picture from the hi-res folders at (w, h), or None."""
        ck = (key, w, h)
        if ck not in self._pics:
            path = self.compositor.pack.find(key)
            pic = self.compositor._load(path) if path is not None else None
            pic = self.backend.scale(pic, w, h, True) if pic is not None else None
            flat = getattr(self.backend, "flatten", None)
            self._pics[ck] = flat(pic) if pic is not None and flat else pic    # (performance)
            if pic is not None:
                self.compositor.used.add(key)
            else:
                self.compositor.missing.add(key)
        return self._pics[ck]

    def _before_dialogs(self, frame) -> None:
        import drawlist
        rec = drawlist.current
        self._base = (len(rec.ops), bytes(frame)) if rec is not None else None

    def _finish_frame(self, frame):
        import drawlist
        import hud as H
        rec = drawlist.end()
        H.layout = dict(H.ORIGINAL_LAYOUT)
        ops = rec.ops if rec else []
        self.last_frame = bytes(frame)
        pal = self.gfx.palette
        picture = self.last_picture = self.compositor.compose(ops, self.last_frame, pal)    # the game's screen at 6x
        game, W, b = self._game, self.W, self.backend
        st = self.state
        base = getattr(self, "_base", None)
        under_pic = picture                                # (what's under the camp, a letter, a dialog)
        if base is not None and st.dialog is not None and base[0] < len(ops):
            under_pic = self.compositor.compose(ops[:base[0]], base[1], pal)
        self._base = None
        boxes = self._party_picture(game) if st.inventory and game is not None else None
        out = b.new(W.SCREEN_W, W.SCREEN_H)
        back = self._layout_pic("ui/layout/background", W.SCREEN_W, W.SCREEN_H)
        if back is not None:
            b.blit(out, back, 0, 0, (0, 0, W.SCREEN_W, W.SCREEN_H))
        else:
            b.fill(out, (0, 0, W.SCREEN_W, W.SCREEN_H), (16, 18, 34), (0, 0, W.SCREEN_W, W.SCREEN_H))
        under = [p for p in W.pieces(st) if p.layer == "under"]
        over = [p for p in W.pieces(st) if p.layer == "over"]
        for p in under:
            self._put(out, boxes if p.picture == "boxes" and boxes is not None else under_pic, p)
        self._frames(out)
        if game is not None:
            self._messages(out, game)
            self._automap(out, game)
        for p in over:
            if p.name == "npc":
                self._put(out, picture, W.Piece("npc_scene", W.SRC_VIEW, W.VIEW))
            self._put(out, picture, p)
        if st.dialog is None:                              # (our addition) the chat box over the view
            EnhancedRenderer._chat_box(self, out, game, W.VIEW)
        if self.crop:
            out = b.crop(out, (0, self.crop, W.SCREEN_W, W.SCREEN_H - 2 * self.crop))
        self.last_wide = out
        return out

    def _put(self, out, picture, piece):
        s = self.SCALE
        sx, sy, sw, sh = piece.src
        dx, dy, dw, dh = piece.dst
        cut = getattr(self.backend, "view", None) or self.backend.crop   # (no copy where it can)
        part = cut(picture, (sx * s, sy * s, sw * s, sh * s))
        if (sw * s, sh * s) != (dw, dh):
            part = self.backend.scale(part, dw, dh, True)
        self.backend.blit(out, part, dx, dy, (0, 0, self.W.SCREEN_W, self.W.SCREEN_H))

    def _frames(self, out):
        """The frames round the view, the message box and the map."""
        W, b = self.W, self.backend
        full = (0, 0, W.SCREEN_W, W.SCREEN_H)
        for key, rect in (("ui/layout/view_frame", W.VIEW_FRAME), ("ui/layout/message_box", W.MESSAGE_BOX),
                          ("ui/layout/map_box", W.MAP_BOX)):
            x, y, w, h = rect
            if key != "ui/layout/view_frame":          # (the boxes are darkened under their contents)
                b.shade_polygon(out, [(x, y), (x + w, y), (x + w, y + h), (x, y + h)], (0, 0, 0), self.MAP_ALPHA)
            pic = self._layout_pic(key, w, h)
            if pic is not None:
                b.blit(out, pic, x, y, full)
            else:                                      # (a plain gold line without the picture)
                for r in ((x, y, w, 3), (x, y + h - 3, w, 3), (x, y, 3, h), (x + w - 3, y, 3, h)):
                    b.fill(out, r, (150, 120, 60), full)

    def _text_compositor(self, scale=None):
        from hires import Compositor
        scale = scale or self.TEXT_SCALE
        if not isinstance(self._text, dict):
            self._text = {}
        if scale not in self._text:
            self._text[scale] = Compositor(self.backend, self.compositor.pack, scale, False)
        return self._text[scale]

    def _write(self, out, font, lines, area, colour_of, scale=None):
        """Lines of text (in the original font's units, TEXT_SCALE - or
        `scale` - times bigger) in an area of the screen."""
        tc = self._text_compositor(scale)
        ax, ay, aw, ah = area
        part = self.backend.crop(out, area)
        for i, (text, colour) in lines:
            tc._text(part, ("text", font, text, 0, i * 7, colour_of(colour), None, None), self.gfx.palette)
        self.backend.blit(out, part, ax, ay, (0, 0, self.W.SCREEN_W, self.W.SCREEN_H))

    def _messages(self, out, game):
        """The message box: the latest messages, as many as fit."""
        import hud as H
        if self.hud is None:
            return
        f, k = self.hud.font6, self.TEXT_SCALE
        x, y, w, h = self.W.MESSAGE_BOX
        pad = 18
        rows = (h - 2 * pad) // (7 * k)
        width = self._measure(f)
        lines = self.W.message_lines(_shown(game), w - 2 * pad, rows,
                                     lambda text, room: self.W.wrap_to(text, room, width))
        self._write(out, f, list(enumerate(lines)), (x + pad, y + pad, w - 2 * pad, rows * 7 * k),
                    lambda c: H.WHITE if c is None else c)

    def _measure(self, font):
        """How wide a line comes out in the message box (TrueType or not)."""
        tc = self._text_compositor()
        ttf = tc.pack.find_font(f"ui/fonts/{font.name}") if font.name else None
        k = self.TEXT_SCALE

        def width(text):
            if ttf is not None:
                import hud as H
                got = tc._ttf_text(ttf, font, text, H.WHITE, self.gfx.palette)
                if got is not None:
                    return self.backend.size(got[0])[0]
            return len(text) * font.width * k
        return width

    def _automap(self, out, game):
        """The squares the party has been on round it, the party in the
        middle, and the way it faces as a letter at the bottom."""
        from game import DELTAS, turn
        W, b = self.W, self.backend
        x0, y0, w, h = self.W.MAP_BOX
        pad = 6
        clip = (x0 + pad, y0 + pad, x0 + w - pad, y0 + h - pad)
        cell = W.MAP_CELL
        level, p = game.level, game.player
        visited = game.visited_here() if hasattr(game, "visited_here") else None
        marks = _map_marks(game)
        cols, rows = (w - 2 * pad) // cell + 2, (h - 2 * pad) // cell + 2
        cx, cy = x0 + w // 2 - cell // 2, y0 + h // 2 - cell // 2
        for my in range(-(rows // 2), rows // 2 + 1):
            for mx in range(-(cols // 2), cols // 2 + 1):
                bx, by = p.x + mx, p.y + my
                if not level.in_bounds(bx, by) or (visited is not None and not visited[by * 32 + bx]):
                    continue
                rx, ry = cx + mx * cell, cy + my * cell
                solid = all(level.face_kind(bx, by, s) == FaceKind.WALL for s in range(4))
                b.fill(out, (rx, ry, cell, cell), MAP_SOLID if solid else
                       MAP_MARK_COLOURS.get(marks.get(by * 32 + bx, 0), MAP_OPEN), clip)
                if solid:
                    continue
                for side, (dx, dy) in DELTAS.items():
                    kind = level.face_kind(bx + dx, by + dy, turn(side, 2))
                    if kind == FaceKind.OPEN:
                        continue
                    t = 4 if kind == FaceKind.DOOR else 2
                    colour = DOOR if kind == FaceKind.DOOR else MAP_LINE
                    r = {0: (rx, ry, cell, t), 1: (rx + cell - t, ry, t, cell), 2: (rx, ry + cell - t, cell, t),
                         3: (rx, ry, t, cell)}[side]
                    b.fill(out, r, colour, clip)
        # the party: a triangle pointing the way it faces
        fx, fy = DELTAS[p.facing]
        rx_, ry_ = DELTAS[turn(p.facing, 1)]
        mx, my = cx + cell / 2, cy + cell / 2
        s = cell * 0.42
        tri = [(mx + fx * s, my + fy * s), (mx - fx * s + rx_ * s * 0.8, my - fy * s + ry_ * s * 0.8),
               (mx - fx * s - rx_ * s * 0.8, my - fy * s - ry_ * s * 0.8)]
        b.shade_polygon(out, tri, PLAYER, 255)
        # the compass: the facing's letter, top left
        if self.hud is not None:
            import hud as H
            f8 = self.hud.font8
            k = self.COMPASS_SCALE
            letter = W.FACING_LETTERS[p.facing]
            lw, lh = f8.width * k * 2, f8.height * k + 8
            self._write(out, f8, [(0, (letter, H.WHITE))], (x0 + 22, y0 + 16, lw, lh), lambda c: c, scale=k)

    def _party_picture(self, game):
        """The party's boxes drawn apart (the inventory has their place in
        the game's screen), at 6x."""
        import drawlist
        import hud as H
        from inventory import hand_usable
        frame = bytearray(self.gfx.playfield)
        H.layout = dict(H.ORIGINAL_LAYOUT, **self.LAYOUT)
        rec = drawlist.begin(frame, None)
        rec.image(("ui/playfield/background", "ui/sheets/PLAYFLD_CPS"), 320, 200, bytes(frame), 0, 0, alpha=True)
        try:
            H.draw_party(frame, self.hud, game.party, game.items, game.item_gfx, None,
                         (lambda i: (hand_usable(game, i, 0), hand_usable(game, i, 1))) if game.items else None)
        finally:
            drawlist.end()
            H.layout = dict(H.ORIGINAL_LAYOUT)
        return self.compositor.compose(rec.ops, bytes(frame), self.gfx.palette)


# Which look play() uses: "original", "enhanced", "enhanced_smooth" or "enhanced_ui" (the view
# the original's: hires.ORIGINAL_VIEW) (set by main).
GRAPHICS = "original"
# The enhanced graphics' screen: "wide" (widescreen.py, our addition) or "original" (set by main).
LAYOUT = "wide"


def make_renderer(game: Game) -> Renderer:
    """The renderer for a game: wireframe without graphics, else the
    original look or the enhanced graphics."""
    if not game.gfx:
        return Renderer()
    if GRAPHICS.startswith("enhanced"):
        import hires
        hires.ORIGINAL_VIEW = GRAPHICS == "enhanced_ui"       # (View -> Enhanced UI: the view original)
        smooth = GRAPHICS == "enhanced_smooth" or EnhancedRenderer.SMOOTH
        if LAYOUT == "wide":
            return WideRenderer(game, smooth=smooth)
        return EnhancedRenderer(game, smooth=smooth)
    return ClassicRenderer(game)


def _ops_box(ops, kx, ky, size):
    """(transitions.py) The rectangle a drawlist's ops draw in, scaled, within `size`."""
    import drawlist
    x1 = y1 = 10 ** 6
    x2 = y2 = -1
    for op in ops:
        r = drawlist._rect(op)
        if r is None:
            continue
        (a, b, c, d), _full = r
        x1, y1, x2, y2 = min(x1, a), min(y1, b), max(x2, c), max(y2, d)
    if x2 < x1:
        return pygame.Rect(0, 0, 0, 0)
    box = pygame.Rect(int(x1 * kx), int(y1 * ky), int((x2 - x1 + 1) * kx) + 2, int((y2 - y1 + 1) * ky) + 2)
    return box.clip(pygame.Rect((0, 0), size))


class ScreenPresenter:
    """Puts a 320x200 screen drawn outside the game - the main menu,
    character creation - in the window. The original look scales it; the
    enhanced graphics (our addition) redraw it with hires.Compositor from
    what was noted while it was drawn (a drawlist for the frame, or the
    buffer's drawlist.History), with anything drawn without being noted
    copied as it is (drawlist.verify), so it always shows exactly."""

    def __init__(self, screen, scale: int):
        self.enhanced = GRAPHICS.startswith("enhanced")
        self.classic_size = screen.get_size()
        self.screen, self.scale = screen, scale
        self._key = self._pic = None
        if self.enhanced:
            import hires
            from hires import Compositor, Pack
            hires.ORIGINAL_VIEW = GRAPHICS == "enhanced_ui"   # (View -> Enhanced UI)
            E = EnhancedRenderer
            if E.BACKEND is None:
                from hires_pygame import PygameBackend
                backend = PygameBackend()
            else:
                backend = E.BACKEND
            self.compositor = Compositor(backend, Pack(E.HIRES_DIRS), E.SCALE,
                                         GRAPHICS == "enhanced_smooth" or E.SMOOTH)
            self.scale = E.SCALE
            self.screen = pygame.display.set_mode((320 * E.SCALE, 200 * E.SCALE))
        self.last_picture = None

    def to_game(self, pos):
        """A window position -> the 320x200 screen's (or None outside it)."""
        x, y = pos[0] // self.scale, pos[1] // self.scale
        return (x, y) if 0 <= x < 320 and 0 <= y < 200 else None

    def picture(self, frame, palette, ops):
        """(our addition) The enhanced picture of a frame and its ops (the two
        last asked for kept)."""
        import drawlist
        frame = bytes(frame)
        key = (frame, len(ops), tuple(map(tuple, palette)))
        cache = self.__dict__.setdefault("_pics", {})
        if key not in cache:
            ops = list(ops) + [("raw",) + tile for tile in drawlist.verify(ops, frame)]
            if len(cache) >= 2:
                cache.pop(next(iter(cache)))
            cache[key] = self.compositor.compose(ops, frame, palette)
        return cache[key]

    def show_mix(self, a, b, t) -> None:
        """(our addition) Two enhanced pictures, b this much over a; flip."""
        self.screen.blit(self.compositor.b.mix(a, b, t), (0, 0))
        pygame.display.flip()

    def show(self, frame, palette, ops=None) -> None:
        """Draw the frame (with its noted ops, if any) and flip."""
        self.screen.fill(BG)
        if not self.enhanced:
            surf = image_to_surface(_Indexed(bytes(frame), palette))
            self.screen.blit(pygame.transform.scale(surf, (320 * self.scale, 200 * self.scale)), (0, 0))
        else:
            import drawlist
            frame = bytes(frame)
            ops = list(ops or [])
            key = (frame, len(ops), tuple(map(tuple, palette)))
            if key != self._key:
                ops += [("raw",) + tile for tile in drawlist.verify(ops, frame)]
                self._pic = self.compositor.compose(ops, frame, palette)
                self._key = key
            self.last_picture = self._pic
            self.screen.blit(self._pic, (0, 0))
        pygame.display.flip()

    def close(self):
        """Back to the size the caller's screen had; returns that screen."""
        if self.enhanced:
            return pygame.display.set_mode(self.classic_size)
        return self.screen


class _Indexed:
    """Minimal stand-in for assets.Image (indexed pixels + palette)."""
    def __init__(self, pixels: bytes, palette, width: int = 320, height: int = 200):
        self.pixels, self.palette, self.width, self.height = pixels, palette, width, height


def image_to_surface(image) -> pygame.Surface:
    """Turn an assets.Image (palette indices + palette) into an 8-bit surface."""
    to_surface = getattr(pygame.image, "frombytes", None) or pygame.image.fromstring
    surf = to_surface(image.pixels, (image.width, image.height), "P")
    surf.set_palette(image.palette)
    return surf


def draw_fullscreen(screen: pygame.Surface, surf: pygame.Surface) -> None:
    """Scale an image by the largest whole factor that fits, centred.

    Whole-number scaling keeps the original pixel art crisp.
    """
    sw, sh = screen.get_size()
    factor = max(1, min(sw // surf.get_width(), sh // surf.get_height()))
    scaled = pygame.transform.scale(surf, (surf.get_width() * factor, surf.get_height() * factor))
    screen.fill((0, 0, 0))
    screen.blit(scaled, ((sw - scaled.get_width()) // 2, (sh - scaled.get_height()) // 2))


def ascii_map(level: Level, player: Player) -> str:
    """Text rendering of the whole level for debugging ('#' solid, arrow = party)."""
    arrows = "^>v<"
    lines = []
    for y in range(level.height):
        row = ""
        for x in range(level.width):
            if (x, y) == (player.x, player.y):
                row += arrows[player.facing]
            elif all(level.face_kind(x, y, s) == FaceKind.WALL for s in range(4)):
                row += "#"
            elif any(level.face(x, y, s) for s in range(4)):
                row += "+"   # block with some special faces (doors, decorations)
            else:
                row += "."
        lines.append(row)
    return "\n".join(lines)
