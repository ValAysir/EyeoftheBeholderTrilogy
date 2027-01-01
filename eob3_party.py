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
eob3_party - (EOB3 step E3-6) the party EOB3's scripts take in, made by our EOB2 side.

EYE.RES builds its party from a file in Eye of the Beholder II's save layout (aesop/
transfer.py). "Gather a New Party": our EOB2 character creation makes four characters at
START_LEVEL (the original's default party sits at 10-12; Thirdeye starts at 11), with
EOB2's starting kit, and party_file() writes them in that layout. "Summon the Heroes of
Darkmoon": eob2_sources() lists the EOB2 saves to pick from - ours and the EOB2 folder's.
The current game must be EOB2 (games.select("eob2")) for the layout and the kit.
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

START_LEVEL = 11
SAVE_SIZE = 46891               # EOB2's save file (EOBDATA0-5.SAV)

# EOB3's experience tables (CHGEN.EXE's data at 0x18210, in its own pointer table's order -
# our class types': fighter, mage, cleric, thief, paladin, ranger): levels 1-13. EOB2's own
# stop sooner (its clerics at 10), so a level-11 EOB3 character's experience comes from here.
_FIGHTER = (0, 2000, 4000, 8000, 16000, 32000, 64000, 125000, 250000, 500000, 750000, 1000000, 1250000)
_MAGE = (0, 2500, 5000, 10000, 20000, 40000, 60000, 90000, 135000, 250000, 375000, 750000, 1125000)
_CLERIC = (0, 1500, 3000, 6000, 13000, 27500, 55000, 110000, 225000, 450000, 675000, 900000, 1125000)
_THIEF = (0, 1250, 2500, 5000, 10000, 20000, 40000, 70000, 110000, 160000, 220000, 440000, 660000)
_PALADIN = (0, 2250, 4500, 9000, 18000, 36000, 75000, 150000, 300000, 600000, 900000, 1200000, 1500000)
EXPERIENCE_TABLES = (_FIGHTER, _MAGE, _CLERIC, _THIEF, _PALADIN, _PALADIN)


def eob3_experience(cls: int, index: int, level: int) -> int | None:
    """Experience for `level` in the class's `index`-th class type, by EOB3's tables
    (as rules.required_experience by EOB1/2's); None for no such class or level."""
    from party import CLASS_TYPES
    t = CLASS_TYPES[cls][index]
    if t < 0:
        return None
    table = EXPERIENCE_TABLES[t]
    return table[level - 1] if 1 <= level <= len(table) else None


def new_party_items(chars: list, eob2_dir, rng):
    """Make the four ready to play as EOB2's creation does (party.start_party: the starting
    kit, a mage's book, Turn Undead...); returns the item table their kit is in."""
    from items import load_items
    from party import start_party
    items = load_items(eob2_dir)
    start_party(chars, items, rng)
    return items


def party_file(chars: list, items, name: str = "") -> bytes:
    """The characters (up to six) and their items in EOB2's save layout; the rest of the
    file (where the party stands, the levels) zero - the scripts read only these."""
    import saveload
    from games import T
    from party import Character
    L = T.SAVE_LAYOUT
    out = bytearray(name.encode("cp437", "replace")[:L.header - 1].ljust(L.header, b"\0"))
    party = list(chars[:6])
    while len(party) < 6:
        party.append(Character(id=len(party)))
    for c in party:
        out += saveload._char_record(c, L)
    out += bytes(L.party_size() + L.script_size())
    table = items.items if items is not None else []
    for i in range(L.items):
        out += saveload.item_record(table[i]) if i < len(table) else \
            struct.pack("<BBBbbbhhhBb", 0, 0, 0, 0, 0, 0, -1, 0, 0, 0, 0)
    out += bytes(L.size() - len(out))
    return bytes(out)


def with_starting_spells(data: bytes) -> bytes:
    """(our addition) An EOB2 save's party for EOB3's scripts, with a cleric's Cure Light Wounds and a mage's Magic
    Missile memorised if they have no spells memorised (party.give_starting_spells). Only the characters' spell
    slots change; a file we can't read is returned as it is."""
    import saveload
    from games import T
    from party import give_starting_spells, parse_save
    L = T.SAVE_LAYOUT
    try:
        chars = parse_save(data, L).characters[:6]
        out = bytearray(data)
        for i, c in enumerate(chars):
            if not c.flags & 1:
                continue
            before = (list(c.mage_spells), list(c.cleric_spells))
            give_starting_spells(c)
            if (c.mage_spells, c.cleric_spells) != before:
                at = L.header + i * L.char_size
                out[at:at + L.char_size] = saveload._char_record(c, L)
        return bytes(out)
    except Exception as exc:                      # noqa: BLE001 (unreadable: as it was)
        print(f"[eob3_party] starting spells: {exc}")
        return data


def summon_party(data: bytes, extras: dict | None = None) -> list:
    """An EOB2 save's six characters, with our extras' faces, for the choose-four screen
    (EOB2's own joined characters, portrait -1 to -6, are drawn by EOB2's screens as they are)."""
    import faces
    import games
    from party import parse_save
    chars = parse_save(data, games.REGISTRY["eob2"].tables.SAVE_LAYOUT).characters[:6]
    extras = extras or {}
    for c, alt in zip(chars, extras.get("portrait_alt", [])):
        c.portrait_alt = str(alt or "")
    for c, face in zip(chars, extras.get("portrait_pool", [])):
        if isinstance(face, int) and 0 <= face < faces.POOL_SIZE and faces.stand_in(face, 69) == c.portrait:
            c.portrait = face
    return chars


def keep_only(data: bytes, selection: int, extras: dict | None = None):
    """(our addition) The save with only the chosen places (bits) present - EOB3's transfer
    takes the first four present - and their gambits, in the same order."""
    import games
    L = games.REGISTRY["eob2"].tables.SAVE_LAYOUT
    out, kept = bytearray(data), []
    for i in range(6):
        at = L.header + i * L.char_size + 1              # (the record's flags; bit 0: present)
        if selection & (1 << i) and out[at] & 1:
            kept.append(i)
        else:
            out[at] &= 0xFE
    set_eob3_faces(out, L)
    all_gambits = list((extras or {}).get("gambits") or [])
    return bytes(out), [all_gambits[i] if i < len(all_gambits) else None for i in kept[:4]]


def chosen_faces(kept: bytes, extras: dict | None = None) -> list:
    """(our addition) keep_only's four, as EOB3 takes them: [(portrait, an extra portrait's letter or "")]."""
    import games
    from party import parse_save
    alts = list((extras or {}).get("portrait_alt") or [])
    chars = parse_save(kept, games.REGISTRY["eob2"].tables.SAVE_LAYOUT).characters[:6]
    return [(c.portrait, str(alts[i] or "") if i < len(alts) else "") for i, c in enumerate(chars) if c.present][:4]


def set_eob3_faces(out: bytearray, L) -> None:
    """(our fix) EOB2's joined characters (portrait -1 Insal .. -6 Amber) had no face in EOB3.
    They become its portraits 44-49, which eob3_faces.use_eob2_npcs draws as them; one of
    EOB1's joined characters who had that number takes the face EOB1's saves use for it."""
    import faces
    from party import parse_save
    import saveload
    chars = parse_save(bytes(out), L).characters[:6]
    for i, c in enumerate(chars):
        if not c.present:
            continue
        was = saveload._char_record(c, L)
        if -6 <= c.portrait <= -1:
            c.portrait = 43 - c.portrait
        elif 44 <= c.portrait <= 49:
            c.portrait = faces.NPC_FACES[c.portrait][2]
        else:
            continue
        for k, (old, new) in enumerate(zip(was, saveload._char_record(c, L))):
            if old != new:                               # (the portrait's byte only)
                out[L.header + i * L.char_size + k] = new


def present_count(data: bytes) -> int:
    import games
    L = games.REGISTRY["eob2"].tables.SAVE_LAYOUT
    return sum(data[L.header + i * L.char_size + 1] & 1 for i in range(6))


class SavedParty(bytes):
    """(E3-8d) An EOB2 save's bytes, with our extras (the gambits) when it's one of ours."""
    extras: dict = {}


def eob2_sources(saves_dir=None, data_dir=None) -> list:
    """Where an EOB2 party can come from, as (label, load() -> bytes): our EOB2 slots (named,
    the quick save, the autosave) and the EOB2 folder's EOBDATA0-5.SAV - only whole saves."""
    import saveload
    if saves_dir is None:
        import paths
        saves_dir = paths.game_save_dir("eob2")
    if data_dir is None:
        import launcher
        import settings
        data_dir = launcher.find_data_dir(settings.data_dir_for(settings.load(), "eob2"), "eob2")
    out = []

    def whole(path) -> bool:
        try:
            return path.is_file() and path.stat().st_size == SAVE_SIZE
        except OSError:
            return False

    def loader(path, extras=None):
        def load():
            got = SavedParty(with_starting_spells(Path(path).read_bytes()))
            got.extras = extras or {}
            return got
        return load

    folder = Path(saves_dir)
    try:
        index = json.loads((folder / "slots.json").read_text())
    except (OSError, ValueError):
        index = {}
    for s in range(saveload.NUM_SLOTS + 2):
        entry = index.get(str(s))
        fname = {saveload.QUICK_SLOT: "QUICK.SAV", saveload.AUTO_SLOT: "AUTO.SAV"}.get(s, f"SLOT{s + 1}.SAV")
        if entry and whole(folder / fname):
            out.append((entry.get("name") or fname, loader(folder / fname, entry.get("extras"))))
    if data_dir:
        for i in range(6):
            p = Path(data_dir) / f"EOBDATA{i}.SAV"
            found = p if whole(p) else next((q for q in Path(data_dir).glob("*") if q.name.upper() == p.name
                                             and whole(q)), None)
            if found is not None:
                out.append((f"EOB2 folder: {p.name}", loader(found)))
    return out
