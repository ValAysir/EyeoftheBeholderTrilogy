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

"""tools/reference_harness/view_refs.py - our first-person views against ScummVM's
(our addition: the trilogy build, step E2).

ScummVM, patched (view/eob_view_ref.patch), draws a list of views and saves them;
this keeps their SHA-1s in tests/data/view_refs.json, which tests/test_view_refs.py
checks our SceneBuilder against. Only the hashes go into the repo, never pictures.

Building the reference ScummVM (once; only for making references, nothing else
needs it):

    git clone https://github.com/scummvm/scummvm && cd scummvm
    git apply .../tools/reference_harness/view/eob_view_ref.patch
    mkdir ../svbuild && cd ../svbuild
    ../scummvm/configure --backend=null --disable-all-engines --enable-engine=kyra,eob \\
        --disable-mt32emu --disable-fluidsynth --disable-mad --disable-vorbis --disable-flac \\
        --disable-png --disable-jpeg --disable-theoradec --disable-faad --disable-mpeg2 \\
        --disable-a52 --disable-freetype2 --disable-fribidi --disable-libcurl --disable-sdlnet \\
        --disable-tts --disable-cloud --disable-enet --disable-taskbar --disable-updates \\
        --disable-debug --enable-release --disable-detection-full
    make -j2

Then:

    python view_refs.py make --scummvm ../svbuild/scummvm --extrapath ../scummvm/dists/engine-data \\
        --game eob2 DATA_DIR [--out DIR]       (writes that game's part of the fixture)
    python view_refs.py diff --game eob2 [--flags 0x41 --flags 0x55] DATA_DIR REF_DIR OUT_DIR
        (pictures of every view that differs, ScummVM's on the left)

The ini the tool writes sets importOrigSaves=false: ScummVM otherwise asks about
importing original saves, and with the null backend that dialog waits for ever.
The patch draws each view as drawScene does (generateBlockDrawingBuffer,
drawVcnBlocks) but calls drawSceneShapes with chosen draw flags, so the layers can
be checked one at a time (FLAG_SETS).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

SRC = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(SRC))

import assets  # noqa: E402
import games  # noqa: E402
from assets import FaceKind  # noqa: E402

FIXTURE = SRC / "tests" / "data" / "view_refs.json"
SCUMMVM_GAME = {"eob1": "eob", "eob2": "eob2"}
# drawSceneShapes' draw flags, one more layer each: tiles only; + decorations and
# the teleporter; + doors and the wall of force; + items; + monsters.
FLAG_SETS = (0x00, 0x41, 0x55, 0x57, 0x5F)
DELTAS = ((0, -1), (1, 0), (0, 1), (-1, 0))


def _open(level, x, y) -> bool:
    return level.in_bounds(x, y) and not all(level.face_kind(x, y, s) == FaceKind.WALL for s in range(4))


def _facing_it(level, block) -> tuple[int, int] | None:
    """An open block next to `block` and the direction that looks at it."""
    bx, by = block % 32, block // 32
    for d, (dx, dy) in enumerate(DELTAS):
        x, y = bx - dx, by - dy
        if _open(level, x, y):
            return y * 32 + x, d
    return None


def positions(data_dir, game_id: str, level_no: int, sub: int) -> list[tuple[int, int]]:
    """The (block, direction) views checked on a level and sub-level."""
    games.select(game_id)
    game = games.current()
    level = assets.load_level(data_dir, level_no, sub=sub)
    rng = random.Random(f"{game_id}/{level_no}/{sub}")
    out = []
    lv, sb, sx, sy, sf = game.start
    if (lv, sb) == (level_no, sub):
        out.append((sy * 32 + sx, sf))
    opens = [(x, y) for y in range(32) for x in range(32) if _open(level, x, y)]
    edge = [(x, y) for x, y in opens if x in (0, 31) or y in (0, 31)]
    for x, y in rng.sample(opens, min(4, len(opens))) + rng.sample(edge, min(1, len(edge))):
        out += [(y * 32 + x, d) for d in range(4)]
    table = level.info.monster_table if level.info and sub == 0 else b""
    monster_blocks = [struct.unpack_from("<H", table, k + 2)[0] for k in range(0, len(table), 14)
                      if table[k] != 0xFF]
    from items import load_items
    world = load_items(data_dir)
    item_blocks = [it.block & 0x3FF for i, it in enumerate(world.items)
                   if i and it.level == level_no and it.block > 0]
    # The wall of force (EOB2's wall 74) where a maze has one from the start.
    force = getattr(games.T, "WALL_OF_FORCE_WALL", None)
    force_blocks = [y * 32 + x for y in range(32) for x in range(32)
                    if force is not None and force in level.faces[y][x]]
    for blocks in ([b for b in monster_blocks if b], item_blocks, force_blocks):
        found = 0
        for b in sorted(set(blocks)):
            view = _facing_it(level, b)
            if view and found < 4:
                out.append(view)
                found += 1
    seen, unique = set(), []
    for v in out:
        if v not in seen:
            seen.add(v)
            unique.append(v)
    return unique


_scenes: dict = {}


def _scene(data_dir, game_id, level_no, sub):
    """Our SceneBuilder for a level as the game sets it up when it arrives there."""
    key = (str(data_dir), game_id, level_no, sub)
    if key not in _scenes:
        _scenes.clear()
        games.select(game_id)
        import monsters as M
        from items import load_items
        from scene import SceneBuilder
        level = assets.load_level(data_dir, level_no, sub=sub)
        infos = assets.load_level_infos(data_dir, level_no)
        gfx = assets.load_level_graphics(data_dir, level.info, earlier=infos[:sub])
        world = load_items(data_dir)
        world.enter_level(level_no)
        # A level's starting monsters belong to its main part; a sub-level's come
        # from its scripts (the patch clears them for sub-levels too).
        monsters = M.parse_level_monsters(level.info, random.Random(0)) if sub == 0 else M.MonsterWorld()
        objects = SimpleNamespace(items=world, flying=[], monsters=monsters,
                                  monster_gfx=M.load_monster_graphics(data_dir, level.info))
        _scenes[key] = (SceneBuilder(level, gfx, assets.load_item_graphics(data_dir), objects), gfx)
    return _scenes[key]


def our_view(data_dir, game_id: str, level: int, sub: int, block: int, facing: int, flags: int) -> bytes:
    """Our 176x120 view, as palette indices."""
    games.select(game_id)
    scene, _gfx = _scene(data_dir, game_id, level, sub)
    return scene.render(block % 32, block // 32, facing, flags)


def our_palette(data_dir, game_id: str, level: int, sub: int) -> bytes:
    """The level's palette as our LevelGraphics has it, back in 6-bit values."""
    games.select(game_id)
    _scene_, gfx = _scene(data_dir, game_id, level, sub)
    return bytes(c >> 2 for rgb in gfx.palette for c in rgb)


