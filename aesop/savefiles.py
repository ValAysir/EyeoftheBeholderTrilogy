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
aesop.savefiles - EOB3's SAVEGAME folder (EOB3 step E3-3). Ported from Thirdeye
savegame/lvl_tmp.cpp, savegame_dir.cpp (github.com/psi29a/thirdeye, GPLv3).

    ITEMS.TMP / LVLnn.TMP   the live game; ITEMS_NN.BIN / LVLnn_NN.BIN save slot NN
        AESOP save_range (RTOBJECT.C, SF_BIN): 0x1A, then for every slot of the range
        {u16 slot, u32 class (0xFFFFFFFF: none), u16 size} and size bytes of statics.
        ITEMS = objects 0-999 (party, items), LVLnn = 1000-1999 (the level's objects).
    SAVEGAME.DIR            the slot names, "\\r\\n" after each, "_" padding = unused, 0x1A.

The game writes these as it plays, so it works in our own copy (working_dir), made from
the install's folder the first time; the install is never written.
"""
from __future__ import annotations

import json
import shutil
import struct
from pathlib import Path
from typing import NamedTuple

DEAD = 0xFFFFFFFF
DIR_SLOTS = 12
EMPTY_NAME = "_" * 26


class SaveError(Exception):
    pass


class Record(NamedTuple):
    slot: int
    cls: int | None          # class (resource) number; None: an empty slot
    data: bytes


def read_range(path) -> list[Record]:
    """The records of a save_range file; a damaged file gives the records before the damage."""
    try:
        d = Path(path).read_bytes()
    except OSError:
        return []
    if not d or d[0] != 0x1A:
        return []
    out, p = [], 1
    while p + 8 <= len(d):
        slot, cls, size = struct.unpack_from("<HIH", d, p)
        p += 8
        if cls == DEAD:
            out.append(Record(slot, None, b""))
            continue
        if p + size > len(d):
            break
        out.append(Record(slot, cls & 0xFFFF, d[p:p + size]))
        p += size
    return out


def range_bytes(objects, first: int, last: int) -> bytes:
    """save_range's bytes: every slot first..last, live ones with their class and statics."""
    out = bytearray(b"\x1a")
    for slot in range(first, last + 1):
        if objects.lookup(slot) < 0:
            out += struct.pack("<HIH", slot, DEAD, 0)
            continue
        s = objects.statics(slot)
        out += struct.pack("<HIH", slot, objects.list[slot], len(s))
        out += s
    return bytes(out)


def write_range(path, objects, first: int, last: int) -> None:
    """save_range to a file (written whole, then put in place)."""
    tmp = Path(str(path) + ".new")
    tmp.write_bytes(range_bytes(objects, first, last))
    tmp.replace(path)


class Staged:
    """Several files written as one: each goes to <name>.new first; commit() puts them all in
    place only if every write landed, else none (E3-4: a save never pairs this game's party
    with an older game's levels)."""

    def __init__(self, folder) -> None:
        self.folder = Path(folder)
        self.pending: list[tuple[Path, Path]] = []
        self.ok = True
        self.errors: list[str] = []

    def _stage(self, name: str) -> Path:
        tmp = self.folder / (name + ".new")
        self.pending.append((tmp, self.folder / name))
        return tmp

    def write(self, name: str, data: bytes) -> None:
        try:
            self._stage(name).write_bytes(data)
        except OSError as err:
            self.ok = False
            self.errors.append(f"{name}: {err}")

    def copy(self, src_name: str, dst_name: str) -> None:
        try:
            shutil.copyfile(self.folder / src_name, self._stage(dst_name))
        except OSError as err:
            self.ok = False
            self.errors.append(f"{dst_name}: {err}")

    def discard(self) -> None:
        for tmp, _ in self.pending:
            try:
                if tmp.is_file():
                    tmp.unlink()
            except OSError:
                pass
        self.pending.clear()

    def commit(self) -> bool:
        """Put every staged file in place, or none: each target first moves aside to .bak; if
        any step fails, the ones already replaced are put back (a locked file mid-way, E3-4)."""
        if not self.ok:
            self.discard()
            return False
        done: list[tuple[Path, Path | None]] = []        # (final, its .bak or None if it was new)
        try:
            for tmp, final in self.pending:
                bak = None
                if final.exists():
                    if final.is_file():
                        final.chmod(0o644)
                    bak = final.with_name(final.name + ".bak")
                    if bak.exists():
                        bak.unlink()
                    final.replace(bak)
                done.append((final, bak))
                tmp.replace(final)
        except OSError as err:
            self.errors.append(str(err))
            for final, bak in reversed(done):
                try:
                    if final.is_file() and (bak is None or bak.exists()):
                        final.unlink()
                    if bak is not None and bak.exists():
                        bak.replace(final)
                except OSError:
                    pass
            self.discard()
            return False
        for _final, bak in done:
            try:
                if bak is not None and bak.exists():
                    bak.unlink()
            except OSError:
                pass
        self.pending.clear()
        return True


def read_dir(path) -> list[str | None]:
    """SAVEGAME.DIR: the slot names (None: unused)."""
    try:
        d = Path(path).read_bytes()
    except OSError:
        return [None] * DIR_SLOTS
    if d.endswith(b"\x1a"):
        d = d[:-1]
    names = []
    for line in d.split(b"\n"):
        line = line.replace(b"\r", b"")
        if not line and len(names) >= DIR_SLOTS:
            continue
        name = line.decode("latin-1").rstrip("_ \0")
        names.append(name or None)
    while names and len(names) > DIR_SLOTS and names[-1] is None:
        names.pop()
    return names


def write_dir(path, names) -> None:
    out = bytearray()
    for i in range(DIR_SLOTS):
        n = names[i] if i < len(names) else None
        out += (n.encode("latin-1", "replace") if n else EMPTY_NAME.encode()) + b"\r\n"
    out += b"\x1a"
    Path(path).write_bytes(bytes(out))


def find_dir(folder: Path, name: str) -> Path | None:
    """A sub-folder by name, any letter case."""
    for p in folder.iterdir():
        if p.name.upper() == name.upper() and p.is_dir():
            return p
    return None


COMPLETE = ".complete"         # written last: the copy finished


def working_dir(install_dir, base=None) -> Path:
    """Our copy of the install's SAVEGAME folder (<base or saves>/eob3/SAVEGAME), made once.
    The copies are writable whatever the install's files are; a copy that stopped partway
    (no COMPLETE marker) is made again."""
    if base is None:
        import paths
        base = paths.save_dir()
    target = Path(base) / "eob3" / "SAVEGAME"
    if (target / COMPLETE).is_file():
        return target
    src = find_dir(Path(install_dir), "SAVEGAME")
    if src is None:
        raise SaveError(f"{install_dir}: no SAVEGAME folder")
    target.mkdir(parents=True, exist_ok=True)
    for f in src.iterdir():
        if f.is_file():
            dst = target / f.name.upper()
            if dst.exists():
                dst.chmod(0o644)
            shutil.copyfile(f, dst)
            dst.chmod(0o644)
    (target / COMPLETE).write_text(str(src))
    return target



# --- (E3-8c) the launcher's Continue and Original save ---------------------------------------

LAST_SAVE = "last_save.json"   # in <base>/eob3: the slot EOB3 last saved to in our program
QUICK_START = "Quick Start Party"
# SAVEGAME.DIR's line i names slot i+1 (the Restore list's row i+1 loads ITEMS_{i+1}): slot 0
# is the new game's files and has no line.


def name_of(names: list, slot: int) -> str | None:
    """Slot `slot`'s name in a SAVEGAME.DIR list (None: unnamed or no such slot)."""
    return names[slot - 1] if 1 <= slot <= len(names) else None


def note_saved(base, slot: int, name: str | None) -> None:
    """EOB3 saved to `slot` (our host, from the save built-in): Continue's slot."""
    import json
    folder = Path(base) / "eob3"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / LAST_SAVE).write_text(json.dumps({"slot": int(slot), "name": name or ""}))


