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

"""(our addition: the trilogy build) The games package: one GameDef per game,
the current game's tables in games.T, and the EOB1 numbers on its GameDef."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import ast
import dataclasses
import os
import sys
import types
from pathlib import Path
sys.path.insert(0, SRC)
import games
import games.eob1.tables as EOB1_TABLES

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


def test_game(**changes):
    """A stand-in game: EOB1's definition with other tables / numbers."""
    tables = types.ModuleType("test_tables")
    tables.DRAW_ORDER = (1,)
    tables.AMIGA = games.REGISTRY["eob1"].tables.AMIGA     # (E10b: the Amiga tables are per game)
    return dataclasses.replace(games.REGISTRY["eob1"], id="test", tables=tables, **changes)


# --- Task 1: the current game and its tables
PUBLIC = [n for n in vars(EOB1_TABLES) if n.isupper()]
expect("current is EOB1", games.current().id, "eob1")
expect("T has every table", all(getattr(games.T, n) is getattr(EOB1_TABLES, n) for n in PUBLIC), True)
expect("MONSTER_PROPERTIES reachable", games.T.MONSTER_PROPERTIES is EOB1_TABLES.MONSTER_PROPERTIES, True)

games.REGISTRY["test"] = test_game()
try:
    games.select("test")
    expect("switched", games.T.DRAW_ORDER, (1,))
    expect("old names gone", hasattr(games.T, "MONSTER_PROPERTIES"), False)
finally:
    games.select("eob1")
    del games.REGISTRY["test"]
expect("EOB1 back", games.T.MONSTER_PROPERTIES is EOB1_TABLES.MONSTER_PROPERTIES, True)
try:
    games.select("nonsense")
    expect("unknown game refused", "no error", "KeyError")
except KeyError:
    expect("unknown game refused", "KeyError", "KeyError")
expect("no eob1_tables module left", (Path(SRC) / "eob1_tables.py").exists(), False)

# Review focus 3: the packaged program must list every games module
spec = (Path(SRC) / "EOB.spec").read_text()
listed = set(ast.literal_eval(spec.split("MODULES = ", 1)[1].split("]", 1)[0] + "]"))
found = set()
for root, _dirs, names in os.walk(Path(SRC) / "games"):
    rel = Path(root).relative_to(SRC)
    if "__pycache__" in rel.parts:
        continue
    for n in names:
        if n.endswith(".py"):
            mod = ".".join(rel.parts + (() if n == "__init__.py" else (n[:-3],)))
            found.add(mod)
expect("EOB.spec lists every games module", sorted(found - listed), [])

# --- Task 2: EOB1's numbers on its GameDef
import amiga
import launcher
import settings
g1 = games.current()
expect("EOB1 levels", g1.num_levels, 12)
expect("final monster", g1.final_monster_type, 21)
expect("save size", g1.save_size, 33101)
expect("recognises EYE", g1.recognise(Path(DATA)), True)
expect("marker file", g1.marker_file, "EOBDATA1.PAK")
expect("launcher palette", g1.launcher_palette, "BRICK.PAL")
expect("playable", g1.playable, True)
expect("EOB1 level samples", "LEVELSAM12.CPS" in amiga.all_files() and "LEVELSAM13.CPS" not in amiga.all_files(), True)
games.REGISTRY["test"] = test_game(num_levels=16)
try:
    games.select("test")
    cfg = dict(settings.DEFAULTS, data_dir=DATA)
    ui = launcher.Launcher(cfg, (2560, 1440), [(2560, 1440)], amiga_ok=True)
    expect("launcher levels follow the game (and its own start)", len(ui.choices("start_level")), 17)
    expect("level sample names follow the game", "LEVELSAM16.CPS" in amiga.all_files(), True)
finally:
    games.select("eob1")
    del games.REGISTRY["test"]

# --- Task 3: settings per game, the EOB2 entry, --game
import subprocess
from _env import DATA2
expect("old settings: EOB1 data", settings.data_dir_for({"data_dir": "X", "data_dirs": {}}, "eob1"), "X")
expect("old settings: no EOB2 data", settings.data_dir_for({"data_dir": "X", "data_dirs": {}}, "eob2"), None)
expect("per game wins", settings.data_dir_for({"data_dir": "X", "data_dirs": {"eob1": "Y"}}, "eob1"), "Y")
expect("defaults know the game", (settings.DEFAULTS["game"], settings.DEFAULTS["data_dirs"]), ("eob1", {}))
real_file = settings.FILE
settings.FILE = Path(OUT) / "settings_games.json"
try:
    if settings.FILE.exists():
        settings.FILE.unlink()
    settings.remember_data_dir("eob1", "Z")
    stored = settings.load()
    expect("remembered for EOB1 (and the old key)", (stored["data_dirs"].get("eob1"), stored["data_dir"]), ("Z", "Z"))
    settings.remember_data_dir("eob2", "W")
    stored = settings.load()
    expect("remembered for EOB2 only", (stored["data_dirs"], stored["data_dir"]), ({"eob1": "Z", "eob2": "W"}, "Z"))
