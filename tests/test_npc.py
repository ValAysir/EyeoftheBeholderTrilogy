from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys; sys.path.insert(0, SRC)
from PIL import Image
import hud as H
from game import Game, Player
from assets import load_level
from camp import Event
import npc
D = DATA
OUT = (OUT + '/npc/')
GFX = '--gfx' in sys.argv
hudg = H.load_hud_graphics(D) if GFX else None
from scene import SceneBuilder, VIEW_W, VIEW_H

def shot(g):
    view = SceneBuilder(g.level, g.gfx, g.item_gfx, g).render(g.player.x, g.player.y, g.player.facing)
    frame = bytearray(g.gfx.playfield)
    for r in range(VIEW_H): frame[r*320:r*320+VIEW_W] = view[r*VIEW_W:(r+1)*VIEW_W]
    H.draw_party(frame, hudg, g.party, g.items, g.item_gfx, None, None)
    if g.camp: g.camp.draw(frame, hudg)
    img = Image.frombytes('P', (320, 200), bytes(frame)); img.putpalette([v for rgb in g.gfx.palette for v in rgb])
    return img.convert('RGB')

def make(lv, block, facing, flags=0, party=None):
    g = Game(load_level(D, lv), Player(block % 32, block // 32, facing), data_dir=D, load_graphics=GFX)
    g.flags[17] |= flags
    return g

def click(g, label):
    for name, (x, y, w, h) in g.camp.ctx.buttons:
        if name == label:
            g.camp_event("move", (x + 3, y + 3))
            g.camp_event("click", (x + 3, y + 3))
            return
    raise AssertionError(f"no button {label!r}; have {[n for n, _ in g.camp.ctx.buttons]}")

def drive(g, choices, frames=None, every_more=False):
    choices = list(choices)
    seen = []
    n = 0
    while isinstance(g.camp, npc.NpcDialog):
        g.update(55)
        if not isinstance(g.camp, npc.NpcDialog):
            break
        labels = [b for b, _ in g.camp.ctx.buttons]
        seen.append(labels)
        if GFX and frames is not None and (labels != ["MORE"] or every_more):
            frames.append(shot(g))
        if labels == ["MORE"]:
            click(g, "MORE")
        else:
            assert choices, f"out of choices at {labels}"
            click(g, choices.pop(0))
        n += 1
        assert n < 200
    assert not choices, f"unused choices {choices}"
    return seen

def enter(g, block, ev=1):
    g.run_script(block, ev)
    assert isinstance(g.camp, npc.NpcDialog), "no NPC"
    return g.camp.ctx

sheets = {}
def keep(name, frames):
    if GFX and frames:
        sheets[name] = frames

# 1. Taghor: talk, then tend his wounds, he joins
g = make(4, 432, 0)
fr = []
g.open_inventory(0)
g.inventory_page = 3
g.gambit_sheet.picking = 0
ctx = enter(g, 432)
# (our addition) a conversation closes the inventory (it took the inventory's place twice over)
assert (g.inventory_char, g.gambit_sheet.picking) == (None, None), "inventory left open"
seen = drive(g, ["Talk", "Tend his wounds", "yes"], fr)
print("taghor buttons", seen)
assert g.flags[17] & 0x6000 == 0x6000
t = g.party[4]
print("taghor", t.name, t.present, t.hp, t.hp_max, t.portrait, t.armor_class, [g.items.name(i) for i in t.inventory if i])
assert t.name == "Taghor" and t.present
keep("taghor", fr)
assert g.camp is None
# talking again later: menu without Talk, leave
ctx = enter(g, 432) if False else None

# 2. Armun: hear the proposal, help, Dohrum joins (party of 6)
g5 = make(5, 335, 1)
g5.party = g.party; g5.items = g.items
fr = []
before = g5.items.count(335, count=True) if hasattr(g5.items, 'count') else 0
enter(g5, 335)
seen = drive(g5, ["Hear proposal", "Help him", "yes"], fr)
print("armun", [s for s in seen if s != ['MORE']], "MOREs", sum(1 for s in seen if s == ['MORE']))
assert g5.flags[17] & 0x18000 == 0x18000
print("party", [c.name for c in g5.party if c.present])
assert g5.party[5].name == "Dohrum"
print("items on floor", [g5.items.name(i) for i in g5.items.ring(335)])
keep("armun", fr)

# 3. the cleric heals
for c in g5.party: c.hp = 1 if c.present else c.hp
g5.party[0].flags |= 2
enter(g5, 243)
fr = []
seen = drive(g5, ["Heal Party"], fr)
print("cleric", seen, [c.hp for c in g5.party], g5.flags[17] & 0x20000)
keep("cleric", fr)
enter(g5, 243); seen = drive(g5, []); print("cleric again", seen, npc.text_dat(g5, 11)[:40])

# 4. Keirgar met on level 10, full party: free him, join, drop someone
g10 = make(10, 912, 0)
g10.party = g5.party; g10.items = g5.items
enter(g10, 912)
fr = []
seen = drive(g10, ["Free Him", "yes", "Taghor"], fr)
print("keirgar", [s for s in seen if s != ['MORE']], [c.name for c in g10.party if c.present])
assert any(c.name == "Keirgar" for c in g10.party) and not any(c.name == "Taghor" for c in g10.party)
print("dropped on floor", [g10.items.name(i) for i in g10.items.ring(912)])
keep("keirgar", fr)

# 5. back to Armun with the prince
g5b = make(5, 335, 1, flags=g10.flags[17] | 0x18000)
g5b.party = g10.party; g5b.items = g10.items
enter(g5b, 335)
seen = drive(g5b, [])
print("prince returned", len(seen), g5b.flags[17] & 0x80000)
assert g5b.flags[17] & 0x80000
enter(g5b, 335); ctx = g5b.camp.ctx; seen = drive(g5b, []); print("nothing more", ctx.transcript[-1][:30].strip())

# 6. resurrection: bones in hand
bones = [i for i, it in enumerate(g5b.items.items) if it.block != -1 and g5b.items.types[it.type].extra & 0x7F == 8]
print("bones templates", [(i, g5b.items.items[i].type, g5b.items.items[i].value, g5b.items.name(i)) for i in bones[:8]])
g5c = make(5, 243, 0, flags=0x10000)
item = g5c.items.duplicate(next(b for b in bones if 1 <= g5c.items.items[b].value <= 6)); g5c.set_hand(item)
g5c.party[1].hp = -10
cands = npc.resurrection_candidates(g5c)
print("candidates", cands)
enter(g5c, 243)
fr = []
name = npc.NPC_NAMES[-cands[-1][1] - 1]
seen = drive(g5c, ["Resurrect Dead", name, "yes"], fr, every_more=True)
print("raised", [c.name for c in g5c.party if c.present], "hand", g5c.hand)
assert any(c.name == name for c in g5c.party) and g5c.hand == 0
keep("raise", fr)
g5d = make(5, 243, 0, flags=0x10000)
g5d.party[1].hp = -10
enter(g5d, 243); drive(g5d, ["Resurrect Dead", g5d.party[1].name]); print("raised member hp", g5d.party[1].hp, g5d.party[1].hp_max)

# 7. drow patrol: bribe without eggs, attack
g7 = make(7, 609, 0)
enter(g7, 609); seen = drive(g7, ["Bribe"]); print("bribe no eggs", seen, hex(g7.flags[17]))
g7 = make(7, 609, 0)
modes = [m.mode for m in g7.monsters.monsters]
enter(g7, 609); fr = []; drive(g7, ["Attack"], fr); print("attack", hex(g7.flags[17]), modes.count(8), [m.mode for m in g7.monsters.monsters].count(8))
keep("drow", fr)

# 8. Shindia
g10 = make(10, 821, 0); fr = []
enter(g10, 821); drive(g10, ["Hear her out"], fr); print("shindia", hex(g10.flags[17]))
keep("shindia", fr)

# 9. Xanathar: surrender drops what's held
g12 = make(12, 251, 0); fr = []
held = [c.inventory[:2] for c in g12.party]
enter(g12, 251); drive(g12, ["Surrender"], fr)
print("xanathar", hex(g12.flags[17]), held, [c.inventory[:2] for c in g12.party], [g12.items.name(i) for i in g12.items.ring(251)])
keep("xanathar", fr)

# 10. the speech
g6 = make(6, 506, 0); fr = []
enter(g6, 506); seen = drive(g6, [], fr, every_more=True); print("speech pages", len(seen), hex(g6.flags[17]))
keep("speech", fr)

# 11. keyboard: arrows and enter pick buttons; script resumes after
g = make(4, 432, 0)
enter(g, 432)
g.camp_event("key", key="right"); g.camp_event("key", key="right"); g.camp_event("key", key="enter")
print("after keys camp", g.camp is None, hex(g.flags[17]))

for name, frames in sheets.items():
    frames = frames[:12]
    sheet = Image.new('RGB', (320 * 3, 200 * ((len(frames) + 2) // 3)))
    for i, im in enumerate(frames): sheet.paste(im, ((i % 3) * 320, (i // 3) * 200))
    sheet.save(OUT + name + '.png')
print("ok")
