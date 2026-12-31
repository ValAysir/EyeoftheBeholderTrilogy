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
#
# Based on ScummVM's Kyra engine (engines/kyra/engine/chargen.cpp,
# TransferPartyWiz), also GPLv3.

"""(trilogy build) "TRANSFER EOB I PARTY": an EOB1 party carried into EOB2,
as the original's TransferPartyWiz does - the save read, every character's
stats converted, four chosen, their things converted (some dropped),
Khelben's coin given. EOB2 must be the game selected; its tables are T."""
from __future__ import annotations

import faces
from party import CLASS_TYPES, SLOT_QUIVER, Character

NPC_SLOT_SKIP = (60, 62, 63, 83)         # convertItem: items never used for a name


def read_party(data: bytes, extras: dict | None) -> tuple[list[Character], list]:
    """An EOB1 save's six characters and its item table (loadGameState, slot
    -1: an NPC's portrait -n becomes the pool's face n + 43). (our addition)
    Our extras come along: the pool face, the extra face's letter, the gambits."""
    import gambits
    from items import Item
    from party import parse_save
    import games
    sv = parse_save(data, games.REGISTRY["eob1"].tables.SAVE_LAYOUT)   # (E9: always EOB1's file)
    chars = sv.characters[:6]
    for c in chars:
        c.portrait = faces.npc_face(c.portrait)
    if extras:
        for c, alt in zip(chars, extras.get("portrait_alt", [])):
            c.portrait_alt = str(alt or "")
        for c, face in zip(chars, extras.get("portrait_pool", [])):
            if isinstance(face, int) and 0 <= face < faces.POOL_SIZE and faces.stand_in(face, 44) == c.portrait:
                c.portrait = face
        from games import T
        for c, data_ in zip(chars, extras.get("gambits", [])):    # (each spell by its name: E11a)
            gambits.from_json(c, gambits.translate_spells(data_, games.REGISTRY["eob1"].tables, T))
    return chars, [Item(*t) for t in sv.items]


def convert_stats(chars: list[Character]) -> None:
    """TransferPartyWiz::convertStats."""
    from games import T
    for c in chars:
        flags = 0
        for k in range(25):
            if c.mage_spells_known & (1 << k):
                f = T.TRANSFER_CONVERT[k + 1] - 1
                if f != -1:
                    flags |= 1 << f
        c.mage_spells_known = flags
        c.armor_class = 0
        c.disabled_slots = 0
        c.flags &= 1
        c.hp = c.hp_max
        c.food = 100
        c.effect_flags = 0
        c.damage_taken = 0
        c.cleric_spells = [0] * len(c.cleric_spells)
        c.mage_spells = [0] * len(c.mage_spells)
        c.timers = [0] * len(c.timers)
        c.events = [0] * len(c.events)
        c.effects_remainder = [0] * len(c.effects_remainder)
        c.slot_status = [0] * len(c.slot_status)
        for i in range(3):
            t = CLASS_TYPES[c.cls][i]
            if t == -1:
                continue
            if c.experience[i] > T.TRANSFER_EXP[t]:
                c.experience[i] = T.TRANSFER_EXP[t]
        import party
        party.give_starting_spells(c)


