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
export_dialogue_eob3.py - Tool: Eye of the Beholder III's dialogue as a text file, with who
says it, where, and which reply leads to which answer. (our addition)

    python export_dialogue_eob3.py --data-dir path/to/EOB3 [--out dialogue_eob3_original.txt]

The words come from your copy of EYE.RES, by string number (the #numbers in the file). The order,
the replies and what follows them are the level scripts' own ("print" and "outtake choice"), read
from their disassembly into the tables below. The films' captions are pictures (*.GFF): they are
transcribed here as they stand, spelling and all. Who speaks is ours to tell.

This is the original's dialogue. The changed story is dialogue_eob3.txt: import_dialogue_eob3.py.
"""

from __future__ import annotations

import argparse
import textwrap
from pathlib import Path

WIDTH = 78
FIRST, LAST = 1066, 1319                 # the strings that are dialogue, scenes, plaques and remarks
STRANGER, GOD, ACW, LATH = "The stranger", "The Dark God", "Acwellan", "Lathander"
N, YOU = "Narration", "Your party"

FILMS = {
    "INTRO": ("THE INTRODUCTION", "INTRO.GFF", (
        (N, "It has been some time since the defeat of Dran and his vile minions at the temple known as Darkmoon."),
        (N, "Your victory over Dran has allowed the citizens of this great city to rest easy once again."),
        (N, "Surrounded by friends and admirers in a local tavern, you relate your heroic tale to all."),
        (N, "Suddenly, something very strange occurs outside."),
        (N, "A man you have never seen before enters and scans the patrons until his eyes lock on your party."),
        (STRANGER, '"Hello, Heroes of the Realms. My master beseeches you and pleads for your help."'),
        (STRANGER, '"In a forest far from this city lies what is left of an ancient city known as Myth Drannor, '
                   'ruled by a most foul lich."'),
        (STRANGER, '"My Master wishes your help in restoring the city by regaining an ancient artifact from the '
                   'lich. Surely you will help?"'),
        (N, "With your acceptance of the quest, the stranger gathers a mystic power and transports you outside "
            "the ruined city."))),
    "LICH": ("FILM: THE LICH'S DEATH", "LICH.GFF, after Acwellan is beaten", (
        (N, "There is a sudden shimmering near the broken and barely living form of the lich, Acwellen."),
        (GOD, '"Hahahahahahaha! The Codex is now mine. I have this city and soon the entire world will join it!"'),
        (ACW, '"I know not why you did this! You must stop the Dark God from opening his gate to the Realm of '
              'Shadow and taking over this world."'),
        (ACW, '"His lair is in the temple of Lathander. It is in the temple quarter. I will teleport you near '
              'there. Now go!"'))),
    "DARK": ("FILM: THE DARK GOD", "DARK.GFF, on reaching him at the top of the temple", (
        (GOD, '"Welcome fabled heroes of Waterdeep."'),
        (GOD, '"Is my allowing you to live to see the conquest of this city not reward enough for you?"'),
        (GOD, '"I hired you fools to distract Acwellan. I didn\'t actually think that you would defeat him. '
              'Perhaps age has finally taken its toll on that old fool."'),
        (GOD, '"Now that Myth Drannor\'s last protector and guardian is dead, I may take what I have coveted for '
              'so long."'),
        (GOD, '"You do not know the power in which you intend to challenge. Did you actually think that you can '
              'take on a god! Take them!"'))),
    "FINALE": ("THE ENDING", "FINALE.GFF, once the Dark God is dead; the credits follow", (
        (LATH, '"My friends, you have done it. You have saved Myth Drannor and thus this world from the wrath of '
               'this dark power."'),
        (LATH, '"As we speak other powers are at work to ensure that this vile entity shall never wreak his havoc '
               'again in this plane of existance."'),
        (LATH, '"If the Dark God had any more time, there is no telling how many of his shadow creatures would '
               'have come through the gate."'),
        (LATH, '"Do not fret over the death of Acwellen. His task is done here. It is time for the living to '
               'protect what is right and just."'),
        ("The Knights of Myth Drannor", '"Well met, heroes! Let us be the first to congratulate and thank you for '
                                        'what you have done here today for all life."'),
        ("The Knights of Myth Drannor", '"For your couragous and valiant deeds we, the Knights of Myth Drannor, '
                                        'offer you membership into our company.'),
        ("The Knights of Myth Drannor", '"Who knows, perhaps this is the first step to rebuilding Myth Drannor, the '
                                        'symbol of peace and harmony from a time long past."'))),
}

# (title, where, [(speaker, strings, the reply it answers (a string number) or None, note, replies)])
SAGE = "The Lord Protector of the forest"
FFLAR, ISH, DEL, REX, BUG = "Fflar's ghost", "Isharn", "Delmair", "Rex", "Bugenius"
JON, TAB, KN = "Father Jon", "Tabitha", "Florin Falconhand"
YES, NO = 618, 619
ENTER = "yes: you go on; no: you stay where you are"
TALKS = (
    ("Florin Falconhand and the Knights of Myth Drannor", "the graveyard", (
        (KN, (1132,), None, "met by chance, once", (1133, 1134)),
        (KN, (1135, 1136), 1133, "", ()),
        (KN, (1137,), 1134, "", ()))),
    ("On the road: the mausoleum", "the graveyard, to the mausoleum", ((N, (1127,), None, ENTER, (YES, NO)),)),
    ("Isharn Hammerfell, a dwarf who can join", "the mausoleum, second level", (
        (ISH, (1066, 1067, 1068), None, "", (YES, NO)),
        (ISH, (1069,), YES, "he joins", ()),
        (ISH, (1070,), NO, "he leaves", ()))),
    ("Captain Fflar's ghost", "the mausoleum, second level", (
        (FFLAR, (1138,), None, "Attack: he fights. Leave: you are put back outside and the way closes", (1139, 1140, 1141)),
        (FFLAR, (1138,), 1140, "the same words again", (1142, 1143, 1144)),
        (FFLAR, (1145,), 1142, "", (1148, 1149)),
        (FFLAR, (1151,), 1148, "", ()),
        (YOU, (1154,), None, "after #1151, if you carry his nameplate", ()),
        (YOU, (1155,), None, "after #1151 without it; also after #1153, if you had said #1144", ()),
        (FFLAR, (1152,), 1149, "", ()),
        (YOU, (1156,), None, "after #1152", ()),
        (YOU, (1157,), None, "after #1156 or #1153, if you carry his nameplate", ()),
        (YOU, (1158,), None, "after #1156 without it; also after #1153, if you had said #1143", ()),
        (FFLAR, (1146,), 1143, "", ()),
        (FFLAR, (1147,), 1144, "", ()),
        (YOU, (1150,), None, "after #1146 or #1147", ()),
        (FFLAR, (1153,), None, "after #1150; you answer with #1157, #1158 or #1155 above", ()),
        (FFLAR, (1159, 1160), None, "after #1154 or #1157, the nameplate shown: he is at rest, and gives the "
                                    "Medallion of Friendship (200,000 experience)", ()),
        (FFLAR, (1161,), None, "after #1155: he fights", ()),
        (FFLAR, (1162,), None, "after #1158: he fights", ()))),
    ("On the road: the forest trail", "the graveyard, to the forest", ((N, (1128,), None, ENTER, (YES, NO)),)),
    ("Delmair Rallyhorn, a half-elf who can join", "the forest", (
        (DEL, (1071, 1072, 1073), None, "", (YES, NO)),
        (DEL, (1074,), YES, "he joins", ()),
        (DEL, (1075,), NO, "he leaves", ()))),
    ("Delmair changes", "the forest or the ruins, in a fight, with Delmair in the party", (
        (N, (1207,), None, "", ()),)),
    ("The Lord Protector of the forest (the sage)", "the forest", (
        (SAGE, (1163,), None, "", (1164, 1165)),
        (SAGE, (1166,), 1164, "", ()),
        (SAGE, (1167,), 1165, "", ()),
        (YOU, (1168,), None, "after either", ()),
        (SAGE, (1169, 1170, 1171, 1172, 1173, 1174), None, "", ()),
        (YOU, (1175,), None, "", ()),
        (SAGE, (1176,), None, "", ()),
        (N, (1177,), None, "you choose who reads", ()),
        (N, (1178, 1179), None, "with the reader's name between", (1183, 1182, 1181, 1180)),
        (SAGE, (1184,), None, "the book of the reader's own calling (Adroit: thief; Daring: fighter, paladin or "
                              "ranger; Arcane: mage; Exalted: cleric or paladin): the reader gains experience and "
                              "a level", ()),
        (SAGE, (1185,), None, "a wrong book: the reader loses a level, and you may try again", ()),
        (SAGE, (1186,), None, "the third wrong book, or nobody chosen to read", ()))),
    ("On the road: the ruined city", "the forest, to the ruins", ((N, (1126,), None, ENTER, (YES, NO)),)),
    ("Rex, a saurial cleric who can join", "the ruins, by the Mages' Guild", (
        (REX, (1076,), None, "", (1077, 1078)),
        (REX, (1079,), 1077, "", (1081, 1084)),
        (REX, (1080,), 1078, "", (1082, 1083)),
        (REX, (), 1082, "#1079 again, with the same replies", ()),
        (REX, (), 1081, "he joins", ()),
        (REX, (1085,), 1084, "and after #1083: he leaves", ()))),
    ("On the road: the Mages' Guild", "the ruins, to the guild", ((N, (1129,), None, ENTER, (YES, NO)),)),
    ("Bugenius (Bug), a sprite mage who can join", "the Mages' Guild, second level", (
        (BUG, (1086, 1087), None, "", (1088, 1089, 1090)),
        (BUG, (1091,), 1088, "", (1094, 1095)),
        (BUG, (1099,), 1094, "he joins", ()),
        (BUG, (1100,), 1095, "he leaves", ()),
        (BUG, (1092,), 1089, "", (1094, 1096)),
        (BUG, (1101,), 1094, "he joins", ()),
        (BUG, (1102,), 1096, "he leaves", ()),
        (BUG, (1093,), 1090, "", (1097, 1098)),
        (BUG, (1103,), 1097, "he joins", ()),
        (BUG, (1104,), 1098, "he leaves", ()))),
    ("Acwellan the lich", "the Mages' Guild, third level (the ring puzzle's end)", (
        (N, (1187,), None, "Attack: he fights at once", (1188, 1189)),
        (ACW, (1190,), 1189, "", (1191, 1192, 1193)),
        (ACW, (1194,), 1191, "", (1197, 1198)),
        (ACW, (1195,), 1192, "", (1200, 1199)),
        (ACW, (1196,), 1193, "", (1202, 1201)),
        (ACW, (1203,), None, "after #1197, #1200 or #1202: he fights", ()),
        (ACW, (1204,), None, "after #1198, #1199 or #1201: he fights", ()))),
    "LICH",
    ("After the lich's death", "the temple quarter", ((N, (1222,), None, "", ()),)),
    ("Father Jon, a priest who can join", "the temple quarter", (
        (JON, (1105,), None, "", (1106, 1107, 1108)),
        (JON, (1109,), 1106, "", (1112, 1113)),
        (JON, (1116,), 1112, "he joins", ()),
        (JON, (), 1113, "he says no more, and does not join", ()),
        (JON, (1110,), 1107, "he does not join", ()),
        (JON, (1111,), 1108, "", (1114, 1115)),
        (JON, (1117,), 1114, "he joins", ()),
        (JON, (1118,), 1115, "", ()),
        (YOU, (1119,), None, "he does not join", ()))),
    ("On the road: the Temple of Lathander", "the temple quarter, to the temple", (
        (N, (1130,), None, ENTER, (YES, NO)),)),
    ("Tabitha, a paladin who can join", "the temple, first level", (
        (N, (1120,), None, "", ()),
        (TAB, (1121, 1122), None, "", (1123, 1124)),
        (TAB, (), 1123, "she joins", ()),
        (TAB, (1125,), 1124, "she stays behind", ()))),
    ("Lathander, when the statue has its arm again", "the temple, first level", (
        (LATH, (1215, 1216, 1217, 1218, 1219), None, "", ()),)),
    ("Lathander gives Dhauzimmer", "the temple, second level", ((LATH, (1131,), None, "", ()),)),
    ("The Heroes' Feast", "the temple, third level", ((N, (1206,), None, "", ()),)),
    "DARK",
)

WRITINGS = (
    ("A tattered parchment", (1208, 1209)), ("A page from someone's journal", (1210, 1211, 1212)),
    ("The hymn of Morning's Light", (1213, 1214)), ("A crumbling parchment", (1223,)),
    ("The Archmage Trobriand's book", (1220,)), ("The Elemental Seasons", (1221,)))

# Remarks: (who can say it, when, [string numbers and names]). "*" is the speaker's name.
REMARKS = (
    ("thief", "resting with monsters near", (628, "*", 629)),
    ("cleric", "the mausoleum's prayer trap", ("*", 1234)),
    ("cleric", "finding Captain Fflar's nameplate", ("*", 1245)),
    ("cleric", "clicking a grave, and some niches", ("*", 1249)),
    ("ranger", "attacking a tree that an axe could fell", ("*", 1252)),
    ("ranger", "walking up to such a tree", ("*", 1253)),
    ("cleric", "the vandalized fountain", (1282, "*", 1283)),
    ("cleric", "the temple's basin", ("*", 1306)),
    ("thief", "a grate, without the grappling hook in hand", (1311, "*")),
    ("mage", "touching a spell projector: it goes off", (880, "*")),
    ("mage", "... one that is switched off", (879, "*")),
    ("someone", "eating spoiled food", ("[name]", 713, "[another]")),
    ("nobody", "in the file, but no script says it", ("*", 1248)))

PLAQUES = (
    ("The mausoleum, first level", (1224, 1225, 1226, 1227, 1228, 1229, 1230, 1231, 1232)),
    ("The mausoleum, second level", (1239, 1242, 1243, 1244, 1246)), ("A grave (rarely)", (1247,)),
    ("The Mages' Guild", (1265, 1266, 1267, 1268, 1269, 1270, 1309, 1310, 1312, 1313, 1319)),
    ("The temple quarter", (1259, 1260, 1261, 1262)),
    ("The temple, first level", tuple(range(1271, 1279))), ("The temple, second level", (1287, 1288, 1289)),
    ("The temple, third level", (1291, 1292, 1293, 1297, 1298, 1299, 1300, 1301, 1302, 1303, 1304)),
    ("The temple, top level", (1305,)))


def strings(folder) -> dict[int, str]:
    """EYE.RES's text strings, by number."""
    from aesop.res import ResFile
    name = next((p for p in Path(folder).iterdir() if p.name.upper() == "EYE.RES"), None)
    if name is None:
        raise SystemExit(f"no EYE.RES in {folder}")
    res = ResFile(name)
    out = {}
    for i in res.numbers():
        d = res.entry(i).data
        if d[:2] == b"S:":
            out[i] = d[2:].split(b"\0")[0].decode("cp437")
    return out


def _wrap(text: str, indent: str = "    ", first: str | None = None) -> list[str]:
    lines = []
    for part in text.strip("\n").split("\n"):
        part = part.strip()
        if part:
            lines += textwrap.wrap(" ".join(part.split()), WIDTH, initial_indent=indent if first is None else first,
                                   subsequent_indent=indent, break_on_hyphens=False)
            first = None
    return lines


def _title(text: str) -> list[str]:
    return ["", "", text, "-" * WIDTH]


def _film(name: str) -> list[str]:
    title, where, lines = FILMS[name]
    out = [f"== {title} ==  ({where})", ""]
    for who, text in lines:
        out += [f"{who.upper()}:"] + _wrap(text)
    return out


def _talk(S, title, where, lines) -> list[str]:
    out = [f"== {title} ==  ({where})", ""]
    for who, nums, reply, note, choices in lines:
        head = f"{who.upper()}:"
        if note:
            head += f"   [{note}]"
        if reply is not None:
            out += _wrap(f"(#{reply}) {' '.join(S[reply].split())}", "       ", "  if > ")
        out += _wrap(head, "      ", "")
        for n in nums:
            out += _wrap(S[n], "    ", f"    #{n}  ")
        out += [line for c in choices for line in _wrap(f"(#{c}) {' '.join(S[c].split())}", "         ", "       > ")]
        out.append("")
    return out


def build(folder) -> str:
    S = strings(folder)
    out = ["EYE OF THE BEHOLDER III - the game's dialogue", "=" * WIDTH]
    out += _wrap("From the original game's files: EYE.RES's strings (their numbers are the #s), in the order the "
                 "game's scripts say them. The films' captions are pictures, transcribed as they stand (no "
                 "numbers). Who speaks is noted by us.", "")
    out += _wrap('">" lines are the replies offered after a line. "if >" shows the reply that leads to '
                 "what follows it.", "")
    title, where, _ = FILMS["INTRO"]
    out += _title(title) + _film("INTRO")[2:]
    out += _title("THE CONVERSATIONS AND SCENES (roughly in the order you meet them)") + [""]
    for t in TALKS:
        out += (_film(t) if isinstance(t, str) else _talk(S, *t)) + [""]
    title, where, _ = FILMS["FINALE"]
    out += _title(title) + _film("FINALE")[2:]
    out += _title("IF THE WHOLE PARTY DIES") + _wrap(S[1061], "    ", "    #1061  ")
    out += _title("SCROLLS AND BOOKS")
    for title, nums in WRITINGS:
        out += ["", f"== {title} =="] + [line for n in nums for line in _wrap(S[n], "    ", f"    #{n}  ")]
    out += _title("REMARKS BY THE PARTY (said by someone of the class shown)") + [""]
    for who, when, parts in REMARKS:
        text = " ".join("".join(f"[{who}]" if p == "*" else p if isinstance(p, str) else S[p] for p in parts).split())
        nums = " ".join(f"#{p}" for p in parts if not isinstance(p, str))
        out += _wrap(text, "    ", f"{nums} [{when}]  ") + [""]
    out += _title("PLAQUES AND INSCRIPTIONS")
    for title, nums in PLAQUES:
        out += ["", f"== {title} =="] + [line for n in nums for line in _wrap(S[n], "           ", f"    #{n}  ")]
    rest = [n for n in range(FIRST, LAST + 1) if n in S and n not in used()]
    out += _title("OTHER MESSAGES (things looked at, touched or set off)")
    out += [line for n in rest for line in _wrap(S[n], "           ", f"    #{n}  ")]
    text, blank = [], 0
    for line in out:                                 # (at most two blank lines together)
        blank = blank + 1 if not line else 0
        if blank <= 2:
            text.append(line)
    return "\n".join(text).rstrip() + "\n"


def used() -> set[int]:
    """The strings the tables place."""
    got = {1061}
    for t in TALKS:
        if not isinstance(t, str):
            for _who, nums, _reply, _note, choices in t[2]:
                got |= set(nums) | set(choices)
    got |= {n for _t, nums in WRITINGS + PLAQUES for n in nums}
    return got | {p for _w, _h, parts in REMARKS for p in parts if not isinstance(p, str)}


def main():
    ap = argparse.ArgumentParser(description="Write all of EOB3's dialogue to a text file.")
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--out", default="dialogue_eob3_original.txt")   # (dialogue_eob3.txt is the user's story)
    args = ap.parse_args()
    text = build(args.data_dir)
    Path(args.out).write_text(text, encoding="utf-8")
    print(f"{args.out}: {len(text.splitlines())} lines")


if __name__ == "__main__":
    main()
