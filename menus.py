# Eye of the Beholder clone in Python
# Copyright (C) 2026 The EOB Python clone authors
#
# Portions of this file are based on ScummVM's kyra engine
# (https://www.scummvm.org), Copyright (C) the ScummVM Team, licensed
# under the GNU General Public License version 3 or later.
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
menus.py - The main menu, the save and load menus, and the defeat screen.

  * The main menu (on the title picture): LOAD GAME IN PROGRESS, START A
    NEW PARTY, EXIT TO DOS (EoBEngine::mainMenu).
  * The save and load menus: six slots, as ScummVM gives EOB1 (the original
    has one save only): GUI_EoB::runSaveMenu / runLoadMenu and
    selectSaveSlotDialog. Saving asks for a name (and, over an existing
    save, "Are you sure you wish to SAVE the game?").
  * When the whole party is down: the defeat message, then the load menu
    (checkPartyStatus / checkPartyStatusExtra).

The dialogs are generators in the camp's style (camp.py): they yield the
view to draw and receive camp.Event values. `Dialog` runs one in place of
the camp (game.camp), so the game's loop and renderer handle it the same.
"""

from __future__ import annotations

import games
import hud as H
import saveload
from camp import TICK, Event, menu_box, text

WHITE, LIGHT_RED, DARK_RED, BLUE = H.WHITE, H.LIGHT_RED, H.DARK_RED, 2

S_CANCEL, S_EMPTY, S_SAVE_TITLE, S_LOAD_TITLE = "Cancel", "Empty Slot", "Save Game", "Load Game"
S_SLOT_EMPTY = "There is no game\rsaved in that slot!"
S_NO_NAME = " You must specify\r a name for your\r save game!"
S_SURE_SAVE = " Are you sure you\r wish to SAVE the\r game?"
S_SAVED = "\r   Game saved."
S_SAVE_FAILED = "\r Save game\r failure!"
S_LOAD_FAILED = "\r Load game\r failure!"
S_DEFEAT = ("All of your party has been defeated.  The minions of evil will be able to carry "
            "out their plans unhindered!")
# (trilogy build) the main menu's lines are each game's: T.MAIN_MENU

BOX = (8, 20, 160, 56)              # screen dim 11: message and question boxes
QUICK_BUTTON = 7                    # (load menu) the quick save's button
S_QUICK = "Quick Save"
AUTO_BUTTON = 8                     # (load menu, our addition) the autosave's button
S_AUTO = "Autosave"
S_QUICK_SHORT, S_AUTO_SHORT = "Quick", "Auto"      # (when both are there)
NAME_MAX = 19


def _in(ev, x, y, w, h) -> bool:
    return x <= ev.x < x + w and y <= ev.y < y + h


# --- Message and question boxes --------------------------------------------------------

class MessageView:
    """messageDialog: a box with a message and an OK button."""

    def __init__(self, message, under=None, colour=LIGHT_RED):
        self.message, self.under, self.colour = message, under, colour
        self.pressed = False
        x, y, w, h = BOX
        self.button = (x + w - (16 + 16), y + h - 19, 2 * 8 + 7, 14)

    def draw(self, buf, hud):
        if self.under is not None:
            self.under.draw(buf, hud)
        x, y, w, h = BOX
        menu_box(buf, x, y, w, h)
        text(buf, hud.font8, self.message, x + 5, y + 5)
        bx, by, bw, bh = self.button
        menu_box(buf, bx, by, bw, bh, self.pressed)
        text(buf, hud.font8, "OK", bx + 4, by + 3, self.colour)


def message(msg, under=None, colour=LIGHT_RED):
    view = MessageView(msg, under, colour)
    while True:
        ev = yield view
        if ev.kind == "click" and _in(ev, *view.button):
            break
        if ev.kind == "key" and ev.key in ("enter", " ", "o", "O"):
            break
    view.pressed = True
    yield from _show(view, 80)
    view.pressed = False


def _show(view, ms):
    while ms > 0:
        ev = yield view
        if ev.kind == "tick":
            ms -= ev.dt


class QuestionView:
    """confirmDialogue2: a box with a question and Yes / No."""

    def __init__(self, question, under=None):
        self.question, self.under = question, under
        x, y, w, h = BOX
        self.buttons = ((x + 8, y + h - 21, 32, 14), (x + w - 32, y + h - 21, 32, 14))
        self.highlight = 0
        self.pressed = -1

    def draw(self, buf, hud):
        if self.under is not None:
            self.under.draw(buf, hud)
        x, y, w, h = BOX
        menu_box(buf, x, y, w, h)
        text(buf, hud.font8, self.question, x + 5, y + 5)
        for i, (bx, by, bw, bh) in enumerate(self.buttons):
            menu_box(buf, bx, by, bw, bh, self.pressed == i)
            label = ("Yes", "No")[i]
            text(buf, hud.font8, label, bx + 16 - len(label) * 4 + 1, by + 3,
                 LIGHT_RED if i == self.highlight else WHITE)


def question(q, under=None):
    """True for Yes."""
    view = QuestionView(q, under)
    while True:
        ev = yield view
        if ev.kind in ("move", "click"):
            hit = next((i for i, b in enumerate(view.buttons) if _in(ev, *b)), None)
            if hit is not None:
                view.highlight = hit
                if ev.kind == "click":
                    break
        elif ev.kind == "key":
            if ev.key in ("enter", " "):
                break
            if ev.key in ("left", "right"):
                view.highlight ^= 1
            elif ev.key in ("n", "N", "esc"):
                view.highlight = 1
                break
            elif ev.key in ("y", "Y"):
                view.highlight = 0
                break
    view.pressed = view.highlight
    yield from _show(view, 80)
    return view.highlight == 0


# --- The slot menu -------------------------------------------------------------------------

class SlotView:
    """selectSaveSlotDialog: six slots and Cancel, in the 176x144 menu area."""

    def __init__(self, title, names, x=0, y=0, under=None, quick=False, auto=False):
        self.title, self.names, self.x, self.y, self.under = title, names, x, y, under
        self.quick = quick            # (load menu) a Quick Save button beside Cancel
        self.auto = auto              # (load menu, our addition) and an Autosave button
        self.highlight = 0
        self.pressed = -1
        self.editing = None           # (slot, text, cursor position, cursor shown)

    def buttons(self):
        """In keyboard order: the six slots, the quick save, Cancel."""
        return [0, 1, 2, 3, 4, 5] + ([QUICK_BUTTON] if self.quick else []) \
            + ([AUTO_BUTTON] if self.auto else []) + [6]

    def slot_rect(self, i):
        if i in (QUICK_BUTTON, AUTO_BUTTON):
            if self.quick and self.auto:           # (both: half the room each)
                return self.x + (4 if i == QUICK_BUTTON else 61), self.y + 126, 53, 14
            return self.x + 4, self.y + 126, 110, 14
        if i >= 6:
            return self.x + 118, self.y + 126, 53, 14
        return self.x + 4, self.y + 20 + i * 17, 167, 14

    def slot_at(self, ev):
        for i in self.buttons():
            if _in(ev, *self.slot_rect(i)):
                return i
        return -1

    def draw(self, buf, hud):
        if self.under is not None:
            self.under.draw(buf, hud)
        f = hud.font8
        menu_box(buf, self.x, self.y, 176, 144)
        text(buf, f, self.title, self.x + 52, self.y + 5)
        for i in self.buttons():
            bx, by, bw, bh = self.slot_rect(i)
            menu_box(buf, bx, by, bw, bh, self.pressed == i)
            both = self.quick and self.auto
            label = (S_QUICK_SHORT if both else S_QUICK) if i == QUICK_BUTTON \
                else (S_AUTO_SHORT if both else S_AUTO) if i == AUTO_BUTTON \
                else S_CANCEL if i == 6 else (self.names[i] or S_EMPTY)
            if self.editing is not None and self.editing[0] == i:
                continue
            text(buf, f, label[:20], bx + 4, by + 3, LIGHT_RED if i == self.highlight else WHITE)
        if self.editing is not None:
            slot, name, pos, shown = self.editing
            fx, fy = self.x + 8, self.y + slot * 17 + 23
            H._fill(buf, fx - 2, fy, fx + 160, fy + 8, H.FILL)
            text(buf, f, name, fx, fy, BLUE)
            if shown:
                ch = name[pos] if pos < len(name) else " "
                cx = fx + pos * 8
                H._fill(buf, cx, fy, cx + 7, fy + 7, DARK_RED)
                f.draw(buf, ch, cx, fy, BLUE)


def select_slot(view):
    """Returns 0-5, 6 for Cancel, or QUICK_BUTTON for the quick save."""
    while True:
        ev = yield view
        done = False
        order = view.buttons()
        k = order.index(view.highlight) if view.highlight in order else 0
        if ev.kind == "key":
            if ev.key in ("enter", " "):
                done = True
            elif ev.key == "esc":
                view.highlight, done = 6, True
            elif ev.key == "down":
                view.highlight = order[min(len(order) - 1, k + 1)]
            elif ev.key == "up":
                view.highlight = order[max(0, k - 1)]
            elif ev.key in ("left", "right") and view.highlight in (QUICK_BUTTON, AUTO_BUTTON) \
                    and view.quick and view.auto:        # (our addition: side by side)
                view.highlight = AUTO_BUTTON if view.highlight == QUICK_BUTTON else QUICK_BUTTON
        elif ev.kind in ("move", "click"):
            i = view.slot_at(ev)
            if i >= 0:
                view.highlight = i
                done = ev.kind == "click"
        if done:
            view.pressed = view.highlight
            yield from _show(view, 80)
            view.pressed = -1
            return view.highlight


def default_name(game, now=None) -> str:
    """(our addition) A name for a save given none (Enter on an empty name -
    e.g. with a controller): the level and the time, "Level 3 8 Nov 11:12".
    A game that names its places (EOB2) gives the place alone - there isn't
    room for the time too."""
    import datetime
    d = now or datetime.datetime.now()
    n = getattr(game, "level_number", None)
    stamp = f"{d.day} {d:%b %H:%M}"
    if n is None:
        return stamp
    if games.current().places:
        return games.short_place_name(n, getattr(getattr(game, "level", None), "sub", 0), NAME_MAX)
    name = f"Level {n} {stamp}"
    return name if len(name) <= NAME_MAX else f"Lv{n} {stamp}"[:NAME_MAX]


def edit_name(view, slot, name, default=None):
    """getTextInput for a save's name (capitals, 19 letters). None = Esc.
    (Our addition: with the enhanced graphics' font, small letters kept;
    Enter on an empty name gives `default` when there is one.)"""
    keep_case = H.TEXT_WIDTH is not None
    chars = list(name[:NAME_MAX])
    pos = min(len(chars), NAME_MAX - 1)
    shown, clock = True, 0
    while True:
        view.editing = (slot, "".join(chars), pos, shown)
        ev = yield view
        if ev.kind == "tick":
            clock += ev.dt
            if clock >= 4 * TICK:
                clock = 0
                shown = not shown
            continue
        if ev.kind != "key":
            continue
        k = ev.key
        if k == "enter":
            view.editing = None
            return "".join(chars).strip() or (default or "")
        if k == "esc":
            view.editing = None
            return None
        if k == "backspace":
            if pos > 0:
                del chars[pos - 1]
                pos -= 1
        elif k == "left":
            pos = max(0, pos - 1)
        elif k == "right":
            if pos < len(chars) and pos < NAME_MAX - 1:
                pos += 1
        elif len(k) == 1 and 31 < ord(k) < 126 and not (k == " " and pos == 0):
            ch = k if keep_case else k.upper()
            if pos < len(chars):
                chars.insert(pos, ch)
                del chars[NAME_MAX:]
            else:
                chars = chars[:pos] + [ch]
            pos = min(pos + 1, NAME_MAX - 1)


def save_menu(game, under=None, before_save=None):
    """runSaveMenu: pick a slot, name it, save. True when saved."""
    while True:
        names = saveload.slot_names()
        view = SlotView(S_SAVE_TITLE, names, under=under)
        slot = yield from select_slot(view)
        if slot >= 6:
            return False
        name = names[slot] or ""
        if names[slot] is not None:
            if not (yield from question(S_SURE_SAVE, view)):
                continue
        while True:
            name = yield from edit_name(view, slot, name, default_name(game))
            if name is None:
                break
            if name:
                break
            yield from message(S_NO_NAME, view)
            name = ""
        if name is None:
            continue
        if before_save is not None:
            before_save()
        if saveload.save_slot(game, slot, name):
            return True
        import games
        yield from message(games.text("S_SAVE_FAILED", S_SAVE_FAILED), view)
        return False


def load_menu(under=None, x=0, y=0):
    """runLoadMenu: pick a saved game. Returns its slot, or None."""
    while True:
        names = saveload.slot_names()
        view = SlotView(S_LOAD_TITLE, names, x, y, under, quick=saveload.has_quick_save(),
                        auto=saveload.has_auto_save())
        slot = yield from select_slot(view)
        if slot == QUICK_BUTTON:
            return saveload.QUICK_SLOT
        if slot == AUTO_BUTTON:
            return saveload.AUTO_SLOT
        if slot >= 6:
            return None
        if names[slot] is None:
            yield from message(S_SLOT_EMPTY, view)
            continue
        return slot


# --- A dialog in place of the camp -------------------------------------------------------

class Dialog:
    """Runs one of the generators above over the play screen, with the
    camp's interface (send / tick / draw / done), so it can sit in
    game.camp. `result` is what the generator returned."""

    def __init__(self, gen):
        self._gen = gen
        self.view = None
        self.done = False
        self.result = None
        self.frame_clock = 0
        self.quit_game = False
        self.load_slot = None
        self.to_main_menu = False
        self._step(None)

    def _step(self, ev):
        try:
            self.view = self._gen.send(ev) if ev is not None else next(self._gen)
        except StopIteration as stop:
            self.done = True
            self.result = stop.value
            self.finish(stop.value)

    def finish(self, value):
        pass

    def send(self, ev: Event) -> None:
        if not self.done:
            self._step(ev)

    def tick(self, dt: int) -> None:
        self.frame_clock += dt
        self.send(Event("tick", dt=dt))

    def draw(self, buf, hud) -> None:
        if self.view is not None:
            self.view.draw(buf, hud)


class DefeatView:
    """The defeat message over the bottom of the screen."""

    def draw(self, buf, hud):
        H.draw_box(buf, 0, 121, 320, 79, H.FRAME_LIGHT, H.FRAME_DARK, H.FILL, key="ui/layout/npc_box")
        import games
        words, lines, line = games.text("S_DEFEAT", S_DEFEAT).replace("\r", " ").split(), [], ""
        for w in words:
            if len(line) + len(w) + 1 > 50 and line:
                lines.append(line)
                line = w
            else:
                line = f"{line} {w}" if line else w
        lines.append(line)
        for i, ln in enumerate(lines):
            hud.font6.draw(buf, ln, 8, 125 + i * 7, WHITE)


def _defeat():
    view = DefeatView()
    while True:
        ev = yield view
        if ev.kind in ("click", "rclick", "key"):
            break
    slot = yield from load_menu()
    return slot


class DefeatDialog(Dialog):
    """The party is down: the message, then the load menu. A chosen save
    is loaded; Cancel goes back to the main menu (the original quits)."""

    def __init__(self):
        super().__init__(_defeat())

    def finish(self, value):
        if value is None:
            self.to_main_menu = True
        else:
            self.load_slot = value


# --- The main menu -------------------------------------------------------------------------

class MainMenuView:
    """(trilogy build) Each game's lines and place: T.MAIN_MENU, T.MAIN_MENU_XY."""

    def __init__(self, background):
        from games import T
        self.background = background
        self.items = list(T.MAIN_MENU)
        self.actions = list(T.MAIN_MENU_ACTIONS)
        self.x, self.y = T.MAIN_MENU_XY
        self.cur = 0
        self.flash = None             # (item, colour) while a choice flashes

    def draw(self, buf, hud):
        buf[:] = self.background
        f = hud.font8
        for i, s in enumerate(self.items):
            y = self.y + i * 8
            text(buf, f, s, self.x, y, WHITE)
            if i == self.cur:
                f.draw(buf, s, self.x, y, LIGHT_RED)
        if self.flash is not None:
            i, colour = self.flash
            f.draw(buf, self.items[i], self.x, self.y + i * 8, colour)