def last_saved(base) -> tuple[int, str] | None:
    """(slot, name) of the save EOB3 last made in our program, or None."""
    import json
    try:
        d = json.loads((Path(base) / "eob3" / LAST_SAVE).read_text())
        return int(d["slot"]), str(d.get("name") or "")
    except (OSError, ValueError, KeyError, TypeError):
        return None


def install_saves(install_dir) -> list[tuple[int, str]]:
    """The DOS EOB3's own saves in the install's SAVEGAME (slot, name): every named slot but
    the shipped Quick Start Party (slot 1)."""
    try:
        src = find_dir(Path(install_dir), "SAVEGAME")
    except OSError:
        return []
    if src is None:
        return []
    dir_file = next((f for f in src.iterdir() if f.name.upper() == "SAVEGAME.DIR"), None)
    if dir_file is None:
        return []
    names = read_dir(dir_file)
    return [(i + 1, n) for i, n in enumerate(names)
            if n and not (i == 0 and n.strip() == QUICK_START)]


def _slot_files(folder: Path, slot: int) -> list[Path]:
    return [f for f in Path(folder).iterdir() if f.is_file()
            and f.name.upper().endswith(f"_{slot:02d}.BIN")]


def copy_slot(src_folder, dst_folder, slot: int, name: str | None) -> None:
    """A slot's files (ITEMS_nn, LVLxx_nn) and its name from one SAVEGAME folder to another."""
    dst = Path(dst_folder)
    for f in _slot_files(dst, slot):
        f.unlink()
    for f in _slot_files(src_folder, slot):
        target = dst / f.name.upper()
        shutil.copyfile(f, target)
        target.chmod(0o644)
    names = read_dir(dst / "SAVEGAME.DIR")
    while len(names) < slot:
        names.append(None)
    names[slot - 1] = name
    write_dir(dst / "SAVEGAME.DIR", names)
    drop_gambits(dst, slot)                            # (E3-8d) another save there: not its gambits
    drop_automap(dst, slot)                            # (step 109) nor its automap
    drop_returning(dst, slot)                          # nor its thrown items
    drop_journal(dst, slot)                            # nor its journal


