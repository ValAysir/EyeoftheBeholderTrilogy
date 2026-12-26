"""The user's spell changes (2026-12-21) in EOB1 and EOB2 - cures + level x spell level, the ice storm that stays, cone
of cold's freeze, acid arrow's burn - and level 10's: four drow before Shindia's door, and her hit points x3."""
from _env import SRC, DATA, OUT  # (paths: see _env.py)
import os
import sys
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, SRC)
import games
import magic
import monsters as M
import rules
import spells
from assets import load_level
from game import Game, Player

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


real_roll = rules.roll_dice


def fixed(value):
    """Every die shows `value` (as far as it goes)."""
    rules.roll_dice = lambda rng, times, pips, base=0: times * min(value, pips) + base


DATA2 = os.environ.get("EOB2_DATA")
KIND = M.MonsterType
for gid, data in (("eob1", DATA), ("eob2", DATA2)):
    if not data:
        print("skip:", gid)
        continue
    games.select(gid)
    from games import T
    names = [n.lower() for n in T.SPELL_NAMES]
    find = lambda part, after=0: next(i for i, n in enumerate(names) if part in n and i > after)

    def make():
        rules.roll_dice = real_roll
        lv = load_level(data, 1)
        # an open field: nothing in the way
        lv.faces = [[(0, 0, 0, 0)] * 32 for _ in range(32)]
        g = Game(lv, Player(10, 15, 0), data_dir=data, load_graphics=False)
        for m in g.monsters.monsters:
            m.block, m.hp = 0, 0
        g.runner = None
        return g

    def foe(g, i, x, y, hp=500, pos=4):
        kind = M.monster_types()[0] if gid == "eob1" else next(iter(KINDS))
        m = M.Monster(type=0, unit=0, block=y * 32 + x, pos=pos, hp=hp, hp_max=hp, mode=M.MODE_GUARD, level_kind=kind if gid == "eob2" else None)
        g.monsters.monsters[i] = m
        return m
    if gid == "eob2":
        info = load_level(data, 1).info
        KINDS = [M.monster_type_from_props(p) for p in info.monster_props.values()]
        KINDS.sort(key=lambda k: (k.damage_modifier_evade, k.immunity_flags))

    # -- cures
    g = make()
    cleric = next(i for i, c in enumerate(g.party) if c.present and spells._level_index(c, 2) >= 0)
    g.party[cleric].levels[spells._level_index(g.party[cleric], 2)] = 9
    g.party[0].hp_max, fixed_roll = 500, fixed(1)
    g.book = spells.Book(char=cleric, type=1) if hasattr(spells, "Book") else None
    from types import SimpleNamespace as NS
    b = NS(char=cleric, type=1, scroll_slot=0)
    g.book = b
    healed = []
    for nm, base in (("cure light", 1), ("cure serious", 3), ("cure critical", 6)):
        g.active_spell = find(nm)
        g.party[0].hp = 10
        spells._callback("start", g.active_spell)(g, b, 0)
        healed.append(g.party[0].hp - 10 - base)
    expect(f"{gid}: a level 9 cleric's cures heal 9, 36, 45 more", healed, [9, 36, 45])
    g.active_spell = find("lay on hands")
    g.book = None

    # -- acid arrow
    g = make()
    m = foe(g, 0, 10, 13)
    n = find("acid arrow")
    kind = next(k for k, o in enumerate(T.MAGIC_OBJECTS) if o[0] == n)
    fixed(4)
    M_LEVEL = 9
    spells_mage_level, spells.mage_level = spells.mage_level, lambda g, ci: M_LEVEL
    fo = NS(attacker=1, block=m.block, pos=2, direction=0, flags=T.MAGIC_OBJECTS[kind][2], callback=n, magic=kind, starting=False)
    g.combat.character_hits = lambda *a, **k: True
    magic.hit(g, fo)
    first = 500 - m.hp
    expect(f"{gid}: acid arrow hits as before (2d4 x 3), then burns", (first, m.acid_turns), (24, 3))
    m.mode = 4
    seen = []
    for _ in range(5):
        before = m.hp
        g.mover.update_unit(0)
        seen.append(before - m.hp)
    expect(f"{gid}: ... 1d4 on each of its next three turns", seen, [4, 4, 4, 0, 0])
    m2 = foe(g, 1, 12, 13, hp=26)
    fo.block = m2.block
    magic.hit(g, fo)
    g.combat.flashing.clear()
    g.mover.update_unit(0)
    expect(f"{gid}: the acid can kill", m2.hp <= 0, True)

    # -- cone of cold's freeze
    g = make()
    m = foe(g, 0, 10, 14)
    fixed(26)
    expect(f"{gid}: a roll of 26 doesn't freeze", (spells.freeze_monster(g, m), m.mode), (False, 4))
    fixed(25)
    expect(f"{gid}: 25 does: held for five turns", (spells.freeze_monster(g, m), m.mode, m.spell_left), (True, 10, 5))
    m.flags |= 1
    acts = []
    g.monster_close_attack = lambda mm: acts.append("attack")
    at = m.block
    turns = 0
    while m.mode == 10 and turns < 20:
        g.mover.update_unit(0)
        turns += 1
        if acts or m.block != at:
            break
    expect(f"{gid}: ... no move, no attack till five of its turns are over", (turns, acts, m.block == at), (5, [], True))
    m = foe(g, 0, 10, 14)
    fixed(1)
    b = NS(char=2, type=0, scroll_slot=0)
    spells._start_cone_of_cold(g, b, 0)
    while g.explosions:
        magic.update_explosions(g, 50)
    expect(f"{gid}: the spell itself: hurt (9d4+9) and frozen", (500 - m.hp, m.mode), (18, 10))

    # -- the ice storm
    n = find("ice storm")
    kind = next(k for k, o in enumerate(T.MAGIC_OBJECTS) if o[0] == n)

    def cast(g):
        g.flying.clear()
        magic.launch(g, 1, kind, g.combat.party_block, 0, 0)

    g = make()
    fixed(1)                                             # 1d6 -> 1, x 9; a save (d20 of 1) always fails
    mid, side = foe(g, 0, 10, 13), foe(g, 1, 11, 13)
    late = foe(g, 2, 14, 13)
    for mm in (mid, side, late):
        mm.unit = 3
    g.unit_clock = [10 ** 9] * 4
    g.idle_clock = -10 ** 9
    cast(g)
    for _ in range(60):
        g._update(55)
        if g.ice_storms:
            break
    expect(f"{gid}: the storm settles on the first monster's square", [s.block for s in g.ice_storms], [13 * 32 + 10])
    expect(f"{gid}: ... which is hit; the square beside isn't", (500 - mid.hp, 500 - side.hp), (9, 0))
    expect(f"{gid}: ... and nothing is left in the air", g.flying, [])
    entered = None
    ms = 0
    while g.ice_storms and ms < 20000:
        g._update(55)
        ms += 55
        if entered is None and ms > 3 * magic.STORM_TURN_MS + 200:
            late.block = 13 * 32 + 10
            late.pos = 1
            mid.pos = 2
            g._update(55)
            ms += 55
            entered = 500 - late.hp
    expect(f"{gid}: five hits in five turns for one who stays", 500 - mid.hp, 45)
    expect(f"{gid}: one who comes in is hit at once", entered, 9)
    expect(f"{gid}: over after five turns", abs(ms - 5 * magic.STORM_TURN_MS) <= 60, True)
    expect(f"{gid}: the square beside never hit", side.hp, 500)

    g = make()
    fixed(1)
    cast(g)
    for _ in range(80):
        g._update(55)
        if g.ice_storms:
            break
    storm = g.ice_storms[0]
    expect(f"{gid}: with nobody there it comes down where its flight ends (4 squares)", storm.block, 11 * 32 + 10)
    hp = [c.hp for c in g.party]
    g.party[0].hp = g.party[0].hp_max = 200
    g.player.y = 11
    g._update(55)
    first = 200 - g.party[0].hp
    expect(f"{gid}: the party walks in: hit (save for half)", first in (4, 9), True)
    g._update(55)
    expect(f"{gid}: ... not again before a turn is over", 200 - g.party[0].hp, first)
    for _ in range(26):
        g._update(55)
    expect(f"{gid}: ... then again if they stay", 200 - g.party[0].hp > first, True)
    from saveload import extras_of
    g.change_level(1, 15 * 32 + 10, 0) if gid == "eob1" else g.ice_storms.clear()
    expect(f"{gid}: leaving the level ends it", g.ice_storms, [])

    g = make()
    fixed(1)
    f = list(g.level.faces[14][10])
    solid = next(w for w, fl in enumerate(g.level.wall_flags) if w and not fl & 7)
    g.level.faces[14][10] = (solid,) * 4
    g.party[0].hp = g.party[0].hp_max = 200
    cast(g)
    for _ in range(60):
        g._update(55)
    expect(f"{gid}: cast at a wall right ahead: it strikes the party once (as it always did) and doesn't stay", (g.ice_storms, 200 - g.party[0].hp in (4, 9), g.flying), ([], True, []))
    g = make()
    g.party[0].hp = g.party[0].hp_max = 200
    fixed(1)
    magic.launch(g, -1, kind, 13 * 32 + 10, 0, 2)
    for _ in range(60):
        g._update(55)
    expect(f"{gid}: a monster's storm strikes the party once and doesn't stay", (g.party[0].hp < 200, g.party[0].hp >= 150, g.ice_storms), (True, True, []))
    spells.mage_level = spells_mage_level
    rules.roll_dice = real_roll

