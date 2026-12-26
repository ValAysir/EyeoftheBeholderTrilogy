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

"""(trilogy build) Step E4: EOB2's monsters and combat - the monster data and
rule flags, movement (sprites_eob.cpp's GI_EOB2 branches), ranged attacks, the
hit and damage rules, killMonsterExtra. Skips without EOB2_DATA."""
from _env import SRC, DATA, OUT, DATA2  # (paths: see _env.py)
import dataclasses
import sys

import games

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


if not DATA2:
    print("skipped: EOB2_DATA isn't set")
    print("FAILS:", fails)
    sys.exit(0)

import assets
import monsters as M
from game import Game, find_start, block_of

# --- Task 1: the data
games.select("eob2")
try:
    info9 = assets.load_level_infos(DATA2, 9)[0]
    k9 = M.monster_type_from_props(info9.monster_props[0])
    expect("level 9 type 0: the remote weapons", (k9.remote_weapons, k9.remote_weapon_change_mode),
           ((10, 11, 12, 13), 2))
    expect("... the immunity flags carried", k9.immunity_flags, info9.monster_props[0].immunity_flags)
    games.select("eob1")
    expect("EOB1 types: defaults", [(t.immunity_flags, t.remote_weapon_change_mode, t.remote_weapons)
                                    for t in M.monster_types()][:2], [(0, 0, ()), (0, 0, ())])
    games.select("eob2")
    T = games.T
    expect("MONSTER_STEP_DIAG (kEoB2MonsterStepTable1DOS)", tuple(T.MONSTER_STEP_DIAG),
           (1, -32, 0, 0, 0, 32, 1, 0, 0, 0, -1, 32, -1, 0, 0, -32))
    expect("MONSTER_MEDIUM_POS (kEoB2MonsterCloseAttUnkTableDOS)", tuple(T.MONSTER_MEDIUM_POS),
           (-1, 3, -1, -1, -1, -1, -1, -1, 0, 2, -1, 1))
    bad = []
    for n in range(1, 17):
        for sub in range(len(assets.load_level_infos(DATA2, n))):
            lvl = assets.load_level(DATA2, n, sub)
            g = Game(lvl, find_start(lvl, n), data_dir=DATA2)
            for m in g.monsters.monsters:
                if m.block and (not 1 <= m.steps_till_ranged <= 3 or m.sub != sub):
                    bad.append((n, sub, m.steps_till_ranged, m.sub))
    expect("every level: monsters start with 1d3 steps to a ranged attack, in their sub-level", bad[:5], [])
    lvl2 = assets.load_level(DATA2, 2, 0)
    faces = {f for row in lvl2.faces for cell in row for f in cell}
    plain = sorted(w for w in faces if lvl2.plain_door(w))
    named = {w.wall_id for w in lvl2.info.walls}
    expect("level 2: some plain door walls", bool(plain), True)
    expect("... none of them named by the .INF", [w for w in plain if w in named], [])
    named_doors = []                              # (door walls a level's .INF gives a decoration)
    for n in range(1, 17):
        lv = assets.load_level(DATA2, n, 0)
        named_doors += [(n, w.wall_id, lv.plain_door(w.wall_id)) for w in lv.info.walls
                        if 3 <= w.wall_id <= 7 or 13 <= w.wall_id <= 17]
    # (No EOB2 .INF names walls 3-7 or 13-17: every such door is a plain one. The rule is
    #  checked on a wall added to shaped_walls, as an .INF entry would.)
    expect("no level's .INF names a door wall 3-7 / 13-17", named_doors, [])
    lvl2.shaped_walls.add(plain[0])
    expect("... a door wall an .INF names isn't plain", lvl2.plain_door(plain[0]), False)
    expect("... walls outside the door ranges never are", any(lvl2.plain_door(w) for w in (1, 2, 8, 12, 18, 72)), False)
finally:
    games.select("eob1")


# --- helpers for the behaviour tests
import script as S


def game_on(n=2, sub=0):
    """A game on an EOB2 level with no monsters (each test places its own)."""
    lvl = assets.load_level(DATA2, n, sub)
    g = Game(lvl, find_start(lvl, n), data_dir=DATA2)
    g.rng.seed(7)
    g.monsters.monsters = [M.Monster() for _ in range(len(g.monsters.monsters))]
    for c in g.party:
        if c.present:
            c.hp = c.hp_max = 200
    return g


