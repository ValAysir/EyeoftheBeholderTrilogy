"""(2026-12-20, the user) Movies: Sega CD / Enhanced Sega CD. In EOB1's conversations the disc's scene whose number is the
conversation's text number takes the place of the text (ScummVM's printDialogueText); the buttons follow it, with a
Repeat button where the Sega CD has one. Intro 53, endings 55 (the trap) and 56. The scenes are recorded, not played."""
from _env import SRC, DATA, OUT, STUBS
import glob, os, sys
sys.path.insert(0, SRC)
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
from game import Game, Player
from assets import load_level
import npc, segacut

fails = 0
def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")

cues = glob.glob(os.path.join(DATA, "segacd", "*", "*.cue")) + glob.glob(os.path.join(DATA, "segacd", "*.cue"))
CUE = cues[0] if cues else "disc.cue"

# --- what applies
expect("Sega CD, EOB1, a disc", segacut.configure("segacd", "eob1", CUE), "segacd")
expect("... on", segacut.on(), True)
expect("Sega CD with no disc is Original", (segacut.configure("segacd", "eob1", None), segacut.on()), ("original", False))
expect("Enhanced Sega CD with no disc is Enhanced", segacut.configure("enhanced_segacd", "eob1", None), "enhanced")
expect("in EOB2 Sega CD is Original, Enhanced Sega CD Enhanced", (segacut.configure("segacd", "eob2", CUE), segacut.configure("enhanced_segacd", "eob2", CUE)), ("original", "enhanced"))
expect("the others stay", (segacut.configure("enhanced", "eob1", CUE), segacut.configure("original", "eob1", CUE), segacut.configure(None, "eob1", CUE)), ("enhanced", "original", "original"))

played = []
def fake_play(game, n, clock=None):
    played.append(n)
    return True
segacut.play_scene = fake_play