def convert_item(items, old: list, item: int, old_names=None) -> int:
    """TransferPartyWiz::convertItem: the EOB1 item as an EOB2 one, named as an
    EOB2 item of its type (and icon); 0 when it doesn't come along."""
    from games import T
    from items import FREE
    if not item or not 0 <= item < len(old):
        return 0
    o = old[item]
    if not 0 <= o.type < len(T.TRANSFER_ITEMS) or not T.TRANSFER_ITEMS[o.type]:
        return 0
    new = items.duplicate(1)
    if not new:
        return 0
    n = items.items[new]
    n.flags, n.icon, n.type, n.level = o.flags | 0x40, o.icon, o.type, 0xFF

    def drop():
        n.block, n.level, n.next, n.prev = FREE, 0, 0, 0
        return 0

    if n.type in (34, 35):
        v = o.value + (25 if n.type == 35 else 0)
        n.value = T.TRANSFER_CONVERT[v] if 0 <= v < len(T.TRANSFER_CONVERT) else 0
        if not n.value:
            return drop()
    elif n.type == 39:
        n.value = o.value - 1
    elif n.type == 48:
        if o.value == 5:
            return drop()
        n.value = o.value
        n.flags = ((o.flags & 0x3F) + 3) | 0x40
    else:
        if n.type == 18:
            n.icon = 19
        n.value = o.value
    kind = (items.types[n.type].extra & 0x7F) - 1 if n.type < len(items.types) else -1
    if kind in (0, 1, 2):
        if n.value:
            n.flags |= 0x80
    elif kind in (4, 5, 8, 9, 13, 15, 17):
        n.flags |= 0x80
    for same_icon in (True, False):
        for i in range(1, len(items.items)):
            if i in NPC_SLOT_SKIP or i == new:
                continue
            t = items.items[i]
            if t.level or t.block == -2 or t.type != n.type or (same_icon and t.icon != n.icon):
                continue
            n.name_unid, n.name_id = t.name_unid, t.name_id
            n.level = 0
            _keep_own_names(items, new, o, old_names)
            return new
    return drop()


def _keep_own_names(items, new: int, o, old_names) -> None:
    """(our addition) An EOB1 item with a name of its own that EOB2 has no item called
    (EOB1's Plate Mail of Great Beauty, a named sword) keeps it (items.own_names), rather
    than taking the EOB2 item's of its kind - which its record keeps, for the original."""
    if not old_names:
        return
    own = []
    for field_ in ("name_unid", "name_id"):
        k = getattr(o, field_)
        name = old_names[k] if 0 < k < len(old_names) else ""
        own.append(name if name and name not in items.names else None)
    if any(own):
        items.own_names[new] = tuple(own)


_EOB1_NAMES = None


def eob1_item_names():
    """EOB1's item names (its ITEM.DAT, from the EOB1 folder in the settings), or None."""
    global _EOB1_NAMES
    if _EOB1_NAMES is None:
        try:
            import settings
            import games
            from items import load_items
            folder = settings.data_dir_for(settings.load(), "eob1")
            keep = games.current().id
            games.select("eob1")
            try:
                _EOB1_NAMES = load_items(folder).names if folder else []
            finally:
                games.select(keep)
        except Exception as exc:                # noqa: BLE001 (no EOB1 folder: EOB2's names)
            print(f"[transfer] EOB1's item names: {exc}")
            _EOB1_NAMES = []
    return _EOB1_NAMES or None


def _convert_inventory(items, old, party, old_names=None) -> None:
    """TransferPartyWiz::convertInventory: each slot's item converted; the
    quiver's ring item by item."""
    for c in party[:4]:
        for slot in range(27):
            item = c.inventory[slot]
            if slot == SLOT_QUIVER:
                c.inventory[slot] = 0
                first = cur = item
                force = True
                while (cur and cur != first) or force:
                    force = False
                    new = convert_item(items, old, cur, old_names)
                    c.inventory[slot] = items.ring_insert(c.inventory[slot], new, -2, 0)
                    cur = old[cur].prev if 0 < cur < len(old) else 0
            else:
                c.inventory[slot] = convert_item(items, old, item, old_names)


def _give_khelbens_coin(items, party) -> None:
    """TransferPartyWiz::giveKhelbensCoin: the first free pack slot, or
    character 0's slot 2 if every pack is full."""
    from party import create_inventory_item
    for c in party[:4]:
        for slot in range(2, 16):
            if not c.inventory[slot]:
                create_inventory_item(items, c, 93, -1, slot)
                return
    party[0].inventory[2] = 0
    create_inventory_item(items, party[0], 93, -1, 2)


