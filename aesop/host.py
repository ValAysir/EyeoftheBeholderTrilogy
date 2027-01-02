# Eye of the Beholder clone in Python
# Copyright (C) 2026 The EOB Python clone authors
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.


"""
aesop.host - EOB3 in our window (EOB3 step E3-2): the seam between AESOP's
scripts and pygame. As in DOS, the scripts own the main loop; whenever they
wait (dispatch_event, peek_event, getkey) the runtime calls Host.pump(), which
turns window input into AESOP events (pointer in 320x200 pixels; keys as
BIOS codes), keeps the heartbeat (ms >> 5), presents the screen through the
palette at 30 frames a second, scaled by our Display (window or full screen,
F11), and sleeps while there's nothing to do.

    python eob.py --eob3 [EOB3 folder]

run() is the DOS program chain: EOB3 booted in the mode the scripts poked
(cell 1264); launch() of cine.exe / chgen.exe comes back here as Relaunch.
Until those exist (E3-7 intro, E3-6 party) the chain goes back to the title
menu. input_script feeds recorded input instead of the window's: a list of
(frame, ("move", x, y) | ("click", x, y) | ("key", code) | ("close",)).
"""
from __future__ import annotations

import threading
import contextlib
import time
from pathlib import Path

import eob3_pad

FPS = 30
VORTEX_FRAMES = 2 * FPS                        # (the cone of cold's: about 1.2 seconds; never longer than this)
CAMP_OBJECTS, MENU_OBJECTS = (2000, 2012), (2000, 2080)      # (where the scripts' camp and menus are made)
CAMP_SPOTS = [(1, 3), (174, 3), (174, 34), (1, 62), (174, 63), (1, 117), (60, 118), (120, 118), (174, 92), (174, 117),
              (2, 90), (173, 48)]                            # (of the camp's page: where no line is printed)
KEYS = {"up": 0x4800, "down": 0x5000, "left": 0x4B00, "right": 0x4D00, "home": 0x4700,
        "page up": 0x4900}
# (E3-3) in the dungeon these letters move (Thirdeye pumpHost): forward, back, sidestep
# left/right, turn left/right; with a menu or dialog up they're typed as letters
DUNGEON_KEYS = {"w": 0x4800, "s": 0x5000, "a": 0x4B00, "d": 0x4D00, "q": 0x4700, "e": 0x4900}
MOVE_CODES = set(DUNGEON_KEYS.values()) | {0x4800, 0x5000, 0x4B00, 0x4D00, 0x4700, 0x4900}


def key_code(name, in_menu: bool) -> int:
    """A key (pygame's name, or a code) as the scripts want it."""
    if isinstance(name, int):
        return name
    name = name.lower()
    if name in KEYS:
        return KEYS[name]
    if name == "c":
        return 0x63
    if not in_menu and name in DUNGEON_KEYS:
        return DUNGEON_KEYS[name]
    if len(name) == 1:
        return ord(name)
    return {"return": 13, "enter": 13, "escape": 27, "space": 32, "backspace": 8, "tab": 9}.get(name, 0)


def widen(mono, channels: int):
    """Mono 16-bit samples repeated for each of the mixer's channels (1, 2, 4, 6...)."""
    import array
    if channels <= 1:
        return mono
    out = array.array("h", bytes(len(mono) * 2 * channels))
    for k in range(channels):
        out[k::channels] = mono
    return out


