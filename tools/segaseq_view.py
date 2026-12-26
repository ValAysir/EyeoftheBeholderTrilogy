"""(our addition) Look at a Sega CD cutscene: `python tools/segaseq_view.py <EYE folder or .cue> <scene> <out folder> [seconds ...]`
writes a PNG (2x) of the scene at each of those seconds (default: every 2 s), played on a simulated clock."""
import os
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")


def main(argv):
    import pygame
    import segacd
    import segaseq
    import segavdp
    import struct
    src = Path(argv[0])
    cue = src if src.suffix.lower() == ".cue" else segacd.find_disc(src)
    scene_no, out = int(argv[1]), Path(argv[2])
    out.mkdir(parents=True, exist_ok=True)
    disc = segacd.Disc(cue)
    visual = segacd.read_file(disc, "VISUAL")
    mprog = segacd.read_file(disc, "MPROG")
    words = list(struct.unpack_from(">960H", mprog, segacd.PALETTE_TABLE))
    pygame.init()
    shots = sorted({float(a) for a in argv[3:]}) or None
    vdp = segavdp.VDP(words)
    import segatext
    font = segacd.read_file(disc, "FONTK12")
    vdp.font = segatext.SegaFont(font) if font else None
    clock, n, log = 0, 0, []
    for sid in segaseq.chain(scene_no):
        it = segaseq.Interpreter(segaseq.load_scene(visual, sid), vdp, random.Random(1), chained=sid != scene_no)
        end = 0
        while True:
            more = it.tick(clock)
            t = clock / 1000
            want = (shots and shots and shots[0] <= t) if shots else (int(t) % 2 == 0 and int(t * 60) % 120 == 0)
            if want:
                if shots:
                    shots.pop(0)
                big = pygame.transform.scale(vdp.surface.convert(24), (640, 448))
                pygame.image.save(big, str(out / f"s{sid:02d}_{t:06.2f}.png"))
                n += 1
            clock += 1000 / 60
            if not more or clock > 400000:
                break
    print(f"{n} pictures in {out}")


if __name__ == "__main__":
    main(sys.argv[1:])
