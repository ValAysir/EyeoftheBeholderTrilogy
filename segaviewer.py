"""(our addition) The Sega CD cutscene viewer: pick a scene number (1-56) and play it, with the number on
the picture. It is how the scenes that the game doesn't use yet can be looked at, to say where they belong.
Keys: left/right (or pad d-pad) change the scene, up/down by 10, Enter or A plays it (a key or button during
the scene ends it), Esc or B leaves. Chosen from the launcher's Start list ("Sega CD scenes")."""
from __future__ import annotations

import time
from pathlib import Path

import segaplayer

SCENES = 56
SIZE = segaplayer.SIZE


def _font(pygame, size):
    here = Path(__file__).resolve().parent
    for p in (here / "hires" / "common" / "ui" / "fonts" / "font8.ttf",):
        if p.is_file():
            try:
                return pygame.font.Font(str(p), size)
            except Exception:
                pass
    return pygame.font.Font(None, size + 8)


def action(ev, pygame):
    """An event as one of "left", "right", "up", "down", "play", "quit", "close" or None."""
    t = ev.type
    if t == pygame.QUIT:
        return "close"
    if t == pygame.KEYDOWN:
        return {pygame.K_LEFT: "left", pygame.K_RIGHT: "right", pygame.K_UP: "up", pygame.K_DOWN: "down",
                pygame.K_PAGEUP: "up", pygame.K_PAGEDOWN: "down", pygame.K_RETURN: "play",
                pygame.K_KP_ENTER: "play", pygame.K_SPACE: "play", pygame.K_ESCAPE: "quit"}.get(ev.key)
    if t == pygame.JOYHATMOTION:
        x, y = ev.value
        return "left" if x < 0 else "right" if x > 0 else "up" if y > 0 else "down" if y < 0 else None
    if t == getattr(pygame, "CONTROLLERBUTTONDOWN", -2):
        return {pygame.CONTROLLER_BUTTON_DPAD_LEFT: "left", pygame.CONTROLLER_BUTTON_DPAD_RIGHT: "right",
                pygame.CONTROLLER_BUTTON_DPAD_UP: "up", pygame.CONTROLLER_BUTTON_DPAD_DOWN: "down",
                pygame.CONTROLLER_BUTTON_A: "play", pygame.CONTROLLER_BUTTON_B: "quit"}.get(ev.button)
    if t == pygame.JOYBUTTONDOWN:
        return {0: "play", 1: "quit"}.get(ev.button)
    return None


def step(n: int, act: str) -> int:
    d = {"left": -1, "right": 1, "up": 10, "down": -10}.get(act, 0)
    return (n - 1 + d) % SCENES + 1


def _draw(pygame, screen, n, fonts, note=""):
    big, mid, small = fonts
    screen.fill((12, 10, 20))
    def centred(font, text, y, colour):
        s = font.render(text, True, colour)
        screen.blit(s, ((SIZE[0] - s.get_width()) // 2, y))
    centred(mid, "Sega CD cutscenes", 40, (200, 180, 120))
    centred(big, f"Scene {n}", 150, (255, 255, 255))
    centred(mid, f"of {SCENES}" + ("   (runs on into 54)" if n == 53 else ""), 250, (150, 150, 170))
    centred(small, "Left / Right: scene    Up / Down: 10 scenes", 340, (170, 170, 190))
    centred(small, "Enter / A: play    Esc / B: back", 368, (170, 170, 190))
    if note:
        centred(small, note, 410, (230, 120, 120))
    pygame.display.flip()


def run(clock, source, muted: bool = False, fullscreen: bool = False, start: int = 1) -> bool:
    """The viewer's loop. True when left with Esc/B, False when the window was closed."""
    import pygame
    pygame.init()
    pygame.font.init()
    for i in range(pygame.joystick.get_count()):
        try:
            pygame.joystick.Joystick(i).init()
        except Exception:
            pass
    flags = pygame.SCALED | (pygame.FULLSCREEN if fullscreen else pygame.RESIZABLE)
    try:
        screen = pygame.display.set_mode(SIZE, flags)
    except Exception:
        screen = pygame.display.set_mode(SIZE)
    pygame.display.set_caption("Sega CD cutscenes")
    fonts = (_font(pygame, 72), _font(pygame, 28), _font(pygame, 20))
    n, note = max(1, min(SCENES, start)), ""
    if segaplayer.load(source) is None:
        note = "No Sega CD disc found (a segacd folder beside EOB1's files)"
    while True:
        _draw(pygame, screen, n, fonts, note)
        for ev in [pygame.event.wait()]:
            act = action(ev, pygame)
            if act == "close":
                return False
            if act == "quit":
                return True
            if act in ("left", "right", "up", "down"):
                n, note = step(n, act), ""
            elif act == "play" and not note.startswith("No Sega"):
                got = segaplayer.play(clock, source, n, muted=muted, screen=screen, lockout=0.3, label=f"Scene {n}")
                if got is False:
                    return False
                note = "That scene couldn't be played" if got is None else ""
                pygame.event.clear()
