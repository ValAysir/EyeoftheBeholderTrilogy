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
launcher.py - The window before the game: which game, how to start, the
sound, music and movies, the display, and where the original game's files are.

Drawn at 1280x800 with Pygame (launcher_ui.py) from a layout every part
shares (launcher_layout.py); the options themselves are listed in
launcher_options.py - add one there and it appears. It uses its own font and
the games' cover art (launcher_art/), so it needs none of the games' files;
until a game's folder is found it shows a page asking where it is.

    Front      the three games as cards; Start (intro / title / menu /
               continue / original save / straight in), Sound, Music, Movies
    Display    window or full screen, its size, sharp or smooth scaling, the
               layout, the 4:3 shape, the map panel, the view and movement
    Advanced   god mode and the starting level (for testing), and whether to
               show this launcher next time

Mouse: click to open a list or flip a switch, the wheel scrolls lists and
steps values, right-click goes back. Keys: arrows or Tab to move, Enter or
Space to choose, Esc to go back (or quit), Enter on a game plays. Controller:
D-pad to move, A to choose, B to go back, Start to play. Everything is
remembered in saves/settings.json.
"""

from __future__ import annotations
import games

import os
from pathlib import Path

import display
import launcher_layout
import launcher_options
import settings
from assets import read_amiga_file, read_game_file

from launcher_options import START_CHOICES

S_LATER = "EOB3: takes effect in a later update."   # (E3-8c: Map panel, Movement)
S_BAD_DIR = "That isn't {}'s folder."           # (trilogy build: the game's short name)
S_NOT_PLAYABLE = "{} isn't playable yet."


# --- The game's files -------------------------------------------------------------------------

def valid_data_dir(path) -> bool:
    if not path:
        return False
    p = Path(path)
    if not p.is_dir():
        return False
    return games.current().recognise(p)


def find_data_dir(hint=None, game_id: str | None = None) -> str | None:
    """A game's folder (the current game's if none is named): the one given,
    the remembered one, or one found near this program (a folder holding the
    game's marker file - EOBDATA1.PAK for EOB1 - a few levels down)."""
    game = games.REGISTRY[game_id] if game_id else games.current()
    for c in (hint, settings.data_dir_for(settings.load(), game.id)):
        if c and Path(c).is_dir() and game.recognise(Path(c)):
            return str(c)
    import paths
    here = paths.app_dir()
    for root in (here, here.parent, here.parent.parent):
        base_depth = len(root.parts)
        for dirpath, dirnames, filenames in os.walk(root):
            if len(Path(dirpath).parts) - base_depth >= 4:
                dirnames[:] = []
            dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in ("__pycache__", "saves", "hires", "build")]
            if any(f.upper() == game.marker_file for f in filenames) and game.recognise(Path(dirpath)):
                return dirpath
    return None


def game_status(game_id, now_cfg):
    """(trilogy build) What the launcher shows for a game: (Amiga sound
    there, its latest save, an original save in its folder). The folder is
    the one the game will be played from: the remembered one, or one found
    next to the program (as find_data_dir; the Steam Deck's often is)."""
    if games.REGISTRY[game_id].engine == "aesop":   # (E3-8c) Continue: our last save; Original: the DOS EOB3's
        from aesop import savefiles
        import paths
        folder = find_data_dir(settings.data_dir_for(now_cfg, game_id), game_id)
        return (False, savefiles.last_saved(paths.save_dir()),
                bool(folder and savefiles.install_saves(folder)))
    import amiga
    import saveload
    folder = find_data_dir(settings.data_dir_for(now_cfg, game_id), game_id)
    if not folder:
        return False, None, False
    try:
        saveload.import_original(folder)
    except Exception:
        pass
    missing = amiga.AmigaSound.missing(lambda n: read_amiga_file(folder, n))
    if missing:                                 # (for the console: why there's no Amiga choice)
        from assets import amiga_folders
        where = amiga_folders(folder)
        print(f"[audio] {game_id}: no Amiga sound - "
              + (f"{len(missing)} file(s) missing from {where[0]} (e.g. {', '.join(missing[:3])})" if where
                 else f"no 'amiga' folder in {folder}"))
    return (not missing, saveload.latest_slot(), read_game_file(folder, "EOBDATA.SAV") is not None)


