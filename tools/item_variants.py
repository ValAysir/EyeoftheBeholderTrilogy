#!/usr/bin/env python3
# Eye of the Beholder clone in Python - tools (our addition)
"""
item_variants.py - make the distant (smaller, darker) pictures of items
lying on the floor from the near ones.

    python tools/item_variants.py hires/eob1/items/floor_large
    python tools/item_variants.py hires/eob1/items          (both floor folders)

For each size0/spriteNN.png it makes size1, size2 and size3 (as many
sizes as the original pictures have).

  By default only missing pictures are made; existing ones are kept.
      --overwrite       replace what's there
      --out DIR         write to DIR instead (same layout; DIR's own files
                        are replaced)
      --shade 0.0-1.0+  strength of the darkening (default 1.0);
                        --no-shade for none
      --sheet FILE      a preview: originals (top) over the new (bottom)
      --dry-run         say what would be written
      -v                list every picture

How it works
------------
The original pictures of the same folder are the "template" (default:
<EOB>/Assets/eob_ui_items/items/<folder>; --template to point elsewhere).

Size: the item is scaled by the original canvases' ratio (e.g. 64 -> 48 ->
32 -> 16 wide for floor_large), the same both ways, so it never gets
squashed.

Place: the item's bottom centre goes where the original small picture's
bottom centre is (where it touches the floor), so it sits where the game
expects it. If the original small picture is empty, the near picture's
place is scaled down instead.

Darkening: the tool makes each size from the original size0 the same way
and compares it with the original small picture. Taken over all items of
the folder together (one tiny picture is too freely drawn to go by), that
gives a gain per colour channel for each size, which is applied to yours.

Needs Pillow and numpy (pip install pillow numpy).
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

EXTS = (".png", ".webp", ".bmp", ".tga", ".jpg", ".jpeg")
MIN_PIXELS = 40


def load_rgba(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGBA")).astype(np.float32)


def save_rgba(arr: np.ndarray, path: Path) -> None:
    Image.fromarray(np.clip(arr + 0.5, 0, 255).astype(np.uint8), "RGBA").save(path)


def find(folder: Path, stem: str) -> Path | None:
    for ext in EXTS:
        p = folder / (stem + ext)
        if p.exists():
            return p
    return None


def box(img: np.ndarray):
    """Opaque part as (x0, y0, x1, y1) in pixels, or None."""
    m = img[..., 3] > 0
    if not m.any():
        return None
    ys, xs = np.where(m)
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def resized(tex: np.ndarray, w: int, h: int) -> np.ndarray:
    """High-quality resize of a premultiplied float RGBA array."""
    w, h = max(1, int(w)), max(1, int(h))
    if (w, h) == (tex.shape[1], tex.shape[0]):
        return tex
    chans = [Image.fromarray(np.ascontiguousarray(tex[..., c]), "F").resize((w, h), Image.LANCZOS)
             for c in range(4)]
    return np.clip(np.stack([np.asarray(c) for c in chans], -1), 0, 255)


def place(src: np.ndarray, src_box, k: float, out_w: int, out_h: int, anchor) -> np.ndarray:
    """src's opaque part, scaled by k, with its bottom centre at anchor
    (x, y in output pixels), on an out_w x out_h see-through canvas."""
    x0, y0, x1, y1 = src_box
    crop = src[y0:y1, x0:x1].copy()
    crop[..., :3] *= crop[..., 3:4] / 255.0           # premultiply
    cw = max(1, int(round((x1 - x0) * k)))
    ch = max(1, int(round((y1 - y0) * k)))
    small = resized(crop, cw, ch)
    out = np.zeros((out_h, out_w, 4), np.float32)
    left = int(round(anchor[0] - cw / 2))
    top = int(round(anchor[1] - ch))
    # clip to the canvas
    sx0, sy0 = max(0, -left), max(0, -top)
    dx0, dy0 = max(0, left), max(0, top)
    w = min(cw - sx0, out_w - dx0)
    h = min(ch - sy0, out_h - dy0)
    if w > 0 and h > 0:
        out[dy0:dy0 + h, dx0:dx0 + w] = small[sy0:sy0 + h, sx0:sx0 + w]
    a = out[..., 3:4]
    out[..., :3] = np.where(a > 0.5, out[..., :3] * 255.0 / np.maximum(a, 1e-6), 0)
    return out


def make(src, src_box, t0_size, t_dst, scale):
    """One smaller picture. src_box is src's opaque box; t0_size the
    original size0 canvas (w, h); t_dst the original small picture (for
    its canvas and where the item touches the floor); scale = src pixels
    per original pixel."""
    th, tw = t_dst.shape[:2]
    k_canvas = tw / t0_size[0]                    # original's own ratio for this size
    out_w, out_h = int(round(tw * scale)), int(round(th * scale))
    tb = box(t_dst)
    if tb is not None:
        anchor = ((tb[0] + tb[2]) / 2 * scale, tb[3] * scale)
    else:                                          # empty original: scale the near place
        x0, _, x1, y1 = src_box
        cx = (x0 + x1) / 2 / scale
        bottom = t0_size[1] - y1 / scale
        anchor = (cx * k_canvas * scale, (th - bottom * k_canvas) * scale)
    return place(src, src_box, k_canvas, out_w, out_h, anchor)


def item_folders(path: Path):
    """Folders holding size0, size1, ... (the path itself or those under it)."""
    if (path / "size0").is_dir():
        return [path]
    return sorted(p for p in path.iterdir() if p.is_dir() and (p / "size0").is_dir())


def guess_template(folder: Path) -> Path | None:
    kind = folder.name
    here = Path(__file__).resolve().parent
    bases = [here.parent.parent / "Assets", here.parent / "Assets"]
    bases += [q / "Assets" for q in folder.resolve().parents]
    for base in bases:
        cand = base / "eob_ui_items" / "items" / kind
        if (cand / "size0").is_dir():
            return cand
    return None


def run(folder: Path, template: Path, args, stats, rows):
    sizes = sorted(int(m.group(1)) for p in template.iterdir()
                   if p.is_dir() and (m := re.fullmatch(r"size(\d+)", p.name)) and int(m.group(1)) > 0)
    names = sorted({p.stem for p in (folder / "size0").iterdir() if p.suffix.lower() in EXTS})
    print(f"{folder.name}: {len(names)} items, sizes {', '.join(map(str, sizes))}  (originals: {template})")

    # 1. the darkening per size: all items pooled
    pooled = {s: [np.zeros(3), np.zeros(3)] for s in sizes}
    for name in names:
        t0p = find(template / "size0", name)
        if not t0p:
            continue
        t0 = load_rgba(t0p)
        b0 = box(t0)
        if b0 is None:
            continue
        for s in sizes:
            tp = find(template / f"size{s}", name)
            if not tp:
                continue
            t = load_rgba(tp)
            ref = make(t0, b0, (t0.shape[1], t0.shape[0]), t, 1.0)
            m = (t[..., 3] > 0) & (ref[..., 3] > 127)
            pooled[s][0] += t[..., :3][m].sum(0)
            pooled[s][1] += ref[..., :3][m].sum(0)
    gains = {}
    for s, (orig, made) in pooled.items():
        if made.min() > 255 * MIN_PIXELS:
            g = np.clip(orig / np.maximum(made, 1.0), 0.05, 1.5)
            gains[s] = 1 + (g - 1) * args.shade
            print(f"  size{s}: darkened to {', '.join(f'{v:.0%}' for v in gains[s])} (R, G, B)")

    # 2. the pictures
    for name in names:
        srcp = find(folder / "size0", name)
        t0p = find(template / "size0", name)
        if not srcp or not t0p:
            print(f"  {name}: no original size0, skipped")
            stats["skipped"] += 1
            continue
        src, t0 = load_rgba(srcp), load_rgba(t0p)
        sb = box(src)
        if sb is None:
            print(f"  {name}: size0 is see-through, skipped")
            stats["skipped"] += 1
            continue
        scale = src.shape[1] / t0.shape[1]
        for s in sizes:
            tp = find(template / f"size{s}", name)
            if not tp:
                continue
            t = load_rgba(tp)
            pic = make(src, sb, (t0.shape[1], t0.shape[0]), t, scale)
            if s in gains and args.shade > 0:
                pic[..., :3] = np.clip(pic[..., :3] * gains[s], 0, 255)
            rel = Path(f"size{s}") / f"{name}.png"
            dest = (args.out / folder.name if args.out else folder) / rel
            label = f"{folder.name}/{rel.as_posix()}"
            if dest.exists() and not (args.overwrite or args.out):
                stats["kept"] += 1
                if args.verbose:
                    print(f"    {label:36s} kept (exists)")
            else:
                if not args.dry_run:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    save_rgba(pic, dest)
                stats["written"] += 1
                if args.verbose:
                    print(f"    {label:36s} {pic.shape[1]}x{pic.shape[0]}")
            if rows is not None:
                big = np.asarray(Image.fromarray(t.astype(np.uint8), "RGBA").resize(
                    (pic.shape[1], pic.shape[0]), Image.NEAREST)).astype(np.float32)
                rows.append((big, pic))


def make_sheet(rows, path: Path, per_row=12):
    pad = 8
    lines = [rows[i:i + per_row] for i in range(0, len(rows), per_row)]
    width = pad + max(sum(r[1].shape[1] + pad for r in line) for line in lines)
    heights = [max(r[1].shape[0] for r in line) for line in lines]
    sheet = Image.new("RGBA", (width, pad + sum(2 * h + 3 * pad for h in heights)), (60, 60, 70, 255))
    y = pad
    for line, h in zip(lines, heights):
        x = pad
        for tmpl, new in line:
            for yy, arr in ((y, tmpl), (y + h + pad, new)):
                im = Image.fromarray(np.clip(arr + 0.5, 0, 255).astype(np.uint8), "RGBA")
                sheet.alpha_composite(im, (x, yy))
            x += new.shape[1] + pad
        y += 2 * h + 3 * pad
    sheet.save(path)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Make floor items' distant pictures from size0.")
    ap.add_argument("path", type=Path, help="e.g. hires/eob1/items/floor_large, or hires/eob1/items")
    ap.add_argument("--template", type=Path, help="folder of the original pictures (one item folder)")
    ap.add_argument("--out", type=Path, help="write here instead (same layout)")
    ap.add_argument("--overwrite", "--force", action="store_true", help="replace pictures that are there")
    ap.add_argument("--shade", type=float, default=1.0, help="darkening strength (default 1.0)")
    ap.add_argument("--no-shade", action="store_true", help="no darkening")
    ap.add_argument("--sheet", type=Path, help="also write a preview sheet")
    ap.add_argument("--dry-run", action="store_true", help="say what would be written, write nothing")
    ap.add_argument("-v", "--verbose", action="store_true", help="list every picture")
    args = ap.parse_args(argv)
    if args.no_shade:
        args.shade = 0.0
    if not args.path.is_dir():
        sys.exit(f"no such folder: {args.path}")
    folders = item_folders(args.path)
    if not folders:
        sys.exit(f"no size0 folder in {args.path} (or in folders under it)")
    if args.template and len(folders) > 1:
        sys.exit("--template goes with one item folder (e.g. .../items/floor_large)")
    if args.out:
        print(f"writing to: {args.out}")
    elif not args.overwrite:
        print("only filling in missing pictures (--overwrite to replace, --out to write elsewhere)")
    stats = {"written": 0, "kept": 0, "skipped": 0}
    rows = [] if args.sheet else None
    for folder in folders:
        template = args.template or guess_template(folder)
        if not template:
            print(f"{folder.name}: can't find the original pictures (use --template), skipped")
            continue
        run(folder, template, args, stats, rows)
    verb = "would be written" if args.dry_run else "written"
    print(f"done: {stats['written']} {verb}, {stats['kept']} kept" +
          (f", {stats['skipped']} skipped" if stats["skipped"] else ""))
    if stats["kept"] and not args.overwrite and not args.out:
        print("  (existing pictures were kept: --overwrite replaces them, --out writes elsewhere)")
    if rows:
        make_sheet(rows, args.sheet)
        print(f"preview: {args.sheet}")


if __name__ == "__main__":
    main()
