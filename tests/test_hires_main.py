"""Enhanced graphics through the whole program: the command line and the
launcher's View choice reach play(), which then draws with the
EnhancedRenderer at 6x (with the stand-in pygame, headless)."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys, os
sys.path.insert(0, (STUBS + '/fakepg')); sys.path.insert(0, SRC)
import pygame, settings, game, renderer, launcher
renderer.Renderer._draw_minimap = lambda *a, **k: None
settings.FILE = settings.FILE.parent / "settings_test.json"
D = DATA
fails = 0

used = []
orig_make = renderer.make_renderer
def spy(game_):
    r = orig_make(game_)
    if isinstance(r, renderer.EnhancedRenderer):
        used.append((type(r).__name__, r.SCALE, r.compositor.smooth, r.size))
    return r
renderer.make_renderer = spy


def run(argv, cfg=None, quit_after=12):
    if settings.FILE.exists():
        settings.FILE.unlink()
    if cfg:
        settings.save(**cfg)
    pygame.LOG.clear(); pygame.FLIPS[0] = 0; pygame.QUIT_AFTER[0] = quit_after; pygame._win = None
    pygame.QUEUE.clear()
    sys.argv = ["game.py"] + argv
    used.clear()
    game.main()
    import importlib
    importlib.reload(pygame)
    return list(used)


got = run(["--data-dir", D, "--skip-title", "--enhanced", "--mute", "--hires-dir", os.path.join(OUT, "hires_pack")])
print("--enhanced (the wide layout by default) ->", got)
fails += got[:1] != [("WideRenderer", 6, False, (1920, 1200))]
got = run(["--data-dir", D, "--skip-title", "--enhanced", "--mute", "--layout", "wide_16_9"])
print("--layout wide_16_9 ->", got)
fails += got[:1] != [("WideRenderer", 6, False, (1920, 1080))]
renderer.WideRenderer.ASPECT = "16:10"
got = run(["--data-dir", D, "--skip-title", "--enhanced", "--mute", "--layout", "original",
           "--hires-dir", os.path.join(OUT, "hires_pack")])
print("--layout original ->", got)
fails += got[:1] != [("EnhancedRenderer", 6, False, (1920 + (renderer.PANEL_W + 24) * 2, 1200))]
got = run(["--data-dir", D, "--skip-title", "--enhanced-smooth", "--mute", "--no-map", "--hires-scale", "4",
           "--layout", "original"])
print("--enhanced-smooth --hires-scale 4 ->", got)
fails += got[:1] != [("EnhancedRenderer", 4, True, (1280, 800))]
renderer.EnhancedRenderer.SCALE = 6
got = run([], cfg=dict(data_dir=D, show_launcher=False, start="quick", sound="off", graphics="enhanced"))
print("settings graphics=enhanced ->", got)
fails += len(got) != 1
got = run(["--data-dir", D, "--skip-title", "--mute", "--original-graphics"])
print("--original-graphics ->", got)
fails += got != []

# The launcher's View row: Original -> Enhanced -> Enh. smooth -> Enhanced UI -> Wireframe -> Original
ui = launcher.Launcher(dict(settings.DEFAULTS), (2560, 1440))
seen = []
for _ in range(5):
    ui.step("graphics", +1)
    seen.append((ui.value_label("graphics"), ui.cfg["graphics"], ui.cfg["wireframe"]))
print("launcher View:", seen)
fails += seen != [("Enhanced", "enhanced", False), ("Enh. smooth", "enhanced_smooth", False),
                  ("Enhanced UI", "enhanced_ui", False), ("Wireframe", "wireframe", True), ("Original", "original", False)]
old = launcher.Launcher(dict(settings.DEFAULTS, wireframe=True), (2560, 1440))   # settings from before
print("old wireframe setting shows as:", old.value_label("graphics"))
fails += old.value_label("graphics") != "Wireframe"
if settings.FILE.exists():
    settings.FILE.unlink()
sys.exit(1 if fails else 0)
