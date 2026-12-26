"""The status icons on the portraits (our addition, enhanced graphics): which effects show, in what order, where, and
that the original look and the dead have none."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import os
import sys
sys.path.insert(0, (STUBS + '/fakepg')); sys.path.insert(0, SRC)
import drawlist
import hud as H
import renderer
import statusicons as S
from types import SimpleNamespace as NS
from game import Game, Player
from assets import load_level

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


def ch(**k):
    d = dict(hp=10, flags=1, food=50, effect_flags=0, effects_remainder=[0] * 4, inventory=[0] * 27)
    d.update(k)
    return NS(**d)


expect("a healthy character: none", S.icons_for(ch()), [])
expect("the dead: none", S.icons_for(ch(hp=-10, flags=1 | 2)), [])
expect("poisoned, paralyzed, petrified in order", S.icons_for(ch(flags=1 | 2 | 4 | 8)), ["poisoned", "paralyzed", "petrified"])
expect("no food: starving", S.icons_for(ch(food=0)), ["starving"])
expect("unconscious (0 to -9 hp)", S.icons_for(ch(hp=-5)), ["unconscious"])
expect("armor, shield, protection from evil and vestment are all ac", [S.icons_for(ch(effect_flags=f)) for f in (1, 8, 0x800, 0x4000)], [["ac"]] * 4)
expect("bless or prayer (party) and aid: hit roll", [S.icons_for(ch(), None, p) for p in (0x400, 0x8000)] + [S.icons_for(ch(effects_remainder=[0, 0, 0, 5]))], [["hit_roll"]] * 3)
expect("haste", S.icons_for(ch(effect_flags=0x10000)), ["haste"])
expect("stoneskin only while it has hits", (S.icons_for(ch(effects_remainder=[0, 3, 0, 0])), S.icons_for(ch(effects_remainder=[0, 0, 0, 0]))), (["stoneskin"], []))
expect("debuffs come first", S.icons_for(ch(flags=1 | 2, effect_flags=0x10001)), ["poisoned", "ac", "haste"])
expect("slow poison, invisible, detect magic: no icon", S.icons_for(ch(effect_flags=0x2000 | 0x40), None, 2), [])
items = NS(items=[NS(flags=0), NS(flags=0x20)])
inv = [0] * 27
inv[3] = 1
expect("a worn cursed item: cursed", S.icons_for(ch(inventory=inv), items), ["cursed"])
inv = [0] * 27
inv[20] = 1
expect("a cursed item in the pack: not", S.icons_for(ch(inventory=inv), items), [])

expect("the row starts in the bottom left corner", S.layout(2, 0, 0), [(0, 26), (7, 26)])
expect("... past the trim", S.layout(1, 10, 10, trim=2.5), [(12.5, 36)])
expect("no more than fit across the portrait", len(S.layout(9, 0, 0)), 4)
expect("the pictures exist (when the hires folder is here)", not os.path.isdir(os.path.join(SRC, "hires")) or all(os.path.exists(os.path.join(SRC, "hires", "common", "ui", "status", "64", n + ".webp"))
       for n in ("poisoned", "paralyzed", "petrified", "cursed", "unconscious", "starving", "ac", "hit_roll", "haste", "stoneskin")), True)

g = Game(load_level(DATA, 1), Player(10, 15, 0), data_dir=DATA, load_graphics=True)
hud = H.load_hud_graphics(DATA)


def ops(layout):
    H.layout = dict(H.ORIGINAL_LAYOUT, **layout)
    buf = bytearray(64000)
    rec = drawlist.begin(buf)
    H.draw_party(buf, hud, g.party, g.items, g.item_gfx, None, lambda i: (True, True))
    drawlist.end()
    H.layout = dict(H.ORIGINAL_LAYOUT)
    return [o for o in rec.ops if o[0] == "image" and any(str(k).startswith("ui/status/") for k in o[1])]


g.party[0].flags |= 2
g.party[0].effect_flags |= 1
g.party[1].hp = 0
got = ops(renderer.EnhancedRenderer.LAYOUT)
expect("enhanced: poisoned+ac on the fighter, unconscious on the second", sorted(o[1][0] for o in got),
       ["ui/status/64/ac", "ui/status/64/poisoned", "ui/status/64/unconscious"])
expect("each is 6x6 and on its portrait", all(o[2][:2] == (6, 6) for o in got), True)
g.party[0].flags &= ~2
g.party[0].effect_flags = 0
g.party[1].hp = 10
H.party_effects = 0x400
expect("bless shows on everyone present", len([o for o in ops(renderer.EnhancedRenderer.LAYOUT)]), sum(1 for c in g.party if c.present))
H.party_effects = 0
expect("the original look draws none", len(ops(dict(renderer.EnhancedRenderer.LAYOUT, status_icons=False))), 0)
print("FAILS:", fails)
sys.exit(1 if fails else 0)
