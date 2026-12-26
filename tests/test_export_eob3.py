"""(our addition) EOB3 in the export tool (export_eob3.py; export_assets --game eob3): every
EYE.RES and film picture as PNG in the game's colours, the shared faces at EOB1/2's keys,
sanitised names, JSON per folder, palettes. Needs EOB3_DATA."""
import json
import os
import struct
import sys
import tempfile
import zlib
from pathlib import Path
from _env import SRC, DATA3  # (paths: see _env.py)
sys.path.insert(0, SRC)

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL") + " " + label, got if len(repr(got)) < 300 else repr(got)[:300],
          "" if ok else f"(wanted {want!r})")


if not DATA3 or not (Path(DATA3) / "EYE.RES").is_file():
    print("skip: EOB3_DATA needed")
    sys.exit(0)


def read_png(p):
    """(w, h, [(r, g, b, a)]) of a PNG written by export_assets.write_png (RGBA, filter 0)."""
    b = p.read_bytes()
    w, h = struct.unpack(">II", b[16:24])
    i, idat = 8, b""
    while i < len(b):
        n = struct.unpack(">I", b[i:i + 4])[0]
        if b[i + 4:i + 8] == b"IDAT":
            idat += b[i + 8:i + 8 + n]
        i += 12 + n
    raw = zlib.decompress(idat)
    px = []
    for y in range(h):
        row = raw[y * (1 + 4 * w) + 1:(y + 1) * (1 + 4 * w)]
        px += [tuple(row[k:k + 4]) for k in range(0, 4 * w, 4)]
    return w, h, px


import export_assets
import export_eob3 as E
import faces
import eob3_faces
from aesop.res import ResFile
from aesop.bitmap import Shapes

eye = Path(DATA3) / "EYE.RES"
res = ResFile(eye)
tmp = Path(tempfile.mkdtemp(prefix="eob3export"))
x = export_assets.Exporter(DATA3, tmp)
got = E.export_res(x, eye)

shapes_total = 0
for n in res.numbers():
    try:
        d = res.entry(n).data
    except Exception:
        continue
    if d[:4] == b"1.10":
        shapes_total += Shapes(d).count
pngs = [p for p in tmp.rglob("*.png") if not p.relative_to(tmp).as_posix().startswith(("palettes/", "eob3/fonts/"))]
expect("every shape written", (len(pngs), got["pictures"]), (shapes_total, shapes_total))

w, h, px = read_png(tmp / "common/portraits/characters/portrait00.png")
expect("face 0 at its shared key, 32x32", (w, h), (32, 32))
expect("face 49's key (EOB1's NPC name, spaces kept)", (tmp / "common" / (faces.hires_key(49) + ".png")).is_file(), True)
fw, fh, frgb = eob3_faces.load_rgb(eye)[3]
w, h, px = read_png(tmp / "common/portraits/characters/portrait03.png")
expect("face 3's colours match eob3_faces'", [p[:3] for i, p in enumerate(px) if i % 32 < fw][:fw * fh], frgb)
expect("NPC portraits in eob3/", len(list((tmp / "eob3/portraits/npcs").glob("*.png"))), 13)

fixed = set(E.compose(res, "Fixed palette", []))


def colours(folder_glob):
    out = set()
    for p in tmp.glob(folder_glob):
        out |= {q[:3] for q in read_png(p)[2] if q[3]}
    return out


mino = colours("eob3/monsters/minotaur*/*.png") | colours("eob3/monsters/minotaur*.png")
withp = set(E.compose(res, "Fixed palette", ["Minotaur palette"]))
expect("monster uses its palette", (bool(mino), mino <= withp, mino <= fixed), (True, True, False))
forest = colours("eob3/walls/forest_walls/*.png")
expect("walls use their region's", (bool(forest), forest <= set(E.compose(res, "Fixed palette", ["Forest palette"]))),
       (True, True))
rels = [p.relative_to(tmp).as_posix() for p in pngs]
expect("no two pictures share a path", len(rels), len(set(rels)))
bad = [r for r in rels if not r.startswith("common/") and any(c in r for c in " '")]
expect("paths sanitised", bad[:5], [])
pal = list((tmp / "palettes").glob("*.png"))
expect("palettes written (55 swatches + JSON)", (len(pal), (tmp / "palettes" / "palettes.json").is_file()), (55, True))
missing = []
for folder in {p.parent for p in pngs}:
    js = list(folder.glob("*.json"))
    listed = set()
    for j in js:
        for e in json.loads(j.read_text()).get("pictures", []):
            listed.add(e["file"])
            if not {"resource", "shape", "size", "offset", "palette"} <= set(e):
                missing.append((j.name, e.get("file")))
    missing += [str(p) for p in folder.glob("*.png") if p.name not in listed]
expect("JSON per folder lists every PNG with its details", missing[:5], [])
expect("a font sheet", len(list((tmp / "eob3/fonts").glob("*.png"))) > 0, True)
# (final review) scenes take 80-colour palettes, and every one is used; nothing marked exact
# uses band colours (0xB0+) with no band palette laid in; the monsters without a palette of
# their own get a stand-in, marked guessed
pals = E.palettes(res)
scene_bands = {}
for n in res.numbers():
    nm = res.name(n) or ""
    try:
        d = res.entry(n).data
    except Exception:
        continue
    if d[:4] != b"1.10" or nm.startswith("Portrait "):
        continue
    folder, stem, bands, base, known = E.classify(nm, Shapes(d).count, pals)
    if folder == "scenes":
        scene_bands[nm] = [b for b, _ in bands]
