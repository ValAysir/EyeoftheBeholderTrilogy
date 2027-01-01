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
aesop.camp3 - (our addition, as EOB1/2's camp.py) EOB3's camp menu in three pages: the camp's own
lines, Preferences and Game Options, in the small font; and hands that don't go on resting behind it.

The camp's menu is one of EOB3's "menu" objects, its lines in its statics. While it shows, ours
are there (the arrays hold 16); whenever the scripts are to do something with it, theirs are put
back with their own line number chosen (`_hand_back`), and ours again when they next show it.
"""
from __future__ import annotations

from aesop import acts3, journal3, party3

CAMP_MENU = 151                                  # (word) the camp's statics: its menu object
THEIRS, REST = 11, 604                           # EOB3's lines; "Rest"'s string number
SELECT, NCHOICES, CHOICE_Y, COLOUR, JUSTIFY, TITLES, LINES_END, FONT = 0, 5, 6, 38, 70, 102, 166, 176   # menu's statics
SMALL, HEAD = "6x8 font", "Ornate font"
OURS = 0x7E10                                    # (string numbers EYE.RES doesn't have: a page's lines)
HEAD_WINDOW, HEAD_BOX, HEAD_COLOUR = 98, (4, 4, 171, 13), 144
TOP, PITCH, FOOT = 17, 12, 106                   # the first line, from line to line, the last at most
HEALED, SPELLS, JOURNAL, BACK, ORGANISE = "healed", "spells", "journal", "back", "organise"
MAIN, PREFS, OPTIONS = "camp", "prefs", "options"
TITLE = {MAIN: "Camp", PREFS: "Preferences", OPTIONS: "Game Options"}
# a line: (its words or the name of what tells them, what it does: EOB3's own line, a page, or ours)
PRAY, MEMORIZE, SCRIBE, DROP, BREAK, SAVE, LOAD, SOUNDS, NUMBERS, QUIT = 1, 2, 3, 4, 5, 6, 7, 8, 9, 10
PAGES = {
    MAIN: (("Rest", SPELLS), ("Rest Until Healed", HEALED), ("Pray for Spells", PRAY), ("Memorize Spells", MEMORIZE),
           ("Scribe Scroll", SCRIBE), ("Organise Party", ORGANISE), (journal3.S_JOURNAL, JOURNAL), ("Preferences", PREFS), ("Game Options", OPTIONS),
           ("Break Camp", BREAK)),
    PREFS: (("numbers", NUMBERS), ("tunes", "tunes"), ("volume", "volume"), ("sounds", "sounds"), ("combat log", "combat log"),
            ("hit effects", "hit effects"),
            ("rumble", "rumble"), ("buttons", "buttons"), ("movement", "movement"), ("god", "god"), ("Back", BACK)),
    OPTIONS: (("Load Game", LOAD), ("Save Game", SAVE), ("Drop Character", DROP), ("Quit Game", QUIT), ("Back", BACK)),
}
HAND_KEEP = ((party3.HAND_TIMERS, 8), (party3.HAND_TIMERS + 12, 8), (party3.M_STAT, 2), (party3.H_STAT, 2))


class Camp3:
    def __init__(self, host) -> None:
        self.host = host
        self.page, self.line = MAIN, None        # (line: the one to come back to)
        self._on = None
        self._theirs = None                      # EOB3's own lines: the statics' bytes ours lie over
        self._accel = self._shown = False

    def install(self) -> None:
        """Watch the running program (each program start has its own objects)."""
        rt = self.host.runtime
        ob = rt.objects
        if self._on is ob or not ob.has_class("camp"):
            return
        self._on, self._theirs = ob, None
        for name, fn in (("show", self._show), ("register", self._register), ("camp accelerators", self._letters),
                         ("camp option selected", self._selected), ("camp escape", self._escape),
                         ("toggle camp menu", self._toggled), ("heartbeat", self._heartbeat)):
            ob.wrap(acts3.msg(rt, name), fn)       # (aesop.slides3 watches "show" too)

    # ---- the menu's statics ----
    def menu(self):
        """The camp's menu: (its object, its statics), or (None, None)."""
        got = acts3._camp(self.host.runtime)
        if got is None:
            return None, None
        ob = self.host.runtime.objects
        m = party3._w(got[0], got[1] + CAMP_MENU)
        if m <= 0 or ob.class_of(m) != "menu":
            return None, None
        return m, memoryview(ob.statics(m))[ob.cls("menu").base:]

    @staticmethod
    def _first(S) -> int:
        return int.from_bytes(S[TITLES:TITLES + 4], "little")

    def ours(self, S) -> bool:
        return S is not None and self._first(S) == OURS

    def up(self) -> bool:
        """One of our pages is the camp's menu now (it may have a page of EOB3's over it)."""
        return getattr(self.host.runtime, "objects", None) is self._on is not None and self.ours(self.menu()[1])

    def _put(self, S, line: int) -> None:
        """The page's lines into the menu, `line` chosen."""
        rt = self.host.runtime
        lines = PAGES[self.page]
        first, last = (bytes(S[COLOUR + k:COLOUR + k + 2]) for k in (0, 2))      # (the chosen line's colour, the others')
        justify = bytes(S[JUSTIFY:JUSTIFY + 2])
        for i, (words, _does) in enumerate(lines):
            rt.extra_strings[OURS + i] = self.words(words)
            S[CHOICE_Y + 2 * i:CHOICE_Y + 2 * i + 2] = self.y(i).to_bytes(2, "little")
            S[TITLES + 4 * i:TITLES + 4 * i + 4] = (OURS + i).to_bytes(4, "little")
            S[COLOUR + 2 * i:COLOUR + 2 * i + 2] = last if i else first
            S[JUSTIFY + 2 * i:JUSTIFY + 2 * i + 2] = justify
        S[NCHOICES] = len(lines)
        S[FONT:FONT + 2] = rt.res.find(SMALL).to_bytes(2, "little")
        S[SELECT] = max(0, min(line, len(lines) - 1))

    def y(self, i: int) -> int:
        n = len(PAGES[self.page])
        return TOP + round(i * min(PITCH, (FOOT - TOP) / max(1, n - 1)))

    def _hand_back(self, S, line: int) -> None:
        """EOB3's own lines, `line` of them chosen."""
        a, b = self._theirs
        S[NCHOICES:LINES_END], S[FONT:FONT + 2], S[SELECT] = a, b, line

    def _take(self, S) -> bool:
        """Our page put in, if this is the camp's menu (not the one for a dead party, say)."""
        if self.ours(S):
            self._put(S, S[SELECT])                # (its words as they are now)
            return True
        if S[NCHOICES] != THEIRS or self._first(S) != REST:
            return False
        self._theirs = bytes(S[NCHOICES:LINES_END]), bytes(S[FONT:FONT + 2])
        line = self.line
        if self._accel or line is None:            # (a letter's choice, or the camp's just opened)
            self.page, line = self._place(S[SELECT])
        self._put(S, line)
        return True

    @staticmethod
    def _place(theirs: int) -> tuple:
        """Where one of EOB3's lines is: (page, line)"""
        return next(((p, i) for p, lines in PAGES.items() for i, (_w, does) in enumerate(lines) if does == theirs),
                    (MAIN, 0))

    # ---- shown ----
    def _register(self, index, args, proceed):
        m, S = self.menu()
        if index == m:
            self._take(S)
        return proceed()

    def _show(self, index, args, proceed):
        m, S = self.menu()
        if index != m or not self._take(S):
            return proceed()
        self._shown = True
        del S
        out = proceed()
        scr = self.host.runtime.screen
        scr.text_window(HEAD_WINDOW, HEAD_BOX)
        scr.text_style(HEAD_WINDOW, scr.res.find(HEAD), 2)
        scr.text_color(HEAD_WINDOW, HEAD_COLOUR)
        scr.text_xy(HEAD_WINDOW, HEAD_BOX[0], HEAD_BOX[1])
        scr.print_text(HEAD_WINDOW, TITLE[self.page])
        return out

    def _toggled(self, index, args, proceed):
        got = acts3._camp(self.host.runtime)
        if got is not None and not got[0][got[1]]:       # (it opens)
            self.page, self.line = MAIN, None
        return proceed()

    # ---- chosen ----
    def _letters(self, index, args, proceed):
        """EOB3's letters (R, P, M, D, B, S, E): from any page, whichever holds the line."""
        _m, S = self.menu()
        if not self.ours(S):
            return proceed()
        line = S[SELECT]
        self._hand_back(S, 0)
        del S
        self._accel, self._shown = True, False
        try:
            return proceed()
        finally:
            self._accel = False
            _m, S = self.menu()
            if not self._shown and S is not None and self._first(S) == REST:      # (another letter: nothing done)
                self._put(S, line)

    def _refocus(self, index) -> None:
        """The menu drawn again and listening, as after EOB3's own choices that stay."""
        rt = self.host.runtime
        rt.objects.send(self.menu()[0], acts3.msg(rt, "disable"), [])
        rt.objects.send(index, acts3.msg(rt, "set focus"), [1])

    def turn(self, index, page: str) -> None:
        old, self.page = self.page, page
        self.line = 0 if page != MAIN else next(i for i, (_w, does) in enumerate(PAGES[MAIN]) if does == old)
        _m, S = self.menu()
        self._put(S, self.line)
        del S
        self._refocus(index)

    def _escape(self, index, args, proceed):
        """Esc: a page back, or the camp broken (EOB3's went to its last line, Exit Game)."""
        if not self.ours(self.menu()[1]):
            return proceed()
        rt = self.host.runtime
        if self.page != MAIN:
            self.turn(index, MAIN)
        else:
            rt.objects.send(index, acts3.msg(rt, "toggle camp menu"), [])
        return 0

    def _selected(self, index, args, proceed):
        h = self.host
        _m, S = self.menu()
        if not self.ours(S):
            return proceed()
        line = self.line = S[SELECT]
        does = PAGES[self.page][line][1]
        if does in PAGES or does == BACK:
            del S
            self.turn(index, MAIN if does == BACK else does)
        elif does == JOURNAL:
            h.journal.show()
            self._refocus(index)
        elif does == ORGANISE:
            del S
            from aesop import organise3
            organise3.organise(h)
            self._refocus(index)
        elif does in (HEALED, SPELLS) or isinstance(does, int):
            self._hand_back(S, does if isinstance(does, int) else 0)
            del S
            h.rest.mode = does if does in (HEALED, SPELLS) else None
            try:
                return proceed()
            finally:
                h.rest.mode = None
        else:
            del S
            self.change(does, index, proceed)
            self._refocus(index)
        return 0

    # ---- the preferences ----
    def _kernel(self, name: str) -> int:
        ob = self.host.runtime.objects
        k = ob.cls("kernel")
        return ob.statics(0)[k.base + k.public[name]]

    def words(self, what: str) -> str:
        """A line's words: as they are, or a preference's with how it is now."""
        h = self.host
        onoff = lambda v: "ON" if v else "OFF"
        heard = bool(getattr(h.runtime, "sound_on", True))      # (EOB3's own switch, kept in its saves: both)
        if what == "numbers":
            return f"Show Numbers: {onoff(not self._kernel('B:bar_graphs'))}"
        if what == "tunes":
            return f"Tunes are {onoff(heard and h.tunes_on)}"
        if what == "volume":
            return f"Music volume: {h.music_volume}%"
        if what == "sounds":
            return f"Sounds are {onoff(heard and h.effects_on)}"
        if what == "combat log":
            return f"Combat log is {onoff(h.combat_log)}"
        if what == "hit effects":
            import hitfx
            return f"Hit effects are {onoff(hitfx.ENABLED)}"
        if what == "rumble":
            return f"Rumble is {onoff(h.rumble_wanted())}"
        if what == "buttons":
            import camp
            return f"Buttons: {camp.BUTTON_NAMES.get(h._button_style(), 'Xbox')}"
        if what == "movement":
            return f"Movement: {'Smooth' if h.smooth_moves else 'Instant'}"
        if what == "god":
            return f"God mode is {onoff(h.god)}"
        return what

    def change(self, what: str, index=None, proceed=None) -> None:
        """A preference turned to its next (kept in the settings; god mode for this run only)."""
        import settings
        h = self.host
        if what in ("tunes", "sounds"):
            on = [h.tunes_on, h.effects_on]
            if not getattr(h.runtime, "sound_on", True):         # (all off by EOB3's own switch: only this one on)
                on = [False, False]
                self._sound_switch(True)
            at = what == "sounds"
            on[at] = not on[at]
            h.set_sound(*on)
            settings.save(tunes=on[0], effects=on[1])
        elif what == "volume":
            self.louder(10, wrap=True)
        elif what == "combat log":
            h.combat_log = not h.combat_log
            settings.save(combat_log=h.combat_log)
        elif what == "hit effects":
            import hitfx
            hitfx.ENABLED = not hitfx.ENABLED
            settings.save(hit_effects=hitfx.ENABLED)
        elif what == "rumble":
            h.rumble_on = not h.rumble_wanted()
            settings.save(rumble=h.rumble_on)
        elif what == "buttons":
            import camp
            now = h._button_style()
            styles = camp.BUTTON_STYLES
            h.button_style = styles[(styles.index(now) + 1) % len(styles) if now in styles else 0]
            settings.save(buttons=h.button_style)
        elif what == "movement":
            h.smooth_moves = not h.smooth_moves
            settings.save(smooth_moves=h.smooth_moves)
        elif what == "god":
            h.set_god(not h.god)

    def _sound_switch(self, on: bool) -> None:
        """EOB3's own "Turn Sounds On/Off": its kernel's byte and the sound itself."""
        rt = self.host.runtime
        k = rt.objects.cls("kernel")
        rt.objects.statics(0)[k.base + k.public["B:sounds"]] = int(on)
        rt.rt_set_sound_status([int(on)])

    def louder(self, by: int, wrap: bool = False) -> None:
        import settings
        v = self.host.music_volume + by
        v = 0 if wrap and v > 100 else max(0, min(100, v))
        self.host.set_volume(v)
        settings.save(music_volume=v)

    def _on_volume(self):
        m, S = self.menu()
        return m if self.page == PREFS and self.ours(S) and acts3.camp_menu(self.host.runtime) \
            and PAGES[PREFS][S[SELECT]][1] == "volume" else None

    def key(self, name: str) -> bool:
        """Left / right on the music volume (True: taken)."""
        if name not in ("left", "right") or self._on is None or not self.up():
            return False
        m = self._on_volume()
        if m is None:
            return False
        self.louder(-10 if name == "left" else 10)
        rt = self.host.runtime
        rt.objects.send(m, acts3.msg(rt, "show"), [])
        return True

    def mouse(self, kind: str, at, button: int = 1) -> bool:
        """A click on the page's heading isn't one on its first line; a right-click on the volume: softer."""
        if kind != "down" or at is None or not (0 <= at[0] < 176 and 0 <= at[1] < 120) or self._on is None \
                or not self.up() or not acts3.camp_menu(self.host.runtime):
            return False
        if button == 1:
            return at[1] < TOP - 2
        if button == 3 and self._on_volume() is not None:
            self.key("left")
        return button == 3

    # ---- the hands meanwhile ----
    def active(self) -> bool:
        """The camp is open (its menu, any of its pages)."""
        got = acts3._camp(self.host.runtime)
        return got is not None and bool(got[0][got[1]])

    showing = active

    def _heartbeat(self, index, args, proceed):
        """(our fix) EOB3's camp starts a hand's rest again each time it's over: a hand stayed dark, its
        darkness going round and round. Hands and spell books wait as they are while the menu is up."""
        ob = self.host.runtime.objects
        if ob.class_of(index) != "PC" or self.host.resting or not self.active():
            return proceed()
        b = ob.cls("PC").base
        S = ob.statics(index)
        kept = [(b + at, bytes(S[b + at:b + at + n])) for at, n in HAND_KEEP]
        out = proceed()
        if ob.class_of(index) == "PC":
            S = ob.statics(index)
            for at, was in kept:
                S[at:at + len(was)] = was
        return out
