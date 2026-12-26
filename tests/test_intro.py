from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys, time; sys.path.insert(0, SRC)
from PIL import Image
import sequences as S
D = DATA
OUT = (OUT + '/seq/')
seq = S.SeqScreen(D)
t0 = time.time(); clock = 0; frames = []; next_snap = 0; worst = 0
gen = S.intro(seq)
n = 0
while True:
    t1 = time.time()
    try:
        w = next(gen)
    except StopIteration:
        break
    worst = max(worst, time.time() - t1)
    n += 1
    if clock >= next_snap:
        im = Image.frombytes('P', (320, 200), bytes(seq.pages[0])); im.putpalette([c for rgb in seq.palette for c in rgb])
        frames.append((clock, im.convert('RGB')))
        next_snap += 3000
    clock += w
print('frames', n, 'intro length %.1fs' % (clock / 1000), 'compute %.1fs' % (time.time() - t0), 'worst step %.3fs' % worst)
cols = 5
sheet = Image.new('RGB', (320 * cols, 200 * ((len(frames) + cols - 1) // cols)))
for i, (c, im) in enumerate(frames):
    sheet.paste(im, ((i % cols) * 320, (i // cols) * 200))
sheet.save(OUT + 'intro_sheet.png')
print(len(frames))