bad = {k: v for k, v in scene_bands.items() if any(pals[b].count != 80 for b in v)}
used80 = {b for v in scene_bands.values() for b in v}
expect("scene band palettes are 80-colour ones", bad, {})
expect("every 80-colour palette used by a scene", sorted(p for p in pals if pals[p].count == 80 and p not in used80), [])
unmarked = []
for j in tmp.glob("eob3/**/pictures.json"):
    for e in json.loads(j.read_text())["pictures"]:
        if "(guessed)" in e["palette"] or "+" in e["palette"] or not e["palette"].startswith("Fixed"):
            continue                       # (a full base like Reward's covers every colour)
        d = res.entry(e["number"]).data
        px, m = Shapes(d).decode_masked(e["shape"])
        if any(p >= 0xB0 for p, k in zip(px, m) if k):
            unmarked.append(e["resource"])
expect("nothing marked exact uses band colours with no band laid in", sorted(set(unmarked)), [])
dk = json.loads((tmp / "eob3/monsters/death_knight/pictures.json").read_text())["pictures"][0]
dkc = {q[:3] for q in read_png(tmp / "eob3/monsters/death_knight/00.png")[2] if q[3]}
expect("a monster without its own palette: a stand-in, marked guessed", ("(guessed)" in dk["palette"], len(dkc) > 3), (True, True))

# --- the films ---
from aesop.gff import GffFile, decode_bmp
fx = export_assets.Exporter(DATA3, tmp)
fg = E.export_films(fx, Path(DATA3))
for film in ("INTRO", "LICH", "DARK", "FINALE"):
    path = next(p for p in Path(DATA3).iterdir() if p.name.upper() == film + ".GFF")
    gff = GffFile(path)
    want = sum(len(decode_bmp(gff.chunk(t, n))) for t in ("BMP", "BMA") for n in gff.numbers(t))
    folder = tmp / "eob3/films" / film.lower()
    js = [e for e in json.loads((folder / "film.json").read_text())["pictures"] if "file" in e] \
        if (folder / "film.json").is_file() else []
    expect(f"{film}: every picture chunk written, and listed", (len(list(folder.glob("*.png"))), len(js)), (want, want))
from aesop.gff import decode_bma
intro = GffFile(next(p for p in Path(DATA3).iterdir() if p.name.upper() == "INTRO.GFF"))
frames = sum(len(decode_bma(intro.chunk("BMA", n))) for n in intro.numbers("BMA"))
comp = sorted((tmp / "eob3/films/intro/composed").glob("*.png"))
cover = lambda p: sum(1 for q in read_png(p)[2] if q[3])
expect("INTRO's animation frames also built up in full (composed/)", (len(comp), cover(comp[40]) >= cover(comp[0])),
       (frames, True))
flat = []
for p in sorted((tmp / "eob3/films").glob("*/bmp*.png")):
    gf = GffFile(next(q for q in Path(DATA3).iterdir() if q.name.upper() == p.parent.name.upper() + ".GFF"))
    num, k = int(p.stem[3:6]), int(p.stem[7:9])
    pic = decode_bmp(gf.chunk("BMP", num))[k]
    if len({c for c, m in zip(pic.pixels, pic.mask) if m}) < 2:
        continue                           # (a one-colour picture is one colour)
    if len({q[:3] for q in read_png(p)[2] if q[3]}) == 1:
        flat.append(p.relative_to(tmp).as_posix())
expect("(final review) no film picture comes out one flat colour (faded-in pictures sampled)", flat[:5], [])
# --- the command line (only the EOB3 folder known) ---
import subprocess
cli = Path(tempfile.mkdtemp(prefix="eob3cli")) / "eob3_assets"
env = {k: v for k, v in os.environ.items() if k not in ("EOB_DATA", "EOB2_DATA")}
r = subprocess.run([sys.executable, str(Path(SRC) / "export_assets.py"), "--game", "eob3", "--data-dir", DATA3,
                    "--out", str(cli), "--zip"], capture_output=True, text=True, timeout=1800, env=env, cwd=str(cli.parent))
expect("the CLI exports EOB3 (only the EOB3 folder)", (r.returncode, r.stderr[-300:]), (0, ""))
readme = (cli / "README.txt").read_text() if (cli / "README.txt").is_file() else ""
expect("README: the shared faces are the masters; the guessed pictures listed",
       ("master" in readme.lower(), "temple_altar" in readme), (True, True))
names = (cli / "hires_names.csv").read_text().splitlines() if (cli / "hires_names.csv").is_file() else []
expect("hires_names: the shared face at 32x32 (192x192)", "common/portraits/characters/portrait00,32,32,192,192" in names, True)
expect("hires_names: no reference pictures (composed frames, fonts)",
       [n for n in names if "/composed/" in n or "eob3/fonts/" in n][:3], [])
zips = sorted(p.name for p in cli.parent.glob("*.zip"))
expect("the six zips", zips, sorted(f"eob3_{g}.zip" for g in ("walls", "monsters", "ui_items", "portraits", "scenes", "films")))
print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