def make(lv, block, facing):
    return Game(load_level(DATA, lv), Player(block % 32, block // 32, facing), data_dir=DATA, load_graphics=False)

def click(g, label):
    for name, (x, y, w, h) in g.camp.ctx.buttons:
        if name == label:
            g.camp_event("move", (x + 3, y + 3)); g.camp_event("click", (x + 3, y + 3)); return
    raise AssertionError(f"no button {label!r}; have {[n for n, _ in g.camp.ctx.buttons]}")

def drive(g, choices):
    choices, seen, n = list(choices), [], 0
    while isinstance(g.camp, npc.NpcDialog):
        g.update(55)
        if not isinstance(g.camp, npc.NpcDialog):
            break
        labels = [b for b, _ in g.camp.ctx.buttons]
        seen.append(labels)
        if labels[:1] == ["MORE"] and not (choices and choices[0] == "Repeat"):
            click(g, "MORE")
        else:
            assert choices, f"out of choices at {labels}"
            click(g, choices.pop(0))
        n += 1
        assert n < 100
    assert not choices, f"unused choices {choices}"
    return seen

def enter(g, block):
    g.run_script(block, 1)
    assert isinstance(g.camp, npc.NpcDialog), "no NPC"

# --- Taghor: scene 8 (him), Talk: 1, again 8, tend his wounds, 12 (will he join?), yes: 23
segacut.configure("segacd", "eob1", CUE); played.clear()
g = make(4, 432, 0)
enter(g, 432)
seen = drive(g, ["Talk", "Tend his wounds", "yes"])
expect("Taghor: the scenes in the order of the text", played, [8, 1, 8, 12, 23])
expect("the join question has a Repeat button", ["yes", "no", "Repeat"] in seen, True)
expect("Taghor joined", g.party[4].name == "Taghor" and g.party[4].present, True)

# --- Armun: Repeat plays the same scene again
played.clear()
g5 = make(5, 335, 1)
g5.party = g.party; g5.items = g.items
enter(g5, 335)
seen = drive(g5, ["Repeat", "Hear proposal", "Help him", "yes"])
expect("Armun: 3, repeated, then his proposal 4, then 6", played[:5], [3, 3, 4, 6, 7])
expect("his first question: Hear proposal / Leave / Repeat", seen[0], ["Hear proposal", "Leave", "Repeat"])

# --- Original and Enhanced: the text, no scenes
for m in ("original", "enhanced"):
    segacut.configure(m, "eob1", CUE); played.clear()
    g = make(4, 432, 0); enter(g, 432)
    seen = drive(g, ["Leave"])
    expect(f"Movies {m}: no scene", (played, seen[0]), ([], ["Tend his wounds", "Talk", "Leave"]))

segacut.configure("segacd", "eob1", CUE)
expect("the silent blink scenes (11, 44) are left out; 14 is in", (segacut.has_scene(11), segacut.has_scene(44), segacut.has_scene(14)), (False, False, True))

# --- numbered pictures (hires/<game>/screens/<scene number>-<name>) and the voice
import tempfile
from pathlib import Path
import renderer
tmp = Path(tempfile.mkdtemp())
(tmp / "screens").mkdir()
for name in ("8-Taghor.png", "14-Shindia.png"):
    (tmp / "screens" / name).write_bytes(b"x")
old = (renderer.GRAPHICS, renderer.EnhancedRenderer.HIRES_DIRS)
renderer.GRAPHICS, renderer.EnhancedRenderer.HIRES_DIRS = "enhanced", (str(tmp),)
expect("the numbered picture is found by its number", (segacut.numbered_picture(14), segacut.numbered_picture(15), segacut.numbered_picture(1)),
       ("screens/14-Shindia", None, None))
renderer.GRAPHICS = "original"
segacut._numbered.clear()
expect("... not in the original View", segacut.numbered_picture(14), None)
renderer.GRAPHICS = "enhanced"
segacut._numbered.clear()
voices = []
segacut.play_voice = lambda n: voices.append(n)
segacut.configure("enhanced_segacd", "eob1", CUE)
played.clear()
g = make(4, 432, 0); enter(g, 432)
drive(g, ["Talk", "Tend his wounds", "yes"])
expect("Enhanced Sega CD: Taghor's 8 is his picture with the voice, the other texts are the scenes", (played, voices), ([1, 12, 23], [8, 8]))
segacut.configure("segacd", "eob1", CUE)
played.clear(); voices.clear()
g = make(4, 432, 0); enter(g, 432); drive(g, ["Leave"])
expect("Sega CD: the scene even where there is a picture", (played, voices), ([8], []))
segacut.configure("enhanced", "eob1", CUE)
played.clear(); voices.clear()
g = make(4, 432, 0); enter(g, 432); drive(g, ["Leave"])
expect("Enhanced: the picture and the text, no voice", (played, voices), ([], []))
renderer.GRAPHICS, renderer.EnhancedRenderer.HIRES_DIRS = old
segacut._numbered.clear()
segacut.configure("segacd", "eob1", CUE)
expect("the voice of a scene is the track it plays", (segacut.scene_track(1), segacut.scene_track(14), segacut.scene_track(15)), (13, 55, 56)) if cues else None

# --- the last picture stays in the view (the page's colours, in the original View)
import pygame
from types import SimpleNamespace
ctx = npc.Context.__new__(npc.Context)
ctx.scene = SimpleNamespace(pages=[bytearray(320 * 200)], palette=[(0, 0, 0), (255, 0, 0), (0, 0, 255)])
ctx.scene_picture = "screens/Shindia"
ctx.canvas = bytearray(320 * 200)
ctx.changed = lambda: None
red = pygame.Surface((320, 224)); red.fill((250, 10, 10))
ctx.hold_frame(red)
page = ctx.scene.pages[0]
expect("the scene's last picture covers the view in the page's colours", (page[0], page[119 * 320 + 175], page[0 * 320 + 176], ctx.scene_picture), (1, 1, 0, None))

# in an enhanced View the picture is kept as a redrawn picture the compositor can find
import hires
renderer.GRAPHICS = "enhanced"
key = segacut.frame_key(red)
expect("the held picture is a redrawn picture by key", (key is not None, hires.Pack([]).find(key) is not None and hires.Pack([]).find(key).is_file()), (True, True))
ctx.scene_picture = None
ctx.hold_frame(red)
expect("... and the view uses it", ctx.scene_picture is not None and ctx.scene_picture.startswith("screens/segacd_scene_"), True)
renderer.GRAPHICS = "original"

# while a voice plays the level's music keeps out of its way (walking onto the block starts both)
import audio
heard = []
real_level = audio.level_music
audio.level_music = lambda *a, **k: heard.append(a)
g = make(4, 432, 0)
heard.clear()
segacut._voice = object()
g.update_music()
expect("a voice playing: the level's music is not started over it", heard, [])
segacut._voice = None
g.update_music()
expect("... and is, after", len(heard), 1)
audio.level_music = real_level

# --- Xanathar's death sets the ending (55 the trap, 56 otherwise)
import game as G
src = open(os.path.join(SRC, "game.py")).read()
expect("the trap's death sets xdth", 'self.xdth = True' in src, True)
expect("the ending's scene is chosen by it", 'segacut.play_ending(clock, bool(getattr(game, "xdth", False)), game)' in src, True)
calls = []
import segaplayer
segaplayer.play = lambda clock, source, scene, **k: calls.append(scene) or True
import segaending
rolled = []
segaending.play = lambda clock, source, game=None, **k: rolled.append(game) or True
segacut.configure("segacd", "eob1", CUE)
segacut.play_intro(None); segacut.play_ending(None, True, "G1"); segacut.play_ending(None, False, "G2")
expect("intro 53, endings 55 and 56", calls, [53, 55, 56])
expect("the credits and statistics follow each ending (not the intro)", rolled, ["G1", "G2"])
print(f"{fails} failed")
