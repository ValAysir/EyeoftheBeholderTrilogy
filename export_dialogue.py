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
export_dialogue.py - Tool: all the game's dialogue as a text file, with who
says it and where. (our addition)

    python export_dialogue.py --data-dir path/to/EYE --out dialogue.txt

From your copy of the game's files:
  * the NPC encounters: TEXT.DAT strings 1-45 in the order npc.py's
    run_npc_dialogue uses them, the choices offered (npc.NPC_STRINGS), and
    where each encounter is (the level scripts' sequence commands);
  * the adventurers the dwarven cleric can raise;
  * letters and riddles (TEXT.DAT 46-50) and the ending (51);
  * every message the level scripts print, with the squares that print it.
The intro's subtitles are pictures (TEXT.CMP), not text: they are
transcribed below (INTRO).

Who says a line is ours to tell (the files don't say): most lines are a
little narration around someone's words, and are put under that someone.
"""

from __future__ import annotations

import argparse
import struct
import textwrap
from pathlib import Path

WIDTH = 78

# The intro's subtitles (TEXT.CMP, as sequences.py shows them), transcribed.
INTRO = (
    ("The Lords of Waterdeep", "We, the Lords of Waterdeep, have gathered to purge our city of an ancient evil."),
    ("The Lords of Waterdeep", "Give call to the heroes of the land, and let us choose our champions."),
    ("A servant, to its master", "Master...."),
    ("A servant, to its master", "They think they have found a solution."),
    ("The Lords of Waterdeep", "We commission you to find the nature of this evil, and destroy it if you are able."),
    ("The Lords of Waterdeep", "Prepare for the dangerous journey."),
    ("The Lords of Waterdeep", "Begin your search below the city."),
    ("A servant, to its master", "We have them."),
    ("A servant, to its master", "Their fate is sealed."),
)

# The encounters, as run_npc_dialogue runs them: (title, sequence number,
# [(speaker, TEXT.DAT number or text, note, choices (NPC_STRINGS index or
# a tuple), ...)].
YES_NO = ("yes", "no")
ENCOUNTERS = (
    ("Taghor, an injured dwarf", 0, [
        ("Narration", 8, "on finding him (after Talk: the same, without Talk)", (1, 2)),
        ("Taghor", 1, "Talk", None),
        ("Taghor", 12, "Tend his wounds: he asks to join you", YES_NO),
        ("Taghor", 23, "yes - he joins", None),
        ("Taghor", 2, "no", None),
    ]),
    ("Armun, spokesman of the dwarven clan", 1, [
        ("Armun", 3, "first meeting", 3),
        ("Armun", 4, "Hear proposal", 4),
        ("Armun", 13, "meeting him again before helping", 4),
        ("Armun", 5, "Leave (refusing to help)", None),
        ("Armun", 6, "Help him", None),
        ("Armun", 7, "Dorhum asks to join you", YES_NO),
        ("Narration", 29, "yes", None),
        ("Narration", 30, "no", None),
        ("Armun, then Prince Keirgar", 25, "bringing Prince Keirgar back", None),
        ("Prince Keirgar", 26, "", None),
        ("The party", 28, "bringing the potion for the king", None),
        ("Armun", "I wish you luck in your travels.", "nothing more to say", None),
    ]),
    ("A dwarven cleric", 2, [
        ("The cleric", 24, "before you have helped Armun", None),
        ("The cleric", 9, "after helping Armun (with someone to raise: a third choice)", (5, 6)),
        ("The cleric", "Which should be resurrected?", "Resurrect Dead", None),
        ("The cleric", 10, "(TEXT.DAT's own wording of the same question)", None),
        ("The cleric", 11, "once he has helped you", None),
    ]),
    ("A dark-robed figure", 6, [
        ("The dark-robed figure", 21, "", None),
    ]),
    ("A drow patrol", 3, [
        ("The patrol leader", 18, "", 7),
        ("The patrol leader", 19, "Bribe, with nothing he wants", None),
        ("The patrol leader", 20, "Bribe, with a kenku egg", None),
    ]),
    ("Shindia, a drow", 4, [
        ("Shindia", 14, "", 8),
        ("Shindia", 15, "Hear her out", None),
    ]),
    ("Prince Keirgar", 7, [
        ("Prince Keirgar", 22, "", 10),
        ("Prince Keirgar", 27, "Free Him: he asks to join you", YES_NO),
        ("Narration", 44, "yes", None),
        ("Narration", 45, "no", None),
        ("Narration", 31, "Kill Him", None),
    ]),
    ("Xanathar", 5, [
        ("Xanathar", 16, "", 9),
        ("Narration", 17, "Surrender", None),
    ]),
)

RAISED = (("Anya", 32), ("Beohram", 34), ("Kirath", 36), ("Ileira", 38), ("Tyrra", 40), ("Tod Uphill", 42))
LETTERS = ((46, "The party's commission, from the Lords of Waterdeep"), (47, "A note"),
           (48, "A note"), (49, "A note"), (50, "A note"))
ENDING = 51
SEQ_NAMES = {8: "the portal", 9: "Xanathar's death and the ending", 10: "the copy-protection question"}


# --- Reading the files ------------------------------------------------------------------

def text_dat(data: bytes, number: int) -> str:
    (offset,) = struct.unpack_from("<H", data, (number - 1) * 2)
    return data[offset:data.index(b"\0", offset)].decode("latin-1")


def clean(s: str) -> str:
    """The game's text as plain lines: \\r breaks lines, leading spaces go."""
    return "\n".join(line.strip() for line in s.replace("\r", "\n").split("\n")).strip()


def wrap(s: str, indent: str = "    ") -> str:
    out = []
    for para in clean(s).split("\n"):
        out += textwrap.wrap(para, WIDTH, initial_indent=indent, subsequent_indent=indent) or [indent]
    return "\n".join(out)


def walk_scripts(data_dir):
    """Every level's script, followed down every branch from every square:
    {level: {"messages": {text: [squares]}, "sequences": {n: [squares]}}}."""
    import script as S
    from assets import load_level
    from game import Game, Player
    test_args = {1: 3, 2: 1, 3: 1, 13: 1, 15: 3, 21: 1, 22: 1, 23: 2, 24: 4, 25: 2, 27: 3, 29: 2}
    out = {}
    for lv in range(1, 13):
        level = load_level(data_dir, lv)
        data = bytes(level.info.script)
        g = Game(level, Player(10, 15, 0), data_dir=data_dir)
        g.note = lambda text: None
        r = g.runner
        messages, sequences = {}, {}
        for block, (_flags, offset) in sorted(level.info.triggers.items()):
            square = (block % 32, block // 32)
            seen, todo = set(), [offset]
            while todo:
                pc = todo.pop()
                while 0 <= pc < len(data) and pc not in seen:
                    seen.add(pc)
                    cmd = S.s8(data[pc])
                    p = pc + 1
                    if not -27 < cmd < 0:
                        pc = p
                        continue
                    name = r._ops[-(cmd + 1)].__name__
                    if name == "op_message":
                        end = data.index(b"\0", p)
                        text = data[p:end].decode("cp437", "replace")
                        messages.setdefault(text, [])
                        if square not in messages[text]:
                            messages[text].append(square)
                        pc = end + 3
                    elif name == "op_sequence":
                        sequences.setdefault(S.s8(data[p]), set()).add(square)
                        pc = p + 1
                    elif name == "op_jump":
                        pc = struct.unpack_from("<H", data, p)[0]
                    elif name == "op_call":
                        todo.append(struct.unpack_from("<H", data, p)[0])
                        pc = p + 2
                    elif name in ("op_end", "op_return", "op_change_level"):
                        break
                    elif name == "op_if":
                        q = p
                        while S.s8(data[q]) != -18:
                            q += 1 + test_args.get(S.s8(data[q]) + 38, 0)
                        q += 1
                        todo.append(struct.unpack_from("<H", data, q)[0])
                        pc = q + 2
                    else:
                        try:
                            r.calls, r.abort = [], False
                            pc = r._ops[-(cmd + 1)](r, p)
                        except Exception:
                            break
        out[lv] = {"messages": messages, "sequences": sequences}
    return out


# --- Writing ------------------------------------------------------------------------------

def build(data_dir) -> str:
    import npc
    from assets import read_game_file
    td = bytes(read_game_file(data_dir, "TEXT.DAT"))
    scripts = walk_scripts(data_dir)
    where = {}
    for lv, info in scripts.items():
        for n, squares in info["sequences"].items():
            where.setdefault(n, []).extend((lv, sq) for sq in sorted(squares))

    def place(n):
        spots = where.get(n, [])
        if not spots:
            return ""
        lv = spots[0][0]
        squares = ", ".join(f"{x},{y}" for l, (x, y) in spots if l == lv)
        return f"level {lv}, square {squares}"

    def choices(c):
        if c is None:
            return ""
        if isinstance(c, tuple) and all(isinstance(v, int) for v in c):
            return "  /  or  ".join(" | ".join(npc.NPC_STRINGS[i]) for i in c)
        if isinstance(c, int):
            return " | ".join(npc.NPC_STRINGS[c])
        return " | ".join(c)

    out = ["EYE OF THE BEHOLDER - the game's dialogue",
           "=" * WIDTH,
           "From the original game's files (TEXT.DAT, the level scripts; the intro's",
           "subtitles transcribed from TEXT.CMP). Who speaks is noted by us.",
           "[Choices: ...] are the buttons offered after a line.", ""]

    out += ["", "THE INTRO", "-" * WIDTH]
    for who, line in INTRO:
        out.append(f"{who.upper()}:")
        out.append(wrap(line))
    out.append("")

    out += ["", "THE ENCOUNTERS (in the order you meet them)", "-" * WIDTH]
    order = sorted(ENCOUNTERS, key=lambda e: (where.get(e[1], [(99,)])[0][0], e[1]))
    for title, seq, lines in order:
        out += ["", f"== {title} ==  ({place(seq)})", ""]
        for who, text, note, ch in lines:
            s = text_dat(td, text) if isinstance(text, int) else text
            head = f"{who.upper()}:" + (f"   [{note}]" if note else "")
            out.append(head)
            out.append(wrap(s))
            if ch is not None:
                out.append(f"    [Choices: {choices(ch)}]")
            out.append("")

    out += ["", "THE RAISED DEAD (the dwarven cleric can bring them back)", "-" * WIDTH]
    for name, n in RAISED:
        out += ["", f"== {name} ==", ""]
        out.append(f"{name.upper()}:   [raised: asks to join you]")
        out.append(wrap(text_dat(td, n)))
        out.append(f"    [Choices: {' | '.join(YES_NO)}]")
        out.append(f"NARRATION:   [yes]")
        out.append(wrap(npc.S_NPC_JOIN.format(name)))
        out.append(f"{name.upper()}:   [no]")
        out.append(wrap(text_dat(td, n + 1)))
    out.append("")

    out += ["", "LETTERS AND RIDDLES", "-" * WIDTH]
    for n, what in LETTERS:
        out += ["", f"== {what} ==", wrap(text_dat(td, n))]
    out.append("")

    out += ["", "THE ENDING", "-" * WIDTH, ""]
    out.append(f"NARRATION:   [{place(9)}]")
    out.append(wrap(text_dat(td, ENDING)))
    out.append("")

    out += ["", "APPENDIX: WHAT THE DUNGEON SAYS (the level scripts' messages)", "-" * WIDTH,
            "Every message a level's script can print, and the squares (x,y) whose", "scripts print it."]
    for lv in range(1, 13):
        msgs = scripts[lv]["messages"]
        out += ["", f"== Level {lv} ==", ""]
        for text, squares in sorted(msgs.items(), key=lambda kv: min(kv[1], key=lambda s: (s[1], s[0]))[::-1]):
            sq = ", ".join(f"{x},{y}" for x, y in sorted(squares, key=lambda s: (s[1], s[0])))
            out.append(f"  \"{clean(text)}\"   ({sq})")
    out.append("")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description="Write all the game's dialogue to a text file.")
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--out", default="dialogue.txt")
    args = ap.parse_args()
    text = build(args.data_dir)
    Path(args.out).write_text(text, encoding="utf-8")
    print(f"{args.out}: {len(text.splitlines())} lines")


if __name__ == "__main__":
    main()
