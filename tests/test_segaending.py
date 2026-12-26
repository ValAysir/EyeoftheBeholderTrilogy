"""The Sega CD ending's credits and statistics (segaending), on the US disc."""
import os, sys, types
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy"); os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame
import segaending as E
import segacd, hud

fails = 0
def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    fails += 0 if ok else 1

rows = E.lines()
check("credits lines: title first, no markers", rows[0] == "Eye of the Beholder" and not any(r.startswith(("/", ";")) for r in rows))
check("credits: staff names present", "Yuzo Koshiro" in rows and "Martha Carlucci" in rows)
g = types.SimpleNamespace(play_ms=3_725_000, total_kills=42, total_steps=9001, visited={1: bytearray([1]), 2: bytearray(4), 3: bytearray([0, 1])})
st = dict(E.stats(g))
check("stats: time 1:02:05", st["Search time"] == "1:02:05")
check("stats: kills and steps", st["Enemies"] == "42" and st["Steps"] == "9001")
check("stats: two maps visited (16%)", st["Maps"] == "2(16%)")
check("stats of a bare game don't crash", dict(E.stats(types.SimpleNamespace()))["Steps"] == "0")

cue = hud.find_face_disc()
if cue is None:
    print("(no Sega CD disc: drawing tests skipped)")
else:
    import segaplayer
    pygame.init(); pygame.display.set_mode((640, 448))
    disc, visual, words, font = segaplayer.load(cue)
    font.full_width = True; font.rows = E.H
    p0 = E.credits_frame(font, rows, 0)
    check("credits start with an empty screen", not any(p0))
    p1 = E.credits_frame(font, rows, 8)
    check("credits scroll into view", any(p1))
    sp = E.stats_frame(font, g)
    check("stats screen has text", any(sp))
    scr = pygame.Surface(E.SIZE)
    ticks = iter(range(0, 10 ** 6))
    r = E.play(None, cue, g, muted=True, show=False, screen=scr, events=lambda: [])
    check("play(show=False) runs through the credits and stats", r is True)
    r = E.play(None, cue, g, muted=True, show=False, screen=scr,
               events=lambda: [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)], lockout=0)
    check("a key skips them", r is True)
    r = E.play(None, cue, g, muted=True, show=False, screen=scr, events=lambda: [pygame.event.Event(pygame.QUIT)])
    check("closing the window returns False", r is False)
print(f"FAILS: {fails}")
sys.exit(1 if fails else 0)
