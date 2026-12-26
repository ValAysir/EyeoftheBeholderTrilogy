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


"""(our addition) EOB2's chat box: a character's line ("%s: \"...\"") shows in
hires/.../ui/playfield/chat_box over the bottom of the view for 5 seconds, with the
speaker's portrait, in the enhanced graphics; a new line replaces it; still logged."""
from _env import SRC, DATA2, STUBS  # (paths: see _env.py)
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, STUBS + "/fakepg")
sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if ok or len(repr(got)) < 300 else repr(got)[:300],
          "" if ok else f"(wanted {want!r})"[:400])


if not DATA2:
    print("skip: EOB2_DATA not set")
    sys.exit(0)

import games
games.select("eob2")
import pygame
import game as G
import script as S

g = G.new_game_from(DATA2, graphics=True)
for c in g.party:
    c.name = c.name or "x"
names = [c.name for c in g.party]


def say(text):
    body = bytes(v & 0xFF for v in (-8, 0, 0, 15, 0, -15))
    data = (2 + len(body)).to_bytes(2, "little") + body + text.encode() + b"\0"
    r = S.ScriptRunner(g, data, {9: (0xF8, 2)})
    g.runner = r
    r.run(9, 1)


say('%s: "i sense a secret passage nearby."')
who = names.index(g.messages[-1].split(":")[0])          # (the game picks the speaker)
expect("a character's line: noted for the chat box (who, the quote)",
       g.chat[:2] if getattr(g, "chat", None) else None, (who, "i sense a secret passage nearby."))
expect("... and still in the log", g.messages[-1], f'{names[who]}: "i sense a secret passage nearby."')
say("The door is locked.")
expect("a plain message: the box stays as it was", g.chat[:2] if g.chat else None,
       (who, "i sense a secret passage nearby."))
g.update(4000)
expect("... still there after 4 s", g.chat is not None, True)
say('%s: "the pit has opened behind us!"')
who = names.index(g.messages[-1].split(":")[0])
expect("a new line replaces it at once", g.chat[:2], (who, "the pit has opened behind us!"))
g.update(4000)
expect("... its own 5 s (still there 4 s on)", g.chat is not None, True)
g.update(1100)
expect("... gone after 5 s", g.chat, None)

# --- drawn: the enhanced graphics put the box (with the portrait and the text) over the view
import renderer
import hires
from hires_pillow import PillowBackend
with tempfile.TemporaryDirectory() as tmp:
    box = Path(tmp) / "common" / "ui" / "playfield"
    box.mkdir(parents=True)
    from PIL import Image
    Image.new("RGB", (868, 204), (255, 0, 255)).save(box / "Chat_box.png")
    B = PillowBackend()
    for cls in (renderer.EnhancedRenderer, renderer.WideRenderer):
        pack = hires.Pack(__import__("paths").hires_dirs(tmp, "eob2"))
        r = cls(g, backend=B, pack=pack) if cls is renderer.WideRenderer else cls(g, backend=B, pack=pack, layout={})
        screen = pygame.display.set_mode(r.size)

        def magenta():
            r._last_key = None
            r.draw(screen, g)
            pic = getattr(r, "last_wide", None) if cls is renderer.WideRenderer else r.last_picture
            data, (w, h) = B.rgb_bytes(pic), B.size(pic)
            return sum(1 for i in range(0, len(data), 3 * 97) if data[i:i + 3] == b"\xff\x00\xff")
        g.chat = None
        none = magenta()
        say('%s: "looks like a food storage area."')
        shown = magenta()
        expect(f"{cls.__name__}: the chat box over the view", (none, shown > 50), (0, True))
        g.inventory_char = 0
        expect(f"{cls.__name__}: ... hidden while the inventory is open", magenta(), 0)
        g.inventory_char = None
    import shutil
    shutil.rmtree(box.parent.parent)
    r = renderer.EnhancedRenderer(g, backend=B, pack=hires.Pack(__import__("paths").hires_dirs(tmp, "eob2")), layout={})
    r._last_key = None
    r.draw(pygame.display.set_mode(r.size), g)
    expect("without Chat_box.png: no box (nothing drawn for it)", "ui/playfield/chat_box" in r.compositor.missing,
           False)

games.select("eob1")
print("ok" if not fails else f"{fails} failed")
sys.exit(1 if fails else 0)
