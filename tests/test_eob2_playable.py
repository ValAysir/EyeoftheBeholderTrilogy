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


"""(trilogy build) Step E12: EOB2 playable - Darkmoon's class flags and GUI
colours, and EOB2 started every way the launcher can. The EOB2 parts skip
without EOB2_DATA."""
from _env import SRC, DATA, OUT, DATA2, STUBS  # (paths: see _env.py)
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
import party
import hud

# --- Task 1: per-game class flags and GUI colours ------------------------------------------------

def colours():
    return (hud.FRAME_LIGHT, hud.FRAME_DARK, hud.FILL, hud.SFILL, hud.BAR_BACK, hud.TAB_LIGHT, hud.TAB_DARK,
            hud.TAB_FILL)


games.select("eob2")
hud.apply_colours() if hasattr(hud, "apply_colours") else None
expect("EOB2: a ranger's flag is 0x20, a paladin's 0x10", (party.CLASS_FLAGS[1], party.CLASS_FLAGS[2]),
       (0x20, 0x10))
expect("EOB2's GUI colours (frames, fill, stats fill, bar, inactive tab)", colours(),
       (186, 181, 183, 183, 184, 182, 177, 180))
if DATA2:
    import inventory
    from items import load_items
    g = types.SimpleNamespace(items=load_items(DATA2), party=[types.SimpleNamespace(cls=c) for c in (2, 1, 3)])
    holy = next(i for i, it in enumerate(g.items.items) if i and it.type == 30)    # a cleric/paladin type (0x14)
    expect("EOB2: type 30 - the paladin yes, the ranger and the mage no",
           [inventory.usable(g, ci, holy) for ci in range(3)], [True, False, False])
games.select("eob1")
hud.apply_colours() if hasattr(hud, "apply_colours") else None
expect("EOB1 again: its flags back", (party.CLASS_FLAGS[1], party.CLASS_FLAGS[2]), (0x01, 0x05))
expect("EOB1 again: its colours back", colours(), (135, 130, 132, 180, 133, 184, 177, 180))

# --- Task 2: EOB2 starts every way ---------------------------------------------------------------
import subprocess
import tempfile
from pathlib import Path
import saveload

games.select("eob2")
size = games.current().save_size
with tempfile.TemporaryDirectory() as tmp:
    t = Path(tmp)
    expect("latest_original: none there", getattr(saveload, "latest_original", lambda d: "missing")(tmp), None)
    (t / "EOBDATA0.SAV").write_bytes(b"\0" * size)
    (t / "EOBDATA2.SAV").write_bytes(b"\2" * size)
    (t / "EOBDATA3.SAV").write_bytes(b"\3" * 10)                   # the wrong size: not a save
    os.utime(t / "EOBDATA0.SAV", (1000, 1000))
    os.utime(t / "EOBDATA2.SAV", (2000, 2000))
    os.utime(t / "EOBDATA3.SAV", (3000, 3000))
    got = getattr(saveload, "latest_original", lambda d: None)(tmp)
    expect("latest_original: the newest of the right size", got[:1] if got else got, b"\2")
games.select("eob1")

RUNNER = r"""
import sys, os
import pygame, settings, game, menus, hud as H
real = menus.run_main_menu
calls = []
def wrapped(*a, **k):
    calls.append(H.FRAME_LIGHT)
    return real(*a, **k)
menus.run_main_menu = wrapped
sys.argv = ["game.py"] + sys.argv[1:]
try:
    game.main()
except SystemExit as e:
    print("EXIT", e.code)
print("MENUS", calls)
"""


def run(*argv, data=None):
    """game.main() on the fake pygame, EOB2 chosen; (returncode, stdout, stderr)."""
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(Path(STUBS) / "fakepg"), SRC]),
               EOB_SAVE_DIR=save_dir)
    r = subprocess.run([sys.executable, "-c", RUNNER, "--game", "eob2", "--data-dir", data or DATA2,
                        "--no-launcher", "--mute", *argv], cwd=OUT, env=env, capture_output=True, text=True,
                       timeout=600)
    return r.returncode, r.stdout, r.stderr


