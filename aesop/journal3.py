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
aesop.journal3 - (our addition, as EOB1/2's) the journal in EOB3: quests, side quests and the
log, on a page over the camp's menu (camp.JournalView), from "Journal" in the camp menu.

The entries are journal.Journal's with games/eob3/journal_data's quests. Twice a second the
facts they hang on are read from the game's own objects (nothing in EOB3 is changed); news is
told in the message strip once the party is back in the dungeon. Kept beside each save slot
(savefiles.save_journal), and read right from a save made before there was one.
"""
from __future__ import annotations

import journal as J
from games.eob3 import journal_data as D

AREA = (0, 0, 176, 120)                          # the camp's page
S_JOURNAL = "Journal"
TABS = (("Quests", (6, 13, 50, 9)), ("Side Quests", (59, 13, 74, 9)), ("Log", (136, 13, 34, 9)))
QUESTS, SIDE, LOG = 0, 1, 2
EXIT = ("Exit", (58, 110, 60, 8))
PAGE = (8, 25, 158, 82)                          # x, y, w, h of the lines
UP, DOWN = (162, 25, 10, 10), (162, 96, 10, 10)
LINE_H, LINES = 8, 10
FONT, HEAD_FONT = "6x8 font", "Ornate font"
S_NOTHING = "Nothing written here yet."
S_DONE, S_OPEN = "[X]", "[ ]"                    # (camp.S_DONE, S_OPEN)
EVERY = 15                                       # frames between two looks at the game
COLOURS = {"title": (255, 255, 255), "done": (255, 255, 85), "hint": (120, 190, 255), "note": (225, 225, 225),
           "head": (85, 255, 255), "tab": (255, 255, 255), "chosen": (255, 85, 85)}


class Journal3:
    def __init__(self, host) -> None:
        self.host = host
        self.data = J.Journal(content=D)
        self.open = False
        self.tab = QUESTS
        self.top = 0
        self._at = 0
        self._scan = True                        # (the other levels' files still to be looked at)
        self._watched = None
        self._wrapped = None

    # ---- the facts ----
    def restored(self, data) -> None:
        """A slot loaded (`data`: what was kept beside it, {} for none) or a new game."""
        self.data = J.Journal.from_json(data, content=D)
        self.open, self.tab, self.top, self._at, self._scan = False, QUESTS, 0, 0, True

    def _watch(self) -> None:
        """The running program's own happenings no byte of it records."""
        rt = self.host.runtime
        ob = rt.objects
        if self._watched is ob:
            return
        self._watched = ob
        from aesop import acts3

        def died(index, args, proceed):
            if ob.class_of(index) == "big evil bad guy":
                self.data.note("won")
            return proceed()
        ob.wrap(acts3.msg(rt, "die"), died)
        said = dict(D.SAID)
        rt.on_string = lambda num: self.data.note(said[num]) if num in said else None

    def tick(self) -> None:
        h = self.host
        if h._party() is None or not h.runtime.objects.has_class("dungeon"):
            self.open = False
            return
        if self.open and h._pad_screen() != "menu":
            self.close()
        self._watch()
        if h.frames - self._at < EVERY:
            return
        self._at = h.frames
        try:
            self.observe()
        except (KeyError, IndexError, TypeError, ValueError):
            return                                 # (no game there yet)
        if h._pad_screen() == "dungeon" or self.data.seen is None:
            fresh = self.data.seen is None and [q.key for q, _d, _o in self.data.quests([])] == [D.MAIN_QUESTS[0].key] \
                and self.data.events == {"level:3"}
            for line in self.data.update([]):
                h._log(line)
            if fresh:                              # (a new game: the first quest told of too)
                h._log(J.MSG_NEW_ENTRY.format(D.MAIN_QUESTS[0].title))

    def observe(self) -> None:
        from aesop import party3
        ob = self.host.runtime.objects
        note, events = self.data.note, self.data.events
        level, x, y, _f = party3.party_place(self.host.runtime)
        if not 1 <= level <= 14:
            return
        for name in D.reached(level):
            note(name)

        def value(n, cls, what):
            if ob.lookup(n) < 0 or ob.class_of(n) != cls:
                return 0
            k = ob.cls(cls)
            at = k.base + k.public[what]
            return int.from_bytes(ob.statics(n)[at:at + (2 if what[0] == "W" else 1)], "little")
        for n, what, fact in D.LEVEL_BYTES:
            if value(n, LEVEL_CLASSES[n - 1], what):
                note(fact)
        n, what, full = D.SEASONS
        if value(n, LEVEL_CLASSES[n - 1], what) == full:
            note("seasons")
        for obj, fact in D.USED_UP:
            if ob.lookup(obj) < 0:
                note(fact)
        if ob.lookup(D.ROD) < 0 or tuple(ob.statics(D.ROD)[2:4]) != (0, 0):
            note("rod")
        held = {i for p in party3.party(self.host.runtime) for i in p.carried}
        if held.intersection(D.ROD_PARTS) or "rod" in events:
            note("rod_part")

        def flags(i):
            return None if ob.lookup(i) < 0 else int.from_bytes(ob.statics(i)[10:12], "little")
        for fact in D.features(level, flags):
            note(fact)
        if self._scan:                             # (a save from before the journal: the levels left)
            self._scan = False
            self._read_levels(level)
        for fact in D.follows(events):
            note(fact)
        q = self.data.visit(level, x, y)
        if q is not None and self.data.seen is not None and not J.done((), q, events):
            self.host._log(J.MSG_NEW_ENTRY.format(q.title))

    def _read_levels(self, here: int) -> None:
        from aesop import savefiles
        if self.host.save_dir is None:
            return
        for level in (1, 11, 13):
            if level == here or f"level:{level}" not in self.data.events:
                continue
            got = {r.slot: int.from_bytes(r.data[10:12], "little") for r in
                   savefiles.read_range(self.host.save_dir / f"LVL{level:02d}.TMP") if r.cls is not None}
            for fact in D.features(level, got.get):
                self.data.note(fact)

    # ---- the page ----
    def show(self) -> None:
        self.observe()
        self.open, self.tab, self.top, self._wrapped = True, QUESTS, 0, None
        self.data.update([])
        self.host.runtime.screen.dirty = True

    def close(self) -> None:
        self.open = False
        self.host.runtime.screen.dirty = True

    def entries(self) -> list:
        """The open tab's: [(words, kind, the later lines' indent)]"""
        out = []
        if self.tab == LOG:
            return [(m, "note", "  ") for m in self.host.messages.lines]
        if self.tab == QUESTS:
            for q, done, objs in self.data.quests([]):
                out += ([("", "note", "")] if out else []) + [(q.title, "done" if done else "title", "")]
                out += [(f"{S_DONE if d else S_OPEN} {o.text}", "done" if d else "note", "    ") for o, d in objs]
            return out
        for q, done in self.data.side_quests([]):
            out += ([("", "note", "")] if out else []) + [
                (f"{D.PLACES[q.level]}: {q.title}", "done" if done else "title", "")]
            if not done:
                out.append((q.hint, "hint", "  "))
        return out

    def lines(self, width) -> list:
        """The tab's lines, no wider than the page (width(words): how wide they are)."""
        entries = self.entries()
        key = (self.tab, tuple(entries), width("Mm[ ]"))
        if self._wrapped is None or self._wrapped[0] != key:
            out = []
            for words, kind, indent in entries or [(S_NOTHING, "note", "")]:
                line, first = "", True
                for word in words.split(" ") if words else [""]:
                    trial = f"{line} {word}" if line.strip() or (line and first) else line + word
                    if line.strip() and width(trial) > PAGE[2] - 4:
                        out.append((line, kind))
                        line, first = indent + word, False
                    else:
                        line = trial
                out.append((line, kind))
            self._wrapped = key, out
        return self._wrapped[1]

    def view(self, width) -> dict:
        """What's on the page now: words [(text, x, y, kind, centred, font)], boxes [(rect, pressed)],
        arrows (up, down)."""
        lines = self.lines(width)
        self.last = max(0, len(lines) - LINES)
        if self.top is None:                      # (the log: opened at its end)
            self.top = self.last
        self.top = max(0, min(self.top, self.last))
        words = [(S_JOURNAL, 88, 3, "head", True, HEAD_FONT)]
        boxes = []
        for i, (name, (x, y, w, h)) in enumerate(TABS):
            boxes.append(((x, y, w, h), i != self.tab))
            words.append((name, x + w / 2, y + 1, "chosen" if i == self.tab else "tab", True, FONT))
        boxes.append((EXIT[1], False))
        words.append((EXIT[0], 88, EXIT[1][1] + 1, "tab", True, FONT))
        for i, (line, kind) in enumerate(lines[self.top:self.top + LINES]):
            words.append((line, PAGE[0], PAGE[1] + LINE_H * i, kind, False, FONT))
        return {"words": words, "boxes": boxes, "arrows": (self.top > 0, self.top < self.last)}

    # ---- the player ----
    def _scroll(self, n: int) -> None:
        self.top = max(0, min(self.top or 0, self.last) + n) if self.top is not None else None
        self.host.runtime.screen.dirty = True

    def _turn(self, tab: int) -> None:
        self.tab = tab % len(TABS)
        self.top = None if self.tab == LOG else 0
        self.host.runtime.screen.dirty = True

    last = 0

    def key(self, name: str) -> bool:
        """A key while the page is up (True: taken - all are)."""
        if not self.open:
            return False
        if name in ("escape", "return", "enter", "keypad enter", "j", "backspace"):
            self.close()
        elif name in ("left", "right", "tab"):
            self._turn(self.tab + (-1 if name == "left" else 1))
        elif name in ("up", "down"):
            self._scroll(-1 if name == "up" else 1)
        elif name in ("page up", "page down"):
            self._scroll(-(LINES - 1) if name == "page up" else LINES - 1)
        elif name in ("home", "end"):
            self._scroll(-10000 if name == "home" else 10000)
        return True

    PAD = {"move_forward": "up", "move_backward": "down", "turn_left": "left", "turn_right": "right",
           "strafe_left": "left", "strafe_right": "right", "l2": "page up", "r2": "page down",
           "inventory": "escape", "escape": "escape"}

    def pad(self, action) -> bool:
        if not self.open:
            return False
        kind = action[0]
        if kind == "dpad":
            self.key(action[1])
        elif kind in ("face_tap", "face_hold"):
            if action[3] in ("a", "b"):
                self.close()
        elif kind in self.PAD:
            self.key(self.PAD[kind])
        return True

    def mouse(self, kind: str, at, button: int = 1) -> bool:
        """The mouse while the page is up: the tabs, the arrows, Exit."""
        if not self.open:
            return False
        if kind != "down" or button != 1 or at is None:
            return True

        def on(rect):
            x, y, w, h = rect
            return x <= at[0] < x + w and y <= at[1] < y + h
        for i, (_name, rect) in enumerate(TABS):
            if on(rect):
                self._turn(i)
        if on(EXIT[1]):
            self.close()
        elif on(UP):
            self._scroll(-(LINES - 1))
        elif on(DOWN):
            self._scroll(LINES - 1)
        return True

    # ---- drawn in EOB3's own look (the original graphics, or no stone art) ----
    def draw(self, pixels: bytearray) -> None:
        from aesop.gambits_page import _text
        scr = self.host.runtime.screen
        w, h, px, _mask = scr.shape(scr.res.find("Camp display"), 0)
        for y in range(min(h, AREA[3])):
            pixels[y * 320:y * 320 + w] = px[y * w:y * w + w]
        fonts = {name: scr.font(scr.res.find(name)) for name in (FONT, HEAD_FONT)}

        def wide(text, font=FONT):
            return sum((fonts[font].glyph(ord(ch)) or (6,))[0] for ch in text)

        def near(rgb):
            return min(range(len(scr.palette)), key=lambda i: sum((a - b) ** 2 for a, b in zip(scr.palette[i], rgb)))
        got = self.view(wide)
        for text, x, y, kind, mid, font in got["words"]:
            _text(pixels, fonts[font], round(x - (wide(text, font) / 2 if mid else 0)), y, text, near(COLOURS[kind]))
        for on, (x, y, _w, _h), mark in zip(got["arrows"], (UP, DOWN), "^v"):
            if on:
                _text(pixels, fonts[FONT], x + 2, y + 1, mark, near(COLOURS["tab"]))


LEVEL_CLASSES = ("mauslvl1", "mauslvl2", "graveyrd", "frstrail", "ghqrtr", "magelvl1", "magelvl2", "magelvl3",
                 "magelvl4", "tmplqrtr", "templvl1", "templvl2", "templvl3", "templvl4")
