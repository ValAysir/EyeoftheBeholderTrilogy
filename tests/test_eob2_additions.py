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

"""(trilogy build) Step E11a: our additions working in EOB2 - gambits and
combat-log names from each game's data, EOB2's replacement music, and the
shared additions tested in EOB2. The EOB2 parts skip without EOB2_DATA."""
from _env import SRC, DATA, OUT, DATA2  # (paths: see _env.py)
import os
import sys
import types

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if ok or len(repr(got)) < 300 else repr(got)[:300],
          "" if ok else f"(wanted {want!r})"[:400])


import games
import gambits
import combat
import spells
import assets as A

# --- Task 1: gambits and combat-log names from each game's data -------------------------------------

# EOB1's, as they were before E11a (pinned: they must not change).
EOB1_SPELL_ACTIONS = (('spell:1', 'Armor'), ('spell:2', 'Burning Hands'), ('spell:3', 'Detect Magic'), ('spell:4', 'Magic Missile'), ('spell:6', 'Shield'), ('spell:7', 'Shocking Grasp'), ('spell:8', 'Invisibility'), ('spell:10', "M's Acid Arrow"), ('spell:11', 'Stinking Cloud'), ('spell:12', 'Dispel Magic'), ('spell:13', 'Fireball'), ('spell:14', 'Flame Arrow'), ('spell:15', 'Haste'), ('spell:16', 'Hold Person'), ('spell:17', "Invisibility 10'"), ('spell:18', 'Lightning Bolt'), ('spell:19', 'Vampiric Touch'), ('spell:20', 'Fear'), ('spell:21', 'Ice Storm'), ('spell:22', 'Stoneskin'), ('spell:23', 'Cloudkill'), ('spell:24', 'Cone of Cold'), ('spell:25', 'Hold Monster'), ('spell:53', 'Identify'), ('spell:26', 'Bless'), ('spell:27', 'Cure Light Wnds'), ('spell:28', 'Cause Light Wnds'), ('spell:29', 'Detect Magic'), ('spell:30', 'Protect-Evil'), ('spell:31', 'Aid'), ('spell:32', 'Flame Blade'), ('spell:33', 'Hold Person'), ('spell:34', 'Slow Poison'), ('spell:35', 'Create Food'), ('spell:36', 'Dispel Magic'), ('spell:37', 'Magical Vestment'), ('spell:38', 'Prayer'), ('spell:39', 'Remove Paralysis'), ('spell:40', 'Cure Serious'), ('spell:41', 'Cause Serious'), ('spell:42', 'Neutral-Poison'), ('spell:43', "Protect-Evil 10'"), ('spell:44', 'Protect-Lightning'), ('spell:45', 'Cure Critical'), ('spell:46', 'Cause Critical'), ('spell:47', 'Flame Strike'), ('spell:48', 'Raise Dead'), ('spell:49', 'Lay on Hands'))
EOB1_MONSTER_NAMES = {'KOBOLD': 'Kobold', 'LEECH': 'Giant Leech', 'ZOMBIE': 'Zombie', 'SKELETON': 'Skeleton', 'KUOTOA': 'Kuo-Toa', 'FLIND': 'Flind', 'SPIDER': 'Giant Spider', 'DWARF': 'Dwarf', 'KENKU': 'Kenku', 'MAGE': 'Dark Mage', 'DROWELF': 'Drow Elf', 'SKELWAR': 'Skeleton Warrior', 'DRIDER': 'Drider', 'HELLHND': 'Hell Hound', 'RUST': 'Rust Monster', 'DISBEAST': 'Displacer Beast', 'MANTIS': 'Mantis Warrior', 'XORN': 'Xorn', 'MFLAYER': 'Mind Flayer', 'XANATH': 'Xanathar', 'GOLEM': 'Stone Golem'}

games.select("eob1")
from games import T
expect("EOB1 skips mage spells 5 and 9 (Read Magic, Knock)", getattr(T, "GAMBIT_SKIP_MAGE", None), (5, 9))
expect("EOB1's gambit spell actions, unchanged", gambits.spell_actions() if hasattr(gambits, "spell_actions") else None,
       EOB1_SPELL_ACTIONS)
