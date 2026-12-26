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


"""(trilogy build) Step E13: the asset export for EOB2 - everything EOB2 draws, sorted into
common (the same picture as EOB1's, under the same name) and eob2; named as the game asks for
them; EOB1's export unchanged. Skips without EOB2_DATA."""
from _env import SRC, DATA, OUT, DATA2, STUBS  # (paths: see _env.py)
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if ok or len(repr(got)) < 300 else repr(got)[:300],
          "" if ok else f"(wanted {want!r})"[:400])


def export(*args):
    r = subprocess.run([sys.executable, str(Path(SRC) / "export_assets.py"), *args], cwd=OUT,
                       capture_output=True, text=True, timeout=1800)
    return r


def tree(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): hashlib.md5(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


# EOB1's export, unchanged (the reference made before E13 by the same command: EOB1_EXPORT_BASE)
base = os.environ.get("EOB1_EXPORT_BASE")
with tempfile.TemporaryDirectory() as tmp:
    r = export("--data-dir", DATA, "--out", tmp)
    expect("EOB1: the export runs", (r.returncode, r.stderr[-300:]), (0, ""))
    if base:
        a, b = tree(Path(base)), tree(Path(tmp))
        expect("EOB1: the same files, byte for byte, as before E13",
               ([k for k in a if a[k] != b.get(k)][:5], [k for k in b if k not in a][:5]), ([], []))
    else:
        print("skip: EOB1_EXPORT_BASE not set (the byte-for-byte check)")

if not DATA2:
    print("skip: EOB2_DATA not set")
    print("ok" if not fails else f"{fails} failed")
    sys.exit(1 if fails else 0)

sys.path.insert(0, STUBS + "/fakepg")
sys.path.insert(0, SRC)
dest = Path(tempfile.mkdtemp())
r = export("--game", "eob2", "--data-dir", DATA2, "--eob1-data", DATA, "--out", str(dest))
expect("EOB2: the export runs", (r.returncode, r.stderr[-400:]), (0, ""))
expect("... sorted into common and eob2, with the README and the names list at the top",
       sorted(p.name for p in dest.iterdir()), ["README.txt", "common", "eob2", "hires_names.csv"])
names = {}
for part in ("common", "eob2"):
    for p in (dest / part).rglob("*.png"):
        names.setdefault(p.relative_to(dest / part).with_suffix("").as_posix().lower(), []).append(part)
expect("... no picture in both", [k for k, v in names.items() if len(v) > 1][:5], [])

# common: exactly the pictures EOB1's export has, the same, under the same name
with tempfile.TemporaryDirectory() as tmp:
    export("--data-dir", DATA, "--out", tmp)
    one = tree(Path(tmp))
    com = tree(dest / "common")
    expect("common: each the same file as EOB1's", [k for k in com if one.get(k) != com[k]][:5], [])
    two = tree(dest / "eob2")
    expect("eob2: none the same as EOB1's", [k for k in two if k.endswith(".png") and one.get(k) == two[k]][:5], [])
    expect("there is a common part (the shared item icons, at least some)",
           sum(1 for k in com if k.startswith("items/icons/")) > 0, True)

# Every picture EOB2 asks for while drawing (every level and sub-level, the party turning on its
# start square and on a few others, the inventory and the stats) is in the export.
import games
games.select("eob2")
import pygame
import renderer
import drawlist
import game as G
from assets import load_level_infos, load_level
from hires_pillow import PillowBackend
import hires

HIRES_ONLY = ("ui/layout/", "ui/hud/button_", "ui/hud/box_select", "ui/hud/slot_select", "ui/hud/row_select",
              "eob1/")


def wanted(op) -> list:
    out = []
    for k in op[1]:
        name = k if isinstance(k, str) else k[0] if isinstance(k, tuple) and k and isinstance(k[0], str) else None
        if name:
            out.append(name.lower())
    return out


missing = {}
asked = set()
r = renderer.EnhancedRenderer(G.new_game_from(DATA2, graphics=True), backend=PillowBackend(), pack=hires.Pack(),
                              scale=1, layout={})
screen = pygame.display.set_mode(r.size)
seen_ops = []
_compose = r.compositor.compose
r.compositor.compose = lambda ops, *a, **k: (seen_ops.extend(ops), _compose(ops, *a, **k))[1]
for lv in range(1, games.current().num_levels + 1):
    for sub in range(len(load_level_infos(DATA2, lv))):
        level = load_level(DATA2, lv, sub)
        g = G.Game(level, G.Player(0, 0, 0), data_dir=DATA2, load_graphics=True)
        r.game = g
        spots = [(x, y) for y in range(32) for x in range(32) if level.is_open_block(x, y)][::37][:8]
        for (x, y) in spots:
            for facing in range(4):
                g.player.x, g.player.y, g.player.facing = x, y, facing
                r._last_key = None
                seen_ops.clear()
                r.draw(screen, g)
                for op in seen_ops:
                    if op[0] != "image":
                        continue
                    _w, _h, pix, alpha = op[2]
                    if not any(alpha if isinstance(alpha, (bytes, bytearray, list)) else pix):
                        continue                          # (an empty piece: nothing to redraw)
                    keys = wanted(op)
                    if not keys or any(keys[0].startswith(p) for p in HIRES_ONLY):
                        continue
                    asked.add(keys[0])
                    if not any(k in names for k in keys):
                        missing.setdefault(keys[0], f"level {lv}{'abcdef'[sub - 1] if sub else ''}")
expect("the walk asked for pictures", len(asked) > 100, True)
expect("every picture EOB2 asked for on the walk is in the export", sorted(missing.items())[:10], [])
games.select("eob1")

print("ok" if not fails else f"{fails} failed")
sys.exit(1 if fails else 0)
