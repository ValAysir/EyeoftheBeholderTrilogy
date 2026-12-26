"""(EOB3 step E3-8c) The launcher's rows reaching EOB3: window size and 4:3, the start choices
and start level, god mode. The play parts need EOB3_DATA (with SAVEGAME)."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
import os
import shutil
import sys
from pathlib import Path
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


from aesop import host

# --- Task 2: size and 4:3
expect("window prefs: the chosen window size", host.window_prefs({"window_size": [1280, 800]}),
       ((1280, 800), None, False))
expect("... full screen: its own size; 4:3", host.window_prefs({"fullscreen": True, "fullscreen_size": [1920, 1080],
                                                               "window_size": [1280, 800], "aspect": True}),
       (None, (1920, 1080), True))
if DATA3 and (Path(DATA3) / "SAVEGAME").is_dir():
    base = Path(OUT) / "launchplay"
    shutil.rmtree(base, ignore_errors=True)
    code, h = host.run(DATA3, input_script=[(40, ("close",))], window=(1280, 960), save_base=base,
                       layout="original", aspect=True)
    x, y, w, hh = h.display.rect
    expect("4:3 shape in the classic layout: the picture 4:3", round(w / hh, 2), round(4 / 3, 2))
    code, h = host.run(DATA3, input_script=[(40, ("close",))], window=(1280, 960), save_base=base,
                       layout="original", aspect=False)
    x, y, w, hh = h.display.rect
    expect("... off: 16:10 (320x200)", round(w / hh, 2), 1.6)
    # --- Task 3: the start choices and start level
    from aesop import savefiles
    MENU = (78, 115, 248, 122)                  # "Continue the Quest" listened to: the title menu
    SEEN = {}
    _orig = host.Host._pad_tick

    def _watch(self, ms):
        _orig(self, ms)
        SEEN.setdefault(self.frames, (self._party(), MENU in self.runtime.events.live_regions()))
        hook = HOOKS.get(self.frames)
        if hook:
            hook(self)

    HOOKS = {}
    host.Host._pad_tick = _watch

    def run(tag, start, frames=200, script=(), start_level=None, fresh=True):
        SEEN.clear()
        b = Path(OUT) / "launchplay_start"
        if fresh:
            shutil.rmtree(b, ignore_errors=True)
        code, h = host.run(DATA3, input_script=list(script) + [(frames, ("close",))], window=(640, 400),
                           save_base=b, layout="original", start=start, start_level=start_level)
        return h, b

    h, b = run("title", "title", 60)
    expect("title: the title menu up", SEEN[50][1], True)
    h, b = run("menu", "menu", 60)
    expect("menu: the title menu up (EOB3's title is its main menu)", SEEN[50][1], True)
    h, b = run("intro", "intro", 120)
    expect("intro: the INTRO film played", "INTRO" in [f.upper().split(".")[0] for f in h.films], True)
    h, b = run("quick", "quick", 200)
    expect("quick: in the dungeon with the Quick Start Party (level 3, 7, 24)", SEEN[190][0], (3, 7, 24, 1))
    # our slot 1 overwritten (renamed): Straight in still gets the shipped party
    wd = b / "eob3" / "SAVEGAME"
    names = savefiles.read_dir(wd / "SAVEGAME.DIR")
    names[0] = "Not the quick start"            # (line 0 names slot 1)
    savefiles.write_dir(wd / "SAVEGAME.DIR", names)
    (wd / "ITEMS_01.BIN").write_bytes((wd / "ITEMS_02.BIN").read_bytes() if (wd / "ITEMS_02.BIN").is_file() else b"")
    h, b = run("quick2", "quick", 200, fresh=False)
    expect("quick, our slot 1 overwritten: the shipped party again", SEEN[190][0], (3, 7, 24, 1))
    h, b = run("quick5", "quick", 200, start_level=5)
    expect("start level 5 with Straight in: the party on level 5", (SEEN[190][0] or (0,))[0], 5)
    # Continue: save in slot 3 a step on, a new run (a restart) continues there
    def _save3(self):                           # (as the scripts do: name the slot, then save)
        from aesop.eye import SLOT_NAME_LEN
        self.runtime.slot_names[2 * SLOT_NAME_LEN:3 * SLOT_NAME_LEN] = b"Camp".ljust(SLOT_NAME_LEN, b"\0")
        self.runtime._write_dir()
        self.runtime.rt_save_game([3, self._party()[0]])

    HOOKS[150] = _save3
    h, b = run("save3", "quick", 170, script=[(120, ("key", "up"))])
    saved_at = SEEN[160][0]
    expect("a save noted for Continue", savefiles.last_saved(b), (3, "Camp"))
    HOOKS.clear()
    h, b = run("last", "last", 200, fresh=False)
    expect("Continue loads the last save, after a restart", SEEN[190][0], saved_at)
    # Original save: a DOS save in the install shows up in EOB3's Restore list
    import tempfile
    inst = Path(tempfile.mkdtemp(prefix="eob3inst"))
    for f in Path(DATA3).iterdir():
        if f.name.upper() != "SAVEGAME":
            (inst / f.name).symlink_to(f)
    sg = inst / "SAVEGAME"
    shutil.copytree(savefiles.find_dir(Path(DATA3), "SAVEGAME"), sg)
    for f in list(sg.iterdir()):
        if f.name.upper().endswith("_01.BIN"):
            shutil.copyfile(f, sg / f.name.upper().replace("_01.BIN", "_02.BIN"))
    names = savefiles.read_dir(next(f for f in sg.iterdir() if f.name.upper() == "SAVEGAME.DIR"))
    names[1] = "DOS save"                       # (line 1 names slot 2)
    savefiles.write_dir(next(f for f in sg.iterdir() if f.name.upper() == "SAVEGAME.DIR"), names)
    expect("the DOS save seen in the install", savefiles.install_saves(inst), [(2, "DOS save")])
    SEEN.clear()
    b = Path(OUT) / "launchplay_start"
    code, h = host.run(inst, input_script=[(80, ("close",))], window=(640, 400), save_base=b, layout="original",
                       start="original")
    ours = savefiles.read_dir(b / "eob3" / "SAVEGAME" / "SAVEGAME.DIR")
    expect("original: the DOS save brought into our folder, EOB3's Restore list opened",
           (savefiles.name_of(ours, 2), (16, 10, 175, 119) in h.runtime.events.live_regions()), ("DOS save", True))
    # --- Task 4: god mode
    TAKE_DAMAGE, DIE = 82, 55                   # (EOB3's message numbers: "take damage", "die")
    GOT = {}

    def _hurt(self):
        ob = self.runtime.objects
        base = ob.cls("PC").base
        pcs = [i for i in range(len(ob.list)) if ob.class_of(i) == "PC"
               and int.from_bytes(ob.statics(i)[base + 171:base + 173], "little", signed=True) > 0]
        pc = pcs[0]
        S = ob.statics(pc)
        hp = lambda: int.from_bytes(S[base + 171:base + 173], "little", signed=True)
        food = lambda: int.from_bytes(S[base + 177:base + 179], "little", signed=True)
        before, stat = hp(), S[base + 161]
        ob.send(pc, TAKE_DAMAGE, [500, 0])
        GOT["blow"] = (before, hp(), S[base + 161] == stat)
        ob.send(pc, DIE, [])
        GOT["die"] = (before, hp(), S[base + 161] == stat)
        f = food()
        self.vm._sstore(S, base + 177, 1, max(0, f - 5))     # (the heartbeat's hunger: a lower food)
        GOT["food"] = (f, food())
        ob.send(pc, TAKE_DAMAGE, [3, 0])
        GOT["small"] = (before, hp())

    HOOKS[150] = _hurt
    code, h = host.run(DATA3, input_script=[(160, ("close",))], window=(640, 400), save_base=b,
                       layout="original", start="quick", god=True)
    before = GOT["blow"][0]
    expect("god: a killing blow - nobody dies, hit points kept", GOT["blow"], (before, before, True))
    expect("god: 'die' sent - still alive, hit points kept", GOT["die"], (before, before, True))
    expect("god: no hunger", GOT["food"][1], GOT["food"][0])
    expect("god: a small hit - kept too", GOT["small"], (before, before))
    GOT.clear()
    code, h = host.run(DATA3, input_script=[(160, ("close",))], window=(640, 400), save_base=b,
                       layout="original", start="quick", god=False)
    expect("god off: the killing blow kills (hit points at -10)", GOT["blow"][1], -10)
    expect("god off: hunger drops food", GOT["food"][1] < GOT["food"][0] or GOT["food"][0] == 0, True)
    HOOKS.clear()
    # --- Task 5: View → Enhanced in play: the party boxes replaced (red), classic and wide (step 109: the
    #     compass dial isn't in the wide layout any more)
    import paths
    import pygame
    from aesop.res import ResFile
    from aesop.bench import find_res
    from aesop import hires as aesop_hires
    res3 = ResFile(find_res(DATA3))
    reps0 = aesop_hires.Replacements(res3, [])
    hd = Path(OUT) / "launchplay_hires"
    shutil.rmtree(hd, ignore_errors=True)
    comp_num = res3.find("Character display")
    from aesop.bitmap import Shapes
    for i in range(Shapes(res3.entry(comp_num).data).count):
        f = hd / "eob3" / (reps0.key(comp_num, i) + ".png")
        f.parent.mkdir(parents=True, exist_ok=True)
        red = pygame.Surface((4, 4))
        red.fill((255, 0, 0))
        pygame.image.save(red, str(f))
    _dirs = paths.hires_dirs
    paths.hires_dirs = lambda chosen=None, game_id="eob1": [hd / game_id, hd / "common"]
    for layout in ("original", "wide"):
        code, h = host.run(DATA3, input_script=[(190, ("close",))], window=(640, 400), save_base=b,
                           layout=layout, start="quick", graphics="enhanced")
        cv = h.canvas
        reds = sum(1 for x in range(0, cv.get_width(), 4) for y in range(0, cv.get_height(), 4)
                   if cv.get_at((x, y))[:3] == (255, 0, 0))
        expect(f"Enhanced in play ({layout}): the party boxes drawn red", (h.hires is not None, reds > 20), (True, True))
    code, h = host.run(DATA3, input_script=[(190, ("close",))], window=(640, 400), save_base=b,
                       layout="original", start="quick", graphics="original")
    expect("Original: no replacements, nothing kept", (h.hires, h.runtime.screen.owner), (None, None))
    paths.hires_dirs = _dirs
    host.Host._pad_tick = _orig
else:
    print("skip: the play parts need EOB3_DATA (with SAVEGAME)")
print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
