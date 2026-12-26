"""Paths for the tests: the source (the folder above this one), the
original game's files (EOB_DATA, or found like the launcher finds them),
where test output goes (tests/_out), and the stand-in pygame modules."""
import os
import sys
from pathlib import Path

TESTS = Path(__file__).resolve().parent
SRC = str(TESTS.parent)
OUT = str(TESTS / "_out")
STUBS = str(TESTS / "stubs")
os.makedirs(OUT, exist_ok=True)
os.environ.setdefault("EOB_SAVE_DIR", os.path.join(OUT, "saves"))   # never the real saves
if SRC not in sys.path:
    sys.path.insert(0, SRC)

DATA2 = os.environ.get("EOB2_DATA")        # (trilogy build) Eye of the Beholder 2's folder; tests skip without it
DATA3 = os.environ.get("EOB3_DATA")        # (EOB3 step E3-1) the folder with EYE.RES; tests skip without it
DATA = os.environ.get("EOB_DATA")
if not DATA:
    import launcher
    DATA = launcher.find_data_dir()
if not DATA:
    sys.exit("Set EOB_DATA to the original game's folder (the one with EOBDATA1.PAK).")
