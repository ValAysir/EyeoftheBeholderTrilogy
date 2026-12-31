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
import_dialogue_eob3.py - Tool: an edited dialogue_eob3.txt into the game. (our addition)

    python import_dialogue_eob3.py --data-dir path/to/EOB3 dialogue_eob3.txt

Reads the file export_dialogue_eob3.py wrote, after your changes, and writes the lines that differ
from your EYE.RES and films to aesop/story3_text.py; the game (and the next build) uses them.
Run it again after every change; with the file unchanged from the export it writes empty tables,
which is the original story.

What it reads: the text after each #number (up to the next #number, reply or blank line), and in the
films (INTRO, LICH, DARK, FINALE) the text under each speaker, by its place: a film keeps its number
of captions. The [notes] and the speakers' names are for you: the game doesn't show them. Wrap the
lines as you like; the game wraps its own. A string's own paragraphs stay where they were. The
party's remarks are pieces around a name and aren't read from the file.
It says what won't fit: a caption over four lines, a reply wider than the screen (the
game gives it a second line, which would cover the next reply).
"""
from __future__ import annotations

import argparse
import re
from difflib import SequenceMatcher
from pathlib import Path

import export_dialogue_eob3 as export
from aesop import cine, story3

# Where each caption is, in the films' order: (chunk, number, frame, how long it is up in ms).
CAPTIONS = {
    "INTRO": (("BMA", 1, 0, 7800), ("BMA", 1, 40, 7700), ("BMA", 3, 6, 13800), ("BMA", 4, 0, 2200),
              ("BMA", 4, 17, 6700), ("BMA", 5, 45, 4100), ("BMP", 19, 0, 10500), ("BMP", 20, 0, 6100),
              ("BMA", 6, 0, 4200)),
    "LICH": (("BMA", 1, 0, 4200), ("BMA", 1, 27, 6000), ("BMA", 2, 36, 5000), ("BMA", 2, 69, 8200)),
    "DARK": (("BMA", 1, 0, 2100), ("BMA", 1, 14, 2900), ("BMP", 1, 0, 7100), ("BMP", 3, 0, 4600),
             ("BMA", 3, 0, 5600)),
    "FINALE": (("BMA", 1, 27, 13200), ("BMA", 1, 88, 11300), ("BMA", 2, 34, 9300), ("BMA", 3, 9, 6700),
               ("BMP", 1, 0, 6400), ("BMP", 2, 0, 7400), ("BMP", 3, 0, 6000)),
}
READING = 1000 / 18                             # ms a letter: a changed caption up less than this is held
HEADINGS = {"INTRO": r"THE INTRODUCTION$", "LICH": r"== .*\(LICH\.GFF", "DARK": r"== .*\(DARK\.GFF",
            "FINALE": r"THE ENDING$"}
NUMBER = re.compile(r"^\s*(?:>\s*)?\(?#(\d+)\)?\s+(.*)$")
SPEAKER = re.compile(r"^[A-Z][^a-z\"]*:(\s*\[.*)?$")
REMARKS = re.compile(r"(?ms)^REMARKS BY THE PARTY.*?(?=^PLAQUES AND)")   # (pieces around a name: not read)
CHOICE_WIDTH = 312                              # a reply's longest line (the window is 320 wide)
ASCII = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "--", "\u2014": "--",
                       "\u2026": "...", "\u00a0": " "})


def read(path) -> tuple[dict[int, str], dict[str, list[str]], set[int]]:
    """(the words by string number, each film's captions in order, the numbers that are replies)"""
    text = Path(path).read_text(encoding="utf-8-sig").translate(ASCII).expandtabs(4)
    strings: dict[int, list[str]] = {}
    films: dict[str, list[list[str]]] = {f: [] for f in HEADINGS}
    replies, film, into = set(), None, None
    lines = REMARKS.sub("", text).splitlines()
    for i, line in enumerate(lines):
        bare = line.strip()
        start = next((f for f, h in HEADINGS.items() if re.match(h, bare)), None)
        if start or bare.startswith("== ") or (i + 1 < len(lines) and lines[i + 1].startswith("-----")):
            film, into = start, None
        elif not bare or bare.startswith("----"):
            into = None
        elif bare.startswith("if >"):           # (a reply shown again: read where it is offered)
            into = []
        elif film:
            if SPEAKER.match(line):
                into = []
                films[film].append(into)
            elif into is not None:
                into.append(bare)
        elif m := NUMBER.match(line):
            n = int(m[1])
            if bare.startswith(">"):
                replies.add(n)
            into = [m[2]]
            strings.setdefault(n, into)         # (offered twice: the first counts)
        elif SPEAKER.match(line) or line.startswith("#"):
            into = None
        elif into is not None:
            into.append(bare)
    return ({n: " ".join(" ".join(w).split()) for n, w in strings.items()},
            {f: [" ".join(" ".join(w).split()) for w in caps] for f, caps in films.items()}, replies)


def respaced(old: str, new: str) -> str:
    """`new`'s words with `old`'s spacing (its paragraphs, two spaces after a full stop)."""
    a, b = re.findall(r"\s*\S+", old), new.split()
    out = [" " + w for w in b]
    match = SequenceMatcher(None, [w.strip() for w in a], b, autojunk=False)
    for i, j, n in match.get_matching_blocks():
        for k in range(n):
            out[j + k] = a[i + k]
    for j in range(1, len(out)):
        if re.match(r" [A-Z\"]", out[j]) and re.search(r"[.!?][\"']?$", out[j - 1]) and ".  " in old:
            out[j] = " " + out[j]
    first = re.match(r"\s*", old)[0]
    return first + "".join(out).lstrip() + old[len(old.rstrip()):]


def strips(folder) -> dict[str, list[int]]:
    """The checksum of every caption's strip."""
    got = {}
    for film, places in CAPTIONS.items():
        gff = cine.open_film(folder, film + ".GFF")
        if gff is not None:
            got[film] = [story3.checksum(story3.strip((cine.decode_bma if kind == "BMA" else cine.decode_bmp)(
                gff.chunk(kind, n))[i])) for kind, n, i, _ms in places]
    return got


def build(folder, path) -> tuple[dict, dict, list[str]]:
    """(STRINGS, CAPTIONS, what to look at)"""
    S = export.strings(folder)
    text = Path(path).read_text(encoding="utf-8-sig")
    remarks = [REMARKS.search(t) for t in (text, export.build(folder))]
    strings, films, replies = read(path)
    font, says = story3.font(folder), []
    if remarks[0] and remarks[0][0].split() != remarks[1][0].split():
        says.append("the party's remarks: changed in the file, not in the game (they aren't read)")
    changed = {}
    for n, words in sorted(strings.items()):
        if n not in S:
            says.append(f"#{n}: no such string in EYE.RES, left out")
        elif words.split() != S[n].split():
            new = respaced(S[n], words)
            bad = sorted({c for c in new if ord(c) > 126 and c not in S[n]})
            if bad:
                says.append(f"#{n}: letters the game's font may not have: {' '.join(bad)}")
            changed[n] = (story3.checksum(S[n].encode("latin-1", "replace")), new.replace("%", "%%"))
    sums = strips(folder)
    captions = {}
    for film, lines in films.items():
        old = [t for _who, t in export.FILMS[film][2]]
        if len(lines) != len(old):
            says.append(f"{film}: {len(lines)} captions where the film has {len(old)}: the film left as it is")
            continue
        for k, (was, now) in enumerate(zip(old, lines)):
            if was.split() != now.split() and film in sums:
                hold = max(0, int(len(now) * READING) - CAPTIONS[film][k][3])
                captions.setdefault(film, {})[sums[film][k]] = (now, hold)
                high = len(story3.lines(font, now))
                if high > story3.MOST_LINES:
                    says.append(f"{film} caption {k + 1}: {high} lines, room for {story3.MOST_LINES}")
    for n in sorted(replies & set(changed)):
        if not fits(folder, changed[n][1]):
            says.append(f"#{n}: a reply that takes two lines (fine if it is the last of its replies): {changed[n][1]}")
    return changed, captions, says


def fits(folder, text: str) -> bool:
    from aesop.font import Font
    from aesop.res import ResFile
    path = next(p for p in Path(folder).iterdir() if p.name.upper() == "EYE.RES")
    return Font(ResFile(path).entry(REPLY_FONT).data).text_width(text) <= CHOICE_WIDTH


REPLY_FONT = 184


def main() -> None:
    ap = argparse.ArgumentParser(description="Put an edited dialogue_eob3.txt into the game.")
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("text", nargs="?", default="dialogue_eob3.txt")
    ap.add_argument("--out", default=str(Path(__file__).with_name("aesop") / "story3_text.py"))
    args = ap.parse_args()
    strings, captions, says = build(args.data_dir, args.text)
    head = Path(__file__).read_text(encoding="utf-8").split('"""')[0]
    out = [head + '"""(our addition) EOB3\'s changed words: written by import_dialogue_eob3.py, not by hand."""',
           "STRINGS = {"]
    out += [f"    {n}: ({crc}, {words!r})," for n, (crc, words) in strings.items()]
    out += ["}", "CAPTIONS = {"]
    for film, caps in captions.items():
        out += [f"    {film!r}: {{"] + [f"        {crc}: {words!r}," for crc, words in caps.items()] + ["    },"]
    out += ["}", ""]
    Path(args.out).write_text("\n".join(out), encoding="utf-8")
    print(f"{args.out}: {len(strings)} strings and {sum(map(len, captions.values()))} captions changed")
    for s in says:
        print("LOOK AT", s)


if __name__ == "__main__":
    main()
