from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys, os
sys.path.insert(0, (STUBS + '/fakepg')); sys.path.insert(0, SRC)
import pygame, settings, game, display, renderer
renderer.Renderer._draw_minimap = lambda *a, **k: None
settings.FILE = settings.FILE.parent / "settings_test.json"
D = DATA
def run(argv, cfg=None, quit_after=40):
    if settings.FILE.exists(): settings.FILE.unlink()
    if cfg: settings.save(**cfg)
    pygame.LOG.clear(); pygame.FLIPS[0] = 0; pygame.QUIT_AFTER[0] = quit_after; pygame._win = None; pygame.QUEUE.clear()
    sys.argv = ["game.py"] + argv
    import renderer
    try:
        game.main()
    finally:
        # (main installs a Display over pygame; take it off for the next run)
        for name in ("set_mode",): pass
    sm = [l for l in pygame.LOG if l[0] == "set_mode"]
    print(argv, "->", "scale", renderer.ClassicRenderer.SCALE, "map", renderer.ClassicRenderer.SHOW_MAP,
          "windows", sm[:3], "flips", pygame.FLIPS[0])
def fresh():
    # undo a previous Display.install (main doesn't uninstall)
    import importlib
    importlib.reload(pygame)
run(["--data-dir", D, "--no-launcher", "--menu"]); fresh()
run(["--data-dir", D, "--no-launcher", "--fullscreen", "--no-map", "--sharp"]); fresh()
run(["--data-dir", D, "--no-launcher", "--size", "1920x1080", "--aspect", "--last"]); fresh()
run(["--data-dir", D, "--skip-title", "--window"]); fresh()
run([], cfg=dict(data_dir=D, show_launcher=False, start="quick", fullscreen=True, fullscreen_size=[1920, 1080],
                 scaling="smooth", map_panel=False, sound="off")); fresh()
settings.FILE.unlink()
print("ok")
# through the launcher: pick "Straight in" and Full screen, then PLAY
fresh()
import launcher
ui = launcher.Launcher(dict(settings.DEFAULTS), (2560, 1440))
shadow = launcher.Launcher(dict(settings.DEFAULTS), (2560, 1440))     # (mirrors the real one, to find where to click)
import camp
clicks = []
def click(kind, key):
    it = next(i for i in shadow.items() if i.kind == kind and i.key == key)
    pos = (it.rect[0] + 10, it.rect[1] + 10)             # (the launcher's screen is the window, 1:1 at 1280x800)
    clicks.append(pygame.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=1))
    shadow.send(camp.Event("click", *pos))
click("option", "start"); click("choice", "5")           # Start: Straight in
click("page", "display"); click("option", "fullscreen"); click("option", "map_panel"); click("choice", "2")
click("back", "back"); click("play", "play")
settings.save(data_dir=D, show_launcher=True)
pygame.LOG.clear(); pygame.FLIPS[0] = 0; pygame.QUIT_AFTER[0] = 30; pygame._win = None
pygame.QUEUE[:] = clicks
sys.argv = ["game.py"]
game.main()
print("launcher ->", [l for l in pygame.LOG if l[0] == "set_mode"][:3], "saved:",
      {k: settings.load()[k] for k in ("start", "fullscreen", "map_panel")})
settings.FILE.unlink()
