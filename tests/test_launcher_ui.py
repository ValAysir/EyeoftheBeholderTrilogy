"""The launcher's drawing: renders every page, with art and without."""
from _env import SRC, DATA, OUT, DATA2
import sys, os; sys.path.insert(0, SRC)
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
from pathlib import Path
import pygame
pygame.init(); pygame.display.set_mode((64, 64))
import games, launcher, launcher_layout as LL, launcher_ui as LU, paths
from camp import Event

fails = 0
def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")

out = Path(OUT) / "launcher_ui"; out.mkdir(parents=True, exist_ok=True)
def make(game="eob1", **kw):
    games.select(game)
    cfg = {"game": game, "data_dirs": {"eob1": DATA, **({"eob2": DATA2} if DATA2 else {})}, "data_dir": DATA,
           "start": "intro", "sound": "adlib", "start_level": "start"}
    return launcher.Launcher(cfg, (2560, 1440), [(1920, 1080), (1280, 720)],
                             **dict(dict(amiga_ok=True, latest=(3, "Level 5 dwarves"), original_ok=True), **kw))
def colours(surf): return len({surf.get_at((x, y))[:3] for x in range(0, 1280, 7) for y in range(0, 800, 7)})
def diff(a, b, rect):
    x, y, w, h = rect
    return pygame.image.tostring(a.subsurface(rect), "RGB") != pygame.image.tostring(b.subsurface(rect), "RGB")

view = LU.LauncherUI()
surf = pygame.Surface(LL.LOGICAL)
ui = make()
view.draw(ui, surf); pygame.image.save(surf, str(out / "launcher_front.png"))
expect("front page is a real picture", colours(surf) > 50, True)
ART = 3 if any(view.art_dir.glob("*_cover.jpg")) else 0      # (the public source has no covers or logos)
expect("art loaded (3 covers, 3 logos, 3 backdrops, font)",
       (len(view.covers), len(view.logos), len(view.backdrops), view.font_path is not None), (ART, ART, ART, True))

a = pygame.Surface(LL.LOGICAL); b = pygame.Surface(LL.LOGICAL)
ui = make(); ui.focus = 3; view.draw(ui, a)
ui.focus = 4; view.draw(ui, b)
r = ui.items()[3].rect
expect("the focused row looks different from an unfocused one", diff(a, b, r), True)

for page in ("display", "advanced"):
    ui = make(); ui.page = page; view.draw(ui, surf); pygame.image.save(surf, str(out / f"launcher_{page}.png"))
    expect(f"{page} page draws", colours(surf) > 30, True)
ui = make(); ui.focus = 3; ui.send(Event("key", key="enter")); view.draw(ui, surf)
pygame.image.save(surf, str(out / "launcher_dropdown.png"))
expect("an open dropdown draws", ui.dropdown is not None and colours(surf) > 30, True)
if DATA2:
    ui = make("eob2"); ui.page = "advanced"; ui.focus = 1; ui.send(Event("key", key="enter")); view.draw(ui, surf)
    pygame.image.save(surf, str(out / "launcher_eob2_levels.png"))
    expect("EOB2's long level list draws", True, True)
games.select("eob1")

# missing art or font: text cards, still draws
empty = out / "empty"; empty.mkdir(exist_ok=True)
bare = LU.LauncherUI(art_dir=empty)
ui = make(); bare.draw(ui, surf); pygame.image.save(surf, str(out / "launcher_noart.png"))
expect("no art: nothing loaded", (len(bare.covers), bare.font_path), (0, None))
expect("no art: still draws", colours(surf) > 10, True)
(empty / "launcher.ttf").write_bytes(b"not a font")
bad = LU.LauncherUI(art_dir=empty); bad.draw(ui, surf)
expect("a broken font: falls back", bad.font_path, None)

# long text is cut to fit
f = pygame.font.Font(view.font_path, 26)
t = LU.fit("x" * 300, f, 200)
expect("fit cuts with ...", (t.endswith("..."), f.size(t)[0] <= 200), (True, True))
expect("fit leaves short text alone", LU.fit("Hi", f, 200), "Hi")
expect("display_path uses /", LU.display_path("C:\\Games\\EOB\\EYE"), "C:/Games/EOB/EYE")
ui = make(latest=(1, "A" * 80)); ui.page = "front"; ui.focus = 3
view.draw(ui, surf)
start = [i for i in ui.items() if i.key == "start"][0]
expect("a long Continue label fits its row", view.value_text(ui, "start", start.rect[2]) != "", True)
w = f.size(view.value_text(ui, "start", 300))[0]
ui.cfg["start"] = "last"
expect("... cut to the box", f.size(view.value_text(ui, "start", 300))[0] <= 300, True)
ui.cfg["data_dirs"]["eob1"] = "C:\\" + "very\\long\\folder\\" * 20 + "EYE"
view.draw(ui, surf)
expect("a very long path draws", True, True)

# hints
ui = make(); music = [i for i, it in enumerate(ui.items()) if it.key == "music"][0]
ui.cfg["data_dirs"]["eob1"] = OUT + "/nodisc"; ui.focus = music
expect("Music without the disc: the hint says where it goes", "segacd" in view.hint_text(ui), True)
ui = make(); ui.focus = 0
expect("keyboard controls hint", "Esc" in view.hint_text(ui), True)
view.pad = True
expect("pad controls hint", "Start" in view.hint_text(ui), True)
view.pad = False
ui = make(latest=None); ui.focus = 3; ui.send(Event("key", key="enter")); ui.dropdown.index = 0
ui.dropdown.index = 3
expect("a greyed entry's reason is the hint", "saved game" in view.hint_text(ui).lower(), True)
print(f"{fails} failed")
sys.exit(1 if fails else 0)