def browse_folder(initial=None) -> str | None:
    """The system's folder picker (Tkinter), if there is one. None if
    cancelled; False if there's no picker."""
    try:
        import tkinter
        from tkinter import filedialog
    except Exception:
        return False
    try:
        root = tkinter.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        path = filedialog.askdirectory(initialdir=initial or os.getcwd(),
                                       title="Where are the Eye of the Beholder files?")
        root.destroy()
        return path or None
    except Exception:
        return False


# --- The launcher's screen ---------------------------------------------------------------------

def _yes_no(on="On", off="Off"):
    return [(False, off), (True, on)]


class Launcher:
    """The launcher's state and input (no Pygame here: it takes camp.Event-like
    events on the 1280x800 launcher screen, so it can be tested without a
    window; launcher_ui.py draws it)."""

    def __init__(self, cfg: dict, desktop=(1920, 1080), fullscreen_modes=(), amiga_ok=True,
                 latest=None, original_ok=False, status=None):
        self.cfg = dict(cfg)
        self.cfg["game"] = games.current().id
        self.cfg["data_dirs"] = dict(self.cfg.get("data_dirs") or {})
        if self.cfg.get("data_dir") and not self.cfg["data_dirs"].get("eob1"):
            self.cfg["data_dirs"]["eob1"] = self.cfg["data_dir"]     # (an older settings file)
        self.status = status            # (trilogy build) (game id, cfg) -> (amiga_ok, latest, original_ok)
        self.desktop = desktop
        self.fullscreen_modes = [tuple(m) for m in fullscreen_modes]
        self.amiga_ok = amiga_ok
        self.latest = latest                    # (slot, name) or None
        self.original_ok = original_ok
        self.page = "front"                     # "front" | "display" | "advanced" (launcher_options.PAGES)
        self.dropdown = None                    # the open list (launcher_layout.Dropdown), or None
        self.focus = 0                          # into items()
        self.editing = None                     # the folder being typed, or None
        self.message = ""
        self._fit_sound()
        if not self._start_ok(self.cfg.get("start")):
            self.cfg["start"] = "intro"
        self.focus = self._card_index()

    def _segacd_ok(self) -> bool:
        """(our addition) The Sega CD disc is in the chosen game's folder (segacd/: segacd.py)."""
        folder = self.data_dir()
        if getattr(self, "_segacd_for", object()) != folder:
            import segacd
            self._segacd_for, self._segacd_found = folder, segacd.find_disc(folder) is not None
        return self._segacd_found

    def _face_disc_ok(self) -> bool:
        """(our addition) The Sega CD disc for the faces: in EOB1's folder, whichever game is chosen."""
        folder = settings.data_dir_for(self.cfg, "eob1")
        if getattr(self, "_face_disc_for", object()) != folder:
            import segacd
            self._face_disc_for, self._face_disc_found = folder, segacd.find_disc(folder) is not None
        return self._face_disc_found

    def data_dir(self) -> str | None:
        """(trilogy build) The chosen game's data folder."""
        return settings.data_dir_for(self.cfg, self.cfg["game"])

    # -- the choices --
    LATER_FOR_AESOP = ()   # (E3-8c: rows kept for a later step; Movement: step 107, Map panel: step 109)

    def applies(self, key) -> bool:
        """Does the chosen game use this option? (launcher_options.py)"""
        o = launcher_options.option(key)
        return o.applies(self) if o else True

    def all_choices(self, key):
        """Every choice, including those that can't be picked right now."""
        if key == "game":               # (trilogy build)
            return [(g.id, g.short) for g in games.REGISTRY.values()]
        o = launcher_options.option(key)
        return o.choices(self) if o else []

    def unavailable(self, key, value) -> str:
        """Why a choice can't be picked (or "")."""
        o = launcher_options.option(key)
        return o.unavailable(self, value) if o else ""

    def choices(self, key):
        """The choices that can be picked (the registry: launcher_options.py)."""
        return [c for c in self.all_choices(key) if not self.unavailable(key, c[0])]

    def _size_key(self):
        return "fullscreen_size" if self.cfg.get("fullscreen") else "window_size"

    def value(self, key):
        if key == "size":
            v = self.cfg.get(self._size_key())
            return list(v) if v else None
        if key == "graphics":
            g = self.cfg.get("graphics") or "original"
            if games.current().engine == "aesop":          # (E3-8c: no Wireframe for EOB3)
                return g if g in ("original", "enhanced", "enhanced_smooth", "enhanced_ui") else "original"
            return "wireframe" if self.cfg.get("wireframe") and g == "original" else g
        if key == "movies" and games.current().id != "eob1":      # (the Sega CD choices are EOB1's)
            return {"segacd": "original", "enhanced_segacd": "enhanced"}.get(self.cfg.get(key), self.cfg.get(key))
        return self.cfg.get(key)

    def value_label(self, key) -> str:
        v = self.value(key)
        for val, label in self.choices(key):
            if val == v:
                return label
        if key == "size" and v:
            return f"{v[0]}x{v[1]}"
        return "?"

    def step(self, key, d: int) -> None:
        ch = self.choices(key)
        if not ch:
            return
        vals = [c[0] for c in ch]
        v = self.value(key)
        i = vals.index(v) if v in vals else 0
        self.set_value(key, vals[(i + d) % len(vals)])

    def set_value(self, key, new) -> None:
        if key == "size":
            self.cfg[self._size_key()] = new
        elif key == "game":
            self.choose_game(new)
        elif key == "graphics":
            self.cfg["graphics"] = new
            self.cfg["wireframe"] = new == "wireframe"
        else:
            self.cfg[key] = new
            if key == "sound":
                self.cfg["sound_wish"] = None          # (their own choice now)
        if key in self.LATER_FOR_AESOP and games.current().engine == "aesop":
            self.message = S_LATER

    def _start_ok(self, start) -> bool:
        if start == "last":
            return self.latest is not None
        if start == "original":
            return self.original_ok
        return start in dict(START_CHOICES)

    # -- layout (launcher_layout.py: the one place that knows where things are) --
    def items(self):
        return launcher_layout.layout(self)

    def _card_index(self) -> int:
        items = self.items()
        for i, it in enumerate(items):
            if it.kind == "card" and it.key == self.cfg["game"]:
                return i
        return 0

    def choose_game(self, game_id: str) -> None:
        """(trilogy build) Switch the launcher to another game: its folder,
        its levels, its saves."""
        games.select(game_id)
        self.cfg["game"] = game_id
        self.message = ""
        lv = self.cfg.get("start_level", "start")
        if lv != "start" and not (isinstance(lv, int) and 1 <= lv <= games.current().num_levels):
            self.cfg["start_level"] = "start"
        if self.status is not None:
            found = find_data_dir(self.data_dir(), game_id)      # (our fix: only the first game's used to be looked for)
            if found and found != self.data_dir():
                self._keep_dir(game_id, found)
                settings.remember_data_dir(game_id, found)       # (the search is slow: once)
            self.amiga_ok, self.latest, self.original_ok = self.status(game_id, self.cfg)
            self._fit_sound()
            if games.current().engine != "aesop" and not self._start_ok(self.cfg.get("start")):
                self.cfg["start"] = "intro"
        self.dropdown = None

    def _fit_sound(self) -> None:
        """Amiga sound where this game has none is AdLib - but the wish for Amiga is kept ("sound_wish"), so a game
        that has it gets it back when the launcher switches to it (it used to stay AdLib)."""
        cfg = self.cfg
        if not self.amiga_ok and cfg.get("sound") == "amiga":
            cfg["sound"], cfg["sound_wish"] = "adlib", "amiga"
        elif self.amiga_ok and cfg.get("sound") == "adlib" and cfg.get("sound_wish") == "amiga":
            cfg["sound"] = "amiga"

    def _play(self):
        """(trilogy build) "play" - unless the chosen game isn't playable yet."""
        if not games.current().playable:
            self.message = S_NOT_PLAYABLE.format(games.current().short)
            return None
        return "play"

    def _is_toggle(self, key) -> bool:
        return len(self.all_choices(key)) == 2

    def _open(self, key) -> None:
        entries = self.all_choices(key)
        cur = self.value(key)
        idx = next((i for i, (v, _) in enumerate(entries) if v == cur), 0)
        self.dropdown = launcher_layout.Dropdown(key, idx, launcher_layout.open_top(idx, len(entries)))
        self.message = ""

    def _pick(self, idx) -> None:
        """Choose entry idx of the open list (if it can be picked)."""
        d = self.dropdown
        entries = self.all_choices(d.key)
        if not 0 <= idx < len(entries):
            return
        why = self.unavailable(d.key, entries[idx][0])
        if why:
            self.message = why
            return
        self.message = ""
        self.set_value(d.key, entries[idx][0])
        self.dropdown = None

    def _move_in_list(self, d: int) -> None:
        dd = self.dropdown
        entries = self.all_choices(dd.key)
        i = dd.index
        for _ in range(len(entries)):
            i = (i + d) % len(entries)
            if not self.unavailable(dd.key, entries[i][0]):
                break
        dd.index = i
        if i < dd.top:
            dd.top = i
        elif i >= dd.top + launcher_layout.VISIBLE:
            dd.top = i - launcher_layout.VISIBLE + 1
        dd.top = launcher_layout.clamp_top(dd.top, len(entries))

    def _go(self, page) -> None:
        self.page = page
        self.dropdown = None
        self.focus = 0
        self.message = ""

    def _back(self) -> None:
        link = self.page
        self._go("front")
        items = self.items()
        self.focus = next((i for i, it in enumerate(items) if it.kind == "page" and it.key == link),
                          self._card_index())

    def _activate(self, i, d=1):
        it = self.items()[i]
        if it.kind == "card":
            self.choose_game(it.key)
        elif it.kind == "option":
            if not self.applies(it.key):
                return None
            if self._is_toggle(it.key):
                self.step(it.key, d)
            else:
                self._open(it.key)
        elif it.kind == "page":
            self._go(it.key)
        elif it.kind == "files":
            return "browse"
        elif it.kind == "back":
            self._back()
        elif it.kind == "play":
            return self._play()
        elif it.kind == "quit":
            return "quit"
        return None

    def _move(self, d: int) -> None:
        """Up/down: the cards are one stop (on the chosen game's card)."""
        items = self.items()
        ncards = sum(1 for it in items if it.kind == "card")
        stops = [self._card_index()] if ncards else []
        stops += list(range(ncards, len(items)))
        cur = items[self.focus].kind == "card"
        pos = 0 if cur and ncards else (stops.index(self.focus) if self.focus in stops else 0)
        self.focus = stops[(pos + d) % len(stops)]

    def _hover_to(self, i) -> None:
        if i is not None:
            self.focus = i

    def send(self, ev):
        """An event: returns "play", "quit", "browse" or None.
        Positions are on the 1280x800 launcher screen."""
        if self.editing is not None:
            if ev.kind != "key":
                return None
            if ev.key == "enter":
                path, self.editing = self.editing.strip().strip('"'), None
                self.set_data_dir(path)
            elif ev.key == "esc":
                self.editing = None
            elif ev.key == "backspace":
                self.editing = self.editing[:-1]
            elif len(ev.key) == 1:
                self.editing += ev.key
            return None
        items = self.items()
        self.focus = max(0, min(self.focus, len(items) - 1))
        if self.dropdown is not None:
            return self._send_open(ev, items)
        if ev.kind == "move":
            self._hover_to(launcher_layout.hit(items, ev.x, ev.y))
        elif ev.kind == "click":
            i = launcher_layout.hit(items, ev.x, ev.y)
            if i is not None:
                self.focus = i
                return self._activate(i)
        elif ev.kind == "rclick":
            i = launcher_layout.hit(items, ev.x, ev.y)
            if i is not None and items[i].kind == "option":
                self.focus = i
                self.step(items[i].key, -1)
            elif self.page != "front":
                self._back()
        elif ev.kind == "wheel":
            i = launcher_layout.hit(items, ev.x, ev.y)
            if i is not None and items[i].kind == "option":
                self.focus = i
                self.step(items[i].key, 1 if ev.key == "down" else -1)
        elif ev.kind == "key":
            return self._send_key(ev.key, items)
        return None

    def _send_key(self, k, items):
        it = items[self.focus]
        if k == "esc":
            if self.page != "front":
                self._back()
                return None
            return "quit"
        if k == "back":
            if self.page != "front":
                self._back()
            return None
        if k == "play":
            return self._play()
        if k == "enter":
            if it.kind == "card":
                return self._play()
            return self._activate(self.focus)
        if k == " ":
            return self._activate(self.focus)
        if k in ("down", "tab"):
            self._move(1)
        elif k == "up":
            self._move(-1)
        elif k in ("left", "right"):
            d = -1 if k == "left" else 1
            if it.kind == "card":
                cards = [c for c in items if c.kind == "card"]
                j = next(n for n, c in enumerate(cards) if c.key == it.key)
                new = cards[(j + d) % len(cards)]
                self.choose_game(new.key)
                self.focus = self._card_index()
            elif it.kind == "option":
                if self.applies(it.key):
                    self.step(it.key, d)
            elif it.kind in ("play", "quit", "back"):
                kinds = [n for n, c in enumerate(items) if c.kind in ("play", "quit", "back")]
                if len(kinds) > 1:
                    self.focus = kinds[(kinds.index(self.focus) + d) % len(kinds)]
        return None

    def _send_open(self, ev, items):
        """Input while a list is open: it takes everything."""
        d = self.dropdown
        if ev.kind == "key":
            k = ev.key
            if k in ("esc", "back"):
                self.dropdown = None
            elif k == "play":
                self.dropdown = None
                return self._play()
            elif k in ("down", "tab"):
                self._move_in_list(1)
            elif k == "up":
                self._move_in_list(-1)
            elif k in ("enter", " "):
                self._pick(d.index)
        elif ev.kind == "move":
            i = launcher_layout.hit(items, ev.x, ev.y)
            if i is not None and items[i].kind == "choice" and not items[i].disabled:
                d.index = int(items[i].key)
        elif ev.kind == "click":
            i = launcher_layout.hit(items, ev.x, ev.y)
            if i is not None and items[i].kind == "choice":
                d.index = int(items[i].key)
                self._pick(d.index)
            elif i is None or items[i].kind != "choice":
                self.dropdown = None
        elif ev.kind == "rclick":
            self.dropdown = None
        elif ev.kind == "wheel":
            n = len(self.all_choices(d.key))
            d.top = launcher_layout.clamp_top(d.top + (1 if ev.key == "down" else -1), n)
        return None

    def _keep_dir(self, game_id: str, path) -> None:
        self.cfg["data_dirs"] = dict(self.cfg.get("data_dirs") or {}, **{game_id: str(path)})
        if game_id == "eob1":
            self.cfg["data_dir"] = str(path)              # (kept for older versions)

    def set_data_dir(self, path) -> bool:
        """The chosen game's folder - only if it really is that game's (trilogy build)."""
        if valid_data_dir(path):
            game_id = self.cfg["game"]
            self._keep_dir(game_id, path)
            self.message = ""
            if self.status is not None:                   # (our fix: as choose_game - EOB3 has no Amiga sound to ask for)
                settings.remember_data_dir(game_id, str(path))      # (at once, not only with Play)
                self.amiga_ok, self.latest, self.original_ok = self.status(game_id, self.cfg)
                self._fit_sound()
            return True
        self.message = S_BAD_DIR.format(games.current().short)
        return False