expect("EOB1's monster names, unchanged", getattr(T, "MONSTER_NAMES", None), EOB1_MONSTER_NAMES)

if DATA2:
    games.select("eob2")
    pictures = sorted({s[1].upper() for n in range(1, 17) for info in A.load_level_infos(DATA2, n)
                       for s in info.monster_sets if s})
    names = getattr(T, "MONSTER_NAMES", {})
    expect("EOB2 names every monster picture its levels use", [p for p in pictures if p not in names], [])
    g = types.SimpleNamespace(level=types.SimpleNamespace(info=A.load_level_infos(DATA2, 1)[0]))
    expect("level 1's guard is a Guard", combat.monster_name(g, types.SimpleNamespace(shape=0)), "Guard")
    g.level.info = types.SimpleNamespace(monster_sets=[(1, "NEWBEAST"), None])
    expect("a picture with no name: its file's name (Review Focus 1)",
           combat.monster_name(g, types.SimpleNamespace(shape=0)), "Newbeast")
    acts = gambits.spell_actions() if hasattr(gambits, "spell_actions") else ()
    own = set(n for n in spells.MAGE_LIST if n) | set(n for n in spells.CLERIC_LIST if n)
    expect("EOB2's gambit spells are EOB2's", [n for _k, n in acts if n not in own], [])
    expect("... every EOB2 spell offered (none skipped)", len(acts),
           sum(1 for n in spells.MAGE_LIST if n) + sum(1 for n in spells.CLERIC_LIST if n))
    expect("the action names follow the game", gambits.ACTION_NAMES.get("spell:1"), spells.MAGE_LIST[1])

    # Review Focus 2: a gambit naming a spell the game doesn't offer
    import stress
    gg, _group = stress.fight_setup(DATA2, 4, 0, 0)
    mage = next(c for c in gg.party if c.present and 1 in __import__("party").CLASS_TYPES[c.cls])
    mage.gambits = [["any", "spell:9999"]]
    mage.gambits_on = True
    try:
        gambits.actions_for(mage)
        for _ in range(20):
            gambits.update(gg, 55)
        err = ""
    except Exception as exc:
        err = f"{type(exc).__name__}: {exc}"
    expect("a gambit with a spell the game doesn't offer: no crash, nothing cast (Review Focus 2)", err, "")
    games.select("eob1")

# --- Task 2: EOB2's replacement music ----------------------------------------------------------------

import audio
import saveload
from game import Game, find_start

if DATA2:
    games.select("eob2")
    asked = []
    real_level_music = audio.level_music
    audio.level_music = lambda number, boss=False, block=None: asked.append((number, boss))
    try:
        lair = A.load_level(DATA2, 16, 1)
        gl = Game(lair, find_start(lair, 16), data_dir=DATA2)
        asked.clear()
        gl.update_music()
        expect("Dran's lair (until the dragon dies): the boss music", asked[-1:], [(16, True)])
        data = saveload.build_save(gl)
        asked.clear()
        loaded = saveload.load_save(DATA2, data)
        loaded.update_music()
        expect("a save in the lair loaded back: the boss music (Review Focus 3)", asked[-1:], [(16, True)])
        gl.finale_due = True
        asked.clear()
        gl.update_music()
        expect("the dragon dead (finale due): no boss music (Review Focus 3)", asked[-1:], [(16, False)])
        top = A.load_level(DATA2, 16, 0)
        gt = Game(top, find_start(top, 16), data_dir=DATA2)
        asked.clear()
        gt.update_music()
        expect("level 16 outside the lair: the level's music", asked[-1:], [(16, False)])
    finally:
        audio.level_music = real_level_music

    # the intro and finale: a replacement file instead of the original's song, the pace kept
    import sequences
    import sequences_eob2 as S2
    calls = []
    saved = {n: getattr(audio, n) for n in ("replacement", "music", "play")}
    audio.music = lambda *a, **k: calls.append("adlib song")
    audio.play = lambda *a, **k: None

    def run_intro(replaced):
        calls.clear()
        audio.replacement = lambda cue: (calls.append(("replacement", cue)), replaced)[1]
        h = S2.Helper(sequences.SeqScreen(DATA2), "intro")
        return sum(S2.intro(h.s, helper=h)), list(calls)

    try:
        t_orig, c_orig = run_intro(False)
        t_repl, c_repl = run_intro(True)
        expect("no file: the intro asks for one, then plays the original's song",
               (("replacement", "intro") in c_orig, "adlib song" in c_orig), (True, True))
        expect("a file: the intro plays it and not the original's song", ("adlib song" in c_repl), False)
        expect("... at the original song's pace (Review Focus 4)", t_repl, t_orig)
    finally:
        for n, f in saved.items():
            setattr(audio, n, f)
    expect("no player: replacement() plays nothing", audio.replacement("intro"), False)
    games.select("eob1")

