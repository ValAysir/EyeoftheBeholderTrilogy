from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys, shutil; sys.path.insert(0, SRC)
from PIL import Image
import saveload, menus
from camp import Event
from hud import load_hud_graphics
D = DATA
OUT = (OUT + '/sl/')
import os; os.makedirs(OUT, exist_ok=True)
saveload.SAVE_DIR = __import__('pathlib').Path(OUT) / 'saves'
shutil.rmtree(saveload.SAVE_DIR, ignore_errors=True)
saveload.import_original(D)
print('slots', saveload.slot_names())
hud = load_hud_graphics(D)
bg, pal = menus.main_menu_background(D)
def snap(name, d):
    buf = bytearray(bg); d.draw(buf, hud)
    p = Image.frombytes('P', (320, 200), bytes(buf)); p.putpalette([c for rgb in pal for c in rgb])
    p.convert('RGB').resize((640, 400), Image.NEAREST).save(OUT + name + '.png')
def tick(d, n=1):
    for _ in range(n): d.tick(33)
view = menus.MainMenuView(bg)
d = menus.Dialog(menus._main_menu(view))
snap('01_menu', d)
d.send(Event('move', 100, 177)); snap('02_hover', d)
d.send(Event('key', key='up')); d.send(Event('key', key='enter')); tick(d, 10)
snap('03_load', d)
d.send(Event('move', 20, 20 + 17 + 5)); d.send(Event('click', 20, 20 + 17 + 5)); tick(d, 5)
snap('04_empty', d)
d.send(Event('key', key='enter')); tick(d, 5)
d.send(Event('click', 20, 25)); tick(d, 5)
print('result', d.done, d.result)
# Load it, then save into slot 3 via save_menu
g = saveload.load_slot(D, 0)
print('loaded', g.level_number, (g.player.x, g.player.y), [c.name for c in g.party if c.present])
s = menus.Dialog(menus.save_menu(g))
s.send(Event('click', 20, 20 + 2 * 17 + 5)); tick(s, 5)
for ch in 'my save': s.send(Event('key', key=ch))
tick(s, 3); snap('05_typing', s)
s.send(Event('key', key='enter')); tick(s, 5)
print('saved', s.done, s.result, saveload.slot_names())
s = menus.Dialog(menus.save_menu(g))
s.send(Event('click', 20, 25)); tick(s, 5); snap('06_overwrite', s)
s.send(Event('key', key='n')); tick(s, 5); s.send(Event('key', key='esc')); tick(s, 5)
print('cancel', s.done, s.result)
dd = menus.DefeatDialog(); snap('07_defeat', dd)
dd.send(Event('key', key='x')); tick(dd, 2); dd.send(Event('click', 20, 20 + 2 * 17 + 5)); tick(dd, 5)
print('defeat', dd.done, dd.load_slot, dd.to_main_menu)
g3 = saveload.load_slot(D, 2); print('slot3', g3.level_number, (g3.player.x, g3.player.y))

# (our addition) Classic: capitals. Enter on an empty name (a controller's A): a default name.
# With the enhanced graphics' font: small letters kept.
import datetime
import hud as H
assert saveload.slot_names()[2] == 'MY SAVE', saveload.slot_names()
s = menus.Dialog(menus.save_menu(g))
s.send(Event('key', key='down')); s.send(Event('key', key='down')); s.send(Event('key', key='down'))
s.send(Event('key', key='enter')); tick(s, 5)
s.send(Event('key', key='enter')); tick(s, 5)
want = menus.default_name(g)
assert s.done and s.result and saveload.slot_names()[3] == want, (saveload.slot_names(), want)
assert want.startswith((f"Level {g.level_number} ", f"Lv{g.level_number} ")), want   # (Lv when the date is long)
now = datetime.datetime(2026, 11, 8, 11, 12)
assert menus.default_name(type('G', (), {'level_number': 3})(), now) == 'Level 3 8 Nov 11:12'
now = datetime.datetime(2026, 11, 28, 11, 12)                 # (too long for 19 letters: "Lv")
assert menus.default_name(type('G', (), {'level_number': 3})(), now) == 'Lv3 28 Nov 11:12'
long_ = menus.default_name(type('G', (), {'level_number': 12})(), now)
assert long_ == 'Lv12 28 Nov 11:12' and len(long_) <= menus.NAME_MAX, long_
H.TEXT_WIDTH = lambda f, t: len(t) * 4
s = menus.Dialog(menus.save_menu(g))
for _ in range(4): s.send(Event('key', key='down'))
s.send(Event('key', key='enter')); tick(s, 5)
for ch in 'Before Boss': s.send(Event('key', key=ch))
s.send(Event('key', key='enter')); tick(s, 5)
H.TEXT_WIDTH = None
assert saveload.slot_names()[4] == 'Before Boss', saveload.slot_names()
print('save names ok', saveload.slot_names())