finally:
    settings.FILE = real_file
g2 = games.REGISTRY["eob2"]
expect("EOB2 entry", (g2.num_levels, g2.save_size, g2.marker_file, g2.launcher_palette, g2.playable, g2.short),
       (16, 46891, "LEVEL1.INF", "DUNG.PAL", True, "EOB 2"))
expect("EOB1 data isn't EOB2's", g2.recognise(Path(DATA)), False)
if DATA2:
    expect("EOB2 recognised", g2.recognise(Path(DATA2)), True)
    expect("EOB2 data isn't EOB1's", games.REGISTRY["eob1"].recognise(Path(DATA2)), False)
else:
    print("skip: EOB2_DATA not set")
# Final review: a --data-dir given for EOB2 must not become EOB1's folder
import game as GAME_MODULE
lc = GAME_MODULE.launcher_cfg(dict(settings.DEFAULTS, data_dir="E1", data_dirs={"eob1": "E1"}), "eob2", "E2")
expect("--data-dir is the chosen game's", (settings.data_dir_for(lc, "eob2"), settings.data_dir_for(lc, "eob1")), ("E2", "E1"))
lc = GAME_MODULE.launcher_cfg(dict(settings.DEFAULTS, data_dir=None, data_dirs={}), "eob2", "E2")
expect("... even with no EOB1 folder yet", (settings.data_dir_for(lc, "eob2"), settings.data_dir_for(lc, "eob1")), ("E2", None))
lc = GAME_MODULE.launcher_cfg(dict(settings.DEFAULTS, data_dir="E1", data_dirs={}), "eob1", "NEW")
expect("... and EOB1's for EOB1", (settings.data_dir_for(lc, "eob1"), lc["data_dir"]), ("NEW", "NEW"))
# (E12) --game eob2 starts it (the fake pygame closes the window after 40 frames)
if DATA2:
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(Path(STUBS) / "fakepg"), SRC]))
    r = subprocess.run([sys.executable, str(Path(SRC) / "game.py"), "--game", "eob2", "--data-dir", DATA2,
                        "--no-launcher", "--mute", "--skip-title", "--default-party"],
                       cwd=OUT, env=env, capture_output=True, text=True, timeout=600)
    expect("--game eob2: exit status 0", r.returncode, 0)
    expect("--game eob2: no 'not playable'", "isn't playable yet" in r.stdout, False)
    expect("--game eob2: no traceback", "Traceback" in r.stderr, False)

# --- Step E1 Task 1: per-game wall flags, start, parse_level
import assets
OLD_PRESET = [0x07, 0x00, 0x40, 0xA8, 0x88, 0x88, 0x88, 0x9F, 0xA8, 0x88, 0x88, 0x88, 0x9F,
              0xAA, 0x8A, 0x8A, 0x8A, 0x9F, 0xAA, 0x8A, 0x8A, 0x8A, 0x9F, 0x03, 0x03]
def blank_level():
    return assets.Level(32, 32, [[(0, 0, 0, 0)] * 32 for _ in range(32)])
expect("EOB1 wall preset unchanged", blank_level().wall_flags[:25], OLD_PRESET)
expect("... 256 entries", len(blank_level().wall_flags), 256)
try:
    games.select("eob2")
    lv = blank_level()
    expect("EOB2 wall preset (kEoB2WllFlagPresetDOS)", (lv.wall_flags[13], lv.wall_flags[18], lv.wall_flags[22]),
           (0xA8, 0xA8, 0x9F))
finally:
    games.select("eob1")
expect("back to EOB1's preset (review focus 3)", blank_level().wall_flags[13], 0xAA)
expect("EOB1 start", games.REGISTRY["eob1"].start, (1, 0, 10, 15, assets.NORTH))
expect("EOB2 start (startupNew: level 4, block 171, facing 2)", games.REGISTRY["eob2"].start,
       (4, 0, 11, 5, assets.SOUTH))
raw1, _ = __import__("formats").decode_cps(assets.read_game_file(DATA, "LEVEL1.INF"))
infos = games.REGISTRY["eob1"].parse_level(raw1)
expect("EOB1 parse_level: one sub-level, as parse_level_info", infos == [assets.parse_level_info(raw1)], True)
expect("test_game still builds", test_game().id, "test")

# --- Step E2: EOB2 has every view table the view code reads, apart from EOB1's own doors
import re
import games.eob2.tables as EOB2_TABLES
read = set()
for f in ("scene.py", "monsters.py"):
    read |= set(re.findall(r"\bT\.([A-Z][A-Z0-9_]+)", (Path(SRC) / f).read_text()))
EOB1_DOORS = {"DOOR_SHAPE_DEFS", "DOOR_SWITCH_SHAPE_DEFS", "DOOR_SWITCH_COORDS", "DOOR_Y3", "DOOR_Y4",
              "DOOR_Y5", "DOOR_Y6", "DOOR_Y7", "DOOR_COORDS_EXT", "DOOR_FRAME_INDEX1", "DOOR_FRAME_INDEX2",
              "DOOR_SCALE_MULT4", "DOOR_SCALE_MULT5", "DOOR_SCALE_MULT6", "DOOR_XE", "MONSTER_PROPERTIES"}
