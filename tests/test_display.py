from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys; sys.path.insert(0, (STUBS + '/fakepg')); sys.path.insert(0, SRC)
import pygame, display, settings
settings.FILE = settings.FILE.parent / "settings_test.json"
from renderer import PANEL_W
print("PANEL_W", PANEL_W)
for fs, size, scaling, aspect, mp in ((False, None, "sharp", False, True), (True, None, "sharp", False, False),
                                      (True, None, "smooth", True, False), (False, (1920, 1080), "sharp", True, True),
                                      (True, (1280, 720), "smooth", False, True)):
    pygame.LOG.clear(); pygame._win = None
    d = display.Display(fullscreen=fs, window_size=None if fs else size, fullscreen_size=size if fs else None,
                        scaling=scaling, aspect=aspect)
    d.install()
    S = d.scale_for(PANEL_W + 24 if mp else 0)
    canvas = pygame.display.set_mode((320 * S + (PANEL_W + 24 if mp else 0), 200 * S))
    pygame.display.flip()
    win = pygame.display.get_surface()
    # a click at the window's centre, and at the game's top-left corner
    x, y, w, h = d.rect
    pygame.QUEUE.extend([pygame.Event(pygame.MOUSEBUTTONDOWN, pos=(x + w // 2, y + h // 2), button=1),
                         pygame.Event(pygame.MOUSEMOTION, pos=(x, y), rel=(0, 0), buttons=(0, 0, 0))])
    evs = pygame.event.get()
    print(f"fs={fs} size={size} {scaling} aspect={aspect} map={mp}: scale {S}, canvas {canvas.get_size()}, "
          f"window {win.get_size()}, placed {d.rect}, click -> {[e.pos for e in evs]}, blit {win.blits[-1]}")
    d.uninstall()
# F11 toggles
pygame.LOG.clear(); pygame._win = None
d = display.Display(); d.install(); pygame.display.set_mode((960, 600))
pygame.QUEUE.append(pygame.Event(pygame.KEYDOWN, key=pygame.K_F11, mod=0, unicode=""))
print("after F11:", pygame.event.get(), d.fullscreen, pygame.LOG[-1], settings.load()["fullscreen"])
pygame.QUEUE.append(pygame.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=pygame.KMOD_ALT, unicode="\r"))
print("after Alt+Enter:", pygame.event.get(), d.fullscreen, pygame.LOG[-1])
settings.FILE.unlink()
