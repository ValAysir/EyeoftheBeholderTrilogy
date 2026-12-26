"""(EOB3 step E3-8b, task 2) The message strip's text kept as a history (aesop.wide.MessageLog,
fed by Screen.on_print): text in the strip's window only, parts joined, "\\n" starting a line."""
import os
import sys
import shutil
from pathlib import Path
from _env import SRC, OUT, DATA3  # (paths: see _env.py)
sys.path.insert(0, SRC)
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL") + " " + label, got, "" if ok else f"(wanted {want!r})")


from aesop.wide import MessageLog

STRIP = (4, 179, 286, 197)
log = MessageLog()
log.add(STRIP, "Hello")
log.add(STRIP, "\n")
expect("strip text kept", log.lines, ["Hello"])
log = MessageLog()
log.add((16, 10, 175, 119), "CANCEL")
expect("view text ignored", log.lines, [])
log = MessageLog()
for part in ("\nRestoring \"", "Quick Start Party", "\" . . . ", "Done."):
    log.add(STRIP, part)
log.add(STRIP, "\nAnother")
expect("parts join, \\n starts a line", log.lines, ['Restoring "Quick Start Party" . . . Done.', "Another"])
log = MessageLog()
for i in range(250):
    log.add(STRIP, f"\nline {i}")
expect("the last 200 kept", (len(log.lines), log.lines[-1]), (200, "line 249"))

if DATA3 and (Path(DATA3) / "SAVEGAME").is_dir():
    from aesop import host
    base = Path(OUT) / "messages"
    shutil.rmtree(base, ignore_errors=True)
    code, h = host.run(DATA3, input_script=[(20, ("click", 160, 118)), (60, ("click", 60, 21)), (120, ("close",))],
                       window=(640, 400), save_base=base)
    expect("the game's own message caught", [ln for ln in h.messages.lines if ln.startswith("Restoring")][:1],
           ['Restoring "Quick Start Party" . . . Done.'])
else:
    print("skip: EOB3_DATA (with SAVEGAME) needed for the play part")
print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
