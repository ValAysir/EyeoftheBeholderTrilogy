"""Two changes for the games (2026-12-21): a new or imported party starts with Cure Light Wounds memorised for
clerics and Magic Missile for mages (nothing for paladins or rangers, nothing over spells they already have), and the
rest's audio: camp.ogg or character creation's music, no sound effects, Sega CD's music left alone."""
from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import os
import random
import sys
sys.path.insert(0, (STUBS + '/fakepg')) if False else None
sys.path.insert(0, SRC)
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import games
import party as P
import audio
from types import SimpleNamespace as NS

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "BAD ") + label, got, "" if ok else f"(wanted {want})")


# class numbers: CLASS_TYPES (type 0 fighter, 1 mage, 2 cleric, 3 thief, 4 paladin, 5 ranger)
def cls_of(*types):
    t = tuple(types) + (-1,) * (3 - len(types))
    return P.CLASS_TYPES.index(t)


FIGHTER, CLERIC, MAGE, PALADIN, RANGER = cls_of(0), cls_of(2), cls_of(1), cls_of(4), cls_of(5)
FIGHTER_MAGE, CLERIC_THIEF, FIGHTER_CLERIC = cls_of(0, 1), cls_of(2, 3), cls_of(0, 2)

for gid in ("eob1", "eob2"):
    games.select(gid)
    from games import T
    cure = T.HEAL_SPELLS[0]
    mm = [n.lower() for n in T.MAGE_LIST].index("magic missile")

    def new(cls, **k):
        c = P.Character(id=0, flags=1, cls=cls, **k)
        c.mage_spells_known = T.MAGE_START_BOOK
        return c

    def memo(slots):
        return [(i, s) for i, s in enumerate(slots) if s and not (s == 29 and gid == "eob2")]

    c = new(CLERIC)
    P.give_starting_spells(c)
    expect(f"{gid}: a cleric has cure light wounds ready (first level, a positive number)", memo(c.cleric_spells)[0][1], cure)
    expect(f"{gid}: ... one, and no mage spell", (len(memo(c.cleric_spells)), memo(c.mage_spells)), (1, []))
    c = new(MAGE)
    P.give_starting_spells(c)
    expect(f"{gid}: a mage has magic missile ready", (memo(c.mage_spells), memo(c.cleric_spells)), ([(0, mm)], []))
    for name, cls in (("fighter", FIGHTER), ("paladin", PALADIN), ("ranger", RANGER)):
        c = new(cls)
        P.give_starting_spells(c)
        expect(f"{gid}: a {name} gets nothing", (memo(c.mage_spells), memo(c.cleric_spells)), ([], []))
    c = new(FIGHTER_MAGE)
    P.give_starting_spells(c)
    expect(f"{gid}: a fighter/mage gets magic missile", memo(c.mage_spells), [(0, mm)])
    c = new(CLERIC_THIEF)
    P.give_starting_spells(c)
    expect(f"{gid}: a cleric/thief gets cure light wounds", [s for _, s in memo(c.cleric_spells)], [cure])
    c = new(CLERIC)
    c.cleric_spells[3] = -5
    P.give_starting_spells(c)
    expect(f"{gid}: spells waiting to be learnt are theirs: nothing added", memo(c.cleric_spells), [(3, -5)])
    c = new(CLERIC)
    P.give_starting_spells(c)
    P.give_starting_spells(c)
    expect(f"{gid}: twice is once", len(memo(c.cleric_spells)), 1)
    c = new(MAGE)
    c.mage_spells_known = 0
    P.give_starting_spells(c)
    expect(f"{gid}: a mage without it in the book: it goes in", (memo(c.mage_spells), bool(c.mage_spells_known & (1 << (mm - 1)))), ([(0, mm)], True))
    four = [P.Character(id=i, flags=1, cls=k, hp=10, strength=10) for i, k in enumerate((FIGHTER, CLERIC, MAGE, PALADIN))]
    got = P.start_party(four)
    expect(f"{gid}: start_party (a new party) does it", ([len(memo(c.cleric_spells)) for c in got[:4]],
                                                         [len(memo(c.mage_spells)) for c in got[:4]]), ([0, 1, 0, 0], [0, 0, 1, 0]))

# imported: EOB1 -> EOB2 (transfer.convert_stats clears them, then the new game's starting spells)
import transfer
games.select("eob2")
from games import T
chars = [P.Character(id=0, flags=1, cls=CLERIC, hp=20, hp_max=20, levels=[3, 0, 0], experience=[5000, 0, 0]),
         P.Character(id=1, flags=1, cls=MAGE, hp=20, hp_max=20, levels=[3, 0, 0], experience=[5000, 0, 0], mage_spells_known=0x26C),
         P.Character(id=2, flags=1, cls=PALADIN, hp=20, hp_max=20, levels=[3, 0, 0], experience=[5000, 0, 0])]
chars[0].cleric_spells[0] = 5
try:
    transfer.convert_stats(chars)
    mm2 = [n.lower() for n in T.MAGE_LIST].index("magic missile")
    expect("imported EOB1 cleric: cure light wounds", [s for s in chars[0].cleric_spells if s and s != 29], [T.HEAL_SPELLS[0]])
    expect("imported EOB1 mage: magic missile ready", [s for s in chars[1].mage_spells if s], [mm2])
    expect("imported EOB1 paladin: none", [s for s in chars[2].cleric_spells if s and s != 29], [])