def put(g, typ, block, pos=4, d=0, **changes):
    """One of the level's type `typ` on `block` (its kind changed by `changes`)."""
    kind = dataclasses.replace(M.monster_type_from_props(g.level.info.monster_props[typ]), **changes)
    i = next(i for i, m in enumerate(g.monsters.monsters) if not m.block)
    m = M.Monster(type=typ, unit=0, block=block, pos=pos, dir=d, hp=50, hp_max=50, steps_till_ranged=1,
                  ranged_attacks=kind.ranged_attacks, level_kind=kind)
    g.monsters.monsters[i] = m
    return m


def at(g, x, y):
    return block_of(x % 32, y % 32)


def open_room(g, w=2, h=2):
    """(x, y) of a w x h area of plain open squares, with no scripts."""
    lv = g.level
    trig = lv.info.triggers
    for y in range(1, 31 - h):
        for x in range(1, 31 - w):
            sq = [(x + i, y + j) for j in range(h) for i in range(w)]
            if all(lv.is_open_block(a, b) and block_of(a, b) not in trig for a, b in sq):
                return x, y
    raise AssertionError("no open area")


def stand(g, x, y, facing=0):
    g.player.x, g.player.y, g.player.facing = x, y, facing


def body(*cmds):
    return bytes(v & 0xFF for v in cmds)


def scripts(g, parts, triggers):
    """Give the game a runner over `parts` (name -> command bytes); `triggers`
    maps block -> (trigger flags, name)."""
    data = bytearray(b"\0\0")
    offs = {}
    for name, code in parts.items():
        offs[name] = len(data)
        data += code
    data[0:2] = len(data).to_bytes(2, "little")
    g.runner = S.ScriptRunner(g, bytes(data), {b: (f, offs[n]) for b, (f, n) in triggers.items()})
    g.flags[17] = 0


ARRIVE, LEAVE = 0x200 << 3, 0x400 << 3               # trigger flags allowing events 0x200 / 0x400


def gflag(g, bit):
    return bool(g.flags[17] & (1 << bit))


