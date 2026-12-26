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
scriptdialog.py - EOB2's script dialogues and the special events that ask the
player something (trilogy build, step E3).

EOB1 keeps its conversations in the engine (npc.py); EOB2 builds most of its
story from the level scripts' dialogue command (oeob_dialogue): begin
(initDialogueSequence), a picture (drawSequenceBitmap: a .CPS in the BORDER
frame, or across the top of the screen), the box, a text from TEXT.DAT
(printDialogueText, waiting on a button whose label the script gives),
buttons to choose from (runDialogue), and the end (restoreAfterDialogueSequence).
The script runs between the parts; it waits only where the player must answer.

The screen and the text area are npc.py's (its Context: the box, the text
layout, the buttons). What's here keeps one Context from "begin" to the end,
draws the pictures, and wraps each waiting part as a Dialog for game.camp.
"""
from __future__ import annotations

import hud as H
import npc
from menus import Dialog

# drawSequenceBitmap's two places for a picture: in the BORDER frame, or the
# top of the screen. (x8, y, w8, h)
FRAME_X, FRAME_Y, FRAME_W, FRAME_H = (1, 0), (8, 0), (20, 40), (96, 121)
S_ABORT = "ABORT"          # kEoB2AbortStringsDOSEnglish


class ScriptView(npc.NpcView):
    """The picture area (184 x 121, or the whole width) over the play screen,
    and the dialogue box."""

    def __init__(self, ctx, dialogue):
        super().__init__(ctx)
        self.dialogue = dialogue

    def draw(self, buf, hud):
        import drawlist
        ctx = self.ctx
        if ctx.scene is not None:
            w = self.dialogue.width
            drawlist.raw(0, 0, w, 121)
            page = ctx.scene.pages[0]
            for r in range(121):
                buf[r * 320:r * 320 + w] = page[r * 320:r * 320 + w]
        bx, by, bw, bh = npc.BOX
        drawlist.copy_region(ctx.canvas, 0, by, buf, 0, by, 320, bh)
        buf[by * 320:(by + bh) * 320] = ctx.canvas[by * 320:(by + bh) * 320]


class PictureView(ScriptView):
    """(The map letters) only the picture over the view: no dialogue box."""

    def draw(self, buf, hud):
        import drawlist
        ctx = self.ctx
        if ctx.scene is None:
            return
        w = self.dialogue.width
        drawlist.raw(0, 0, w, 121)
        page = ctx.scene.pages[0]
        for r in range(121):
            buf[r * 320:r * 320 + w] = page[r * 320:r * 320 + w]


class ScriptDialogue:
    """One script dialogue, from begin to restore (the game keeps it as
    game.script_dialogue)."""

    def __init__(self, game):
        self.game = game
        self.ctx = npc.Context(game)
        self.ctx.view = ScriptView(self.ctx, self)
        self.width = 176                       # the view until a picture says otherwise
        self.last_bitmap = None
        if getattr(game, "load_graphics", False) and game.gfx is not None:
            import sequences
            seq = sequences.view_screen(game)
            seq.copy(0, 0, 0, 0, 176, 120, 0, 6)
            self.ctx.scene = seq
        self.box()

    def box(self) -> None:
        """gui_drawDialogueBox and an empty text area (setupField(9))."""
        ctx = self.ctx
        ctx.box(*npc.BOX)
        ctx.colour2 = H.FILL
        ctx.allow_page_break = True
        ctx.line_count = 0
        ctx.clear_field()
        ctx.changed()

    def picture(self, name: str, dest: int, x1: int, y1: int, flags: int) -> None:
        """drawSequenceBitmap: the .CPS's part at (x1 * 8, y1) into the frame (dest
        0, with the BORDER round it unless flags & 1) or across the top (dest 1).
        The cross-fade (flags & 2) is drawn as a plain copy."""
        seq = self.ctx.scene
        if seq is None:
            return
        page = 0 if (flags & 2) or dest else 6
        if (name or "").upper() != (self.last_bitmap or ""):
            seq.pages[2][:] = bytes(64000)
            if not dest:
                if not flags & 1:
                    seq.load_bitmap("BORDER.CPS", 2)
                    seq.copy(0, 0, 0, 0, 184, 121, 2, page)
                else:
                    seq.copy(0, 0, 0, 0, 184, 121, 0, page)
                if not page:
                    seq.copy(0, 0, 0, 0, 184, 121, 2, 6)
            seq.load_bitmap(f"{name}.CPS", 2)
            self.last_bitmap = (name or "").upper()
        seq.copy(x1 << 3, y1, FRAME_X[dest] << 3, FRAME_Y[dest], FRAME_W[dest] << 3, FRAME_H[dest], 2, page)
        if page == 6:
            seq.copy(0, 0, 0, 0, 184, 121, 6, 0)
        self.width = 320 if dest else 184
        self.ctx.changed()

    def choice(self, text_id: int, labels: list):
        """runDialogue: the text (TEXT.DAT, or -1 for none) and the buttons; the
        answer is the button, from 1. A generator for a Dialog."""
        return (yield from self.ctx.run_dialogue(text_id if text_id != 0xFFFF else -1, labels))

    def text(self, text_id: int, label):
        """printDialogueText: the text; with a label, wait on a button showing it."""
        yield from self.ctx.display(npc.text_dat(self.game, text_id))
        if label:
            yield from self.ctx._wait_button(label)

    def say(self, text: str, label):
        """(E8) printDialogueText with a string of the game's own (Kheldran's line)."""
        yield from self.ctx.display(text)
        if label:
            yield from self.ctx._wait_button(label)

    def delay(self, ticks: int):
        """(E8) delay(ticks * _tickLength): the scene waits."""
        left = ticks * 55
        while left > 0:
            ev = yield self.ctx.view
            if getattr(ev, "kind", "") == "tick":
                left -= ev.dt


class ScriptDialog(Dialog):
    """A waiting part of a script dialogue in game.camp. When it's over, `then`
    carries the script on with the answer."""

    def __init__(self, dialogue: ScriptDialogue, gen, then):
        self.ctx = dialogue.ctx
        self._then = then
        self.then = None
        super().__init__(gen)

    def finish(self, value):
        resume = self._then
        self.then = lambda: resume(value)


def char_select(ctx):
    """charSelectDialogue: a button for each character able to act, then ABORT.
    The answer is that character's place, or 99 for ABORT."""
    import rules
    game = ctx.game
    able = [i for i, c in enumerate(game.party[:6]) if rules.test_character(c, 3)]
    names = [game.party[i].name for i in able] + [S_ABORT]
    r = (yield from ctx.run_dialogue(-1, names)) - 1
    if r == len(names) - 1:
        return 99
    return able[r]


