"""(our fixes, 7 Dec) EOB2: spell weapons named after their spell; flying spells drawn; the
map's marks (EOB2's own conditions, keys used); Identify and Improved Identify; a transferred
item keeps its own name. Needs EOB_DATA and EOB2_DATA."""
from _env import SRC, DATA, DATA2  # (paths: see _env.py)
import os
import sys
sys.path.insert(0, SRC)
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL") + " " + label, got, "" if ok else f"(wanted {want!r})")


if not DATA or not DATA2:
    print("skip: EOB_DATA and EOB2_DATA needed")
    sys.exit(0)

import games
import assets
import spells
import iteminfo
import saveload
from game import Game, find_start


def game_on(gid, n=1):
    games.select(gid)
    data = DATA2 if gid == "eob2" else DATA
    lvl = assets.load_level(data, n, 0) if gid == "eob2" else assets.load_level(data, n)
    return Game(lvl, find_start(lvl, n), data_dir=data)


# --- Task 1: spell weapons named after their spell
for gid in ("eob2", "eob1"):
    names = []
    for args, want in (((1, 4, 4, 0, 84), "Flame Blade"), ((1, 8, 3, 0x10, 82), "Shocking Grasp"),
                       ((1, 6, 0, 0x18, 83), "Vampiric Touch")):
        g = game_on(gid)
        c = g.party[0]
        c.inventory[0] = c.inventory[1] = 0
        spells._create_magic_weapon(g, 0, *args)
        it = c.inventory[1] or c.inventory[0]
        names.append((g.items.name(it), iteminfo.describe(g, 0, it)[0].split(".")[0], want))
    expect(f"{gid}: spell weapons named after their spell", [(a, b) for a, b, _ in names], [(w, w) for _, _, w in names])
g = game_on("eob2")
g.party[0].inventory[0] = g.party[0].inventory[1] = 0
spells._create_magic_weapon(g, 0, 1, 4, 4, 0, 84)
it = g.party[0].inventory[1] or g.party[0].inventory[0]
back = saveload.load_save(DATA2, saveload.build_save(g))
expect("after a save: still Flame Blade", back.items.name(it), "Flame Blade")
# --- Task 2: EOB2's flying spells drawn
import pygame
import renderer
pygame.init()
g = game_on("eob2", 4)
g2 = Game(g.level, g.player, data_dir=DATA2, load_graphics=True)
T = games.T
missing = [(size, spr) for _sp, _d, _f, spr in T.MAGIC_OBJECTS for size in range(4)
           if spr >= len(g2.item_gfx.thrown[size]) or g2.item_gfx.thrown[size][spr] is None]
expect("every flying spell's sprite at every size", sorted(set(missing)), [])
expect("(final review) the spell cells are 6 columns wide, as kyra cuts them", {k: v[2] for k, v in T.THROWN_SPELL_CELLS.items()},
       {9: 6, 10: 6, 11: 6, 12: 6})
ci = next(i for i, c in enumerate(g2.party) if c.present and 1 in __import__("party").CLASS_TYPES[c.cls])
g2.party[ci].levels[0] = 12
g2.party[ci].disabled_slots = 0
spells.use_scroll(g2, ci, 13, 0)
g2.update(33)
fo = next(f for f in g2.flying if f.magic >= 0)
r = renderer.ClassicRenderer(g2)
screen = pygame.display.set_mode((960, 600))
p = g2.player
dx, dy = ((0, -1), (1, 0), (0, 1), (-1, 0))[p.facing]
drawn = []
for n in (1, 2, 3):
    fo.block = (p.y + n * dy) * 32 + p.x + n * dx
    fo.direction = p.facing
    keep = list(g2.flying)
    r.draw(screen, g2)
    with_it = pygame.image.tostring(screen, "RGB")
    g2.flying[:] = []
    r.draw(screen, g2)
    drawn.append(with_it != pygame.image.tostring(screen, "RGB"))
    g2.flying[:] = keep
