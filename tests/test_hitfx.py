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

"""(our addition) hitfx in EOB1 and EOB2: a slash as a character strikes - by the weapon - and the damage on the monster
struck; only when switched on, over the view alone, gone when the party turns or moves, in every kind of graphics."""
from _env import SRC, DATA, DATA2, OUT  # (paths: see _env.py)
import os
import random
import sys
os.environ["SDL_VIDEODRIVER"] = "dummy"
sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


import pygame
import actions as A
import camp
import game as GM
import games
import hitfx
import paths
import renderer as R
from game import block_of
from monsters import MODE_HUNT

pygame.init()
pygame.display.set_mode((640, 400))

# --- by itself
fx = hitfx.HitFx()
fx.swing(hitfx.LARGE, 7)
fx.hit(7, 5)
expect("switched off: nothing", bool(fx), False)
hitfx.ENABLED = True
expect("the slash by the weapon: fists, a dagger, a sword, a halberd, a two-handed one",
       [hitfx.size_of(*w) for w in ((2, False), (4, False), (8, False), (10, False), (6, True))],
       ["small", "small", "medium", "large", "large"])
fx.pose((1, 2, 3, 0))
fx.where = {7: (40, 20, 60, 90)}
fx.swing(hitfx.LARGE, 7)
for n in (5, 0, 12):
    fx.hit(7, n)
expect("two hurts on one monster, side by side; one of nothing isn't told", [(s["damage"], s["slot"]) for s in fx.splats], [(5, 0), (12, 1)])
fx.where = {}
fx.update(hitfx.SWING_MS[hitfx.LARGE])
expect("the slash over, the numbers still there (it may have died)", (fx.swings, len(fx.splats), fx._at(fx.splats[0])), ([], 2, (40, 20, 60, 90)))
fx.update(hitfx.SPLAT_MS)
expect("... over", bool(fx), False)
fx.swing(hitfx.SMALL)
fx.pose((1, 2, 3, 1))
expect("the party turned: gone", bool(fx), False)
for smooth in (True, False):
    sizes = [max(max(s.get_bounding_rect().size) for s in
                 [hitfx.slash_picture(pygame, z, hitfx.LENGTH[z], False, t / 8, smooth) for t in range(1, 8)])
             for z in (hitfx.SMALL, hitfx.MEDIUM, hitfx.LARGE)]
    expect(f"three sizes ({'smooth' if smooth else 'pixels'})", sizes[0] < sizes[1] < sizes[2], True)


# --- in the games
def fight(gid, data, make, name):
    games.select(gid)
    R.EnhancedRenderer.HIRES_DIRS = tuple(paths.hires_dirs(None, gid))
    g = GM.new_game_from(data, graphics=True)
    p = g.player
    m = next(m for m in g.monsters.monsters if m.block)
    for other in g.monsters.monsters:
        other.block = 0
    x, y = g.level.ahead(p.x, p.y, p.facing)
    for bx, by in ((p.x, p.y), (x, y)):
        g.level.faces[by][bx] = (0, 0, 0, 0)
    m.block, m.pos, m.mode, m.hp, m.hp_max = block_of(x, y), 4, MODE_HUNT, 500, 500
    r = make(g)
    size = r.window_size() if hasattr(r, "window_size") else (1280, 800)
    screen = pygame.Surface(size)
    r.draw(screen, g)
    r.draw_hits(screen, g)
    plain = screen.copy()
    rect = r.view_rect()
    c = g.party[0]
    sword = next(i for i, it in enumerate(g.items.items) if i and it.type == 1)
    c.inventory[0] = g.items.duplicate(sword)
    g.combat.character_hits = lambda *a, **k: True
    g.combat.monster_damage = lambda *a, **k: 17
    A.use_weapon(g, 0, 0, c.inventory[0])
    got = [(s["size"], s["key"] == id(m), s["flip"]) for s in g.hitfx.swings], [(s["damage"], s["key"] == id(m)) for s in g.hitfx.splats]
    expect(f"{name}: a sword's blow: a slash and the damage, on it", got, ([("medium", True, False)], [(17, True)]))
    g.hitfx.update(150)
    m.flags &= ~2                                      # (the flash over: only ours is different)
    r.draw(screen, g)
    before = screen.copy()
    r.draw_hits(screen, g)
    pygame.image.save(screen, os.path.join(OUT, f"hitfx_{name.replace(' ', '_')}.png"))
    a, b = pygame.surfarray.array3d(before).astype(int), pygame.surfarray.array3d(screen).astype(int)
    d = abs(a - b).max(axis=2) > 8
    inside = d[rect.x:rect.right, rect.y:rect.bottom].sum()
    expect("... over the view, and nowhere else", (bool(inside > rect.w * rect.h // 100), int(d.sum() - inside)), (True, 0))
    green = b[:, :, 1] - b[:, :, [0, 2]].max(axis=2) > 50
    more = green & (d > 0)
    expect("... the green splat in it", bool(more.sum() > 30), True)
    g.camp = object()
    again = before.copy()
    r.draw_hits(again, g)
    expect("... not over a menu", pygame.image.tobytes(again, "RGB") == pygame.image.tobytes(before, "RGB"), True)
    g.camp = None
    m.block = 0
    g.hitfx.clear()
    c.disabled_slots = 0
    c.inventory[0] = 0
    A.use_weapon(g, 0, 0, 0)
    expect("... a fist at nothing: a small one, no number", ([(s["size"], s["key"]) for s in g.hitfx.swings], g.hitfx.splats),
           ([("small", None)], []))
    g.hitfx.clear()
    hitfx.ENABLED = False
    c.disabled_slots = 0
    A.use_weapon(g, 0, 0, 0)
    expect("... switched off: none", bool(g.hitfx), False)
    hitfx.ENABLED = True


from hires_pygame import PygameBackend
MAKERS = (("original", lambda g: R.ClassicRenderer(g)), ("enhanced", lambda g: R.EnhancedRenderer(g, backend=PygameBackend())),
          ("wide", lambda g: R.WideRenderer(g, backend=PygameBackend())))
for gid, data in (("eob1", DATA),) + ((("eob2", DATA2),) if DATA2 else ()):
    for name, make in MAKERS:
        fight(gid, data, make, f"{gid} {name}")

# --- the switch
class G:
    pref_music = pref_sounds = True
    god_mode = False


import audio
saved = {}
audio.save_settings = lambda **k: saved.update(k)
labels = [t for t, _v in camp.preference_labels(G())]
expect("Preferences: the line", [t for t in labels if "Hit" in t], ["Hit effects are ON"])
camp.toggle_preference(G(), 9)
expect("... chosen: off, and kept", (hitfx.ENABLED, saved), (False, {"hit_effects": False}))
for n in (9, 10):
    b = camp._main_buttons([str(i) for i in range(n)])
    bottom = b[-2].rect[1] + b[-2].rect[3] if hasattr(b[0], "rect") else 0
    expect(f"... {n} lines end above Exit", bottom <= 128, True)
print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
