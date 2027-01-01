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
aesop.faces3 - (our addition) EOB1/2's extra portraits (a picture named portrait38b: hud.PORTRAIT_VARIANTS) in EOB3:
a character made or summoned with one keeps it in the game, in the enhanced graphics. EOB3 itself knows portrait 38;
the letter is kept here by the character's object, beside each save (savefiles.save_returning's "faces").

EOB3 draws every face by asking its tables for the "portrait resource" of a number: a character's "show portrait", and
the picture of the whole party at the end. The letter goes on that picture (Screen.face_alts) as it's asked for.
"""
from __future__ import annotations

from aesop import acts3, party3


def from_json(data) -> dict:
    out = {}
    for k, v in (data.items() if isinstance(data, dict) else ()):
        try:
            out[int(k)] = [int(v[0]), str(v[1])]
        except (ValueError, TypeError, IndexError):
            continue
    return out


def portrait(rt, obj: int) -> int:
    ob = rt.objects
    c = ob.cls("PC")
    at = c.base + c.public["W:portrait"]
    return int.from_bytes(ob.statics(obj)[at:at + 2], "little")


def letter(host, obj: int) -> str:
    """The character's extra portrait, "" for none (another has the object now, with another face: none)."""
    p, alt = host.face_alts.get(obj, (-1, ""))
    return alt if alt and portrait(host.runtime, obj) == p else ""


def install(host) -> None:
    rt = host.runtime
    ob = rt.objects
    showing = []

    def show(index, args, proceed):
        showing.append(index)
        try:
            return proceed()
        finally:
            showing.pop()

    def resource(index, args, proceed):
        num = proceed()
        alts = rt.screen.face_alts
        alts.pop(num, None)
        if host.face_alts and args:
            who = showing[-1:] or [p.obj for p in party3.party(rt)]
            alt = next((a for a in (letter(host, o) for o in who if portrait(rt, o) == args[0]) if a), "")
            if alt:
                alts[num] = alt
        return num
    ob.wrap(acts3.msg(rt, "show portrait"), show)
    ob.wrap(acts3.msg(rt, "portrait resource"), resource)


def tick(host) -> None:
    rt = host.runtime
    ob = rt.objects
    if host._faces3_on is not ob and ob.has_class("PC"):
        host._faces3_on = ob
        rt.screen.face_alts.clear()
        install(host)
    if host.new_faces is None or host._party() is None or host._in_menu():
        return
    new, host.new_faces = host.new_faces, None
    host.face_alts = {p.obj: [n, alt] for p, (n, alt) in zip(party3.party(rt)[:4], new) if alt}
    if not host.face_alts:
        return
    kernel, base = ob.statics(0), ob.cls("kernel").base
    for p in party3.party(rt):
        kernel[base + 250] |= 1 << p.box              # (plr_update: every box drawn again)
    ob.send(0, acts3.msg(rt, "refresh players"), [])
    rt.screen.dirty = True