def make_party(items, chars: list[Character], old: list, selection: int) -> list[Character]:
    """TransferPartyWiz::start, after the choice: the chosen (bits of
    `selection`) in places 0-3, their things converted, the coin, two empty
    places. Armour class is recalculated."""
    import types
    import inventory
    party = [c for i, c in enumerate(chars[:6]) if selection & (1 << i)][:4]
    for i, c in enumerate(party):
        c.id = i
    _convert_inventory(items, old, party, eob1_item_names())
    _give_khelbens_coin(items, party)
    party += [Character(id=k) for k in range(len(party), 6)]
    view = types.SimpleNamespace(party=party, items=items)
    for ci, c in enumerate(party[:4]):
        if c.present:
            inventory.recalc_armor_class(view, ci)
    return party


# --- (E7 Task 4) Where the party comes from, and the screen ------------------------------------

S_NO_SAVES = "No EOB I saves\rwere found."      # (our addition)
S_FROM = "Transfer a party from:"               # (our addition)
S_FINISHED = "EOB I: finished game"             # (our addition)
S_FOLDER = "EOB I folder: EOBDATA.SAV"          # (our addition)
S_OK, S_CANCEL = "OK", "CANCEL"


def sources(eob1_saves=None, eob1_data=None) -> list:
    """(our addition, in place of ScummVM's list of targets) Where an EOB1
    party can come from, as (label, load() -> (save bytes, extras or None)):
    EOB1's final save (written at its end, as the original's "final save for
    party transfer"), each named EOB1 slot (quick save and autosave too), and
    an EOBDATA.SAV in the EOB1 data folder."""
    import json
    from pathlib import Path
    import paths
    import saveload
    if eob1_saves is None:
        eob1_saves = paths.game_save_dir("eob1")
        if eob1_data is None:
            import settings
            eob1_data = settings.data_dir_for(settings.load(), "eob1")
    folder = Path(eob1_saves)
    out = []

    def from_file(path, extras=None):
        return lambda: (Path(path).read_bytes(), extras)

    final = folder / saveload.FINAL_NAME
    if final.is_file():
        out.append((S_FINISHED, from_file(final)))
    try:
        index = json.loads((folder / "slots.json").read_text())
    except (OSError, ValueError):
        index = {}
    for s in range(saveload.NUM_SLOTS + 2):
        entry = index.get(str(s))
        name = {saveload.QUICK_SLOT: "QUICK.SAV", saveload.AUTO_SLOT: "AUTO.SAV"}.get(s, f"SLOT{s + 1}.SAV")
        if entry and (folder / name).is_file():
            out.append((entry.get("name") or name, from_file(folder / name, entry.get("extras"))))
    if eob1_data:
        orig = Path(eob1_data) / "EOBDATA.SAV"
        if orig.is_file():
            out.append((S_FOLDER, from_file(orig)))
    return out


def _window(buf, x, y, w, h, light, dark, fill) -> None:
    """(E12 follow-up) A box of the transfer's screens; the enhanced graphics get it as stone
    (a window, or a button when low), as the camp's and the menus' boxes."""
    import hud as H
    H.stone(buf, x, y, w, h, lambda: H.draw_box(buf, x, y, w, h, light, dark, fill))


def draw_frame(view, buf, hud, record: bool):
    """(E12 follow-up) One frame of the transfer: the view drawn into buf; with `record` (the
    enhanced graphics) the ops noted while drawing - the stone, the faces, the text - else None."""
    import drawlist
    if not record:
        view.draw(buf, hud)
        return None
    drawlist.begin(buf)
    try:
        view.draw(buf, hud)
    finally:
        rec = drawlist.end()
    return rec.ops if rec is not None else []


