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
"""(our addition) EOB3's journal (aesop.journal3, games/eob3/journal_data): the camp menu's line, the page's
tabs by key, mouse and controller, what the story's bytes tick off, a save from before there was a journal,
and the journal kept with a save. Needs EOB3_DATA (SAVEGAME)."""
from _env import DATA3, OUT  # (paths: see _env.py)
import os
import shutil
import sys
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")


if not DATA3 or not (Path(DATA3) / "SAVEGAME").is_dir():
    print("skip: EOB3_DATA (with SAVEGAME) needed")
    sys.exit(0)

import journal as J
from aesop import acts3, host, journal3, party3, savefiles
from aesop.code import CodeResource
from aesop.res import ResFile
from games.eob3 import journal_data as D

# --- the content, against EOB3's own files ---
res = ResFile(next(p for p in Path(DATA3).iterdir() if p.name.upper() == "EYE.RES"))
bytes_ok = [(n, what) for n, what, _f in D.LEVEL_BYTES + ((D.SEASONS[0], D.SEASONS[1], ""),)
            if what not in CodeResource(res, journal3.LEVEL_CLASSES[n - 1]).public]
expect("every byte the facts come from is there", bytes_ok, [])
facts = {f for _n, _w, f in D.LEVEL_BYTES} | {f for _o, f in D.USED_UP} | {f for _s, f in D.SAID} | {
    "bones", "sorrows", "seasons", "rod", "rod_part", "won", "lich_dead"} | {f"level:{n}" for n in range(1, 15)}
wants = [f for q in D.MAIN_QUESTS for o in q.objectives for f in (o.done,) + o.added] + [
    f for q in D.SIDE_QUESTS for f in q.done_events + q.found]
expect("every step hangs on a fact something tells", sorted(set(wants) - facts), [])
items = {r.slot: res.name(r.cls) for r in savefiles.read_range(Path(DATA3) / "SAVEGAME" / "ITEMS_01.BIN") if r.cls}
expect("the items", [items.get(i) for i in (360, 125, 121, 124)],
       ["statue arm", "rod of restoration", "rod fragment", "orb fragment"])


def level(n):
    return {r.slot: r for r in savefiles.read_range(Path(DATA3) / "SAVEGAME" / f"LVL{n:02d}_00.BIN") if r.cls}


near = {1: (1085,), 2: (1070,), 6: (1075, 1076, 1077, 1078), 8: (1021, 1022), 11: (1002, 1017, 1026), 13: (1024, 1027)}
lost = []
for n, slots in near.items():
    L = level(n)
    for i in slots:
        at = tuple(L[i].data[2:4])
        if at not in [xy for q in D.SIDE_QUESTS if q.level == n for xy in q.sites]:
            lost.append((n, i, at))
expect("the side quests' places are the puzzles'", lost, [])
expect("the beacons, the walls, the levers", ([res.name(level(13)[i].cls) for i in D.BEACONS],
       {res.name(level(11)[i].cls) for i in D.SORROW_WALLS}, {res.name(level(1)[i].cls) for i in D.BONE_LEVERS}),
       (["temple beacon"] * 4, {"solid wall"}, {"mausoleum 3-state lever"}))
plain = J.Journal(content=D)
expect("a new journal: the Harper's summons", [q.key for q, _d, _o in plain.quests([])], ["summons"])
import games
expect("EOB1's journal is still its own", (games.current().id, [q.key for q in J.MAIN_QUESTS][:1] != ["summons"]), ("eob1", True))

HOOKS, SEEN = {}, {}
tick = host.Host._pad_tick


def watch(self, ms):
    tick(self, ms)
    for at in sorted(k for k in HOOKS if k <= self.frames):
        HOOKS.pop(at)(self)


host.Host._pad_tick = watch
BASE = Path(OUT) / "eob3_journal"


def play(script, hooks, fresh=True, **k):
    HOOKS.clear()
    HOOKS.update(hooks)
    SEEN.clear()
    if fresh:
        shutil.rmtree(BASE, ignore_errors=True)
    host.run(DATA3, input_script=script, window=(1280, 800), save_base=BASE,
             **{"start": "quick", "layout": "wide", "graphics": "enhanced_smooth", **k})
    return SEEN