if DATA2:
    save_dir = tempfile.mkdtemp()
    for argv in (("--menu",), ("--no-intro",), (), ("--skip-title", "--default-party"), ("--last",),
                 ("--continue",)):
        code, out, err = run(*argv)
        expect(f"EOB2 {' '.join(argv) or '(the intro)'}: runs and ends cleanly",
               (code, "Traceback" in err, "EXIT" in out), (0, False, False))
        if argv in (("--menu",), ("--no-intro",)):
            menus = [l for l in out.splitlines() if l.startswith("MENUS")]
            expect(f"... {argv[0]}: the main menu, in Darkmoon's colours (review focus 5)",
                   menus and menus[-1], "MENUS [186]")
    # Review focus 2: "original" with no EOBDATA0-5.SAV in the folder
    bare = tempfile.mkdtemp()
    for f in Path(DATA2).iterdir():
        if not f.name.upper().endswith(".SAV"):
            os.symlink(f, Path(bare) / f.name)
    code, out, err = run("--continue", data=bare)
    expect("EOB2 --continue, no original save: a new game, no traceback", (code, "Traceback" in err), (0, False))
    expect("... the message names EOB2's saves", "EOBDATA0.SAV" in out, True)
    # Review focus 3: the main menu a second time (after a defeat, RUN INTRODUCTION) - the same path
    TWICE = r"""
import sys, pygame, games, hud, menus
games.select("eob2"); hud.apply_colours()
screen = pygame.display.set_mode((960, 600)); clock = pygame.time.Clock()
for i in range(2):
    pygame.FLIPS[0] = 0
    print("MENU", i, menus.run_main_menu(screen, clock, sys.argv[1], hud.load_hud_graphics(sys.argv[1]), 3))
"""
    r = subprocess.run([sys.executable, "-c", TWICE, DATA2], cwd=OUT, capture_output=True, text=True, timeout=600,
                       env=dict(os.environ, PYTHONPATH=os.pathsep.join([str(Path(STUBS) / "fakepg"), SRC]),
                                EOB_SAVE_DIR=save_dir))
    expect("EOB2's main menu twice (review focus 3)",
           ([l for l in r.stdout.splitlines() if l.startswith("MENU")], "Traceback" in r.stderr),
           (["MENU 0 ('quit', None)", "MENU 1 ('quit', None)"], False))
    # A short play: a ready-made party steps forward on level 1, saves, loads - the same place
    PLAY = r"""
import sys, games
games.select("eob2")
import game as G, saveload
g = G.new_game_from(sys.argv[1])
before = (g.level_number, g.player.x, g.player.y, g.player.facing)
moved = g.move_forward()
here = (g.level_number, g.player.x, g.player.y, g.player.facing)
ok = saveload.save_slot(g, 0, "E12")
back = saveload.load_slot(sys.argv[1], 0)
print("PLAY", moved, here != before, ok, (back.level_number, back.player.x, back.player.y, back.player.facing) == here,
      len([c for c in back.party if c.present]))
"""
    r = subprocess.run([sys.executable, "-c", PLAY, DATA2], cwd=OUT, capture_output=True, text=True, timeout=600,
                       env=dict(os.environ, PYTHONPATH=SRC, EOB_SAVE_DIR=save_dir, SDL_VIDEODRIVER="dummy",
                                SDL_AUDIODRIVER="dummy"))
    expect("EOB2: step, save, load - the same place, the party there",
           ([l for l in r.stdout.splitlines() if l.startswith("PLAY")], r.stderr[-300:] if r.returncode else ""),
           (["PLAY True True True True 4"], ""))
    import shutil
    shutil.rmtree(save_dir, ignore_errors=True)
else:
    print("skip: EOB2_DATA not set")