except Exception as e:                                # noqa: BLE001
    expect("convert_stats ran", repr(e), "")

# EOB3's party file (EOB2's layout): a played party keeps its spells, an empty-handed one is given them
import eob3_party
if os.environ.get("EOB2_DATA") and os.path.exists(os.path.join(os.environ["EOB2_DATA"], "EOBDATA0.SAV")):
    raw = open(os.path.join(os.environ["EOB2_DATA"], "EOBDATA0.SAV"), "rb").read()
    out = eob3_party.with_starting_spells(raw)
    L = T.SAVE_LAYOUT
    before = P.parse_save(raw, L).characters[:4]
    after = P.parse_save(out, L).characters[:4]
    kinds = [(c.cls == CLERIC or P.CLASS_TYPES[c.cls][0] == 2 or 2 in P.CLASS_TYPES[c.cls], 1 in P.CLASS_TYPES[c.cls]) for c in before]
    expect("EOB3 summon: same size", len(out), len(raw))
    expect("EOB3 summon: clerics and mages now have one memorised",
           [(any(s and s != 29 for s in a.cleric_spells), any(a.mage_spells)) for a in after],
           [(cl, mg) for cl, mg in kinds])
    expect("EOB3 summon: nothing else changed", [(a.name, a.hp, a.levels) for a in after], [(b.name, b.hp, b.levels) for b in before])
    expect("EOB3 summon: a second pass changes nothing", eob3_party.with_starting_spells(out), out)
    expect("EOB3 summon: junk comes back as it was", eob3_party.with_starting_spells(b"short"), b"short")

# ---- the rest's audio ----
class Jukebox:
    def __init__(self, files, sega=False):
        self.files = NS(for_cue=lambda cue: files.get(cue), follows_block=sega)
        self.playing = None
        self.log = []

    def play(self, what):
        self.log.append(what[0])
        self.playing = what[0]
        return True


class Fake(audio.Player):
    def __init__(self, jb, music_on=True):
        self.jukebox, self.music_enabled, self.backend = jb, music_on, "adlib"
        self.rest_quiet = self.rest_music = False
        self.sound_set = "ingame"
        self.log = []
        self.pending = 0

    def stop_sfx(self): self.log.append("stop_sfx")
    def song(self, cue): self.log.append(("song", cue))
    def stop_music(self, replacement=True): self.log.append("stop_music")
    def select_set(self, name): self.log.append(("set", name))
    def _melody(self, track): return None
    def _adlib_sfx(self, track, volume): self.log.append(("sfx", track)); return 0


p = Fake(Jukebox({}))
p.rest_begin()
expect("no camp file: character creation's music, sound effects off", (p.log, p.rest_quiet), (["stop_sfx", ("song", "chargen")], True))
p.log.clear()
p.play_sfx(5)
expect("... a sound effect is not played", p.log, [])
expect("... nor an environmental one", (p.env_sound(7, 100, 100), p.pending), (False, 0))
p.log.clear()
expect("rest over: the level's music is the game's to bring back", p.rest_end(), True)
expect("... the rest's music stopped, sounds back", (p.log, p.rest_quiet), (["stop_music"], False))
p.play_sfx(5)
expect("... and effects play again", p.log[-1], ("sfx", 5))

p = Fake(Jukebox({"camp": ("camp.ogg", 0)}))
p.rest_begin()
expect("camp.ogg: played, looping, not character creation's", (p.jukebox.log, ("song", "chargen") in p.log), (["camp.ogg"], False))
p.log.clear()
expect("camp.ogg goes on after the rest", (p.rest_end(), "stop_music" in p.log), (False, False))

p = Fake(Jukebox({"camp": ("camp.ogg", 0)}, sega=True))
p.rest_begin()
expect("Sega CD music: unchanged (no new music), sounds still quiet", (p.jukebox.log, p.log, p.rest_quiet), ([], ["stop_sfx"], True))
p.log.clear()
expect("... and nothing stopped at the end", (p.rest_end(), p.log), (True, []))

p = Fake(None, music_on=False)
p.rest_begin()
expect("music off: no music, sounds quiet", (p.log, p.rest_quiet), (["stop_sfx"], True))

# the Amiga's: the song is read from the intro set without selecting it (selecting re-renders every effect: the slowdown)
import threading
games.select("eob2")
seen = []
amiga_stub = NS(set="ingame", song_files=lambda track: seen.append((amiga_stub.set, track)) or None)
p = Fake(Jukebox({}))
p.backend, p.amiga, p.amiga_lock = "amiga", amiga_stub, threading.Lock()
p.rest_begin()
from games import T as T2
expect("Amiga: the chargen song is looked up in the intro set", seen, [("intro", T2.AMIGA.chargen_track)])
expect("... without selecting it (no re-render), and the set is as it was", (("set", "intro") in p.log, "song" in str(p.log), amiga_stub.set), (False, False, "ingame"))
p.log.clear()
p.rest_end()
expect("... and nothing to select back at the end", [x for x in p.log if isinstance(x, tuple)], [])

# camp.py wraps the rest
import inspect
import camp
src = inspect.getsource(camp.Camp.rest_party)
expect("camp.rest_party ends the rest's audio however it ends", "finally" in src and "audio.rest_end()" in src, True)
print("FAILS:", fails)
sys.exit(1 if fails else 0)