def _main_menu(view):
    n = len(view.items)
    while True:
        ev = yield view
        result = None
        if ev.kind in ("move", "click"):
            if view.x <= ev.x < view.x + 168 and view.y <= ev.y < view.y + n * 8:
                view.cur = (ev.y - view.y) // 8
                if ev.kind == "click":
                    result = view.cur
        elif ev.kind == "key":
            if ev.key == "up":
                view.cur = (view.cur - 1) % n
            elif ev.key == "down":
                view.cur = (view.cur + 1) % n
            elif ev.key in ("enter", " "):
                result = view.cur
            elif ev.key in ("home", "pageup"):
                view.cur = 0
            elif ev.key in ("end", "pagedown"):
                view.cur = n - 1
        if result is None:
            continue
        for _ in range(3):             # the choice flashes
            view.flash = (result, LIGHT_RED)
            yield from _show(view, 32)
            view.flash = (result, WHITE)
            yield from _show(view, 32)
        view.flash = None
        action = view.actions[result]
        if action == "load":
            slot = yield from load_menu(view)
            if slot is None:
                continue
            return ("load", slot)
        return (action, None)


def main_menu_background(data_dir) -> tuple[bytearray, list]:
    """INTRO.CPS with the menu's boxes (EOB1 DOS's title-screen settings).
    (trilogy build) EOB2: MENU.CPS with its own palette (DarkMoonEngine::mainMenu;
    the shaded rectangle is the FM Towns version's only)."""
    from games import T
    if T.MAIN_MENU_PICTURE:
        from assets import read_game_file
        from formats import decode_cps, load_palette
        pixels, pal = decode_cps(read_game_file(data_dir, T.MAIN_MENU_PICTURE))
        return bytearray(pixels), load_palette(pal)
    buf, palette = intro_picture(data_dir)
    _menu_boxes(buf)
    return buf, palette