# --- Task 2: movement
games.select("eob2")
try:
    # placeMonster's scripts: leaving A runs A's (0x400), arriving at B runs B's (0x200)
    g = game_on()
    x, y = open_room(g, 3, 1)
    A, B = at(g, x, y), at(g, x + 1, y)
    stand(g, x + 2, y, 3)
    scripts(g, {"a": body(-9, -16, 2, -15), "b": body(-9, -16, 3, -15)}, {A: (LEAVE, "a"), B: (ARRIVE, "b")})
    m = put(g, 0, A, d=1)
    took = g.mover.next_step(m, B, 1)
    expect("a step from A to B runs A's leave script and B's arrive script",
           (took, m.block == B, gflag(g, 2), gflag(g, 3)), (True, True, True, True))

    # killMonster places it on block 0: leaving its square runs the 0x400 script
    g = game_on()
    x, y = open_room(g, 3, 1)
    A = at(g, x, y)
    stand(g, x + 2, y, 3)
    scripts(g, {"a": body(-9, -16, 4, -15)}, {A: (LEAVE, "a")})
    m = put(g, 0, A)
    g.combat.kill(m, False)
    expect("a monster killed: its square's leave script runs", (m.block, gflag(g, 4)), (0, True))

    # nested: a running script's -13 move sets off B's script; the outer one stops after it
    g = game_on()
    x, y = open_room(g, 3, 1)
    A, B, C = at(g, x, y), at(g, x + 1, y), at(g, x + 2, y)
    stand(g, x, y + 5 if g.level.is_open_block(x, y + 5) else y, 0)
    outer = body(-6, -13, *A.to_bytes(2, "little"), *B.to_bytes(2, "little"), -9, -16, 1, -15)
    scripts(g, {"o": outer, "b": body(-9, -16, 3, -15)}, {C: (0xF8, "o"), B: (ARRIVE, "b")})
    put(g, 0, A)
    g.runner.run(C, 0x80)
    expect("nested: B's arrive script ran; the outer's next command didn't",
           (gflag(g, 3), gflag(g, 1)), (True, False))

    # a chain of nested monster scripts: the fifth is skipped, with a note (our fix)
    g = game_on()
    x, y = open_room(g, 7, 1)
    Cs = [at(g, x + i, y) for i in range(7)]
    stand(g, x, y + 3 if g.level.is_open_block(x, y + 3) else y, 0)
    parts = {f"c{i}": body(-9, -16, i, -6, -13, *Cs[i].to_bytes(2, "little"), *Cs[i + 1].to_bytes(2, "little"), -15)
             for i in range(6)}
    scripts(g, parts, {Cs[0]: (0xF8, "c0"), **{Cs[i]: (ARRIVE, f"c{i}") for i in range(1, 6)}})
    put(g, 0, Cs[0])
    notes = []
    g.note = notes.append
    g.runner.run(Cs[0], 0x80)
    expect("a chain: scripts 1-4 ran, the fifth was skipped", [gflag(g, i) for i in range(6)],
           [True, True, True, True, True, False])
    expect("... with a note", any("nested" in n for n in notes), True)

    # walkMonster: diagonally next to its target it takes the diagonal table's step
    g = game_on()
    x, y = open_room(g, 2, 2)
    stand(g, x, y, 2)
    P = at(g, x, y)
    m = put(g, 0, at(g, x + 1, y + 1), d=0)              # SE of the party, facing north
    g.mover.walk(m, P)
    expect("diagonal: facing north it steps west (MONSTER_STEP_DIAG[12])", m.block, at(g, x, y + 1))
    g = game_on()
    stand(g, x, y, 2)
    m = put(g, 0, at(g, x, y + 1), d=1)                   # straight south of the party, facing east
    g.mover.walk(m, P)
    expect("straight next to it: only turns to face it", (m.block, m.dir), (at(g, x, y + 1), 0))

    # updateMoveMonster: caps 0x800 attacks the party beside it without turning
    for caps, want in ((0x800, 1), (0, 0)):
        g = game_on()
        stand(g, x, y, 0)
        m = put(g, 0, at(g, x + 1, y), d=1, caps_flags=caps)  # east of the party, facing away
        m.dest = P
        hits = []
        g.monster_close_attack = hits.append
        g.mover.update_move(m)
        expect(f"caps {caps:#x}: attacks beside it, facing away", (len(hits), m.dir) if caps else len(hits),
               (want, 1) if caps else want)

    # getNextMonsterPos / findFreeMonsterPos: medium monsters
    g = game_on()
    x, y = open_room(g, 2, 1)
    Q = at(g, x, y)
    stand(g, x, y + 3 if g.level.is_open_block(x, y + 3) else x, 0)
    a = put(g, 0, Q, pos=4, d=2, size=1)
    b = put(g, 0, at(g, x + 1, y), d=3, size=1)
    expect("a medium one joining: quarter 3 by the table, facing 0; the one in the middle moves to 0",
           (g.mover.next_pos(b, Q), b.dir, a.pos), (3, 0, 0))
    big = put(g, 0, at(g, x + 1, y), d=3, size=2)
    expect("a big one can't join", g.mover.next_pos(big, Q), -1)

    # walkMonsterNextStep: caps 0x1000 opens a plain door; type 1 with caps 4 breaks it
    def find_door(g):
        lv = g.level
        for D in range(1024):
            for s in range(4):
                w = lv.faces[D >> 5][D & 31][s]
                if lv.plain_door(w) and lv.wall_flags[w] & 0x20 and not lv.wall_flags[w] & 4:
                    N = M.new_block(D, s)
                    if not any(lv.faces[N >> 5][N & 31]):
                        return D, s, N, w
        raise AssertionError("no closed plain door")

    for label, typ, caps, want in (("opens", 0, 0x1000, "open"), ("breaks", 1, 0x1004, "broken"),
                                   ("without 0x1000: nothing", 0, 0, None), ("a named door wall: nothing", 0, 0x1000, None)):
        g = game_on()
        D, s, N, w = find_door(g)
        stand(g, (N % 32) + 0, N // 32, 0)
        g.player.x, g.player.y = (D % 32 + 5) % 32, D // 32       # (out of the way)
        if label.startswith("a named"):
            g.level.shaped_walls.add(w)
        if typ not in g.level.info.monster_props:
            typ = 0
        m = put(g, typ, N, d=s ^ 2, caps_flags=caps)
        m.type = 1 if label == "breaks" else m.type
        took = g.mover.next_step(m, D, s ^ 2)
        faces = g.level.faces[D >> 5][D & 31]
        got = ("broken" if faces[s] == 72 and faces[s ^ 2] == 72 else
               "open" if g.moving_doors else None)
        expect(f"door: {label}", (got, took if want else took, m.block == N), (want, bool(want), True))
finally:
    games.select("eob1")


# --- Task 3: ranged attacks (updateMonsterTryDistanceAttack, EOB2)
import magic
import rules as R


def ranged_setup(n, sub, typ, **changes):
    """A monster three squares west of the party, facing it, nothing between."""
    g = game_on(n, sub)
    x, y = open_room(g, 4, 1)
    stand(g, x + 3, y, 3)
    m = put(g, typ, at(g, x, y), d=1, **changes)
    m.steps_till_ranged = 3                        # (1d3 is never more)
    return g, m


games.select("eob2")
try:
    g, m = ranged_setup(1, 0, 0)
    m.steps_till_ranged = 0
    expect("timing: 1d3 > steps -> no attack, the counter goes up",
           (g.combat.try_ranged_attack(m), m.steps_till_ranged, len(g.flying)), (False, 1, 0))

    g, m = ranged_setup(1, 0, 0)
    before = m.ranged_attacks
    tmpl = g.items.items[4].type
    ok = g.combat.try_ranged_attack(m)
    flying = [fo for fo in g.flying if not fo.thrown_by_party]
    expect("item throw (level 1 type 0, [-4]): a copy of item 4 flies at the party",
           (ok, len(flying), flying and g.items.items[flying[0].item].type == tmpl, m.ranged_attacks, m.steps_till_ranged),
           (True, 1, True, before - 1, 0))

    g, m = ranged_setup(16, 0, 0)
    saved = R.saving_throw
    R.saving_throw = lambda game, ci, t: False
    try:
        ok = g.combat.try_ranged_attack(m)
    finally:
        R.saving_throw = saved
    expect("mind blast (level 16 type 0, [20]): the message, everyone paralysed",
           (ok, "The party is hit with a psychic mind blast!" in g.messages,
            all(c.flags & R.FLAG_PARALYSED for c in g.party if c.present)),
           (True, True, True))

    cast = []
    saved = magic.monster_spell_v2
    magic.monster_spell_v2 = lambda game, mm, spell: cast.append(spell) or True
    try:
        g, m = ranged_setup(16, 1, 0)
        for _ in range(4):
            m.steps_till_ranged = 3
            g.combat.try_ranged_attack(m)
        expect("mode 1: in turn (7, 4, 3, 7)", cast, [7, 4, 3, 7])
        cast.clear()
        g, m = ranged_setup(9, 0, 0)
        for _ in range(20):
            m.steps_till_ranged = 3
            g.combat.try_ranged_attack(m)
        expect("mode 2: at random, from its list", (len(cast), set(cast) <= {10, 11, 12, 13}), (20, True))
    finally:
        magic.monster_spell_v2 = saved

    g, m = ranged_setup(9, 0, 0)
    notes = []
    g.note = notes.append
    expect("a spell (E5): cast - a magic object flies, the attack spent, nothing noted",
           (g.combat.try_ranged_attack(m), any(fo.magic >= 0 for fo in g.flying), any("step E5" in n for n in notes),
            m.steps_till_ranged), (True, True, False, 0))

    g, m = ranged_setup(1, 0, 0, remote_weapons=())
    expect("an empty weapon list: no attack, the counter kept (Review Focus 4)",
           (g.combat.try_ranged_attack(m), m.steps_till_ranged), (False, 3))
    g, m = ranged_setup(1, 0, 0)
    g.items.duplicate = lambda item: 0
    expect("no free item place: no exception, the attack spent", (g.combat.try_ranged_attack(m), len(g.flying)), (True, 0))
finally:
    games.select("eob1")


# --- Task 4: hitting and being hit (eobcommon.cpp's EOB2 branches)
import actions
import combat as CB
import hud


def weapon(g, value, cleric=False):
    """A melee weapon (kind 1) of the given magic value; a cleric's (allowed
    classes & 4) or not."""
    items = g.items
    for i, it in enumerate(items.items):
        t = items.types[it.type]
        if i and t.extra & 0x7F == 1 and bool(t.allowed_classes & 4) == cleric:
            new = items.duplicate(i)
            items.items[new].value = value
            return new
    raise AssertionError("no such weapon")


def ahead_of_party(g):
    """The party in an open 1 x 2 area facing north; the square ahead."""
    x, y = open_room(g, 1, 2)
    stand(g, x, y + 1, 0)
    return at(g, x, y)


def hits_any(g, m, item, seeds=40):
    out = False
    for sd in range(seeds):
        g.rng.seed(sd)
        out |= g.combat.character_hits(0, m, item, True)
    return out


games.select("eob2")
try:
    g = game_on()
    F = ahead_of_party(g)
    for imm, need in ((0x200, 1), (0x1000, 2)):
        m = put(g, 0, F, immunity_flags=imm)
        expect(f"immunity {imm:#x}: +{need - 1} never hits, +{need} can",
               (hits_any(g, m, weapon(g, need - 1)), hits_any(g, m, weapon(g, need))), (False, True))
        m.block = 0

    def dmg(g, m, item, flags=0x100, seed=3):
        g.rng.seed(seed)
        return g.combat.monster_damage(m, 0, item, True, flags)

    g = game_on()
    F = ahead_of_party(g)
    sword = weapon(g, 0)
    plain = put(g, 0, F, immunity_flags=0, damage_modifier_evade=0)
    base = [dmg(g, plain, sword, seed=s) for s in range(10)]
    half = put(g, 0, F, immunity_flags=0x100, damage_modifier_evade=0)
    expect("immunity 0x100 halves an ordinary weapon", [dmg(g, half, sword, seed=s) for s in range(10)],
           [b >> 1 for b in base])
    m2000 = put(g, 0, F, immunity_flags=0x2000, damage_modifier_evade=0)
    expect("immunity 0x2000, +0: a quarter (0 stays the value, 0)", [dmg(g, m2000, sword, seed=s) for s in range(10)],
           [b >> 2 for b in base])
    sword3 = weapon(g, 3)
    base3 = [dmg(g, plain, sword3, seed=s) for s in range(10)]
    expect("immunity 0x2000, +3: half", [dmg(g, m2000, sword3, seed=s) for s in range(10)], [b >> 1 for b in base3])
    m10 = put(g, 0, F, immunity_flags=0x10, damage_modifier_evade=0)
    expect("the immunity table: a magic-effect blow (flag 1) against immunity 0x10 does nothing",
           (dmg(g, m10, sword, 0x101), dmg(g, plain, sword, 0x101) > 0), (0, True))

    # the hit roll's bonus: party effect 0x8000 (EOB2), not in EOB1
    def threshold(g, m, item):
        saved = g.combat.roll
        try:
            for r in range(1, 21):
                g.combat.roll = lambda *a, r=r: r
                if g.combat.character_hits(0, m, item, True):
                    return r
        finally:
            g.combat.roll = saved
    g.party_effects = 0
    t0 = threshold(g, plain, sword)
    g.party_effects = 0x8000
    t1 = threshold(g, plain, sword)
    games.select("eob1")
    t1_eob1 = threshold(g, plain, sword)
    games.select("eob2")
    g.party_effects = 0
    expect("party effect 0x8000: one less needed (EOB2), not EOB1", (t1, t1_eob1), (t0 - 1, t0))

    # monsterCloseAttack: caps 0x4000 goes on to more characters; 0x8000 petrifies
    def swing(caps, saves=True):
        g = game_on()
        F = ahead_of_party(g)
        m = put(g, 0, F, d=2, caps_flags=caps, hit_chance=-100, attacks=1, damage=[(1, 1, 4)] * 3)
        hp = [c.hp for c in g.party]
        saved = R.saving_throw
        R.saving_throw = lambda game, ci, t: saves
        try:
            g.combat.resolve_attack(m)
        finally:
            R.saving_throw = saved
        return g, sum(1 for c, h in zip(g.party, hp) if c.hp < h)
    expect("one character struck without 0x4000; several with it", (swing(0)[1], swing(0x4000)[1] >= 2), (1, True))
    g, _ = swing(0x8000, saves=False)
    expect("caps 0x8000: petrified", (any(c.flags & R.FLAG_PETRIFIED for c in g.party),
                                      any("PETRIFIED" in t for t in g.messages)), (True, True))

    # inflictMonsterDamage: caps 0x2000 explodes, hurting the party next to it
    g = game_on()
    F = ahead_of_party(g)
    m = put(g, 0, F, d=2, caps_flags=0x2000)
    hp = sum(c.hp for c in g.party)
    g.combat.damage_monster(m, 1, False)
    for _ in range(20):
        g.combat.update(55)
    expect("caps 0x2000: it explodes - the party hurt, it dead", (sum(c.hp for c in g.party) < hp, m.hp <= 0, m.block),
           (True, True, 0))

    # closeDistanceAttack: BASH / HACK at a breakable side; every 0xFF side of that square goes up
    def wall_hit(sword):
        g = game_on()
        item = weapon(g, 0) if sword else 0
        F = ahead_of_party(g)
        lv = g.level
        web = next(w for w in range(1, 255) if lv.special_types[w] not in (0xFF,) and lv.special_types[w + 1] != 0xFF
                   and w not in lv.shaped_walls and w > 100)
        lv.special_types[web] = 0xFF
        x, y = F % 32, F // 32
        for s in range(4):
            lv.set_face(x, y, s, web)
        res, _t = actions.melee_attack(g, 0, item)
        return res, [lv.face(x, y, s) for s in range(4)], web
    res, faces, web = wall_hit(False)
    expect("bare hands at a cobweb: BASH (-5); all four 0xFF sides go up", (res, faces), (-5, [web + 1] * 4))
    res, faces, web = wall_hit(True)
    expect("with a sword: HACK (-2)", res, -2)
    expect("the hud's -5", hud._SLOT_TEXT.get(-5), ("BASH",))

    # a stoned monster crumbles; killMonster drops 1 in 10
    g = game_on()
    F = ahead_of_party(g)
    m = put(g, 0, F)
    m.flags |= 0x20
    res, _ = g.combat.melee(0, 0)
    expect("a stoned monster: dust", (res, m.block, CB.MSG_DUST in g.messages), (-2, 0, True))
    for r, want in ((1, True), (2, False)):
        g = game_on()
        F = ahead_of_party(g)
        m = put(g, 0, F, pos=0)
        m.rand_item = 4
        g.combat.roll = lambda *a, r=r: r
        g.combat.kill(m, False)
        expect(f"a drop when 1d10 is {r}", bool(g.items.queues.get(F, 0)), want)
finally:
    games.select("eob1")


# --- Task 5: killMonsterExtra - Dran and the dragon
games.select("eob2")
try:
    g = game_on(16, 1)
    notes = []
    g.note = notes.append
    F = ahead_of_party(g)
    dran = put(g, 0, F)
    dran.sub, dran.shape = 1, 0
    g.combat.kill(dran, True)
    expect("Dran killed: the dragon in his place", (dran.block, dran.type, dran.hp, dran.hp_max, dran.shape,
                                                    dran.ranged_attacks, dran.cur_ranged_weapon, dran.kind.caps_flags),
           (F, 1, 150, 150, 1, 255, 0, 0x5206))
    expect("... the transformation scene plays (E8), no note", (g.scenes, any("Dran" in n for n in notes)),
           (["dran"], False))
    g.combat.kill(dran, True)
    expect("the dragon killed: gone, the finale due (E8), no note",
           (dran.block, any("finale" in n for n in notes), g.finale_due, g.ending), (0, False, True, False))
    g.open_inventory(0)
    g.update(10)
    expect("killed with the inventory open: the finale waits (Review Focus 4)", (g.finale_due, g.ending),
           (True, False))
    g.close_inventory()
    g.update(10)
    expect("... and starts once it's closed: the game ends for the finale (no letter)",
           (g.finale_due, g.ending, g.menu_request, g.parchment), (False, True, True, None))
    import saveload
    final = saveload.SAVE_DIR / saveload.FINAL_NAME
    expect("... after the final save (E9): EOB2's layout, in its saves folder",
           (final.is_file() and final.stat().st_size, final.parent.name), (46891, "eob2"))

    g = game_on(16, 0)
    F = ahead_of_party(g)
    m = put(g, 0, F)
    g.combat.kill(m, True)
    expect("type 0 on level 16 sub-level 0: an ordinary death", (m.block, g.finale_due), (0, False))

    g = game_on(16, 1)
    notes = []
    g.note = notes.append
    del g.level.info.monster_props[1]
    F = ahead_of_party(g)
    dran = put(g, 0, F)
    dran.sub = 1
    g.combat.kill(dran, True)
    expect("no type 1 to become: noted, and Dran stays dead (Review Focus 5)",
           (dran.block, any("no dragon" in n for n in notes)), (0, True))
finally:
    games.select("eob1")

print("FAILS:", fails)
sys.exit(1 if fails else 0)
