"""The launcher's option registry: every option declared once."""
from _env import SRC, DATA, OUT, DATA2
import sys; sys.path.insert(0, SRC)
import os
from pathlib import Path
import games, launcher, launcher_options as lo

fails = 0
def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")

games.select("eob1")
cfg = {"game": "eob1", "data_dirs": {"eob1": DATA}, "data_dir": DATA}
ui = launcher.Launcher(cfg, (2560, 1440), [(1920, 1080)], amiga_ok=False, latest=None, original_ok=False)
expect("front page options", [o.key for o in lo.options_for(ui, "front")], ["start", "sound", "music", "portraits", "movies"])
expect("display page options", [o.key for o in lo.options_for(ui, "display")],
       ["fullscreen", "size", "scaling", "layout", "aspect", "map_panel", "graphics", "smooth_moves"])
expect("advanced page options", [o.key for o in lo.options_for(ui, "advanced")],
       ["god", "start_level", "show_launcher"])
expect("pages", [p[0] for p in lo.PAGES], ["front", "display", "advanced"])
expect("sound without Amiga", ui.choices("sound"), [("adlib", "AdLib"), ("off", "Off")])
st = lo.option("start")
expect("Continue unavailable with no save", bool(st.unavailable(ui, "last")), True)
expect("Original save unavailable", bool(st.unavailable(ui, "original")), True)
expect("Intro always available", st.unavailable(ui, "intro"), "")
expect("start choices skip unavailable ones", [v for v, _ in ui.choices("start") if v != "scenes"],
       ["intro", "title", "menu", "quick"])   # (Sega CD scenes: when the disc is here)
expect("... but all_choices lists them", len(ui.all_choices("start")), 7)
ui.latest = (3, "Level 5 dwarves"); ui.original_ok = True
expect("Continue available with a save", st.unavailable(ui, "last"), "")
expect("Continue label has the save name", dict(ui.all_choices("start"))["last"], "Continue: Level 5 dwarves")
mu = lo.option("music")
real = ui.cfg["data_dirs"]["eob1"]
ui.cfg["data_dirs"]["eob1"] = OUT + "/nodisc"
expect("Sega CD greyed with a reason when no disc", bool(mu.unavailable(ui, "segacd")), True)
expect("... and not a selectable choice", [v for v, _ in ui.choices("music")], ["enhanced"])
expect("... but listed", [v for v, _ in ui.all_choices("music")], ["enhanced", "segacd"])
ui.cfg["data_dirs"]["eob1"] = real
games.select("eob2"); ui.cfg["game"] = "eob2"
expect("EOB2: Music only Enhanced", [v for v, _ in ui.all_choices("music")], ["enhanced"])
expect("EOB2: start levels listed (start + levels)", len(ui.choices("start_level")), 1 + games.current().num_levels)
games.select("eob1"); ui.cfg["game"] = "eob1"
# Portraits: Original / Sega CD / Enhanced; the disc is looked for in EOB1's folder, whichever game is chosen
po = lo.option("portraits")
expect("Portraits: Original, Sega CD, Enhanced", [v for v, _ in ui.all_choices("portraits")], ["original", "segacd", "enhanced"])
real = ui.cfg["data_dirs"]["eob1"]
ui.cfg["data_dirs"]["eob1"] = OUT + "/nodisc"
expect("Portraits: Sega CD greyed with a reason without the disc", (bool(po.unavailable(ui, "segacd")), po.unavailable(ui, "enhanced")), (True, ""))
expect("... only the others can be picked", [v for v, _ in ui.choices("portraits")], ["original", "enhanced"])
expect("... and the hint says where the disc goes", "segacd" in po.hint(ui), True)
ui.cfg["data_dirs"]["eob1"] = real
expect("Portraits: with the disc in EOB1's folder, available", po.unavailable(ui, "segacd"), "" if __import__("segacd").find_disc(real) else po.unavailable(ui, "segacd"))
if DATA2:
    games.select("eob2"); ui.cfg["game"] = "eob2"
    expect("Portraits: offered for EOB2 too, the disc from EOB1's folder", ("portraits" in [o.key for o in lo.options_for(ui, "front")], po.unavailable(ui, "segacd") == ""),
           (True, bool(__import__("segacd").find_disc(real))))
    games.select("eob1"); ui.cfg["game"] = "eob1"
import settings
expect("settings: Portraits default to Enhanced", settings.DEFAULTS.get("portraits"), "enhanced")
# one entry is all it takes to add an option
extra = lo.Option("demo", "Demo", "front", lambda u: [(1, "One"), (2, "Two")])
saved = lo.OPTIONS
lo.OPTIONS = saved + (extra,)
expect("a new Option appears on its page", [o.key for o in lo.options_for(ui, "front")][-1], "demo")
lo.OPTIONS = saved
print(f"{fails} failed")
sys.exit(1 if fails else 0)