# --- Running it ------------------------------------------------------------------------------------

def view_transform(window) -> tuple:
    """How the 1280x800 launcher screen sits in a window: (scale, x, y) -
    as large as fits with its shape kept, centred (the rest is black)."""
    lw, lh = launcher_layout.LOGICAL
    scale = min(window[0] / lw, window[1] / lh)
    return scale, int((window[0] - lw * scale) // 2), int((window[1] - lh * scale) // 2)


def _logical(pos, view) -> tuple:
    scale, ox, oy = view
    return int((pos[0] - ox) / scale), int((pos[1] - oy) / scale)


def _pygame_event(pygame, e, view):
    """A Pygame event as the launcher's event (or None); `view` is view_transform's."""
    from camp import Event
    keys = {pygame.K_ESCAPE: "esc", pygame.K_RETURN: "enter", pygame.K_KP_ENTER: "enter",
            pygame.K_UP: "up", pygame.K_DOWN: "down", pygame.K_LEFT: "left", pygame.K_RIGHT: "right",
            pygame.K_TAB: "tab", pygame.K_BACKSPACE: "backspace", pygame.K_SPACE: " "}
    if e.type == pygame.KEYDOWN:
        if e.key in keys:
            return Event("key", key=keys[e.key])
        if e.unicode and e.unicode.isprintable():
            return Event("key", key=e.unicode)
    elif e.type == pygame.MOUSEMOTION:
        return Event("move", *_logical(e.pos, view))
    elif e.type == pygame.MOUSEBUTTONDOWN and e.button in (1, 3):
        return Event("click" if e.button == 1 else "rclick", *_logical(e.pos, view))
    elif e.type == getattr(pygame, "MOUSEWHEEL", None) and e.y:
        x, y = _logical(pygame.mouse.get_pos(), view)
        return Event("wheel", x, y, key="up" if e.y > 0 else "down")
    return None


def pad_keys(actions) -> list[str]:
    """(our addition) A game controller's actions as the launcher's keys:
    A does what's picked (Space), B closes a list or page ("back": it never
    quits), Start plays ("play"), Back quits (Esc), the D-pad and left stick
    move."""
    import gamepad
    out = []
    for a in actions:
        if a[0] == "face_tap" and len(a) > 3:
            if a[3] == "a":
                out.append(" ")
            elif a[3] == "b":
                out.append("back")
        elif a[0] == "inventory":
            out.append("play")
        else:
            out += gamepad.menu_keys([a])
    return out


def _present(pygame, screen, canvas, view) -> None:
    """The 1280x800 canvas onto the window, scaled and centred."""
    scale, ox, oy = view
    screen.fill((0, 0, 0))
    if scale == 1:
        screen.blit(canvas, (ox, oy))
    else:
        w, h = launcher_layout.LOGICAL
        screen.blit(pygame.transform.smoothscale(canvas, (max(1, round(w * scale)), max(1, round(h * scale)))),
                    (ox, oy))
    pygame.display.flip()


def _ask_for_files(pygame, screen, clock, start_path, view_ui) -> str | None:
    """Where are the game's files? Returns a valid folder, or None to quit."""
    import launcher_ui
    canvas = pygame.Surface(launcher_layout.LOGICAL)
    path = start_path or ""
    message = ""
    while True:
        screen = pygame.display.get_surface() or screen
        view = view_transform(screen.get_size())
        items = view_ui.draw_first_run(canvas, path, message)
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return None
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    return None
                if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    p = path.strip().strip('"')
                    if valid_data_dir(p):
                        return p
                    message = S_BAD_DIR.format(games.current().short)
                elif e.key == pygame.K_BACKSPACE:
                    path = path[:-1]
                elif e.unicode and e.unicode.isprintable():
                    path += e.unicode
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                x, y = _logical(e.pos, view)
                i = launcher_layout.hit(items, x, y)
                if i is not None and items[i].key == "browse":
                    chosen = browse_folder(path)
                    if chosen is False:
                        message = "No folder picker here: type the folder instead."
                    elif chosen:
                        if valid_data_dir(chosen):
                            return chosen
                        path, message = chosen, S_BAD_DIR.format(games.current().short)
                elif i is not None and items[i].key == "quit":
                    return None
        _present(pygame, screen, canvas, view)
        clock.tick(30)


def run(cfg: dict) -> dict | None:
    """Show the launcher; returns the chosen settings (also saved), or None
    to quit. Pygame must be initialised."""
    import pygame
    from launcher_ui import LauncherUI

    desktop = display.desktop_size()
    lw, lh = launcher_layout.LOGICAL
    fit_scale = min(1.0, (desktop[0] - 40) / lw, (desktop[1] - 120) / lh)
    import paths
    paths.set_window_icon(pygame)
    screen = pygame.display.set_mode((round(lw * fit_scale), round(lh * fit_scale)), pygame.RESIZABLE)
    pygame.display.set_caption("Eye of the Beholder")
    pygame.mouse.set_visible(True)
    clock = pygame.time.Clock()
    view_ui = LauncherUI()
    try:
        pygame.joystick.init()
        view_ui.pad = pygame.joystick.get_count() > 0
    except Exception:
        pass

    # (trilogy build) the chosen game's folder; while it has none, another
    # game's (switching to it); with none at all, ask for the chosen game's.
    game_id = cfg.get("game") or games.current().id
    games.select(game_id)
    data_dir = find_data_dir(settings.data_dir_for(cfg, game_id), game_id)
    if data_dir is None:
        for other in games.REGISTRY:
            data_dir = find_data_dir(settings.data_dir_for(cfg, other), other) if other != game_id else None
            if data_dir:
                game_id = other
                games.select(game_id)
                break
    if data_dir is None:
        data_dir = _ask_for_files(pygame, screen, clock, settings.data_dir_for(cfg, game_id), view_ui)
        if data_dir is None:
            return None
    dirs = dict(cfg.get("data_dirs") or {}, **{game_id: str(data_dir)})
    cfg = dict(cfg, game=game_id, data_dirs=dirs)
    if game_id == "eob1":
        cfg["data_dir"] = str(data_dir)

    try:
        modes = [m for m in pygame.display.list_modes() if m[0] >= 640 and m[1] >= 400] \
            if pygame.display.list_modes() not in (-1, None) else []
    except Exception:
        modes = []
    modes = list(dict.fromkeys(tuple(m) for m in modes))[:10]
    status = game_status
    amiga_ok, latest, original_ok = status(game_id, cfg)
    ui = Launcher(cfg, desktop, modes, amiga_ok=amiga_ok, latest=latest, original_ok=original_ok,
                  status=status)
    from controllers import MenuPad
    pad = MenuPad()                    # (our addition) a game controller (e.g. a Steam Deck's)
    canvas = pygame.Surface(launcher_layout.LOGICAL)

    while True:
        screen = pygame.display.get_surface() or screen          # (the window may have been resized)
        view = view_transform(screen.get_size())
        events = []
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return None
            if e.type == pygame.KEYDOWN and e.key == pygame.K_F11:
                pygame.display.toggle_fullscreen()
                continue
            if pad.handle(e):
                view_ui.pad = True
                continue
            events.append(_pygame_event(pygame, e, view))
        dt = clock.tick(30)
        from camp import Event
        events += [Event("key", key=k) for k in pad_keys(pad.pad.tick(dt))]
        for ev in events:
            if ev is None:
                continue
            result = ui.send(ev)
            if result == "quit":
                return None
            if result == "play":
                settings.save(**ui.cfg)
                return ui.cfg
            if result == "browse":
                chosen = browse_folder(ui.data_dir())
                if chosen is False:
                    ui.editing = str(ui.data_dir() or "")
                elif chosen:
                    ui.set_data_dir(chosen)
        view_ui.draw(ui, canvas)
        _present(pygame, screen, canvas, view)
