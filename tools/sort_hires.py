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

"""tools/sort_hires.py - sort an older flat hi-res folder into the trilogy
build's layout (our addition). Run only when you want it:

    python tools/sort_hires.py HIRES_DIR            (lists what it would move)
    python tools/sort_hires.py HIRES_DIR --apply    (moves them)

What every game shares goes to common/ (the interface and fonts: ui/..., the
faces: portraits/...); everything else is EOB1's and goes to eob1/. Files
already in common/ or a game's folder are left alone, and a move whose
target exists is skipped and reported - nothing is ever overwritten.
The game finds the pictures either way (see paths.hires_dirs).
"""
from __future__ import annotations

import sys
from pathlib import Path

SHARED = ("ui", "portraits")                       # -> common/
SORTED = ("common", "eob1", "eob2", "eob3")        # already sorted: left alone


def plan(root: Path) -> list[tuple[Path, Path]]:
    """(from, to) for every file to move."""
    root = Path(root)
    moves = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        top = rel.parts[0].lower()
        if len(rel.parts) == 1 or top in SORTED:
            continue                               # (files at the top, and sorted folders)
        moves.append((path, root / ("common" if top in SHARED else "eob1") / rel))
    return moves


def main(argv: list[str]) -> int:
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 1
    root, apply = Path(argv[0]), "--apply" in argv
    moved = skipped = 0
    for src, dst in plan(root):
        if dst.exists():
            print(f"skip  {src.relative_to(root)}: {dst.relative_to(root)} already exists")
            skipped += 1
            continue
        print(f"{'move' if apply else 'would move'}  {src.relative_to(root)} -> {dst.relative_to(root)}")
        if apply:
            dst.parent.mkdir(parents=True, exist_ok=True)
            src.replace(dst)
            moved += 1
    print(f"{moved} moved, {skipped} skipped" if apply else "(nothing moved: add --apply to move them)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