expect("fireball drawn at distance 1-3", drawn, [True, True, True])
# --- Task 3: the map's marks - EOB2's own conditions; a key used on a lock clears its mark
EOB1_PUZZLES = {1: [129, 566, 717, 780], 2: [187, 437, 453, 502, 696, 722, 724, 788, 941, 1001, 1013], 3: [33, 167, 235, 293, 361, 442, 462, 463, 464, 506, 595, 788], 4: [98, 160, 242, 322, 324, 428, 485, 783], 5: [458, 582, 585, 588, 920, 921], 6: [218, 557, 580, 613, 644, 715, 716, 743, 747, 779, 811, 841, 842, 843, 873, 874, 875, 905, 906, 907, 934, 935, 936, 937, 938, 939, 969, 970, 971], 7: [301, 428, 436, 685, 939, 1008, 1010, 1012, 1014], 8: [88, 89, 90, 91, 92, 125, 157, 184, 185, 186, 187, 188, 524, 568, 604], 9: [68, 70, 156, 284, 439, 495, 616, 626, 663, 855, 914], 10: [724], 11: [617, 835], 12: [88, 118, 489]}          # (recorded before the fix)
got = {}
for n in range(1, 13):
    g = game_on("eob1", n)
    got[n] = sorted(g.puzzle_blocks())
expect("EOB1's puzzle blocks unchanged", got == EOB1_PUZZLES, True)
g = game_on("eob2", 6)
pb = g.puzzle_blocks()
BRAZIERS = (207, 239, 264, 296, 399, 427, 429, 499, 561, 621, 683, 559)
expect("level 6's braziers / statues not marked", sorted(b for b in BRAZIERS if b in pb), [])
expect("level 6's breakable windows (any item used) not marked", (164 in pb, 290 in pb), (False, False))
g = game_on("eob2", 1)
expect("level 1's barrels not marked", sorted(b for b in (47, 69, 78, 79, 80) if b in g.puzzle_blocks()), [])
# (final review) a real lock: level 9's four keyholes (a key of type 38, value 4, in hand, clicked);
# each uses its key up and sets a flag - its own wall doesn't change - and must be cleared
import io
import contextlib
g = game_on("eob2", 9)
g.monsters.monsters.clear()
KEYHOLES = (203, 204, 331, 332)
marked_before = sorted(b for b in KEYHOLES if b in g.todo_blocks())
src = next(i for i, it in enumerate(g.items.items) if i and it.type == 38)
from script import ON_CLICK
for b in KEYHOLES:
    key = g.items.duplicate(src)
    g.items.items[key].value = 4
    g.hand = key
    with contextlib.redirect_stdout(io.StringIO()):
        g.run_script(b, ON_CLICK)
        for _ in range(30):
            g.update(55)
expect("level 9's keyholes marked, then cleared once their keys are in",
       (marked_before, sorted(b for b in KEYHOLES if b in g.todo_blocks())), (list(KEYHOLES), []))
# --- Task 4: Identify in EOB2 (as EOB1's); Improved Identify for the whole party
import gamepad
import pathlib
import shutil
from _env import OUT
from items import FLAG_IDENTIFIED
g = game_on("eob2")
g.monsters.monsters.clear()
ident = spells._identify()
expect("EOB2: Identify in the mage list, level 1, spell 70",
       (ident, spells.MAGE_LIST[33] if len(spells.MAGE_LIST) > 33 else None, spells.MAGE_LEVELS[32],
        spells.SPELLS[70].name if len(spells.SPELLS) > 70 else None,
        bool(spells.SPELLS[70].flags & 0x20) if len(spells.SPELLS) > 70 else None),
       ((33, 70), "Identify", 1, "identify", True))
expect("cleric spells unmoved", (spells.spell_number(1, 1), spells.SPELLS[34].name), (34, "bless"))
mi = next(i for i, c in enumerate(g.party) if c.present and 1 in __import__("party").CLASS_TYPES[c.cls])
mage, fighter = g.party[mi], g.party[0]
g.open_camp()
labels = [b.label for b in g.camp.view.buttons]
while g.camp.view.highlight != labels.index("Memorize Spells"):
    gamepad.apply(g, ("dpad", "down"))
