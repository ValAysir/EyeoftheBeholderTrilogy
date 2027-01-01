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
aesop.organise3 - (our addition) EOB3: everyone who joins stays with you. Six walk with the party; the others wait, to
be changed for them in the camp ("Organise Party") - each with all they own, spells and gambits too.

EOB3 has each of its ten characters as an object that's always there: a party member has a box (PC_num 0-5) and is in
the kernel's list `player`. One who waits has neither, as somebody not met yet - so who waits is kept here
(Host.bench), beside each save (savefiles.save_returning's "bench"). Nothing happens to them meanwhile: no hunger, no
healing; but half of what each of the six gets in experience is theirs too, on top of it, not out of it.

In the original a seventh could only come by sending somebody away for good, all they carried dropped on the floor.
Now he comes too, and who goes on with the party is chosen at once. Dropping a character is as it was: gone.

The choosing is EOB2's screen (transfer.TransferView, as Summon's), with a place for all ten.
"""
from __future__ import annotations

import dataclasses
from types import SimpleNamespace

import transfer
from aesop import acts3, party3

ACTIVE = 6
FEWEST = 4                                        # (EOB3's own rule, for dropping: "at least four adventurers")
SHARE = 2                                         # who waits gets one part in this many of a member's experience
NOBODY = 0xFFFF
RACE = 157
TABLES = 2003                                     # (EOB3's own helper, always there)
HEARTBEAT = 154
S_LINE = "Organise Party"
S_HEAD = ("Choose who goes on: six at most.", "The others wait, and keep all they have.")
S_HEAD_FULL = ("{} joins! Only six go on together.", "Choose the six. The others wait with all they have.")
S_MANY = "Only six can go\ron together.\rPick {} less."
S_FEW = "{} must go on\rtogether.\rPick {} more."
S_DEAD = "Somebody alive\rmust go on."
S_NO_EOB2 = "Organise Party needs Eye of the Beholder II's folder (the launcher)."


# ---- who is where ----
def _num(ob, obj: int) -> int:
    return ob.cls("PC").base + party3.PC_NUM


def waiting(host) -> list:
    """Those who wait (gone wrong - not there, in the party after all: left out)."""
    ob = host.runtime.objects
    return [o for o in host.bench if ob.lookup(o) >= 0 and ob.class_of(o) == "PC" and ob.statics(o)[_num(ob, o)] == 0xFF]


def line_up(host, chosen: list) -> None:
    """These go on, the others of the party wait. Who stays keeps the place; who comes takes one left free."""
    rt = host.runtime
    ob = rt.objects
    now = {p.box: p.obj for p in party3.party(rt)}
    everyone = list(now.values()) + [o for o in waiting(host) if o not in now.values()]
    chosen = [o for o in everyone if o in chosen][:ACTIVE]
    come = [o for o in chosen if o not in now.values()]
    row = [now[b] if now.get(b) in chosen else (come.pop(0) if come else None) for b in range(ACTIVE)]
    row = [o for o in row if o is not None] + come
    left = [o for o in everyone if o not in row]
    k = ob.cls("kernel")
    at = k.base + k.public["W:player"]
    for b in range(ACTIVE):
        who = row[b] if b < len(row) else NOBODY
        ob.statics(0)[at + 2 * b:at + 2 * b + 2] = who.to_bytes(2, "little")
    for o in left:
        ob.statics(o)[_num(ob, o)] = 0xFF
        ob.send(o, acts3.msg(rt, "reset hand flags"), [])
    for b, o in enumerate(row):
        new = ob.statics(o)[_num(ob, o)] == 0xFF
        ob.statics(o)[_num(ob, o)] = b
        if new:                                    # (its heart beats again, as when one joins)
            tick = int.from_bytes(ob.statics(0)[k.base + k.public["L:tick"]:][:4], "little")
            rt.rt_cancel([o, HEARTBEAT, 1, -1])
            rt.rt_notify([o, HEARTBEAT, 1, tick + 6])
            ob.send(o, acts3.msg(rt, "reset hand flags"), [])
    host.bench = left
    ob.send(0, acts3.msg(rt, "activate adventure screen"), [])
    ob.send(0, acts3.msg(rt, "force player update"), [])
    rt.screen.dirty = True


# ---- EOB3's own messages ----
def install(host) -> None:
    ob = host.runtime.objects
    if host._organise_on is ob or not ob.has_class("PC") or not ob.has_class("kernel"):
        return
    host._organise_on = ob
    rt = host.runtime

    def join(index, args, proceed):
        if index in host.bench:
            host.bench.remove(index)
        if ob.class_of(index) != "PC" or len(party3.party(rt)) < ACTIVE:
            return proceed()
        if host.eob2_folder() is None:             # (nothing to show the choice with: EOB3's own way)
            print("[eob3] " + S_NO_EOB2)
            return proceed()
        host.bench.append(index)                   # (everybody comes: who goes on is chosen now)
        organise(host, newcomer=index)
        return 1

    def experience(index, args, proceed):
        out = proceed()
        points = args[0] if args else 0
        if index != 0 or points <= 0 or not host.bench:
            return out
        living = sum(1 for box in range(ACTIVE) if ob.send(0, acts3.msg(rt, "qualify"), [box, 2]) > 0)
        part = points // living // SHARE if living else 0
        for o in waiting(host) if part else ():
            c = ob.cls("PC")
            S = ob.statics(o)
            if party3._w(S, c.base + party3.HPTS) > -10 and not S[c.base + party3.PCSTAT] & 8:
                ob.send(o, acts3.msg(rt, "experience"), [part])
        return out
    ob.wrap(acts3.msg(rt, "join party"), join)
    ob.wrap(acts3.msg(rt, "experience"), experience)


# ---- the choice ----
def sheet(host, obj: int):
    """A character as EOB2's screens know one (portrait, class ...), from EOB3's object."""
    from aesop import faces3
    ob = host.runtime.objects
    c = ob.cls("PC")
    S, b = ob.statics(obj), c.base
    # (EOB3's own characters' numbers go through its table: the picture's name tells which it is)
    res = ob.send(TABLES, acts3.msg(host.runtime, "portrait resource"), [faces3.portrait(host.runtime, obj)])
    name = (host.runtime.res.name(res) or "") if res > 0 else ""
    face = int(name.split()[-1]) if name.startswith("Portrait ") else 0
    if host.eob2_npc_faces and 44 <= face <= 49:  # (EOB2's joined characters, summoned: eob3_faces.EOB2_NPCS)
        face = 43 - face
    hp, top = party3._w(S, b + party3.HPTS), party3._w(S, b + party3.HMAX)
    return SimpleNamespace(
        obj=obj, present=True, name=bytes(S[b + party3.NAME:b + party3.NAME + party3.NAME_LEN]).split(b"\0", 1)[0].decode("latin-1"),
        portrait=face, portrait_alt=faces3.letter(host, obj), race_sex=S[b + RACE], cls=S[b + party3.CLASSES],
        levels=list(S[b + party3.LEVELS:b + party3.LEVELS + 3]), hp=hp, hp_max=top,
        dead=hp <= -10 or bool(S[b + party3.PCSTAT] & 8))


class OrganiseView(transfer.TransferView):
    """transfer's choosing screen with room for ten: two in a row, five rows, the buttons under them."""
    ROWS, ROW_Y, PITCH = 5, 18, 33
    BUTTONS = ((4, 185, 60, 12), (256, 185, 60, 12))         # CANCEL, OK

    def __init__(self, chars, selection: int, head, cancel: bool) -> None:
        super().__init__()
        self.mode, self.chars, self.selection, self.head, self.cancel = "choose", chars, selection, head, cancel

    def place(self, i: int) -> tuple:
        """The i-th one's whole box: x, y, w, h."""
        return 4 + (i % 2) * 159, self.ROW_Y + (i // 2) * self.PITCH, 154, 32

    def _draw_choose(self, buf, hud, light, dark, fill):
        import hud as H
        from games import T
        from party import CLASS_NAMES
        from rules import NUM_CLASSES
        buf[:] = bytes(64000)
        transfer._window(buf, 0, 0, 320, 200, light, dark, fill)
        f = hud.font6
        for i, c in enumerate(self.chars):
            x, y, w, h = self.place(i)
            H._fill(buf, x, y, x + 32, y + 32, 12)
            transfer._window(buf, x + 36, y, w - 36, h, light, dark, fill)
            face = H.character_face(hud, c)
            if c.dead:
                face = hud.dead_face
            if face is not None:
                H._blit(buf, face, x, y)
            on = bool(self.selection & (1 << i))
            if not on and getattr(hud, "disabled_face", None) is not None:
                H._blit(buf, hud.disabled_face, x, y)
            c1, c2 = (H.LIGHT_RED, H.WHITE) if on else (H.WHITE, 12)
            f.draw(buf, c.name, x + 40, y + 3, c1)
            f.draw(buf, CLASS_NAMES[c.cls] if c.cls < len(CLASS_NAMES) else "", x + 40, y + 10, c2)
            n = NUM_CLASSES[c.cls] if c.cls < len(NUM_CLASSES) else 1
            f.draw(buf, T.TRANSFER_LEVEL[0] % c.levels[0] + "".join(T.TRANSFER_LEVEL[1] % c.levels[k] for k in range(1, n)),
                   x + 40, y + 17, c2)
            f.draw(buf, "DEAD" if c.dead else f"HP {c.hp} of {c.hp_max}", x + 40, y + 24, c2)
        for s, y in zip(self.head, (3, 10)):
            f.draw(buf, s, 5, y, H.WHITE)
        count = f"{bin(self.selection).count('1')} of {ACTIVE}"
        f.draw(buf, count, 314 - 6 * len(count), 3, H.LIGHT_RED)
        for k, (x, y, w, h) in enumerate(self.BUTTONS):
            if k == 0 and not self.cancel:
                continue
            transfer._window(buf, x, y, w, h, light, dark, fill)
            s = T.TRANSFER_LABELS[k]
            f.draw(buf, s, x + (w - 6 * len(s)) // 2, y + 3, H.LIGHT_RED if self.highlight == self.button(k) else H.WHITE)
        if self.highlight < len(self.chars):
            x, y, w, h = self.place(self.highlight)
            H._hline(buf, x, x + w - 1, y, H.LIGHT_RED)
            H._hline(buf, x, x + w - 1, y + h - 1, H.LIGHT_RED)
            H._vline(buf, x, y, y + h - 1, H.LIGHT_RED)
            H._vline(buf, x + w - 1, y, y + h - 1, H.LIGHT_RED)

    # -- where the highlight goes: the places, then the buttons' row --
    def button(self, k: int) -> int:
        return (len(self.chars) + 1) // 2 * 2 + k

    def there(self, i: int) -> bool:
        return 0 <= i < len(self.chars) or i == self.button(1) or (i == self.button(0) and self.cancel)

    def move(self, by: int) -> None:
        n, i = self.button(1) + 1, self.highlight
        if abs(by) == 1:
            i ^= 1
            self.highlight = i if self.there(i) else self.highlight
            return
        for _ in range(n):
            i = (i + by) % n
            if self.there(i) or self.there(i ^ 1):
                break
        self.highlight = i if self.there(i) else i ^ 1


def _choose(view, need: int, most: int):
    """The chosen as bits; 0 when cancelled. `need`: this many at least."""
    while True:
        ev = yield view
        update = False
        if ev.kind == "key":
            if ev.key in ("left", "right"):
                view.move(1)
            elif ev.key in ("up", "down"):
                view.move(-2 if ev.key == "up" else 2)
            elif ev.key in ("enter", " "):
                update = True
            elif ev.key == "esc" and view.cancel:
                return 0
        elif ev.kind == "click":
            spots = [(i, view.place(i)) for i in range(len(view.chars))] + \
                [(view.button(k), b) for k, b in enumerate(view.BUTTONS) if k or view.cancel]
            for i, rect in spots:
                if transfer._inside(ev, rect):
                    view.highlight, update = i, True
                    break
        if not update:
            continue
        if view.highlight < len(view.chars):
            view.selection ^= 1 << view.highlight
            continue
        if view.highlight == view.button(0):
            return 0
        count = bin(view.selection).count("1")
        if count > most:
            yield from transfer._message(view, S_MANY.format(count - most))
        elif count < need:
            yield from transfer._message(view, S_FEW.format({4: "Four", 6: "Six"}.get(need, need), need - count))
        elif all(c.dead for i, c in enumerate(view.chars) if view.selection & (1 << i)):
            yield from transfer._message(view, S_DEAD)
        else:
            return view.selection


def choice(chars: list, active: int, newcomer: str = "") -> transfer.Dialog:
    """The screen: `active` of them (the first ones) go on now. With a `newcomer`, exactly six must be chosen."""
    head = tuple(s.format(newcomer) for s in S_HEAD_FULL) if newcomer else S_HEAD
    view = OrganiseView(chars, (1 << active) - 1, head, cancel=not newcomer)
    return transfer.Dialog(_choose(view, ACTIVE if newcomer else min(FEWEST, len(chars)), ACTIVE))


def _faces(host, hud, data_dir) -> None:
    """EOB3's own characters' portraits (69 and on) for EOB2's screen."""
    import eob3_faces
    import games
    from assets import read_game_file
    from formats import load_palette
    pal = load_palette(bytes(read_game_file(data_dir, games.current().launcher_palette)))
    k = 4 if max(max(c[:3]) for c in pal) <= 63 else 1
    pal8 = [tuple(v * k for v in c[:3]) for c in pal]
    allowed = sorted({v for f in hud.portraits[:44] for v in f.pixels} - {0})
    cache: dict = {}
    rgb = eob3_faces.load_rgb(host.eye_res)
    plain = hud.portraits[0].key is None                     # (Portraits: Original - no redrawn names)
    hud.extra_faces = {p: dataclasses.replace(hud.portraits[0], width=32, height=32, alt_keys=(),
                                              key=None if plain else f"portraits/npcs/portrait_{p}",
                                              pixels=eob3_faces.to_indexed(rgb[p], pal8, allowed, cache))
                       for p in range(len(hud.portraits), len(rgb))}


def organise(host, newcomer: int | None = None) -> bool:
    """The screen, over everything; then the party as chosen. False: cancelled."""
    import games
    import hud as H
    from aesop.runtime import Quit
    from menus import main_menu_background
    eob2 = host.eob2_folder()
    if not eob2:
        host._log(S_NO_EOB2)
        return False
    here = [p.obj for p in party3.party(host.runtime)]
    people = here + waiting(host)
    chars = [sheet(host, o) for o in people]
    name = next((c.name for c in chars if c.obj == newcomer), "")
    was = games.current().id
    with host.standing_still():
        try:
            hud = host._eob2_side(eob2)
            _faces(host, hud, eob2)
            palette = main_menu_background(eob2)[1]
            with host._eob2_screens():
                got = transfer._run_dialog(host.canvas, host.pg.time.Clock(), hud, palette, host.scale,
                                           choice(chars, len(here), name))
        finally:
            games.select(was)
            H.apply_colours()
    if got is False:
        raise Quit("window closed")
    if not got:
        return False
    line_up(host, [o for i, o in enumerate(people) if got & (1 << i)])
    return True
