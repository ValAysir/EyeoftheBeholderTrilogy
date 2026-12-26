from _env import SRC, DATA, OUT, DATA2  # (paths: see _env.py)
import sys; sys.path.insert(0, SRC)
import launcher, settings, games
import launcher_layout as LL
from camp import Event
D = DATA

fails = 0
def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")

games.select("eob1")
cfg = dict(settings.DEFAULTS, data_dir=D)
ui = launcher.Launcher(cfg, (2560, 1440), [(2560, 1440), (1920, 1080), (1280, 720)], amiga_ok=True,
                       latest=(2, "Level 5 dwarves"), original_ok=True)

def at(kind, key):
    return next(it for it in ui.items() if it.kind == kind and it.key == key)
def click(kind, key, button="click", cx=None):
    x, y, w, h = at(kind, key).rect
    px, py = x + (cx if cx is not None else 20), y + 10
    ui.send(Event("move", px, py))
    return ui.send(Event(button, px, py))
def pick(key, n):
    """Open an option's list and choose its nth entry with the mouse."""
    click("option", key)
    ch = [it for it in ui.items() if it.kind == "choice"]
    x, y, w, h = ch[n].rect
    ui.send(Event("click", x + 20, y + 10))

pick("start", 3); expect("Continue picked from the Start list", ui.cfg["start"], "last")
click("option", "sound"); expect("Sound opens a list (3 choices)", ui.dropdown is not None, True)
ui.send(Event("key", key="esc"))
pick("sound", 1); expect("AdLib picked", ui.cfg["sound"], "adlib")
ui.page = "display"
click("option", "fullscreen"); expect("Screen toggles", ui.cfg["fullscreen"], True)
expect("... and Size offers the desktop modes", [v for v, _ in ui.choices("size")][:2], [None, [2560, 1440]])
pick("size", 1); expect("fullscreen size chosen", ui.cfg["fullscreen_size"], [2560, 1440])
click("option", "scaling"); click("option", "aspect"); click("option", "map_panel")
expect("Map panel opened a list (3 choices)", ui.dropdown is not None, True)
ui.send(Event("key", key="esc"))
ui.page = "advanced"
click("option", "start_level", "rclick"); expect("right-click steps back: the last level", ui.cfg["start_level"], 12)
ui.page = "front"; ui.dropdown = None

expect("Files item browses", click("files", "files"), "browse")
ui.editing = "C:\\nowhere"; ui.send(Event("key", key="enter")); expect("bad folder says so", ui.message, "That isn't EOB 1's folder.")
ui.editing = D[:-3]; [ui.send(Event("key", key=c)) for c in "EYE"]; ui.send(Event("key", key="enter"))
expect("good folder taken", (ui.cfg["data_dir"], ui.message), (D, ""))
expect("Play", click("play", "play"), "play")
expect("found dir", launcher.find_data_dir(D), D)

# a game controller: A picks, B goes back, Start plays, Back quits, the D-pad moves
import gamepad
pad = gamepad.Pad()
got = []
for b in ("dpad_down", "a", "b", "start", "back"):
    pad.button(b)
    got += launcher.pad_keys(pad.tick(16))
    pad.button_up(b)
    got += launcher.pad_keys(pad.tick(16))
expect("pad keys", got, ["down", " ", "back", "play", "esc"])

# --- (trilogy build) the game choice, each game's folder
games.select("eob1")
ui = launcher.Launcher(dict(settings.DEFAULTS, data_dir=D), (2560, 1440), [(2560, 1440)], amiga_ok=True,
                       latest=None, original_ok=True)
expect("game choices", [v for v, _ in ui.choices("game")], ["eob1", "eob2", "eob3"])
cards = [it for it in ui.items() if it.kind == "card"]
expect("three cards, left to right", [c.key for c in cards], ["eob1", "eob2", "eob3"])
expect("cards sit above the right column's options", max(c.rect[1] + c.rect[3] for c in cards) <= 300, True)
expect("the options column stays on screen", max(it.rect[1] + it.rect[3] for it in ui.items()) <= 800, True)
if DATA2:
    expect("EOB1 refuses EOB2's folder (review focus 4)", ui.set_data_dir(DATA2), False)
    expect("... EOB1's folder unchanged", settings.data_dir_for(ui.cfg, "eob1"), D)
    expect("... says so", ui.message, "That isn't EOB 1's folder.")
    click("card", "eob2")
    expect("EOB2 chosen", (ui.cfg["game"], games.current().id), ("eob2", "eob2"))
    expect("EOB2 has 16 levels (and its own start)", len(ui.choices("start_level")), 17)
    expect("EOB2's folder accepted", ui.set_data_dir(DATA2), True)
    expect("... shown as EOB2's", ui.data_dir(), DATA2)
    expect("... EOB1's kept", settings.data_dir_for(ui.cfg, "eob1"), D)
    expect("play EOB2 (E12)", ui.send(Event("key", key="enter")), "play")
    click("card", "eob3")
    expect("then EOB3", ui.cfg["game"], "eob3")
    click("card", "eob1")
    expect("back to EOB1", (ui.cfg["game"], ui.data_dir()), ("eob1", D))
    expect("play EOB1", ui.send(Event("key", key="enter")), "play")
    expect("found EOB2's folder by its marker", launcher.find_data_dir(DATA2, "eob2"), DATA2)
else:
    print("skip: EOB2_DATA not set")
games.select("eob1")
print("FAILS:", fails)
sys.exit(1 if fails else 0)
