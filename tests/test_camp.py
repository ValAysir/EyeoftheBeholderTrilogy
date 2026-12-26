from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys; sys.path.insert(0, SRC)
import camp, spells
import camp as _camp; _camp.COMPACT = False   # (clicks at the original's button places)
from game import Game, Player, block_of
from assets import load_level
from hud import strip_codes
import hud as H
D = DATA
g = Game(load_level(D, 1), Player(10, 15, 0), data_dir=D); g.rng.seed(1)
def click(x, y, kind="click"): g.camp_event(kind, (x, y))
def tick(ms):
    for _ in range(ms // 50): g.update(50)
def view(): return type(g.camp.view).__name__ if g.camp else None
mage, cleric = g.party[2], g.party[3]
print("mage book:", [spells.MAGE_LIST[i + 1] for i in range(25) if mage.mage_spells_known & (1 << i)])
print("memorised before:", mage.mage_spells[:6], cleric.cleric_spells[:6])
g.open_camp(); print("open:", view(), g.camp.view.title)
click(20, 40)                      # Memorize Spells (button 2 at y 37)
print("after memorize click:", view())
# only one mage -> straight into the list
v = g.camp.view
print("  title:", v.title, "| info:", v.info, "| lines:", v.lines)
click(20, 52); click(20, 52); click(20, 61)       # add 2x first, 1x second spell... (level 1 has 2 slots at mage lvl 3)
print("  after adds:", g.camp.view.lines, g.camp.view.info)
click(20, 52, "rclick")                            # remove one
print("  after remove:", g.camp.view.lines, g.camp.view.info)
click(20, 61)
click(30, 20)                                      # page "2"
print("  page 2:", g.camp.view.lines, g.camp.view.info)
click(20, 52)
click(140, 130)                                    # Exit
print("mage slots:", mage.mage_spells[:12], "need_rest", g.camp.need_rest, "view", view())
click(20, 57)                                      # Pray for Spells (y 54)
v = g.camp.view
print("pray:", type(v).__name__, v.lines, v.info)
click(20, 52); click(20, 61); click(20, 70)
click(140, 130)
print("cleric slots:", cleric.cleric_spells[:12])
# Rest
g.party[1].hp = 5
click(20, 23)                                      # Rest Party
print("rest:", view(), getattr(g.camp.view, "message", ""))
for _ in range(400):
    if not g.camp: break
    v = g.camp.view
    if isinstance(v, camp.ConfirmView):
        print("  confirm:", v.message.replace("\r", " ").strip()); click(20, 60)    # Yes
    tick(200)
    if isinstance(g.camp.view, camp.MenuView) and not isinstance(g.camp.view, (camp.ListView, camp.SelectView)) and g.camp.view.title == "Camp:":
        break
print("hours:", g.camp.rest_ms // (32760 * 55), "thief hp", g.party[1].hp, "/", g.party[1].hp_max)
print("mage:", mage.mage_spells[:12], "cleric:", cleric.cleric_spells[:12])
print("messages:", [strip_codes(m) for m in g.messages[-8:]])
click(140, 125)                                    # Exit camp
print("camp closed:", g.camp is None, "food", [c.food for c in g.party[:4]])
