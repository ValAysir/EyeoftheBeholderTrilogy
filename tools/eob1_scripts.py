"""(a tool) EOB1's level scripts as text: python tools/eob1_scripts.py <level> [<level> ...]  (EOB_DATA: the game's folder)
Each trigger square with its flags, then its commands. Walls are (square, side); a decorated face is the wall block's."""
import os
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from assets import load_level
from script import _if_tokens

xy = lambda b: f"({b % 32},{b // 32})"
OPS = {30: "or", 31: "and", 32: "<=?", 33: "<?", 34: ">=?", 35: ">?", 36: "!=", 37: "=="}


def s8(v):
    return v - 256 if v > 127 else v


def cond(d, p):
    out = []
    q = p
    while True:
        c = s8(d[q]); q += 1
        if c == -18:
            break
        k = c + 38
        n = {1: 3, 2: 1, 3: 1, 13: 1, 15: 3, 21: 1, 22: 1, 23: 2, 24: 4, 25: 2, 27: 3, 29: 2}.get(k, 0) if c < 0 else 0
        a = d[q:q + n]; q += n
        w = lambda i: a[i] | a[i + 1] << 8
        out.append(str(c) if c >= 0 else OPS[k] if k in OPS else {
            0: "invisible", 1: f"dice{tuple(a)}", 2: f"class&{a and a[0]}", 3: f"race=={a and a[0]}", 6: "event", 13: f"hand[{a and s8(a[0])}]",
            19: "facing"}.get(k) or (f"wall({xy(w(1))},{a[0]})" if k == 15 else f"Lflag{a[0]}" if k == 21 else f"Gflag{a[0]}" if k == 22
                                     else f"party@{xy(w(0))}" if k == 23 else f"item{w(0)}@{xy(w(2))}" if k == 24 else f"monster@{xy(w(0))}" if k == 25
                                     else f"count(type{s8(a[0])}@{xy(w(1))})" if k == 27 else f"wall({xy(w(0))},N)" if k == 29 else f"?{k}"))
    return " ".join(out), q + 2, d[q] | d[q + 1] << 8


def one(d, p):
    """(text, next position, ends here)"""
    c = s8(d[p]); p += 1
    b = lambda i=0: d[p + i]
    w = lambda i=0: d[p + i] | d[p + i + 1] << 8
    sub = s8(d[p]) if p < len(d) else 0
    if c == -1:
        if sub == -23: return f"set wall {xy(w(1))} side {b(3)} = {b(4)}", p + 5, 0
        if sub == -19: return f"party faces {b(1)}", p + 2, 0
        if sub == -9: return f"set walls {xy(w(1))} = {b(3)}", p + 4, 0
        return f"set wall? {sub}", p + 1, 0
    if c == -2:
        if sub == -23: return f"toggle {xy(w(1))} side {b(3)}: {b(4)}/{b(5)}", p + 6, 0
        if sub == -22: return f"door switch {xy(w(1))}", p + 3, 0
        if sub == -9: return f"toggle all {xy(w(1))}: {b(3)}/{b(4)}", p + 5, 0
        return "toggle?", p + 1, 0
    if c == -3: return f"open door {xy(w())}", p + 2, 0
    if c == -4: return f"close door {xy(w())}", p + 2, 0
    if c == -5: return f"new monster at {xy(w(2))} type {b(6)} mode {b(8)}", p + 14, 0
    if c == -6:
        q = p + 1; src = ""
        if sub != -15: src = xy(d[q] | d[q + 1] << 8); q += 2
        return f"move[{ {-24: 'party', -13: 'monsters', -11: 'items'}.get(sub, sub)}] {src} -> {xy(d[q] | d[q + 1] << 8)}", q + 2, 0
    if c == -7: return f"steal item to {xy(w(1))}", p + 4, 0
    if c == -8:
        e = d.index(b"\0", p)
        return "say " + repr(d[p:e].decode("cp437")), e + 3, 0
    if c in (-9, -11):
        what = "set" if c == -9 else "clear"
        if sub == -17: return f"{what} Lflag{b(1)}", p + 2, 0
        if sub == -16: return f"{what} Gflag{b(1)}", p + 2, 0
        if sub == -13 and c == -9: return f"wake monster {b(1)} flag {b(2)}", p + 3, 0
        return f"{what} {sub}", p + 1, 0
    if c == -10: return f"sound {b()} at {xy(w(1))}", p + 3, 0
    if c == -12: return f"hp {sub} {s8(b(1))}", p + 2, 0
    if c == -13: return f"damage {sub} {b(1)}d{b(2)}+{b(3)}", p + 4, 0
    if c == -14: return f"goto {w():#x}", p + 2, 1
    if c == -15: return "end", p, 1
    if c == -16: return "return", p, 1
    if c == -17: return f"call {w():#x}", p + 2, 0
    if c == -18:
        t, q, no = cond(d, p)
        return f"if {t}  else {no:#x}", q, 0
    if c == -19: return ("delete hand", p + 1, 0) if sub == -1 else (f"delete items type {sub} at {xy(w(1))}", p + 3, 0)
    if c == -20: return f"level {b(1)} at {xy(w(2))} facing {b(4)}", p + 5, 1
    if c == -21: return (f"experience {w(1)}", p + 3, 0) if sub == -30 else ("experience?", p + 1, 0)
    if c == -22: return f"new item {w()} at {xy(w(2) & 1023) if w(2) != 65535 else 'hand'}", p + 5, 0
    if c == -23: return f"launch {'spell' if sub == -33 else 'item'} {w(1)} from {xy(w(3))}", p + 7, 0
    if c == -24: return f"turn party {s8(b(1))}", p + 2, 0
    if c == -25: return f"identify {xy(w())}", p, 0
    if c == -26: return f"sequence {sub}", p + 1, 0
    return f"?{c}", p, 1


def dump(level):
    info = load_level(os.environ["EOB_DATA"], level).info
    d = info.script
    at = {}
    todo = [o for _, o in info.triggers.values()]
    while todo:
        p = todo.pop()
        while p not in at and p < len(d):
            t, q, stop = one(d, p)
            at[p] = t
            for word in ("else ", "goto ", "call "):
                if word + "0x" in t:
                    todo.append(int(t.rsplit(word, 1)[1], 16))
            p = q
            if stop:
                break
    heads = {}
    for b, (f, o) in info.triggers.items():
        heads.setdefault(o, []).append(f"{xy(b)}:{f:#x}")
    print(f"=== level {level}")
    for p in sorted(at):
        if p in heads:
            print("\n@", " ".join(heads[p]))
        print(f"  {p:#06x} {at[p]}")


if __name__ == "__main__":
    for n in sys.argv[1:]:
        dump(int(n))
