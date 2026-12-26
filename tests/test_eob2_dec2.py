# Eye of the Beholder clone in Python
# Copyright (C) 2026 The EOB Python clone authors
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.


"""(trilogy build) Step 81 (2 Dec): talking to Darkmoon's clerics again, ranged gambits that
hold fire with no enemy their side, breakable windows and barrels. Skips without EOB2_DATA."""
from _env import SRC, DATA2  # (paths: see _env.py)
import sys

sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if ok or len(repr(got)) < 300 else repr(got)[:300],
          "" if ok else f"(wanted {want!r})"[:400])


if not DATA2:
    print("skip: EOB2_DATA not set")
    sys.exit(0)


g = None


def main():
    import games
    games.select("eob2")
    import assets
    import scriptdialog as SD
    from game import Game, Player
    from script import ON_ENTER

    def make(n, block, facing, sub=0):
        g = Game(assets.load_level(DATA2, n, sub), Player(block % 32, block // 32, facing), data_dir=DATA2)
        g.rng.seed(5)
        return g

    def answer(g, label):
        """Run the open conversation, choosing `label` at its question."""
        for _ in range(400):
            if not isinstance(g.camp, SD.ScriptDialog):
                return
            g.update(55)
            if not isinstance(g.camp, SD.ScriptDialog):
                return
            names = [b for b, _ in g.camp.ctx.buttons]
            pick = names[0] if [n.upper() for n in names] in (["MORE"], ["OK"]) else (label if label in names else None)
            if pick is None:
                continue
            x, y, w, h = dict(g.camp.ctx.buttons)[pick]
            g.camp_event("move", (x + 3, y + 3))
            g.camp_event("click", (x + 3, y + 3))

    # 1. The clerics at Darkmoon's door (level 5, block 269; their trigger is block 301 south of
    #    them): stepping up to them or clicking them talks again while they aren't hostile
    g = make(5, 301, 0)
    g.run_script(301, ON_ENTER)
    expect("stepping in front of them: they talk", isinstance(g.camp, SD.ScriptDialog), True)
    answer(g, "leave")
    expect("... left", g.camp, None)
    g.run_script(301, ON_ENTER)
    expect("stepping there again: not again (the original's flag)", g.camp, None)
    expect("walking into them: the conversation again", (g.move_forward(), isinstance(g.camp, SD.ScriptDialog))[1], True)
    answer(g, "leave")
    expect("clicking them: again", (g.click_view((88, 60)), isinstance(g.camp, SD.ScriptDialog))[1], True)
    answer(g, "attack")
    expect("... attacked: hostile now", all(m.flags & 1 for m in g.monsters.monsters if m.block == 269), True)
    g.move_forward()
    expect("hostile: walking into them doesn't talk", g.camp, None)
    g.click_view((88, 60))
    expect("... nor does clicking", g.camp, None)
    g2 = make(5, 302, 0)
    g2.move_forward()
    expect("someone else ahead (not the clerics): nothing", g2.camp, None)

    # 2. Ranged gambits: fire only when a foe stands in the shot's lane (its side of the square;
    #    or one filling it) - a shot flies down its own side and passes the other by. Checked
    #    against real flights: each character's arrow, does it reach a monster?
    import gambits
    import monsters as MS
    from party import SLOT_QUIVER

    def tmpl(t):
        return next(i for i, it in enumerate(g.items.items) if i and it.type == t)

    def shoot_test(keep, label):
        nonlocal_g = make(5, 301, 0)
        global g
        g = nonlocal_g
        for m in g.monsters.monsters:
            if m.block == 269:
                if m.pos in keep:
                    m.flags |= 1
                    m.mode = MS.MODE_HUNT if hasattr(MS, "MODE_HUNT") else 0
                else:
                    m.block = 0
        poses = sorted(m.pos for m in g.monsters.monsters if m.block == 269)
        bow, arrow = tmpl(7), tmpl(16)
        for ci in range(2, 6):
            c = g.party[ci]
            c.flags |= 1
            c.cls = 0                               # (a fighter: anyone's bow)
            c.inventory[0] = g.items.duplicate(bow)
            c.inventory[1] = 0
            c.inventory[SLOT_QUIVER] = g.items.duplicate(arrow)
        reached = []
        real = g.combat.flying_hits_monster
        g.combat.flying_hits_monster = lambda fo, m: (reached.append(fo.attacker), True)[1]
        said, flew = [], []
        for ci in range(2, 6):
            if not g.party[ci].flags & 1:
                continue
            said.append(gambits._hand_attack(g, ci, 0, 1, False))
            reached.clear()
            g.flying.clear()
            import actions
            g.launch(g.items.duplicate(arrow), 301, actions._launch_pos(g, ci), 0, attacker=ci, weapon=g.party[ci].inventory[0])
            for _ in range(8):
                if not g.flying:
                    break
                g._step_flights()
            flew.append(bool(reached))
        g.combat.flying_hits_monster = real
        expect(f"{label} (monsters at {poses}): the gambit fires just when the arrow would reach one", said, flew)
        return said

    both = shoot_test({2, 3}, "both clerics")
    expect("... with both there, everyone behind fires", all(both), True)
    one = shoot_test({3}, "one cleric left")
    expect("... with one, only that side's", (any(one), all(one)), (True, False))
    shoot_test({2}, "the other one left")

    # 3. Breakables: using a hand item runs the square ahead's script for "an item used" (0x100,
    #    the item noted as the last used) - Darkmoon's windows, the barracks' barrels
    import actions

    def swing(level, block, facing, slot_item=None):
        g = make(level, block, facing)
        c = g.party[0]
        c.flags |= 1
        c.cls = 0
        c.disabled_slots = 0
        sword = next(i for i, it in enumerate(g.items.items) if i and it.type == 1)
        c.inventory[0] = g.items.duplicate(sword) if slot_item is None else slot_item(g)
        return g

    def faces(g, b):
        return [g.level.face(b % 32, b // 32, s) for s in range(4)]

    g = swing(5, 302, 0)
    before = faces(g, 270)
    actions.use_hand(g, 0, 0)
    expect("a Darkmoon window (level 5, block 270) struck: it changes", faces(g, 270) != before, True)
    g = swing(1, 101, 0)
    before = (faces(g, 69), g.items.count(69) if hasattr(g.items, "count") else 0)
    for _ in range(4):                          # (a few blows)
        g.party[0].disabled_slots = 0
        actions.use_hand(g, 0, 0)
    after = (faces(g, 69), g.items.count(69) if hasattr(g.items, "count") else 0)
    expect("a barrel (level 1, block 69) struck: it breaks", after != before, True)
    g = swing(5, 302, 0)
    g.party[2].flags |= 1
    g.party[2].inventory[0] = g.items.duplicate(next(i for i, it in enumerate(g.items.items) if i and it.type == 1))
    before = faces(g, 270)
    actions.use_hand(g, 2, 0)
    expect("... a sword swung from the second rank: not (the original's rule)", faces(g, 270), before)

    print("FAILED:", fails) if fails else print("all ok")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