# --- Task 3: the shared additions, tested in EOB2 -----------------------------------------------------

import random
import shutil
import pathlib
import actions as ACT
import iteminfo
import camp
import gamepad
import game as GM
from game import DELTAS, block_of, turn
from monsters import MODE_HUNT


def eob2_game(n, sub=0, graphics=False):
    lv = A.load_level(DATA2, n, sub)
    return Game(lv, find_start(lv, n), data_dir=DATA2, load_graphics=graphics)


if DATA2:
    games.select("eob2")
    from games import T

    # reach, rear and flank attacks (test_rear_flank)
    g = eob2_game(4)
    X, Y, F = g.player.x, g.player.y, g.player.facing
    m = next(mm for mm in g.monsters.monsters if mm.level_kind is not None)   # (a real one: a wolf)
    for mm in g.monsters.monsters:
        mm.block = 0
    d = turn(F, 2)
    m.block, m.mode, m.hp, m.hp_max = block_of(X + DELTAS[d][0], Y + DELTAS[d][1]), MODE_HUNT, 50, 50
    expect("EOB2: a wolf behind - the back rank reaches it, the front doesn't",
           (ACT.melee_reach(g, 2), ACT.melee_reach(g, 3), ACT.melee_reach(g, 0)), ((m.block, d), (m.block, d), None))
    res, target = ACT.melee_attack(g, 2, 0)
    expect("... and strikes it", (res != ACT.STATUS_CANT_REACH, target is m), (True, True))

    # the combat log, with EOB2's names (test_combat_log)
    m.block = block_of(X + DELTAS[F][0], Y + DELTAS[F][1])
    fighter = g.party[0]
    fighter.disabled_slots = 0
    hits = combat.Combat.character_hits
    combat.Combat.character_hits = lambda self, ci, mm, item, melee: True
    try:
        g.messages.clear()
        ACT.use_weapon(g, 0, 0, fighter.inventory[0])
    finally:
        combat.Combat.character_hits = hits
    expect("EOB2: the combat log names the Wolf", [s for s in g.messages if "hits the Wolf for" in s][:1] != [], True)

    # item descriptions (iteminfo)
    bad = []
    for i in range(1, len(g.items.items)):
        if g.items.items[i].type < 0:
            continue
        try:
            iteminfo.describe(g, 0, i)
        except Exception as exc:
            bad.append((i, f"{type(exc).__name__}: {exc}"))
    expect("EOB2: every item describes", bad[:3], [])

    # lock picking (test_lockpick)
    found = None
    for n in range(1, 17):
        for sub in range(len(A.load_level_infos(DATA2, n))):
            gg = eob2_game(n, sub)
            locks = [b for b in gg.level.info.triggers if gg.lock_of(b) == "pickable"]
            if locks:
                found = (gg, locks[0])
                break
        if found:
            break
    # (the user, 2026-11-28: "keep the lock pick change from EOB1, so you don't have to hold the
    # picks, just have them in the inventory of any character")
    expect("EOB2: its locks are read (a door picks open)", found is not None, True)
    print("     the first pickable EOB2 lock:", found and (found[0].level_number, found[0].level.sub, found[1]))
    gg, lock = found
    gg.monsters.monsters.clear()
    ci, slot = gg.find_lockpicks()
    picks = gg.party[ci].inventory[slot]
    real = random.randint
    random.randint = lambda a, b: a                  # (every roll its lowest: picked)
    try:
        gg.messages.clear()
        tried = gg.pick_lock(lock)
    finally:
        random.randint = real
    expect("EOB2: a click with nothing in hand uses the thief's picks, and the lock is picked",
           (tried, any("you pick the lock" in m for m in gg.messages)), (True, True))
    expect("... the picks back in the pack, the hand empty", (gg.party[ci].inventory[slot], gg.hand), (picks, 0))
    g15 = eob2_game(15)
    g15.monsters.monsters.clear()
    slot_locks = sorted(b for b in g15.level.info.triggers if g15.lock_of(b) == "unpickable")
    expect("EOB2: a lock picks can't open (level 15's: only ever 'you fail') is said at once",
           (bool(slot_locks), slot_locks and g15.pick_lock(slot_locks[0]), g15.messages[-1:]),
           (True, True, [GM.MSG_CANT_PICK]))

    # rest until healed (test_step43)
    g = eob2_game(4)
    g.monsters.monsters.clear()
    hurt = g.party[0]
    hurt.hp = hurt.hp_max - 3
    g.open_camp()
    at = next(i for i, b in enumerate(g.camp.view.buttons) if b.value == "rest_healed")
    bx, by, bw, bh = g.camp.view.buttons[at].rect
    g.camp_event("click", (bx + 3, by + 3))
    for _ in range(200000):
        if g.camp is None or isinstance(g.camp.view, camp.MenuView):
            break
        if isinstance(g.camp.view, camp.TextBoxView):
            g.camp_event("key", key="enter")
        else:
            g.camp.tick(50)
    expect("EOB2: rested until healed", hurt.hp, hurt.hp_max)

    # autosave (test_step43)
    saveload.SAVE_DIR = pathlib.Path(OUT) / "saves_e11a"
    shutil.rmtree(saveload.SAVE_DIR, ignore_errors=True)
    g = eob2_game(4)
    five = find_start(A.load_level(DATA2, 5), 5)
    g.change_level(5, block_of(five.x, five.y), five.facing)
    expect("EOB2: another level, an autosave due", (g.level_number, g.autosave_due), (5, True))
    expect("... written", saveload.auto_save(g), True)
    raw = saveload.slot_file(saveload.AUTO_SLOT).read_bytes()
    back = saveload.load_slot(DATA2, saveload.AUTO_SLOT)
    expect("... in EOB2's own layout, and loads back on level 5", (len(raw), back.level_number), (46891, 5))

    # the controller (test_gamepad)
    g = eob2_game(4)
    g.monsters.monsters.clear()
    x0, y0 = g.player.x, g.player.y
    gamepad.apply(g, "turn_right")
    gamepad.apply(g, "turn_left")
    expect("EOB2: the pad turns", (g.player.x, g.player.y), (x0, y0))
    gamepad.apply(g, "inventory")
    expect("... Start opens the inventory", g.inventory_char, 0)
    gamepad.apply(g, "inventory")
    gamepad.apply(g, "escape")
    expect("... Back opens the camp", g.camp is not None, True)

    # Identify: EOB2 has Improved Identify; ours stays EOB1's
    expect("EOB2: our Identify too (7 Dec: mage 33, spell 70)", (T.IDENTIFY_ADDITION, "Identify" in spells.MAGE_LIST),
           ((33, 70), True))

    # the wide layout and enhanced graphics, every level (test_widescreen) - Review Focus 5
    from _env import STUBS
    sys.path.insert(0, STUBS + "/fakepg")             # (as test_widescreen: the stand-in pygame)
    import pygame
    import hires
    import renderer
    import widescreen as W
    from hires_pillow import PillowBackend
    from PIL import Image
    pack_dir = os.path.join(OUT, "wide_pack_eob2")
    os.makedirs(os.path.join(pack_dir, "ui/layout"), exist_ok=True)
    Image.new("RGB", (1920, 1200), (30, 40, 90)).save(os.path.join(pack_dir, "ui/layout/background.png"))
    B = PillowBackend()
    bad, drawn = [], 0
    for n in range(1, 17):
        for sub in range(len(A.load_level_infos(DATA2, n))):
            try:
                gw = eob2_game(n, sub, graphics=True)
                r = renderer.WideRenderer(gw, backend=B, pack=hires.Pack([pack_dir]))
                r._last_key = None
                r.draw(pygame.display.set_mode(r.size), gw)
                vx, vy = W.VIEW[0] + 100, W.VIEW[1] + 100
                if r.last_wide.getpixel((vx, vy)) != r.last_picture.getpixel((100, 100)):
                    bad.append((n, sub, "the view isn't where EOB1's is"))
                drawn += 1
            except Exception as exc:
                bad.append((n, sub, f"{type(exc).__name__}: {exc}"))
    expect("EOB2: every level and sub-level draws in the wide layout, the view in place (Review Focus 5)",
           (drawn, bad[:3]), (22, []))
    games.select("eob1")