# --- Final review: a paladin prays in EOB2; draw_box's own colours are the game's --------------
games.select("eob2")
hud.apply_colours()
buf = bytearray(320 * 200)
hud.draw_box(buf, 10, 10, 20, 10)
expect("EOB2: draw_box with its own colours draws Darkmoon's frame (light, dark, fill)",
       (buf[10 * 320 + 10], buf[15 * 320 + 29], buf[15 * 320 + 15]), (186, 181, 183))
if DATA2:
    import camp
    import game as G
    g = G.new_game_from(DATA2)
    for c in g.party:
        c.cls = 0                                          # fighters ...
    g.party[0].cls = 2                                     # ... and a paladin, old enough to pray (9+)
    g.party[0].levels[0] = 12
    mask = getattr(games.current().tables, "PRAY_CLASS_FLAGS", 0x04)
    try:
        view = next(camp.Camp(g).select_character(camp.S_SELECT_CLERIC, mask))
    except StopIteration as done:                          # (the only one able: chosen at once)
        view = done.value
    expect("EOB2: a paladin may pray for spells (selectCharacterDialogue: 0x14)",
           (mask, getattr(view, "message", None) == camp.S_NO_CLERIC), (0x14, False))
games.select("eob1")
hud.apply_colours()
buf = bytearray(320 * 200)
hud.draw_box(buf, 10, 10, 20, 10)
expect("EOB1: draw_box's frame as before", (buf[10 * 320 + 10], buf[15 * 320 + 29], buf[15 * 320 + 15]),
       (135, 130, 132))
expect("EOB1: clerics pray with 0x04", getattr(games.current().tables, "PRAY_CLASS_FLAGS", None), 0x04)

# --- After E12: the user's EOB2 bugs ------------------------------------------------------------
# A script dialogue (the guards on level 1) in the wide layout: its box at the bottom, not the
# camp menu's corner of the screen.
if DATA2:
    import subprocess as _sp
    WIDE = r"""
import sys, os
import games; games.select("eob2")
import game as G, renderer, scriptdialog as SD
from hires_pillow import PillowBackend
g = G.new_game_from(sys.argv[1], graphics=True)
g._script_dialogue("text", (29, "OK"), lambda v: None)
r = renderer.WideRenderer(g, backend=PillowBackend())
st = r._state_of(g)
print("TEXT", st.dialog, [(p.name, p.src) for p in r.W.pieces(st) if p.layer == "over"])
g.script_dialogue.width = 320                       # a picture across the top (drawSequenceBitmap dest 1)
st = r._state_of(g)
print("WIDE", st.dialog, [(p.name, p.src) for p in r.W.pieces(st) if p.layer == "over"])
g.camp = None
g._special_event(0, lambda v: None)                 # the lightning column: a picture over the view
st = r._state_of(g)
print("VIEW", st.dialog)
"""
    r = _sp.run([sys.executable, "-c", WIDE, DATA2], cwd=OUT, capture_output=True, text=True, timeout=600,
                env=dict(os.environ, PYTHONPATH=os.pathsep.join([str(Path(STUBS) / "fakepg"), SRC])))
    lines = {l.split()[0]: l for l in r.stdout.splitlines() if l.split() and l.split()[0] in ("TEXT", "WIDE", "VIEW")}
    expect("wide layout: a script's text shows the dialogue box (0, 121, 320, 79)",
           lines.get("TEXT", r.stderr[-300:]), "TEXT npc [('npc', (0, 121, 320, 79))]")
    expect("... a picture across the top shows it too, then the box",
           lines.get("WIDE", r.stderr[-300:]),
           "WIDE script_wide [('picture', (0, 0, 320, 121)), ('npc', (0, 121, 320, 79))]")
    expect("... the lightning column: a picture over the view", lines.get("VIEW", r.stderr[-300:]), "VIEW view")