class Host:
    def __init__(self, window=None, fullscreen: bool = False, input_script=None, scaling: str = "sharp",
                 layout: str = "original", fullscreen_size=None, aspect: bool = False, map_panel=False) -> None:
        import pygame
        import display
        self.pg = pygame
        pygame.init()
        self.display = display.Display(fullscreen=fullscreen, window_size=window, scaling=scaling,
                                       fullscreen_size=fullscreen_size,       # (E3-8c) the launcher's Size, 4:3
                                       aspect=bool(aspect) and layout not in ("wide", "wide_16_9"))
        self.display.install()
        import renderer
        self.map_panel = map_panel if layout == "original" else False   # (step 109) True: the whole level,
        extra = renderer.PANEL_W + 24 if self.map_panel else 0         #  "auto": walked; beside the game
        self.scale = max(1, self.display.scale_for(extra))
        self.game_size = (320 * self.scale, 200 * self.scale)          # (the game's part of the canvas, left)
        self.panel_w = extra * self.scale // 3                         # (EOB1/2's: renderer._panel_w)
        self.classic_size = (self.game_size[0] + self.panel_w, self.game_size[1])
        self.wide = None                       # (E3-8b) aesop.wide.WideView in the wide layout
        self.mode_size = self.classic_size
        if layout in ("wide", "wide_16_9"):
            import paths
            import widescreen
            from aesop.wide import WideView
            aspect = "16:9" if layout == "wide_16_9" else "16:10"
            self.mode_size = display.fit(widescreen.screen_size(aspect), self.display.target_size(), "smooth")[2:]
            self.wide = WideView(pygame, self.mode_size, aspect, scaling, paths.hires_dirs(None, "eob3"))
        self.hires = None                      # (E3-8c) View → Enhanced: an aesop.hires.Composer
        self.gambit_target = None              # (E3-8d) a gambit's spell: the box to answer "on which character?"
        self.gambit_queue: list = []           # (E3-8d) (frame due, inputs): a gambit's clicks (eating)
        self.gambit_state: dict = {}           # (E3-8d) PC object -> {"list", "on", "rest"}
        self.gambits_page = False              # (E3-8d) the gambits page open
        self.dungeon_depth = None              # (E3-8d) the scripts' depth in the dungeon's own loop
        self.page_sheet = None                 # (E3-8d) the gambits page's state (gambits3.Sheet3)
        self.starting_spells = False           # (a party just made or summoned: its first spells, to give)
        self.new_faces = None                  # (our addition) the made or summoned four's (portrait, letter), to give
        self.face_alts: dict = {}              # ... object -> [portrait, letter]: who has an extra portrait (38b)
        self._faces3_on = None
        self.graphics = "original"             # (the View setting: run() sets it)
        self.summon_gambits = None             # (E3-8d) the summoned heroes' EOB2 gambits, to give
        self.save_dir = None
        from aesop import saves3
        self.saves3 = saves3.Saves3(self)      # (our addition) quick save, autosave
        from aesop import thrown3
        self.thrown = thrown3.Thrown(self)     # (our addition) thrown items come back
        self.bench: list = []                  # (our addition) who waits while six go on (aesop.organise3)
        self._organise_on = None
        self.eob2_npc_faces = False            # (run(): its portraits 44-49 are EOB2's joined characters)
        self.freed3: list = []                 # (rules3) stuck buttons and levers paid for: [level, object]
        from aesop import rest3
        self.rest = rest3.Rest3(self)          # (our addition) Rest Until Healed
        from aesop import camp3
        self._mouse_seen = None
        from aesop import log3
        self.log3 = log3.Log3(self)            # (our addition) the combat log
        self.look = None                       # (our addition) the item looked at: (what, its lines)
        self._dpt_on = None
        self.status: dict = {}                 # (our addition) the portraits' icons: box -> names (aesop.status3)
        self.unseen_since = None               # (our fix) a gambit's act under way: the frame it began
        self._chat_clear = (-9, False)         # (our fix) the frame the chat box was last let show, and was it
        self.camp = camp3.Camp3(self)          # (our addition) the camp's menu in pages
        self.god = False
        self.smooth_moves = False
        from aesop import journal3
        self.journal = journal3.Journal3(self)     # (our addition) the journal
        from aesop import hits3
        self.hits = hits3.Hits3(self)              # (our addition) slashes, and the damage on the monsters (hitfx)
        from aesop import flash3
        self.flash = flash3.Flash(self)            # (our fix) a hurt monster's flash
        self.resting = False                   # (a rest: its music, no sound effects)
        self._page_swallow = False
        self._page_open_on = None
        self._gambit_ms = 0
        self.wide_state = None                 # (the layout's state as last drawn: clicks map through it)
        self.mouse_pos = None                  # (the window's mouse, for the wide pointer)
        self.canvas = pygame.display.set_mode(self.mode_size)
        pygame.display.set_caption("Eye of the Beholder III")
        self.frame_surface = pygame.Surface((320, 200), depth=8)
        self.script = sorted(input_script or [], key=lambda e: e[0])
        self.runtime = None
        self.vm = None
        self.frames = 0
        self.positions: list[tuple] = []        # (frame, level, x, y, facing) when it changes
        self.redraws: list[tuple[int, float]] = []   # (ops, CPU ms) from a move key to the next present
        self.keys_posted: list[tuple[int, int]] = []  # (frame, code) as sent to the scripts
        self._measure = None
        self.ops_per_frame: list[int] = []
        self.relaunches: list[str] = []
        self.last_frame = bytearray(320 * 200)
        self.last_palette = [(0, 0, 0)] * 256
        from aesop.wide import MessageLog
        self.messages = MessageLog()
        self.chat = None                       # (step 106) (party box, quote, ms left): the chat box
        from aesop import automap3
        self.walked = automap3.Walked()        # (step 109) the automap's squares walked, per level
        self.map_todo: set = set()             # (our addition) ... the squares with something left to do
        self._map_things = (None, 0, {})       # ... (level, frame read, {block: DOOR | ITEM})
        self._chat_seen = ""                   # ... the line last shown
        self._chat_box = None                  # ... an aesop.chat3.ChatBox, once drawn
        self._faces: dict = {}                 # ... party box -> its portrait as last seen (a surface)
        self.names: dict[int, str] = {}        # (pad swap) party box -> the name printed in it
        self.swap_first = None                 # ... the box whose name was right-clicked first
        self._ops_mark = 0
        self._next = time.monotonic() + 1 / FPS
        self._release_at = None
        self._start = time.monotonic()
        self._left = self._right = False
        pygame.mouse.set_visible(False)        # (step 111: shown while EOB3's arrow is the pointer)
        self._init_sound()
        self._init_pad()

    # ---- sound (E3-5) ----
    def _init_sound(self) -> None:
        """The mixer as our EOB1/2 audio sets it up; effects on voices 0-3, music on 4.
        No device (or sound off in our settings): silence."""
        self.mixer_ok = False
        self._effect_cache: dict[int, object] = {}
        self.timbres = None
        self.music_cue = None
        self._music_thread = None
        self._music_stop = None
        self._told_no_timbres = False
        try:
            import settings
            prefs = settings.load()
        except Exception:                          # noqa: BLE001 (no settings: defaults)
            prefs = {}
        self.sound_off = prefs.get("sound") == "off"
        self.music_volume = int(prefs.get("music_volume", 100))
        self.combat_log = bool(prefs.get("combat_log", True))
        import hitfx
        hitfx.ENABLED = bool(prefs.get("hit_effects", False))
        self.tunes_on, self.effects_on = bool(prefs.get("tunes", True)), bool(prefs.get("effects", True))
        self.music_percent = self.music_volume if self.tunes_on else 0       # (what's heard: 0, tunes off)
        if self.sound_off:
            return
        pg = self.pg
        try:
            if not pg.mixer.get_init():
                pg.mixer.init(44100, -16, 2, 1024)
            self.mix_rate, _fmt, self.mix_channels = pg.mixer.get_init()
            pg.mixer.set_num_channels(max(8, pg.mixer.get_num_channels()))
            pg.mixer.set_reserved(5)
            self.voices = [pg.mixer.Channel(i) for i in range(4)]
            self.music_voice = pg.mixer.Channel(4)
            self.mixer_ok = True
        except Exception as exc:                    # noqa: BLE001 (no audio device: silence)
            print(f"[eob3] no sound ({exc})")

    @property
    def tracks(self):
        """(our addition) The music files (aesop.tracks3): with the enhanced graphics only."""
        if getattr(self, "_tracks", None) is None:
            import paths
            from aesop import tracks3
            dirs = [Path(d) for d in paths.hires_dirs(None, "eob3")] if self.hires is not None else []
            self._tracks = tracks3.Tracks(self, dirs)
        return self._tracks

    def set_sound(self, tunes: bool, effects: bool) -> None:
        """(our addition) The camp's Preferences: the music, the sound effects."""
        self.tunes_on, self.effects_on = bool(tunes), bool(effects)
        self.set_volume(self.music_volume)

    def set_volume(self, percent: int) -> None:
        self.music_volume = percent
        self.music_percent = percent if self.tunes_on else 0
        if not self.mixer_ok:
            return
        if self.music_percent <= 0:
            self.stop_music()
            self.tracks.stop()
        else:
            self.tracks.box.set_volume(percent / 100)

    def set_god(self, on: bool) -> None:
        """(our addition) God mode, from the launcher or the camp's Preferences, for this run."""
        from aesop import god as god_mode
        rt = self.runtime
        self.god = bool(on)
        god_mode.uninstall(self.vm, rt.objects)
        if on:
            god_mode.install(self.vm, rt.objects)

    def rest_begin(self) -> None:
        """(our addition, as EOB1/2's audio.rest_begin) A rest: no sound effects, and the camp's
        music - the enhanced graphics' music file (EOB3's own, else EOB1's or EOB2's), else the
        character creation theme."""
        from aesop import tracks3
        self.resting = True
        if not self.mixer_ok:
            return
        for v in self.voices:
            v.stop()
        if self.music_percent <= 0:
            return
        self.stop_music()
        if self.tracks.play(tracks3.CAMP):
            return
        self.tracks.hold(True)
        theme = self._resource("CHGEA")
        if theme is not None:
            self.play_music(theme, -1)

    def rest_end(self) -> None:
        self.resting = False                       # (the level's track comes back by itself: tracks3.tick)
        self.stop_music()
        if self.mixer_ok and self.tracks.box.playing is not None \
                and self.tracks.box.playing == self.tracks.cues.get("camp"):
            self.tracks.stop()

    def play_effect(self, clip: bytes, index: int = -1) -> None:
        if not self.mixer_ok or not clip or self.resting or not self.effects_on:
            return
        from aesop.sound import to_pcm16, CLIP_RATE
        key = hash(clip)
        snd = self._effect_cache.get(key)
        if snd is None:
            snd = self.pg.mixer.Sound(buffer=to_pcm16(clip, CLIP_RATE, self.mix_rate, self.mix_channels))
            self._effect_cache[key] = snd
        for v in self.voices:
            if not v.get_busy():
                v.play(snd)
                return                                  # all 4 busy: dropped, as the original

    def load_timbres(self, folder) -> None:
        """AIL's timbre library for the AdLib music: STDPATCH.AD in the game's folder."""
        from aesop.miles_adlib import Timbres, TimbreError
        self.timbres = None
        try:
            for f in Path(folder).iterdir():
                if f.name.upper() == "STDPATCH.AD":
                    self.timbres = Timbres(f.read_bytes())
                    break
        except (OSError, TimbreError) as err:
            print(f"[eob3] no music timbres ({err})")

    def play_music(self, data: bytes, num: int = -1) -> None:
        """A cue, rendered a little ahead on a thread into the music voice; a new cue replaces
        the playing one."""
        self.stop_music()
        if not self.mixer_ok or self.music_percent <= 0:
            return
        if self.timbres is None:
            if not self._told_no_timbres:
                print("[eob3] no STDPATCH.AD in the EOB3 folder: no music")
                self._told_no_timbres = True
            return
        from aesop.music import Stream
        try:
            stream = Stream(data, self.timbres, self.mix_rate, self.music_percent)
        except Exception as err:                   # noqa: BLE001 (a damaged cue: silence)
            print(f"[eob3] music cue {num}: {err}")
            return
        stop = threading.Event()
        self._music_stop = stop
        self.music_cue = num
        t = threading.Thread(target=self._music_run, args=(stream, stop), daemon=True)
        self._music_thread = t
        t.start()

    def _music_run(self, stream, stop) -> None:
        import array
        voice, pg, channels = self.music_voice, self.pg, self.mix_channels
        chunk = self.mix_rate // 4
        started = False
        while not stop.is_set():
            if started and voice.get_queue() is not None:
                time.sleep(0.02)
                continue
            mono = stream.render(chunk)
            if not mono:
                break
            mono = widen(mono, channels)
            snd = pg.mixer.Sound(buffer=mono.tobytes())
            if stop.is_set():
                break
            if not started or not voice.get_busy():
                voice.play(snd)
                started = True
            else:
                voice.queue(snd)

    def stop_music(self) -> None:
        if self._music_stop is not None:
            self._music_stop.set()
        if self._music_thread is not None:
            self._music_thread.join(timeout=1.0)
        self._music_thread = self._music_stop = None
        self.music_cue = None
        if self.mixer_ok:
            self.music_voice.stop()

    def music_playing(self) -> bool:
        return bool(self.mixer_ok and self.music_voice.get_busy())

    def voices_busy(self) -> int:
        return sum(1 for v in self.voices if v.get_busy()) if self.mixer_ok else 0

    # ---- (E3-6) the party: our EOB2 character creation, Summon's EOB2 saves ----
    NO_EOB2 = "[eob3] {} needs Eye of the Beholder II's folder (choose it in the launcher)"
    eye_res = None                  # this game's EYE.RES (run() sets it)
    created_party: bytes | None = None

    def eob2_folder(self) -> str | None:
        try:
            import launcher
            import settings
            return launcher.find_data_dir(settings.data_dir_for(settings.load(), "eob2"), "eob2")
        except Exception:                      # noqa: BLE001 (no settings: no EOB2 folder)
            return None

    @contextlib.contextmanager
    def _eob2_screens(self):
        """(our addition) EOB2's screens (character creation, choosing a save and who comes) as EOB1/2 show them: in
        the enhanced graphics from the redrawn pictures - hires/eob3's first, then eob2's and common's - with the
        extra portraits (portrait38b) on offer; the original's otherwise."""
        import hires as pictures
        import hud as H
        import renderer as R
        E = R.EnhancedRenderer
        was = R.GRAPHICS, E.HIRES_DIRS, pictures.ORIGINAL_VIEW, H.PORTRAIT_VARIANTS
        on = self.graphics in ("enhanced", "enhanced_smooth", "enhanced_ui")
        R.GRAPHICS = self.graphics if on else "original"
        H.PORTRAIT_VARIANTS = {}
        if on:
            import paths
            disc = H.segacd_face_folder()              # (Portraits: Sega CD) searched first
            three, two = paths.hires_dirs(None, "eob3"), paths.hires_dirs(None, "eob2")
            E.HIRES_DIRS = tuple(([disc] if disc else []) + three[:1] + two)
            if H.FACE_STYLE == "enhanced":
                H.PORTRAIT_VARIANTS = H.find_portrait_variants(pictures.Pack(E.HIRES_DIRS).files)
        try:
            with self._classic():
                yield
        finally:
            R.GRAPHICS, E.HIRES_DIRS, pictures.ORIGINAL_VIEW, H.PORTRAIT_VARIANTS = was
            if on and self.wide is None:               # (they had the window at their own size)
                self.canvas = self.pg.display.set_mode(self.mode_size)

    def _eob2_side(self, eob2):
        """EOB2's tables, colours and screen graphics (with EOB3's faces) for its screens."""
        import eob3_faces
        import games
        import hud as H
        games.select("eob2")
        H.apply_colours()
        eob3_faces.EYE_RES = self.eye_res
        return H.load_hud_graphics(eob2)

    def create_party(self) -> bytes | None:
        """"Gather a New Party": EOB2's character creation in this window, EOB3's CHGE theme
        playing; four characters at level 11 -> the party file (eob3_party). None: Esc, or no
        EOB2 folder. Closing the window ends the game (Quit)."""
        eob2 = self.eob2_folder()
        if not eob2:
            print(self.NO_EOB2.format("Gather a New Party"))
            return None
        import random
        import chargen
        import eob3_party
        from aesop.runtime import Quit
        hud = self._eob2_side(eob2)
        theme = self._resource("CHGEA")
        if not self.tracks.play("chargen") and theme is not None:      # (our addition: its music file)
            self.play_music(theme, -1)
        try:
            with self._eob2_screens():
                made = chargen.run(self.canvas, self.pg.time.Clock(), eob2, hud, self.scale,
                                   song=False, start_level=eob3_party.START_LEVEL,
                                   experience=eob3_party.eob3_experience)
        finally:
            self.stop_music()
            self.tracks.stop()
        if made is False:
            raise Quit()
        if not made:
            return None
        party = list(made[:4])
        self.new_faces = [(c.portrait, getattr(c, "portrait_alt", "")) for c in party]
        items = eob3_party.new_party_items(party, eob2, random.Random())
        return eob3_party.party_file(party, items, "NEW PARTY")

    def pick_eob2_save(self) -> bytes | None:
        """"Summon the Heroes of Darkmoon": an EOB2 save picked from ours and the EOB2
        folder's (eob3_party.eob2_sources). None: cancelled, or no EOB2 folder."""
        eob2 = self.eob2_folder()
        if not eob2:
            print(self.NO_EOB2.format("Summon the Heroes of Darkmoon"))
            return None
        import eob3_party
        import transfer
        from menus import main_menu_background
        from aesop.runtime import Quit
        hud = self._eob2_side(eob2)
        with self._eob2_screens():
            got = transfer.choose_save(self.canvas, self.pg.time.Clock(), hud,
                                       main_menu_background(eob2)[1], self.scale, eob3_party.eob2_sources(None, eob2))
        if got is False:
            raise Quit()
        if not got:
            return None
        return self.summon_from(got, hud, main_menu_background(eob2)[1])

    def summon_from(self, got: bytes, hud, palette) -> bytes | None:
        """(our addition) More than four in the save: EOB2's choose-four screen. Returns the
        save with the four chosen, their gambits kept for the game; None: cancelled."""
        import eob3_party
        import transfer
        from aesop.runtime import Quit
        extras = getattr(got, "extras", None) or {}
        selection = 0x3F
        if eob3_party.present_count(got) > 4:
            with self._eob2_screens():
                selection = transfer.choose_four(self.canvas, self.pg.time.Clock(), hud, palette, self.scale,
                                                 eob3_party.summon_party(got, extras))
            if selection is False:
                raise Quit()
            if not selection:
                return None
        data, gambits = eob3_party.keep_only(got, selection, extras)
        self.summon_gambits = gambits if any(gambits) else None     # (E3-8d) given once in the game
        self.new_faces = eob3_party.chosen_faces(data, extras)      # (our addition) ... and their extra portraits
        return data

    def transfer_file(self, name: str) -> bytes | None:
        """The party file the scripts open: CREATE.SAV (made by create_party before the
        relaunch) or TRANSFER.SAV (picked now)."""
        data = self.created_party if name == "CREATE.SAV" else \
            self.pick_eob2_save() if name == "TRANSFER.SAV" else None
        self.starting_spells = bool(data)
        return data

    def _resource(self, name: str) -> bytes | None:
        res = getattr(self.runtime, "res", None)
        num = res.find(name) if res is not None else None
        return res.entry(num).data if num is not None else None

    # ---- (E3-7) the films ----
    films: list = []
    film_frames: list = []
    film_music_stopped: list = []
    SKIP_EVENTS = ("KEYDOWN", "MOUSEBUTTONDOWN", "JOYBUTTONDOWN", "CONTROLLERBUTTONDOWN")

    def film_folder(self):
        return self.eye_res.parent if self.eye_res is not None else None

    @contextlib.contextmanager
    def standing_still(self):
        """(our addition) A screen of ours over the running game: its clock stands meanwhile, and nothing that was
        held when it came up is held after."""
        t0 = time.monotonic()
        try:
            yield
        finally:
            gone = time.monotonic() - t0
            self._start += gone
            self._next += gone
            self._left = self._right = False
            self.pad.release_all()
            self.pad_map.pressed = False
            self.runtime.screen.dirty = True

    @contextlib.contextmanager
    def _classic(self):
        """(E3-8b) Our EOB2 screens and the films draw at 320x200 x scale: the wide layout's
        canvas swapped for that while they run."""
        if self.wide is None:
            yield
            return
        self.mode_size = self.classic_size
        self.canvas = self.pg.display.set_mode(self.classic_size)
        try:
            yield
        finally:
            self.mode_size = self.wide.size
            self.canvas = self.pg.display.set_mode(self.mode_size)
            if getattr(self.runtime, "screen", None) is not None:
                self.runtime.screen.dirty = True

    def play_film(self, name: str) -> None:
        """A film the scripts launched (cine.exe NAME.GFF): the player's video when Movies is
        Enhanced and there is one, else the film itself (aesop/cine.py) on our canvas with
        its song; a key, click or pad button after its first frame skips it; a closed window
        ends the game (Quit); a missing or damaged film: a log line and back."""
        from aesop.runtime import Quit
        self.films = self.films + [name]
        self.film_frames = self.film_frames + [0]
        self.film_music_stopped = self.film_music_stopped + [self.music_cue is not None]
        self.stop_music()
        self.tracks.stop()
        self.pg.mouse.set_visible(False)            # (step 111 review: no system pointer over a film)
        self._system_pointer = False
        try:
            with self._classic():
                self._play_film(name)
        finally:
            self._left = self._right = False       # (a release the film took isn't still "held")

    def _play_film(self, name: str) -> None:
        from aesop.runtime import Quit
        if self._enhanced_movie(name):
            return
        from aesop.cine import Film, open_film
        gff = open_film(self.film_folder(), name) if self.film_folder() else None
        if gff is None:
            return
        film = Film(gff)
        pg = self.pg
        songs, step = 0, 1000 / FPS
        if not self.script:
            pg.event.get()                         # (the click that chose the film doesn't skip it)
        last = time.monotonic()
        try:
            while not film.finished:
                if self.script:
                    self._film_script(film)
                    dt = step
                else:
                    now = time.monotonic()
                    wait = last + step / 1000 - now
                    if wait > 0:
                        time.sleep(wait)
                    now = time.monotonic()
                    dt, last = (now - last) * 1000, now
                    for e in pg.event.get():
                        if e.type == pg.QUIT:
                            raise Quit("window closed")
                        if self.film_frames[-1] > 0 and pg.event.event_name(e.type).upper() in self.SKIP_EVENTS:
                            film.skip()
                film.advance(dt)
                if film.songs_started != songs and film.song:
                    songs = film.songs_started
                    self.play_music(film.song, -2)
                self._show_film(film)
                self.frames += 1
                self.film_frames[-1] += 1
        finally:
            self.stop_music()

    def _film_script(self, film) -> None:
        """Under an input script: its actions due now - a key or click skips, close quits."""
        from aesop.runtime import Quit
        while self.script and self.script[0][0] <= self.frames:
            _, action = self.script.pop(0)
            if action[0] == "close":
                raise Quit("window closed (script)")
            if action[0] in ("key", "click", "rclick", "text") and self.film_frames[-1] > 0:
                film.skip()

    def _show_film(self, film) -> None:
        pg = self.pg
        surf = self.frame_surface
        surf.set_palette(film.palette)
        surf.get_buffer().write(bytes(film.screen))
        frame = surf.convert() if self.canvas.get_bitsize() != 8 else surf
        if self.scale == 1:
            self.canvas.blit(frame, (0, 0))
        else:
            pg.transform.scale(frame, self.game_size, self.canvas.subsurface((0, 0) + self.game_size))
        pg.display.flip()
        self.last_frame = bytearray(film.screen)
        self.last_palette = list(film.palette)

    def _enhanced_movie(self, name: str) -> bool:
        """Movies "enhanced" and hires/eob3/video/<Intro|Dark|Lich|Finale> there and playable:
        played (True); else False and the original plays."""
        try:
            import settings
            if settings.load().get("movies") not in ("enhanced", "enhanced_segacd"):
                return False
            import movies
            import paths
            path = movies.find(paths.hires_dirs(None, "eob3"), Path(name).stem.capitalize())
        except Exception:                          # noqa: BLE001 (no settings/movies: the original)
            return False
        if path is None:
            return False
        try:
            got = movies.play(self.pg.time.Clock(), path, muted=getattr(self, "sound_off", False))
        finally:                                   # (the movie set its own mode: ours again)
            self.canvas = self.pg.display.set_mode(self.mode_size)
            if getattr(self.runtime, "screen", None) is not None:
                self.runtime.screen.dirty = True
        if got is False:
            from aesop.runtime import Quit
            raise Quit("window closed")
        return got is not None

    def bind(self, runtime, vm) -> None:
        self.runtime, self.vm = runtime, vm
        self._ops_mark = vm.ops
        runtime.on_saved = self._saved
        runtime.on_restored = self._restored                   # (E3-8c) the launcher's Continue
        runtime.screen.on_print = self._on_print         # (E3-8b) the message strip's history; names
        if self.hires is not None:                       # (E3-8c) View → Enhanced
            from aesop import hires
            hires.track(runtime.screen, self.hires.reps)

    def use_replacements(self, res, dirs, smooth: bool = False, original_view: bool = False,
                         faces: bool = True) -> bool:
        """(E3-8c) View → Enhanced: EOB3's pictures replaced where `dirs` hold one (none: off,
        nothing extra runs). True when there are any."""
        from aesop import hires
        reps = hires.Replacements(res, dirs, smooth)
        reps.original_view = original_view       # (Enhanced UI: the 3D view's pictures the original's)
        reps.faces = faces                       # (Portraits: Original)
        if not reps.active:
            self.hires = None
            return False
        self.hires = hires.Composer(self.pg, reps)
        if self.wide is not None:
            self.wide.hires = self.hires
        return True

    # ---- input ----
    def _script_due(self) -> None:
        ev = self.runtime.events
        if self._release_at is not None and self.frames >= self._release_at:
            ev.mouse_button(False, False)
            self._left = self._right = False
            self._release_at = None
        while self.script and self.script[0][0] <= self.frames:
            _, action = self.script.pop(0)
            kind = action[0]
            if kind == "pad":                        # (E3-8a) pad input, as a controller's
                self._pad_script(action)
            elif kind in ("wmove", "wclick"):          # (E3-8b) the window's mouse, as a player's
                self._window_mouse("move", (action[1], action[2]))
                if kind == "wclick":
                    self._window_mouse("down", (action[1], action[2]), 1)
                    self._release_at = self.frames + 2
            elif kind == "move":
                if self._pad_visible:
                    self._pad_visible = False
                    self.runtime.screen.dirty = True
                ev.mouse_move(action[1], action[2])
            elif kind == "rclick":                   # (E3-5) the right button: attack
                self._right_down((action[1], action[2]))
                ev.mouse_move(action[1], action[2])
                ev.mouse_button(False, True)
                self._release_at = self.frames + 2
            elif kind == "click":
                ev.mouse_move(action[1], action[2])
                ev.mouse_button(True, False)
                self._left = True
                self._release_at = self.frames + 2
            elif kind == "key":
                if not (self.journal.key(action[1]) or self.camp.key(action[1]) or self.saves3.key(action[1])
                        or self._list_key(action[1])):
                    self._key(action[1])
            elif kind == "text":                     # (E3-4) typed characters, as given
                for ch in action[1]:
                    self.runtime.events.key_down(ord(ch))
            elif kind == "close":
                from aesop.runtime import Quit
                raise Quit("window closed (script)")

    def _window_input(self) -> None:
        from aesop.runtime import Quit
        pg, ev = self.pg, self.runtime.events
        for e in pg.event.get():
            if e.type == pg.QUIT:
                raise Quit("window closed")
            if self._pad_event(e):
                continue
            if e.type == getattr(pg, "MOUSEWHEEL", None) and self.journal.open:
                self.journal.key("up" if e.y > 0 else "down")
            elif e.type == pg.MOUSEMOTION:
                self._window_mouse("move", e.pos)
            elif e.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP) and e.button in (1, 3):
                self._window_mouse("down" if e.type == pg.MOUSEBUTTONDOWN else "up", e.pos, e.button)
            elif e.type == pg.KEYDOWN:
                if e.key == pg.K_F11 or (e.key == pg.K_RETURN and e.mod & pg.KMOD_ALT):
                    self.display.toggle_fullscreen()
                    continue
                name = pg.key.name(e.key)
                if self.journal.key(name) or self.camp.key(name):
                    continue                           # (our addition: its page takes them all)
                if self.saves3.key(name) or self._list_key(name):
                    continue                           # (our addition: F5, F8; QUICK / AUTO in the list)
                uni = getattr(e, "unicode", "") or ""
                if len(uni) == 1 and 32 <= ord(uni) < 127 and self._in_menu():
                    self.runtime.events.key_down(ord(uni))    # (E3-4) typed: case, digits, punctuation
                    continue
                if name in ("keypad enter", "enter"):
                    name = "return"
                if len(name) == 1 or name in KEYS or name in ("return", "escape", "space", "backspace", "tab"):
                    self._key(name)
                elif 0 < e.key < 0x80:
                    self._key(e.key)

    def _list_key(self, name: str) -> bool:
        """A key for the Restore list's QUICK / AUTO (aesop.saves3)?"""
        way = {"return": "enter", "enter": "enter", "keypad enter": "enter"}.get(name, name)
        return way in ("left", "right", "up", "down", "enter") and self.saves3.step(way)

    def _in_menu(self) -> bool:
        from aesop.eye import ui_screen
        objects = getattr(self.runtime, "objects", None)
        return objects is None or ui_screen(objects) or self._party() is None

    def _party(self):
        """(level, x, y, facing) from the kernel at slot 0, or None outside the game."""
        objects = getattr(self.runtime, "objects", None)
        if objects is None or objects.class_of(0) != "kernel":
            return None
        k = objects.statics(0)
        return (k[246], k[243], k[244], k[245])

    def _key(self, name) -> None:
        in_menu = self._in_menu()
        code = key_code(name, in_menu)
        if not code:
            return
        self.runtime.events.key_down(code)
        self.keys_posted.append((self.frames, code))
        if code in MOVE_CODES and not in_menu and self._measure is None and self.vm is not None:
            self._measure = (self.vm.ops, time.process_time())

    # ---- (E3-8c) the launcher's start choices ----
    MENU_REGION = (78, 115, 248, 122)          # "Continue the Quest" listened to: the title menu
    RESTORE_REGION = (16, 10, 175, 119)        # the Restore Game list
    INTRODUCTION = (160, 110)
    CONTINUE = (160, 118)

    def _saved(self, slot: int) -> None:
        from aesop import savefiles
        from aesop.eye import SLOT_NAME_LEN
        i = slot - 1                            # (SAVEGAME.DIR's line i names slot i+1)
        raw = bytes(getattr(self.runtime, "slot_names", b"")[i * SLOT_NAME_LEN:(i + 1) * SLOT_NAME_LEN])
        name = raw.split(b"\0", 1)[0].decode("latin-1").rstrip("_ ")
        from aesop import saves3
        if slot in saves3.NAMES:                # (our own slots: not in EOB3's list)
            name = f"{saves3.NAMES[slot]} (level {self._party()[0]})"
        savefiles.note_saved(self.save_base, slot, name)
        if self.save_dir is not None:                   # (E3-8d) the gambits beside the slot
            savefiles.save_gambits(self.save_dir, slot, self.gambit_state)
            savefiles.save_automap(self.save_dir, slot, self.walked.to_json())   # (step 109)
            savefiles.save_returning(self.save_dir, slot, {**self.thrown.to_json(), "freed": self.freed3, "faces": self.face_alts,
                                                            "bench": self.bench})
            savefiles.save_journal(self.save_dir, slot, self.journal.data.to_json())

    def _restored(self, slot: int) -> None:
        """(E3-8d) A slot's party back: its gambits (none for a new game or an old save)."""
        from aesop import savefiles
        self.gambit_state = {}
        from aesop import automap3
        self.walked = automap3.Walked()            # (step 109) the slot's walked squares, else none
        self._map_things = (None, 0, {})
        self.saves3.restored()
        self.journal.restored(savefiles.load_journal(self.save_dir, slot)
                              if slot >= 1 and self.save_dir is not None else {})
        kept = savefiles.load_returning(self.save_dir, slot) if slot >= 1 and self.save_dir is not None else {}
        freed = kept.pop("freed", None)
        self.freed3 = [v for v in freed if isinstance(v, list)] if isinstance(freed, list) else []
        from aesop import faces3
        self.face_alts = faces3.from_json(kept.pop("faces", None))
        bench = kept.pop("bench", None)
        self.bench = [o for o in bench if isinstance(o, int)] if isinstance(bench, list) else []
        self.thrown.restore(kept)
        if slot >= 1 and self.save_dir is not None:
            self.walked = automap3.Walked.from_json(savefiles.load_automap(self.save_dir, slot))
            for obj, st in savefiles.load_gambits(self.save_dir, slot).items():
                self.gambit_state[obj] = {"list": st["list"], "on": st["on"], "rest": 0}

    def before_load(self) -> None:
        """(our addition) The game being left for a quick save or autosave: nothing of it goes on."""
        self.stop_music()
        if self.mixer_ok:
            for v in self.voices:
                v.stop()
        self.resting = False
        self.gambit_queue = []
        self.gambit_target = None
        self.gambits_page, self.page_sheet, self._page_open_on = False, None, None
        self.chat = None
        self.swap_first = None
        self.names = {}
        self.summon_gambits, self.starting_spells, self.new_faces = None, False, None
        self.start_steps = []
        self._left = self._right = False
        self._release_at = None
        self.dungeon_depth = None
        self._hp_seen = {}
        self.pad_map.pressed = False
        self.pad_map.swap, self.pad_map.swap_first = False, None

    def plan_start(self, start: str, slot: int | None = None) -> None:
        """Clicks EOB3's own menus get, each once its screen is listening: intro → the
        Introduction item; quick / last → Continue the Quest, then the slot; original →
        Continue the Quest (the player picks)."""
        steps = []
        if start == "intro":
            steps = [(self.MENU_REGION, self.INTRODUCTION)]
        elif start in ("quick", "last") and slot:
            steps = [(self.MENU_REGION, self.CONTINUE), (self.RESTORE_REGION, (60, 21 + 7 * (slot - 1)))]
        elif start == "original":
            steps = [(self.MENU_REGION, self.CONTINUE)]
        self.start_steps = steps

    START_GAP = 8                              # frames between one click and the next

    def _start_tick(self) -> None:
        steps = getattr(self, "start_steps", None)
        if not steps or self.runtime is None:
            return
        if self.frames - getattr(self, "_start_last", -99) < self.START_GAP:
            return
        region, at = steps[0]
        live = self.runtime.events.live_regions()
        menu_up = self.MENU_REGION in live
        if region in live and (region == self.MENU_REGION or not menu_up):   # (the list: once the menu's gone)
            steps.pop(0)
            self._start_last = self.frames
            self._pad_do([("click", at[0], at[1], "left")])

    def _on_print(self, rect, text: str) -> None:
        """Every print: the message strip's history; the names in the party boxes; and EOB3's
        own swap - its "Swapping. . ." in a box is the first pick (logged), that box's name
        printed again means it let go (the same name again, a restore, a new game)."""
        self.messages.add(rect, text)
        if "\n" in text:
            self._chat_seen = ""                   # (a new line: the same words may come again)
        self._chat_check()
        import eob3_pad
        x0, y0, x1, y1 = rect
        if y1 - y0 > 8 or not text.strip():
            return
        for i, (a, b, c, d) in enumerate(eob3_pad.NAMES):
            if a <= x0 <= c and b <= y0 <= d:
                if text.startswith("Swapping"):
                    if self.swap_first != i and i in self.names:
                        self.swap_first = i
                        self._log(f"Swapping {self.names[i]}...")
                else:
                    self.names[i] = text.strip()
                    if self.swap_first == i:
                        self.swap_first = None
                return

    # ---- (step 106) the chat box ----
    def _chat_check(self) -> None:
        """A party member's line just printed: the chat box (a new line replaces the last)."""
        line = self.messages.current.strip()
        if not line or line == self._chat_seen or '"' not in line:
            return
        try:
            from aesop import party3
            names = {p.box: p.name for p in party3.party(self.runtime)}
        except Exception:                          # noqa: BLE001 (no party yet)
            return
        from aesop import chat3
        got = chat3.said(line, names)
        if got is not None:
            self._chat_seen = line
            self.chat = (got[0], got[1], chat3.CHAT_MS)
            self._chat_faces(force=True)
            self.runtime.screen.dirty = True        # (shown at the next frame, idle or not)

    def _chat_tick(self, ms: int) -> None:
        if self.frames % 30 == 0 and self.hires is not None:
            self._chat_faces(force=True)              # (the faces as shown, kept fresh: swaps, joins)
        if self.chat is not None:
            box, quote, left = self.chat
            self.chat = (box, quote, left - ms) if left > ms else None
            self.runtime.screen.dirty = True        # (each frame while it's up, and once gone: what
                                                    #  covers the view comes and goes on its own)

    def _chat_view_clear(self, mid_script: bool = False) -> bool:
        """Nothing over EOB3's view: the dungeon's loop, the playfield or the inventory up (it
        leaves the view), no menu, camp, film or the gambits page."""
        import eob3_pad
        if self._party() is None or self.gambits_page:
            return False
        if not mid_script and self.runtime.objects.depth != getattr(self, "dungeon_depth", None):
            return False                           # (mid_script: a frame EOB3 shows while drawing the view)
        slides = getattr(self, "slides", None)
        if slides is not None and slides.rec.covered:
            return False                           # (something drawn over the view since EOB3 last drew it:
                                                   #  the camp, a dialog - from the inventory too)
        live = set(self.runtime.events.live_regions())
        if eob3_pad.HEADER in live:
            return True
        return not self._in_menu() and any(r in live for r in eob3_pad.ARROWS)

    def _chat_faces(self, force: bool = False) -> None:
        """Each party box's portrait as shown now (kept: the inventory covers them)."""
        import eob3_pad
        live = set(self.runtime.events.live_regions())
        if eob3_pad.HEADER in live or self.hires is None:
            return
        scr = self.runtime.screen
        pg = self.pg
        from aesop import party3
        for p in party3.party(self.runtime):
            if p.box >= len(eob3_pad.PORTRAITS) or (not force and p.box in self._faces):
                continue
            x0, y0, x1, y1 = eob3_pad.PORTRAITS[p.box]
            w, h = x1 - x0 + 1, y1 - y0 + 1
            face, sharp = None, False
            own = scr.owner
            if own is not None:
                sid = own[((y0 + y1) // 2) * 320 + (x0 + x1) // 2]
                stamp = scr.stamps.get(sid)
                reps = self.hires.reps          # (step 110 review: a portrait's own redraw only - not the
                if (stamp is not None and reps.res.name(stamp[0]).startswith("Portrait")   # common box / backdrop)
                        and reps.has(stamp[0], stamp[1])):
                    face = self.hires.reps.picture(pg, stamp[0], stamp[1], (stamp[4] * 6, stamp[5] * 6), stamp[6])
            if face is None:
                rows = b"".join(bytes(scr.pixels[y * 320 + x0:y * 320 + x0 + w]) for y in range(y0, y0 + h))
                small = pg.image.frombytes(rows, (w, h), "P")      # (not the buffer: rows are padded)
                small.set_palette(scr.palette)
                face, sharp = small.convert(), True
            self._faces[p.box] = (face, sharp)

    # ---- (our addition, 2026-12-21) explosions: EOB3's do_dots, as EOB1/2's (magic.Explosion) ----
    def dots(self, x, y, scale, radius, count, step, aspect, colours) -> None:
        import random
        import magic
        max_y = magic._EXP_MAX_Y[max(0, min(scale, 3))]
        self.bursts = getattr(self, "bursts", [])[-7:]
        self.bursts.append(magic.burst(random.Random(), x, y, max(0, scale - 1), radius, count, step, aspect, colours,
                                       max_y, (0, 0, 175, 119)))

    def vortex(self, count, radius, step, disorder, colours) -> None:
        """(our addition) The cone of cold's vortex: EOB3's do_ice, as EOB1/2's (magic.Vortex). The script waits for
        it, as the original does: the cone strikes after."""
        import random
        import magic
        v = magic.Vortex(random.Random(), None, count, radius, step, disorder, colours)
        self.bursts = getattr(self, "bursts", [])[-7:] + [v]
        from aesop import acts3
        rt = self.runtime
        rt.objects.send(0, acts3.msg(rt, "draw view"), [0])       # (its script has just cleared the view)
        until = self.frames + VORTEX_FRAMES
        while v.alive and v in self.bursts and self.frames < until:
            self.pump()

    def _dots_tick(self, ms: int) -> None:
        bursts = getattr(self, "bursts", None)
        if not bursts:
            return
        for e in bursts:
            e.clock += ms
            while e.clock >= e.ms_per_step and e.alive:
                e.clock -= e.ms_per_step
                e.step()
        self.bursts = [] if self._party() is None or self._in_menu() else [e for e in bursts if e.alive]
        self.runtime.screen.dirty = True

    def _dots_draw(self, view) -> None:
        """The particles over the view (`view`: its canvas rectangle)."""
        for e in getattr(self, "bursts", None) or ():
            kx, ky = view[2] / 176, view[3] / 120
            for px, py, colour in e.pixels():
                self.canvas.fill(self.runtime.screen.palette[colour][:3],
                                 (view[0] + int(px * kx), view[1] + int(py * ky), max(1, int(kx + 0.99)), max(1, int(ky + 0.99))))

    def _chat_draw(self, view, k: float) -> None:
        """The chat box over the view (`view`: its canvas rectangle; `k`: canvas pixels a game pixel)."""
        if self.chat is None or self.hires is None:
            return
        # (our fix) EOB3 shows frames in the middle of its scripts, things half drawn: the box stays as it
        # was at the last frame of the dungeon's own loop - or it blinked with each step and blow
        if self.runtime.objects.depth == getattr(self, "dungeon_depth", None):
            self._chat_clear = self.frames, self._chat_view_clear()
        elif self._in_menu():
            return
        if not self._chat_clear[1] or self.frames - self._chat_clear[0] > 2:
            return
        from aesop import chat3
        if self._chat_box is None:
            self._chat_box = chat3.ChatBox(self.pg, self.hires.reps.pack, smooth=True)
        box, quote, _left = self.chat
        face, sharp = self._faces.get(box, (None, False))
        self._chat_box.draw(self.canvas, view, face, quote, k, sharp_face=sharp)

    # ---- (step 109) the automap ----
    def _map_tick(self) -> None:
        """The party's square walked (once a game is on: the party's in its boxes)."""
        if self._party() is None:
            return
        from aesop import party3
        try:
            lv, x, y, _f = party3.party_place(self.runtime)
        except Exception:                          # noqa: BLE001 (no kernel place yet)
            return
        if self.walked.mark(lv, x, y):
            self.runtime.screen.dirty = True

    def _map_view(self):
        """(the map, its things, the pose) to draw, or None before a level."""
        from aesop import automap3, party3
        if self._party() is None:
            return None
        m = automap3.read(self.runtime)
        if len(m) < 1024:
            return None
        pose = party3.party_place(self.runtime)
        lv, at, things = self._map_things
        if lv != pose[0] or self.frames - at >= 15:            # (the things read twice a second)
            things = automap3.things(self.runtime, pose[0])
            self._map_things = (pose[0], self.frames, things)
            from aesop import todo3
            try:
                self.map_todo = todo3.blocks(self.runtime, pose[0], m, things, self.walked, self.journal.data.events)
            except (KeyError, IndexError, TypeError):
                self.map_todo = set()                          # (a level still being set up)
        return m, things, pose

    def _map_draw_wide(self) -> None:
        """The wide layout's map box: the squares walked round the party, the facing's letter."""
        got = self._map_view()
        if got is None:
            return
        from aesop import automap3
        import widescreen as W
        m, things, pose = got
        k = self.wide.k
        x, y, w, h = self.wide._dst(W.MAP_BOX)
        pad = max(1, round(6 * k))
        inner = (x + pad, y + pad, w - 2 * pad, h - 2 * pad)
        automap3.draw(self.pg, self.canvas, inner, m, things, (self.walked, pose[0]), pose,
                      max(4, round(W.MAP_CELL * k)), todo=self.map_todo)
        ch = automap3.FACING_LETTERS[pose[3] & 3]
        size = max(8, round(8 * 7 * k))                # (EOB1/2's FONT8 at COMPASS_SCALE 7)
        pics = self.__dict__.setdefault("_map_letters", {})
        if (ch, size) not in pics:
            pack = self.hires.reps.pack if self.hires is not None else self._map_pack()
            pics[(ch, size)] = automap3.letter(self.pg, pack, ch, size)
        pic = pics[(ch, size)]
        if pic is None:
            font = self._map_font(size)
            pic = font.render(ch, True, (255, 255, 255)) if font is not None else None
        if pic is not None:
            self.canvas.blit(pic, (x + round(22 * k), y + round(16 * k)))

    def _map_pack(self):
        if "_map_pack_" not in self.__dict__:
            try:
                import hires
                import paths
                self._map_pack_ = hires.Pack(paths.hires_dirs(None, "eob3"), reserved=set())
            except Exception:                      # noqa: BLE001
                self._map_pack_ = None
        return self._map_pack_

    def _map_draw_panel(self) -> None:
        """The original layout's map panel (EOB1/2's: the map 21 squares across, drawn at 3x and
        sized with the game): the whole level (Map panel on) or where walked (auto)."""
        import renderer as R
        pg = self.pg
        gw, gh = self.game_size
        panel = pg.Surface((R.PANEL_W + 24, 600))
        panel.fill(R.BG)
        got = self._map_view()
        if got is not None:
            from aesop import automap3
            m, things, pose = got
            walked = (self.walked, pose[0]) if self.map_panel == "auto" else None
            automap3.draw(pg, panel, (12, 8, R.PANEL_W, R.PANEL_W), m, things, walked, pose, R.MAP_CELL,
                          todo=self.map_todo)
            pg.draw.rect(panel, R.EDGE, (11, 7, R.PANEL_W + 2, R.PANEL_W + 2), 1)
            font = self._map_font(18, plain=True)
            if font is not None:
                label = f"Level {pose[0]}  x={pose[1]} y={pose[2]}  facing {automap3.FACING_LETTERS[pose[3] & 3]}"
                panel.blit(font.render(label, True, R.TEXT), (12, R.PANEL_W + 16))
        k = self.scale / 3
        self.canvas.fill(R.BG, (gw, 0, self.panel_w, gh))
        self.canvas.blit(pg.transform.scale(panel, (int(panel.get_width() * k), int(panel.get_height() * k))), (gw, 0))

    def _map_font(self, px: int, plain: bool = False):
        fonts = self.__dict__.setdefault("_map_fonts", {})
        if plain:
            if ("plain", px) not in fonts:
                try:
                    self.pg.font.init()
                    fonts[("plain", px)] = self.pg.font.Font(None, px)
                except Exception:                  # noqa: BLE001
                    fonts[("plain", px)] = None
            return fonts[("plain", px)]
        if px not in fonts:
            path = None
            try:
                import hires
                pack = hires.Pack(__import__("paths").hires_dirs(None, "eob3"), reserved=set())
                path = pack.find_font("ui/fonts/FONT8")
                em = hires.TTF_EM if path else 1.0
                fonts[px] = self.pg.font.Font(str(path) if path else None, max(6, round(px * em)))
            except Exception:                      # noqa: BLE001 (no fonts: no letter)
                fonts[px] = None
        return fonts[px]

    # ---- (step 107) smooth movement ----
    def _view_canvas_rect(self):
        """The 3D view's rectangle on the canvas (x, y, w, h), as `present` draws it."""
        if self.wide is not None and self.mode_size == self.wide.size:
            import widescreen
            return self.wide._dst(widescreen.VIEW)
        cw, ch = self.game_size
        return (0, 0, cw * 176 // 320, ch * 120 // 200)

    def _view_smooth(self) -> bool:
        """(step 108) How the view's original pixels are enlarged, still or sliding: with the
        enhanced view the View choice (Enh. smooth smooth, else sharp), as EOB1/2's; else the
        wide layout's Scaling; the classic layout sharp."""
        reps = getattr(self.hires, "reps", None) if self.hires is not None else None
        if reps is not None:
            return bool(reps.smooth)
        if self.wide is not None and self.mode_size == self.wide.size:
            return bool(self.wide.smooth)
        return False

    def _slide_draw(self, view) -> bool:
        """A slide under way (Movement: Smooth) drawn over the view's canvas rectangle."""
        slides = getattr(self, "slides", None)
        if not getattr(self, "smooth_moves", False) or slides is None:
            return False
        return slides.draw(self.canvas, view)

    def _slide_tick(self) -> None:
        """Each frame while a slide runs: the screen presented again (present clears `dirty`)."""
        slides = getattr(self, "slides", None)
        if getattr(self, "smooth_moves", False) and slides is not None and slides.anim is not None:
            slides.active()                        # (done: one more frame, the view as it is)
            self.runtime.screen.dirty = True

    def _right_down(self, at) -> None:
        """(pad swap) A right-click (mouse or pad) on another party name while EOB3 is swapping
        (camp included): the second pick, logged "...with <name>"."""
        import eob3_pad
        if at is None or self.swap_first is None or eob3_pad.HEADER in self.runtime.events.live_regions():
            return
        rows = self._pad_rows()
        for i, (a, b, c, d) in enumerate(eob3_pad.NAMES):
            if a <= at[0] <= c and b <= at[1] <= d and (i >> 1) in rows and i in self.names and i != self.swap_first:
                self.swap_first = None
                self._log(f"...with {self.names[i]}")
                return

    def _log(self, text: str) -> None:
        """A line of ours in EOB3's message strip (its window 0), as the game prints them."""
        scr = self.runtime.screen
        if scr.text.get(0) is not None:
            scr.print_text(0, "\n" + text)
        else:
            self.messages.add((0, 200, 0, 200), "\n" + text)
        scr.dirty = True

    def _window_mouse(self, kind: str, pos, button: int = 1) -> None:
        """The window's mouse: a move, or a button down/up, at `pos` (canvas pixels). In the
        wide layout a position outside every piece moves nothing and a press there does
        nothing (a release still lets go); the pointer follows the mouse anyway."""
        ev = self.runtime.events
        if self._pad_visible:
            self._pad_visible = False
            self.runtime.screen.dirty = True
        if self.wide is not None:
            self.mouse_pos = (int(pos[0]), int(pos[1]))
            self.runtime.screen.dirty = True
        at = self._logical(pos)
        self._mouse_seen = self._logical_at(pos)       # (where it looks to be: the title's lines are moved)
        if self.journal.mouse(kind, at, button):       # (our addition: the journal's page)
            return
        if self.camp.mouse(kind, at, button):          # (our addition: the camp's menu)
            return
        if self.saves3.mouse(kind, at, button):        # (our addition: QUICK / AUTO in the Restore list)
            return
        if at is not None:
            ev.mouse_move(*at)
        if kind == "down" and self.gambit_queue:
            return                                     # (E3-8d) a gambit's clicks under way: held back
        if kind == "down" and button == 1 and at is not None and self._page_mouse(at):
            self._page_swallow = True                  # (E3-8d) the gambits page took it
            return
        if kind == "up" and self._page_swallow:
            self._page_swallow = False
            return
        if kind == "move" or (kind == "down" and at is None):
            return
        down = kind == "down"
        if button == 1:
            self._left = down
        else:
            self._right = down
            if down:
                self._right_down(at)
        ev.mouse_button(self._left, self._right)

    def _logical(self, pos):
        at = self._logical_at(pos)
        return at if self.hires is None else self.hires.to_theirs(at)

    def _logical_at(self, pos):
        if self.wide is not None:
            return self.wide.to_game(pos, self.wide_state or self._wide_state())
        x, y = pos
        if x >= self.game_size[0]:
            return None                                # (step 109: the map panel - not the game's)
        return max(0, min(319, int(x) // self.scale)), max(0, min(199, int(y) // self.scale))

    # ---- the seam ----
    def pump(self) -> None:
        now = time.monotonic()
        new_frame = False
        while now >= self._next:
            self._next += 1 / FPS
            self.frames += 1
            new_frame = True
            ops = self.vm.ops if self.vm is not None else 0
            self.ops_per_frame.append(ops - self._ops_mark)
            self._ops_mark = ops
            if self._next < now - 0.5:                     # far behind (a long load): catch up
                self._next = now + 1 / FPS
        if self.script:
            self.pg.event.pump()
            self._script_due()
        elif self._release_at is not None:
            self._script_due()
        else:
            self._window_input()
        if new_frame:
            self._pad_tick(int(1000 / FPS))
        self.runtime.events.timer_tick(int((now - self._start) * 1000) >> 5)
        if new_frame:
            where = self._party()
            if where is not None and (not self.positions or self.positions[-1][1:] != where):
                self.positions.append((self.frames, *where))
        if new_frame and self.runtime.screen.dirty:
            self.present()
        if not self.runtime.events.busy():           # nothing but the heartbeat: sleep a little
            wait = self._next - time.monotonic()
            if wait > 0:
                time.sleep(min(wait, 0.01))

    # ---- (E3-8a) a game controller, as EOB1/2's pad plays (eob3_pad.py) ----
    PAD_YELLOW = (255, 255, 85)

    def _init_pad(self) -> None:
        import gamepad
        import eob3_pad
        self.pad = gamepad.Pad()
        self.pad_map = eob3_pad.Mapper()
        self.pad_map.look = PadLook(self)
        self.pad_screens: list[str] = []
        self.pad_frame_shown = False
        self._pad_visible = False
        try:
            import controllers
            self.controllers = controllers.shared()
        except Exception as exc:                   # noqa: BLE001 (no controller support: the mouse/keys)
            print(f"[eob3] no controllers: {exc}")
            self.controllers = None

    def _pad_event(self, e) -> bool:
        """A pygame event that was a controller's (then handled)."""
        if self.controllers is None:
            return False
        return bool(self.controllers.handle(e, self.pad))

    def _pad_script(self, action) -> None:
        kind = action[1]
        if kind == "button":
            self.pad.button(action[2])
        elif kind == "button_up":
            self.pad.button_up(action[2])
        elif kind == "axis":
            self.pad.axis(action[2], action[3])
        elif kind == "unplug":
            self.pad.release_all()

    def _pad_tick(self, ms: int) -> None:
        """Each frame: the pad's actions turned into the game's inputs (eob3_pad)."""
        self._chat_tick(ms)
        self._slide_tick()
        self._map_tick()
        actions = self.pad.tick(ms)
        screen = self._pad_screen()
        changed = not self.pad_screens or self.pad_screens[-1] != screen
        if changed:
            self.pad_screens.append(screen)
        if self.pad_map.pressed and (not self.pad.faces or changed):
            self._pad_do(self.pad_map.release())        # (a hold ends: its button up, or another screen)
        if self.gambit_queue:
            actions = []                               # (E3-8d) a gambit's clicks under way: held back
        for a in actions:
            if self.journal.pad(a):                        # (our addition: the journal's page took it)
                continue
            if self._page_pad(a, screen):                  # (E3-8d) the gambits page took it
                screen = self._pad_screen()
                continue
            if self.pad_map.pressed and a[0] != "face_hold":
                self._pad_do(self.pad_map.release())    # (another action: the hold let go first)
            self._pad_do(self.pad_map.apply(a, screen, self._pad_rows()))
            screen = self._pad_screen()
        self._rumble_tick(ms)
        self._free_hands(ms)
        self._sweep_tick()
        self.rest.install()
        self.camp.install()
        from aesop import organise3
        organise3.install(self)
        from aesop import acts3
        acts3.install(self)
        self.log3.install()
        self._look_tick()
        self._status_tick()
        self.thrown.tick()
        self.saves3.tick()
        self.journal.tick()
        self.tracks.tick()
        self.flash.tick()
        self.hits.tick(ms)
        self._start_tick()
        self._gambit_inputs()
        self._gambits_tick(ms)
        if actions:
            self._pad_visible = True
            self.mouse_pos = None                  # (E3-8b) the pointer follows the game's again
            self.runtime.screen.dirty = True

    def _free_hands(self, ms: int) -> None:
        """(our fix) Once a second: hands an older save holds "recovering" for ever, freed."""
        self._hands_ms = getattr(self, "_hands_ms", 0) + ms
        if self._hands_ms < 1000:
            return
        self._hands_ms = 0
        from aesop import acts3, party3
        if self._party() is None or not party3.free_stuck_hands(self.runtime):
            return
        ob = self.runtime.objects
        ob.statics(0)[ob.cls("kernel").base + 250] |= 0x3F           # (plr_update: every box drawn again)
        ob.send(0, acts3.msg(self.runtime, "refresh players"), [])

    RUMBLE_CHECK_MS = 100

    def _rumble_tick(self, ms: int) -> None:
        """(our addition, as EOB1/2's) The controller shakes when a character is hurt, longer
        when one falls; Preferences' "Rumble" (EOB1/2's) applies."""
        self._rumble_ms = getattr(self, "_rumble_ms", 0) + ms
        if self.controllers is None or self._rumble_ms < self.RUMBLE_CHECK_MS:
            return
        self._rumble_ms = 0
        if self._party() is None or self._in_menu():
            self._hp_seen = {}
            return
        if not self.rumble_wanted() or not self._pad_visible:
            return
        import game
        from aesop import party3
        now = {p.obj: p.hp for p in party3.party(self.runtime)}
        was, self._hp_seen = getattr(self, "_hp_seen", {}), now
        hurt = [o for o, hp in now.items() if o in was and hp < was[o]]
        if hurt:
            down = any(now[o] <= 0 < was[o] for o in hurt)
            self.controllers.rumble(*(game.RUMBLE_DOWN if down else game.RUMBLE_HIT))

    def rumble_wanted(self) -> bool:
        if getattr(self, "rumble_on", None) is None:
            try:
                import audio
                self.rumble_on = bool(audio.load_settings().get("rumble", True))
            except Exception:                  # noqa: BLE001 (no settings: on)
                self.rumble_on = True
        return self.rumble_on

    # ---- (E3-8d) a gambit's inputs ----
    def queue_inputs(self, steps) -> None:
        """Inputs to make a number of frames from now: [(frames, inputs[, guard])] (aesop.acts3).
        A guard(host) that says no when its step is due drops that step and the rest."""
        self.gambit_queue += [(self.frames + 1 + st[0], st[1], st[2] if len(st) > 2 else None) for st in steps]

    def _gambit_inputs(self) -> None:
        while self.gambit_queue and self.gambit_queue[0][0] <= self.frames:
            _due, inputs, guard = self.gambit_queue.pop(0)
            if guard is not None and not guard(self):
                self.gambit_queue.clear()
                break
            self._pad_do(inputs)

    # ---- (E3-8d) the gambits page: the inventory's stop after EOB3's two pages ----
    INV_MODE, INV_CHAR = 265, 267        # kernel statics: the inventory's page (1, 2), its character (a box)
    INV_PARTY = 229                      # kernel statics: the boxes' PC objects (words)
    PAGE_BG_AT = (296, 100)              # (a pixel of the character page's own background)

    def _inventory(self):
        """(page, character object) of EOB3's inventory, or None when it isn't open."""
        import eob3_pad
        if eob3_pad.HEADER not in set(self.runtime.events.live_regions()):
            return None
        k = self.runtime.objects.statics(0)
        i = int.from_bytes(k[self.INV_CHAR:self.INV_CHAR + 2], "little", signed=True)
        obj = int.from_bytes(k[self.INV_PARTY + 2 * i:self.INV_PARTY + 2 * i + 2], "little", signed=True) \
            if 0 <= i < 6 else -1
        return k[self.INV_MODE], obj

    def page_open(self) -> None:
        from aesop import gambits3, gambits_page
        self.page_sheet = gambits3.Sheet3()
        self.page_sheet.spell_list = tuple(gambits3.spells(self.runtime))
        pix, pal = self.runtime.screen.pixels, self.runtime.screen.palette
        self.page_colours = gambits_page.colours_of(pal)
        self.page_colours["bg"] = pix[self.PAGE_BG_AT[1] * 320 + self.PAGE_BG_AT[0]]
        self.gambits_page = True
        self.runtime.screen.dirty = True

    def page_close(self) -> None:
        self.gambits_page = False
        self.page_sheet = None
        self.runtime.screen.dirty = True

    def _page_tick(self) -> None:
        inv = self._inventory()
        if self._page_open_on is not None and inv is not None and inv[0] == self._page_open_on:
            self._page_open_on = None
            self.page_open()
        if self.gambits_page and (inv is None or inv[0] != 2):
            self.page_close()

    def _page_who(self):
        """(the page's character, the party) with their gambits."""
        party = self.gambit_party()
        inv = self._inventory()
        who = next((c for c in party if inv is not None and c.obj == inv[1]), None)
        return who, party

    def _page_keep(self, party) -> None:
        import gambits
        for c in party:
            self.set_gambits(c.obj, gambits.gambits_of(c), c.gambits_on)
        self.runtime.screen.dirty = True

    def _page_draw(self, pixels) -> None:
        import gambits
        from aesop import gambits_page
        who, party = self._page_who()
        if who is None:
            return
        self.page_sheet.show_cursor = self._pad_visible
        font = self.runtime.screen.font(self.runtime.res.find(gambits_page.FONT))
        gambits_page.draw(pixels, font, self.page_sheet, who, gambits.party_on(party), self.page_colours)

    # ---- (our addition) the item looked at, the damage a turn: aesop.iteminfo3 ----
    LOOK_AREA = (4, 179, 286, 198)                 # the message strip's inside

    def _looked_item(self):
        """(the character whose inventory is open, the item looked at): the pad's slot, the one under the
        mouse, else the item held - as EOB1/2's Game.looked_item. None for neither."""
        import eob3_pad
        from aesop import automap3, iteminfo3, party3
        rt = self.runtime
        inv = self._inventory()
        if inv is None or inv[0] != 1 or inv[1] < 0 or self.gambits_page or self.journal.open \
                or self._party() is None or self.camp.active():
            return None
        pc = next((p for p in party3.party(rt) if p.obj == inv[1]), None)
        if pc is None:
            return None
        slots = eob3_pad.PACK + eob3_pad.BODY
        if self._pad_visible:
            k = slots.index(self.pad_map.slot) if self.pad_map.slot in slots else None
        else:
            x, y = rt.events.pointer()
            k = next((i for i, (x0, y0, x1, y1) in enumerate(slots) if x0 <= x <= x1 and y0 <= y <= y1), None)
        if k is not None and k < party3.INVENTORY_SLOTS:
            item = iteminfo3.inventory(rt, pc)[k]
            if item > 0:
                return pc, item
        if not self.pad_map.look.holding():
            return None
        ob = rt.objects
        held = next((i for i in range(100, len(ob.list)) if iteminfo3.alive(rt, i)
                     and int.from_bytes(ob.statics(i)[0:2], "little") == automap3.IN_HAND), None)
        return None if held is None else (pc, held)

    def _look_tick(self) -> None:
        from aesop import iteminfo3
        ob = self.runtime.objects
        if self._dpt_on is not ob and ob.has_class("PC"):
            self._dpt_on = ob
            from aesop import acts3

            def page(index, args, proceed):
                out = proceed()
                from aesop import party3
                pc = next((p for p in party3.party(self.runtime) if p.obj == index), None)
                if pc is not None:
                    iteminfo3.character_page(self.runtime, pc)
                return out
            ob.wrap(acts3.msg(self.runtime, "show character screen"), page)
        if ob.depth != getattr(self, "dungeon_depth", None):
            return                                 # (a script under way: asked again when it's done)
        got = self._looked_item()
        key = None if got is None else (got[0].obj, got[1], iteminfo3.hands(self.runtime, got[0]))
        if key != (self.look[0] if self.look else None):
            self.look = None if got is None else (key, iteminfo3.describe(self.runtime, *got))
            self.runtime.screen.dirty = True

    def _look_lines(self) -> list:
        """The message lines for the wide box: the item's after the messages, in EOB1/2's yellow."""
        if not self.look:
            return self.messages.lines
        from iteminfo import INFO_COLOUR
        return self.messages.lines + ["\x06" + chr(INFO_COLOUR) + line for line in self.look[1]]

    def _look_draw(self, pixels: bytearray) -> list:
        """The same in the original layout: over the message strip. -> its lines as text runs, when the
        common fonts draw them (else they're in the picture)."""
        from aesop import gambits_page
        from aesop.screen import Run
        scr = self.runtime.screen
        x0, y0, x1, y1 = self.LOOK_AREA
        for y in range(y0, y1 + 1):
            pixels[y * 320 + x0:y * 320 + x1 + 1] = bytes(x1 + 1 - x0)
        num = self.runtime.res.find(gambits_page.FONT)
        font = scr.font(num)
        yellow = min(range(1, 256), key=lambda i: sum((a - b) ** 2 for a, b in zip(scr.palette[i], (255, 255, 85))))
        runs = []
        for i, line in enumerate(self.look[1]):
            y = y0 + 1 + 6 * i
            r = Run(x0 + 1, y, 6, yellow, num, self.LOOK_AREA)
            r.text, r.x1 = line, x0 + 1 + sum(font.width(ord(ch)) for ch in line)
            runs.append(r)
            if self.hires is None or not self.hires.pages_ready():
                gambits_page._text(pixels, font, x0 + 1, y, line, yellow)
        return runs

    def _page_lines(self) -> list:
        """The gambits page's lines as text runs, for the stone page (the common font)."""
        import gambits
        from aesop import gambits_page
        from aesop.screen import Run
        who, party = self._page_who()
        if who is None:
            return []
        num = self.runtime.res.find(gambits_page.FONT)
        font = self.runtime.screen.font(num)
        out = []
        for x, y, text, colour in gambits_page.texts(self.page_sheet, who, gambits.party_on(party), self.page_colours):
            r = Run(x, y, 8, colour, num, gambits_page.AREA)
            r.text, r.x1 = text, x + sum(font.width(ord(ch)) for ch in text)
            out.append(r)
        return out

    def _page_use(self, key) -> None:
        """A page field clicked / chosen."""
        who, party = self._page_who()
        sheet = self.page_sheet
        if who is None or sheet is None:
            return
        if key == "all":
            sheet.toggle_all(party)
        elif key == "back":
            sheet.cancel()
        elif isinstance(key, tuple) and key[0] == "pick":
            sheet.choose(who, key[1])
        elif isinstance(key, tuple) and key[0] == "arrow":
            sheet.scroll(who, key[1] * (6 if sheet.picking is not None else 1))
        elif isinstance(key, int):
            sheet.activate(who, key)
        self._page_keep(party)

    def _page_mouse(self, at) -> bool:
        """A left click: True when the page took it."""
        from aesop import gambits_page
        import eob3_pad
        inv = self._inventory()
        if inv is None:
            return False
        x, y = at
        in_corner = eob3_pad.CORNER[0] <= x <= eob3_pad.CORNER[2] and eob3_pad.CORNER[1] <= y <= eob3_pad.CORNER[3]
        if not self.gambits_page:
            if in_corner and inv[0] == 2:
                self.page_open()
                return True
            return False
        if in_corner:
            self.page_close()                        # (EOB3's corner: back to its first page)
            return False
        who, _party = self._page_who()
        key = gambits_page.hit(x, y, self.page_sheet, who) if who is not None else None
        if key is None:
            return False
        if key != "page":
            self._page_use(key)
        return True

    def _page_pad(self, action, screen) -> bool:
        """A pad action on the inventory: True when the page took it."""
        import eob3_pad
        kind = action[0]
        if screen != "inventory":
            return False
        inv = self._inventory()
        if not self.gambits_page:
            if kind == "strafe_right" and inv is not None and inv[0] == 2:
                self.page_open()
                return True
            if kind == "strafe_left" and inv is not None and inv[0] == 1:
                self._page_open_on = 2                # (to the character page, then ours)
                x0, y0, x1, y1 = eob3_pad.CORNER
                self._pad_do([("click", (x0 + x1) // 2, (y0 + y1) // 2, "left")])
                return True
            return False
        sheet = self.page_sheet
        who, party = self._page_who()
        if kind == "strafe_left":
            self.page_close()
            return True
        if kind == "strafe_right":
            self.page_close()
            x0, y0, x1, y1 = eob3_pad.CORNER
            self._pad_do([("click", (x0 + x1) // 2, (y0 + y1) // 2, "left")])
            return True
        if kind in ("l2", "r2"):
            return False                              # (EOB3's previous / next character)
        if kind in ("inventory", "escape") or (kind in ("face_tap", "face_hold") and action[3] == "b"):
            if kind != "inventory" and sheet is not None and sheet.cancel():
                self.runtime.screen.dirty = True
                return True
            self.page_close()
            return False                              # (then EOB3 closes its inventory)
        if who is None or sheet is None:
            return True
        name = kind
        if name == "dpad":
            name = {"up": "move_forward", "down": "move_backward", "left": "turn_left", "right": "turn_right"}[action[1]]
        if name in ("move_forward", "move_backward"):
            sheet.move(who, -1 if name == "move_forward" else 1)
        elif name in ("turn_left", "turn_right"):
            import gambits
            step = (gambits.PICK_ROWS if sheet.picking is not None else 1) * (-1 if name == "turn_left" else 1)
            sheet.move(who, step)
        elif name in ("face_tap", "face_hold"):
            if sheet.picking is not None:
                sheet.choose(who)
            elif sheet.cursor >= sheet.all_field(who):
                sheet.toggle_all(party)
            else:
                sheet.activate(who)
        self._page_keep(party)
        return True

    GAMBIT_CHECK_MS = 100              # (gambits looked at ten times a second, not each VM step)

    def set_gambits(self, obj: int, lst, on: bool = True) -> None:
        """A character's gambits (by PC object), as the page or a save sets them."""
        st = self.gambit_state.setdefault(obj, {"list": [], "on": True, "rest": 0})
        st["list"], st["on"] = [list(g) for g in lst], bool(on)

    def gambit_party(self, world=None):
        """The party (aesop.party3) with each one's gambits from gambit_state."""
        from aesop import party3
        party = world.party if world is not None else party3.party(self.runtime)
        for pc in party:
            st = self.gambit_state.get(pc.obj)
            if st is not None:
                pc.gambits, pc.gambits_on, pc.gambit_rest = st["list"], st["on"], st["rest"]
        return party

    def _give_starting_spells(self) -> None:
        """(our fix) EOB3's scripts don't read a save's memorised spells, so a new or summoned
        party had none: a cleric gets Cure Light Wounds and a mage Magic Missile memorised, as
        in EOB1/2 (party.give_starting_spells)."""
        from aesop import gambits3, party3
        from party import CLASS_TYPES
        numbers = {(s.name.lower(), s.cleric): s.number for s in gambits3.spells(self.runtime)}
        ob = self.runtime.objects
        at = ob.cls("PC").base + party3.SPELL_CNT
        for pc in party3.party(self.runtime)[:4]:
            S = ob.statics(pc.obj)
            for cls_type, cleric, name, first in ((2, True, "cure light wounds", 110), (1, False, "magic missile", 10)):
                n = numbers.get((name, cleric))
                if n is None or cls_type not in CLASS_TYPES[pc.cls]:
                    continue
                if not any(S[at + k] for k in range(first, first + 90) if k != gambits3.TURN_UNDEAD):
                    S[at + n] = 1

    def _gambits_tick(self, ms: int) -> None:
        self._page_tick()
        self._dots_tick(ms)
        ob = self.runtime.objects
        if getattr(self, "_reach_on", None) is not ob and ob.has_class("PC"):   # (step 105: back-row reach,
            from aesop import reach3                                            #  on each object system)
            reach3.install(self)
            from aesop import spells3                                           # (our spell changes, as EOB1/2's)
            self.spell_rules = spells3.install(self)
            from aesop import rules3                                            # (locks, experience, bows: as EOB1/2's)
            self.rules3 = rules3.install(self)
            self._reach_on = ob
        if getattr(self, "_slides_on", None) is not ob and ob.has_class("dungeon"):   # (step 107: the view's
            from aesop import slides3                                                 #  passes watched)
            self.slides = slides3.Slides(self)
            self.slides.install()
            self._slides_on = ob
        if self.starting_spells and self._party() is not None and not self._in_menu():
            self.starting_spells = False
            self._give_starting_spells()
        from aesop import faces3                       # (our addition) the extra portraits
        faces3.tick(self)
        if self.summon_gambits and self._party() is not None and not self._in_menu():
            from aesop import gambits3, party3
            spell_list = gambits3.spells(self.runtime)
            for pc, data in zip(party3.party(self.runtime)[:4], self.summon_gambits):
                g = gambits3.from_eob2(data, spell_list)
                self.set_gambits(pc.obj, g["list"], g["on"])
            self.summon_gambits = None
        if self._party() is not None and not self._in_menu():
            d = self.runtime.objects.depth
            self.dungeon_depth = d if self.dungeon_depth is None else min(self.dungeon_depth, d)
        self._gambit_ms += ms
        if self._gambit_ms < self.GAMBIT_CHECK_MS:
            return
        dt, self._gambit_ms = self._gambit_ms, 0
        rules3 = getattr(self, "spell_rules", None)
        if rules3 is not None and rules3.storms:
            from aesop import gambits3
            if not gambits3.busy(self):
                rules3.tick(dt)
        if not any(st["list"] for st in self.gambit_state.values()):
            return                                           # (nobody has any: nothing to do)
        from aesop import gambits3
        if gambits3.busy(self):
            return
        world = gambits3.World.of(self)
        self.gambit_party(world)
        gambits3.update(world, dt, gambits3.Doer(self), busy=lambda: gambits3.busy(self))
        for pc in world.party:
            if pc.obj in self.gambit_state:
                self.gambit_state[pc.obj]["rest"] = pc.gambit_rest

    def _pad_screen(self) -> str:
        from aesop import acts3
        if getattr(self.runtime, "objects", None) is not None and self._party() is not None \
                and acts3.camp_selecting(self.runtime):
            return "target"                        # ("on which character?", the camp's "which mage?")
        if self.camp.showing():                    # (our fix: over the inventory too)
            return "menu"
        return self.pad_map.screen(self.runtime.events.live_regions(), self._in_menu())

    def _pad_rows(self) -> list[int]:
        """The party rows that hold someone: their box's frame line (x 183) is drawn."""
        f = self.last_frame
        line = f[22 * 320 + 183]
        return [0] + [r for r in (1, 2) if f[(22 + 52 * r) * 320 + 183] == line]

    def _pad_do(self, inputs) -> None:
        ev = self.runtime.events
        for inp in inputs:
            kind = inp[0]
            if kind == "key":
                if not self._list_key(inp[1]):
                    self._key(inp[1])
            elif kind == "text":
                for ch in inp[1]:
                    ev.key_down(ord(ch))
            elif kind == "move":
                ev.mouse_move(inp[1], inp[2])
            elif kind == "click":                     # (a click: down now, up two frames on)
                ev.mouse_move(inp[1], inp[2])
                right = inp[3] == "right"
                if right:
                    self._right_down((inp[1], inp[2]))
                self._left, self._right = not right, right
                ev.mouse_button(self._left, self._right)
                self._release_at = self.frames + 2
            elif kind == "press":
                ev.mouse_move(inp[1], inp[2])
                self._left, self._right = True, False
                ev.mouse_button(True, False)
                self._release_at = None                  # (a tap's timed release won't drop the hold)
            elif kind == "release":
                self._left = self._right = False
                ev.mouse_button(False, False)

    def _draw_pad_frame(self) -> None:
        self.pad_frame_shown = False
        if not self._pad_visible or self.gambits_page or self.journal.open:
            return
        rect = self.pad_map.frame(self._pad_screen(), self._pad_rows())
        if rect is None:
            return
        import eob3_pad
        if rect in eob3_pad.PACK + eob3_pad.BODY + [eob3_pad.PLATE] and (self._inventory() or (0, 0))[0] == 2:
            return                                 # (our fix: the character page has no slots)
        if self.hires is not None:                 # (the stone inventory's slots, a little off EOB3's)
            rect = self.hires.stone_slot(rect) or rect
        x0, y0, x1, y1 = rect
        if self.wide is not None:                  # (E3-8b) through the pieces: a frame per piece
            st = self.wide_state or self._wide_state()
            width = max(1, round(3 * self.wide.k))
            for r in self.wide.frame_rects((x0, y0, x1, y1), st):
                self.pg.draw.rect(self.canvas, self.PAD_YELLOW, r, width)
            self.pad_frame_shown = True
            return
        s = self.scale
        colour = self.PAD_YELLOW
        if self.canvas.get_bitsize() == 8:
            pal = self.runtime.screen.palette
            colour = min(range(len(pal)), key=lambda i: sum((a - b) ** 2 for a, b in zip(pal[i], self.PAD_YELLOW)))
        self.pg.draw.rect(self.canvas, colour, (x0 * s, y0 * s, (x1 - x0 + 1) * s, (y1 - y0 + 1) * s), max(1, s // 2))
        self.pad_frame_shown = True

    def _hand_buttons(self) -> list[tuple]:
        """(our addition, as EOB1/2's) Which face button uses which hand right now:
        [(button, the hand's box on EOB3's screen)] for the pad's row, in the dungeon."""
        if not getattr(self, "_pad_visible", False) or self.gambits_page or self.journal.open or self.pad_map.swap \
                or self._party() is None:
            return []
        import eob3_pad
        screen = self._pad_screen()
        if screen == "spells":                     # (as EOB1/2's: beside the chosen line)
            x0, y0, x1, y1 = self.pad_map.spell
            return [("a", (x1 - 6, y0 - 1, x1, y1))]
        if screen != "dungeon":
            return []
        import gamepad
        from aesop import party3
        rows = self._pad_rows()
        row = self.pad_map.row if self.pad_map.row in rows else rows[0]
        boxes = {p.box for p in party3.party(self.runtime)}
        return [(button, eob3_pad.HANDS[2 * (2 * row + col) + hand])
                for button, (col, hand) in gamepad.FACE_BUTTONS.items() if 2 * row + col in boxes]

    def _button_style(self) -> str:
        if getattr(self, "button_style", None) is None:
            try:
                import audio
                self.button_style = audio.load_settings().get("buttons", "xbox")
            except Exception:                  # noqa: BLE001 (no settings: the Xbox letters)
                self.button_style = "xbox"
        return self.button_style

    def _button_picture(self, style: str, button: str, size):
        """The controller's symbol at `size`: the enhanced graphics' picture, else the
        7 x 7 one EOB1/2 draw (in its own colours - EOB3's palette differs)."""
        cache = self.__dict__.setdefault("_button_pics", {})
        key = (style, button, size, self.hires is not None)
        if key not in cache:
            pg, pic = self.pg, None
            if self.hires is not None:
                path = self.hires.reps.pack.find(f"ui/hud/button_{style}_{button}")
                if path is not None:
                    try:
                        pic = pg.transform.smoothscale(pg.image.load(str(path)).convert_alpha(), size)
                    except Exception as exc:          # noqa: BLE001 (a bad file: the small one)
                        print(f"[eob3] button picture {path}: {exc}")
            if pic is None:
                import hud
                pixels, mask = hud.button_pixels(style, button)
                small = pg.Surface((7, 7), pg.SRCALPHA)
                for i, on in enumerate(mask):
                    if on:
                        small.set_at((i % 7, i // 7), self.BUTTON_RGB.get(pixels[i], (255, 255, 255)))
                pic = pg.transform.scale(small, size)
            cache[key] = pic
        return cache[key]

    # EOB1/2's palette entries the symbols use (hud._BUTTON_COLOURS), as colours
    BUTTON_RGB = {1: (255, 85, 255), 4: (0, 170, 0), 5: (255, 255, 85), 6: (255, 85, 85), 9: (85, 85, 255),
                  10: (0, 0, 170), 12: (0, 0, 0), 15: (255, 255, 255)}

    def _draw_hand_buttons(self) -> None:
        """The symbols in the top right corner of the hands they use."""
        self.hand_buttons_shown = []
        style = self._button_style()
        if style not in ("xbox", "playstation"):
            return
        for button, (x0, y0, x1, y1) in self._hand_buttons():
            spot = (x1 - 6, y0, x1, y0 + 6)
            if self.wide is not None and self.mode_size == self.wide.size:
                rects = self.wide.frame_rects(spot, self.wide_state or self._wide_state())
            else:
                s = self.scale
                rects = [(spot[0] * s, spot[1] * s, 7 * s, 7 * s)]
            for x, y, w, h in rects[:1]:
                self.canvas.blit(self._button_picture(style, button, (w, h)), (x, y))
                self.hand_buttons_shown.append(button)

    def present(self) -> None:
        if self.unseen_since is not None and self.frames - self.unseen_since <= 1:
            self.runtime.screen.dirty = True              # (our fix: a gambit's act under way - acts3.unseen)
            return
        pg, scr = self.pg, self.runtime.screen
        surf = self.frame_surface
        surf.set_palette(scr.palette)
        pixels = self.flash.show(scr.pixels)              # (our fix: a hurt monster's flash)
        if self.gambits_page and self.page_sheet is not None:        # (E3-8d) over the character page
            pixels = bytearray(scr.pixels)
            self._page_draw(pixels)
        journal = self._journal_page()                    # (our addition: over the camp's page)
        if self.journal.open and journal is None:
            pixels = bytearray(scr.pixels)
            self.journal.draw(pixels)
        looks = []
        if self.look and not (self.wide is not None and self.mode_size == self.wide.size):
            pixels = bytearray(pixels)
            looks = self._look_draw(pixels)
        if self.hires is not None:
            from aesop import gambits_page as _gp
            page = self.gambits_page and self.page_sheet is not None
            self.hires.ui = self._stone_ui()
            self.hires.ui["journal"] = journal
            self.hires.ui["look"] = (self.LOOK_AREA, looks) if looks else None
            self.hires.ui["title"] = self._party() is None and self._title_up()
            hide = _gp.AREA if page else None
            if self.journal.open and journal is None:
                hide = (0, 0, 175, 119)
            self.hires.begin(scr, hide=hide, page=self._page_lines if page else None)
            pixels = self.hires.base(pixels)              # (our fix) redrawn icons: not over the old
        surf.get_buffer().write(bytes(pixels))
        drawn_pointer = self._pointer_shown(scr)          # (step 111) the system's arrow, as EOB1/2's
        if self.wide is not None and self.mode_size == self.wide.size:
            self.wide_state = self._wide_state()
            self.wide.compose(self.canvas, surf, self.wide_state, self._look_lines())
            if not self.wide_state.whole and not self.wide_state.talk:     # (step 106)
                import widescreen
                if not self.wide_state.spells:            # (step 109) the map box (the spell panel over it:
                    self._map_draw_wide()                 #  no map, as EOB1/2's book over theirs)
                if self._slide_draw(self.wide._dst(widescreen.VIEW)):     # (step 107: the frame back over it)
                    pic = self.wide._pic("view_frame", widescreen.VIEW_FRAME)
                    if pic is not None:
                        self.canvas.blit(pic, self.wide._dst(widescreen.VIEW_FRAME)[:2])
                self._dots_draw(self.wide._dst(widescreen.VIEW))
                if self.hits.draw(self.wide._dst(widescreen.VIEW)):
                    pic = self.wide._pic("view_frame", widescreen.VIEW_FRAME)
                    if pic is not None:
                        self.canvas.blit(pic, self.wide._dst(widescreen.VIEW_FRAME)[:2])
                self._chat_draw(self.wide._dst(widescreen.VIEW), 6 * self.wide.k)
            self._draw_pad_frame()
            self._draw_hand_buttons()
            if drawn_pointer:
                self._draw_wide_pointer(scr)
        else:
            frame = surf.convert() if self.canvas.get_bitsize() != 8 else surf
            if drawn_pointer and not (self.hires is not None and self.hires.showing()):   # (enhanced: drawn
                self._draw_pointer(frame, scr)                                         #  over, hi-res, below)
            if self.scale == 1:
                self.canvas.blit(frame, (0, 0))
            else:
                pg.transform.scale(frame, self.game_size, self.canvas.subsurface((0, 0) + self.game_size))
            if self.hires is not None and self.hires.showing():
                self.hires.draw(self.canvas, (0, 0, 320, 200), (0, 0) + self.game_size)
            if self.panel_w:                                 # (step 109) the map panel beside the game
                self._map_draw_panel()
            cw, ch = self.game_size                          # (step 106) the chat box over the view
            self._slide_draw((0, 0, cw * 176 // 320, ch * 120 // 200))   # (step 107) a slide under it
            self._dots_draw((0, 0, cw * 176 // 320, ch * 120 // 200))
            self.hits.draw((0, 0, cw * 176 // 320, ch * 120 // 200))
            self._chat_draw((0, 0, cw * 176 // 320, ch * 120 // 200), cw / 320)
            self._draw_pad_frame()
            self._draw_hand_buttons()
            if self.hires is not None and self.hires.showing():
                if drawn_pointer:                            # (the pointer stays on top)
                    self._draw_scaled_pointer(scr)
        pg.display.flip()
        self.last_frame = bytearray(scr.pixels)
        self.last_palette = list(scr.palette)
        scr.dirty = False
        if self._measure is not None and self.vm is not None:
            ops0, t0 = self._measure
            self.redraws.append((self.vm.ops - ops0, (time.process_time() - t0) * 1000))
            self._measure = None

    def _journal_page(self):
        """The journal's page for aesop.hires to put in stone; None: shut, or drawn as EOB3's own."""
        if not self.journal.open or self.hires is None or not self.hires.pages_ready():
            return None
        from aesop import journal3
        num = self.runtime.screen.res.find(journal3.FONT)
        return self.journal.view(lambda words: self.hires._width(num, words, 6))

    def _pointer_shown(self, scr) -> bool:
        """(step 111) Whether EOB3's pointer is drawn: not its arrow (Icons 0) - the system's
        pointer is shown instead, as EOB1/2's; anything else (an item held) is, with the system's
        pointer hidden."""
        if scr.pointer is None:
            arrow = False
        else:
            if getattr(self, "_icons_num", None) is None:
                self._icons_num = scr.res.find("Icons")
            arrow = scr.pointer == (self._icons_num, 0)
        if arrow != getattr(self, "_system_pointer", None):
            self.pg.mouse.set_visible(arrow)
            self._system_pointer = arrow
        return scr.pointer is not None and not arrow

    def _pointer_picture(self, scr, size):
        """(step 111) The pointer's hi-res picture at `size` (enhanced views), else None."""
        h = self.hires
        if h is None or getattr(h, "reps", None) is None or not h.reps.has(*scr.pointer):
            return None
        return h.reps.picture(self.pg, scr.pointer[0], scr.pointer[1], size)

    # ---- the pages of text, in stone (our addition) ----
    def _stone_ui(self) -> dict:
        """What aesop.hires puts in stone: the camp's page or a conversation up, the menus' lines
        (y, the topmost menu first) and choices, the resting hands (how much of the rest is left)."""
        ob = getattr(self.runtime, "objects", None)
        if ob is None or self.runtime.res is None:
            return {}
        try:
            camp_on, talk = self._pages_up()
            menus = []
            if camp_on or talk:
                b = ob.cls("menu").base
                for i in range(MENU_OBJECTS[1], MENU_OBJECTS[0], -1):
                    if self._class_of(i) == "menu":
                        S = ob.statics(i)
                        n = min(16, S[b + 5])
                        menus.append(([int.from_bytes(S[b + 6 + 2 * k:b + 8 + 2 * k], "little") for k in range(n)],
                                      S[b]))
            typed = None                           # (a save being named: (the letters, the cursor's place))
            if camp_on:
                i = next((i for i in range(*MENU_OBJECTS) if self._class_of(i) == "input"), None)
                if i is not None:
                    S, b = ob.statics(i), ob.cls("input").base
                    typed = bytes(S[b:b + 64]).split(b"\0", 1)[0].decode("latin-1"), S[b + 65] if S[b + 66] else None
            from aesop import party3
            out = [p.box for p in party3.party(self.runtime) if -10 < p.hp <= 0]
            _m, S = self.camp.menu() if camp_on else (None, None)
            lines = [self.camp.y(i) for i in range(S[5])] if self.camp.ours(S) else None
            return {"camp": camp_on, "talk": talk, "lines": lines, "slots": self.saves3.buttons(), "menus": menus, "rests": self._resting(), "typed": typed,
                    "out": out, "status": self.status}
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            return {}                              # (no party or program yet)

    def _title_up(self) -> bool:
        ob = getattr(self.runtime, "objects", None)
        return ob is not None and any(self._class_of(i) == "main menu" for i in range(len(ob.list)))

    def _class_of(self, i: int):
        try:
            return self.runtime.objects.class_of(i)
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            return None

    def _pages_up(self) -> tuple:
        """(the camp's page in the view, a conversation: None, "view" or "wide")"""
        ob = self.runtime.objects
        if getattr(self, "_pages_on", None) is not ob:
            from aesop import acts3
            self._pages_on, self._framed, self._page_at = ob, False, None

            def opened(index, args, proceed):
                self._framed = False
                return proceed()

            def framed(index, args, proceed):
                self._framed = True
                return proceed()
            ob.wrap(acts3.msg(self.runtime, "open outtake"), opened)
            ob.wrap(acts3.msg(self.runtime, "draw outtake frame"), framed)
        camp = self._camp_statics()
        if camp is None:
            return False, None
        talk = None
        if camp[0] and camp[1]:                    # (its picture: in EOB3's frame, right across, or none)
            talk = "view" if self._framed else "wide" if not self._party_drawn() else "none"
        self._picture = bool(camp[0] and self._framed)
        scr = self.runtime.screen
        if getattr(self, "_camp_page", None) is None:
            num = scr.res.find("Camp display")
            w, h, px, _mask = scr.shape(num, 0)
            self._camp_page = [(y * 320 + x, px[y * w + x]) for x, y in CAMP_SPOTS]
        on = talk is None and sum(scr.pixels[p] == c for p, c in self._camp_page) >= len(CAMP_SPOTS) - 3
        return on, talk

    def _party_drawn(self) -> bool:
        """The party's boxes on the screen (a journey's picture lies over them)."""
        scr = self.runtime.screen
        if scr.owner is None:
            return True
        sid = scr.owner[2 * 320 + 184]
        return bool(sid) and scr.res.name(scr.stamps[sid][0]) == "Character display"

    def _camp_statics(self):
        ob = self.runtime.objects
        for i in range(*CAMP_OBJECTS):
            if self._class_of(i) == "camp":
                b = ob.cls("camp").base
                return ob.statics(i)[b:b + 8]
        return None

    HEARTBEAT = 6                                  # (EOB3 counts its timers down every so many of our frames)
    SWEEP_STEPS = 48                               # (as EOB1/2's: renderer.COOLDOWN_STEPS)

    def _to_go(self, kept: dict, key, left: int) -> float:
        """How much of a rest is to go (1.0 .. 0). EOB3's timers have only a few steps, the last at 0: here
        the time since the last step is counted too, for a sweep as smooth as EOB1/2's."""
        full, was, at = kept.get(key, (left, None, self.frames))
        if was is None or left > was:
            full = left
        if left != was:
            at = self.frames
        kept[key] = full, left, at
        part = min(1.0, (self.frames - at) / self.HEARTBEAT)
        return round((left + 1 - part) / (full + 1) * self.SWEEP_STEPS) / self.SWEEP_STEPS

    def _resting(self) -> dict:
        """What rests, and how much of it is to go: "hands" (box, hand) used; "books" (box, hand) holding the
        spell book or holy symbol after a cast; "panel" the open spell panel's (None: it isn't resting)."""
        from aesop import acts3, party3
        rt = self.runtime
        ob, b = rt.objects, rt.objects.cls("PC").base
        was, kept = self.__dict__.get("_rests", {}), {}
        out = {"hands": {}, "books": {}, "panel": None}
        user = None
        for p in party3.party(rt):
            S = ob.statics(p.obj)
            timer = lambda n: int.from_bytes(S[b + party3.HAND_TIMERS + 4 * n:b + party3.HAND_TIMERS + 4 * n + 4],
                                             "little", signed=True)

            def to_go(n):
                key = p.obj, n
                if key in was:
                    kept[key] = was[key]
                return self._to_go(kept, key, timer(n))
            for h in (0, 1):
                if S[b + party3.H_STAT + h] & 5 == 1 and timer(h) >= 0:
                    out["hands"][p.box, h] = to_go(h)
            for kind in (acts3.MAGE, acts3.CLERIC):
                if not S[b + party3.M_STAT + kind] or timer(3 + kind) < 0:
                    continue
                left = to_go(3 + kind)
                h = acts3.casting_hand(rt, p, kind == acts3.CLERIC)
                if h is not None:
                    out["books"][p.box, h] = left
                if user is None:
                    user = acts3.panel_user(rt)
                if user == (p.obj, kind):
                    out["panel"] = left
        self._rests = kept
        return out

    def _status_tick(self) -> None:
        """What's affecting the party, for the portraits (the enhanced graphics', as EOB1/2's)."""
        if self.hires is None or not self.hires.showing() or self.frames % 6:
            return
        from aesop import status3
        try:
            now = status3.icons(self.runtime) if self._party() is not None else {}
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            return                                     # (a party half made)
        if now != self.status:
            self.status = now
            self.runtime.screen.dirty = True

    def _sweep_tick(self) -> None:
        """The darkness on what rests moves: the picture drawn again."""
        if self.hires is None or not self.hires.showing() or self._party() is None:
            return
        now = self._resting()
        if now != getattr(self, "_swept", None):
            self._swept = now
            self.runtime.screen.dirty = True

    def _wide_state(self):
        """(E3-8b) What the wide layout shows now: the playfield (the arrows listened to) as
        pieces, else - or with a live region outside them - the whole frame."""
        import widescreen
        import eob3_pad
        ui = self.hires.ui if self.hires is not None and self.hires.pages_ready() else {}
        if ui.get("talk"):
            return widescreen.State3(rows=getattr(self, "_wide_rows", (True, True, False)), talk=ui["talk"])
        live = self.runtime.events.live_regions()
        playfield = any(r in live for r in eob3_pad.ARROWS)
        inventory = eob3_pad.HEADER in live
        if not inventory:                          # (the inventory covers the rows' frame lines)
            rows = self._pad_rows()
            self._wide_rows = tuple(r in rows for r in range(3))
        if inventory:                              # (our fix: over the character's own side, as EOB1/2's)
            from aesop import party3
            who = self._inventory()
            box = next((p.box for p in party3.party(self.runtime) if who is not None and p.obj == who[1]), None)
            if box is not None:
                self._wide_side = "right" if box & 1 else "left"
        return widescreen.State3(picture=bool(ui) and getattr(self, "_picture", False), rows=getattr(self, "_wide_rows", (True, True, False)), inventory=inventory,
                                 side=getattr(self, "_wide_side", "right"),
                                 whole=widescreen.whole_frame(live, playfield),
                                 spells=eob3_pad.SPELLS in live)     # (step 109)

    PAD_ITEM_AT = (88, 104)                            # (gamepad.PAD_ITEM_AT: the bottom middle of the view)

    def _pointer_at(self) -> tuple[int, int]:
        """Where the pointer's picture goes on EOB3's screen: an item held with the controller on the
        inventory's framed slot, moving with it, or at the view's foot (our fix, as EOB1/2's
        gamepad.held_item_at); else where EOB3's pointer is."""
        if self._pad_visible and self.pad_map.look.holding():
            screen = self._pad_screen()
            if screen == "inventory" and not self.gambits_page:
                import eob3_pad
                rect = self.pad_map.slot
                if self.hires is not None:
                    rect = self.hires.stone_slot(rect) or rect
                x, y = eob3_pad.centre(rect)
                return int(x) - 4, int(y) - 4          # (over the slot, its corner still showing)
            if screen == "dungeon":
                return self.PAD_ITEM_AT
        if not self._pad_visible and self._mouse_seen is not None and self.hires is not None and self.hires.title_art():
            return self._mouse_seen
        return self.runtime.events.pointer()

    def _draw_wide_pointer(self, scr) -> None:
        """The game's pointer shape (an arrow, or the item held) at the window's mouse (or
        where the game's pointer shows, before the mouse has moved), at 6x the layout's size."""
        try:
            w, h, px, mask = scr.shape(*scr.pointer)
        except (KeyError, IndexError, ValueError):
            return
        pg = self.pg
        shape = pg.Surface((w, h), pg.SRCALPHA)
        pal = scr.palette
        for y in range(h):
            for x in range(w):
                k = y * w + x
                if mask[k]:
                    shape.set_at((x, y), pal[px[k]])
        k = 6 * self.wide.k
        size = (max(1, round(w * k)), max(1, round(h * k)))
        shape = self._pointer_picture(scr, size) or pg.transform.scale(shape, size)
        at = self.mouse_pos or self.wide.to_screen(self._pointer_at(), self.wide_state)
        self.canvas.blit(shape, at)

    def _draw_scaled_pointer(self, scr) -> None:
        """(E3-8c) The game's pointer drawn again over the replacements, at the canvas's scale."""
        try:
            w, h, px, mask = scr.shape(*scr.pointer)
        except (KeyError, IndexError, ValueError):
            return
        pg = self.pg
        cw, ch = self.game_size
        kx, ky = cw / 320, ch / 200
        shape = pg.Surface((w, h), pg.SRCALPHA)
        pal = scr.palette
        for y in range(h):
            for x in range(w):
                k = y * w + x
                if mask[k]:
                    shape.set_at((x, y), pal[px[k]])
        size = (max(1, round(w * kx)), max(1, round(h * ky)))
        shape = self._pointer_picture(scr, size) or pg.transform.scale(shape, size)
        x0, y0 = self._pointer_at()
        self.canvas.blit(shape, (round(x0 * kx), round(y0 * ky)))

    def _draw_pointer(self, frame, scr) -> None:
        try:
            w, h, px, mask = scr.shape(*scr.pointer)
        except (KeyError, IndexError, ValueError):
            return
        x0, y0 = self._pointer_at()
        pal = scr.palette
        for y in range(h):
            for x in range(w):
                k = y * w + x
                if mask[k] and 0 <= x0 + x < 320 and 0 <= y0 + y < 200:
                    frame.set_at((x0 + x, y0 + y), pal[px[k]])

    def pixel_fade(self, rect, intervals: int) -> None:
        """VFX_pixel_fade: dissolve from what's on show to what's been drawn, over
        `intervals` frames."""
        scr = self.runtime.screen
        if intervals <= 0:
            self.present()
            return
        import random
        x1, y1, x2, y2 = (max(0, rect[0]), max(0, rect[1]), min(319, rect[2]), min(199, rect[3]))
        new = bytes(scr.pixels)
        spots = [y * 320 + x for y in range(y1, y2 + 1) for x in range(x1, x2 + 1)]
        random.Random(0x1D5EED).shuffle(spots)
        shown = bytearray(new)                       # outside the rect: the new picture
        for y in range(y1, y2 + 1):                  # inside: what was on show
            shown[y * 320 + x1: y * 320 + x2 + 1] = self.last_frame[y * 320 + x1: y * 320 + x2 + 1]
        done = 0
        for step in range(intervals):
            upto = len(spots) * (step + 1) // intervals
            for k in spots[done:upto]:
                shown[k] = new[k]
            done = upto
            scr.pixels[:] = shown
            self.present()
            time.sleep(1 / 60)
            self.pg.event.pump()
        scr.pixels[:] = new
        self.present()                               # all of it, outside the rect too

    def close(self) -> None:
        self.stop_music()
        self.tracks.stop()
        self.display.uninstall()
        self.pg.display.quit()


class PadLook(eob3_pad.Look):
    """What the pad's rules ask about the game, read from EOB3's objects."""

    def __init__(self, host) -> None:
        self.host = host

    def holding(self) -> bool:
        scr = self.host.runtime.screen
        return scr.pointer is not None and scr.pointer != (scr.res.find("Icons"), 0)

    def usable(self, rect) -> bool:
        from aesop import party3
        rt = self.host.runtime
        inv = self.host._inventory()
        if inv is None or inv[1] < 0:
            return False
        S, base = rt.objects.statics(inv[1]), rt.objects.cls("PC").base
        slot = (eob3_pad.PACK + eob3_pad.BODY).index(rect)
        if slot >= party3.INVENTORY_SLOTS:
            return False
        kind = party3.item_kind(rt, party3._w(S, base + party3.INVENTORY + 2 * slot))
        return any(k in kind for k in eob3_pad.USE_IN_PLACE)

    def _ahead(self):
        from aesop import automap3, party3
        level, x, y, facing = party3.party_place(self.host.runtime)
        dx, dy = automap3.DELTAS[facing & 3]
        return level, x, y, x + dx, y + dy, facing & 3

    def floor(self, ahead: bool, side: int) -> bool:
        from aesop import automap3, gambits3, party3
        level, x, y, ax, ay, facing = self._ahead()
        x, y = (ax, ay) if ahead else (x, y)
        half = gambits3.lane(facing, side)
        ob = self.host.runtime.objects
        for i in range(100, len(ob.list)):
            if ob.lookup(i) < 0:
                continue
            S = ob.statics(i)
            if len(S) > party3.EREGION and (S[party3.EX], S[party3.EY], S[party3.ELVL]) == (x, y, level) \
                    and not automap3.taken(ob, i) \
                    and ob.is_a(ob.class_of(i), "items") and (S[party3.EREGION] >= 4 or S[party3.EREGION] in half):
                return True
        return False

    FEATURES, WINDOWS, MOST = 156, 132, 12                # (the kernel's own lists: what's drawn, each one's window)

    def features(self) -> list:
        rt = self.host.runtime
        ob = rt.objects
        S, base = ob.statics(0), ob.cls("kernel").base
        out = []
        for k in range(self.MOST):
            obj, window = (int.from_bytes(S[base + at + 2 * k:base + at + 2 * k + 2], "little")
                           for at in (self.FEATURES, self.WINDOWS))
            if obj == 0xFFFF or ob.lookup(obj) < 0:
                continue
            rect, cls = rt.events.window(window), ob.class_of(obj)
            if rect is not None:
                out.append((tuple(rect), "lock" if ob.is_a(cls, "locks") else "door" if ob.is_a(cls, "doors") else ""))
        return out

    def open_ahead(self) -> bool:
        from aesop import automap3
        level, _x, _y, ax, ay, _f = self._ahead()
        grid = automap3.read(self.host.runtime)
        b = ay * 32 + ax
        return 0 <= ax < 32 and 0 <= ay < 32 and len(grid) == 1024 and grid[b] == automap3.OPEN \
            and automap3.things(self.host.runtime, level).get(b) in (None, automap3.ITEM)

    def camp_menu(self) -> bool:
        from aesop import acts3
        return self.host._party() is not None and acts3.camp_menu(self.host.runtime) \
            and self.host.camp.page == "camp"      # (its other pages: B is Esc, a page back)

    def save_name(self) -> str | None:
        from aesop import acts3
        place = self.host._party()
        if place is None or acts3.naming_save(self.host.runtime) != "":
            return None
        import datetime
        d = datetime.datetime.now()
        return f"Level {place[0]} {d.day} {d:%b %H:%M}"

    def spell_page(self) -> bool:
        from aesop import acts3
        return self.host._party() is not None and acts3.spell_page(self.host.runtime)

    def spells(self) -> tuple:
        from aesop import acts3, party3
        rt = self.host.runtime
        mg = acts3.magic_object(rt)
        if mg is None:
            return 0, 0, 9, 0
        M, b = rt.objects.statics(mg), rt.objects.cls("magic").base
        kind, page = M[b + acts3.M_TYPE], M[b + acts3.M_PAGE]
        who = M[b + acts3.M_USER]
        if rt.objects.class_of(who) != "PC" or kind not in (acts3.MAGE, acts3.CLERIC):
            return 0, 0, 9, 0
        S, pc = rt.objects.statics(who), rt.objects.cls("PC").base
        tab = max(0, S[pc + acts3.SP_LVL + kind] - 1)            # (our fix: the level is the character's)
        first = pc + party3.SPELL_CNT + (110 if kind == acts3.CLERIC else 10) + 10 * tab
        lines = sum(S[first + k] for k in range(10))             # (as spell_list: a line per casting)
        return tab, max(0, lines - acts3.M_LINES * page), acts3.TABS[kind], page


FILMS = {1: "INTRO.GFF", 2: "LICH.GFF", 3: "DARK.GFF", 4: "FINALE.GFF"}   # (E3-7) CINE.EXE's numbers


def film_name(extras) -> str:
    """The film a launch of cine.exe asks for: the scripts pass argv-style ("cine.exe",
    "1", "1") - the first number is the film (CINE.EXE's own order: 1 INTRO, 2 LICH,
    3 DARK, 4 FINALE); a .GFF name is taken as it is; nothing: INTRO."""
    for e in extras or ():
        if str(e).upper().endswith(".GFF"):
            return str(e).upper()
    for e in extras or ():
        if str(e).strip().isdigit():
            return FILMS.get(int(e), "INTRO.GFF")
    return "INTRO.GFF"


def display_prefs(prefs: dict) -> tuple[bool, str]:
    """(the launcher's Screen and Scaling) -> (full screen, "sharp" | "smooth")."""
    scaling = prefs.get("scaling") if prefs.get("scaling") in ("sharp", "smooth") else "sharp"
    return bool(prefs.get("fullscreen")), scaling


def window_prefs(prefs: dict):
    """(E3-8c: the launcher's Size and 4:3 shape) -> (window size, full-screen size, 4:3), as EOB1/2's."""
    fs = bool(prefs.get("fullscreen"))
    win = prefs.get("window_size")
    full = prefs.get("fullscreen_size")
    return (None if fs or not win else tuple(win)), (tuple(full) if fs and full else None), bool(prefs.get("aspect"))


def arrival(res, level: int):
    """(Start level, testing) A square the party can stand on: the first open square (0xFF) of
    the level's map (EYE.RES resource level + 4), facing north; None if there's none."""
    try:
        d = res.entry(level + 4).data
    except Exception:                          # noqa: BLE001
        return None
    for y in range(1, 31):
        for x in range(1, 31):
            if len(d) == 1024 and d[y * 32 + x] == 0xFF:
                return x, y
    return None


START_CHOICES_EOB3 = ("intro", "title", "menu", "last", "original", "quick")


def run(data_dir=None, input_script=None, window=None, fullscreen=None, max_relaunches: int = 20,
        save_base=None, layout: str | None = None, aspect: bool | None = None,
        start: str | None = None, start_level=None, god: bool | None = None, graphics: str | None = None,
        smooth: bool | None = None, map_panel=False):
    """max_relaunches: relaunches in a row with no frame shown between (a loop, not a player)."""
    """EOB3's program chain in our window. Returns (exit code, Host)."""
    from aesop.bench import find_res, MISSING
    from aesop.boot import MODE_CINE, MODE_INTR, MODE_CHGN, BOOT_MODE_CELL
    from aesop.objects import ObjectSystem
    from aesop.res import ResFile, ResError
    from aesop.runtime import Relaunch, Quit
    from aesop.eye import EyeRuntime
    from aesop.savefiles import working_dir, SaveError
    from aesop.vm import Interpreter, VmError

    res_path = find_res(data_dir)
    if res_path is None:
        print(MISSING.replace("--aesop-bench", "--eob3"))
        return 1, None
    try:
        res = ResFile(res_path)
    except ResError as err:
        print(err)
        return 1, None
    try:
        import eob3_faces
        eob3_faces.use_segacd_faces(res)                 # (Portraits: Sega CD) the disc's faces, any View
    except Exception as err:                             # noqa: BLE001 (EOB3 keeps its own faces)
        print(f"[faces] Sega CD faces for EOB3: {err}")
    npc_faces = 0
    try:                                                 # (our fix) EOB2's joined characters have faces
        import launcher
        import settings
        eob2 = launcher.find_data_dir(settings.data_dir_for(settings.load(), "eob2"), "eob2")
        npc_faces = eob3_faces.use_eob2_npcs(res, eob2)
    except Exception as err:                             # noqa: BLE001 (no EOB2 folder: EOB3's 44-49)
        print(f"[faces] EOB2's characters for EOB3: {err}")
    try:
        save_dir = working_dir(res_path.parent, save_base)       # (E3-3) our copy, never the install's
    except (SaveError, OSError) as err:
        print(f"[eob3] {err}")
        return 1, None
    try:
        import settings
        prefs = settings.load()
    except Exception:                          # noqa: BLE001 (settings unreadable: a sharp window)
        prefs = {}
    remembered, scaling = display_prefs(prefs)
    layout = layout or prefs.get("layout") or "wide"          # (E3-8b) as EOB1/2's
    win_pref, full_pref, aspect_pref = window_prefs(prefs)
    h = Host(window=window or win_pref, fullscreen=remembered if fullscreen is None else fullscreen,
             input_script=input_script, scaling=scaling, layout=layout,
             fullscreen_size=full_pref, aspect=aspect_pref if aspect is None else aspect, map_panel=map_panel)
    import paths
    from aesop import savefiles
    h.save_base = save_base if save_base is not None else paths.save_dir()
    h.save_dir = save_dir
    # (the launcher's start rows come from game.py, as EOB1/2's: none given - the game's own start)
    start = start or "title"
    start = start if start in START_CHOICES_EOB3 else "title"
    god = bool(god)
    graphics = graphics or "original"
    h.god = god
    h.graphics = graphics
    h.eob2_npc_faces = bool(npc_faces)
    h.smooth_moves = bool(smooth)             # (step 107) Movement: Smooth - the view slides by depth
    if graphics in ("enhanced", "enhanced_smooth", "enhanced_ui"):   # (E3-8c) View → Enhanced (UI)
        import hud
        face_dirs = [d for d in [hud.segacd_face_folder()] if d]        # (Portraits: Sega CD) searched first
        h.use_replacements(res, face_dirs + paths.hires_dirs(None, "eob3"), smooth=graphics == "enhanced_smooth",
                           original_view=graphics == "enhanced_ui", faces=hud.FACE_STYLE != "original")
        if npc_faces and h.hires is not None:
            h.hires.reps.other_faces = {res.find(f"Portrait {n}"): f"eob2/portraits/npcs/{name}"
                                        for n, name in eob3_faces.EOB2_NPCS.items()}
    level = start_level
    level = level if isinstance(level, int) and 1 <= level <= 14 else None
    slot = None
    savefiles.repair_new_game(save_dir)          # (a Start level patch a killed run left behind)
    if start == "last":
        last = savefiles.last_saved(h.save_base)
        slot = last[0] if last else None
        start = "last" if slot else "title"
    elif start == "quick":
        savefiles.fresh_quick_start(res_path.parent, save_dir)
        slot = 1
    elif start == "original":
        savefiles.refresh_from_install(res_path.parent, save_dir)
    if level is not None and start in ("quick", "title", "menu", "intro"):
        place = arrival(res, level)
        if place is not None:
            if start == "quick":
                savefiles.patch_place(save_dir / "ITEMS_01.BIN", level, place[0], place[1], 0)
            savefiles.patch_new_game(save_dir, level, place[0], place[1])   # (a party made at the title)
    from aesop import saves3
    live = None                                  # (Continue) our quick save or autosave: straight in
    if start == "last" and slot in saves3.NAMES:
        live = slot if savefiles.slot_to_live(save_dir, slot) else None
        start = "title"                          # (damaged or gone: the title)
    h.plan_start(start, slot)
    h.load_timbres(res_path.parent)                              # (E3-5) the AdLib music's instruments
    h.eye_res = res_path                                         # (E3-6) EOB3's faces on the EOB2 screens
    mode = MODE_CINE if live is not None else MODE_INTR
    code = 0
    try:
        in_a_row = 0
        while True:
            if in_a_row >= max_relaunches:
                print("[eob3] the program keeps relaunching itself - stopping")
                code = 2
                break
            rt = EyeRuntime(res, save_dir, host=h)
            vm = Interpreter(None, rt)
            objects = ObjectSystem(res, vm)
            rt.attach(objects, vm)
            rt.mem[BOOT_MODE_CELL] = mode
            rt.live_slot, live = live, None
            h.bind(rt, vm)
            if h.god:
                h.set_god(True)                                  # (E3-8c) the launcher's god mode
            frames_before = h.frames
            try:
                objects.create_program(0, "start")
                break                              # start finished: "Abandon the Quest"
            except saves3.LoadSave as r:             # (our addition) F8, or QUICK / AUTO in the list
                in_a_row = 0
                h.before_load()
                live, mode = r.slot, MODE_CINE
                h.saves3.note = saves3.MSG_LOADED[r.slot]
            except Relaunch as r:
                in_a_row = in_a_row + 1 if h.frames == frames_before else 0
                program = r.program.lower()
                name = ("chgen" if ("chgen" in program or "chargen" in program)
                        else "cine" if "cine" in program else program)
                h.relaunches.append(name)
                if name == "chgen":                # (E3-6) "Gather a New Party"
                    h.created_party = h.create_party()
                    h.frames += 1                  # (creation was on screen: not a loop of relaunches)
                    mode = MODE_CHGN if h.created_party else MODE_INTR
                elif name == "cine":                 # (E3-7) a film: INTRO, DARK, LICH, FINALE
                    h.play_film(film_name(r.extras))
                    h.frames += 1
                    mode = r.mode or MODE_INTR
                else:
                    print(f"[eob3] launch {r.program!r}: unknown program - back to the menu")
                    mode = MODE_INTR
    except Quit:
        code = 0
    except VmError as err:
        print(f"[eob3] the scripts stopped: {err}")
        code = 2
    finally:
        savefiles.repair_new_game(save_dir)    # (Start level: the new game's file as it was)
        h.close()
    return code, h