# -- EOB1's level 10
games.select("eob1")
import combat
g = Game(load_level(DATA, 10), Player(1, 12, 0), data_dir=DATA, load_graphics=True)
drow = [(m.block % 32, m.block // 32, m.pos, m.dir) for m in g.monsters.monsters if m.block and m.type == 12]
expect("level 10: four drow in the corridor to Shindia's door", sorted(drow), [(21, 23, 0, 0), (21, 23, 1, 0), (21, 24, 0, 0), (21, 24, 1, 0)])
expect("... named, with hit points, on guard", {(combat.monster_name(g, m), 4 <= m.hp <= 32, m.mode) for m in g.monsters.monsters if m.block and m.type == 12},
       {("Drow Elf", True, 4)})
expect("... the mantis warriors as they were", sum(1 for m in g.monsters.monsters if m.block and m.type == 10), 14)
expect("... the drow's sheet loaded beside the level's two", [s.key for s in g.monster_gfx.shapes[36:38]], ["monsters/DROWELF/frame1", "monsters/DROWELF/frame2"])
rules.roll_dice = lambda rng, t, p, b=0: t * p + b
g.mover.replace_monster(0, 853, 4, 0, 11, 0, 4, 0, 4, 4)
sh = next(m for m in g.monsters.monsters if m.block == 853)
expect("Shindia: three times 5d8", (sh.hp, sh.hp_max), (120, 120))
rules.roll_dice = real_roll
import saveload
d = next(m for m in g.monsters.monsters if m.type == 12 and m.block)
g.change_level(9, 5 * 32 + 5, 0)
g.change_level(10, 12 * 32 + 1, 0)
expect("coming back: still four, not eight", sum(1 for m in g.monsters.monsters if m.block and m.type == 12), 4)
data = saveload.make_save(g) if hasattr(saveload, "make_save") else None
if data is None:
    fn = next(f for n, f in vars(saveload).items() if n in ("save_bytes", "write_save", "build_save", "to_save"))
    data = fn(g, "t") if fn.__code__.co_argcount > 1 else fn(g)
g2 = saveload.load_save(DATA, data, load_graphics=True)
dd = [m for m in g2.monsters.monsters if m.block and m.type == 12]
expect("saved and loaded: the four, with their sheet", (len(dd), {m.shape for m in dd}, combat.monster_name(g2, dd[0])), (4, {2}, "Drow Elf"))
expect("... Shindia's hit points kept", next(m.hp for m in g2.monsters.monsters if m.block == 853), 120)
expect("other levels: nothing added", sum(1 for m in Game(load_level(DATA, 9), Player(5, 5, 0), data_dir=DATA, load_graphics=False).monsters.monsters if m.type == 12 and m.block), 0)
print("FAILS:", fails)
sys.exit(1 if fails else 0)