class _ViewPicture:
    """A 176 x 120 picture over the 3D view."""

    def __init__(self, pixels: bytes):
        self.pixels = pixels
        self.version = 0

    def draw(self, buf, hud):
        import drawlist
        drawlist.raw(0, 0, 176, 120)
        for r in range(120):
            buf[r * 320:r * 320 + 176] = self.pixels[r * 176:(r + 1) * 176]


def lightning(game, frames: int = 4, frame_ms: int = 55):
    """Special event 0 (drawLightningColumn, four times): the column of lightning
    down the middle of the view, its pieces mirrored in turn, a new pattern
    each frame. A generator for a Dialog."""
    from scene import SceneBuilder
    shape = getattr(game.gfx, "lightning", None) if game.gfx is not None else None
    if shape is None:
        return
    scene = SceneBuilder(game.level, game.gfx, game.item_gfx, game)
    for _ in range(frames):
        out = bytearray(scene.render(game.player.x, game.player.y, game.player.facing))
        f = game.rng.randint(0, 1)
        y = 0
        for _piece in range(6):
            f ^= 1
            scene._blit(out, shape, 72, y, bool(f), (0, 0, 176, 120))
            y += 64
        waited = 0
        view = _ViewPicture(bytes(out))
        while waited < frame_ms:
            ev = yield view
            if getattr(ev, "kind", "") == "tick":
                waited += ev.dt


# displayParchment's maps: a letter's value -1, -2, -3 -> MAP.CPS's part at (x * 8, y)
MAP_X, MAP_Y = (0, 20, 0), (0, 0, 96)


def map_letter(game, value: int, then=None):
    """(trilogy build) displayParchment's bitmap branch: the map in the view's
    frame (drawSequenceBitmap("MAP", 0, x, y, 0)) until a click or a key.
    A ScriptDialog; None for a value with no map."""
    i = -value - 1
    if not 0 <= i < len(MAP_X):
        return None
    d = ScriptDialogue(game)
    d.picture("MAP", 0, MAP_X[i], MAP_Y[i], 0)
    d.ctx.view = PictureView(d.ctx, d)

    def wait():
        while True:
            ev = yield d.ctx.view
            if getattr(ev, "kind", "") in ("click", "key"):
                return 0
    return ScriptDialog(d, wait(), then or (lambda _: None))
