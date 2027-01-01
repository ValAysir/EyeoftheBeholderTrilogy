"""The launcher's run loop: the window, the scaling and the mouse; the first-run page."""
from _env import SRC, DATA, OUT, DATA2, DATA3
import sys, os; sys.path.insert(0, SRC)
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame
pygame.init()
import games, launcher, settings
import launcher_layout as LL
from _pgquit import quit_after

fails = 0
def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")

settings.FILE = settings.FILE.parent / "settings_launcher_run.json"
settings.FILE.unlink(missing_ok=True)
expect("1280x800 window: 1:1", launcher.view_transform((1280, 800)), (1.0, 0, 0))
expect("1920x1200: 1.5x", launcher.view_transform((1920, 1200)), (1.5, 0, 0))
sc, ox, oy = launcher.view_transform((1920, 1080))
expect("1920x1080: letterboxed at the sides", (round(sc, 3), ox > 0, oy), (1.35, True, 0))
sc, ox, oy = launcher.view_transform((1000, 900))
expect("a tall window: bars above and below", (ox, oy > 0), (0, True))

# a click in the window lands on the same item at any size
games.select("eob1")
cfg = {"game": "eob1", "data_dirs": {"eob1": DATA}, "data_dir": DATA, "start": "intro", "sound": "adlib",
       "start_level": "start"}
ui = launcher.Launcher(cfg, (1920, 1080), [], amiga_ok=False)
play = next(i for i in ui.items() if i.kind == "play")
for win in ((1280, 800), (1920, 1080), (900, 700)):
    view = launcher.view_transform(win)
    cx, cy = play.rect[0] + play.rect[2] // 2, play.rect[1] + play.rect[3] // 2
    wx, wy = int(view[1] + cx * view[0]), int(view[2] + cy * view[0])
    e = pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(wx, wy), button=1)
    ev = launcher._pygame_event(pygame, e, view)
    i = LL.hit(ui.items(), ev.x, ev.y)
    expect(f"a click at {win} hits Play", i is not None and ui.items()[i].kind == "play", True)
e = pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=-1)
expect("the wheel becomes a wheel event", launcher._pygame_event(pygame, e, (1.0, 0, 0)).key, "down")

# run(): closes with the window; plays on Enter; saves the settings
undo = quit_after(pygame, 3)
res = launcher.run(dict(settings.DEFAULTS, game="eob1", data_dir=DATA, data_dirs={"eob1": DATA}))
undo()
expect("closed by the window", res, None)
undo = quit_after(pygame, 50, [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, unicode="\r", mod=0)])
res = launcher.run(dict(settings.DEFAULTS, game="eob1", data_dir=DATA, data_dirs={"eob1": DATA}))
undo()
expect("Enter on a game plays: the settings come back", (res or {}).get("game"), "eob1")
expect("... and are saved", settings.FILE.exists(), True)

# EOB3 alone: opens with no other game's files (no borrowed fonts)
if DATA3:
    real_find = launcher.find_data_dir
    launcher.find_data_dir = lambda hint=None, game_id=None: DATA3 if game_id == "eob3" else None
    try:
        undo = quit_after(pygame, 3)
        res = launcher.run(dict(settings.DEFAULTS, game="eob3", data_dirs={"eob3": DATA3}))
        undo()
        expect("EOB3 only: the launcher opens (and the window closes it)", (res, games.current().id), (None, "eob3"))
    finally:
        launcher.find_data_dir = real_find

# first run: no folder anywhere -> the page that asks
if DATA2 and DATA3:                 # Browse for each game (EOB3 has no Amiga sound: it stopped here), kept without Play
    import json
    real_browse, real_find = launcher.browse_folder, launcher.find_data_dir
    for gid, folder in (("eob2", DATA2), ("eob3", DATA3)):
        settings.FILE.unlink(missing_ok=True)
        launcher.browse_folder = lambda initial=None, folder=folder: folder
        launcher.find_data_dir = lambda hint=None, game_id=None: hint or "nowhere"
        real_send, sent = launcher.Launcher.send, []
        launcher.Launcher.send = lambda self, ev: real_send(self, ev) if sent else sent.append(1) or "browse"
        try:
            undo = quit_after(pygame, 20, [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LEFT, unicode="", mod=0)])
            res = launcher.run(dict(settings.DEFAULTS, game=gid, data_dirs={}))
            undo()
        finally:
            launcher.browse_folder, launcher.find_data_dir, launcher.Launcher.send = real_browse, real_find, real_send
        kept = json.loads(settings.FILE.read_text()) if settings.FILE.exists() else {}
        expect(f"{gid}: its folder chosen, the window closed: remembered", (res, kept.get("data_dirs")), (None, {gid: folder}))
    launcher.find_data_dir = lambda hint=None, game_id=None: hint or {"eob2": DATA2, "eob3": DATA3}.get(game_id)
    try:
        ui = launcher.Launcher({"game": "eob1", "data_dirs": {"eob1": DATA}, "data_dir": DATA, "sound": "adlib"}, status=launcher.game_status)
        ui.choose_game("eob2"); ui.choose_game("eob3")
        expect("another game chosen: its folder found too", ui.cfg["data_dirs"], {"eob1": DATA, "eob2": DATA2, "eob3": DATA3})
    finally:
        launcher.find_data_dir = real_find
    games.select("eob1")

import launcher_ui
real_find = launcher.find_data_dir
launcher.find_data_dir = lambda hint=None, game_id=None: None
try:
    undo = quit_after(pygame, 3)
    res = launcher.run(dict(settings.DEFAULTS, game="eob1", data_dirs={}))
    undo()
    expect("no files anywhere: asks, and the window closes it", res, None)
    games.select("eob1")
    view_ui = launcher_ui.LauncherUI()
    surf = pygame.Surface(LL.LOGICAL)
    items = view_ui.draw_first_run(surf, "C:\\nowhere", "That isn't EOB 1's folder.")
    expect("the ask page has Browse and Quit", [i.key for i in items], ["browse", "quit"])
finally:
    launcher.find_data_dir = real_find
games.select("eob1")
settings.FILE.unlink(missing_ok=True)
print(f"{fails} failed")
sys.exit(1 if fails else 0)
