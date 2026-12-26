"""A game controller outside the dungeon: character creation and the main
menu with only what a pad sends (arrows, Enter, Esc, "delete" - no letters,
no mouse), and gamepad.menu_keys turning pad actions into those keys."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import os
import random
import sys
sys.path.insert(0, SRC)
from PIL import Image
import chargen as CG
import gamepad
from camp import Event
from hud import load_hud_graphics

D = DATA
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


expect("pad actions -> menu keys",
       gamepad.menu_keys([("move_forward",), ("turn_right",), ("dpad", "down"), ("face_tap", 1, 1, "a"),
                          ("face_tap", 1, 0, "b"), ("face_tap", 0, 0, "y"), ("face_tap", 0, 1, "x"),
                          ("escape",), ("inventory",), ("flick", "up")]),
       ["up", "right", "down", "enter", "esc", "delete", "esc", "enter"])

hud = load_hud_graphics(D)
g = CG.CharGen(D, hud, random.Random(7))
OUTD = os.path.join(OUT, "cg_pad")
os.makedirs(OUTD, exist_ok=True)


def snap(name):
    p = Image.frombytes("P", (320, 200), bytes(g.screen))
    p.putpalette([c for rgb in g.palette for c in rgb])
    p.convert("RGB").resize((960, 600), Image.NEAREST).save(os.path.join(OUTD, name + ".png"))


def tick(n=1):
    for _ in range(n):
        g.tick(33)


def key(*ks):
    for k in ks:
        g.send(Event("key", key=k))
        tick(20)                                  # (choices flash a moment before the next screen)


def name_with_pad(word):
    """Up/down to each letter, right to the next place, Enter."""
    for i, ch in enumerate(word):
        steps = CG.NAME_LETTERS.index(ch)          # from " " (or "A" at the start, which skips " ")
        start = 1 if i == 0 else 0
        key(*(["up"] * (steps - start)))
        if i == 0 and steps >= 1:
            key("up")
        if i < len(word) - 1:
            key("right")
    key("enter")


tick(10)
boxes = [None, "right", "down", "left"]          # from box 0: 1 (right), 3 (down), 2 (left)
names = ["ANYA", "BOB", "CY", "DEE"]
for n, move in enumerate(boxes):
    if move:
        key(move)
    key("enter")                                  # make the character in this box
    key("enter")                                  # race: the first (HUMAN MALE)
    key("enter")                                  # class: the first
    key("enter")                                  # alignment: the first
    key("enter")                                  # portrait: the one framed
    tick(5)
    if n == 0:
        snap("01_stats_buttons")
        key("right", "down")                      # REROLL -> MODIFY -> KEEP
        snap("02_keep_framed")
    else:
        key("right", "down")
    key("enter")                                  # KEEP
    if n == 0:
        snap("03_name")
    name_with_pad(names[n])
    tick(10)
made = [c.name for c in g.chars]
print("  made:", made, "active", g.active)
expect("four characters made with pad keys", sorted(made), sorted(names))
snap("04_party")

# Y on a made character: view it, then DELETE.
key("enter")                                      # view the character in the current box
key("delete")
expect("Y deleted the character", sum(1 for c in g.chars if c.name), 3)
key("enter")                                      # make it again
key("enter", "enter", "enter", "enter")
tick(5)
key("right", "down", "enter")
name_with_pad("EVE")
tick(10)
expect("made again", sum(1 for c in g.chars if c.name), 4)

# PLAY: down from the bottom row, then Enter.
key("down", "down")
snap("05_play_framed")
expect("PLAY framed", g.frame, 20)
key("enter")
tick(20)
expect("PLAY pressed: done", (g.done, g.result is not None and len(g.result)), (True, 4))

# The main menu with pad keys.
import menus
view = menus.MainMenuView(bytes(64000))
d = menus.Dialog(menus._main_menu(view))
d.send(Event("key", key="down")); d.send(Event("key", key="down"))
expect("main menu: down twice -> EXIT", view.cur, 2)
d.send(Event("key", key="up"))
d.send(Event("key", key="enter"))
for _ in range(60):
    d.tick(33)
print("  main menu result:", d.result, d.done)
expect("A on NEW PARTY", d.result, ("new", None))
sys.exit(1 if fails else 0)