# --- E11a final review: transfer's gambits, the credits' music, the Amiga, jump_level ---------------

if DATA2:
    import transfer
    from pathlib import Path as _P
    orig1 = (_P(DATA) / "EOBDATA.SAV")
    if not orig1.exists():
        orig1 = _P(DATA2).parent / "EYE" / "EOBDATA.SAV"
    games.select("eob2")
    extras = {"gambits": [{"on": True, "list": [["hurt", "spell:40"], ["any", "spell:27"], ["any", "spell:53"]]}]}
    chars, _old = transfer.read_party(orig1.read_bytes(), extras)
    names = [gambits.ACTION_NAMES.get(b, b) for _a, b in chars[0].gambits]
    expect("a transferred party's gambits keep their spells by name (Cure Serious, Cure Light Wnds, Identify)",
           names, ["Cure Serious", "Cure Light Wnds", "Identify"])

    # EOB2's end credits: the credits cue falls back to the finale's file, not the intro's
    import music
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        os.makedirs(os.path.join(tmp, "music"))
        for n in ("intro.ogg", "finale.ogg"):
            open(os.path.join(tmp, "music", n), "wb").close()
        files = music.MusicFiles([tmp])
        asked = []
        real_repl = audio.replacement
        audio.replacement = lambda cue: (asked.append(cue), False)[1]
        try:
            import sequences
            import sequences_eob2 as S2
            h = S2.Helper(sequences.SeqScreen(DATA2), "finale")
            h.start_song(1, "FINALE2.ADL", S2.CREDITS_CUE)
        finally:
            audio.replacement = real_repl
        expect("EOB2's end credits ask for their own cue", asked, ["endcredits"])
        expect("... which falls back to the finale's file, not the intro's",
               files.for_cue("endcredits")[0].name, "finale.ogg")

    # the Amiga option: a replacement file still replaces the Amiga's song
    saved = {n: getattr(audio, n) for n in ("is_amiga", "replacement", "amiga_track", "music_on")}
    tracks = []
    audio.is_amiga = lambda: True
    audio.music_on = lambda: True
    audio.replacement = lambda cue: True
    audio.amiga_track = lambda t: tracks.append(t)
    try:
        ha = S2.Helper(sequences.SeqScreen(DATA2), "intro")
        ha.start_song(12, "INTRO.ADL", "intro")
        ha.amiga_song(12)
        hf2 = S2.Helper(sequences.SeqScreen(DATA2), "finale")
        hf2.start_song(1, "FINALE1.ADL", "finale")
        hf2.update_amiga_sound()
    finally:
        for n, f in saved.items():
            setattr(audio, n, f)
    expect("Amiga option with replacement files: no Amiga song started over them", tracks, [])

    # jump_level (god mode's PageUp/PageDown) in EOB2: no crash
    gj = eob2_game(4)
    try:
        r = gj.jump_level(5)
        err = ""
    except Exception as exc:
        r, err = None, f"{type(exc).__name__}: {exc}"
    expect("jump_level in EOB2: no crash", err, "")
    games.select("eob1")

print(f"\n{fails} failed")
sys.exit(1 if fails else 0)