# Item icons the two games share: EOB2 takes EOB1's redrawn ones (hires/eob1/items/icons) where
# its own folder has none; the rest of EOB1's pictures stay EOB1's.
import tempfile as _tf
import paths
import hires
with _tf.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root / "eob1" / "items" / "icons").mkdir(parents=True)
    (root / "eob1" / "items" / "icons" / "icon005.png").write_bytes(b"x")
    (root / "eob1" / "walls").mkdir(parents=True)
    (root / "eob1" / "walls" / "wall01.png").write_bytes(b"x")
    pack = hires.Pack(paths.hires_dirs(str(root), "eob2"))
    expect("EOB2's pack finds EOB1's icon under eob1/", pack.find("eob1/items/icons/icon005"),
           root / "eob1" / "items" / "icons" / "icon005.png")
    expect("... not as EOB2's own picture", (pack.find("items/icons/icon005"), pack.find("walls/wall01")),
           (None, None))
if DATA and DATA2:
    import assets
    games.select("eob1")
    one = [bytes(s.pixels) for s in assets.load_item_graphics(DATA).icons]
    games.select("eob2")
    two = assets.load_item_graphics(DATA2).icons
    same = tuple(i for i, s in enumerate(two) if i < len(one) and bytes(s.pixels) == one[i])
    expect("EOB2's shared icons: exactly those drawn as EOB1's", getattr(games.current().tables, "SHARED_ITEM_ICONS", None),
           same)
    expect("... icon 0 falls back on EOB1's, icon 17 (redrawn in EOB2) doesn't",
           (getattr(two[0], "alt_keys", ()), getattr(two[17], "alt_keys", ())), (("eob1/items/icons/icon000",), ()))
    games.select("eob1")

# The EOB I party import in the enhanced graphics: its windows as stone, the faces and the text
# noted, so the redrawn pictures and fonts are used (not the original screen enlarged).
if DATA2:
    import transfer
    import game as G
    games.select("eob2")
    hud2 = hud.load_hud_graphics(DATA2)
    g = G.new_game_from(DATA2)
    v = transfer.TransferView()
    v.mode, v.chars, v.selection, v.highlight = "choose", list(g.party), 1, 7
    ops = transfer.draw_frame(v, bytearray(64000), hud2, record=True) if hasattr(transfer, "draw_frame") else []
    keys = [op[1] for op in ops if op[0] == "image"]
    expect("import, choose four: windows and buttons as stone",
           (any(k[:1] == (hud.STONE_WINDOW,) for k in keys), any(k[:1] == (hud.STONE_BUTTON,) for k in keys)),
           (True, True))
    expect("... the faces by name (hi-res portraits)",
           sum(1 for k in keys if any("portrait" in x for x in k)) >= 4, True)
    expect("... the text as text (hi-res fonts)", any(op[0] == "text" for op in ops), True)
    v.mode, v.under, v.message = "message", "choose", "Some\rmessage"
    v.ok_rect = (130, 100, 40, 12)
    ops = transfer.draw_frame(v, bytearray(64000), hud2, record=True) if hasattr(transfer, "draw_frame") else []
    expect("... a message over it: a stone window too",
           sum(1 for op in ops if op[0] == "image" and op[1][:1] == (hud.STONE_WINDOW,)) >= 2, True)
    expect("original look: nothing noted", transfer.draw_frame(v, bytearray(64000), hud2, record=False)
           if hasattr(transfer, "draw_frame") else "missing", None)
    games.select("eob1")