def _levels(data_dir, game_id):
    games.select(game_id)
    for n in range(1, games.current().num_levels + 1):
        for s in range(len(assets.load_level_infos(data_dir, n))):
            yield n, s


def make(game_id: str, data_dir, scummvm, extrapath, out_dir) -> dict:
    """Run ScummVM over every level, sub-level, position and flag set: the fixture's
    part for this game, {"views": {"L/S/B/D/F": sha1}, "palettes": {"L/S": sha1}}."""
    out_dir = Path(out_dir) / game_id
    out_dir.mkdir(parents=True, exist_ok=True)
    lines, keys = [], []
    for n, s in _levels(data_dir, game_id):
        for block, d in positions(data_dir, game_id, n, s):
            for f in FLAG_SETS:
                key = f"{n}/{s}/{block}/{d}/{f}"
                keys.append(key)
                lines.append(f"{n} {s} {block} {d} {f} {out_dir / key.replace('/', '_')}.raw")
    (out_dir / "list.txt").write_text("\n".join(lines) + "\n")
    gid = SCUMMVM_GAME[game_id]
    ini = out_dir / "scummvm.ini"
    ini.write_text(f"[scummvm]\n\n[{gid}]\ngameid={gid}\nengineid=kyra\npath={Path(data_dir).resolve()}\n"
                   "importOrigSaves=false\n")
    import os
    env = dict(os.environ, EOB_VIEW_REF=str(out_dir / "list.txt"))
    subprocess.run([str(scummvm), f"--config={ini}", f"--extrapath={extrapath}", gid],
                   env=env, check=True, capture_output=True, timeout=3600)
    views, palettes = {}, {}
    for key in keys:
        raw = (out_dir / (key.replace("/", "_") + ".raw")).read_bytes()
        views[key] = hashlib.sha1(raw[:176 * 120]).hexdigest()
        n, s = key.split("/")[:2]
        palettes[f"{n}/{s}"] = hashlib.sha1(raw[176 * 120:176 * 120 + 768]).hexdigest()
    return {"views": views, "palettes": palettes}


