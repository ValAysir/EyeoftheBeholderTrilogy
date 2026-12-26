"""(our addition) segaplayer: a Sega CD cutscene played in real time, with a fake clock."""
from _env import SRC, DATA
import os, sys, glob
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, SRC)
import pygame
pygame.init()
import segaplayer as P

fails = 0
def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")

class Clock:
    def __init__(self): self.t = 0.0
    def __call__(self): self.t += 1 / 60; return self.t

def key(): return pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE)
def quit_(): return pygame.event.Event(pygame.QUIT)

expect("no disc: it can't be played", P.play(None, os.path.join(DATA, "nowhere"), 20, show=False), None)
if not glob.glob(os.path.join(DATA, "segacd", "*", "*.cue")):
    print("(no Sega CD disc here: the rest is skipped)")
else:
    c = Clock()
    expect("scene 20 plays to its end", P.play(None, DATA, 20, muted=True, now=c, events=lambda: [], show=False), True)
    expect("... in about as long as it lasts", 3 < c.t < 200, True)

    c = Clock()
    P.last_frame = None
    P.play(None, DATA, 20, muted=True, now=c, events=lambda: [], show=False)
    lf = P.last_frame
    expect("the last picture is kept (not the faded out black)", lf is not None and any(lf.get_at((x, y))[:3] != (0, 0, 0) for x in range(0, 320, 8) for y in range(0, 224, 8)), True)

    c = Clock()
    expect("a key press before the lockout does not skip; after it, it does", P.play(None, DATA, 20, muted=True, now=c, events=lambda: [key()], show=False), True)
    expect("... which came at 3 s", 3.0 <= c.t < 3.2, True)

    c = Clock()
    expect("closing the window", P.play(None, DATA, 20, muted=True, now=c, events=lambda: [quit_()], show=False), False)
    expect("... at once", c.t < 0.1, True)

    played = []
    class Rec(P.Music):
        def play_track(self, track): played.append(track)
        def stop_track(self): played.append("stop")
    real = P.Music; P.Music = Rec
    try:
        c = Clock()
        P.play(None, DATA, 55, muted=False, now=c, events=lambda: [], show=False)
    finally:
        P.Music = real
    expect("the ending starts its track", played[:1], [2])
    c = Clock()
    n = []
    class Count(P.Music):
        def play_track(self, track): n.append(track)
    P.Music = Count
    try:
        P.play(None, DATA, 53, muted=True, now=c, events=lambda: [], show=False)
    finally:
        P.Music = real
    expect("the intro runs on into scene 54 and plays its music", len(n) >= 1, True)
    expect("... and takes over a minute", c.t > 60, True)

    # in the game the display stands in for set_mode: the game's own canvas must be back afterwards
    import display
    disp = display.Display(fullscreen=False, window_size=None, fullscreen_size=None, scaling="sharp", aspect=False)
    disp.install()
    try:
        mine = pygame.display.set_mode((320, 200))
        c = Clock()
        got = P.play(None, DATA, 20, muted=True, now=c, events=lambda: [pygame.event.Event(pygame.QUIT)] if c.t > 5 else [])
        expect("shown through the display: it plays", got, False)
        expect("... and the game's canvas is back", (disp.canvas is mine, disp.canvas.get_size()), (True, (320, 200)))
    finally:
        disp.uninstall()
print(f"{fails} failed")