view_names = {n for n in read if not n.startswith(("MONSTER_STEP", "MONSTER_SUB", "MONSTER_FREE", "MONSTER_CAN",
                                                    "MONSTER_ATTACK", "MONSTER_PROX", "FIND_BLOCK", "MONSTER_DIR",
                                                    "TURN_UNDEAD", "DROP_POS"))}
expect("EOB2 has the view tables", sorted(view_names - EOB1_DOORS - set(vars(EOB2_TABLES))), [])

# --- Step E3: the rules
expect("EOB1 rules", (games.REGISTRY["eob1"].rules.script_v2, games.REGISTRY["eob1"].rules.script_timer_event),
       (False, 0x20))
expect("EOB2 rules", (games.REGISTRY["eob2"].rules.script_v2, games.REGISTRY["eob2"].rules.script_timer_event),
       (True, 0x80))
expect("test_game still builds (rules)", test_game().rules.script_v2, False)

# --- Step E4: the monster and combat rules, and killMonsterExtra
expect("E4 rules", [(games.REGISTRY[g].rules.monsters_v2, games.REGISTRY[g].rules.combat_v2) for g in ("eob1", "eob2")],
       [(False, False), (True, True)])
_fake = types.SimpleNamespace(finale_due=False)
_x = types.SimpleNamespace(type=21)
expect("EOB1 killMonsterExtra: Xanathar, removed and the ending due",
       (games.REGISTRY["eob1"].kill_monster_extra(_fake, _x), _fake.finale_due), (True, True))
_fake.finale_due = False
expect("... another type: removed, no ending",
       (games.REGISTRY["eob1"].kill_monster_extra(_fake, types.SimpleNamespace(type=3)), _fake.finale_due), (True, False))

# --- Step E5: EOB1's spell tables, moved to games/eob1/tables.py, are unchanged
import hashlib as _hashlib
import spells as _spells
import magic as _magic
expect("EOB1 spell tables unchanged (SHA-1 taken before the move)",
       _hashlib.sha1(repr((_spells.SPELLS, _spells.MAGE_LIST, _spells.CLERIC_LIST, _spells.SPELL_SOUNDS,
                           _magic.MAGIC_OBJECTS)).encode()).hexdigest(), "712cef574d55bdf999ac048f11e72391163035ec")
# --- Step E6: EOB1's NPC tables, moved to games/eob1/tables.py, are unchanged
import npc as _npc
expect("EOB1 NPC tables unchanged (SHA-1 taken before the move)",
       _hashlib.sha1(repr((_npc.NPC_NAMES, tuple(p[:15] + (p[15][0], p[16][0]) + p[17:] for p in _npc.NPC_PRESETS),
                           _npc.NPC_SHP_DATA)).encode()).hexdigest(), "ad4f13af4a65d38c0ae7291aba30fdacdc4b0d3a")
expect("EOB1 NPC levels and experience are 3-tuples", {(len(p[15]), len(p[16])) for p in _npc.NPC_PRESETS}, {(3, 3)})
expect("E6 rule", [games.REGISTRY[g].rules.npcs_v2 for g in ("eob1", "eob2")], [False, True])
# --- Step E7: EOB1's starting levels and kit, moved to games/eob1, are unchanged
import party as _party
expect("EOB1 start tables unchanged (SHA-1 taken before the move)",
       _hashlib.sha1(repr((_party.START_LEVELS, games.REGISTRY["eob1"].tables.START_ITEMS,
                           games.REGISTRY["eob1"].tables.START_ITEMS_INDEX)).encode()).hexdigest(),
       "06ba9f39ed9c1e760be7ecbf5fe987c38810f76b")
expect("E7: start_items for both games", [games.REGISTRY[g].start_items is not None for g in ("eob1", "eob2")],
       [True, True])
expect("E5 rule", [games.REGISTRY[g].rules.spells_v2 for g in ("eob1", "eob2")], [False, True])

# --- Step E3: the build lists every game module (EOB.spec MODULES)
import glob as _glob
import os as _os
_spec = (Path(SRC) / "EOB.spec").read_text()
_listed = set(re.findall(r'"([a-z_0-9.]+)"', _spec[_spec.index("MODULES"):_spec.index("]", _spec.index("MODULES"))]))
_tops = {_os.path.basename(f)[:-3] for f in _glob.glob(str(Path(SRC) / "*.py"))}
NOT_GAME = {"eob", "export_assets", "export_eob3", "export_dialogue", "export_dialogue_eob3", "import_dialogue_eob3",
            "hires_pillow", "viewer"}   # the entry point; tools
expect("EOB.spec lists every game module", sorted(_tops - NOT_GAME - _listed), [])

print("FAILS:", fails)
sys.exit(1 if fails else 0)
