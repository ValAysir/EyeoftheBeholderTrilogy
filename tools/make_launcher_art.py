"""Make the launcher's shrunk art.  Needs Pillow (build-time only).

    python tools/make_launcher_art.py <source folder> <output folder>

Source folder holds EOB1.jpg EOB2.jpg EOB3.png and EOB1Logo.png EOB2Logo.png
EOB3Logo.png.  Output: <game>_cover.jpg (480 tall), <game>_logo.png (800 wide),
<game>_backdrop.jpg (1280x800, blurred and darkened) and launcher.ttf.
"""
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter

COVERS = {"eob1": "EOB1.jpg", "eob2": "EOB2.jpg", "eob3": "EOB3.png"}
LOGOS = {"eob1": "EOB1Logo.png", "eob2": "EOB2Logo.png", "eob3": "EOB3Logo.png"}
FONT = Path(__file__).resolve().parent.parent / "hires/common/ui/fonts/font8.ttf"


def main(src: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for g, name in COVERS.items():
        im = Image.open(src / name).convert("RGB")
        w = round(im.width * 480 / im.height)
        im.resize((w, 480), Image.LANCZOS).save(out / f"{g}_cover.jpg", quality=85)
        # backdrop: 16:10 centre crop of the cover, blurred and dimmed
        bw = im.width
        bh = round(bw * 800 / 1280)
        top = max(0, (im.height - bh) // 2) if bh < im.height else 0
        crop = im.crop((0, top, bw, min(im.height, top + bh)))
        bd = crop.resize((1280, 800), Image.LANCZOS).filter(ImageFilter.GaussianBlur(12))
        ImageEnhance.Brightness(bd).enhance(0.35).save(out / f"{g}_backdrop.jpg", quality=80)
    for g, name in LOGOS.items():
        im = Image.open(src / name).convert("RGBA")
        h = round(im.height * 800 / im.width)
        im.resize((800, h), Image.LANCZOS).save(out / f"{g}_logo.png", optimize=True)
    shutil.copyfile(FONT, out / "launcher.ttf")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