def look(name):
    def fn(h):
        j = h.journal
        S = h.camp.menu()[1]
        SEEN[name] = {"open": j.open, "tab": j.tab, "top": j.top, "screen": h._pad_screen(), "side": list(j.data.side_found),
                      "quests": {q.key: (d, [(o.key, od) for o, od in objs]) for q, d, objs in j.data.quests([])},
                      "events": set(j.data.events), "said": list(h.messages.lines),
                      "words": [w[0] for w in h.hires._words] if h.hires is not None else None,
                      "menu": None if S is None else (S[5], S[0])}
    return fn


def put(h, n, what, v=1):
    ob = h.runtime.objects
    k = ob.cls(journal3.LEVEL_CLASSES[n - 1])
    ob.statics(n)[k.base + k.public[what]] = v


def calm(h):
    h.runtime.objects.around[acts3.msg(h.runtime, "party pursued?")] = lambda i, a, p: 0


def key(at, *names):
    return [(at + 6 * i, ("key", n)) for i, n in enumerate(names)]


CAMP, DOWN6 = key(110, "c"), key(130, "down", "down", "down", "down", "down", "down")
# --- the menu and the page, by key ---
s = play(CAMP + DOWN6 + key(170, "return") + key(200, "right") + key(220, "right") + key(240, "escape")
         + key(260, "down", "down", "down", "return") + [(330, ("close",))],
         {100: calm, 162: look("menu"), 190: look("page"), 210: look("side"), 230: look("log"), 250: look("shut"),
          310: look("out")})
expect("the camp's menu: ten lines, the journal after Organise Party", (s["menu"]["menu"], "Journal" in s["menu"]["words"]),
       ((10, 6), True))
expect("Enter: the page, on the quests", (s["page"]["open"], s["page"]["tab"], "The Harper's Summons" in s["page"]["words"],
                                          "Rest" in s["page"]["words"]), (True, 0, True, False))
expect("right: the side quests, the log", (s["side"]["tab"], s["log"]["tab"], any("Restoring" in w for w in s["log"]["words"])),
       (1, 2, True))
expect("Escape: the camp's menu again, on the journal's line", (s["shut"]["open"], s["shut"]["menu"], s["shut"]["screen"]),
       (False, (10, 6), "menu"))
expect("three lines further down, Break Camp still breaks it", s["out"]["screen"], "dungeon")


# --- the mouse and the controller ---
def click(rect):
    def fn(h):
        x, y, w, hh = rect
        p = h.wide.to_screen((int(x + w / 2), int(y + hh / 2)), h.wide_state)
        h.script[:0] = [(h.frames + 2, ("wclick", int(p[0]), int(p[1])))]
    return fn


def pad(at, name):
    return [(at, ("pad", "button", name)), (at + 4, ("pad", "button_up", name))]


s = play(CAMP + DOWN6 + key(170, "return") + [(300, ("close",))],
         {100: calm, 190: click(journal3.TABS[1][1]), 210: look("tab"), 220: click(journal3.EXIT[1]), 240: look("exit")})
expect("a click on a tab, and on Exit", (s["tab"]["tab"], s["exit"]["open"], s["exit"]["screen"]), (1, False, "menu"))
s = play(CAMP + [e for i in range(6) for e in pad(114 + 8 * i, "dpad_down")] + pad(165, "a") + pad(190, "dpad_right")
         + pad(220, "b") + [(300, ("close",))],
         {100: calm, 185: look("page"), 210: look("tab"), 250: look("shut")})
expect("the controller: A opens, right turns, B shuts the page only",
       (s["page"]["open"], s["tab"]["tab"], s["shut"]["open"], s["shut"]["screen"]), (True, 1, False, "menu"))


# --- the story ticks it off ---
def ghost(h):
    calm(h)
    put(h, 1, "B:flar_mask")


def peace(h):
    put(h, 2, "B:ghost_dispelled")
    h.runtime._string_resource(1206)