def intro_picture(data_dir):
    from assets import load_image
    img = load_image(data_dir, "INTRO.CPS", "EOBPAL.COL")
    return bytearray(img.pixels), img.palette


def _menu_boxes(buf) -> None:
    back = buf[0]
    H._fill(buf, 0, 159, 319, 199, back)
    H.draw_box(buf, 77, 165, 173, 29, 14, 13, 12)
    H.draw_box(buf, 76, 164, 175, 31, 14, 13, None)


INTRO_KEYS = ("ui/menus/main_menu_background", "ui/sheets/INTRO_CPS", "screens/INTRO_CPS")


def load_menu_sound(data_dir) -> None:
    """(trilogy build) The main menu's sound file, if the game has one
    (EOB2: DarkMoonEngine::mainMenu's loadSoundFile(0), INTRO.ADL)."""
    import audio
    from games import T
    if T.MENU_SOUND_FILE:
        audio.use_sound_file(T.MENU_SOUND_FILE, data_dir)


def run_main_menu(screen, clock, data_dir, hud, scale: int = 3):
    """Show the main menu in the window. Returns ("load", slot), ("new",
    None) or ("quit", None)."""
    import pygame
    import audio
    import drawlist
    from renderer import ScreenPresenter
    from games import T
    # (trilogy build, E12) EOB1's intro picture only where the menu is drawn on it; EOB2 has
    # its own MENU.CPS (and EOB1's palette isn't among its files)
    intro = None if T.MAIN_MENU_PICTURE else intro_picture(data_dir)[0]
    background, palette = main_menu_background(data_dir)
    presenter = ScreenPresenter(screen, scale)
    load_menu_sound(data_dir)
    audio.song("menu")                 # (our addition: music/menu in the hi-res folders, if there)
    view = MainMenuView(background)
    dialog = Dialog(_main_menu(view))
    names = {pygame.K_ESCAPE: "esc", pygame.K_UP: "up", pygame.K_DOWN: "down", pygame.K_LEFT: "left",
             pygame.K_RIGHT: "right", pygame.K_RETURN: "enter", pygame.K_KP_ENTER: "enter",
             pygame.K_BACKSPACE: "backspace", pygame.K_HOME: "home", pygame.K_END: "end",
             pygame.K_PAGEUP: "pageup", pygame.K_PAGEDOWN: "pagedown"}
    pygame.mouse.set_visible(True)
    buf = bytearray(background)
    from controllers import MenuPad
    pad = MenuPad()                    # (our addition) a game controller as keys
    try:
        while not dialog.done:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return ("quit", None)
                if pad.handle(event):
                    continue
                if event.type == pygame.KEYDOWN:
                    if event.key in names:
                        dialog.send(Event("key", key=names[event.key]))
                    elif event.unicode and event.unicode.isprintable():
                        dialog.send(Event("key", key=event.unicode))
                elif event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEMOTION):
                    pos = presenter.to_game(event.pos)
                    if pos is not None:
                        if event.type == pygame.MOUSEMOTION:
                            dialog.send(Event("move", *pos))
                        elif event.button in (1, 3):
                            dialog.send(Event("click" if event.button == 1 else "rclick", *pos))
            dt = clock.tick(30)
            for key in pad.keys(dt):
                if not dialog.done:
                    dialog.send(Event("key", key=key))
            dialog.tick(dt)
            audio.update()
            presenter.show(*draw_main_menu(buf, intro, background, palette, dialog, hud, presenter.enhanced))
        return dialog.result
    finally:
        presenter.close()


def draw_main_menu(buf, intro, background, palette, dialog, hud, record: bool):
    """One frame of the main menu: (frame, palette, ops noted - or None)."""
    import drawlist
    rec = None
    if record:                          # (enhanced graphics: note the picture and the boxes too)
        from games import T
        rec = drawlist.begin(buf)
        if T.MAIN_MENU_PICTURE:                 # (trilogy build) EOB2: MENU.CPS as it is
            buf[:] = background
            rec.image(("ui/menus/main_menu_background", "screens/MENU_CPS"), 320, 200, bytes(background), 0, 0,
                      alpha=True)
        else:
            buf[:] = intro
            rec.image(INTRO_KEYS, 320, 200, bytes(intro), 0, 0, alpha=True)
            _menu_boxes(buf)
    buf[:] = background
    dialog.draw(buf, hud)
    if rec is not None:
        drawlist.end()
    return buf, palette, rec.ops if rec is not None else None
