from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys, random
sys.path.insert(0, SRC)
from PIL import Image
import chargen as CG
from camp import Event
from hud import load_hud_graphics
D = DATA
OUT = (OUT + '/cg/')
hud = load_hud_graphics(D)
g = CG.CharGen(D, hud, random.Random(5))

def snap(name):
    p = Image.frombytes('P', (320, 200), bytes(g.screen))
    p.putpalette([c for rgb in g.palette for c in rgb])
    p.convert('RGB').resize((960, 600), Image.NEAREST).save(OUT + name + '.png')

def tick(n=1, dt=33):
    for _ in range(n): g.tick(dt)
def key(k): g.send(Event('key', key=k)); tick(5)
def click(x, y): g.send(Event('move', x, y)); g.send(Event('click', x, y)); tick(10)

tick(10); snap('01_party')
key('enter'); tick(10); snap('02_race')
click(160, 80 + 8 * 6 + 2)       # DWARF MALE
tick(5); snap('03_class')
print('race', g.chars[0].race_sex, 'menu', g.menu['count'])
key('esc'); tick(5); snap('03b_back_to_race')
key('down'); key('enter'); tick(5)   # HUMAN FEMALE (item 1)
print('race', g.chars[0].race_sex)
key('enter'); tick(5); snap('04_align')   # first class = FIGHTER
key('down'); key('enter'); tick(10)       # NEUTRAL GOOD
c = g.chars[0]
print('class', c.cls, 'align', c.alignment)
snap('05_faces')
key('right'); tick(5); snap('05b_faces_next')
click(176 + 32 * 2 + 5, 70); tick(5)
print('portrait', c.portrait)
snap('06_stats')
print(c.strength, c.strength_ext, c.intelligence, c.wisdom, c.dexterity, c.constitution, c.charisma, 'AC', c.armor_class, 'HP', c.hp, c.levels, c.experience)
key('r'); tick(5); snap('07_reroll')
print(c.strength, c.strength_ext, c.intelligence, c.wisdom, c.dexterity, c.constitution, c.charisma, 'AC', c.armor_class, 'HP', c.hp)
key('m'); tick(5); snap('08_modify')
for _ in range(30): key('plus')
print('str after +', c.strength, c.strength_ext)
snap('08b_str_max')
key('down'); key('down'); key('down')   # dex
for _ in range(20): key('minus')
print('dex', c.dexterity, 'ac', c.armor_class, g.min_stats[:6], g.max_stats[:6])
key('down')  # con
for _ in range(20): key('plus')
print('con', c.constitution, 'hp', c.hp)
key('down'); key('down')  # hp
for _ in range(50): key('plus')
print('hp max', c.hp, g.min_stats[6], g.max_stats[6])
snap('09_modified')
key('o'); tick(5); snap('10_after_modify')
key('k'); tick(5); snap('11_name')
for ch in 'tanis': key(ch)
snap('12_typing')
key('enter'); tick(10); snap('13_party1')
print('name', repr(c.name))
assert c.name == 'TANIS', c.name                # (the original: capitals)
tick(3)
print('frame', g.frame, [g.screen[0x3F*320+x] for x in range(0x10, 0x31, 4)])
# make three more quickly: box 1 (right), 2, 3
import itertools
def make(box_click, race_line, class_line, align_line, name):
    click(*box_click); tick(5)
    click(160, 80 + 8 * race_line + 2); tick(10)
    click(160, 80 + 8 * class_line + 2); tick(10)
    click(160, 80 + 8 * align_line + 2); tick(10)
    click(176 + 5, 70); tick(5)
    key('k'); tick(5)
    for ch in name: key(ch)
    key('enter'); tick(10)
make((80, 70), 4, 3, 0, 'elf')     # half-elf male, 4th class allowed
make((20, 130), 6, 2, 0, 'dwarfy')    # dwarf male
snap('14_three')
for c in g.chars: print(c.name, c.race_sex, c.cls, c.alignment, c.portrait, c.hp)
make((80, 130), 3, 0, 0, 'lady'); print('after lady', [c.name for c in g.chars], g.active, g.menu['sd'])
snap('15_full')
click(80, 130); tick(5); snap('16_view')
click(230, 178); tick(10); snap('17_deleted')
print([c.name for c in g.chars], g.active)
make((80, 130), 2, 0, 0, 'elfy')
snap('18_full_again')
key('p'); tick(10)
print('done', g.done, [ (c.name, c.cls, c.portrait) for c in g.result])
snap('19_entering')
