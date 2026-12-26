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


"""(trilogy build) Step 82 (3 Dec): thrown items down the stairs, the Kenku level's darts
restocked, cone of cold, the magic gambits. Skips without EOB_DATA."""
from _env import SRC, DATA, DATA2  # (paths: see _env.py)
import sys

sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if ok or len(repr(got)) < 300 else repr(got)[:300],
          "" if ok else f"(wanted {want!r})"[:400])


if not DATA:
    print("skip: EOB_DATA not set")
    sys.exit(0)


def g_tables():
    import games
    return games.T


def main():
    import games
    games.select("eob1")
    import assets
    import actions
    from game import Game, Player, DELTAS, block_of

    def make(n, block, facing, data=DATA):
        g = Game(assets.load_level(data, n, 0), Player(block % 32, block // 32, facing), data_dir=data)
        g.rng.seed(5)
        return g

    def throw_at(g, target):
        """Throw a dagger from where the party stands at `target` ahead; fly it out."""
        dagger = g.items.duplicate(next(i for i, it in enumerate(g.items.items) if i and it.type == 2 and it.value >= 0) or 4)
        p = g.player
        g.launch(dagger, block_of(p.x, p.y), actions._launch_pos(g, 0), p.facing, attacker=0, weapon=dagger)
        for _ in range(20):
            if not g.flying:
                break
            g._step_flights()
        return dagger

    # 1. Stairs keep what's thrown in (their scripts hand it back, or send it down them); a pit
    #    didn't: a dagger thrown into EOB1 level 7's pit (block 496 -> level 8, block 496) stayed
    #    in the pit square, out of reach. It falls through now, as the party would
    g = make(7, 495, 1)
    item = throw_at(g, 496)
    it = g.items.items[item]
    expect("into the pit: it falls to level 8, below", (it.level, it.block & 0x3FF), (8, 496))
    expect("... not left in the pit square", item in g.items.ring(496), False)
    g.change_level(8, 496, 0)
    expect("... and it's there on arriving", item in g.items.ring(496), True)
    g = make(2, 98, 3)
    item = throw_at(g, 97)
    expect("into the stairs (level 2): handed back in front, as the original's script does",
           (g.items.items[item].level, g.items.items[item].block & 0x3FF), (2, 98))

    # 2. The dart holes on level 8 (12, filled from the hand with darts): the darts come from the
    #    kenku level's traps (level 6), whose two big ones (blocks 445, 357) fire four darts once
    #    each. With too few darts left about (floors, packs, quivers, hands) for the holes still
    #    empty, stepping on a spent trap arms it again
    from script import ON_ENTER

    def darts(g):
        return [i for i, it in enumerate(g.items.items) if i and it.type in (15, 4)]

    def lose_darts(g):
        for i in darts(g):
            it = g.items.items[i]
            if it.level == g.level_number and it.block & 0x3FF:
                g.items.take(it.block & 0x3FF, 0, i)
            it.level, it.block = 0, 0
        for c in g.party:
            c.inventory[:] = [0 if x and g.items.items[x].type in (15, 4) else x for x in c.inventory]

    def step(g, block):
        g.flying.clear()
        g.player.x, g.player.y = block % 32, block // 32
        g.run_script(block, ON_ENTER)
        return sum(1 for fo in g.flying if g.items.items[fo.item].type == 15)

    g = make(6, 445, 0)
    lose_darts(g)
    expect("the first time: the trap fires its four darts", step(g, 445), 4)
    expect("... and is spent (level flag 0)", g.flags[6] & 1, 1)
    g2 = make(6, 445, 0)
    g2.flags[6] |= 3
    expect("spent, with darts enough about: nothing", step(g2, 445), 0)
    lose_darts(g2)
    expect("spent, the darts all lost: it fires again", step(g2, 445), 4)
    expect("... the other big trap too (block 357)", step(g2, 357), 4)
    g3 = make(6, 445, 0)
    lose_darts(g3)
    g3.flags[6] |= 3
    for k in range(12):                              # twelve in the fighter's pack
        g3.party[0].inventory[3 + k] = g3.items.duplicate(38)
    expect("spent, twelve darts in a pack: nothing", step(g3, 445), 0)
    holes8 = assets.load_level(DATA, 8, 0)
    filled = [list(r) for r in holes8.faces]
    n = 0
    for b in (88, 89, 90, 91, 92, 125, 157, 184, 185, 186, 187, 188):
        cell = list(filled[b // 32][b % 32])
        if 49 in cell and n < 10:
            cell[cell.index(49)] = 32
            filled[b // 32][b % 32] = tuple(cell)
            n += 1
    g3.saved_levels[8] = filled
    for k in range(10):
        g3.party[0].inventory[3 + k] = 0
    expect("ten holes filled, two darts in the pack: enough, nothing", step(g3, 445), 0)
    g3.party[0].inventory[3 + 10] = 0
    expect("... one dart: fires again", step(g3, 445), 4)

    # 3. Cone of cold (EOB1 spell 24): the vortex over the view (drawVortex: 150 points from the
    #    view's middle, the cone's colours), everything waiting, then every monster in the cone hit
    import spells
    import magic
    import monsters as MS
    g = make(2, 98, 3)
    for m in g.monsters.monsters:
        m.block = 0
    here = 98
    cone = [(here + d) & 0x3FF for d in g_tables().CONE_OF_COLD_DEST[3]]
    near = [m for m in g.monsters.monsters][:2]
    for m, b in zip(near, (cone[0], cone[1])):
        m.block, m.hp, m.hp_max, m.mode, m.pos = b, 200, 200, MS.MODE_HUNT if hasattr(MS, "MODE_HUNT") else 0, 0
    mage = g.party[2]
    mage.levels = [12, 0, 0]
    spells._start_cone_of_cold(g, type("B", (), {"char": 2})(), 0)
    vortex = [e for e in g.explosions if getattr(e, "freezes", False)]
    expect("cast: the vortex runs", len(vortex), 1)
    expect("... the monsters not hit yet", [m.hp for m in near], [200, 200])
    pts = list(vortex[0].pixels()) if vortex else []
    expect("... its points in the view, in the cone's colours",
           bool(pts) and all(0 <= x < 176 and 0 <= y < 120 and c in (0x0F, 0x09, 0x02, 0x0A) for x, y, c in pts), True)
    before = [(m.block, m.pos) for m in g.monsters.monsters]
    clock, expect_frozen = 0, False
    while g.explosions and clock < 5000:
        g.update(16)
        clock += 16
        if g.explosions:
            expect_frozen = [(m.block, m.pos) for m in g.monsters.monsters] == before
            if not expect_frozen:
                break
    expect("... about a second, the world waiting", (500 <= clock <= 2500, expect_frozen), (True, True))
    expect("then the cone's monsters are hit", all(m.hp < 200 for m in near), True)

    # 4. Magic gambits: "Offense, low-high / high-low" cast the first attack spell memorised, by
    #    spell level from the weakest or the strongest; "Protect, ..." likewise the protections,
    #    passing over any already on
    import gambits as G
    import spells as SP

    def caster(memorised_mage=(), memorised_cleric=()):
        g = make(2, 98, 3)
        for ci in (2, 3):
            g.party[ci].disabled_slots = 0
        m, c = g.party[2], g.party[3]
        m.levels = [9, 0, 0]
        c.levels = [9, 0, 0]
        m.mage_spells[:] = [0] * len(m.mage_spells)
        c.cleric_spells[:] = [0] * len(c.cleric_spells)
        for k, n in enumerate(memorised_mage):
            m.mage_spells[k] = n
        for k, n in enumerate(memorised_cleric):
            c.cleric_spells[k] = n
        return g

    def num(name):
        return next(int(k[6:]) for k, v in G.spell_actions() if v == name)

    def listno(name):
        return SP.list_number(num(name))[1]

    mm, lb = listno("Magic Missile"), listno("Lightning Bolt")
    g = caster((mm, lb))
    expect("the actions offered a mage", [k for k, _ in G.actions_for(g.party[2]) if k.startswith(("offense", "protect"))],
           ["offense_up", "offense_down", "protect_up", "protect_down"])
    expect("... not a fighter", [k for k, _ in G.actions_for(g.party[0]) if k.startswith(("offense", "protect"))], [])
    G.try_action(g, 2, "offense_up", "foe")
    expect("offense, low-high: the magic missile first", [x for x in g.party[2].mage_spells if x > 0], [lb])
    g = caster((mm, lb))
    G.try_action(g, 2, "offense_down", "foe")
    expect("offense, high-low: the lightning bolt first", [x for x in g.party[2].mage_spells if x > 0], [mm])
    g = caster(())
    expect("nothing memorised: nothing to do", G.try_action(g, 2, "offense_up", "foe", do=False), False)

    armor, haste = listno("Armor"), listno("Haste")
    g = caster((armor, haste))
    G.try_action(g, 2, "protect_up", "foe")
    expect("protect, low-high: armor first", ([x for x in g.party[2].mage_spells if x > 0], bool(g.party[2].effect_flags & 1)),
           ([haste], True))
    g.party[2].disabled_slots = 0
    g.party[2].mage_spells[0] = armor
    G.try_action(g, 2, "protect_up", "foe")
    expect("... armor on already: haste next, the armor kept", [x for x in g.party[2].mage_spells if x > 0], [armor])
    g = caster((armor, haste))
    G.try_action(g, 2, "protect_down", "foe")
    expect("protect, high-low: haste first", [x for x in g.party[2].mage_spells if x > 0], [armor])
    bless, prayer = SP.list_number(num("Bless"))[1], SP.list_number(num("Prayer"))[1]
    g = caster((), (bless, prayer))
    G.try_action(g, 3, "protect_down", "foe")
    expect("a cleric, high-low: prayer first", [x for x in g.party[3].cleric_spells if x > 0], [bless])
    g.party[3].disabled_slots = 0
    G.try_action(g, 3, "protect_down", "foe")
    expect("... then bless", [x for x in g.party[3].cleric_spells if x > 0], [])
    g.party[3].disabled_slots = 0
    g.party[3].cleric_spells[0] = bless
    expect("... both on: nothing to do", G.try_action(g, 3, "protect_up", "foe", do=False), False)

    print("FAILED:", fails) if fails else print("all ok")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