def has_slot(save_dir, slot: int) -> bool:
    """A whole save in the slot: its party, and the level the party stands on."""
    recs = read_range(Path(save_dir) / f"ITEMS_{slot:02d}.BIN")
    if len(recs) != 1000 or recs[0].cls is None or len(recs[0].data) < KERNEL_PLACE + 4:
        return False
    level = recs[0].data[KERNEL_PLACE + 3]
    return len(read_range(Path(save_dir) / f"LVL{level:02d}_{slot:02d}.BIN")) == 1000


def slot_to_live(save_dir, slot: int) -> bool:
    """(quick load) A slot's files as the live game's (ITEMS.TMP, LVLnn.TMP), all or none."""
    if not has_slot(save_dir, slot):
        return False
    d = Path(save_dir)
    txn = Staged(d)
    txn.copy(f"ITEMS_{slot:02d}.BIN", "ITEMS.TMP")
    for n in range(1, 15):
        if (d / f"LVL{n:02d}_{slot:02d}.BIN").is_file():
            txn.copy(f"LVL{n:02d}_{slot:02d}.BIN", f"LVL{n:02d}.TMP")
    return txn.commit()


def fresh_quick_start(install_dir, save_dir) -> None:
    """(Straight in) The install's Quick Start Party (slot 1 as shipped) into our slot 1."""
    src = find_dir(Path(install_dir), "SAVEGAME")
    if src is not None:
        copy_slot(src, save_dir, 1, QUICK_START)


def refresh_from_install(install_dir, save_dir) -> list[int]:
    """(Original save) The DOS EOB3's own saves into our folder, each in its own slot - unless
    we hold a different save there (then left, and said). Returns the slots copied."""
    src = find_dir(Path(install_dir), "SAVEGAME")
    if src is None:
        return []
    ours = read_dir(Path(save_dir) / "SAVEGAME.DIR")
    done = []
    for slot, name in install_saves(install_dir):
        have = name_of(ours, slot)
        if have and have != name:
            print(f"[eob3] the DOS save {name!r} (slot {slot}) not copied: our slot {slot} holds {have!r}")
            continue
        copy_slot(src, save_dir, slot, name)
        done.append(slot)
    return done


KERNEL_PLACE = 243             # the kernel's statics: x, y, facing, level (bytes)


def patch_place(path, level: int, x: int, y: int, facing: int) -> bool:
    """(Start level) The party's place in an ITEMS file's kernel record (slot 0)."""
    p = Path(path)
    try:
        d = bytearray(p.read_bytes())
    except OSError:
        return False
    if not d or d[0] != 0x1A or len(d) < 9:
        return False
    slot, cls, size = struct.unpack_from("<HIH", d, 1)
    if slot != 0 or cls == DEAD or size < KERNEL_PLACE + 4:
        return False
    d[9 + KERNEL_PLACE:9 + KERNEL_PLACE + 4] = bytes((x, y, facing, level))
    p.write_bytes(bytes(d))
    return True


NEW_GAME = "ITEMS_00.BIN"
NEW_GAME_BACKUP = "ITEMS_00.BIN.start-level"