gamepad.apply(g, ("face_tap", 1, 1, "a"))
names = [line.split("  ")[0].strip() for line in g.camp.view.lines]
expect("on the 1st level page", any(n.startswith("Identify") for n in names), True)
if any(n.startswith("Identify") for n in names):
    for _ in range(names.index(next(n for n in names if n.startswith("Identify")))):
        gamepad.apply(g, ("dpad", "down"))
    gamepad.apply(g, ("face_tap", 1, 1, "a"))
while g.camp is not None:
    g.camp_event("key", key="esc")
expect("chosen (to learn on resting)", -33 in mage.mage_spells, True)
mage.mage_spells[:] = [33 if v == -33 else v for v in mage.mage_spells]
saveload.SAVE_DIR = pathlib.Path(OUT) / "saves_eob2_identify"
shutil.rmtree(saveload.SAVE_DIR, ignore_errors=True)
saveload.save_slot(g, 0, "identify")
back = saveload.load_slot(DATA2, 0)
expect("saved and loaded: memorised", 33 in back.party[mi].mage_spells, True)
back_plain = saveload.load_save(DATA2, saveload.build_save(g))
expect("(final review) loaded without our extras (as the original would): no Identify", 33 in back_plain.party[mi].mage_spells, False)
sword = g.items.duplicate(next(i for i in range(1, len(g.items.items)) if g.items.items[i].type == 1))
g.items.items[sword].flags &= ~FLAG_IDENTIFIED
fighter.inventory[5] = sword
spells.use_scroll(g, mi, 70, 0)
if g.book is not None and g.book.casting:
    spells.choose_target(g, 0)
expect("cast on the fighter: their sword identified", bool(g.items.items[sword].flags & FLAG_IDENTIFIED), True)
games.select("eob2")
mage.mage_spells[:] = [0] * len(mage.mage_spells)
mage.mage_spells[0] = 26                            # (EOB2's Disintegrate)
expect("EOB2's Disintegrate (26) isn't taken for EOB1's Identify in the save's extras", saveload._identify_slots(mage), [])
# Improved Identify: everything the whole party carries
g = game_on("eob2")
carried = []
for ci, c in enumerate(g.party):
    if c.present:
        for slot in (3, 7):
            it = g.items.duplicate(next(i for i in range(1, len(g.items.items)) if g.items.items[i].type == 1))
            g.items.items[it].flags &= ~FLAG_IDENTIFIED
            c.inventory[slot] = it
            carried.append(it)
mi = next(i for i, c in enumerate(g.party) if c.present and 1 in __import__("party").CLASS_TYPES[c.cls])
n = len(g.messages)
spells.use_scroll(g, mi, 9, 0)
if g.book is not None and g.book.casting:
    spells.choose_target(g, mi)
expect("Improved Identify: every character's items identified",
       sum(1 for it in carried if g.items.items[it].flags & FLAG_IDENTIFIED), len(carried))
# --- Task 5: a transferred item keeps a name EOB2 doesn't have
import transfer
from items import load_items
games.select("eob1")
w1 = load_items(DATA)
old = w1.items
pm = next(i for i, it in enumerate(old) if "Great Beauty" in w1.names[it.name_unid])
g = game_on("eob2")
new = transfer.convert_item(g.items, old, pm, w1.names)
expect("EOB1's Plate Mail of Great Beauty keeps its name in EOB2 (and stays -3)",
       ("Great Beauty" in g.items.name(new), g.items.items[new].value), (True, -3))
g.party[0].inventory[7] = new
back = saveload.load_save(DATA2, saveload.build_save(g), saveload.extras_of(g))
expect("... after a save", "Great Beauty" in back.items.name(new), True)
plain = saveload.load_save(DATA2, saveload.build_save(g))
expect("(final review) the save alone (as the original reads it): the EOB2 kind's name, not '?'",
       plain.items.name(new), "Cursed Plate Mail -3")
games.select("eob1")
print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
