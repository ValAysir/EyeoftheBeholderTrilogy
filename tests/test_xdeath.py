from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys; sys.path.insert(0, SRC)
from PIL import Image
import hud as H
from game import Game, Player
from assets import load_level
D = DATA
OUT = (OUT + '/seq/')
hudg = H.load_hud_graphics(D)
from scene import SceneBuilder, VIEW_W, VIEW_H
def shot(g):
    view = SceneBuilder(g.level, g.gfx, g.item_gfx, g).render(g.player.x, g.player.y, g.player.facing)
    frame = bytearray(g.gfx.playfield)
    for r in range(VIEW_H): frame[r*320:r*320+VIEW_W] = view[r*VIEW_W:(r+1)*VIEW_W]
    H.draw_party(frame, hudg, g.party, g.items, g.item_gfx, None, None)
    if g.parchment is not None: H.draw_parchment(frame, hudg, g.parchment, g.parchment_page)
    if g.camp: g.camp.draw(frame, hudg)
    img = Image.frombytes('P', (320, 200), bytes(frame)); img.putpalette([v for rgb in g.gfx.palette for v in rgb])
    return img.convert('RGB')
for kind, lvl, pos in (('xdeath', 12, (15, 21, 0)), ('portal', 11, (10, 10, 0))):
    g = Game(load_level(D, lvl), Player(*pos), data_dir=D, load_graphics=True)
    g.start_sequence(kind)
    frames = []
    t = 0
    while g.camp is not None and t < 60000:
        g.update(55); t += 55
        if t % 440 == 0: frames.append(shot(g))
    frames.append(shot(g))
    print(kind, 'ran %.1fs' % (t / 1000), 'ending', g.ending, 'parchment', g.parchment is not None)
    if g.parchment:
        import hud
        print('pages', len(hud.parchment_pages(g.parchment)))
        g.parchment_next(); frames.append(shot(g)); g.parchment_next(); g.parchment_next(); g.update(55)
        print('menu_request', g.menu_request)
    frames = frames[::max(1, len(frames) // 15)][:15] + frames[-2:]
    sheet = Image.new('RGB', (320 * 4, 200 * ((len(frames) + 3) // 4)))
    for i, im in enumerate(frames): sheet.paste(im, ((i % 4) * 320, (i // 4) * 200))
    sheet.save(OUT + kind + '.png')