def patch_new_game(save_dir, level: int, x: int, y: int) -> bool:
    """(Start level) The new game's file patched to start at (level, x, y), its original kept
    beside it first (once) so a run that never gets to put it back is repaired next start."""
    d = Path(save_dir)
    f, keep = d / NEW_GAME, d / NEW_GAME_BACKUP
    if not f.is_file():
        return False
    if not keep.is_file():
        keep.write_bytes(f.read_bytes())
    return patch_place(f, level, x, y, 0)


def repair_new_game(save_dir) -> None:
    """The new game's file as it was before any Start level patch (none: nothing to do)."""
    d = Path(save_dir)
    keep = d / NEW_GAME_BACKUP
    if keep.is_file():
        (d / NEW_GAME).write_bytes(keep.read_bytes())
        keep.unlink()


# ---- (E3-8d) the gambits, beside each slot ----

def gambits_path(save_dir, slot: int) -> Path:
    return Path(save_dir) / f"GAMBITS_{slot:02d}.json"


def save_gambits(save_dir, slot: int, data: dict) -> None:
    """{PC object: {"on", "list"}} beside slot `slot`'s files."""
    out = {str(int(k)): {"on": bool(v.get("on", True)), "list": [list(g) for g in v.get("list") or []]}
           for k, v in data.items()}
    try:
        gambits_path(save_dir, slot).write_text(json.dumps(out))
    except OSError as exc:
        print(f"[eob3] the gambits not saved: {exc}")


def load_gambits(save_dir, slot: int) -> dict:
    """The slot's gambits ({PC object: {"on", "list"}}); {} for none (an old save, a new game)."""
    try:
        raw = json.loads(gambits_path(save_dir, slot).read_text())
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    out = {}
    for k, v in raw.items():
        if str(k).isdigit() and isinstance(v, dict):
            out[int(k)] = {"on": bool(v.get("on", True)),
                           "list": [[str(a), str(b)] for a, b in (v.get("list") or []) if True][:12]}
    return out


def drop_gambits(save_dir, slot: int) -> None:
    try:
        gambits_path(save_dir, slot).unlink()
    except OSError:
        pass


# ---- (step 109) the automap's walked squares, beside each slot ----

def automap_path(save_dir, slot: int) -> Path:
    return Path(save_dir) / f"AUTOMAP_{slot:02d}.json"


def save_automap(save_dir, slot: int, text: str) -> None:
    try:
        automap_path(save_dir, slot).write_text(text)
    except OSError as exc:
        print(f"[eob3] the automap not saved: {exc}")


def load_automap(save_dir, slot: int) -> str:
    """The slot's walked squares (automap3.Walked's JSON); "{}" for none."""
    try:
        return automap_path(save_dir, slot).read_text()
    except OSError:
        return "{}"


def drop_automap(save_dir, slot: int) -> None:
    try:
        automap_path(save_dir, slot).unlink()
    except OSError:
        pass


# ---- (aesop.thrown3) the thrown items waiting to come back, beside each slot ----

def returning_path(save_dir, slot: int) -> Path:
    return Path(save_dir) / f"THROWN_{slot:02d}.json"


def save_returning(save_dir, slot: int, data: dict) -> None:
    try:
        returning_path(save_dir, slot).write_text(json.dumps(data))
    except OSError as exc:
        print(f"[eob3] the thrown items' marks not saved: {exc}")


def load_returning(save_dir, slot: int) -> dict:
    try:
        got = json.loads(returning_path(save_dir, slot).read_text())
    except (OSError, ValueError):
        return {}
    return got if isinstance(got, dict) else {}


def drop_returning(save_dir, slot: int) -> None:
    try:
        returning_path(save_dir, slot).unlink()
    except OSError:
        pass


# ---- (aesop.journal3) the journal, beside each slot ----

def journal_path(save_dir, slot: int) -> Path:
    return Path(save_dir) / f"JOURNAL_{slot:02d}.json"


def save_journal(save_dir, slot: int, data: dict) -> None:
    try:
        journal_path(save_dir, slot).write_text(json.dumps(data))
    except OSError as exc:
        print(f"[eob3] the journal not saved: {exc}")


def load_journal(save_dir, slot: int) -> dict:
    """The slot's journal; {} for none (then it's read from the save itself)."""
    try:
        got = json.loads(journal_path(save_dir, slot).read_text())
    except (OSError, ValueError):
        return {}
    return got if isinstance(got, dict) else {}


def drop_journal(save_dir, slot: int) -> None:
    try:
        journal_path(save_dir, slot).unlink()
    except OSError:
        pass
