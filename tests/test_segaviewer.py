"""(our addition) segaviewer: the Sega CD cutscene viewer's controls, and the launcher's Start choice for it."""
from _env import SRC, DATA
import os, sys
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, SRC)
import pygame
pygame.init()
import segaviewer as V

fails = 0
def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")

def key(k): return pygame.event.Event(pygame.KEYDOWN, key=k)

expect("right is the next scene, left the one before", (V.step(5, "right"), V.step(5, "left")), (6, 4))
expect("the scenes wrap round", (V.step(56, "right"), V.step(1, "left")), (1, 56))
expect("up and down move by ten, wrapping", (V.step(20, "up"), V.step(20, "down"), V.step(55, "up"), V.step(3, "down")), (30, 10, 9, 49))
expect("keys", [V.action(key(k), pygame) for k in (pygame.K_LEFT, pygame.K_RETURN, pygame.K_ESCAPE, pygame.K_x)], ["left", "play", "quit", None])
expect("the pad's hat", [V.action(pygame.event.Event(pygame.JOYHATMOTION, value=v), pygame) for v in ((1, 0), (0, -1), (0, 0))], ["right", "down", None])
expect("the pad's buttons", [V.action(pygame.event.Event(pygame.JOYBUTTONDOWN, button=b), pygame) for b in (0, 1, 5)], ["play", "quit", None])
expect("a controller's d-pad and A, B", [V.action(pygame.event.Event(pygame.CONTROLLERBUTTONDOWN, button=b), pygame)
       for b in (pygame.CONTROLLER_BUTTON_DPAD_UP, pygame.CONTROLLER_BUTTON_A, pygame.CONTROLLER_BUTTON_B)], ["up", "play", "quit"])
expect("closing the window", V.action(pygame.event.Event(pygame.QUIT), pygame), "close")

pygame.event.clear()
for k in (pygame.K_RIGHT, pygame.K_UP, pygame.K_ESCAPE): pygame.event.post(key(k))
expect("Esc leaves the viewer", V.run(pygame.time.Clock(), os.path.join(DATA, "nowhere"), muted=True), True)
pygame.event.clear()
pygame.event.post(pygame.event.Event(pygame.QUIT))
expect("closing the window ends it too", V.run(pygame.time.Clock(), os.path.join(DATA, "nowhere"), muted=True), False)

# the launcher's Start list
import launcher_options as LO
expect("Start has a Sega CD scenes choice", "scenes" in dict(LO.START_CHOICES), True)
class UI: latest = None; original_ok = False
class NoDisc(UI): _face_disc_ok = lambda self: False
class Disc(UI): _face_disc_ok = lambda self: True
expect("... greyed without the disc", bool(LO._start_unavailable(NoDisc(), "scenes")), True)
expect("... available with it", LO._start_unavailable(Disc(), "scenes"), "")
print(f"{fails} failed")