# --- The user's EOB2 bugs (30 Nov) ------------------------------------------------------------------
if DATA2:
    _env_play = dict(os.environ, PYTHONPATH=os.pathsep.join([str(Path(STUBS) / "fakepg"), SRC]),
                     EOB_SAVE_DIR=tempfile.mkdtemp())
    # 1. The start: main's new game (and the EOB1 party import) begins where Darkmoon does - the
    #    forest, level 4, block 171 facing south (startupNew) - not level 1 (the barracks).
    START = r"""
import sys, game
real = game.Game.__init__
def init(self, level, player, *a, **k):
    real(self, level, player, *a, **k)
    print("START", self.level_number, player.x + player.y * 32, player.facing)
game.Game.__init__ = init
sys.argv = ["game.py"] + sys.argv[1:]
try:
    game.main()
except SystemExit:
    pass
"""
    r = subprocess.run([sys.executable, "-c", START, "--game", "eob2", "--data-dir", DATA2, "--no-launcher",
                        "--mute", "--skip-title", "--default-party"], cwd=OUT, env=_env_play,
                       capture_output=True, text=True, timeout=600)
    starts = [l for l in r.stdout.splitlines() if l.startswith("START")]
    expect("EOB2 new game starts in the forest (level 4, block 171, facing south)", starts[:1], ["START 4 171 2"])

    # 2. Rest Until Healed: Darkmoon's cure spells (3, 16, 20 - eob2healSpells) heal.
    import camp
    import game as G
    games.select("eob2")
    g = G.new_game_from(DATA2)
    from games import T
    healer = next(i for i, c in enumerate(g.party) if camp.is_cleric_type(c))
    c = g.party[healer]
    c.cleric_spells[0] = T.HEAL_SPELLS[0]                     # cure light wounds, learnt
    hurt = g.party[(healer + 1) % 4]
    hurt.hp = 1
    camp.Camp(g).rest_party  # (exists)
    gen = camp.Camp(g).rest_party(until_healed=True)
    try:
        v = next(gen)
        for _ in range(4000):
            v = gen.send(types.SimpleNamespace(kind="tick", dt=1000))
    except StopIteration:
        pass
    expect("Rest Until Healed: the cleric casts cure light wounds on the hurt",
           (any("casts healing" in m for m in g.messages[-50:]) if hasattr(g, "messages") else None, hurt.hp > 1),
           (True, True))
    games.select("eob1")

    # 3. A message (-8) said inside a dialogue (begin .. restore) goes into the dialogue's box, as
    #    printMessage into the box's text area - the guards' lines on level 1.
    import script as S
    games.select("eob2")
    g = G.new_game_from(DATA2, graphics=True)
    body = bytes(v & 0xFF for v in (-29, -43, -29, -42, -8, 0, 0, 15, 0, -29, -44, -15))
    data = (2 + len(body)).to_bytes(2, "little") + body + b"The right guard snarls.\0"
    import npc as _npc
    shown_in_box = []
    _display = _npc.Context.display
    _npc.Context.display = lambda self, text: (shown_in_box.append(text), _display(self, text))[1]
    try:
        runner = S.ScriptRunner(g, data, {9: (0xF8, 2)})
        g.runner = runner
        runner.run(9, 1)
        for _ in range(200):                      # (the box's parts as the game plays them)
            if g.camp is None:
                break
            g.update(50) if hasattr(g, "update") else None
            if hasattr(g.camp, "send"):
                g.camp.send(types.SimpleNamespace(kind="tick", dt=50))
    finally:
        _npc.Context.display = _display
    expect("a script message inside a dialogue shows in its box",
           any("guard snarls" in t for t in shown_in_box), True)
    games.select("eob1")

    # 4. Clicking a door's button in Darkmoon's temple (levels 5, 6: the first door): EOB1's
    #    sliding doors (its levels 4-6) aren't Darkmoon's - no EOB1 table (it crashed: DOOR_XE).
    games.select("eob2")
    from assets import load_level
    got = []
    for lv in (4, 5, 6):
        g = G.Game(load_level(DATA2, lv), G.Player(1, 1, 0), data_dir=DATA2, load_graphics=True)
        if g.gfx.door_switches:
            for w in range(1, 32):
                try:
                    got.append(type(g._door_button_rect(w)).__name__)
                except Exception as e:
                    got.append(f"{type(e).__name__}: {e}")
    expect("EOB2 levels 4-6: a door button's place for every door wall (no EOB1 table)",
           (bool(got), [x for x in got if x not in ("tuple", "NoneType")][:2]), (True, []))
    games.select("eob1")

print("ok" if not fails else f"{fails} failed")
sys.exit(1 if fails else 0)
