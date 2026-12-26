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
transitions.py - Smooth movement (our addition, trilogy build): the view
slides between squares instead of jumping, its pieces moving by how far
off they are.

The view is drawn in layers (scene.LAYERS: the floor and ceiling, then
each depth's walls, doors, decorations, items and monsters - the
renderers' view_layers) for where the party was and where it is now; then
for a moment each layer moves as its square does:

    A step forward  each old layer grows from its depth's place on the
                    screen (FRONT: the front wall's rectangle there) to the
                    next nearer's, and the new view's layer for that square
                    makes the same move from where it was: they meet, the
                    old fading out as the new fades in - near walls sweep
                    out past the edges, far ones grow slowly, new ones come
                    out of the distance.
    A step back     the same, the other way.
    A sidestep      each layer slides a square's width at its depth: near
                    things fast, far things slowly.
    A turn          the view pans (a turn on the spot has no parallax).

The floor and ceiling cross-fade (the original mirrors them each step). The
frames over the view (the renderers' view_overlays) are put back on top.

It's only a picture: the party has moved already (the game is as without
it), and anything the player does meanwhile happens at once - a move during
a slide starts the next from what's showing. Not across a level change, a
teleporter, stairs or a turn about, nor while a dialog, a letter or the
camp covers the view.

Off unless switched on (ENABLED: the launcher's "Movement", the camp's
Preferences). To remove it: the main loop's call, the two settings rows,
the renderers' view_layers / view_overlays, scene.render_layer, and this file.
"""

from __future__ import annotations

ENABLED = False
TURN_MS = 150                  # a turn's pan
SIDE_MS = 160                  # a sidestep
STEP_MS = 200                  # a step forward or back

# The front wall's rectangle (x1, y1, x2, y2 of the 176 x 120 view) at each depth - where a
# square's things are on the screen (scene.build_grid's front pieces: depth 3 at tile columns
# 8-14 / rows 3-8, depth 2 at 6-16 / 2-10, depth 1 at 3-19 / 1-13). Depth 0 (the party's own
# square) and those beyond carry on as the nearer ones grow: x1.6 wide, x1.5 high, the middle
# lower by 8; depth 4 the other way.
FRONT = {
    4: (73.6, 27.5, 102.4, 52.5),
    3: (64, 24, 112, 64),
    2: (48, 16, 128, 80),
    1: (24, 8, 152, 104),
    0: (-14.4, -8, 190.4, 136),
    -1: (-75.8, -36, 251.8, 180),
}
VIEW_W, VIEW_H = 176, 120

# The squares a step moves, by facing (north, east, south, west) - game.DELTAS
_DELTAS = {0: (0, -1), 1: (1, 0), 2: (0, 1), 3: (-1, 0)}


def classify(before, after):
    """The move between two poses (level id, x, y, facing): "turn_left",
    "turn_right", "forward", "back", "left", "right" - or None (no move,
    or one that isn't a single step or turn)."""
    if before is None or after is None or before[0] != after[0]:
        return None
    _l, x0, y0, f0 = before[:4]
    _l, x1, y1, f1 = after[:4]
    if (x0, y0) == (x1, y1):
        if f1 == (f0 + 1) % 4:
            return "turn_right"
        if f1 == (f0 + 3) % 4:
            return "turn_left"
        return None
    if f0 != f1:
        return None
    d = (x1 - x0, y1 - y0)
    for kind, turn in (("forward", 0), ("right", 1), ("back", 2), ("left", 3)):
        if d == _DELTAS[(f0 + turn) % 4]:
            return kind
    return None


def _ease(t: float) -> float:
    """Gentle at both ends."""
    return t * t * (3 - 2 * t)


def length_of(kind: str) -> int:
    return TURN_MS if kind.startswith("turn") else SIDE_MS if kind in ("left", "right") else STEP_MS


class Transitions:
    """Watches the party's pose each frame; on a single step or turn, shows
    the view's layers moving from the old pose to the new for a moment."""

    def __init__(self):
        self.pose = None
        self.anim = None           # (kind, old layers, new layers, start ms)
        self._cache = {}           # a pose's layers: {key: layers} (the last two)

    def reset(self) -> None:
        self.pose, self.anim, self._cache = None, None, {}

    def _key(self, game, xyf):
        """What a view's layers depend on: the pose, the walls, what lies about,
        the monsters' places (not their animation)."""
        items = getattr(game, "items", None)
        mons = getattr(game, "monsters", None)
        mkey = tuple((m.block, m.pos, m.dir) for m in mons.monsters if m.block) if mons else ()
        return (id(game.level), xyf, hash(tuple(map(tuple, game.level.faces))),
                items.changes if items is not None else 0, mkey, len(getattr(game, "flying", ())),
                len(getattr(game, "ice_storms", ())))

    def _layers(self, renderer, game, xyf):
        key = self._key(game, xyf)
        got = self._cache.get(key)
        if got is None:
            got = prepare(renderer.view_layers(game, xyf))
            if len(self._cache) >= 2:
                self._cache.pop(next(iter(self._cache)))
            self._cache[key] = got
        return got

    def after_draw(self, screen, renderer, game, now_ms: int) -> None:
        """After the renderer has drawn the frame: if a move has just been
        made, draw the slide over the view's rectangle."""
        rect = renderer.view_rect() if ENABLED and hasattr(renderer, "view_layers") else None
        if rect is None:
            if self.pose is not None:
                self.reset()
            return
        import pygame
        p = game.player
        pose = (id(game.level), p.x, p.y, p.facing)
        covered = (getattr(game, "camp", None) is not None or getattr(game, "parchment", None) is not None
                   or getattr(game, "defeated", False))
        if covered:
            self.anim, self.pose = None, pose
            return
        if pose != self.pose:
            kind = classify(self.pose, pose)
            if kind:
                old = self._layers(renderer, game, self.pose[1:])
                new = self._layers(renderer, game, pose[1:])
                self.anim = (kind, old, new, now_ms) if old and new else None
            else:
                self.anim = None
            self.pose = pose
        if self.anim is None:
            return
        kind, old, new, start = self.anim
        t = (now_ms - start) / length_of(kind)
        if t >= 1:
            self.anim = None
            return
        view = screen.subsurface(pygame.Rect(rect).clip(screen.get_rect()))
        draw(view, kind, old, new, max(0.0, t))
        for pic, (x, y) in renderer.view_overlays():
            screen.blit(pic, (x, y))


def prepare(layers):
    """A pose's layers made quick to move about, once: each cut to the part that
    shows - (layer, picture, box: where that part was, the whole view's size) -
    in the screen's pixel format; the floor and ceiling without alpha."""
    if not layers:
        return layers
    import pygame
    screen_set = pygame.display.get_surface() is not None
    out = []
    for layer in layers:
        which, pic = layer[0], layer[1]
        full = pic.get_rect()
        if which == "back":
            if pic.get_flags() & pygame.SRCALPHA:
                plain = pygame.Surface(full.size)
                plain.blit(pic, (0, 0))
                pic = plain
            out.append((which, pic.convert() if screen_set else pic, full))
            continue
        box = layer[2] if len(layer) > 2 else pic.get_bounding_rect()    # (a renderer may know it)
        part = None
        if box.w and box.h:
            part = pic.subsurface(box)
            part = part.convert_alpha() if screen_set else part.copy()
        out.append((which, part, box))
    return out


_FLATS: dict = {}               # (the last turn's views, laid flat once: id(layers) -> (layers, picture))


def _flat(layers, size):
    got = _FLATS.get(id(layers))
    if got is not None and got[0] is layers:
        return got[1]
    if len(_FLATS) >= 4:
        _FLATS.clear()
    import pygame
    out = pygame.Surface(size)
    out.fill((0, 0, 0))
    for _which, pic, box in layers:
        if pic is not None:
            out.blit(pic, box.topleft)
    _FLATS[id(layers)] = (layers, out)
    return out


def _blit(view, part, pos, a: float, fresh: bool) -> None:
    """Draw at a fraction of its strength (`fresh`: a picture made for this
    frame, whose strength can be set in place)."""
    if a < 0.999:
        if not fresh:
            part = part.copy()
        part.set_alpha(round(255 * max(0.0, a)))
    view.blit(part, pos)


def _place(view, layer, native, target, a: float) -> None:
    """Draw a prepared layer (picture, box) so that its depth's rectangle
    `native` lands on `target` (both in the 176 x 120 view's units), at
    strength `a`."""
    import pygame
    pic, box = layer
    if a <= 0.001 or pic is None:
        return
    w, h = view.get_size()
    kx, ky = w / VIEW_W, h / VIEW_H
    fx = (target[2] - target[0]) / (native[2] - native[0])
    fy = (target[3] - target[1]) / (native[3] - native[1])
    ox = (target[0] - native[0] * fx) * kx
    oy = (target[1] - native[1] * fy) * ky
    x, y = round(ox + box.x * fx), round(oy + box.y * fy)
    if abs(fx - 1) < 0.002 and abs(fy - 1) < 0.002:
        _blit(view, pic, (x, y), a, False)
        return
    sw, sh = max(1, round(box.w * fx)), max(1, round(box.h * fy))
    vis = pygame.Rect(x, y, sw, sh).clip(view.get_rect())
    if not vis.w or not vis.h:
        return
    # only the part that will show: cut first, then scaled
    src = pygame.Rect(int((vis.x - x) / fx), int((vis.y - y) / fy), int(vis.w / fx) + 2, int(vis.h / fy) + 2)
    src = src.clip(pic.get_rect())
    if not src.w or not src.h:
        return
    part = pygame.transform.scale(pic.subsurface(src), (max(1, round(src.w * fx)), max(1, round(src.h * fy))))
    _blit(view, part, (x + round(src.x * fx), y + round(src.y * fy)), a, True)


def _lerp(a, b, e):
    return tuple(p + (q - p) * e for p, q in zip(a, b))


def draw(view, kind: str, old, new, t: float, front=None) -> None:
    """The view part way (t: 0..1) through a move, from the old layers to the new (`front`:
    the depths' rectangles - EOB3's own, aesop.slides3.FRONT3; else FRONT)."""
    FRONT_ = front or FRONT
    e = _ease(t)
    w, h = view.get_size()
    if kind.startswith("turn"):
        a, b = _flat(old, (w, h)), _flat(new, (w, h))
        shift = round(w * e)
        if kind == "turn_right":                   # the world moves left: the new comes in on the right
            view.blit(a, (-shift, 0))
            view.blit(b, (w - shift, 0))
        else:
            view.blit(a, (shift, 0))
            view.blit(b, (shift - w, 0))
        return
    old_d = {which: (pic, box) for which, pic, box in old}
    new_d = {which: (pic, box) for which, pic, box in new}
    out_a, in_a = min(1.0, 2 * (1 - e)), min(1.0, 2 * e)   # (old full till half way; new full from there)
    view.blit(old_d["back"][0], (0, 0))
    _blit(view, new_d["back"][0], (0, 0), e, False)
    if kind in ("left", "right"):
        sign = 1 if kind == "right" else -1        # stepping right: the world moves left
        for d in (3, 2, 1, 0):
            rect = FRONT_[d]
            step = (rect[2] - rect[0]) * sign
            _place(view, old_d[d], rect, _shifted(rect, -step * e), out_a)
            _place(view, new_d[d], rect, _shifted(rect, step * (1 - e)), in_a)
        return
    # forward: the old layer at depth d and the new at d - 1 are the same square, moving
    # from FRONT_[d] to FRONT_[d - 1]; back: the old at d and the new at d + 1, from d to d + 1
    nearer = kind == "forward"
    pairs = [(d, d - 1, FRONT_[d], FRONT_[d - 1]) for d in (4, 3, 2, 1, 0)] if nearer else \
            [(d, d + 1, FRONT_[d], FRONT_[d + 1]) for d in (3, 2, 1, 0, -1)]
    for od, nd, start, end in pairs:
        at = _lerp(start, end, e)
        if od in old_d:
            _place(view, old_d[od], FRONT_[od], at, out_a)
        if nd in new_d:
            _place(view, new_d[nd], FRONT_[nd], at, in_a)


def _shifted(rect, dx):
    return (rect[0] + dx, rect[1], rect[2] + dx, rect[3])