def diff(game_id: str, data_dir, ref_dir, out_dir, flags=None) -> int:
    """Pictures of every view ours draws differently: ScummVM's left, ours right."""
    from PIL import Image
    ref_dir, out_dir = Path(ref_dir) / game_id, Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    refs = json.loads(FIXTURE.read_text())[game_id]["views"]
    count = 0
    for key in refs:
        n, s, b, d, f = map(int, key.split("/"))
        if flags is not None and f not in flags:
            continue
        raw = (ref_dir / (key.replace("/", "_") + ".raw")).read_bytes()
        ours = our_view(data_dir, game_id, n, s, b, d, f)
        if ours == raw[:176 * 120]:
            continue
        pal = bytes(((v & 63) << 2) | ((v & 63) >> 4) for v in raw[176 * 120:])
        sheet = Image.new("RGB", (176 * 2 + 4, 120))
        for i, px in enumerate((raw[:176 * 120], ours)):
            im = Image.frombytes("P", (176, 120), px)
            im.putpalette(pal)
            sheet.paste(im.convert("RGB"), (i * 180, 0))
        sheet.resize((sheet.width * 2, 240), Image.NEAREST).save(out_dir / f"{key.replace('/', '_')}.png")
        count += 1
    print(f"{count} views differ")
    return count


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Our views against ScummVM's")
    sub = ap.add_subparsers(dest="cmd", required=True)
    mk = sub.add_parser("make")
    mk.add_argument("--scummvm", required=True)
    mk.add_argument("--extrapath", required=True)
    mk.add_argument("--game", required=True, choices=sorted(SCUMMVM_GAME))
    mk.add_argument("--out", default=str(Path(tempfile.gettempdir()) / "view_refs"))
    mk.add_argument("data_dir")
    df = sub.add_parser("diff")
    df.add_argument("--game", required=True, choices=sorted(SCUMMVM_GAME))
    df.add_argument("--flags", type=lambda t: int(t, 0), action="append", help="only these draw flags (repeat for more)")
    df.add_argument("data_dir")
    df.add_argument("ref_dir")
    df.add_argument("out_dir")
    a = ap.parse_args(argv)
    if a.cmd == "make":
        part = make(a.game, a.data_dir, a.scummvm, a.extrapath, a.out)
        fixture = json.loads(FIXTURE.read_text()) if FIXTURE.exists() else {}
        fixture[a.game] = part
        FIXTURE.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE.write_text(json.dumps(fixture, indent=0, sort_keys=True) + "\n")
        print(f"{a.game}: {len(part['views'])} views, {len(part['palettes'])} palettes")
        return 0
    diff(a.game, a.data_dir, a.ref_dir, a.out_dir, a.flags)
    return 0


if __name__ == "__main__":
    sys.exit(main())