s = play([(300, ("close",))], {100: calm, 135: look("start"), 140: ghost, 180: look("met"), 190: peace, 230: look("peace")})
expect("a new game: only where the party stands", (s["start"]["events"], list(s["start"]["quests"])), ({"level:3"}, ["summons"]))
expect("a plaque read: the Captain's quest, and a line about it",
       (s["met"]["quests"]["captain"], any("The Restless Captain" in m for m in s["met"]["said"])),
       ((False, [("plate", False), ("ghost", False)]), True))
expect("his ghost at peace: done", (s["peace"]["quests"]["captain"][0], J.MSG_UPDATED in s["peace"]["said"]), (True, True))
expect("a line of EOB3's shown: the feast", "feast" in s["peace"]["events"], True)


# --- a save from before the journal: read from the save itself; and kept with a new one ---
def late(h):
    """As a party that has come to the temple's third level, the first level's altars all given to."""
    calm(h)
    ob = h.runtime.objects
    put(h, 11, "B:NPC_encountered")
    put(h, 12, "B:light_recovered")
    ob.list[360] = None
    path = h.save_dir / "LVL11.TMP"
    d, p = bytearray(path.read_bytes()), 1
    while p + 8 <= len(d):                               # (EOB3's records: slot, class, size, the bytes)
        slot, size = int.from_bytes(d[p:p + 2], "little"), int.from_bytes(d[p + 6:p + 8], "little")
        if slot in D.SORROW_WALLS:
            d[p + 8 + 11] |= 0x80
        p += 8 + size
    path.write_bytes(bytes(d))
    ob.statics(0)[246] = 13
    h.journal.restored({})


def back(h):
    h.runtime.objects.statics(0)[246] = 3
    h.runtime.rt_save_game([5, 3])


s = play([(300, ("close",))], {100: late, 140: look("late"), 150: back})
q = s["late"]["quests"]
expect("an old save at the temple: the story so far", (q["summons"][0], q["scroll"][0], q["temple"][1]),
       (True, True, [("find", True), ("statue", True), ("light", True), ("beacons", False)]))
expect("... the levels left behind read too", ({"sorrows", "tabitha"} <= s["late"]["events"], "drawers" in s["late"]["side"]),
       (True, True))
expect("... nothing announced", [m for m in s["late"]["said"] if "journal" in m],
       ["New entry in the journal: The Harper's Summons."])        # (the new game's own, before it)
expect("kept beside the save", savefiles.journal_path(next(BASE.rglob("ITEMS_05.BIN")).parent, 5).is_file(), True)
s = play([(300, ("close",))], {200: look("again")}, fresh=False, start="last")
expect("... and there when it's loaded", ("sorrows" in s["again"]["events"], "drawers" in s["again"]["side"]), (True, True))

# --- EOB3's own look ---
s = play(CAMP + DOWN6 + key(170, "return") + [(230, ("close",))],
         {100: calm, 160: lambda h: SEEN.__setitem__("menu", h.canvas.copy()),
          200: lambda h: SEEN.__setitem__("page", (h.journal.open, h.canvas.copy()))}, graphics="original", layout="original")
a, b = s["menu"], s["page"][1]
expect("the original graphics: the page over the menu, the party as it was", (
    s["page"][0], a.subsurface((0, 0, 700, 470)).get_buffer().raw != b.subsurface((0, 0, 700, 470)).get_buffer().raw,
    a.subsurface((740, 0, 500, 400)).copy().get_buffer().raw == b.subsurface((740, 0, 500, 400)).copy().get_buffer().raw),
    (True, True, True))


# --- the message strip (our fix) ---
def lines(h):
    calm(h)
    for t in ("One line.", "Two lines.", "Three lines.", "Four lines."):
        h._log(t)
    scr = h.runtime.screen
    t = scr.text[0]
    row = [scr.pixels[t.y1 * 320 + x] for x in range(t.x0, t.x1 + 1)]
    SEEN["strip"] = [tuple(scr.palette[c])[:3] for c in set(row)]


s = play([(200, ("close",))], {120: lines}, graphics="original", layout="original")
expect("the strip scrolled: still black", s["strip"], [(0, 0, 0)])
print("FAILS:", fails)
sys.exit(1 if fails else 0)