class TransferView:
    """What the transfer shows: the list of sources, the choose-four screen
    (selectCharactersMenu, drawCharPortraitWithStats), or a message with OK."""

    def __init__(self):
        self.mode = "sources"
        self.lines: list[str] = []
        self.line_rects: list = []
        self.chars: list = []
        self.selection = 0
        self.highlight = 0
        self.message = None
        self.ok_rect = (0, 0, 0, 0)
        self.under = None                       # the screen under a message
        self.title = S_FROM                     # (E3-6: EOB3's Summon has its own)

    def draw(self, buf, hud):
        from games import T
        import hud as H
        light, dark, fill = T.GUI_FRAME
        if self.mode == "sources" or (self.mode == "message" and self.under == "sources"):
            buf[:] = bytes(64000)
            _window(buf, 40, 30, 240, 20 + 10 * max(1, len(self.lines)), light, dark, fill)
            hud.font8.draw(buf, self.title, 48, 36, H.WHITE)
            for i, (s, r) in enumerate(zip(self.lines, self.line_rects)):
                hud.font8.draw(buf, s, r[0], r[1], H.LIGHT_RED if i == self.highlight else H.WHITE)
        elif self.mode == "choose" or self.under == "choose":
            self._draw_choose(buf, hud, light, dark, fill)
        if self.mode == "message":
            lines = self.message.split("\r")
            h = 26 + 8 * len(lines)
            _window(buf, 72, 60, 176, h, light, dark, fill)
            for i, s in enumerate(lines):
                hud.font8.draw(buf, s, 80, 66 + 8 * i, H.WHITE)
            x, y, w, bh = self.ok_rect
            _window(buf, x, y, w, bh, light, dark, fill)
            hud.font8.draw(buf, S_OK, x + 4, y + 2, H.LIGHT_RED)

    def _draw_choose(self, buf, hud, light, dark, fill):
        """selectCharactersMenu's page: the dialog box, the six, the headlines,
        CANCEL and OK."""
        from games import T
        import hud as H
        from party import CLASS_NAMES, RACE_SEX_NAMES
        from rules import NUM_CLASSES
        buf[:] = bytes(64000)
        _window(buf, 0, 0, 320, 163, light, dark, fill)
        for i in range(6):
            x, y = (i % 2) * 159, (i // 2) * 40
            H._fill(buf, x + 4, y + 24, x + 36, y + 57, 12)
            _window(buf, x + 40, y + 24, 118, 34, light, dark, fill)
            c = self.chars[i] if i < len(self.chars) else None
            if c is None or not c.present:
                continue
            face = H.character_face(hud, c)
            if face is not None:
                H._blit(buf, face, x + 4, y + 25)
            on = bool(self.selection & (1 << i))
            if not on and getattr(hud, "disabled_face", None) is not None:
                H._blit(buf, hud.disabled_face, x + 4, y + 25)
            c1, c2 = (H.LIGHT_RED, H.WHITE) if on else (H.WHITE, 12)
            f = hud.font6
            f.draw(buf, c.name, x + 44, y + 27, c1)
            f.draw(buf, RACE_SEX_NAMES[c.race_sex], x + 43, y + 36, c2)
            f.draw(buf, CLASS_NAMES[c.cls], x + 43, y + 43, c2)
            lv = T.TRANSFER_LEVEL[0] % c.levels[0] + "".join(T.TRANSFER_LEVEL[1] % c.levels[k]
                                                             for k in range(1, NUM_CLASSES[c.cls]))
            f.draw(buf, lv, x + 43, y + 50, c2)
        for s, (x, y) in zip(T.TRANSFER_HEADLINES, ((5, 3), (5, 10))):
            hud.font6.draw(buf, s, x, y, H.WHITE)
        for k, (x1, y1, x2, y2) in enumerate(((4, 148, 47, 160), (272, 148, 315, 160))):
            _window(buf, x1, y1, x2 - x1, y2 - y1, light, dark, fill)
            hud.font6.draw(buf, T.TRANSFER_LABELS[k], (9, 288)[k], 151,
                           H.LIGHT_RED if self.highlight == 6 + k else H.WHITE)
        if self.highlight < 6:                  # (updateBoxFrameHighLight: the place's frame)
            x1, y1, x2, y2 = T.TRANSFER_FRAMES[self.highlight]
            H._hline(buf, x1, x2, y1, H.LIGHT_RED)
            H._hline(buf, x1, x2, y2, H.LIGHT_RED)
            H._vline(buf, x1, y1, y2, H.LIGHT_RED)
            H._vline(buf, x2, y1, y2, H.LIGHT_RED)


def _inside(ev, rect) -> bool:
    x, y, w, h = rect
    return x <= ev.x < x + w and y <= ev.y < y + h


def _message(view, text):
    """messageDialog: the text and an OK button (Enter, Space or 'o' too)."""
    view.under, view.mode, view.message = view.mode, "message", text
    lines = text.count("\r") + 1
    view.ok_rect = (210, 60 + 26 + 8 * lines - 16, 30, 12)
    while True:
        ev = yield view
        if (ev.kind == "click" and _inside(ev, view.ok_rect)) or \
                (ev.kind == "key" and ev.key in ("enter", " ", "o")):
            break
    view.mode, view.under, view.message = view.under, None, None


def _choose_source(view, srcs):
    view.mode = "sources"
    view.lines = [label for label, _ in srcs] + [S_CANCEL]
    view.line_rects = [(48, 50 + 10 * i, 224, 9) for i in range(len(view.lines))]
    view.highlight = 0
    while True:
        ev = yield view
        if ev.kind in ("move", "click"):
            hit = next((i for i, r in enumerate(view.line_rects) if _inside(ev, r)), None)
            if hit is not None:
                view.highlight = hit
                if ev.kind == "click":
                    break
        elif ev.kind == "key":
            if ev.key == "up":
                view.highlight = (view.highlight - 1) % len(view.lines)
            elif ev.key == "down":
                view.highlight = (view.highlight + 1) % len(view.lines)
            elif ev.key in ("enter", " "):
                break
            elif ev.key == "esc":
                return None
    return None if view.highlight >= len(srcs) else srcs[view.highlight][1]


def _choose_four(view, selection: int = 0):
    """TransferPartyWiz::selectCharactersMenu: pick (or unpick) places 0-5;
    CANCEL (6) or OK (7) - OK only with exactly four. `selection`: those picked to
    begin with (EOB3's Summon: everyone, to deselect)."""
    from games import T
    view.mode, view.selection, view.highlight = "choose", selection, 0
    while True:
        ev = yield view
        update = False
        if ev.kind == "key":
            if ev.key in ("left", "right"):
                view.highlight ^= 1
            elif ev.key == "up":
                view.highlight = (view.highlight - 2) % 8
            elif ev.key == "down":
                view.highlight = (view.highlight + 2) % 8
            elif ev.key in ("enter", " "):
                update = True
            elif ev.key == "esc":
                view.highlight, update = 6, True
        elif ev.kind == "click":
            for i, (x1, y1, x2, y2) in enumerate(T.TRANSFER_FRAMES):
                if x1 <= ev.x <= x2 and y1 <= ev.y <= y2:
                    view.highlight, update = i, True
                    break
        if not update:
            continue
        h = view.highlight
        if h < 6:
            if h < len(view.chars) and view.chars[h].present:
                view.selection ^= 1 << h
            continue
        if h == 6:
            return 0
        count = bin(view.selection).count("1")
        if count == 4:
            yield from _message(view, T.TRANSFER_STRINGS[2])
            return view.selection
        yield from _message(view, T.TRANSFER_STRINGS[0 if count < 4 else 1])


def _transfer(view, srcs):
    if not srcs:
        yield from _message(view, S_NO_SAVES)
        return None
    load = yield from _choose_source(view, srcs)
    if load is None:
        return None
    try:
        data, extras = load()
        chars, old = read_party(data, extras)
    except (OSError, ValueError) as exc:
        print(f"[transfer] couldn't read the save: {exc}")
        yield from _message(view, S_NO_SAVES)
        return None
    convert_stats(chars)
    view.chars = chars
    selection = yield from _choose_four(view)
    if not selection:
        return None
    return chars, old, selection


from menus import Dialog  # noqa: E402  (no pygame: menus imports it only where it draws a window)


class TransferDialog(Dialog):
    """(trilogy build) TransferPartyWiz's screens as a menus.Dialog: `result` is
    (characters, the save's items, the four chosen as bits) or None. The game
    then makes the party in its own item table (make_party)."""

    def __init__(self, hud, sources=None):
        self.hud = hud
        super().__init__(_transfer(TransferView(), globals()["sources"]() if sources is None else sources))


def _pick_save(view, srcs, none_text):
    """(E3-6) A save from `srcs` (label, load() -> bytes): its bytes, or None."""
    if not srcs:
        yield from _message(view, none_text)
        return None
    load = yield from _choose_source(view, srcs)
    if load is None:
        return None
    try:
        return load()
    except OSError as exc:
        print(f"[transfer] couldn't read the save: {exc}")
        yield from _message(view, none_text)
        return None


S_SUMMON_FROM = "Summon the heroes from:"          # (E3-6, our addition: EOB3's Summon the Heroes)
S_NO_EOB2_SAVES = "No EOB II saves\rwere found."


def choose_save(screen, clock, hud, palette, scale: int, srcs, title: str = S_SUMMON_FROM,
                none_text: str = S_NO_EOB2_SAVES):
    """(E3-6) Pick a save from `srcs` in the window: its bytes, None if cancelled (or there
    are none), False if the window was closed."""
    view = TransferView()
    view.title = title
    return _run_dialog(screen, clock, hud, palette, scale, Dialog(_pick_save(view, srcs, none_text)))


def _pick_four(view, chars):
    view.chars = chars
    everyone = sum(1 << i for i, c in enumerate(chars[:6]) if c.present)
    return (yield from _choose_four(view, everyone))


def choose_four(screen, clock, hud, palette, scale: int, chars):
    """(EOB3's Summon, our addition) Everyone shown and picked; deselect down to four:
    the four as bits, None if cancelled, False if the window was closed."""
    got = _run_dialog(screen, clock, hud, palette, scale, Dialog(_pick_four(TransferView(), chars)))
    return got if got is False else (got or None)


def run(screen, clock, hud, palette, scale: int = 3):
    """(trilogy build) The transfer in the window, as the main menu runs: the
    result as TransferDialog's (None: cancelled), or False if the window was closed."""
    return _run_dialog(screen, clock, hud, palette, scale, TransferDialog(hud))


def _run_dialog(screen, clock, hud, palette, scale, dialog):
    import pygame
    from camp import Event
    from controllers import MenuPad
    from renderer import ScreenPresenter
    presenter = ScreenPresenter(screen, scale)
    names = {pygame.K_ESCAPE: "esc", pygame.K_UP: "up", pygame.K_DOWN: "down", pygame.K_LEFT: "left",
             pygame.K_RIGHT: "right", pygame.K_RETURN: "enter", pygame.K_KP_ENTER: "enter", pygame.K_SPACE: " "}
    pad = MenuPad()
    buf = bytearray(64000)
    try:
        while not dialog.done:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return False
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
                        elif event.button == 1:
                            dialog.send(Event("click", *pos))
            dt = clock.tick(30)
            for key in pad.keys(dt):
                if not dialog.done:
                    dialog.send(Event("key", key=key))
            dialog.tick(dt)
            ops = None
            if dialog.view is not None:
                ops = draw_frame(dialog.view, buf, hud, presenter.enhanced)
            presenter.show(buf, palette, ops)
        return dialog.result
    finally:
        presenter.close()
