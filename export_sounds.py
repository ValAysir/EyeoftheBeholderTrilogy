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
export_sounds.py - (our addition) the sound effects of the three games as WAV files, with what each is for.

  python export_sounds.py --eob1 <EYE> --eob2 <DARKMOON> --eob3 <EOB3> --out <folder>

(any of the three may be left out). In the folder:

  sounds.html            every sound with a player beside it and where it's used; EOB3's with the Amiga's nearest
  sounds.csv             the same as a table
  eob1/amiga, eob1/adlib the Amiga's recordings and the PC's AdLib sounds (EOB2's too: each level's own file)
  eob3/                  EYE.RES's clips: EOB3 has recordings only, 8 bits at 8 kHz, no AdLib and no Amiga version

Where they're used comes from the games' own tables (monsters, spells, level scripts) and, for what the program itself
asks for, from FIXED below. Music isn't exported. The files are the original games' sounds: for use at home.
"""
from __future__ import annotations

import argparse
import array
import csv
import hashlib
import html
import random
import re
import types
import wave
from collections import defaultdict
from pathlib import Path

RATE = 44100
LONGEST = 12.0                       # seconds: what goes on longer is a song

# what the program asks for by number, EOB1 and EOB2 (the same numbers mean the same)
FIXED = {
    2: "A talk with somebody ends (EOB1)", 3: "A door opening, each step", 4: "A door closing, each step",
    5: "A door falls shut", 6: "A door's button pressed", 9: "Eating", 10: "Drinking a potion",
    11: "Something thrown", 18: "A thrown thing lands", 21: "A character is hurt", 22: "A character dies",
    23: "A level gained", 26: "A bow or sling shot", 29: "Walking into a wall", 31: "Lightning cast by a monster",
    32: "A weapon swung", 35: "Something magic bursts (fireball and the like)", 76: "A button in character creation",
    79: "A warning (\"you can't do that\")", 83: "A mind flayer's blast (EOB1)", 85: "A monster's magic missile",
    95: "Turn undead", 98: "Cone of cold; a wand's push", 100: "Haste; the potion of speed",
    103: "A mind flayer's blast (EOB2)", 104: "Sparkles round a character (Amiga only)", 108: "Cause serious wounds, by Xanathar",
}
# ... and what the levels' own scripts use a number for (the Amiga's names say what each is)
EVENTS = {1: "A switch or lever", 7: "A switch or lever", 8: "Something changes by magic", 12: "A pressure plate stepped on",
          13: "A wall or passage moves", 14: "A lock opens", 15: "A teleporter", 16: "A low moan", 17: "A pit opens, or the party falls",
          25: "A trap shoots", 27: "A lock opens", 28: "A level's special quest done", 29: "A thing that won't move",
          34: "A panel opens", 77: "A wall moves", 79: "A short sound with a message", 80: "Magic", 81: "A locked door tried",
          82: "A lock picked or tried", 90: "A wall moves"}
INTRO2 = {3: "thunder", 4: "thunder", 5: "thunder", 6: "thunder", 9: "a drip", 11: "the crackle after thunder"}

# ---- EOB3: clip name -> (where it's used, the Amiga's nearest: a sample's name, or why there's none) ----
NONE = "-"
EOB3 = {
    # the program's own
    "LAPC-HIT": ("A monster's blow lands on a character", "playhit"),
    "SWING1": ("A weapon swung, hit or miss", "playswing"),
    "THUMP2": ("A weapon's blow lands on a monster", "playhit"),
    "WEASEL": ("Loaded all the time, asked for by nothing found", NONE),
    "TRNSPTR1": ("Teleporters (all tile sets)", "teleport"),
    "STRAVHIT": ("Loaded all the time, asked for by nothing found", NONE),
    "MISS7": ("Anything thrown; the sword wraith, Flar and the lich attacking", "throw"),
    "MISS9": ("Loaded all the time, asked for by nothing found", "throw"),
    "13SLING": ("Loaded all the time, asked for by nothing found", "dart"),
    "PRESSURE": ("A pressure plate stepped on (tomb, temple)", "plate"),
    "BOWTWANG": ("A bow shot", "dart"),
    "TWIGSNAP": ("Walking into something (\"You can't go that way.\")", "bump"),
    "CLINK1": ("The temple's first level: a thing appears after a puzzle", "itemland"),
    # the levels' things
    "DRAWER1": ("The burial drawers opened; statues shifting on the temple's first level", "passage"),
    "STDOOR1": ("Stone doors: the tomb's and the temple's", "door"),
    "BIGSWICH": ("Levers in the tomb and the temple", "panel"),
    "STBUTTON": ("Stone buttons, hidden buttons, tassels", "button"),
    "D-LOCK2": ("A lock opens (tomb, temple)", "unlock"),
    "SCREAM2": ("The tomb's first level: a distant scream, now and then", "scream"),
    "CHOPME": ("An axe at a tree (burial glen, forest)", "bump"),
    "BIRD2": ("Burial glen, forest: a bird, now and then", NONE), "BIRD4": ("Burial glen, forest: a bird, now and then", NONE),
    "WIND2B": ("Burial glen, forest: the wind, now and then", NONE),
    "WDDOOR1": ("The ruins' wooden doors opening", "door"), "WDDOOR2": ("The ruins' wooden doors shutting", "slam"),
    "SQUEEK1": ("Mages' guild: climbing up or down through a grate", "pit"),
    "METALDWN": ("Mages' guild: doors", "door"),
    "WDLEVER": ("Mages' guild: levers", "panel"), "WATER4": ("Mages' guild, levels 1 to 3: coming down through a floor grate", NONE),
    "WATER1": ("Mages' guild, level 4: the valves' water", NONE),
    "D-OPEN1": ("The temple's first level: a way opens (things put in niches, a click)", "passage"),
    "CARPET1": ("The last fight: the Bhaalspawn moving", "walk3m"), "CRACKLE2": ("The last level: the shadow of death clicked", "electric"),
    # monsters
    "BONES1": ("Sword wraith moving", "blade"), "DUNEF": ("Undead beast moving and attacking", "beast"),
    "WHITE1": ("Wight moving and attacking", "undead"), "WOOSH1": ("Shadow moving", "undead"),
    "GSHADOW1": ("Shadow attacking", "undead"), "ARMOR7M": ("Armour walking: death knight, steel shadow, Flar", "walk3m"),
    "GRAVSTP2": ("Grave mist moving", "walk1m"), "GRAVEMIS": ("Grave mist attacking", "undead"),
    "MINOTAR2": ("Minotaur moving", "growl"), "MINOTAR1": ("Minotaur attacking", "beast"),
    "FEYR2": ("Feyr moving", "flapm"), "FEYR1": ("Feyr attacking", "claw"),
    "HAG1": ("Hag moving; a trap on the temple's first level", NONE), "HAG2": ("Hag attacking", "claw"),
    "CHIMERA1": ("Chimera moving", "flapm"), "CHIMERA2": ("Chimera attacking", "growl"),
    "WOOSH2": ("Watch ghost moving; death knight attacking", "playswing"), "WGSWING": ("Watch ghost attacking", "blade"),
    "SLUG1A": ("Ogre slug moving", "leechm"), "SLUG2A": ("Ogre slug attacking", "slosh"),
    "STEEL1": ("Steel shadow attacking", "blade"), "CLICKING": ("Scaladar moving and attacking", "mantism"),
    "EARTH1": ("Earth elemental moving", "walk3m"), "EARTH2": ("Earth elemental attacking", "punch"),
    "TENTACLE": ("Loaded with the guild's third level; no monster there found to ask for it", "flayer"),
    "LAUGH1": ("The lich moving: a laugh", NONE), "WATER2A": ("Water elemental moving", "slosh"),
    "WATEREL1": ("Water elemental attacking", "slosh"), "SLITHER1": ("Slithermorph attacking; spirit naga moving", "leechm"),
    "TROLL2": ("Troll attacking", "growl"), "DIRTSTEP": ("Troll moving", "walk1m"),
    "WYVREN1": ("Wyvern moving", "flapm"), "WYVREN2": ("Wyvern attacking", "growl"),
    "PUDDING2": ("Grey pudding moving", "leechm"), "PUDDING1": ("Grey pudding attacking", "slosh"),
    "BONENAG1": ("Bone naga moving", "spiderm"), "BONENAG2": ("Nagas attacking (bone, spirit)", "claw"),
    "MOUND1": ("Shambling mound moving", "slosh"), "MOUND4": ("Shambling mound attacking", "claw"),
    "SPIRIT1": ("Groaning spirit moving: a wail", NONE), "SPIRIT2": ("Groaning spirit attacking: a wail", "scream"),
    "HOUND1": ("Shadow hound moving", "growl"), "HOUND2": ("Shadow hound attacking", "hound"),
    "SPELL35": ("Slithermorph moving; water weird attacking", "magick"),
    # spells (their names are added from SPELL3)
    "FIREMIX1": ("", "fireball"), "WHAMMY1": ("", "explode"), "SWARM2": ("A spell on the party runs out", "magicb"), "INVISIBL": ("", "transmute"),
    "SPELL1": ("", "magicb"), "SPELL10": ("", "magica"), "SPELL100": ("", "magica"), "SPELL101": ("", "magica"),
    "SPELL11": ("", "undead"), "SPELL12": ("", "magicb"), "SPELL15": ("", "magicb"), "SPELL2": ("", "magica"),
    "SPELL22": ("", "magicb"), "SPELL24": ("", "magica"), "SPELL25": ("", "magica"), "SPELL26": ("", "magica"),
    "SPELL28": ("", "burnhands"), "LGOLOM": ("", "electric"), "SPELL38": ("", "acid"), "SPELL44": ("", "magica"),
    "SPELL46": ("", "magica"), "SPELL52": ("", "bonus"), "SPELL66": ("", "magicb"), "SPELL54": ("", "magicb"),
    "SPELL64": ("", "magicb"), "SPELL81": ("", "magica"), "SPELL87": ("", "missile"), "SPELL95": ("", "magicb"),
    "SPELL98": ("", "magicb"),
}
MAGE3 = {0: "Armor|Burning Hands|Detect Magic|Magic Missile|Shield|Shocking Grasp",
         10: "Blur|Detect Invisibility|Improved Identify|Invisibility|Protection from Paralysis|Melf's Acid Arrow",
         20: "Dispel Magic|Fireball|Haste|Hold Person|Hold Undead|Invisibility 10' Radius|Lightning Bolt|Slow|Vampiric Touch|"
             "Water Breathing", 30: "Fear|Ice Storm|Improved Invisibility|Remove Curse", 40: "Cone of Cold|Hold Monster|Wall of Force",
         50: "Death Spell|Disintegrate|Flesh to Stone|Stone to Flesh|True Seeing",
         60: "Acid Storm|Finger of Death|Mordenkainen's Sword|Power Word, Stun", 70: "Abi-Dalzim's Horrid Wilting|Bigby's Clenched Fist",
         80: "Energy Drain|Meteor Swarm|Power Word, Kill|Time Stop"}
CLERIC3 = {0: "Bless|Cause Light Wounds|Cure Light Wounds|Detect Magic|Protection from Evil|Turn Undead|Lay On Hands",
           10: "Aid|Flame Blade|Hold Person|Resist Fire|Resist Cold|Spiritual Hammer|Slow Poison",
           20: "Create Food & Water|Dispel Magic|Magical Vestment|Negative Plane Protection|Prayer|Protection from Fire|Remove Paralysis",
           30: "Blessed Warmth|Cause Serious Wounds|Cure Serious Wounds|Free Action|Neutralize Poison|Poison|Protection from Evil 10'",
           40: "Cause Critical Wounds|Cure Critical Wounds|Flame Strike|Raise Dead|Slay Living|True Seeing",
           50: "Harm|Heal|Heroes' Feast|Sol's Searing Orb", 60: "Fire Storm|Resurrection",
           72: "potion of speed|potion of giant strength|potion of invisibility"}


def write_wav(path: Path, pcm: bytes, rate: int = RATE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)


def safe(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", s).strip("_").lower()


def spans(levels) -> str:
    """{1, 2, 3, 7} -> "1-3, 7"."""
    out, row = [], sorted(levels)
    for n in row:
        if out and n == out[-1][1] + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ", ".join(f"{a}-{b}" if b > a else str(a) for a, b in out)


def tidy(texts: list) -> str:
    """The uses in a row, the spells in one list."""
    spells = [n for t in texts if t.startswith("Spells: ") for n in t[8:].split(", ")]
    rest = list(dict.fromkeys(t for t in texts if not t.startswith("Spells: ")))
    return "; ".join(rest + (["Spells: " + ", ".join(dict.fromkeys(spells))] if spells else []))


# ---- EOB1 and EOB2 ----
def uses_of(game: str, folder: str) -> tuple:
    """(what each number is for: {number: [text]}; the same on the Amiga; its monsters, {(level, part, number): [(who, what, level)]};
    the PC's monsters, {(number, who, what): levels})."""
    import assets
    import audio
    import gambits
    import script
    from games import T
    from monsters import parse_level_monsters
    pc = defaultdict(list)
    for n, text in FIXED.items():
        if f"(EOB{3 - int(game[-1])})" not in text:
            pc[n].append(text.replace(f" (EOB{game[-1]})", ""))
    spells = defaultdict(list)
    for key, name in gambits._spell_names(T).items():
        i = int(key.split(":")[1])
        if i < len(T.SPELL_SOUNDS) and T.SPELL_SOUNDS[i] > 0:
            spells[T.SPELL_SOUNDS[i]].append(name)
    for n, names in spells.items():
        pc[n].append("Spells: " + ", ".join(dict.fromkeys(names)))
    for n in T.AMBIENT_SOUNDS:
        pc[n].append("In the background, now and then" + (f" (levels {spans(T.AMBIENT_LEVELS)})" if T.AMBIENT_LEVELS else ""))
    amiga = defaultdict(list, {k: list(v) for k, v in pc.items()})
    for n in T.HORN_SOUNDS:
        pc[n].append("One of the four horns blown")
    on_level, scripts, mons = defaultdict(list), defaultdict(set), defaultdict(set)
    for level in range(1, 17 if game == "eob2" else 13):
        for sub, info in enumerate(assets.load_level_infos(folder, level)):
            data = bytes(info.script)
            for _f, off in info.triggers.values():
                for pos, cmd, _d, _j in script.walk(data, off, len(data))[0]:
                    if cmd == -10:
                        scripts[data[pos + 1]].add(level)
            sets = info.monster_sets
            for m in {(m.type, m.shape): m for m in parse_level_monsters(info, random.Random(1)).monsters if m.block}.values():
                if m.shape >= len(sets) or sets[m.shape] is None:
                    continue
                name = T.MONSTER_NAMES.get(sets[m.shape][1].upper(), sets[m.shape][1].title())
                attack, move = m.kind.sound_attack, m.kind.sound_move
                place = types.SimpleNamespace(level_number=level, level=types.SimpleNamespace(sub=sub))
                real = audio.is_amiga
                audio.is_amiga = lambda: True
                try:
                    amiga_numbers = audio.monster_sound(place, m, True), audio.monster_sound(place, m, False)
                finally:
                    audio.is_amiga = real
                for n, a, what in ((attack, amiga_numbers[0], "attacking"), (move, amiga_numbers[1], "moving")):
                    if n > 0:
                        mons[n, name, what].add(level)
                    if a > 0:
                        on_level[level, sub, a].append((name, what, level))
    for n, levels in scripts.items():
        text = f"{EVENTS.get(n, 'Something in the level happens')} (level{'s' if len(levels) > 1 else ''} {spans(levels)})"
        pc[n].append(text)
        amiga[n].append(text)
    return pc, amiga, on_level, mons


def amiga_sounds(game: str, folder: str, out: Path) -> list:
    """Every effect the Amiga version has a recording for, as the game plays it (its pitch and length), once each."""
    import amiga
    from assets import read_amiga_file
    reader = lambda name: read_amiga_file(folder, name)
    if not amiga.AmigaSound.available(reader):
        print(f"{game}: no Amiga files in {folder}")
        return []
    _pc, uses, on_level, _mons = uses_of(game, folder)
    snd = amiga.AmigaSound(reader)
    snd.select_set("ingame")
    found: dict = {}
    for level in range(1, 17 if game == "eob2" else 13):
        for sub in (0, 1) if game == "eob2" and level in TWO_PARTS else (0,):
            snd.load_level(level, sub)
            for n, name in enumerate(snd.slots()):
                if not name or name == "x" or snd.fades(n) or game == "eob2" and 51 < n < 68:
                    continue
                pcm = snd.effect(n)
                if not pcm or len(pcm) < 200 or len(pcm) > LONGEST * RATE:
                    continue
                raw = array.array("h", pcm).tobytes()
                e = found.setdefault(hashlib.sha1(raw).hexdigest(), {"pcm": raw, "names": [], "numbers": set(), "uses": {}, "mons": defaultdict(set)})
                if name not in e["names"]:
                    e["names"].append(name)
                e["numbers"].add(n)
                for who, what, lv in on_level.get((level, sub, n), ()):
                    e["mons"][who, what].add(lv)
                for text in uses.get(n, ()):
                    e["uses"][text] = 1
    rows, taken = [], set()
    for e in found.values():
        name = safe(next((n for n in e["names"] if not re.match(r"L\d+M", n)), "") or
                    (f"{sorted(e['mons'])[0][0]}_{sorted(e['mons'])[0][1]}" if e["mons"] else e["names"][0]))
        if len(e["mons"]) > 2 and all(what == "moving" for _who, what in e["mons"]) and game == "eob1":
            name = "footsteps"
        base, k = name, 2
        while name in taken:
            name, k = f"{base}_{k}", k + 1
        taken.add(name)
        path = Path(game) / "amiga" / f"{name}.wav"
        write_wav(out / path, e["pcm"])
        uses_text = [f"{who} {what} (level{'s' if len(l) > 1 else ''} {spans(l)})" for (who, what), l in sorted(e["mons"].items())] + list(e["uses"])
        rows.append({"game": game, "version": "Amiga", "file": path.as_posix(), "name": ", ".join(e["names"]),
                     "numbers": spans(e["numbers"]), "seconds": len(e["pcm"]) / 2 / RATE, "use": tidy(uses_text) or "Not asked for by anything found",
                     "nearest": ""})
    if game == "eob2" and (pcm := teleport(amiga, reader)):
        write_wav(out / "eob2/amiga/teleport_intro.wav", pcm)
        rows.append({"game": game, "version": "Amiga", "file": "eob2/amiga/teleport_intro.wav", "name": "TELEPORT.SAM", "numbers": "14",
                     "seconds": len(pcm) / 2 / RATE, "use": "The introduction: the teleport to Darkmoon", "nearest": ""})
    return sorted(rows, key=lambda r: r["file"])


TWO_PARTS = (1, 2, 3, 7, 11, 16)                # EOB2's levels with a second part


def teleport(amiga, reader):
    snd = amiga.AmigaSound(reader)
    snd.select_set("intro")
    pcm = snd.effect(14)
    return array.array("h", pcm).tobytes() if pcm else None


def _adlib_job(args):
    import audio
    data, n, version = args
    pcm, _ticks = audio.render_track(data, n, RATE, LONGEST + 1, version)
    return array.array("h", pcm).tobytes()


def adlib_sounds(game: str, folder: str, out: Path) -> list:
    """The PC's AdLib sounds. EOB2 has a file for each group of levels: the same number may sound otherwise in another."""
    import audio
    from concurrent.futures import ProcessPoolExecutor
    from assets import load_level_infos, read_game_file
    uses, _amiga, _levels, mons = uses_of(game, folder)
    version = audio._adlib_version()
    if game == "eob1":
        files = {"ADLIB.DAT": ""}
    else:
        by = defaultdict(set)
        for level in range(1, 17):
            for info in load_level_infos(folder, level):
                by[info.sound_file.upper() + ".ADL"].add(level)
        files = {f: f"level{'s' if len(l) > 1 else ''} {spans(l)}" for f, l in by.items()}
        files["INTRO.ADL"] = "the introduction, the menu"
        files["FINALE1.ADL"] = "the ending"
    jobs = []
    for f in files:
        data = read_game_file(folder, f)
        if data is not None:
            jobs += [(f, n, (bytes(data), n, version)) for n in range(1, 120) if data[n] != 0xFF]
    with ProcessPoolExecutor() as pool:
        rendered = list(pool.map(_adlib_job, [j[2] for j in jobs], chunksize=4))
    songs = {20} if game == "eob1" else set(range(52, 68)) | {13}
    same = defaultdict(list)
    for (f, n, _j), raw in zip(jobs, rendered):
        film = f in ("INTRO.ADL", "FINALE1.ADL")
        if n in songs and not film or len(raw) < 400 or len(raw) > LONGEST * RATE * 2:
            continue
        same[film, n, hashlib.sha1(raw).hexdigest()].append((f, raw))
    count, rows = defaultdict(int), []
    for film, n, _h in same:
        count[film, n] += 1
    for (film, n, _h), got in sorted(same.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        names = [f for f, _r in got]
        name = f"{n:03d}" + ("_" + safe(names[0].split(".")[0]) if film or count[film, n] > 1 else "")
        path = Path(game) / "adlib" / f"{name}.wav"
        write_wav(out / path, got[0][1])
        text = list(uses.get(n, ())) if not film else []
        if film:
            text = [f"{'The introduction' if names[0] == 'INTRO.ADL' else 'The ending'}" + (f": {INTRO2[n]}" if names[0] == "INTRO.ADL" and n in INTRO2 else "")]
        else:
            here = set(range(1, 13)) if game == "eob1" else set().union(*(by[f] for f in names))
            text = [f"{who} {what} (level{'s' if len(l & here) > 1 else ''} {spans(l & here)})" for (k, who, what), l in sorted(mons.items())
                    if k == n and l & here] + text
        if not film and count[film, n] > 1:
            text.append("this one: " + ", ".join(files[f] for f in names))
        rows.append({"game": game, "version": "PC (AdLib)", "file": path.as_posix(), "name": ", ".join(names) if game == "eob2" else "", "numbers": str(n),
                     "seconds": len(got[0][1]) / 2 / RATE, "use": tidy(text) or "Not asked for by anything found", "nearest": ""})
    return rows


# ---- EOB3 ----
def spell_sounds(res) -> dict:
    """{bank index: [spell names]}, from the "spell" program: which sound each spell's branch asks for."""
    from aesop.code import CodeResource
    from aesop.dasm import disassemble
    cr = CodeResource(res, "spell")
    ends = sorted(cr.handlers.values())
    lines = list(disassemble(cr))
    out = defaultdict(list)
    for message, names in (("cast mage spell", MAGE3), ("cast cleric spell", CLERIC3)):
        number = next(m for m in cr.handlers if res.message_names.get(m) == message)
        start = cr.handlers[number]
        end = min([e for e in ends if e > start] + [1 << 30])
        part = [l for l in lines if start <= l.offset < end]
        cases = {l.operands[-1]: l.operands[0] for l in part if l.mnemonic == "CASE_ENTRY"}
        for k, l in enumerate(part):
            if l.mnemonic == "RCRS" and cr.runtime.get(l.operands[0]) == "sound_effect":
                index = next((x.operands[0] for x in part[k:k + 5] if x.mnemonic == "SHTC"), None)
                at = [o for o in cases if o <= l.offset]
                if index is None or not at:
                    continue
                spell = cases[max(at)]
                first = max(f for f in names if f <= spell)
                row = names[first].split("|")
                if spell - first < len(row):
                    out[index].append(row[spell - first])
    return out


def banks(res) -> dict:
    """{program: the clips' resource numbers it loads}: kernel's are there always, a level's from index 50."""
    from aesop.code import CodeResource
    from aesop.dasm import disassemble
    out = {}
    for c in res.code_objects():
        cr = CodeResource(res, c)
        lines = list(disassemble(cr))
        for k, l in enumerate(lines):
            if l.mnemonic == "RCRS" and cr.runtime.get(l.operands[0]) == "load_sound_block":
                p = next(x for x in lines[k:k + 12] if x.mnemonic == "LETA").operands[-1]
                data, row = res.entry(res.find(cr.name)).data, []
                while (v := int.from_bytes(data[p:p + 4], "little")) and len(row) < 64:
                    row.append(v)
                    p += 4
                out[cr.name] = row
    return out


LEVELS3 = {"mauslvl1": "Warriors' Tomb 1", "mauslvl2": "Warriors' Tomb 2", "graveyrd": "Burial Glen", "frstrail": "Forest Trail",
           "ghqrtr": "Guildhall Quarter", "magelvl1": "Mages' Guild 1", "magelvl2": "Mages' Guild 2", "magelvl3": "Mages' Guild 3",
           "magelvl4": "Mages' Guild 4", "tmplqrtr": "Temple Quarter Ruins", "templvl1": "Temple of Lathander 1",
           "templvl2": "Temple of Lathander 2", "templvl3": "Temple of Lathander 3", "templvl4": "Temple of Lathander 4"}


def eob3_sounds(folder: str, out: Path) -> list:
    from aesop.res import ResFile
    from aesop.sound import CLIP_RATE, to_pcm16
    res = ResFile(Path(folder) / "EYE.RES")
    loaded = banks(res)
    spells = spell_sounds(res)
    common = loaded.pop("kernel")
    where = defaultdict(list)
    for program, row in loaded.items():
        for v in row:
            if LEVELS3.get(program, program) not in where[v]:
                where[v].append(LEVELS3.get(program, program))
    everything = [v for v in range(min(common + list(where)), max(common + list(where)) + 1) if res.name(v)]
    rows = []
    for v in everything:
        name = res.name(v)
        raw = res.entry(v).data
        use, nearest = EOB3.get(name, ("", ""))
        text = [use] if use else []
        if v in common and spells.get(common.index(v)):
            text.append("Spells: " + ", ".join(dict.fromkeys(spells[common.index(v)])))
        if v not in common and v not in where:
            text, nearest = ["In EYE.RES, but never loaded by the game"], ""
        path = Path("eob3") / f"{safe(name)}.wav"
        write_wav(out / path, to_pcm16(raw, CLIP_RATE, CLIP_RATE), CLIP_RATE)
        rows.append({"game": "eob3", "version": "PC (recorded)", "file": path.as_posix(), "name": name,
                     "numbers": ", ".join(([str(common.index(v))] if v in common else []) + sorted({str(50 + r.index(v)) for r in loaded.values() if v in r})),
                     "seconds": len(raw) / CLIP_RATE, "use": "; ".join(text) + (f" [loaded: {', '.join(where[v])}]" if v in where and v not in common else ""),
                     "nearest": nearest})
    return rows


# ---- the page ----
PAGE = """<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Eye of the Beholder: the sound effects</title>
<style>body{font:15px/1.45 system-ui,sans-serif;margin:0;background:#14161c;color:#e4e2da}main{max-width:1250px;margin:auto;padding:24px}
h1{font-size:24px;margin:0 0 4px}h2{font-size:19px;margin:36px 0 8px;color:#e7c46a}p{max-width:80ch;color:#b9b6ab}
table{border-collapse:collapse;width:100%}th{text-align:left;color:#b9b6ab;font-weight:600;position:sticky;top:45px;background:#14161c}
td,th{padding:6px 10px 6px 0;border-bottom:1px solid #2b2e38;vertical-align:top}button{background:#2c3040;color:#e4e2da;border:1px solid #474c60;
border-radius:6px;padding:4px 10px;cursor:pointer;font:inherit;white-space:nowrap}button:hover,button:focus-visible{background:#3d4460}
button.on{background:#7a5c17}nav{position:sticky;top:0;background:#14161c;padding:8px 0;z-index:2}nav a{color:#e7c46a;margin-right:16px}
input{font:inherit;background:#1e212b;color:inherit;border:1px solid #474c60;border-radius:6px;padding:4px 8px;width:220px}
.n{color:#8f8c82;white-space:nowrap}.new{color:#e58c6a}</style><main><h1>The sound effects of the three games</h1>
<nav>@LINKS@<input id="q" placeholder="Find: door, kobold, fireball" aria-label="Find a sound"></nav>@TABLES@</main><script>
let a=null,b=null;document.addEventListener('click',e=>{const t=e.target.closest('button[data-f]');if(!t)return;if(a){a.pause();b.classList.remove('on')}
if(b===t&&a&&!a.ended){a=b=null;return}a=new Audio(t.dataset.f);b=t;t.classList.add('on');a.onended=()=>t.classList.remove('on');a.play()});
document.getElementById('q').oninput=e=>{const q=e.target.value.toLowerCase();document.querySelectorAll('tbody tr').forEach(r=>r.hidden=!r.textContent.toLowerCase().includes(q))};
</script></html>"""
INTRO_TEXT = {"eob3": "EOB3 has only these recordings: 8 bits, 8,000 samples a second. The last column is the Amiga sound of EOB1 or EOB2 that's for "
              "the same kind of thing - matched by what it's used for, not by ear. \"Needs a new one\": the Amiga games have nothing of the kind."}


def page(rows: list) -> str:
    e = html.escape
    play = lambda f, label: f'<button data-f="{e(f)}">&#9654; {e(label)}</button>'
    amiga = {}
    for game in ("eob1", "eob2"):                    # (EOB2's first: it's the later one)
        for r in rows:
            if r["game"] == game and r["version"] == "Amiga":
                for n in (Path(r["file"]).stem, *(safe(x) for x in r["name"].split(", "))):
                    amiga[n] = r["file"]
    for r in rows:
        if r["nearest"] not in ("", NONE) and r["nearest"] not in amiga and amiga:
            print("no such Amiga sound:", r["name"], r["nearest"])
    links, parts = "", ""
    for game, version in dict.fromkeys((r["game"], r["version"]) for r in sorted(rows, key=lambda r: {"eob3": 0, "eob1": 1, "eob2": 2}[r["game"]])):
        part = [r for r in rows if (r["game"], r["version"]) == (game, version)]
        key = safe(game + version)
        title = f"{game.upper()}, {version}"
        links += f'<a href="#{key}">{e(title)} ({len(part)})</a>'
        last = "<th>Nearest Amiga sound</th>" if game == "eob3" else ""
        parts += f'<h2 id="{key}">{e(title)}</h2>' + (f"<p>{INTRO_TEXT[game]}</p>" if game in INTRO_TEXT else "")
        parts += f"<table><thead><tr><th>Sound<th>Where it's used<th>Number<th>Length{last}</thead><tbody>"
        for r in part:
            near = ""
            if game == "eob3":
                f = amiga.get(r["nearest"])
                near = "<td>" + (play(f, r["nearest"]) if f else '<span class="new">Needs a new one</span>' if r["nearest"] and "asked for by nothing" not in r["use"] else "")
            parts += f'<tr><td>{play(r["file"], Path(r["file"]).stem)}<td>{e(r["use"])}<td class="n">{e(r["numbers"])}<td class="n">{r["seconds"]:.2f} s{near}'
        parts += "</tbody></table>"
    return PAGE.replace("@LINKS@", links).replace("@TABLES@", parts)


def main() -> None:
    import games
    ap = argparse.ArgumentParser(description="The three games' sound effects as WAV files, and where each is used.")
    for g in ("eob1", "eob2", "eob3"):
        ap.add_argument("--" + g, help=f"{g.upper()}'s folder")
    ap.add_argument("--out", default="sounds")
    args = ap.parse_args()
    out, rows = Path(args.out), []
    out.mkdir(parents=True, exist_ok=True)
    for g in ("eob1", "eob2"):
        folder = getattr(args, g)
        if folder:
            games.select(g)
            rows += amiga_sounds(g, folder, out) + adlib_sounds(g, folder, out)
    if args.eob3:
        rows += eob3_sounds(args.eob3, out)
    (out / "sounds.html").write_text(page(rows), encoding="utf-8")
    with open(out / "sounds.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Game", "Version", "File", "Original name", "Number", "Seconds", "Where it's used", "Nearest Amiga sound (EOB3)"])
        for r in rows:
            w.writerow([r["game"].upper(), r["version"], r["file"], r["name"], r["numbers"], f"{r['seconds']:.2f}", r["use"],
                        "needs a new one" if r["nearest"] == NONE else r["nearest"]])
    count = defaultdict(int)
    for r in rows:
        count[r["game"], r["version"]] += 1
    for (g, v), n in count.items():
        print(f"{g.upper()} {v}: {n}")
    print("->", out / "sounds.html")


if __name__ == "__main__":
    main()
